"""Command-line boundary for local media preparation."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from pathlib import Path

from transcriber.composition.application import build_application
from transcriber.protocol.cli import PrepareCommand, PrepareFailure, PrepareSuccess
from transcriber.protocol.segmentation import SegmentationSettings


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="transcriber-prepare")
    parser.add_argument("source_media", metavar="SOURCE_MEDIA")
    parser.add_argument("task_work_directory", metavar="TASK_WORK_DIRECTORY")
    defaults = SegmentationSettings()
    for name in (
        "smoothing_window_frames",
        "min_speech_ms",
        "min_silence_ms",
        "hard_gap_ms",
        "single_segment_max_span_ms",
        "single_segment_max_speech_ms",
        "preferred_segment_ms",
        "min_segment_ms",
        "padding_ms",
    ):
        parser.add_argument(
            "--" + name.replace("_", "-"),
            type=int,
            default=getattr(defaults, name),
            help=f"{name.replace('_', ' ')} (default: %(default)s)",
        )
    parser.add_argument(
        "--speech-threshold",
        type=float,
        default=defaults.speech_threshold,
        help="inclusive speech probability threshold (default: %(default)s)",
    )
    for name in ("shortfall_weight", "excess_weight", "pause_weight"):
        parser.add_argument(
            "--" + name.replace("_", "-"),
            type=_decimal_weight,
            default=getattr(defaults, name),
            help=f"{name.replace('_', ' ')} (default: %(default)s)",
        )
    return parser


def _decimal_weight(value: str) -> Decimal:
    try:
        return Decimal(value)
    except InvalidOperation as error:
        raise argparse.ArgumentTypeError("weight must be a decimal") from error


def _parse_command(arguments: Sequence[str] | None) -> tuple[PrepareCommand | None, int]:
    parser = _parser()
    try:
        namespace = parser.parse_args(arguments)
        command = PrepareCommand(
            source_media=Path(namespace.source_media).resolve(),
            task_work_directory=Path(namespace.task_work_directory).resolve(),
            segmentation=SegmentationSettings(
                **{
                    name: getattr(namespace, name)
                    for name in SegmentationSettings.__dataclass_fields__
                }
            ),
        )
    except SystemExit as error:
        return None, _system_exit_status(error)
    except (TypeError, ValueError) as error:
        return None, _argument_error_status(parser, str(error))
    return command, 0


def _system_exit_status(error: SystemExit) -> int:
    return error.code if isinstance(error.code, int) else 2


def _argument_error_status(parser: argparse.ArgumentParser, message: str) -> int:
    try:
        parser.error(message)
    except SystemExit as error:
        return _system_exit_status(error)


def _render_success(result: PrepareSuccess) -> None:
    sys.stdout.write(
        f"task_work_directory={result.task_work_directory}\n"
        f"canonical_audio={result.canonical_audio}\n"
        f"manifest={result.manifest}\n"
        f"detected_speech_intervals={result.detected_speech_intervals}\n"
        f"segment_count={result.segment_count}\n"
    )


def _render_failure(result: PrepareFailure) -> None:
    prefix = f"ERROR [{result.stage}]: "
    first_line = result.message.splitlines()[0].strip()
    maximum_message_length = 1_023 - len(prefix)
    sys.stderr.write(prefix + first_line[:maximum_message_length] + "\n")


def main(arguments: Sequence[str] | None = None) -> int:
    """Run the CLI and return its documented process status."""
    command, status = _parse_command(arguments)
    if command is None:
        return status

    result = build_application().prepare(command)
    if isinstance(result, PrepareSuccess):
        _render_success(result)
        return 0
    _render_failure(result)
    return 1
