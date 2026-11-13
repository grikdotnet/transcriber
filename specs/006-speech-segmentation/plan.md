# Implementation Plan: Two-phase Speech Segmentation

**Branch** — `006-speech-segmentation`
**Date** — 2026-11-13
**Specification** — [spec.md](spec.md)

## Summary

Replace the upstream postprocessor with pure speech detection followed by grouping, minimum-cost partitioning, and independent silence padding. Persist the exact Detected Speech Intervals and create all padded segment WAVs and the Segment Manifest in the preparation invocation. Expose the algorithm's major constants through one validated settings value populated by CLI options. Keep sample coordinates authoritative across preparation artifacts and later alignment.

## Technical Context

| Area | Design |
| --- | --- |
| Language/version | Python >=3.12,<3.13, matching `pyproject.toml` |
| Dependencies | Existing dataclasses, Decimal, JSON, pathlib, wave and pytest. Existing native FireRedVAD probability provider supplies inputs. |
| Storage | Local task directory containing `prepared.wav`, `detected-speech-intervals.json`, `manifest.json`, and `segments/segment-NNNN.wav` |
| Testing | pytest 9.0.2, ruff 0.15.5, mypy 1.19.1, existing layer checks and controlled probability/PCM fixtures |
| Platform/project | Local/offline Python CLI on the current macOS environment with the existing bundled tools |
| Performance | Centered smoothing and interval detection take linear time in probability count. Per-group planning takes quadratic time in interval count and linear auxiliary storage using prefix sums and suffix DP. Audio is sliced using the existing reader/writer. |
| Constraints | 16 kHz Canonical Audio, 160-sample frame step, integer sample ranges, deterministic exact costs and ties, padding overlap restricted to no-speech gaps |
| Scope | Preparation entry point, its settings and artifacts, overlap acceptance in manifest validation, and consumer regression coverage |

Research decisions and repository evidence are in [research.md](research.md). Entity fields, validation, relationships, and lifecycle are in [data-model.md](data-model.md). Public CLI/configuration and artifact contracts are in [contracts/cli.md](contracts/cli.md) and [contracts/artifacts.md](contracts/artifacts.md).

## Assumptions

- CLI options are the user-facing configuration mechanism. Every invocation creates a fresh settings value with the documented defaults, and direct callers can construct the same Protocol value.
- Detection's minimum speech and closing silence durations round up to complete 10 ms decision steps. All Phase 2 durations convert exactly from whole milliseconds to samples by multiplication by 16.
- `single_segment_max_speech_ms` controls the speech-total shortcut. `min_segment_ms` independently controls detected-speech shortfall cost and full-span padding target. Equal default values do not couple these settings.
- Native inference returns the public probability document. Controlled fixtures establish the custom algorithm's expected decisions. Native integration tests check adaptation and artifact invariants.
- Existing task directories remain readable by ASR and diarization through the manifest API. New preparation outputs include the interval artifact. ASR recognition and diarization masking use the manifest and WAVs, and the later alignment workflow consumes detected intervals.
- Shared silence is measured from the unpadded boundaries. Both neighbors may use all of the same gap. A segment's padding stops at the next detected speech boundary or recording edge.
- Runtime WAV verification uses the existing reopened metadata. Acceptance tests additionally compare exact PCM payloads. The spec's exact-audio requirement is an output property.
- Work-directory creation is exclusive. Failure can leave partial artifacts with a terminal failure result, while the final manifest is published after interval publication and all segment-file checks.

**Non-goals** — Forced Alignment iteration implementation, ASR decoding changes, native feature extraction/inference changes, new model assets, GPU provisioning, and new dependencies.

## Constitution Check

**Before Phase 0 — PASS.** The work traces to specification 006 and the configuration request. The design requires tests before each behavioral change, classifies changed entities below, retains the existing layer dependency table, and separates independent files for parallel work. Requested settings provide the configuration scope allowed by simplicity and scope traceability.

**Planning Architecture Gate — PASS.** New document codecs and settings belong to Protocol. Domain depends on Protocol and Domain only. Infrastructure receives bytes, paths, generic decoded values, or primitive sample indexes. Preparation I/O interfaces move into the Infrastructure modules owning their implementations. Existing Domain manifest invariants change through their current public API. Existing manifest codec entry points are reused without introducing a new mixed-layer package.

