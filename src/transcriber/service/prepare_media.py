"""Preparation workflow orchestration across the local integration boundaries."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from enum import Enum, auto
from pathlib import Path
from typing import cast

from transcriber.domain.audio import CanonicalAudio
from transcriber.domain.manifest import ManifestAudio, ManifestSegment, SegmentManifest
from transcriber.domain.segments import FinalSpeechSegment, SampleInterval, convert_sample_intervals
from transcriber.infrastructure.ffmpeg import FfmpegBoundary
from transcriber.infrastructure.filesystem import ArtifactPublisherBoundary, WorkDirectoryBoundary
from transcriber.infrastructure.firered_ncnn import VadBoundary
from transcriber.infrastructure.wave_files import SegmentWriterBoundary, WaveMetadata
from transcriber.protocol.cli import FailureStage, PrepareCommand, PrepareFailure, PrepareSuccess
from transcriber.protocol.detected_speech_intervals import (
    DetectedSpeechAudio,
    DetectedSpeechIntervalRecord,
    DetectedSpeechIntervalsDocument,
)
from transcriber.protocol.firered_probabilities import FireRedProbabilityDocument
from transcriber.protocol.segmentation import SegmentationSettings


class PreparationStage(Enum):
    """Closed lifecycle for one preparation attempt."""

    ARGUMENTS_VALIDATED = auto()
    MEDIA_VALIDATED = auto()
    WORK_DIRECTORY_CREATED = auto()
    AUDIO_EXTRACTED = auto()
    VAD_INFERRED = auto()
    SPEECH_DETECTED = auto()
    INTERVALS_VALIDATED = auto()
    SPEECH_SEGMENTS_PLANNED = auto()
    ARTIFACTS_ENCODED = auto()
    INTERVALS_PUBLISHED = auto()
    SEGMENTS_CREATED = auto()
    MANIFEST_PUBLISHED = auto()
    SUCCEEDED = auto()
    FAILED = auto()


ManifestEncoder = Callable[[SegmentManifest], bytes]
SegmentWriterFactory = Callable[[Path], SegmentWriterBoundary]


class PrepareMedia:
    """Coordinate the complete preparation use case in lifecycle order."""

    def __init__(
        self,
        *,
        ffmpeg: FfmpegBoundary,
        work_directory: WorkDirectoryBoundary,
        vad: VadBoundary[FireRedProbabilityDocument],
        detector: Callable[
            [Sequence[float], int, SegmentationSettings], tuple[SampleInterval, ...]
        ],
        planner: Callable[
            [tuple[SampleInterval, ...], CanonicalAudio, SegmentationSettings],
            tuple[FinalSpeechSegment, ...],
        ],
        interval_encoder: Callable[[DetectedSpeechIntervalsDocument], bytes],
        manifest_encoder: ManifestEncoder,
        segment_writer_factory: SegmentWriterFactory,
        artifact_publisher: ArtifactPublisherBoundary,
    ) -> None:
        self._ffmpeg = ffmpeg
        self._work_directory = work_directory
        self._vad = vad
        self._detector = detector
        self._planner = planner
        self._interval_encoder = interval_encoder
        self._manifest_encoder = manifest_encoder
        self._segment_writer_factory = segment_writer_factory
        self._artifact_publisher = artifact_publisher
        self.stage = PreparationStage.ARGUMENTS_VALIDATED

    def prepare(self, command: PrepareCommand) -> PrepareSuccess | PrepareFailure:
        """Prepare artifacts, returning a closed result rather than leaking exceptions."""
        prepared = command.task_work_directory / "prepared.wav"
        manifest_path = command.task_work_directory / "manifest.json"
        interval_path = command.task_work_directory / "detected-speech-intervals.json"
        try:
            self._ffmpeg.validate(command.source_media)
            self.stage = PreparationStage.MEDIA_VALIDATED

            self._work_directory.create(command.task_work_directory)
            self.stage = PreparationStage.WORK_DIRECTORY_CREATED

            self._ffmpeg.extract(command.source_media, prepared)
            self.stage = PreparationStage.AUDIO_EXTRACTED

            probability_document = self._vad.run(prepared)
            self.stage = PreparationStage.VAD_INFERRED

            intervals = self._detector(
                probability_document.frames.probabilities,
                probability_document.audio.total_samples,
                command.segmentation,
            )
            self.stage = PreparationStage.SPEECH_DETECTED
            audio = CanonicalAudio(probability_document.audio.total_samples)
            try:
                convert_sample_intervals(intervals, audio)
                if any(
                    left.end_sample > right.start_sample
                    for left, right in zip(intervals, intervals[1:], strict=False)
                ):
                    raise ValueError("detected intervals must be disjoint")
            except (TypeError, ValueError) as error:
                raise _WorkflowFailure(
                    "interval-validation", prepared, "validate-intervals"
                ) from error
            self.stage = PreparationStage.INTERVALS_VALIDATED
            segments = self._planner(intervals, audio, command.segmentation)
            self.stage = PreparationStage.SPEECH_SEGMENTS_PLANNED

            manifest = SegmentManifest(
                schema_version=1,
                audio=ManifestAudio(total_samples=probability_document.audio.total_samples),
                segments=tuple(
                    ManifestSegment(
                        index=segment.index,
                        start_sample=segment.start_sample,
                        end_sample=segment.end_sample,
                        duration_samples=segment.duration_samples,
                        path=f"segments/segment-{segment.index:04d}.wav",
                    )
                    for segment in segments
                ),
            )
            try:
                encoded_manifest = self._manifest_encoder(manifest)
            except Exception as error:
                raise _WorkflowFailure(
                    "manifest", manifest_path, str(getattr(error, "operation", "encode-manifest"))
                ) from error
            try:
                interval_document = DetectedSpeechIntervalsDocument(
                    schema_version=1,
                    audio=DetectedSpeechAudio(
                        total_samples=manifest.audio.total_samples,
                        path=manifest.audio.path,
                        sample_rate_hz=manifest.audio.sample_rate_hz,
                        channels=manifest.audio.channels,
                        sample_format=manifest.audio.sample_format,
                    ),
                    intervals=tuple(
                        DetectedSpeechIntervalRecord(item.start_sample, item.end_sample)
                        for item in intervals
                    ),
                )
                encoded_intervals = self._interval_encoder(interval_document)
            except Exception as error:
                raise _WorkflowFailure(
                    "detected-intervals",
                    interval_path,
                    str(getattr(error, "operation", "encode-intervals")),
                ) from error
            self.stage = PreparationStage.ARTIFACTS_ENCODED
            self._publish(interval_path, encoded_intervals, "detected-intervals")
            self.stage = PreparationStage.INTERVALS_PUBLISHED

            if segments:
                writer = self._segment_writer_factory(prepared)
                for segment, record in zip(segments, manifest.segments, strict=True):
                    segment_path = command.task_work_directory / record.path
                    try:
                        metadata = writer.write(
                            segment_path,
                            start_sample=segment.start_sample,
                            end_sample=segment.end_sample,
                        )
                    except Exception as error:
                        raise _WorkflowFailure(
                            "segment-files",
                            segment_path,
                            str(getattr(error, "operation", "write-segment")),
                        ) from error
                    if not _matches_segment(metadata, segment.duration_samples):
                        raise _WorkflowFailure("segment-files", segment_path, "verify-segment")
            self.stage = PreparationStage.SEGMENTS_CREATED

            self._publish(manifest_path, encoded_manifest, "manifest")
            self.stage = PreparationStage.MANIFEST_PUBLISHED
            result = PrepareSuccess(
                task_work_directory=command.task_work_directory,
                canonical_audio=prepared,
                manifest=manifest_path,
                segment_count=len(segments),
                detected_speech_intervals=interval_path,
            )
            self.stage = PreparationStage.SUCCEEDED
            return result
        except Exception as error:
            failed_after = self.stage
            self.stage = PreparationStage.FAILED
            return _failure_result(error, failed_after, prepared, manifest_path)

    def _publish(self, path: Path, content: bytes, stage: FailureStage) -> None:
        try:
            self._artifact_publisher.write(path, content)
        except Exception as error:
            raise _WorkflowFailure(
                stage, path, str(getattr(error, "operation", "atomic-publish"))
            ) from error


class _WorkflowFailure(RuntimeError):
    def __init__(self, stage: FailureStage, path: Path, operation: str) -> None:
        self.stage = stage
        self.path = path
        self.operation = operation
        super().__init__(f"{operation}: {path}")


def _matches_segment(metadata: WaveMetadata, duration_samples: int) -> bool:
    return (
        metadata.frame_count == duration_samples
        and metadata.sample_rate_hz == 16_000
        and metadata.channel_count == 1
        and metadata.sample_width_bytes == 2
        and metadata.compression_type == "NONE"
    )


def _failure_result(
    error: Exception,
    failed_after: PreparationStage,
    prepared: Path,
    manifest_path: Path,
) -> PrepareFailure:
    raw_stage = getattr(error, "stage", None)
    operation = str(getattr(error, "operation", type(error).__name__))
    path = Path(getattr(error, "path", prepared))

    if raw_stage == "speech-detection":
        status = getattr(error, "status", None)
        if operation == "start-provider":
            stage: FailureStage = "ncnn-runtime"
        elif status == 4:
            stage = "firered-model"
        else:
            stage = "vad-inference"
    elif raw_stage == "manifest-creation":
        stage = "manifest"
        path = manifest_path
    elif raw_stage in {
        "source-media",
        "task-directory",
        "audio-extraction",
        "firered-model",
        "ncnn-runtime",
        "vad-inference",
        "vad-postprocessing",
        "interval-validation",
        "manifest",
        "segment-planning",
        "detected-intervals",
        "segment-files",
    }:
        stage = cast(FailureStage, raw_stage)
    elif isinstance(error, _WorkflowFailure):
        stage = error.stage
    else:
        # The active lifecycle gives errors from collaborators without their own
        # wire label a stable public stage.
        stage = cast(
            FailureStage,
            {
                PreparationStage.ARGUMENTS_VALIDATED: "source-media",
                PreparationStage.MEDIA_VALIDATED: "task-directory",
                PreparationStage.WORK_DIRECTORY_CREATED: "audio-extraction",
                PreparationStage.AUDIO_EXTRACTED: "vad-inference",
                PreparationStage.VAD_INFERRED: "vad-postprocessing",
                PreparationStage.INTERVALS_VALIDATED: "segment-planning",
                PreparationStage.SPEECH_SEGMENTS_PLANNED: "manifest",
                PreparationStage.INTERVALS_PUBLISHED: "segment-files",
                PreparationStage.ARTIFACTS_ENCODED: "segment-files",
                PreparationStage.SEGMENTS_CREATED: "manifest",
            }.get(failed_after, "vad-inference"),
        )

    return PrepareFailure(stage=stage, message=f"{operation}: {path}")
