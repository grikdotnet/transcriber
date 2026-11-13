"""Closed, deterministic detected-speech interval document contract."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Final

SCHEMA_VERSION: Final = 1
AUDIO_PATH: Final = "prepared.wav"
AUDIO_SAMPLE_RATE_HZ: Final = 16000
AUDIO_CHANNELS: Final = 1
AUDIO_SAMPLE_FORMAT: Final = "pcm_s16le"


def _integer(value: object, context: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{context} must be an integer")
    return value


def _constant(value: object, expected: object, context: str) -> None:
    if type(value) is not type(expected) or value != expected:
        raise ValueError(f"{context} must equal {expected!r}")


@dataclass(frozen=True, slots=True)
class DetectedSpeechIntervalRecord:
    start_sample: int
    end_sample: int

    def __post_init__(self) -> None:
        start = _integer(self.start_sample, "start_sample")
        end = _integer(self.end_sample, "end_sample")
        if not 0 <= start < end:
            raise ValueError("interval must have nonnegative start and positive extent")


@dataclass(frozen=True, slots=True)
class DetectedSpeechAudio:
    total_samples: int
    path: str = AUDIO_PATH
    sample_rate_hz: int = AUDIO_SAMPLE_RATE_HZ
    channels: int = AUDIO_CHANNELS
    sample_format: str = AUDIO_SAMPLE_FORMAT

    def __post_init__(self) -> None:
        if _integer(self.total_samples, "audio.total_samples") < 0:
            raise ValueError("audio.total_samples must be nonnegative")
        _constant(self.path, AUDIO_PATH, "audio.path")
        _constant(self.sample_rate_hz, AUDIO_SAMPLE_RATE_HZ, "audio.sample_rate_hz")
        _constant(self.channels, AUDIO_CHANNELS, "audio.channels")
        _constant(self.sample_format, AUDIO_SAMPLE_FORMAT, "audio.sample_format")


@dataclass(frozen=True, slots=True)
class DetectedSpeechIntervalsDocument:
    schema_version: int
    audio: DetectedSpeechAudio
    intervals: tuple[DetectedSpeechIntervalRecord, ...]

    def __post_init__(self) -> None:
        _constant(self.schema_version, SCHEMA_VERSION, "schema_version")
        if not isinstance(self.audio, DetectedSpeechAudio):
            raise ValueError("audio must be DetectedSpeechAudio")
        if not isinstance(self.intervals, tuple):
            raise ValueError("intervals must be a tuple")
        previous_end = 0
        for interval in self.intervals:
            if not isinstance(interval, DetectedSpeechIntervalRecord):
                raise ValueError("intervals must contain DetectedSpeechIntervalRecord values")
            if interval.start_sample < previous_end:
                raise ValueError("intervals must be ordered and disjoint")
            if interval.end_sample > self.audio.total_samples:
                raise ValueError("interval must be within audio bounds")
            previous_end = interval.end_sample


def encode_detected_speech_intervals(document: DetectedSpeechIntervalsDocument) -> bytes:
    """Encode a validated document as compact UTF-8 JSON and one LF."""
    if not isinstance(document, DetectedSpeechIntervalsDocument):
        raise ValueError("document must be DetectedSpeechIntervalsDocument")
    document.__post_init__()
    audio = document.audio
    payload = {
        "schema_version": document.schema_version,
        "audio": {
            "path": audio.path,
            "sample_rate_hz": audio.sample_rate_hz,
            "channels": audio.channels,
            "sample_format": audio.sample_format,
            "total_samples": audio.total_samples,
        },
        "intervals": [
            {"start_sample": interval.start_sample, "end_sample": interval.end_sample}
            for interval in document.intervals
        ],
    }
    return (json.dumps(payload, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")


def _closed_object(value: object, fields: frozenset[str], context: str) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError(f"{context} must be an object")
    result = {str(key): item for key, item in value.items()}
    if frozenset(result) != fields:
        raise ValueError(f"{context} fields must be exactly {sorted(fields)}")
    return result


def _string(value: object, context: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{context} must be a string")
    return value


def decode_detected_speech_intervals(payload: str | bytes) -> DetectedSpeechIntervalsDocument:
    """Decode the closed version-1 document and validate sample relationships."""
    try:
        decoded: object = json.loads(payload)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("detected intervals must be valid UTF-8 JSON") from error
    root = _closed_object(decoded, frozenset({"schema_version", "audio", "intervals"}), "root")
    audio = _closed_object(
        root["audio"],
        frozenset({"path", "sample_rate_hz", "channels", "sample_format", "total_samples"}),
        "audio",
    )
    intervals = root["intervals"]
    if not isinstance(intervals, list):
        raise ValueError("intervals must be an array")
    records: list[DetectedSpeechIntervalRecord] = []
    for value in intervals:
        record = _closed_object(value, frozenset({"start_sample", "end_sample"}), "interval")
        records.append(DetectedSpeechIntervalRecord(
            _integer(record["start_sample"], "start_sample"),
            _integer(record["end_sample"], "end_sample"),
        ))
    return DetectedSpeechIntervalsDocument(
        schema_version=_integer(root["schema_version"], "schema_version"),
        audio=DetectedSpeechAudio(
            total_samples=_integer(audio["total_samples"], "audio.total_samples"),
            path=_string(audio["path"], "audio.path"),
            sample_rate_hz=_integer(audio["sample_rate_hz"], "audio.sample_rate_hz"),
            channels=_integer(audio["channels"], "audio.channels"),
            sample_format=_string(audio["sample_format"], "audio.sample_format"),
        ),
        intervals=tuple(records),
    )