**After Phase 1 — PASS.** The settings, conversion rules, exact-cost comparison, sample-coordinate artifacts, publication order, failures, and consumer compatibility agree across this plan and the contracts. All research questions are resolved. Tasks specify fresh Worker/Validator pairs, dependencies, acceptance, and deterministic checks. No constitution exception is required.

## Project Structure

```text
specs/006-speech-segmentation/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
└── contracts/
    ├── cli.md
    ├── artifacts.md
    └── detected-speech-intervals.schema.json

src/transcriber/
├── protocol/{cli,segmentation,detected_speech_intervals}.py
├── domain/{speech_detection,segment_planning,segments,manifest}.py
├── infrastructure/{ffmpeg,filesystem,firered_ncnn,wave_files}.py
├── service/prepare_media.py
├── composition/application.py
└── controller/cli.py

tests/
├── unit/{protocol,domain,service,controller,composition}/
├── contract/
├── integration/infrastructure/
├── acceptance/{test_preparation_artifacts,test_sample_workflow,test_asr_workflow}.py
└── architecture/test_layer_dependencies.py
```

Retire `infrastructure/firered_postprocessing.py` once the preparation path uses the new domain functions. Keep pinned third-party sources as vendored artifacts. Update current CLI examples in `README.md` and `docs/cli.md`. The later task-generation workflow can expand the work items below into `tasks.md`.

## Entities, architectural layers, and relationships

| Entity or functions | Layer and file | Responsibility |
| --- | --- | --- |
| `SegmentationSettings`, validation and duration conversion properties | Protocol, `protocol/segmentation.py` | Frozen configuration shared by CLI and Domain. Parse/validate finite Decimal weights and provide effective frame counts and sample thresholds. |
| `PrepareCommand`, `PrepareSuccess`, failure labels and validation | Protocol, `protocol/cli.py` | Carry settings and interval-file output path. Replace legacy split-target fields. Add `detected-intervals` and `segment-planning` public failure stages. |
| `DetectedSpeechIntervalRecord`, `DetectedSpeechAudio`, `DetectedSpeechIntervalsDocument`, encode/decode and closed-field validation | Protocol, `protocol/detected_speech_intervals.py` | Typed version-1 JSON boundary and pure codec. Wire audio fields match manifest audio values, using primitives rather than Domain imports. |
| `SampleInterval`, `FinalSpeechSegment`, `convert_sample_intervals` | Domain, `domain/segments.py` | Reuse existing interval and final segment types. Final conversion checks positive bounded ranges ordered by start and assigns indexes and duration. |
| `detect_speech_intervals` and private smoothing/state helpers | Domain, `domain/speech_detection.py` | Consume probabilities, total samples, and settings. Return chronological disjoint `SampleInterval` values with the agreed frame mapping. |
| `plan_speech_segments`, grouping, prefix-cost, partition and padding helpers | Domain, `domain/segment_planning.py` | Consume intervals, audio and settings. Return final segments. Validate interval input and exact-one containment, compute costs before padding, and prove silence-only overlap. |
| `SegmentManifest` validation | Domain, `domain/manifest.py` | Accept ordered overlapping padded ranges and retain bounds, exact durations, names, types, indexes, and version-1 shape. Existing encode/decode API is reused. |
| `FfmpegBoundary`, `WorkDirectoryBoundary`, generic `VadBoundary[T]`, `SegmentWriterBoundary`, `ArtifactPublisherBoundary` | Infrastructure, respective `ffmpeg.py`, `filesystem.py`, `firered_ncnn.py`, `wave_files.py` | Relocate existing preparation structural interfaces to the layers owning their implementations. Generic VAD document type avoids a Protocol import into Infrastructure. |
| `AtomicFileWriter`, `WaveSegmentWriter`, `WorkDirectory`, `FireRedNcnnProcess` | Infrastructure, existing modules | Reuse byte publication, exact slice writing, segments-directory creation, and complete-recording probability input. Keep I/O adapters independent of segmentation entities. |
| `PrepareMedia`, `PreparationStage`, failure translation and publication wrapping | Service, `service/prepare_media.py` | Coordinate the full pipeline, map Domain intervals to wire records, validate artifact relationships, preserve destination-specific failures, and require all outputs for success. |
| `build_application`, preparation wiring, interval encoder mapping | Composition, `composition/application.py` | Wire pure algorithm functions, codec, and existing I/O adapters into the service. |
| `_parser`, `_parse_command`, `_render_success` | Controller, `controller/cli.py` | Expose configuration options, validate command before composition, render the new output path and existing closed result. |

