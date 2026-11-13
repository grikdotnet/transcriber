"""Typed wire contracts shared by the CLI controller and preparation service."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, Literal

from transcriber.protocol.segmentation import SegmentationSettings

type FailureStage = Literal[
    "source-media",
    "task-directory",
    "audio-extraction",
    "firered-model",
    "ncnn-runtime",
    "vad-inference",
    "vad-postprocessing",
    "interval-validation",
    "segment-planning",
    "detected-intervals",
    "manifest",
    "segment-files",
]

FAILURE_STAGES: Final[frozenset[FailureStage]] = frozenset(
    {
        "source-media",
        "task-directory",
        "audio-extraction",
        "firered-model",
        "ncnn-runtime",
        "vad-inference",
        "vad-postprocessing",
        "interval-validation",
        "segment-planning",
        "detected-intervals",
        "manifest",
        "segment-files",
    }
)


def _require_absolute_path(value: Path, field_name: str) -> None:
    if not isinstance(value, Path):
        raise TypeError(f"{field_name} must be a Path")
    if not value.is_absolute():
        raise ValueError(f"{field_name} must be an absolute path")


@dataclass(frozen=True, slots=True)
class PrepareCommand:
    """Validated command passed from the CLI boundary to the service."""

    source_media: Path
    task_work_directory: Path
    segmentation: SegmentationSettings = field(default_factory=SegmentationSettings)

    def __post_init__(self) -> None:
        _require_absolute_path(self.source_media, "source media")
        _require_absolute_path(self.task_work_directory, "task work directory")
        if not isinstance(self.segmentation, SegmentationSettings):
            raise TypeError("segmentation must be SegmentationSettings")


@dataclass(frozen=True, slots=True)
class PrepareSuccess:
    """Successful preparation result rendered by the CLI controller."""

    task_work_directory: Path
    canonical_audio: Path
    manifest: Path
    detected_speech_intervals: Path
    segment_count: int

    def __post_init__(self) -> None:
        _require_absolute_path(self.task_work_directory, "task work directory")
        _require_absolute_path(self.canonical_audio, "canonical audio")
        _require_absolute_path(self.manifest, "manifest")
        _require_absolute_path(self.detected_speech_intervals, "detected speech intervals")
        if self.detected_speech_intervals != (
            self.task_work_directory / "detected-speech-intervals.json"
        ):
            raise ValueError(
                "detected speech intervals must be "
                "task_work_directory/detected-speech-intervals.json"
            )
        if self.canonical_audio != self.task_work_directory / "prepared.wav":
            raise ValueError("canonical audio must be task_work_directory/prepared.wav")
        if self.manifest != self.task_work_directory / "manifest.json":
            raise ValueError("manifest must be task_work_directory/manifest.json")
        if isinstance(self.segment_count, bool) or not isinstance(self.segment_count, int):
            raise TypeError("segment count must be an integer")
        if self.segment_count < 0:
            raise ValueError("segment count must be non-negative")


@dataclass(frozen=True, slots=True)
class PrepareFailure:
    """Actionable runtime failure rendered by the CLI controller."""

    stage: FailureStage
    message: str

    def __post_init__(self) -> None:
        if self.stage not in FAILURE_STAGES:
            raise ValueError(f"unsupported failure stage: {self.stage}")
        if not isinstance(self.message, str):
            raise TypeError("failure message must be a string")
        if not self.message.strip():
            raise ValueError("failure message must be non-empty")
