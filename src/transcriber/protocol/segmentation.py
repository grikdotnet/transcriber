"""Validated configuration for the two speech-segmentation phases."""

from dataclasses import dataclass
from decimal import Decimal
from math import isfinite


@dataclass(frozen=True, slots=True)
class SegmentationSettings:
    smoothing_window_frames: int = 5
    speech_threshold: float = 0.3
    min_speech_ms: int = 100
    min_silence_ms: int = 240
    hard_gap_ms: int = 4000
    single_segment_max_span_ms: int = 5000
    single_segment_max_speech_ms: int = 2000
    preferred_segment_ms: int = 10000
    min_segment_ms: int = 2000
    shortfall_weight: Decimal = Decimal(10)
    excess_weight: Decimal = Decimal(1)
    pause_weight: Decimal = Decimal(1)
    padding_ms: int = 50

    def __post_init__(self) -> None:
        width = self.smoothing_window_frames
        if isinstance(width, bool) or not isinstance(width, int) or width <= 0 or width % 2 == 0:
            raise ValueError("smoothing_window_frames must be a positive odd integer")
        threshold = self.speech_threshold
        if (
            isinstance(threshold, bool)
            or not isinstance(threshold, (int, float))
            or not 0 <= threshold <= 1
            or not isfinite(threshold)
        ):
            raise ValueError("speech_threshold must be finite and in [0, 1]")
        for name in (
            "min_speech_ms", "min_silence_ms", "hard_gap_ms",
            "single_segment_max_span_ms", "single_segment_max_speech_ms",
            "preferred_segment_ms", "min_segment_ms", "padding_ms",
        ):
            value = getattr(self, name)
            minimum = 0 if name in ("hard_gap_ms", "padding_ms") else 1
            if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
                raise ValueError(f"{name} must be an integer at least {minimum}")
        for name in ("shortfall_weight", "excess_weight", "pause_weight"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
                raise ValueError(f"{name} must be a Decimal or integer")
            weight = Decimal(value)
            if not weight.is_finite() or weight < 0:
                raise ValueError(f"{name} must be finite and nonnegative")
            object.__setattr__(self, name, weight)

    @property
    def min_speech_frames(self) -> int:
        return (self.min_speech_ms + 9) // 10

    @property
    def min_silence_frames(self) -> int:
        return (self.min_silence_ms + 9) // 10

    @property
    def hard_gap_samples(self) -> int:
        return self.hard_gap_ms * 16

    @property
    def single_segment_max_span_samples(self) -> int:
        return self.single_segment_max_span_ms * 16

    @property
    def single_segment_max_speech_samples(self) -> int:
        return self.single_segment_max_speech_ms * 16

    @property
    def preferred_segment_samples(self) -> int:
        return self.preferred_segment_ms * 16

    @property
    def min_segment_samples(self) -> int:
        return self.min_segment_ms * 16

    @property
    def padding_samples(self) -> int:
        return self.padding_ms * 16
