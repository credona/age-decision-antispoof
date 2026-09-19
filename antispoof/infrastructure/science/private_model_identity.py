from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from antispoof.domain.models.metadata import ModelMetadata
from antispoof.domain.scoring.policy import (
    AntispoofScoringPolicy,
    default_antispoof_scoring_policy,
)
from antispoof.infrastructure.models.registry import (
    StaticModelRegistry,
    build_default_model_registry,
)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def build_private_scientific_runtime_identity(
    *,
    registry: StaticModelRegistry | None = None,
    scoring_policy: AntispoofScoringPolicy | None = None,
    root: Path | None = None,
) -> dict[str, Any]:
    """
    Build the private scientific identity of the AntiSpoof runtime.

    Model paths are used only to hash the exact runtime artifacts and are
    deliberately excluded from the returned identity.

    The scoring identity contains only fields that influence the captured
    pre-decision scientific signals. The decision threshold is deliberately
    excluded because it does not affect those observations.
    """
    resolved_registry = registry if registry is not None else build_default_model_registry()
    resolved_policy = (
        scoring_policy if scoring_policy is not None else default_antispoof_scoring_policy()
    )
    resolved_root = root if root is not None else Path.cwd()

    resolved_policy.validate()

    models = [
        _build_model_identity(
            model=model,
            root=resolved_root,
        )
        for model in resolved_registry.models.values()
    ]

    models.sort(
        key=lambda model: (
            model["model_id"],
            model["model_version"],
            model["sha256"],
        )
    )

    for model in resolved_registry.models.values():
        if model.scoring_policy_id != resolved_policy.policy_id:
            raise ValueError(
                "configured model scoring policy does not match scientific scoring policy"
            )

    return {
        "models": models,
        "scoring_policy": {
            "policy_id": resolved_policy.policy_id,
            "model_weight": float(resolved_policy.model_weight),
            "texture_weight": float(resolved_policy.texture_weight),
            "screen_weight": float(resolved_policy.screen_weight),
            "calibration_method": resolved_policy.calibration_method,
        },
    }


def _build_model_identity(
    *,
    model: ModelMetadata,
    root: Path,
) -> dict[str, str]:
    model_path = Path(model.path)

    if not model_path.is_absolute():
        model_path = root / model_path

    if not model_path.is_file():
        raise FileNotFoundError(f"configured model artifact does not exist: {model.model_id}")

    return {
        "model_id": model.model_id,
        "model_version": model.model_version,
        "task": model.task,
        "sha256": sha256_file(model_path),
    }
