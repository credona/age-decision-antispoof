from unittest.mock import Mock, patch

import numpy as np

from antispoof.infrastructure.science.private_inference import (
    PrivateAntispoofInferenceObservation,
    PrivateAntispoofInferenceSession,
    RecordingScientificObserver,
    observe_private_antispoof_inference,
)

SIGNALS = {
    "raw_model_scores": (0.1, 2.0, -0.4),
    "model_real_score": 0.81,
    "spoof_score": 0.19,
    "texture_score": 0.72,
    "screen_score": 0.14,
    "raw_final_score": 0.78,
    "base_final_score": 0.78,
    "base_cred_antispoof_score": 0.78,
}


def expected_observation() -> PrivateAntispoofInferenceObservation:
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


def test_recording_observer_captures_and_resets_private_signals() -> None:
    observer = RecordingScientificObserver()

    observer.observe_antispoof_inference(**SIGNALS)

    assert observer.observation() == expected_observation()

    observer.reset()

    assert observer.observation() is None


def test_session_constructs_production_pipeline_once() -> None:
    observer = RecordingScientificObserver()
    pipeline = Mock()

    def predict(face_image: np.ndarray) -> Mock:
        observer.observe_antispoof_inference(**SIGNALS)
        return Mock()

    pipeline.predict.side_effect = predict

    with patch(
        "antispoof.infrastructure.science.private_inference.AntiSpoofPipeline",
        return_value=pipeline,
    ) as factory:
        session = PrivateAntispoofInferenceSession(
            observer=observer,
        )

        first_image = np.zeros(
            (80, 80, 3),
            dtype=np.uint8,
        )
        second_image = np.ones(
            (80, 80, 3),
            dtype=np.uint8,
        )

        first = session.observe(
            face_image=first_image,
        )
        second = session.observe(
            face_image=second_image,
        )

    factory.assert_called_once_with(
        calibration_policy=None,
        scientific_observer=observer,
    )

    assert pipeline.predict.call_count == 2

    assert pipeline.predict.call_args_list[0].args[0] is first_image
    assert pipeline.predict.call_args_list[1].args[0] is second_image

    assert first == expected_observation()
    assert second == expected_observation()


def test_session_resets_observer_between_samples() -> None:
    observer = RecordingScientificObserver()
    pipeline = Mock()

    calls = 0

    def predict(face_image: np.ndarray) -> Mock:
        nonlocal calls
        calls += 1

        if calls == 1:
            observer.observe_antispoof_inference(**SIGNALS)

        return Mock()

    pipeline.predict.side_effect = predict

    session = PrivateAntispoofInferenceSession(
        pipeline=pipeline,
        observer=observer,
    )

    first = session.observe(
        face_image=np.zeros(
            (80, 80, 3),
            dtype=np.uint8,
        )
    )

    assert first == expected_observation()

    try:
        session.observe(
            face_image=np.zeros(
                (80, 80, 3),
                dtype=np.uint8,
            )
        )
    except RuntimeError:
        pass
    else:
        raise AssertionError("missing AntiSpoof scientific observation was accepted")


def test_session_rejects_unexplained_missing_observation() -> None:
    observer = RecordingScientificObserver()
    pipeline = Mock()
    pipeline.predict.return_value = Mock()

    session = PrivateAntispoofInferenceSession(
        pipeline=pipeline,
        observer=observer,
    )

    try:
        session.observe(
            face_image=np.zeros(
                (80, 80, 3),
                dtype=np.uint8,
            )
        )
    except RuntimeError:
        return

    raise AssertionError("AntiSpoof execution without scientific observation was accepted")


def test_single_observation_wrapper_uses_session() -> None:
    session = Mock()
    session.observe.return_value = expected_observation()

    face_image = np.zeros(
        (80, 80, 3),
        dtype=np.uint8,
    )

    with patch(
        "antispoof.infrastructure.science.private_inference.PrivateAntispoofInferenceSession",
        return_value=session,
    ):
        observation = observe_private_antispoof_inference(
            face_image=face_image,
        )

    session.observe.assert_called_once_with(
        face_image=face_image,
    )

    assert observation == expected_observation()
