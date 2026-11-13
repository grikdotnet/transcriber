"""Pure centered-frame detection on the Canonical Audio sample timeline."""

from collections.abc import Iterator, Sequence
from math import isfinite
from numbers import Real

from transcriber.domain.segments import SampleInterval
from transcriber.protocol.segmentation import SegmentationSettings

# Every finite binary64 probability is an integer multiple of this unit.
_PROBABILITY_SCALE = 1 << 1074
_FRAME_SAMPLES = 160


def _probability_units(probability: float) -> int:
    """Represent a validated probability exactly, without rolling-sum drift."""
    numerator, denominator = float(probability).as_integer_ratio()
    return numerator * (_PROBABILITY_SCALE // denominator)


def _speech_frames(
    probabilities: Sequence[float], settings: SegmentationSettings,
) -> Iterator[bool]:
    """Slide a centered window in linear time with constant auxiliary storage.

    Integer accumulation preserves tiny probabilities and threshold equality across
    arbitrarily many window updates. No smoothed array or copied window is stored.
    """
    half_width = settings.smoothing_window_frames // 2
    left = 0
    right = 0
    total = 0
    for frame in range(len(probabilities)):
        target_left = max(0, frame - half_width)
        target_right = min(len(probabilities), frame + half_width + 1)
        while right < target_right:
            total += _probability_units(probabilities[right])
            right += 1
        while left < target_left:
            total -= _probability_units(probabilities[left])
            left += 1
        mean = total / ((right - left) * _PROBABILITY_SCALE)
        yield mean >= settings.speech_threshold


def detect_speech_intervals(
    probabilities: Sequence[float], total_samples: int, settings: SegmentationSettings,
) -> tuple[SampleInterval, ...]:
    """Confirm speech/silence runs and map exact boundaries to bounded samples."""
    if isinstance(total_samples, bool) or not isinstance(total_samples, int):
        raise TypeError("total_samples must be an integer")
    if total_samples < 0:
        raise ValueError("total_samples must be nonnegative")
    for probability in probabilities:
        if isinstance(probability, bool) or not isinstance(probability, Real):
            raise TypeError("probabilities must be numeric")
        if not 0 <= probability <= 1 or not isfinite(probability):
            raise ValueError("probabilities must be finite and in [0, 1]")

    intervals: list[SampleInterval] = []
    opening_count = 0
    silence_count = 0
    start_frame: int | None = None
    last_speech_frame = 0
    for frame, speech in enumerate(_speech_frames(probabilities, settings)):
        if speech:
            opening_count += 1
            silence_count = 0
            last_speech_frame = frame
            if start_frame is None and opening_count >= settings.min_speech_frames:
                start_frame = frame - opening_count + 1
        else:
            opening_count = 0
            if start_frame is not None:
                silence_count += 1
                if silence_count >= settings.min_silence_frames:
                    _append_interval(intervals, start_frame, last_speech_frame + 1, total_samples)
                    start_frame = None
                    silence_count = 0
    if start_frame is not None:
        _append_interval(intervals, start_frame, last_speech_frame + 1, total_samples)
    return tuple(intervals)


def _append_interval(
    intervals: list[SampleInterval], start_frame: int, end_frame: int, total_samples: int,
) -> None:
    start_sample = min(start_frame * _FRAME_SAMPLES, total_samples)
    end_sample = min(end_frame * _FRAME_SAMPLES, total_samples)
    if start_sample < end_sample:
        intervals.append(SampleInterval(start_sample, end_sample))
