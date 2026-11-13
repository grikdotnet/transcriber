from dataclasses import FrozenInstanceError, asdict
from decimal import Decimal

import pytest

from transcriber.protocol.segmentation import SegmentationSettings

DEFAULTS = dict(
    smoothing_window_frames=5, speech_threshold=0.3, min_speech_ms=100,
    min_silence_ms=240, hard_gap_ms=4000, single_segment_max_span_ms=5000,
    single_segment_max_speech_ms=2000, preferred_segment_ms=10000,
    min_segment_ms=2000, shortfall_weight=Decimal(10), excess_weight=Decimal(1),
    pause_weight=Decimal(1), padding_ms=50,
)
DURATIONS = [name for name in DEFAULTS if name.endswith("_ms")]
WEIGHTS = ["shortfall_weight", "excess_weight", "pause_weight"]


def test_defaults_and_frozen_value() -> None:
    settings = SegmentationSettings()
    assert asdict(settings) == DEFAULTS
    with pytest.raises(FrozenInstanceError):
        settings.padding_ms = 0


def test_independent_settings_rounding_and_exact_sample_conversions() -> None:
    settings = SegmentationSettings(
        smoothing_window_frames=1, speech_threshold=1, min_speech_ms=101,
        min_silence_ms=241, hard_gap_ms=0, single_segment_max_span_ms=1,
        single_segment_max_speech_ms=999, preferred_segment_ms=2,
        min_segment_ms=10001, padding_ms=0,
        shortfall_weight=Decimal("1.234567890123456789E-30"), excess_weight=0,
        pause_weight=Decimal("0"),
    )
    assert settings.min_speech_frames == 11
    assert settings.min_silence_frames == 25
    for name in DURATIONS:
        if name not in ("min_speech_ms", "min_silence_ms"):
            assert getattr(settings, name.replace("_ms", "_samples")) == getattr(settings, name) * 16
    assert settings.shortfall_weight == Decimal("1.234567890123456789E-30")
    assert type(settings.excess_weight) is Decimal
    assert SegmentationSettings(**dict.fromkeys(WEIGHTS, 0)).pause_weight == Decimal(0)


@pytest.mark.parametrize("name", DEFAULTS)
def test_boolean_numeric_inputs_are_rejected(name: str) -> None:
    with pytest.raises((TypeError, ValueError)):
        SegmentationSettings(**{name: True})


@pytest.mark.parametrize("name", DURATIONS)
@pytest.mark.parametrize("value", [-1, 1.5, "10", None])
def test_invalid_duration_types_and_signs(name: str, value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        SegmentationSettings(**{name: value})


@pytest.mark.parametrize("name", [n for n in DURATIONS if n not in ("hard_gap_ms", "padding_ms")])
def test_positive_durations_reject_zero(name: str) -> None:
    with pytest.raises(ValueError):
        SegmentationSettings(**{name: 0})


@pytest.mark.parametrize("value", [0, -1, 2, 4, 1.0, "5", None])
def test_invalid_smoothing_width(value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        SegmentationSettings(smoothing_window_frames=value)


@pytest.mark.parametrize("value", [-0.1, 1.1, float("nan"), float("inf"), -float("inf"), "0.3", None])
def test_invalid_threshold(value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        SegmentationSettings(speech_threshold=value)


@pytest.mark.parametrize("value", [0, 1])
def test_threshold_endpoints(value: object) -> None:
    assert SegmentationSettings(speech_threshold=value).speech_threshold == value


@pytest.mark.parametrize("name", WEIGHTS)
@pytest.mark.parametrize("value", [Decimal("-1"), Decimal("NaN"), Decimal("Infinity"), -1, 0.1, "1", None])
def test_invalid_weights(name: str, value: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        SegmentationSettings(**{name: value})
