import hashlib
from pathlib import Path

from antispoof.domain.models.metadata import ModelMetadata
from antispoof.domain.scoring.policy import AntispoofScoringPolicy
from antispoof.infrastructure.models.registry import StaticModelRegistry
from antispoof.infrastructure.science.private_model_identity import (
    build_private_scientific_runtime_identity,
)


def build_registry() -> StaticModelRegistry:
    return StaticModelRegistry(
        models={
            "test-model": ModelMetadata(
                model_id="test-model",
                model_version="1.0.0",
                task="presentation_attack_detection",
                runtime="onnx",
                path="models/test.onnx",
                scoring_policy_id="test-policy",
            )
        }
    )


def build_policy(
    *,
    threshold: float = 0.5,
) -> AntispoofScoringPolicy:
    return AntispoofScoringPolicy(
        policy_id="test-policy",
        threshold=threshold,
        model_weight=0.7,
        texture_weight=0.15,
        screen_weight=0.15,
        calibration_method="clamp_v1",
    )


def test_runtime_identity_hashes_physical_model(
    tmp_path: Path,
) -> None:
    model = tmp_path / "models/test.onnx"
    model.parent.mkdir()
    model.write_bytes(b"exact-model")

    identity = build_private_scientific_runtime_identity(
        registry=build_registry(),
        scoring_policy=build_policy(),
        root=tmp_path,
    )

    assert identity["models"] == [
        {
            "model_id": "test-model",
            "model_version": "1.0.0",
            "task": "presentation_attack_detection",
            "sha256": hashlib.sha256(b"exact-model").hexdigest(),
        }
    ]

    assert identity["scoring_policy"] == {
        "policy_id": "test-policy",
        "model_weight": 0.7,
        "texture_weight": 0.15,
        "screen_weight": 0.15,
        "calibration_method": "clamp_v1",
    }

    serialized = str(identity)

    assert "models/test.onnx" not in serialized
    assert "threshold" not in serialized


def test_threshold_does_not_change_scientific_identity(
    tmp_path: Path,
) -> None:
    model = tmp_path / "models/test.onnx"
    model.parent.mkdir()
    model.write_bytes(b"exact-model")

    first = build_private_scientific_runtime_identity(
        registry=build_registry(),
        scoring_policy=build_policy(
            threshold=0.25,
        ),
        root=tmp_path,
    )

    second = build_private_scientific_runtime_identity(
        registry=build_registry(),
        scoring_policy=build_policy(
            threshold=0.75,
        ),
        root=tmp_path,
    )

    assert first == second


def test_runtime_identity_rejects_policy_mismatch(
    tmp_path: Path,
) -> None:
    model = tmp_path / "models/test.onnx"
    model.parent.mkdir()
    model.write_bytes(b"exact-model")

    policy = AntispoofScoringPolicy(
        policy_id="other-policy",
        threshold=0.5,
        model_weight=0.7,
        texture_weight=0.15,
        screen_weight=0.15,
        calibration_method="clamp_v1",
    )

    try:
        build_private_scientific_runtime_identity(
            registry=build_registry(),
            scoring_policy=policy,
            root=tmp_path,
        )
    except ValueError:
        return

    raise AssertionError("mismatched scoring policy accepted")
