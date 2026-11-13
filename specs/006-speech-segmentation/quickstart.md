# Validation Guide for Speech Segmentation

Use the task-focused commands during implementation and the final gates after assembling the accepted work items in [plan.md](plan.md), from the repository root. A successful integrated run already includes the focused suites; rerun focused checks only for new changes or failures. Use the supported Python 3.12 environment and the existing project dependencies.

## Setup and task-focused controlled tests

```bash
uv sync --frozen
# T1: settings/codec validation; schema/example agreement
.venv/bin/python -m pytest tests/unit/protocol/test_segmentation.py tests/unit/protocol/test_detected_speech_intervals.py tests/contract/test_detected_speech_intervals_contract.py
# T2/T3: algorithm decisions and range contracts
.venv/bin/python -m pytest tests/unit/domain/test_speech_detection.py tests/unit/domain/test_segment_planning.py tests/unit/domain/test_segments.py tests/unit/domain/test_manifest.py tests/contract/test_manifest_contract.py
# T4: CLI mapping/help and representative validation before side effects
.venv/bin/python -m pytest tests/unit/protocol/test_cli.py tests/unit/controller/test_cli.py tests/contract/test_cli_contract.py
# T5: pipeline/artifacts; include affected documentation contracts
.venv/bin/python -m pytest tests/unit/service/test_prepare_media.py tests/unit/composition/test_application.py tests/integration/infrastructure/test_wave_files.py tests/integration/infrastructure/test_filesystem.py tests/acceptance/test_preparation_artifacts.py tests/architecture
# T6: consumer compatibility; can run after T3 alongside T5
.venv/bin/python -m pytest tests/acceptance/test_asr_workflow.py tests/unit/service/test_recognize_segments.py tests/integration/infrastructure/test_asr_task_files.py tests/unit/domain/test_diarization_mask.py tests/unit/service/test_diarize_audio.py
```

Expected outcomes include default/custom configuration, exact detected intervals, globally minimum costs with deterministic ties, independently reusable silence padding, both JSON artifacts, exact segment WAV contents, silence-only empty output, and artifact-specific failures. The new synthetic acceptance file supplies controlled extraction/probabilities while exercising real algorithms, writers and CLI composition. These checks run without native inference.

## Final integrated checks

```bash
.venv/bin/python -m pytest -m 'not real_vad and not real_asr and not real_diarization'
.venv/bin/python -m ruff check src
.venv/bin/python -m mypy src
```

The integrated pytest run includes architecture rules, existing ASR/diarization regressions, shared-padding compatibility and installed CLI behavior. Run a single combined check after accepted work items have been assembled. Revisit focused checks when new changes or failures justify another run.

## Optional manual default native preparation

The following manual CLI scenarios are useful for inspection and are not additional mandatory execution passes after successful automated gates. Required local inputs include the existing bundled FFmpeg, native VAD runner, supplied FireRedVAD model assets and `fixtures/sample/prepared.wav`. Run native inference outside the sandbox when GPU access is involved so Metal is accessible.

```bash
validation_root=$(mktemp -d /tmp/transcriber-006.XXXXXX)
.venv/bin/transcriber-prepare fixtures/sample/prepared.wav "$validation_root/default"
```

Expected status is 0. Success output includes absolute paths to `prepared.wav`, `manifest.json` and `detected-speech-intervals.json`, plus the task directory and segment count. The task contains a `segments/` directory with exactly the WAVs referenced by the manifest. The detected intervals preserve the first phase, and the manifest records padded ranges for ASR. See [contracts/artifacts.md](contracts/artifacts.md).

## Optional manual custom settings

```bash
.venv/bin/transcriber-prepare fixtures/sample/prepared.wav "$validation_root/custom" \
  --smoothing-window-frames 7 \
  --speech-threshold 0.35 \
  --min-speech-ms 120 \
  --min-silence-ms 300 \
  --hard-gap-ms 4500 \
  --single-segment-max-span-ms 6000 \
  --single-segment-max-speech-ms 2500 \
  --preferred-segment-ms 12000 \
  --min-segment-ms 2200 \
  --shortfall-weight 12.5 \
  --excess-weight 0.75 \
  --pause-weight 2 \
  --padding-ms 80
```

Expected status is 0 with the same artifact contract. Domain tests establish the exact effect of each value. Native output is inspected for adaptation and artifact invariants, with no assumption that a particular fixture must change its segment count.

## Optional manual usage validation

```bash
.venv/bin/transcriber-prepare fixtures/sample/prepared.wav "$validation_root/invalid" --min-speech-ms 0
.venv/bin/transcriber-prepare fixtures/sample/prepared.wav "$validation_root/legacy" --max-segment-duration-seconds 30
.venv/bin/transcriber-prepare --help
```

The first two invocations return status 2 and leave their task directories absent. Help returns status 0 and lists the options/defaults in [contracts/cli.md](contracts/cli.md). Installed CLI tests also exercise these outcomes from a non-repository working directory.

## Real VAD integration gate

```bash
.venv/bin/python -m pytest tests/acceptance/test_sample_workflow.py --real-vad-required
```

The Orchestrator runs this gate once after accepted tasks are assembled; T5 owns assertion adaptations. Run this command with outside-sandbox permission for GPU inference. Required mode reports missing provider/assets as a failure. When prerequisites are present, the workflow creates both JSON artifacts and the complete segment folder and verifies their relationships. The non-frame-aligned recording case verifies exact bounds without requiring the last detected interval to reach the recording edge. The reference manifest comparison remains diagnostic.
