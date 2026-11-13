from __future__ import annotations

import json
from pathlib import Path

from transcriber.domain.manifest import (
    ManifestAudio,
    ManifestSegment,
    SegmentManifest,
    decode_manifest,
    encode_manifest,
)

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]


def test_empty_manifest_matches_checked_in_schema_shape() -> None:
    schema = json.loads(
        (
            REPOSITORY_ROOT
            / "specs/001-audio-segmentation-middleware/contracts/manifest.schema.json"
        ).read_text(encoding="utf-8")
    )
    payload = json.loads(encode_manifest(SegmentManifest(1, ManifestAudio(0), ())))

    assert set(payload) == set(schema["required"])
    assert payload["schema_version"] == schema["properties"]["schema_version"]["const"]
    assert set(payload["audio"]) == set(schema["properties"]["audio"]["required"])
    assert payload["segments"] == []


def test_shared_padding_manifest_preserves_order_paths_and_coordinates() -> None:
    manifest = SegmentManifest(
        1,
        ManifestAudio(80000),
        (
            ManifestSegment(0, 6800, 38800, 32000, "segments/segment-0000.wav"),
            ManifestSegment(1, 36240, 68240, 32000, "segments/segment-0001.wav"),
        ),
    )
    assert decode_manifest(encode_manifest(manifest)) == manifest
