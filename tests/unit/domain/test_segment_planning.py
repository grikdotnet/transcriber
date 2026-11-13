from collections.abc import Sequence
from dataclasses import replace
from decimal import Decimal, localcontext
from itertools import product

import pytest

from transcriber.domain.audio import CanonicalAudio
from transcriber.domain.segment_planning import plan_speech_segments
from transcriber.domain.segments import SampleInterval
from transcriber.protocol.segmentation import SegmentationSettings


def ranges(
    intervals: Sequence[tuple[int | float, int | float]],
    settings: SegmentationSettings = SegmentationSettings(),  # noqa: B008
    total: int | None = None,
) -> list[tuple[int, int]]:
    return [
        (s.start_sample, s.end_sample)
        for s in plan_speech_segments(
            tuple(SampleInterval(*i) for i in intervals),
            CanonicalAudio(total if total is not None else intervals[-1][1]),
            settings,
        )
    ]


def bare(**changes: int) -> SegmentationSettings:
    return replace(SegmentationSettings(), padding_ms=0, min_segment_ms=1, **changes)


def test_empty_and_long_interval() -> None:
    assert plan_speech_segments((), CanonicalAudio(0), SegmentationSettings()) == ()
    assert ranges([(0, 900000)]) == [(0, 900000)]


@pytest.mark.parametrize("gap,count", [(63999, 1), (64000, 1), (64001, 2)])
def test_hard_gap_boundary(gap: int, count: int) -> None:
    assert len(ranges([(0, 100), (100 + gap, 200 + gap)])) == count


@pytest.mark.parametrize("span,count", [(79999, 1), (80000, 1), (80001, 2)])
def test_span_shortcut_boundary(span: int, count: int) -> None:
    assert len(ranges([(0, 32000), (span - 32000, span)])) == count


@pytest.mark.parametrize("speech,count", [(31999, 1), (32000, 1), (32001, 2)])
def test_speech_shortcut_boundary(speech: int, count: int) -> None:
    assert (
        len(
            ranges(
                [(0, 16000), (80000, 80000 + speech - 16000)],
                replace(SegmentationSettings(), min_segment_ms=1),
            )
        )
        == count
    )


def test_exact_default_tie_prefers_earliest_cut_and_padding_is_after_cost() -> None:
    assert ranges([(0, 27200), (75200, 92800)]) == [(0, 29600), (68000, 92800)]


def test_shared_gap_padding_and_exactly_one_containment() -> None:
    original = [(10000, 35600), (39440, 65040)]
    result = ranges(original, replace(SegmentationSettings(), hard_gap_ms=0), 75040)
    assert result == [(6800, 38800), (36240, 68240)]
    assert result[0][1] - result[1][0] == 2560
    for start, end in original:
        assert sum(a <= start and end <= b for a, b in result) == 1


@pytest.mark.parametrize(
    "interval,total,expected",
    [
        ((10000, 42000), 52000, (9200, 42800)),
        ((10000, 41999), 52000, (9200, 42799)),
        ((10000, 41997), 52000, (9200, 42797)),
        ((10000, 10001), 50000, (0, 26001)),
        ((0, 10000), 50000, (0, 21000)),
        ((40000, 50000), 50000, (29000, 50000)),
    ],
)
def test_padding_minimum_edges_odd_shortfall_and_no_transfer(
    interval: tuple[int, int], total: int, expected: tuple[int, int]
) -> None:
    assert ranges([interval], total=total) == [expected]


def test_odd_shortfall_and_full_gap_consumption() -> None:
    assert ranges([(20000, 30001)], total=60000) == [(9001, 41001)]
    assert ranges([(0, 100), (200, 300)], replace(SegmentationSettings(), hard_gap_ms=0), 300) == [
        (0, 200),
        (100, 300),
    ]


@pytest.mark.parametrize(
    "intervals", [((-1, 2),), ((1, 1),), ((2, 1),), ((0, 11),), ((3, 5), (1, 2)), ((0, 5), (4, 7))]
)
def test_invalid_detected_intervals(intervals: tuple[tuple[int, int], ...]) -> None:
    with pytest.raises(ValueError):
        ranges(intervals, total=10)


def exhaustive(
    intervals: Sequence[tuple[int, int]], settings: SegmentationSettings
) -> list[tuple[int, int]]:
    # Independent enumeration, with lexicographic cuts encoding earliest-choice ties.
    candidates = []
    for flags in product((False, True), repeat=len(intervals) - 1):
        ends = [i for i, cut in enumerate(flags) if cut] + [len(intervals) - 1]
        first = 0
        cost = Decimal(0)
        selected = []
        for last in ends:
            speech = sum(b - a for a, b in intervals[first : last + 1])
            span = intervals[last][1] - intervals[first][0]
            pauses = sum(
                (intervals[i][0] - intervals[i - 1][1]) ** 2 for i in range(first + 1, last + 1)
            )
            cost += (
                settings.shortfall_weight * max(0, settings.min_segment_samples - speech) ** 2
                + settings.excess_weight * max(0, span - settings.preferred_segment_samples) ** 2
                + settings.pause_weight * pauses
            )
            selected.append((intervals[first][0], intervals[last][1]))
            first = last + 1
        candidates.append((cost, ends, selected))
    return min(candidates)[2]