All added private helpers inherit their owning component's layer. Generic interfaces use only neutral type parameters in Infrastructure. The existing layer test scans new modules automatically. Tests use the same classification and import rules without adding exceptions.

## Algorithm and integration design

1. Validate settings and command paths -> verify: invalid CLI values return status 2 before composition, work-directory creation, or inference.
2. Run the existing Canonical Audio preparation and native VAD boundary -> verify: the complete returned probability array is supplied once to the domain detector, with total samples from public metadata.
3. Detect intervals with a centered moving window and confirmation counters -> verify: the configured threshold and frame counts produce exact fixture boundaries, including clipped EOF and empty output. Compute means using a sliding window with bounded storage and stable summation, and explicitly exercise threshold equality in tests.
4. Validate intervals and plan each hard-gap group -> verify: full-span and speech-total shortcuts use inclusive thresholds, and other groups choose the minimum cost before padding.
5. Calculate cost from integer sample shortfall, excess and gap squares -> verify: speech and squared-gap prefix subtractions provide constant-time candidate evaluation. Convert finite decimal weights to exact common-scale integer weights once per invocation. Retain the first ascending candidate end on an exact tie. Keep one cost and chosen end per suffix.
6. Pad from original neighboring boundaries -> verify: per-side request is `max(default_padding_samples, that side's share of min_segment_samples minus unpadded span)`, using zero shortfall for long spans. Assign an odd shortfall sample to the right, cap sides independently, and allow reused silence. Confirm interval containment and overlap against the detector output.
7. Encode both documents and publish the detected-interval artifact -> verify: codec round-trip preserves Phase 1 boundaries and every audio metadata field agrees with the manifest. Route encoding/publication errors to `detected-intervals` with the actual path.
8. Write every final segment WAV and verify metadata -> verify: each path and half-open range equals the corresponding manifest record and any later write failure prevents completion. Controlled acceptance compares PCM bytes to Canonical Audio.
9. Publish the final manifest and render success -> verify: all declared files exist, success includes the interval-file path, and silence-only input has an empty `segments/` directory and both empty arrays.

A runtime failure reports the artifact and operation and terminates further work. The service maps an atomic writer failure according to the active destination so an interval publication error cannot be relabeled with `manifest.json`.

## Implementation work items and parallel boundaries

The root is Orchestrator. Each outcome receives a new Worker using `gpt-6.1-sol` with `low` reasoning and a different new Validator using `gpt-6.1-sol` with `medium` reasoning. Both begin with clean task-specific context and required project instructions. W1 reports to V1, W2 to V2, and so on. Validators independently report to the Orchestrator. Revisions use the same pair for up to three review cycles, followed by the constitution's manual-review process if unresolved. Worker and Validator execution is direct in their assigned sessions.

### T1 — Settings and interval document contracts

**Owner** W1. **Validator** V1. **Order** first. **Dependencies** agreed contracts in this plan. **Files** new Protocol settings/document modules, focused Protocol and interval-document contract tests. Own these files exclusively.

1. Add configuration and codec tests before production changes -> verify: defaults, independent custom values, invalid values, duration conversion, exact decimal weights, and closed JSON round-trip cases cover the contracts.
2. Implement frozen settings and interval wire records/codecs -> verify: focused tests pass, intervals stay exact and disjoint, and Protocol imports only Protocol/standard library.
3. Review public defaults against specification -> verify: every configurable constant is listed once in the settings object and all serialized coordinates are integer samples.

**Acceptance** all settings are configurable with agreed defaults and invalid settings fail before side effects. The interval artifact is deterministic UTF-8 JSON preserving every Phase 1 range, with validated metadata and empty-array support.

### T2 — Centered detection

**Owner** W2. **Validator** V2. **Order** second, parallel with T3 and T4. **Dependencies** T1 accepted. **Files** `domain/speech_detection.py`, `tests/unit/domain/test_speech_detection.py`.

