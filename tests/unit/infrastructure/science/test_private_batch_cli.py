import io
import json
from unittest.mock import Mock, patch

import numpy as np

from antispoof.infrastructure.science.private_inference import (
    PrivateAntispoofInferenceObservation,
)
from scripts.science_private_inference_batch import (
    execute_private_batch_request,
    main,
    require_string,
)


def observation() -> PrivateAntispoofInferenceObservation:
    return PrivateAntispoofInferenceObservation(
        raw_model_scores=(0.1, 2.0, -0.4),
        model_real_score=0.81,
        spoof_score=0.19,
        texture_score=0.72,
        screen_score=0.14,
        raw_final_score=0.78,
        base_final_score=0.78,
        base_cred_antispoof_score=0.78,
    )


def test_require_string_rejects_invalid_values() -> None:
    for payload in (
        {},
        {"sample_id": None},
        {"sample_id": 123},
        {"sample_id": ""},
    ):
        try:
            require_string(
                payload,
                "sample_id",
            )
        except ValueError:
            pass
        else:
            raise AssertionError("invalid protocol string accepted")


def test_execute_returns_private_precalibration_signals() -> None:
    session = Mock()
    session.observe.return_value = observation()

    image = np.zeros(
        (80, 80, 3),
        dtype=np.uint8,
    )

    with patch(
        "scripts.science_private_inference_batch.cv2.imread",
        return_value=image,
    ):
        result = execute_private_batch_request(
            sample_id="sample-1",
            image_path="/private/sample.jpg",
            session=session,
        )

    assert result == {
        "sample_id": "sample-1",
        "status": "observed",
        "signals": {
            "raw_model_scores": [
                0.1,
                2.0,
                -0.4,
            ],
            "model_real_score": 0.81,
            "spoof_score": 0.19,
            "texture_score": 0.72,
            "screen_score": 0.14,
            "raw_final_score": 0.78,
            "base_final_score": 0.78,
            "base_cred_antispoof_score": 0.78,
        },
    }

    session.observe.assert_called_once_with(
        face_image=image,
    )

    serialized = json.dumps(result)

    assert "/private/sample.jpg" not in serialized
    assert "image_path" not in serialized
    assert '"threshold"' not in serialized
    assert '"decision"' not in serialized


def test_execute_maps_image_failure_to_execution_error() -> None:
    with patch(
        "scripts.science_private_inference_batch.cv2.imread",
        return_value=None,
    ):
        result = execute_private_batch_request(
            sample_id="sample-1",
            image_path="/private/sample.jpg",
            session=Mock(),
        )

    assert result == {
        "sample_id": "sample-1",
        "status": "failed",
        "failure_reason": "execution_error",
    }


def test_execute_maps_inference_failure_to_execution_error() -> None:
    session = Mock()
    session.observe.side_effect = RuntimeError("private runtime detail")

    with patch(
        "scripts.science_private_inference_batch.cv2.imread",
        return_value=np.zeros(
            (80, 80, 3),
            dtype=np.uint8,
        ),
    ):
        result = execute_private_batch_request(
            sample_id="sample-1",
            image_path="/private/sample.jpg",
            session=session,
        )

    serialized = json.dumps(result)

    assert result["failure_reason"] == "execution_error"
    assert "private runtime detail" not in serialized
    assert "/private/sample.jpg" not in serialized


def test_main_reuses_one_session() -> None:
    stdin = io.StringIO(
        "\n".join(
            (
                json.dumps(
                    {
                        "sample_id": "sample-1",
                        "image_path": "/private/1.jpg",
                    }
                ),
                json.dumps(
                    {
                        "sample_id": "sample-2",
                        "image_path": "/private/2.jpg",
                    }
                ),
            )
        )
        + "\n"
    )
    stdout = io.StringIO()

    session = Mock()

    with (
        patch(
            "scripts.science_private_inference_batch.PrivateAntispoofInferenceSession",
            return_value=session,
        ) as factory,
        patch(
            "scripts.science_private_inference_batch.execute_private_batch_request",
            side_effect=(
                {
                    "sample_id": "sample-1",
                    "status": "observed",
                    "signals": {},
                },
                {
                    "sample_id": "sample-2",
                    "status": "failed",
                    "failure_reason": "execution_error",
                },
            ),
        ) as execute,
        patch(
            "scripts.science_private_inference_batch.sys.stdin",
            stdin,
        ),
        patch(
            "scripts.science_private_inference_batch.sys.stdout",
            stdout,
        ),
    ):
        exit_code = main()

    assert exit_code == 0
    factory.assert_called_once_with()
    assert execute.call_count == 2

    serialized = stdout.getvalue()

    assert "/private/1.jpg" not in serialized
    assert "/private/2.jpg" not in serialized
    assert "image_path" not in serialized


def test_main_rejects_malformed_protocol_without_echo() -> None:
    private_path = "/private/sensitive/sample.jpg"

    stdin = io.StringIO(
        json.dumps(
            {
                "sample_id": None,
                "image_path": private_path,
            }
        )
        + "\n"
    )
    stdout = io.StringIO()

    with (
        patch(
            "scripts.science_private_inference_batch.PrivateAntispoofInferenceSession",
            return_value=Mock(),
        ),
        patch(
            "scripts.science_private_inference_batch.sys.stdin",
            stdin,
        ),
        patch(
            "scripts.science_private_inference_batch.sys.stdout",
            stdout,
        ),
    ):
        exit_code = main()

    assert exit_code == 2
    assert stdout.getvalue() == ""
    assert private_path not in stdout.getvalue()
