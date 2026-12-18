from __future__ import annotations

from unittest.mock import Mock

import numpy as np

from antispoof import AntiSpoofPipeline
from antispoof.domain.science import NullScientificObserver


class RecordingScientificObserver:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def observe_antispoof_inference(self, **signals: object) -> None:
        self.calls.append(signals)


def build_pipeline(
    observer: RecordingScientificObserver | None = None,
) -> AntiSpoofPipeline:
    pipeline = AntiSpoofPipeline.__new__(AntiSpoofPipeline)

    pipeline.scoring_policy = Mock(
        threshold=0.5,
        model_weight=0.7,
        texture_weight=0.15,
        screen_weight=0.15,
    )
    pipeline.threshold = 0.5
    pipeline.model_weight = 0.7
    pipeline.texture_weight = 0.15
    pipeline.screen_weight = 0.15

    pipeline.session = Mock()
    pipeline.session.run.return_value = [np.array([[0.1, 2.0, -0.4]], dtype=np.float32)]
    pipeline.input_name = "input"

    pipeline.texture_analyzer = Mock()
    pipeline.texture_analyzer.analyze.return_value = Mock(
        score=204.0,
        to_dict=lambda: {"score": 204.0},
    )

    pipeline.screen_analyzer = Mock()
    pipeline.screen_analyzer.analyze.return_value = Mock(
        score=0.2,
        to_dict=lambda: {"score": 0.2},
    )

    pipeline.blur_analyzer = Mock()
    pipeline.blur_analyzer.analyze.return_value = Mock(
        to_dict=lambda: {"score": 0.0},
    )

    pipeline.calibration_applier = Mock()
    pipeline.calibration_applier.apply.return_value = Mock(
        final_score=0.61,
        cred_antispoof_score=0.62,
    )

    pipeline.scientific_observer = observer or NullScientificObserver()

    return pipeline


def test_scientific_observer_receives_pre_calibration_signals() -> None:
    observer = RecordingScientificObserver()
    pipeline = build_pipeline(observer)

    pipeline.preprocess = Mock(return_value=np.zeros((1, 3, 80, 80), dtype=np.float32))

    pipeline.predict(np.zeros((80, 80, 3), dtype=np.uint8))

    assert len(observer.calls) == 1
    signals = observer.calls[0]

    assert set(signals) == {
        "raw_model_scores",
        "model_real_score",
        "spoof_score",
        "texture_score",
        "screen_score",
        "raw_final_score",
        "base_final_score",
        "base_cred_antispoof_score",
    }

    assert signals["raw_model_scores"] == (
        float(np.float32(0.1)),
        float(np.float32(2.0)),
        float(np.float32(-0.4)),
    )

    assert 0.0 <= float(signals["model_real_score"]) <= 1.0
    assert 0.0 <= float(signals["spoof_score"]) <= 1.0
    assert float(signals["texture_score"]) == 0.8
    assert float(signals["screen_score"]) == 0.2

    expected_raw_final = 0.7 * float(signals["model_real_score"]) + 0.15 * 0.8 + 0.15 * 0.8

    assert np.isclose(
        float(signals["raw_final_score"]),
        expected_raw_final,
    )
    assert np.isclose(
        float(signals["base_final_score"]),
        expected_raw_final,
    )
    assert np.isclose(
        float(signals["base_cred_antispoof_score"]),
        expected_raw_final,
    )


def test_observation_occurs_before_runtime_calibration() -> None:
    observer = RecordingScientificObserver()
    pipeline = build_pipeline(observer)

    pipeline.preprocess = Mock(return_value=np.zeros((1, 3, 80, 80), dtype=np.float32))

    pipeline.predict(np.zeros((80, 80, 3), dtype=np.uint8))

    signals = observer.calls[0]

    assert not np.isclose(
        float(signals["base_final_score"]),
        pipeline.calibration_applier.apply.return_value.final_score,
    )
    assert not np.isclose(
        float(signals["base_cred_antispoof_score"]),
        pipeline.calibration_applier.apply.return_value.cred_antispoof_score,
    )

    pipeline.calibration_applier.apply.assert_called_once_with(
        final_score=signals["base_final_score"],
        cred_antispoof_score=signals["base_cred_antispoof_score"],
    )


def test_default_null_observer_does_not_change_prediction() -> None:
    pipeline = build_pipeline()

    pipeline.preprocess = Mock(return_value=np.zeros((1, 3, 80, 80), dtype=np.float32))

    result = pipeline.predict(np.zeros((80, 80, 3), dtype=np.uint8))

    assert result.final_score == 0.61
    assert result.cred_antispoof_score == 0.62