1. Write detection tests before production changes -> verify: default and custom confirmation durations, centered smoothing, threshold equality, tiny/empty input, internal silence and end-of-input mapping have deterministic fixtures.
2. Implement detector and direct-call input validation -> verify: finite probabilities in range, integer total samples, and settings yield only positive disjoint bounded intervals. Confirmation opens at the first qualifying frame and ending silence is excluded.
3. Check the custom timing seam -> verify: selected custom confirmation frame counts change detection at the intended boundary, and the detector adds no old feature-window trailing extension. T1 owns the duration-rounding matrix.

**Acceptance** Phase 1 obeys configured smoothing, probability and duration settings with exact sample positions. Its output supplies both persistence and planning.

### T3 — Partitioning, padding and manifest overlap

**Owner** W3. **Validator** V3. **Order** second, parallel with T2 and T4. **Dependencies** T1 accepted. **Files** `domain/segment_planning.py`, `domain/segments.py`, `domain/manifest.py`, focused domain tests and manifest contract test.

1. Write planner and overlap-validation tests -> verify: all shortcut/gap boundaries, custom weights and duration thresholds, exact tie choice, and exhaustive small-input partition comparisons match the plan.
2. Implement prefix-cost DP and independent padding -> verify: common-scale integer costs preserve exact decimal multipliers, each interval belongs to one final range, padding uses only available silence and can overlap. All-zero weights choose the earliest cuts deterministically.
3. Adapt final-range and manifest validators -> verify: ordered overlapping ranges round-trip, malformed ranges still fail, and detector interval validation remains disjoint.

**Acceptance** default/custom costs minimize the specified objective with deterministic ties, and serialized ranges preserve exact source slices, including shared silence.

### T4 — CLI configuration and result contract

**Owner** W4. **Validator** V4. **Order** second, parallel with T2 and T3. **Dependencies** T1 accepted. **Files** Protocol CLI command/results, Controller CLI, their unit/contract tests.

1. Update CLI tests before production changes -> verify: omitted-option defaults, one combined invocation mapping all options, help/defaults, removed-flag rejection, representative invalid settings before composition, and interval-file success path are covered. T1 owns the full invalid-settings matrix.
2. Wire options into the single settings value and update closed result/failure labels -> verify: the CLI contract, safe error rendering, path normalization, count checks and new path validation pass.
3. Remove obsolete split-target tests and fields -> verify: repository-owned callers have a clear migration list for T5 and installed CLI tests reject the historical flag even with `30`.

**Acceptance** CLI exposes all major constants through the documented grammar, validates before application construction, reports the interval artifact, and rejects the retired flag.

### T5 — Preparation integration and artifact creation

**Owner** W5. **Validator** V5. **Order** third. **Dependencies** T2, T3 and T4 accepted. **Files** preparation Service, Composition, owning Infrastructure interfaces, retired adapter, service/composition tests, filesystem/WAV integration tests, synthetic preparation and real-VAD acceptance tests, current CLI documentation and affected documentation contract tests. T6 owns only downstream consumer files.

1. Update lifecycle/failure and materialization tests -> verify: controlled inputs distinguish detector intervals from final padded ranges, and both JSON artifacts plus every exact WAV slice are expected before implementation.
2. Relocate touched I/O interfaces, wire detection/planning and interval codec, and reuse writers -> verify: architecture tests pass and the complete command produces all required files through its normal entry point.
3. Wrap artifact failures and retire upstream postprocessor wiring/tests -> verify: interval encoding/publication, planning, manifest publication and each WAV failure report the correct stage, operation and path and prevent success. Preserve the native provenance check.
4. Update documentation and controlled acceptance -> verify: compact one/many/silent cases, including a custom invocation and reused silence, exercise real composition from algorithms through exact PCM outputs and satisfy specification acceptance criteria. Adapt existing composition tests only for changed constructors/interfaces.
5. Adapt native VAD workflow assertions -> verify: both artifacts, sample bounds and CLI output are checked without imposing upstream postprocessor behavior or expected model decisions. The Orchestrator executes the real-VAD gate once after integration.

**Acceptance** one preparation invocation writes the correct segment folder, manifest and separate detected intervals. Final manifest publication follows all WAV metadata checks, with no false success on any output failure.

### T6 — Consumer compatibility

