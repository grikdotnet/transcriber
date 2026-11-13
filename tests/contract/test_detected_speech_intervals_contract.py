import json
import re
from pathlib import Path

from transcriber.protocol.detected_speech_intervals import (
    decode_detected_speech_intervals, encode_detected_speech_intervals,
)

CONTRACTS = Path(__file__).resolve().parents[2] / "specs/006-speech-segmentation/contracts"


def test_published_example_matches_schema_and_codec():
    schema = json.loads((CONTRACTS / "detected-speech-intervals.schema.json").read_text())
    example = re.search(r"```json\n(.*?)\n```", (CONTRACTS / "artifacts.md").read_text(), re.S)[1]
    value = json.loads(example)
    assert set(value) == set(schema["required"])
    assert schema["additionalProperties"] is False
    assert value["schema_version"] == schema["properties"]["schema_version"]["const"]
    audio_schema = schema["properties"]["audio"]
    assert set(value["audio"]) == set(audio_schema["required"])
    assert audio_schema["additionalProperties"] is False
    for field, definition in audio_schema["properties"].items():
        if "const" in definition:
            assert value["audio"][field] == definition["const"]
    record_schema = schema["properties"]["intervals"]["items"]
    assert record_schema["additionalProperties"] is False
    assert all(set(record) == set(record_schema["required"]) for record in value["intervals"])
    assert encode_detected_speech_intervals(decode_detected_speech_intervals(example)) == (example + "\n").encode()
