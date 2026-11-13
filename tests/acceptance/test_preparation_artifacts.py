from __future__ import annotations

import json
from pathlib import Path

import pytest

from tests.support.audio import make_pcm, make_pcm_wav
from transcriber.composition import application
from transcriber.controller import cli
from transcriber.domain.manifest import decode_manifest
from transcriber.infrastructure.wave_files import WaveFileReader, WaveMetadata
from transcriber.protocol.detected_speech_intervals import decode_detected_speech_intervals
from transcriber.protocol.firered_probabilities import (
    FireRedProbabilityDocument,
    decode_probability_document,
)


@pytest.mark.parametrize(
    ("case", "probabilities", "options", "expected_intervals", "expected_segments"),
    [
        ("one", (0.0,) * 20 + (1.0,) * 100 + (0.0,) * 30, [], ((3040, 19360),), ((0, 24000),)),
        # Custom settings force two groups; each requests 3200 samples of the same
        # 3840-sample silence. The resulting WAVs share exactly 2560 samples.
        (
            "many",
            (0.0,) * 30 + (1.0,) * 160 + (0.0,) * 24 + (1.0,) * 160 + (0.0,) * 30,
            ["--smoothing-window-frames", "1", "--hard-gap-ms", "0", "--padding-ms", "200"],
            ((4800, 30400), (34240, 59840)),
            ((1600, 33600), (31040, 63040)),
        ),
        ("silent", (0.0,) * 60, [], (), ()),
        (
            "custom",
            (0.0,) * 20 + (0.6,) * 10 + (0.0,) * 30,
            [
                "--smoothing-window-frames",
                "1",
                "--speech-threshold",
                "0.5",
                "--min-speech-ms",
                "100",
                "--min-silence-ms",
                "100",
                "--min-segment-ms",
                "1",
                "--padding-ms",
                "0",
            ],
            ((3200, 4800),),
            ((3200, 4800),),
        ),
    ],
)
def test_normal_cli_composition_publishes_exact_artifacts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    case: str,
    probabilities: tuple[float, ...],
    options: list[str],
    expected_intervals: tuple[tuple[int, int], ...],
    expected_segments: tuple[tuple[int, int], ...],
) -> None:
    total_samples = len(probabilities) * 160
    samples = tuple((sample % 65536) - 32768 for sample in range(total_samples))
    source = make_pcm_wav(tmp_path / "source.wav", samples)
    task = tmp_path / case

    class ControlledFfmpeg:
        def validate(self, path: Path) -> None:
            assert path == source

        def extract(self, path: Path, destination: Path) -> None:
            assert path == source
            destination.write_bytes(source.read_bytes())

    class ControlledVad:
        def __init__(self, *args: object) -> None:
            pass

        def run(self, path: Path) -> FireRedProbabilityDocument:
            assert path == task / "prepared.wav"
            return decode_probability_document(
                json.dumps(
                    {
                        "schema_version": 1,
                        "audio": {
                            "sample_rate_hz": 16000,
                            "channels": 1,
                            "sample_format": "pcm_s16le",
                            "total_samples": total_samples,
                        },
                        "frames": {
                            "frame_length_samples": 400,
                            "frame_shift_samples": 160,
                            "frame_count": len(probabilities),
                            "probabilities": probabilities,
                        },
                    }
                )
            )

    dependencies = application.build_media_dependencies()
    monkeypatch.setattr(
        application,
        "build_media_dependencies",
        lambda: application.MediaDependencies(
            dependencies.process_runner,
            ControlledFfmpeg(),
            dependencies.work_directory,
            dependencies.atomic_file_writer,
        ),
    )
    monkeypatch.setattr(application, "FireRedNcnnProcess", ControlledVad)

    assert cli.main([str(source), str(task), *options]) == 0
    captured = capsys.readouterr()
    assert captured.err == ""
    assert captured.out.splitlines() == [
        f"task_work_directory={task}",
        f"canonical_audio={task / 'prepared.wav'}",
        f"manifest={task / 'manifest.json'}",
        f"detected_speech_intervals={task / 'detected-speech-intervals.json'}",
        f"segment_count={len(expected_segments)}",
    ]
    assert {path.name for path in task.iterdir()} == {
        "prepared.wav",
        "detected-speech-intervals.json",
        "manifest.json",
        "segments",
    }
    manifest = decode_manifest((task / "manifest.json").read_bytes())
    detected = decode_detected_speech_intervals(
        (task / "detected-speech-intervals.json").read_bytes()
    )
    assert (
        json.loads((task / "manifest.json").read_bytes())["audio"]
        == json.loads((task / "detected-speech-intervals.json").read_bytes())["audio"]
    )
    assert (
        tuple((item.start_sample, item.end_sample) for item in detected.intervals)
        == expected_intervals
    )
    assert (
        tuple((item.start_sample, item.end_sample) for item in manifest.segments)
        == expected_segments
    )
    assert {path.name for path in (task / "segments").iterdir()} == {
        Path(item.path).name for item in manifest.segments
    }
    for item in manifest.segments:
        reader = WaveFileReader(task / item.path)
        assert reader.metadata == WaveMetadata(item.duration_samples, 16000, 1, 2, "NONE")
        assert reader.read_frames(start_sample=0, end_sample=item.duration_samples) == make_pcm(
            samples[item.start_sample : item.end_sample]
        )
    for interval in detected.intervals:
        assert (
            sum(
                item.start_sample <= interval.start_sample
                and item.end_sample >= interval.end_sample
                for item in manifest.segments
            )
            == 1
        )
    for left, right in zip(manifest.segments, manifest.segments[1:]):
        if right.start_sample < left.end_sample:
            assert all(
                interval.end_sample <= right.start_sample
                or interval.start_sample >= left.end_sample
                for interval in detected.intervals
            )