**Owner** W6. **Validator** V6. **Order** after T3, parallel with T5 and any remaining T2/T4 work. **Dependencies** T3 accepted. **Files** existing ASR acceptance/support fixtures, diarization domain/service tests. Use controlled manifests/WAVs; no preparation production integration dependency.

1. Extend the existing ASR acceptance before production changes -> verify: one overlapping-padding case uses real manifest decoding/file preflight and `ControlledExecutionProvider`; each declared segment is recognized once in manifest order, and reopened WAV metadata confirms padded durations. Retain the existing prior-task-directory compatibility case and service/preflight regressions without duplicate overlap cases.
2. Extend diarization masking coverage before any required consumer change -> verify: the domain owns detailed overlap-union assertions; change the existing service fixture to overlapping ranges with the same expected union, preserving speaker activity without duplicate shared-region output.
3. Review the moved test inventory and run focused consumer tests -> verify: old task directories remain consumable, consumer criteria match the plan, and no consumer test needs T5's preparation implementation.

**Acceptance** ordered overlapping manifests work through existing consumers, ASR recognizes each declared segment once, and diarization uses the padded union without duplicate output. Existing failure and preflight coverage remains intact.

### Final verification gate

**Owner** Orchestrator. **Dependencies** T1–T6 accepted by their independent Validators.

1. Run the integrated non-hardware suite plus lint and types -> verify: the commands in [quickstart.md](quickstart.md) pass against the combined implementation.
2. Run the real VAD integration when prerequisites are present -> verify: required-mode invocation succeeds and artifact invariants hold, using outside-sandbox execution for GPU access.
3. Review evidence against specification and contracts -> verify: configuration, intervals, optimal partition, shared padding, exact WAV outputs, failure behavior, and consumer compatibility all have passing evidence and no unresolved architecture gate.

**Acceptance** the specification's outputs and criteria are satisfied with test evidence for every work item.

## Test plan based on the existing suite


Write failing tests for the new behavior before changing production code. The inventory below describes changes to the existing suite and proposed new test modules. The existing suite was inspected during specification preparation. Synthetic probability tests define the custom algorithm's expected boundaries, and controlled PCM tests define the expected WAV contents.

These custom-algorithm tests supersede feature 001's restrictions on testing upstream postprocessor mathematics. Keep native FireRedVAD frontend, inference, and probability-document tests focused on their existing public contracts and provenance.

### Coverage ownership

| Owner | Authoritative coverage | Focused verification |
| --- | --- | --- |
| T1 | Full settings defaults/invalid/rounding matrix; full interval-codec invalid/round-trip matrix. Contract test checks published schema/example agreement only. | Protocol settings/document and interval contract suites. |
| T2 | Phase 1 decision boundaries and selected custom-setting behavior; detector input validation. | Detection suite. |
| T3 | Phase 2 decisions, exhaustive small partitions, padding and manifest ranges; selected custom settings. | Planner, segments, manifest unit/contract suites. |
| T4 | One all-option mapping invocation, omitted defaults, help/removed flag, representative validation before side effects and result contract. | CLI Protocol/Controller/installed contract suites. |
| T5 | One service fixture maps Phase 1 to Phase 2 and persistence; destination-specific failures; compact real-composition algorithm-to-files acceptance; native acceptance adaptation and documentation contracts. | Service, adapted composition, WAV and synthetic acceptance suites; architecture and affected documentation contracts. Reuse generic filesystem tests. |
| T6 | One ASR overlap acceptance and detailed diarization domain union, with existing service fixture adapted. | Existing ASR acceptance/service/preflight and diarization domain/service suites. |
| Orchestrator | Combined implementation, lint/types and required real VAD integration. | One final combined gate; rerun only for new changes/failures. |

The file inventory below specifies additions, adaptations and removals for these owners; it is not a second execution pass. Each task writes tests before production changes, then runs its focused checks. Settings validation stays in T1; T2/T3 test behavior with selected valid settings. JSON validation stays in the codec unit suite; service/acceptance tests test integration relationships.

### Add or extend focused tests

