from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from antispoof.pipeline import AntiSpoofPipeline


@dataclass(frozen=True)
class PrivateAntispoofInferenceObservation:
    raw_model_scores: tuple[float, ...]
    model_real_score: float
    spoof_score: float
    texture_score: float
    screen_score: float
    raw_final_score: float
    base_final_score: float
    base_cred_antispoof_score: float


class RecordingScientificObserver:
    def __init__(self) -> None:
        self._observation: PrivateAntispoofInferenceObservation | None = None

    def reset(self) -> None:
        self._observation = None

    def observe_antispoof_inference(
        self,
        *,
        raw_model_scores: tuple[float, ...],
        model_real_score: float,
        spoof_score: float,
        texture_score: float,
        screen_score: float,
        raw_final_score: float,
        base_final_score: float,
        base_cred_antispoof_score: float,
    ) -> None:
        self._observation = PrivateAntispoofInferenceObservation(
            raw_model_scores=tuple(float(value) for value in raw_model_scores),
            model_real_score=float(model_real_score),
            spoof_score=float(spoof_score),
            texture_score=float(texture_score),
            screen_score=float(screen_score),
            raw_final_score=float(raw_final_score),
            base_final_score=float(base_final_score),
            base_cred_antispoof_score=float(base_cred_antispoof_score),
        )

    def observation(self) -> PrivateAntispoofInferenceObservation | None:
        return self._observation


class PrivateAntispoofInferenceSession:
    """
    Long-lived private scientific AntiSpoof inference session.

    The production AntiSpoof pipeline and ONNX session are constructed once
    and reused across samples. Runtime private calibration is intentionally
    disabled so observations always represent the frozen pre-calibration
    scientific signals.

    Scientific inputs are already prepared face crops. Face detection belongs
    outside this AntiSpoof observation session and must not affect PAD
    calibration measurements.
    """

    def __init__(
        self,
        *,
        pipeline: AntiSpoofPipeline | None = None,
        observer: RecordingScientificObserver | None = None,
    ) -> None:
        self._observer = observer or RecordingScientificObserver()

        self._pipeline = pipeline or AntiSpoofPipeline(
            calibration_policy=None,
            scientific_observer=self._observer,
        )

    def observe(
        self,
        *,
        face_image: np.ndarray,
    ) -> PrivateAntispoofInferenceObservation:
        self._observer.reset()

        self._pipeline.predict(face_image)

        observation = self._observer.observation()

        if observation is None:
            raise RuntimeError(
                "AntiSpoof inference completed without a private scientific observation"
            )

        return observation


def observe_private_antispoof_inference(
    *,
    face_image: np.ndarray,
) -> PrivateAntispoofInferenceObservation:
    """
    Execute one private scientific AntiSpoof observation.

    Batch scientific execution should use PrivateAntispoofInferenceSession
    directly so the production ONNX session is constructed only once.
    """
    session = PrivateAntispoofInferenceSession()

    return session.observe(
        face_image=face_image,
    )
