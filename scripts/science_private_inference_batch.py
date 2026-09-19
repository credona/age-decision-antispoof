#!/usr/bin/env python3
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import cv2

from antispoof.infrastructure.science.private_inference import (
    PrivateAntispoofInferenceObservation,
    PrivateAntispoofInferenceSession,
)


def emit(payload: dict[str, Any]) -> None:
    sys.stdout.write(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        + "\n"
    )
    sys.stdout.flush()


def require_string(
    payload: dict[str, Any],
    field: str,
) -> str:
    if field not in payload:
        raise ValueError(f"missing protocol field: {field}")

    value = payload[field]

    if not isinstance(value, str) or not value:
        raise ValueError(f"protocol field must be a non-empty string: {field}")

    return value


def observation_signals(
    observation: PrivateAntispoofInferenceObservation,
) -> dict[str, Any]:
    return {
        "raw_model_scores": [float(value) for value in observation.raw_model_scores],
        "model_real_score": float(observation.model_real_score),
        "spoof_score": float(observation.spoof_score),
        "texture_score": float(observation.texture_score),
        "screen_score": float(observation.screen_score),
        "raw_final_score": float(observation.raw_final_score),
        "base_final_score": float(observation.base_final_score),
        "base_cred_antispoof_score": float(observation.base_cred_antispoof_score),
    }


def execute_private_batch_request(
    *,
    sample_id: str,
    image_path: str,
    session: PrivateAntispoofInferenceSession,
) -> dict[str, Any]:
    face_image = cv2.imread(
        str(Path(image_path)),
        cv2.IMREAD_COLOR,
    )

    if face_image is None:
        return {
            "sample_id": sample_id,
            "status": "failed",
            "failure_reason": "execution_error",
        }

    try:
        observation = session.observe(
            face_image=face_image,
        )
    except Exception:
        return {
            "sample_id": sample_id,
            "status": "failed",
            "failure_reason": "execution_error",
        }

    return {
        "sample_id": sample_id,
        "status": "observed",
        "signals": observation_signals(observation),
    }


def main() -> int:
    session = PrivateAntispoofInferenceSession()

    for raw_line in sys.stdin:
        if not raw_line.strip():
            continue

        try:
            payload = json.loads(raw_line)

            if not isinstance(payload, dict):
                raise ValueError("protocol payload must be an object")

            if set(payload) != {
                "sample_id",
                "image_path",
            }:
                raise ValueError("invalid protocol fields")

            sample_id = require_string(
                payload,
                "sample_id",
            )
            image_path = require_string(
                payload,
                "image_path",
            )
        except (
            json.JSONDecodeError,
            KeyError,
            TypeError,
            ValueError,
        ):
            # Malformed protocol input is a runner/configuration error.
            # Never echo the malformed input or private path.
            return 2

        result = execute_private_batch_request(
            sample_id=sample_id,
            image_path=image_path,
            session=session,
        )

        emit(result)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