- Add `tests/unit/domain/test_speech_detection.py` for Phase 1. Cover the centered five-frame mean, truncated windows at both recording edges, sequences shorter than the smoothing window, empty input, threshold equality, 9 versus 10 qualifying speech frames, 23 versus 24 no-speech frames, interrupted start confirmation, silence-counter reset inside confirmed speech, and trailing silence at end of input. Check exact sample positions and clipping to Canonical Audio length. Account for smoothing when constructing probability sequences so the minimum-duration assertions exercise the intended smoothed runs.
- Add `tests/unit/domain/test_segment_planning.py` for Phase 2. Cover gaps of 63,999, 64,000, and 64,001 samples, spans immediately below, at, and above 80,000 samples, and speech totals immediately below, at, and above 32,000 samples. Include empty input, multiple hard-boundary groups, a single long interval, the weighted shortfall and default 160,000-sample preferred duration and custom preferences, and the exact-cost tie example above. Compare selected cost and partition against exhaustive partitions of small hand-built inputs.
- In the same planning module, cover minimum 800-sample padding, the two-second target, odd shortfall allocation, independent left/right caps, segments touching either recording edge, and a side with insufficient silence while the other side has surplus. Include the 3,840-sample shared gap example and a request that consumes the full gap. Check that padding preserves original intervals and confines overlap to gaps.
- Add `tests/unit/protocol/test_detected_speech_intervals.py` for the new document’s complete validation matrix. Cover round-trip preservation, the documented schema and audio fields, an empty interval array, integer boundaries including boolean rejection, positive duration, ordering, disjointness, and audio bounds. Keep `tests/contract/test_detected_speech_intervals_contract.py` limited to agreement with the published schema and documented example. The single T5 service fixture below checks Phase 1-to-Phase 2 and persistence mapping.
- Add `tests/acceptance/test_preparation_artifacts.py` using controlled Canonical Audio and stubbed native frame probabilities with the real domain algorithm, artifact writers, and CLI composition. Use compact one/many/silent parameterized cases, including shared padding and a custom invocation, rather than repeating domain boundary matrices. Reuse `tests.support.audio.make_pcm` and `make_pcm_wav`. Assert the complete output directory contents, reopen WAVs, compare exact PCM ranges with Canonical Audio, read both JSON documents, and check CLI output. Stub inference and media extraction at their boundaries so this acceptance coverage runs with ordinary pytest.
- Parameterize `tests/integration/infrastructure/test_wave_files.py::test_writer_creates_the_exact_requested_sample_slice` with the current single range and an overlapping pair through one writer. Reuse `make_pcm`/`make_pcm_wav`; compare each reopened WAV with its source range, including reused samples. No separate writer test is needed.
- Reuse `tests/integration/infrastructure/test_filesystem.py::test_atomic_writer_replaces_only_after_complete_same_directory_write` and `test_atomic_writer_preserves_existing_file_and_cleans_temporary_on_failure` unchanged for generic publication/cleanup. Do not add a filename-specific interval publication matrix. T5 service tests own destination-specific failure mapping. Retain `test_work_directory_creates_the_exact_path_and_segments_child` as the directory baseline.

### Change existing tests

