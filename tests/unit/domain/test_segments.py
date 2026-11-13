from __future__ import annotations

import pytest

from transcriber.domain.audio import CanonicalAudio
from transcriber.domain.segments import SampleInterval, convert_sample_intervals


def test_converts_ordered_sample_intervals_to_segments() -> None:
    segments = convert_sample_intervals(
        (SampleInterval(160, 480), SampleInterval(640, 800)),
        CanonicalAudio(total_samples=800),
    )

    assert [
        (item.index, item.start_sample, item.end_sample, item.duration_samples) for item in segments
    ] == [
        (0, 160, 480, 320),
        (1, 640, 800, 160),
    ]


def test_accepts_ordered_overlapping_final_ranges() -> None:
    result = convert_sample_intervals(
        (SampleInterval(100, 500), SampleInterval(400, 700)), CanonicalAudio(800)
    )
    assert [(s.start_sample, s.end_sample) for s in result] == [(100, 500), (400, 700)]


def test_accepts_empty_intervals() -> None:
    assert convert_sample_intervals((), CanonicalAudio(0)) == ()


@pytest.mark.parametrize(
    "intervals",
    [
        (SampleInterval(2, 2),),
        (SampleInterval(-1, 1),),
        (SampleInterval(0, 1_601),),
        (SampleInterval(320, 640), SampleInterval(160, 320)),
    ],
)
def test_rejects_invalid_intervals_without_clamping(
    intervals: tuple[SampleInterval, ...],
) -> None:
    with pytest.raises(ValueError):
        convert_sample_intervals(intervals, CanonicalAudio(total_samples=1_600))


def test_preserves_arbitrary_millisecond_endpoint_as_exact_sample_boundary() -> None:
    assert convert_sample_intervals(
        (SampleInterval(0, 5_360),), CanonicalAudio(total_samples=5_360)
    )[0].end_sample == 5_360
