import json
from collections.abc import Callable
from dataclasses import replace

import pytest

from transcriber.protocol.detected_speech_intervals import (
    DetectedSpeechAudio, DetectedSpeechIntervalRecord, DetectedSpeechIntervalsDocument,
    decode_detected_speech_intervals, encode_detected_speech_intervals,
)

EXAMPLE = b'{"schema_version":1,"audio":{"path":"prepared.wav","sample_rate_hz":16000,"channels":1,"sample_format":"pcm_s16le","total_samples":32000},"intervals":[{"start_sample":1600,"end_sample":9600},{"start_sample":16000,"end_sample":24000}]}\n'


def document() -> DetectedSpeechIntervalsDocument:
    return DetectedSpeechIntervalsDocument(1, DetectedSpeechAudio(32000), (
        DetectedSpeechIntervalRecord(1600, 9600), DetectedSpeechIntervalRecord(16000, 24000),
    ))


def test_exact_bytes_and_round_trip() -> None:
    assert encode_detected_speech_intervals(document()) == EXAMPLE
    assert decode_detected_speech_intervals(EXAMPLE) == document()
    assert decode_detected_speech_intervals(EXAMPLE.decode()) == document()


@pytest.mark.parametrize("total", [0, 32000])
def test_empty_document(total: int) -> None:
    value = DetectedSpeechIntervalsDocument(1, DetectedSpeechAudio(total), ())
    assert decode_detected_speech_intervals(encode_detected_speech_intervals(value)) == value


@pytest.mark.parametrize("payload", [b"\xff", "{", "null", "[]"])
def test_malformed_document(payload: object) -> None:
    with pytest.raises((ValueError, TypeError)):
        decode_detected_speech_intervals(payload)


@pytest.mark.parametrize("section", ["root", "audio", "interval"])
@pytest.mark.parametrize("change", ["missing", "extra"])
def test_closed_fields(section: str, change: str) -> None:
    value = json.loads(EXAMPLE)
    target = value if section == "root" else value["audio"] if section == "audio" else value["intervals"][0]
    if change == "missing":
        del target[next(iter(target))]
    else:
        target["extra"] = 1
    with pytest.raises(ValueError):
        decode_detected_speech_intervals(json.dumps(value))


@pytest.mark.parametrize("field,value", [
    ("schema_version", True), ("schema_version", 1.0), ("schema_version", 2),
    ("path", "../prepared.wav"), ("path", 1),
    ("sample_rate_hz", 8000), ("sample_rate_hz", 16000.0),
    ("channels", True), ("channels", 2), ("sample_format", "float"),
    ("total_samples", True), ("total_samples", -1), ("total_samples", 1.0),
    ("total_samples", "32000"),
])
def test_invalid_metadata(field: str, value: object) -> None:
    payload = json.loads(EXAMPLE)
    target = payload if field == "schema_version" else payload["audio"]
    target[field] = value
    with pytest.raises((TypeError, ValueError)):
        decode_detected_speech_intervals(json.dumps(payload))


@pytest.mark.parametrize("intervals", [
    None, {}, [1], [{"start_sample": True, "end_sample": 100}],
    [{"start_sample": 0.0, "end_sample": 100}],
    [{"start_sample": 0, "end_sample": False}],
    [{"start_sample": -1, "end_sample": 100}],
    [{"start_sample": 100, "end_sample": 100}],
    [{"start_sample": 101, "end_sample": 100}],
    [{"start_sample": 0, "end_sample": 32001}],
    [{"start_sample": 10, "end_sample": 30}, {"start_sample": 20, "end_sample": 40}],
    [{"start_sample": 30, "end_sample": 40}, {"start_sample": 10, "end_sample": 20}],
])
def test_invalid_intervals(intervals: object) -> None:
    payload = json.loads(EXAMPLE)
    payload["intervals"] = intervals
    with pytest.raises((TypeError, ValueError)):
        decode_detected_speech_intervals(json.dumps(payload))


def test_touching_intervals_are_disjoint() -> None:
    value = replace(document(), intervals=(
        DetectedSpeechIntervalRecord(0, 10), DetectedSpeechIntervalRecord(10, 20),
    ))
    assert decode_detected_speech_intervals(encode_detected_speech_intervals(value)) == value


@pytest.mark.parametrize("change", [
    {"schema_version": True}, {"audio": "bad"}, {"intervals": []},
    {"intervals": (object(),)},
])
def test_direct_document_construction_validates(change: object) -> None:
    with pytest.raises((TypeError, ValueError)):
        replace(document(), **change)


@pytest.mark.parametrize("factory", [
    lambda: DetectedSpeechAudio(-1),
    lambda: DetectedSpeechAudio(True),
    lambda: DetectedSpeechAudio(10, channels=True),
    lambda: DetectedSpeechIntervalRecord(20, 10),
    lambda: DetectedSpeechIntervalRecord(True, 10),
])
def test_direct_child_construction_validates(factory: Callable[[], object]) -> None:
    with pytest.raises((TypeError, ValueError)):
        factory()
