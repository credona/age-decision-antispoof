from typing import Protocol


class ScientificObserverPort(Protocol):
    """
    Private scientific observation port.

    Implementations may consume internal AntiSpoof inference signals for
    authorized private benchmark execution. Observations must never be added
    to public API responses or production logs.
    """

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
    ) -> None: ...


class NullScientificObserver:
    """
    Default production-safe observer.

    Intentionally discards all private scientific observations.
    """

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
        return None
