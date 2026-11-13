"""Choose globally optimal unpadded partitions and independently pad silence."""

from decimal import Decimal

from transcriber.domain.audio import CanonicalAudio
from transcriber.domain.segments import (
    FinalSpeechSegment,
    SampleInterval,
    convert_sample_intervals,
)
from transcriber.protocol.segmentation import SegmentationSettings


def _integer_weights(weights: tuple[Decimal, ...]) -> tuple[int, ...]:
    """Scale decimal coefficients using integers, independent of Decimal context."""
    parts = [weight.as_tuple() for weight in weights]
    exponents = [int(part.exponent) for part in parts]
    common = min(exponents)
    result = []
    for part, exponent in zip(parts, exponents, strict=True):
        coefficient = 0
        for digit in part.digits:
            coefficient = coefficient * 10 + digit
        result.append(coefficient * 10 ** (exponent - common))
    return tuple(result)


def _partition_group(
    intervals: tuple[SampleInterval, ...],
    begin: int,
    stop: int,
    settings: SegmentationSettings,
    weights: tuple[int, ...],
) -> list[tuple[int, int]]:
    """Return inclusive membership indexes using linear stored suffix state."""
    speech = [0]
    pauses = [0]
    for index in range(begin, stop):
        interval = intervals[index]
        speech.append(speech[-1] + interval.end_sample - interval.start_sample)
        gap = interval.start_sample - intervals[index - 1].end_sample if index > begin else 0
        pauses.append(pauses[-1] + gap * gap)
    count = stop - begin
    span = intervals[stop - 1].end_sample - intervals[begin].start_sample
    if (
        span <= settings.single_segment_max_span_samples
        or speech[-1] <= settings.single_segment_max_speech_samples
    ):
        return [(begin, stop - 1)]
    best = [0] * (count + 1)
    chosen = [0] * count
    shortfall_weight, excess_weight, pause_weight = weights
    for first in range(count - 1, -1, -1):
        incumbent: int | None = None
        for last in range(first, count):
            candidate_speech = speech[last + 1] - speech[first]
            candidate_span = (
                intervals[begin + last].end_sample - intervals[begin + first].start_sample
            )
            shortfall = max(0, settings.min_segment_samples - candidate_speech)
            excess = max(0, candidate_span - settings.preferred_segment_samples)
            cost = (
                shortfall_weight * shortfall * shortfall
                + excess_weight * excess * excess
                + pause_weight * (pauses[last + 1] - pauses[first + 1])
                + best[last + 1]
            )
            if incumbent is None or cost < incumbent:
                incumbent = cost
                chosen[first] = last
        assert incumbent is not None
        best[first] = incumbent
    result = []
    first = 0
    while first < count:
        last = chosen[first]
        result.append((begin + first, begin + last))
        first = last + 1
    return result


def plan_speech_segments(
    intervals: tuple[SampleInterval, ...],
    audio: CanonicalAudio,
    settings: SegmentationSettings,
) -> tuple[FinalSpeechSegment, ...]:
    """Validate detected intervals, partition groups, then pad original boundaries."""
    convert_sample_intervals(intervals, audio)
    for previous, current in zip(intervals, intervals[1:], strict=False):
        if current.start_sample < previous.end_sample:
            raise ValueError("detected speech intervals must be disjoint")
    weights = _integer_weights(
        (settings.shortfall_weight, settings.excess_weight, settings.pause_weight)
    )
    membership: list[tuple[int, int]] = []
    begin = 0
    for index in range(1, len(intervals) + 1):
        if index == len(intervals) or (
            intervals[index].start_sample - intervals[index - 1].end_sample
            > settings.hard_gap_samples
        ):
            membership.extend(_partition_group(intervals, begin, index, settings, weights))
            begin = index
    padded = []
    for first, last in membership:
        start = intervals[first].start_sample
        end = intervals[last].end_sample
        shortfall = max(0, settings.min_segment_samples - (end - start))
        left_request = max(settings.padding_samples, shortfall // 2)
        right_request = max(settings.padding_samples, (shortfall + 1) // 2)
        left_bound = intervals[first - 1].end_sample if first else 0
        right_bound = (
            intervals[last + 1].start_sample if last + 1 < len(intervals) else audio.total_samples
        )
        padded.append(
            SampleInterval(
                start - min(left_request, start - left_bound),
                end + min(right_request, right_bound - end),
            )
        )
    return convert_sample_intervals(tuple(padded), audio)