| Existing file and tests | Required change |
| --- | --- |
| `tests/unit/domain/test_segments.py` — `test_converts_ordered_sample_intervals_to_segments`, `test_rejects_invalid_intervals_without_clamping` | Adapt conversion coverage to the final padded ranges. Replace blanket rejection of overlap for Speech Segments with acceptance of ordered shared-padding ranges. Keep negative, empty, reversed, out-of-bounds, and out-of-order ranges rejected. Test disjointness separately for Detected Speech Intervals. |
| `tests/unit/domain/test_manifest.py` — `test_manifest_rejects_overlap_and_out_of_bounds` | Split the cases. Accept and round-trip ordered overlapping segment ranges, retain out-of-bounds rejection, and add out-of-order rejection. Keep existing duration, path, index, integer, and closed-schema checks. |
| `tests/contract/test_manifest_contract.py` | Extend the existing empty-manifest shape test with a nonempty manifest containing shared padding. Confirm encoding and decoding preserve paths, ordering, and padded sample ranges. |
| `tests/unit/service/test_prepare_media.py` — `test_complete_service_order_maps_protocol_primitives_to_domain_and_artifacts` | Replace the one-to-one upstream-interval fixture with distinct detected intervals and planned padded segments. Verify both phases receive their intended inputs, the exact Phase 1 interval document is published, and the WAV writer receives every final manifest range. Update the success result and event assertions for the new artifact and lifecycle. |
| Same file — `test_no_speech_publishes_an_empty_manifest_without_opening_or_writing_slices` | Require publication of both empty JSON artifacts and a zero segment count. Preserve the assertion that zero segment WAVs are written. Verify the directory itself through the filesystem and acceptance tests. |
| Same file — `test_each_boundary_failure_is_terminal_and_keeps_resource_and_operation_detail`, `test_invalid_intervals_stop_before_manifest_or_segment_creation`, `test_generated_artifact_mismatch_stops_publication_with_exact_segment_detail`, `test_preparation_stage_is_a_closed_ordered_lifecycle` | Update the lifecycle for detection, planning, and interval-file publication. Add detection/planning, interval encoding/publication, and later segment-write failure cases. Keep malformed detected intervals distinct from valid overlapping padded segments. Preserve actionable failures and the requirement that missing or invalid artifacts prevent success. |
| `tests/unit/protocol/test_cli.py` — success result, path validation, and failure-stage tests | Include the interval-file path and its validation in `PrepareSuccess` coverage. Update closed failure-stage expectations to cover the new artifact. Keep source/task path and segment-count validation. |
| `tests/unit/controller/test_cli.py` — `test_main_resolves_paths_from_non_repository_cwd_and_uses_default_target`, `test_argument_failure_returns_status_two_before_application_is_built` | Rename the first test to remove the default-target claim and assert the interval-file output line. Change argument coverage to reject the removed flag even with a formerly valid value, before application construction. Add a help-output assertion that the flag is absent. |
| `tests/contract/test_cli_contract.py` — `test_installed_cli_reports_usage_errors_from_non_repository_cwd` | Replace numeric split-target validation cases with rejection of the removed flag using a formerly valid value such as `30`. Keep installed-entry-point, status-2, no-artifact, and non-repository-working-directory assertions. |
| `tests/unit/composition/test_application.py` | Retain existing composition coverage (including bundled FFmpeg); adapt changed constructors/interfaces only. T5 synthetic acceptance through real composition proves detection/planning/codec/writer wiring, avoiding a second pure wiring checklist. |
| `tests/acceptance/test_sample_workflow.py` — `test_real_provider_output_maps_to_valid_integer_sample_intervals` | Replace direct upstream postprocessor invocation with the two custom phases. Check detected intervals and final segment invariants separately, including permitted shared padding and exact interval containment, using checks of project-owned adaptation and bounds rather than expected native model probabilities. |
| Same file — `test_complete_cli_workflow_publishes_corresponding_artifacts_and_one_diagnostic` | Add the interval artifact and success-output line. Replace the blanket segment non-overlap assertion with checks using the detected intervals to locate permitted shared silence. Retain exact segment-file enumeration, WAV metadata, and reference diagnostic shape. |
| Same file — `test_non_millisecond_eof_source_completes_cli_workflow` | Check both JSON artifacts and all WAV metadata. Replace the unconditional assumption that the last segment ends at EOF with the Phase 1 frame mapping and available-padding rule, capped at the exact non-frame-aligned audio length. |
| `tests/unit/service/test_recognize_segments.py` and `tests/integration/infrastructure/test_asr_task_files.py` | Retain existing recognition-order, complete-batch validation and preflight regressions; adapt changed interfaces only. The single ASR acceptance case below owns shared-padding compatibility, avoiding duplicate overlap cases here. |
| `tests/acceptance/test_asr_workflow.py` — `test_asr_command_recognizes_each_speech_segment_once_in_manifest_order` | Parameterize this existing acceptance with one overlapping-padding case using real manifest decoding and file preflight plus `ControlledExecutionProvider`. Verify one request per record in manifest order; check padded durations from reopened WAV metadata (recognition requests carry paths/indexes, not durations). Retain the existing task-directory format as a compatibility case for previously prepared audio. |
| `tests/unit/domain/test_diarization_mask.py` and `tests/unit/service/test_diarize_audio.py` | The domain suite owns detailed overlap-union behavior, extending `test_exact_mask_splits_merges_touching_regions_preserves_overlap_and_sorts`. In service `test_full_recording_fusion_shared_audio_cleanup_and_repeat_publication`, replace `(64000, 80000)` with `(64000, 76000)` and `(70000, 80000)`, retaining `(144000, 160000)` and the identical expected union/output. Do not add another service test. |

