"""Controlled Phase 1 decisions, independent of native model predictions."""

import pytest

from transcriber.domain.segments import SampleInterval
from transcriber.domain.speech_detection import detect_speech_intervals
from transcriber.protocol.segmentation import SegmentationSettings


def settings(**changes: object) -> SegmentationSettings:
    return SegmentationSettings(**changes)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("probabilities", "expected"),
    [
        ([], ()),
        ([0.3] * 9, ()),
        ([0.3] * 10, (SampleInterval(0, 1600),)),
        ([1.0] * 10 + [0.0] * 23 + [1.0] * 10,
         (SampleInterval(0, 6880),)),
        ([1.0] * 10 + [0.0] * 24 + [1.0] * 10,
         (SampleInterval(0, 1600), SampleInterval(5440, 7040))),
        ([1.0] * 9 + [0.0] + [1.0] * 10,
         (SampleInterval(1600, 3200),)),
        ([1.0] * 10 + [0.0] * 23, (SampleInterval(0, 1600),)),
        ([1.0] * 10 + [0.0] * 12 + [1.0] + [0.0] * 23,
         (SampleInterval(0, 3680),)),
    ],
)
def test_confirmation_and_eof(
    probabilities: list[float], expected: tuple[SampleInterval, ...],
) -> None:
    assert detect_speech_intervals(
        probabilities, len(probabilities) * 160,
        settings(smoothing_window_frames=1),
    ) == expected


@pytest.mark.parametrize(
    ("probabilities", "threshold", "expected"),
    [
        ([0.0, 0.0, 1.0, 0.0, 0.0], 0.3,
         (SampleInterval(0, 160), SampleInterval(640, 800))),
        ([0.0, 1.0], 0.5, (SampleInterval(0, 320),)),
        ([1.0], 1.0, (SampleInterval(0, 160),)),
        ([0.0, 0.0, 1.0, 0.0, 0.0], 0.2, (SampleInterval(0, 800),)),
    ],
)
def test_centered_mean_and_truncated_edges(
    probabilities: list[float], threshold: float, expected: tuple[SampleInterval, ...],
) -> None:
    assert detect_speech_intervals(
        probabilities, len(probabilities) * 160,
        settings(speech_threshold=threshold, min_speech_ms=10, min_silence_ms=10),
    ) == expected


def test_default_smoothing_changes_boundaries() -> None:
    assert detect_speech_intervals([0.0] * 5 + [1.0] * 10 + [0.0] * 30, 7200,
                                   SegmentationSettings()) == (SampleInterval(640, 2560),)


def test_custom_confirmation_and_threshold() -> None:
    configuration = settings(smoothing_window_frames=1, speech_threshold=0.7,
                             min_speech_ms=20, min_silence_ms=20)
    assert detect_speech_intervals([0.6, 0.7, 0.7, 0.0, 0.7, 0.0, 0.0, 0.7], 1280,
                                   configuration) == (SampleInterval(160, 800),)


@pytest.mark.parametrize(("total", "expected"), [
    (0, ()), (159, (SampleInterval(0, 159),)), (1601, (SampleInterval(0, 1600),)),
])
def test_clips_to_public_samples_without_trailing_extension(
    total: int, expected: tuple[SampleInterval, ...],
) -> None:
    assert detect_speech_intervals([1.0] * 10, total, SegmentationSettings()) == expected


def test_discards_interval_starting_after_audio_end() -> None:
    assert detect_speech_intervals([0.0] * 20 + [1.0] * 10, 100,
                                   settings(smoothing_window_frames=1)) == ()


@pytest.mark.parametrize("total", [True, 1.5, "10", -1])
def test_rejects_invalid_sample_count(total: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        detect_speech_intervals([], total, SegmentationSettings())  # type: ignore[arg-type]


@pytest.mark.parametrize("probability", [True, "0.3", None, -0.1, 1.1,
                                         float("nan"), float("inf"), float("-inf")])
def test_rejects_invalid_probabilities_even_after_audio_end(probability: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        detect_speech_intervals([probability], 0, SegmentationSettings())  # type: ignore[list-item]


def test_long_sequence_does_not_accumulate_threshold_drift() -> None:
    probabilities = [0.3] * 10000
    assert detect_speech_intervals(probabilities, 1600000, SegmentationSettings()) == (
        SampleInterval(0, 1600000),
    )