@pytest.mark.parametrize(
    "weights",
    [
        (10, 1, 1),
        (0, 0, 0),
        (Decimal("0.12345678901234567890123456789"), Decimal("0.2"), Decimal("0.07")),
    ],
)
def test_exhaustive_partitions_with_exact_decimal_weights(
    weights: tuple[int | Decimal, int | Decimal, int | Decimal],
) -> None:
    settings = replace(
        SegmentationSettings(),
        single_segment_max_span_ms=1,
        single_segment_max_speech_ms=1,
        min_segment_ms=20,
        preferred_segment_ms=30,
        padding_ms=0,
        shortfall_weight=weights[0],
        excess_weight=weights[1],
        pause_weight=weights[2],
    )
    for durations in product((160, 480), repeat=4):
        intervals = []
        start = 0
        for duration in durations:
            intervals.append((start, start + duration))
            start += duration + 320
        with localcontext() as context:
            context.prec = 100
            expected = exhaustive(intervals, settings)
        # min_segment padding is observable; reconstruct expected independent caps.
        padded = []
        for i, (a, b) in enumerate(expected):
            shortfall = max(0, settings.min_segment_samples - (b - a))
            left = min(shortfall // 2, a - (expected[i - 1][1] if i else 0))
            right = min(
                (shortfall + 1) // 2,
                (expected[i + 1][0] if i + 1 < len(expected) else intervals[-1][1]) - b,
            )
            padded.append((a - left, b + right))
        with localcontext() as context:
            context.prec = 2
            assert ranges(intervals, settings) == padded


def test_each_custom_grouping_cost_setting_changes_decision_independently() -> None:
    intervals = [(0, 40000), (56000, 96000)]
    base = bare(single_segment_max_span_ms=1, single_segment_max_speech_ms=1)
    assert len(ranges(intervals, base)) == 2
    for settings in [
        replace(base, single_segment_max_span_ms=6000),
        replace(base, single_segment_max_speech_ms=5000),
        replace(base, min_segment_ms=5000),
    ]:
        assert len(ranges(intervals, settings)) == 1
    close = [(0, 40000), (40000, 80000)]
    assert len(ranges(close, base)) == 2
    short = [(0, 16000), (17000, 33000)]
    target = replace(base, min_segment_ms=2000)
    assert len(ranges(short, target)) == 1
    assert (
        len(ranges(short, replace(target, preferred_segment_ms=1, excess_weight=Decimal(100)))) == 2
    )
    assert len(ranges(short, replace(target, hard_gap_ms=0))) == 2
    assert len(ranges(short, replace(target, shortfall_weight=Decimal(0)))) == 2
    assert len(ranges(short, replace(target, pause_weight=Decimal(10000)))) == 2


def test_decimal_scaled_default_tie_is_exact_with_tiny_decimal_context() -> None:
    scale = Decimal("0.12345678901234567890123456789")
    settings = replace(
        SegmentationSettings(),
        shortfall_weight=Decimal("1.2345678901234567890123456789"),
        excess_weight=scale,
        pause_weight=scale,
    )
    with localcontext() as context:
        context.prec = 2
        assert ranges([(0, 27200), (75200, 92800)], settings) == [(0, 29600), (68000, 92800)]


def test_asymmetric_available_silence_does_not_move_unused_padding() -> None:
    assert ranges([(100, 10100)], total=100000) == [(0, 21100)]
    assert ranges([(90000, 100000)], total=100100) == [(79000, 100100)]


@pytest.mark.parametrize("value", [True, 1.5])
def test_rejects_noninteger_detected_boundaries(value: bool | float) -> None:
    with pytest.raises(TypeError):
        ranges([(value, 10)], total=20)


def test_custom_preference_and_excess_weight_change_partition_independently() -> None:
    intervals = [(0, 16000), (17000, 33000)]
    base = replace(
        SegmentationSettings(),
        single_segment_max_span_ms=1,
        single_segment_max_speech_ms=1,
        padding_ms=0,
    )
    assert len(ranges(intervals, replace(base, excess_weight=Decimal(100)))) == 1
    assert (
        len(ranges(intervals, replace(base, preferred_segment_ms=1, excess_weight=Decimal(100))))
        == 2
    )
    assert len(ranges(intervals, replace(base, preferred_segment_ms=1))) == 1


def test_custom_padding_request_and_multiple_hard_boundary_groups() -> None:
    settings = replace(SegmentationSettings(), padding_ms=100, hard_gap_ms=0)
    assert ranges([(10000, 42000), (100000, 132000), (200000, 232000)], settings, 242000) == [
        (8400, 43600),
        (98400, 133600),
        (198400, 233600),
    ]