A standalone Segment Manifest decoder can validate range order and bounds, but the manifest alone cannot identify silence. Validate that overlap is confined to silence and that each detected interval belongs to exactly one Speech Segment where both artifacts are available, in planning and preparation acceptance tests.

### Remove superseded tests

- Remove the runtime upstream-postprocessor suite in `tests/integration/infrastructure/test_firered_postprocessing.py` when its adapter is retired. This includes pinned postprocessor loading, exact upstream settings and single-call assertions, upstream decision-array validation, upstream failure translation, and the old trailing-frame extension expectation. Replace algorithm coverage with the new domain suites above. Retain the independent `test_pinned_upstream_vad_source_is_unchanged` provenance check by moving it to `tests/integration/infrastructure/test_firered_ncnn.py`.
- Remove `test_prepare_command_defaults_to_thirty_second_split_target`, `test_prepare_command_floors_split_target_to_complete_ten_ms_frames`, `test_prepare_command_rejects_invalid_split_targets`, and `test_prepare_command_accepts_minimum_split_target` from `tests/unit/protocol/test_cli.py`.
- Replace `test_main_passes_the_custom_split_target_through_protocol_validation` in `tests/unit/controller/test_cli.py` with removed-flag rejection coverage. Remove assertions in preparation fixtures that pass or inspect `split_target_seconds`, `split_target_frames`, or `max_speech_frame`.
- Replace the upstream-remainder premise in `tests/unit/domain/test_segments.py::test_preserves_short_positive_remainder_and_over_target_duration` with the specified long-interval and short-speech cases in the planner suite. Retain its useful positive-duration and exact-sample validation coverage.

### Configuration coverage

Add `tests/unit/protocol/test_segmentation.py` to T1. Check the complete defaults table and direct construction, reject booleans for numeric fields, reject negative/non-integer durations and invalid smoothing widths, and reject nonfinite thresholds/weights. Positive duration thresholds must exceed zero. Hard-gap and padding may be zero. Weights may be zero, including all three together. Test 101 ms -> 11 speech frames, 241 ms -> 25 silence frames, and exact sample conversions for Phase 2 durations.

T4 checks every option through one combined custom invocation, omitted-option defaults, help/defaults and removed-flag handling, plus representative invalid inputs proving validation before side effects. Do not repeat T1’s invalid/rounding matrix at the CLI boundary. T2 and T3 own behavioral proofs that each setting reaches its intended decision. In T3, independently vary single-segment span/speech thresholds, minimum segment duration, preference, gap threshold and weights, including a case where changing a weight changes the winning partition. Test decimal multipliers with exact tie comparisons. T5 uses a custom invocation through the normal entry point to prove propagation rather than repeating all domain matrices.

The moved inventory's numerical examples refer to default settings. T1/T4 own configuration and CLI validation, T2 owns frame decisions, T3 owns costs and padding, and T5 owns the artifact relationships and PCM proof. Manifest-only tests permit ordered overlap, while planner/acceptance tests use detected intervals to establish silence-only overlap.

### Execution and ownership

Implementation work items T1–T6 above pair tests, production changes and verification for each independently reviewable outcome. Once T1's contract is accepted, T2/T3/T4 have disjoint file ownership and can execute in parallel. T5 owns the shared Service/Composition integration and native acceptance/documentation changes. T6 depends only on T3 and owns disjoint downstream consumer files, so T6 can run alongside T5 and remaining T2/T4 work. Each Validator compares the result against both the plan and the assigned acceptance criteria.

Focused checks belong to each task; once accepted tasks are assembled, run the combined non-hardware suite and real-VAD gate once. A successful integrated run includes the focused suites and does not require another focused pass without new changes or failures. The supplied real-VAD workflow validates integration when available. GPU inference executes outside the sandbox for Metal. The existing native provider and probability-document tests retain public-boundary/provenance coverage, and exact segmentation expectations use controlled probabilities.

## Complexity Tracking

The quadratic per-group DP is required by the accepted global-cost objective. Prefix sums provide constant-time candidate costs and linear stored state. Exact common-scale integer weights keep deterministic ties. Existing codecs and writers are reused at their established entry points. No constitution violation requires an exception.
