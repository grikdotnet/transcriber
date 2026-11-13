# Tasks: Two-phase Speech Segmentation

**Status**: Complete; T001–T006 independently accepted and final verification passed.

**Input**: [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md), [research.md](research.md), [contracts/cli.md](contracts/cli.md), [contracts/artifacts.md](contracts/artifacts.md), and [quickstart.md](quickstart.md).

**Organization**: The specification has no numbered or prioritized user stories. US1/P1 below is a derived implementation grouping of acceptance criteria 1–5, algorithm criteria, and ASR/diarization consumer requirements; it does not add a requirement or priority to the specification. Six independently reviewable outcomes preserve plan T1–T6 as T001–T006.

**Tests**: Write behavioral tests before production changes within each owning task, implement the minimum passing change, then verify and refactor. Running a new test before implementation is optional under the constitution; bug fixes require a confirmed reproducing failure. Refactors start and end with relevant tests passing. Do not create separate test-only or cleanup tasks.

## Format and execution rules

Checklist lines use `- [ ] T00N [P?] [US1?] Description with exact file path`. Paths below are relative to the repository root. `[P]` means disjoint ownership permits parallel execution **after the listed dependencies are accepted**, not unconditional launch. No story label appears on the shared foundation.

The root Orchestrator assigns each task a fresh Worker WN (`gpt-6.1-sol`, low reasoning) and a fresh Validator VN (`gpt-6.1-sol`, medium reasoning), with clean task-specific context. WN, VN and the Orchestrator are different agents. WN sends changes and verification evidence to VN; VN independently checks task acceptance, approved plan, tests, architecture, and scope and reports to the Orchestrator. Revisions use the same pair for that task; after three unaccepted cycles halt for the constitution's manual review. Never reuse either agent for another task or launch a Codex CLI inside a sub-agent.

## Assumptions, entities, and boundaries

- Use Python 3.12, existing dependencies and supplied native tools/assets. No new dependencies, GPU provisioning, native inference changes, ASR decoding changes, or Forced Alignment implementation.
- Canonical Audio is mono 16 kHz signed-16-bit PCM; frame steps are 160 samples. Durations use whole milliseconds; detection rounds up to 10 ms steps and Phase 2 multiplies milliseconds by 16.
- `SegmentationSettings` is one frozen Protocol value shared by commands and Domain. Protocol interval records/codecs cannot import Domain. Service maps exact Domain `SampleInterval` values to wire records with audio metadata matching `SegmentManifest.audio`.
- Detection returns original disjoint Detected Speech Intervals. Planning groups consecutive intervals, chooses unpadded partitions, then independently pads each side. Every interval belongs to exactly one Speech Segment; overlap is permitted only inside detected silence. Manifest-only validation cannot establish silence.
- ASR consumes manifest-ordered WAVs, diarization consumes the padded union under [ADR-0002](../../docs/adr/0002-mask-diarization-to-speech-segments.md), and later alignment can recover interval associations through sample containment.
- Work-directory creation is exclusive. Failure may leave diagnostic partial artifacts; both JSON documents encode before publication, intervals publish first, segment WAVs are metadata-verified, and manifest publishes last. Runtime verifies reopened metadata; acceptance compares exact PCM.
- Resource assumptions and existing checklist status, including CHK029, remain unchanged. Native required-mode verification depends on existing prerequisites and must not be silently replaced by controlled tests. GPU inference runs outside the sandbox for Metal.

Use [plan.md — Entities, architectural layers, and relationships](plan.md#entities-architectural-layers-and-relationships) as the complete entity classification and [architecture/layers.md](../../architecture/layers.md) as the gate. Every added/changed helper inherits the owning layer; do not add exceptions. Infrastructure interfaces move to the modules containing their implementations; generic `VadBoundary[T]` uses neutral types. Tests/fixtures are outside entity classification scope.

## Phase 1: Setup (Existing repository prerequisites)

**Purpose**: Confirm the existing environment, not initialize another project.

1. Read the approved inputs, constitution, domain vocabulary and layer rules; use the existing Python 3.12 environment (`uv sync --frozen` only if needed) -> verify: the repository and supplied prerequisites match [quickstart.md](quickstart.md), without changing dependencies or feature pointers.

**Independent checkpoint**: Design inputs and existing test tools are accessible. No setup implementation checkbox is warranted.

## Phase 2: Foundational (Blocking contracts)

**Goal**: Establish the shared configuration and exact interval-document boundary before US1 implementation.

- [X] T001 Implement validated settings and interval codecs in src/transcriber/protocol/segmentation.py and src/transcriber/protocol/detected_speech_intervals.py

**Owner** W1; **new Validator** V1. **Plan mapping** T1. **Dependencies** approved design contracts and Phase 1. **Order** first. **Layer** Protocol.

**Exclusive files**: `src/transcriber/protocol/segmentation.py`, `src/transcriber/protocol/detected_speech_intervals.py`, `tests/unit/protocol/test_segmentation.py`, `tests/unit/protocol/test_detected_speech_intervals.py`, `tests/contract/test_detected_speech_intervals_contract.py`.

**Field constraints (verbatim from data-model.md)**:

| Field | Type | Default | Validation |
| --- | --- | --- | --- |
| `smoothing_window_frames` | int | 5 | Positive odd integer |
| `speech_threshold` | float | 0.3 | Finite and within 0 through 1 inclusive |
| `min_speech_ms` | int | 100 | Positive integer |
| `min_silence_ms` | int | 240 | Positive integer |
| `hard_gap_ms` | int | 4000 | Nonnegative integer |
| `single_segment_max_span_ms` | int | 5000 | Positive integer |
| `single_segment_max_speech_ms` | int | 2000 | Positive integer |
| `preferred_segment_ms` | int | 10000 | Positive integer |
| `min_segment_ms` | int | 2000 | Positive integer |
| `shortfall_weight` | Decimal | 10 | Finite and nonnegative |
| `excess_weight` | Decimal | 1 | Finite and nonnegative |
| `pause_weight` | Decimal | 1 | Finite and nonnegative |
| `padding_ms` | int | 50 | Nonnegative integer |

> Reject boolean values as numeric inputs. CLI weights are parsed from decimal strings directly to Decimal. Direct Python callers supply Decimal or integer weights, normalizing integers to Decimal without converting through float. Validate every field during construction. Cross-field inequalities are unnecessary because preference, shortcut thresholds, and cost/padding target serve different purposes. All-zero weights are valid and select the first candidate on each tie.

> Protocol owns `DetectedSpeechIntervalRecord`, `DetectedSpeechAudio`, `DetectedSpeechIntervalsDocument`, and their encode/decode functions. The record contains `start_sample` and `end_sample`. The document contains version 1, canonical `audio` metadata, and an ordered tuple of records. The encoder emits an array in chronological order. Service constructs records from the exact domain interval values and matches all audio fields to `SegmentManifest.audio`.

> Validate exact JSON fields, integer sample counts excluding booleans, canonical constants, positive interval ranges, order, disjointness and audio bounds. The JSON Schema defines the primitive shape, while the codec owns cross-field semantics. The document can carry an empty interval list for silent or zero-length audio.

**Acceptance**: All defaults and independent settings match the contracts; invalid construction fails without side effects. Codec output preserves exact integer intervals and metadata, supports empty arrays, and uses deterministic compact UTF-8 plus one LF, closed fields and canonical constants/path/version specified by [artifacts.md](contracts/artifacts.md) and its [schema](contracts/detected-speech-intervals.schema.json).

1. Write the full settings defaults/custom/invalid/rounding matrix and full codec invalid/round-trip matrix before code -> verify: boolean numeric rejection, invalid widths/types/signs, nonfinite/out-of-range threshold, Decimal exponent precision, integer-weight normalization, zero/all-zero weights, independently ordered thresholds, 101 ms → 11 frames, 241 ms → 25 frames, all Phase 2 sample conversions, missing/extra JSON fields, malformed JSON, constants/path/version, integer counts, range order/disjointness/bounds and empty documents are covered. Keep contract tests limited to schema/example agreement.
2. Implement frozen settings, derived conversions and typed wire records/codecs using the design rather than duplicating algorithms -> verify: Protocol imports only allowed layers and every validated constraint has passing focused evidence.
3. Run T1's focused command in [quickstart.md](quickstart.md#setup-and-task-focused-controlled-tests) and compare results with plan T1 and this acceptance -> verify: defaults, exact serialization and independent validation agree with published contracts.

**Independent checkpoint**: Protocol suites establish the foundation without Service, native inference, or US1 implementation.

## Phase 3: US1 — Prepare configurable speech-focused artifacts for ASR and later alignment (Priority: P1)

**Goal**: A preparation invocation produces complete Canonical Audio, original detected intervals, padded Segment Manifest and exact segment WAVs, with configuration, actionable failures, and consumer compatibility.

**Independent story test**: Compact controlled one/many/silent CLI cases through real composition verify artifacts and exact PCM; focused algorithm tests establish decisions, CLI tests establish validation before side effects, and controlled consumer tests establish ASR order/diarization union. Native acceptance verifies only project-owned integration and artifact invariants. No Forced Alignment implementation is needed.

### Tests → implementation → verification within each outcome

- [X] T002 [P] [US1] Implement centered speech detection in src/transcriber/domain/speech_detection.py

**Owner** W2; **new Validator** V2. **Plan mapping** T2. **Dependencies** T001 accepted. **Order** second, alongside T003/T004. **Layer** Domain (`detect_speech_intervals` and smoothing/state helpers).

**Exclusive files**: `src/transcriber/domain/speech_detection.py`, `tests/unit/domain/test_speech_detection.py`.

**Input/range constraints (verbatim)**:

> Direct domain input validation requires integer nonnegative total samples and finite numeric probabilities in 0 through 1. Empty probability input yields no intervals. Use the actual decision array and the public sample length, and discard a candidate with no sample extent after clipping. Return intervals satisfying `0 <= start_sample < end_sample <= total_samples` with chronological disjoint ranges.

**Acceptance**: Configured centered smoothing, inclusive probability threshold, opening/closing confirmation and EOF mapping produce exact bounded Phase 1 intervals; the same returned intervals feed planning and persistence.

1. Write controlled detector tests before code -> verify: centered five-frame mean, truncated edges, shorter-than-window and empty input, equality at 0.3, 9/10 qualifying frames, 23/24 silence frames, interrupted opening, silence reset within open speech, last-speech EOF trim, sample clipping and invalid direct inputs are covered. Construct probabilities with smoothing effects accounted for; selected valid custom smoothing/threshold/confirmation settings affect their intended decisions, without duplicating T001's validation/rounding matrix.
2. Implement linear-time centered smoothing with stable summation and bounded storage plus confirmation counters -> verify: openings backdate, closures exclude terminating silence, positive intervals remain disjoint, and the retired 400-sample trailing extension is absent.
3. Run `.venv/bin/python -m pytest tests/unit/domain/test_speech_detection.py` and compare exact coordinates with spec Phase 1 and plan T2 -> verify: all detection criteria and selected custom behavior pass.

- [X] T003 [P] [US1] Implement partitioning and padding in src/transcriber/domain/segment_planning.py and permit ordered overlap in src/transcriber/domain/segments.py and src/transcriber/domain/manifest.py

**Owner** W3; **new Validator** V3. **Plan mapping** T3. **Dependencies** T001 accepted. **Order** second, alongside T002/T004. **Layer** Domain (planner/helpers, interval/final-segment conversion and manifest invariants); reuse existing manifest codec API.

**Exclusive files**: `src/transcriber/domain/segment_planning.py`, `src/transcriber/domain/segments.py`, `src/transcriber/domain/manifest.py`, `tests/unit/domain/test_segment_planning.py`, `tests/unit/domain/test_segments.py`, `tests/unit/domain/test_manifest.py`, `tests/contract/test_manifest_contract.py`.

**Field/range constraints (verbatim)**:

> Their indexes match output order, their duration is `end_sample - start_sample`, and starts are chronological. Positive overlap between final ranges is allowed only where the detector returned a gap. Each input interval is contained exactly once. Use original input boundaries to determine available padding, so padding applied to one segment cannot consume another segment's budget.

> Keep the existing manifest API and version-1 field shape. Change final-segment order validation from comparison with the previous end to comparison with the previous start. Keep all current index, path, numeric type, positive-duration, duration-equality and audio-bounds validation. Legacy disjoint manifests remain valid.

**Acceptance**: Default/custom settings produce the globally lowest specified unpadded cost with first-choice ties; independent padding preserves each interval exactly once, permits shared silence and serializes ordered bounded final ranges. A standalone manifest validates structure/order/bounds, while planning validates silence-only overlap.

1. Write planner, conversion, manifest and contract tests before code -> verify: gaps 63,999/64,000/64,001; span below/at/above 80,000; speech total below/at/above 32,000; empty/multiple groups/single long interval; exhaustive small partition enumeration; exact default tie (1.7 s + 3 s gap + 1.1 s, split wins); decimal and all-zero ties; independently varied shortcut/minimum/preference/gap/weights including changed winning partition are covered. Exercise 800-sample minimum, 32,000-sample target, odd shortfall to right, both edges, asymmetric available silence, no transfer of unused padding, post-DP padding and full-gap consumption. Verify two 3,200-sample requests into 3,840 samples share 2,560 samples and every detected interval has exactly one containing range.
2. Implement group prefix sums, suffix DP with exact common-scale integer weights and independent original-boundary padding following [data-model.md](data-model.md#cost-state) -> verify: constant-time candidate cost, O(n²) comparisons/O(n) storage per group, first-choice ties without float infinity, cost before padding, and disjoint validated input intervals.
3. Adapt final-range and manifest tests/validators, replacing blanket overlap rejection and obsolete upstream-remainder premises -> verify: ordered overlap round-trips; negative, zero-duration, reversed, out-of-bounds/out-of-order and existing malformed index/path/type/duration/schema cases remain rejected.
4. Run T3's focused domain/manifest command in [quickstart.md](quickstart.md#setup-and-task-focused-controlled-tests), excluding T002's suite if still in progress, and compare with plan T3/spec grouping/cost/padding -> verify: exact optimal partitions, shared-silence bounds and preserved serialized coordinates pass.

- [X] T004 [P] [US1] Expose settings and interval results in src/transcriber/protocol/cli.py and src/transcriber/controller/cli.py

**Owner** W4; **new Validator** V4. **Plan mapping** T4. **Dependencies** T001 accepted. **Order** second, alongside T002/T003. **Layers** Protocol command/results/failure validation; Controller parser/input handling/success rendering.

**Exclusive files**: `src/transcriber/protocol/cli.py`, `src/transcriber/controller/cli.py`, `tests/unit/protocol/test_cli.py`, `tests/unit/controller/test_cli.py`, `tests/contract/test_cli_contract.py`.

**Command/result constraints (verbatim)**:

> `PrepareCommand` contains source and task paths plus the settings object. Remove split-target values and conversion. `PrepareSuccess` adds `detected_speech_intervals`, requiring exactly `task_work_directory / "detected-speech-intervals.json"` alongside existing artifact-path validation. The count equals the number of final WAVs.

**Acceptance**: Every option/default in [cli.md](contracts/cli.md) maps to the one frozen settings value (default factory for direct callers), weights parse directly as Decimal, invalid input/help completes before composition, and exact ordered success lines include the absolute interval path. Runtime status 1 and usage status 2 retain bounded diagnostics/no success output. Add the closed `segment-planning` and `detected-intervals` stages; retain existing stage labels.

1. Write CLI tests before code -> verify: one combined invocation maps every custom option, omitted defaults agree with T001, help lists options/defaults, removed `--max-segment-duration-seconds 30` is absent/rejected, representative invalid settings prevent application construction/artifacts, success paths/count and closed failures are covered. Keep the full invalid/rounding matrix exclusively in T001. Preserve installed CLI/non-repository-directory coverage.
2. Implement options/validated commands/results/rendering and remove split-target fields/conversions and named obsolete tests from [plan.md](plan.md#remove-superseded-tests) -> verify: protocol path/count checks and exact five-line success contract pass; provide T005 a precise affected caller migration list.
3. Run T4's focused command in [quickstart.md](quickstart.md#setup-and-task-focused-controlled-tests) and compare with plan T4 and CLI contract -> verify: boundary tests pass; identify any integration-dependent installed CLI check for T005/final execution rather than changing files outside ownership.

- [X] T005 [US1] Integrate complete preparation artifacts in src/transcriber/service/prepare_media.py and src/transcriber/composition/application.py

**Owner** W5; **new Validator** V5. **Plan mapping** T5. **Dependencies** T002, T003, T004 accepted. **Order** third; can run alongside T006. **Layers** Service orchestration/lifecycle/failure translation; Composition wiring; Infrastructure I/O and colocated structural interfaces.

**Exclusive production/docs files**: `src/transcriber/service/prepare_media.py`, `src/transcriber/composition/application.py`, `src/transcriber/infrastructure/ffmpeg.py`, `src/transcriber/infrastructure/filesystem.py`, `src/transcriber/infrastructure/firered_ncnn.py`, `src/transcriber/infrastructure/wave_files.py`, retirement of `src/transcriber/infrastructure/firered_postprocessing.py`, `README.md`, `docs/cli.md`.

**Exclusive tests**: `tests/unit/service/test_prepare_media.py`, `tests/unit/composition/test_application.py`, `tests/integration/infrastructure/test_wave_files.py`, `tests/integration/infrastructure/test_firered_ncnn.py`, retirement of `tests/integration/infrastructure/test_firered_postprocessing.py`, `tests/acceptance/test_preparation_artifacts.py`, `tests/acceptance/test_sample_workflow.py`, and affected existing documentation assertions in `tests/contract/test_asr_documentation_contract.py`. Reuse `tests/support/audio.py` helpers without adding parallel fixture representations. Run unchanged `tests/integration/infrastructure/test_filesystem.py` and `tests/architecture/`.

**Failure/lifecycle constraints (verbatim)**:

> Reuse existing public failure stages for source/task/extraction/native/metadata/manifest errors. Use `vad-postprocessing` for detector failures, `interval-validation` for invalid detected ranges, `segment-planning` for partition/padding validation, and `detected-intervals` for the new codec/publication failure. Keep segment-file failures identified by exact WAV path and operation. Service wraps publication calls by destination because the shared writer's generic failure currently has a historical manifest-specific label.

**Acceptance**: One invocation creates `prepared.wav`, both JSON artifacts, and exactly the declared `segments/segment-NNNN.wav` files before success; silence creates an empty directory and both empty arrays. WAV metadata and exact PCM equal each manifest half-open source range, including reused silence. Phase 1 records remain exact with matching audio metadata; interval containment and silence-only overlap hold. Manifest publishes last; every required output failure prevents success and names the affected resource. CLI/docs/native acceptance reflect the new contract without assumptions about model predictions.

1. Write/update existing service lifecycle/failure fixtures before production changes -> verify: one complete fixture distinguishes detected intervals from grouped/padded segments, passes complete native probabilities and public total samples to detection, persists exact Phase 1 values, supplies final ranges to every WAV writer, and observes both encodings before interval publication then WAV metadata checks then manifest publication. Extend existing no-speech and terminal-failure parametrizations for detection/planning/interval validation, encoding/publication, manifest and later WAV failures/mismatch; preserve exact path/operation/stage detail.
2. Write compact real-composition acceptance before wiring changes and parameterize the existing WAV exact-slice test -> verify: controlled extraction/probabilities plus real algorithms/codecs/writers/CLI exercise one/many/silent cases, shared padding and one custom invocation; `make_pcm`/`make_pcm_wav` support exact reopened PCM comparisons, directory enumeration, both documents and CLI output. The writer's current single-range test also covers one overlapping pair through the same writer. Reuse existing AtomicFileWriter replacement/failure-cleanup and WorkDirectory tests unchanged; do not create interval-filename-specific generic I/O tests.
3. Move `FfmpegBoundary`, `WorkDirectoryBoundary`, generic `VadBoundary[T]`, `SegmentWriterBoundary`, and `ArtifactPublisherBoundary` to owning Infrastructure modules, wire pure detector/planner and interval codec, and map records explicitly in Service -> verify: architecture tests pass without exceptions and infrastructure consumes neutral bytes/paths/sample indexes or generic documents. Adapt existing composition constructors only; real-composition acceptance proves wiring.
4. Implement the documented lifecycle and destination-aware publication failure wrapping; retire upstream postprocessor wiring/tests and obsolete split-target fixture assertions -> verify: all outputs complete before success, malformed detected intervals remain distinct from permitted padded overlap, and partial failures stop later steps. Move `test_pinned_upstream_vad_source_is_unchanged` into `tests/integration/infrastructure/test_firered_ncnn.py`; preserve native frontend/probability/provenance contracts and vendored sources.
5. Adapt native acceptance and current CLI documentation -> verify: native tests check both artifacts, exact bounds, interval containment/shared silence, WAV enumeration/metadata and output lines; non-frame-aligned EOF remains bounded without requiring the last detected interval/segment to reach EOF. Reference comparisons remain diagnostic; no fixed model probability/segment-count expectation is added. Affected documentation contracts pass.
6. Run T5's focused controlled command in [quickstart.md](quickstart.md#setup-and-task-focused-controlled-tests), affected documentation contracts and installed CLI checks deferred from T004; compare evidence with plan T5 and spec AC1–5 -> verify: controlled artifact/PCM/failure and architecture evidence passes. Submit native assertion changes for the Orchestrator's single final required-mode execution; do not run GPU inference in the sandbox.

- [X] T006 [P] [US1] Verify consumer compatibility in tests/acceptance/test_asr_workflow.py and tests/unit/domain/test_diarization_mask.py

**Owner** W6; **new Validator** V6. **Plan mapping** T6. **Dependencies** T003 accepted only. **Order** after T003, alongside T005 and unfinished T002/T004. **Scope** existing consumer tests/fixtures; no dependency on preparation integration. Existing consumer layers remain Service recognition/diarization, Infrastructure manifest/file preflight, and Domain diarization union; no planned production change.

**Exclusive changed files**: `tests/acceptance/test_asr_workflow.py`, `tests/unit/domain/test_diarization_mask.py`, `tests/unit/service/test_diarize_audio.py`. Reuse existing fixtures in `tests/support/asr.py` and `tests/support/audio.py`; if a fixture adjustment is necessary, W6 exclusively owns that change, including shared audio helpers; W5 consumes the existing helpers without modification. Retain/run `tests/unit/service/test_recognize_segments.py` and `tests/integration/infrastructure/test_asr_task_files.py` unchanged unless constructor adaptation is necessary; no duplicate overlap tests there.

**Acceptance**: Existing old task directories and ordered overlapping manifests pass real decoding/file preflight; ASR recognizes each record exactly once in manifest order. Diarization uses the padded union with no duplicate shared-region output, preserving existing failure/preflight behavior and ADR-0002.

1. Extend the existing ASR acceptance before any required adaptation -> verify: parameterize `test_asr_command_recognizes_each_speech_segment_once_in_manifest_order` with exactly one shared-padding case and retain the historical directory case; use real manifest decoder/preflight and `ControlledExecutionProvider`, check path/index request order and count, and read padded durations from reopened WAV metadata (recognition requests contain no duration field).
2. Extend detailed domain masking coverage and adapt the existing service fixture -> verify: `test_exact_mask_splits_merges_touching_regions_preserves_overlap_and_sorts` owns overlap-union details; in `test_full_recording_fusion_shared_audio_cleanup_and_repeat_publication` replace `(64000, 80000)` with `(64000, 76000)` plus `(70000, 80000)`, keep `(144000, 160000)`, and preserve the identical expected union/activity/output. Do not add another service case.
3. Run T6's focused command in [quickstart.md](quickstart.md#setup-and-task-focused-controlled-tests) and compare with plan T6/consumer contract -> verify: recognition order, all preflight regressions, legacy format and union masking pass using controlled files independently of T005. Escalate any unexpected production defect to the Orchestrator for explicit scoped ownership before editing outside this task.

**Checkpoint**: Preparation through T005 is an executable MVP. Complete US1/feature acceptance also requires T006 and the final gate.

## Phase 4: Polish & Cross-Cutting Verification

**Owner** root Orchestrator. **Dependencies** all six outcomes accepted by their independent Validators. This is a completion gate, not another implementation outcome or checkbox. Documentation, fixture migration and retirement already belong to the responsible tasks.

1. Run the combined implementation checks once -> verify: `.venv/bin/python -m pytest -m 'not real_vad and not real_asr and not real_diarization'`, `.venv/bin/python -m ruff check src`, and `.venv/bin/python -m mypy src` pass, including architecture and installed CLI/documentation contracts.
2. Execute `.venv/bin/python -m pytest tests/acceptance/test_sample_workflow.py --real-vad-required` with outside-sandbox permission for GPU access -> verify: when supplied prerequisites are present, required-mode integration passes and both artifacts/WAV invariants hold; missing prerequisites remain a reported gate limitation/failure, never a claimed pass. Optional manual scenarios in quickstart do not require another execution pass.
3. Compare accumulated evidence against the complete approved plan/spec/contracts -> verify: all five numbered acceptance criteria and every algorithm/artifact/consumer criterion below have evidence, with no unresolved architecture or acceptance defect. Repeat focused/integrated checks only for new changes, failures or unresolved concerns.

## Dependencies & Execution Order

```text
Existing prerequisites → T001 → T002 ─┐
                             → T003 ─┼→ T005 ─┐
                             → T004 ─┘        ├→ final gate
                                T003 → T006 ─┘
```

| Task / plan outcome | Depends on accepted | Parallel opportunity | Independent acceptance evidence |
| --- | --- | --- | --- |
| T001 / T1 | Existing approved inputs | None before foundation | Settings and codec Protocol suites |
| T002 / T2 | T001 | T003, T004, later T006 | Exact controlled Phase 1 decisions |
| T003 / T3 | T001 | T002, T004 | Exhaustive small partitions, padding and manifest contracts |
| T004 / T4 | T001 | T002, T003, later T006 | CLI boundary/default/result suites |
| T005 / T5 | T002, T003, T004 | T006 | Complete artifacts/exact PCM/failures through composition |
| T006 / T6 | T003 only | T005, unfinished T002/T004 | Real decoder/preflight with controlled provider; padded union |
| Final gate | T001–T006 | No concurrent source edits | Combined gates plus required native integration |

### Parallel launch examples for US1

After V1 acceptance, launch fresh W2, W3 and W4 for detector, planner/manifest and CLI files respectively. The four active-agent slots accommodate the root plus these three Workers. Create each fresh V2/V3/V4 only when the corresponding Worker result is ready and a slot is available; do not launch six sub-agents simultaneously. Each Worker writes tests, implements and verifies; the assigned fresh Validator independently reviews that outcome. Do not split tests and production code between concurrent owners.

After V3 acceptance, launch fresh W6 with controlled existing consumer artifacts even if T002/T004 are unfinished. After V2/V3/V4 acceptance, launch fresh W5 for preparation integration alongside W6, subject to the four-slot limit. Create fresh V5/V6 when the respective result is ready and a slot is available. W5 consumes existing shared audio helpers without changing W6-owned fixtures; W6 exclusively owns any necessary helper modification. Validators run targeted checks against dependency-accepted code; the Orchestrator assembles accepted outcomes before the final combined gate.

## Implementation Strategy and Test Plan

1. Accept T001 foundation -> verify: settings/codec contracts are independently usable.
2. Deliver T002/T003/T004 in parallel -> verify: algorithms, permitted manifest overlap and CLI contract independently match their owning criteria.
3. Deliver T005 preparation MVP and T006 compatibility on separate paths -> verify: full preparation artifacts are demonstrable through T005, while existing consumers remain supported through T006.
4. Accept the complete story only after both paths and the final gate -> verify: spec AC1–5 and the consumer requirements all pass. MVP scope does not waive compatibility or native gate reporting.

| Specification coverage | Owning evidence |
| --- | --- |
| AC1 complete invocation outputs | T005 service/composition/synthetic and native acceptance |
| AC2 exact filenames/count/metadata/PCM including reused silence | T003 range contracts; T005 WAV parameterization and composition acceptance |
| AC3 silence and artifact/metadata failures | T001 empty document; T005 existing no-speech/failure fixtures and silent acceptance |
| AC4 ordered CLI success fields and direct ASR consumption | T004 CLI contract; T005 normal entry point; T006 decoder/preflight/provider acceptance |
| AC5 independent custom settings/defaults/pre-artifact rejection | T001 complete matrix; T002/T003 behavior; T004 combined mapping/representative rejection; T005 custom propagation |
| Phase 1 detection and exact persisted originals | T002 controlled boundary tests; T001 codec matrix; T005 mapping/containment |
| Globally optimal grouping/cost and independent padding | T003 exhaustive comparisons, exact ties, boundaries and shared-silence cases |
| Manifest overlap/legacy compatibility and diarization mask | T003 manifest contracts; T006 ordered consumer/union regressions |

Tests verify project-owned behavior. Controlled fixtures define exact algorithm/PCM expectations; native tests verify adaptation, bounds, public contracts and artifacts rather than third-party predictions. Focused suite commands are authoritative in quickstart and are executed within each task, not again as an invented test-only phase.

## Post-generation consolidation analysis

The generated work was checked for merges before finalizing this list. Settings tests, codec tests, implementation and verification form T001's shared contract outcome; splitting each into microtasks would separate the same files and acceptance. Detector test/implementation/review stays in T002. Partitioning, padding and manifest validation stay together in T003 because padded overlap changes the final-range contract. CLI parsing, command/results, obsolete flag removal and their verification stay in T004. Lifecycle, artifact publication, exact WAV acceptance, infrastructure interface relocation, retired adapter/test cleanup, native assertion migration and current documentation stay in T005 because one complete invocation is the acceptance boundary. Consumer fixtures and focused verification stay in T006.

Repeated test matrices were consolidated at their authoritative boundaries: settings invalid/rounding and codec validation in Protocol; schema/example only in the interval contract; selected valid custom behavior in Domain; one all-option CLI invocation plus representative rejects; existing AtomicFileWriter tests unchanged; the existing exact-slice writer test parameterized; compact one/many/silent real-composition acceptance; one ASR overlap acceptance with existing service/preflight regressions retained; detailed diarization union in Domain with the existing service fixture adapted. No separate cleanup, fixtures, documentation or verification implementation checkbox remains.

The six remaining outcomes are not an arbitrary task-count target. T001 blocks stable contracts; T002/T003/T004 have independently acceptable behavior and disjoint file ownership; T005 joins their accepted contracts at the preparation lifecycle; T006 has disjoint consumer ownership and only needs T003, preserving useful parallel execution. Further merging would hide acceptance boundaries or eliminate that parallelism; further splitting would fragment test-first delivery or duplicate verification. All plan T1–T6 outcomes remain traceable, and no open checklist item or resource assumption was changed.

## Implementation evidence — 2026-11-13

The user explicitly authorized feature 006 implementation with U1 treated as
non-blocking. Checklist markers and the stored feature pointer were left unchanged.
Every task received a fresh Worker and a distinct fresh Validator using the
specified models and reasoning levels. Workers wrote tests before implementation;
all six outcomes were independently accepted on cycle 1. T002's subsequent
formatting-only correction was confirmed by the same Validator.

| Task | Worker / Validator | Independent acceptance evidence |
| --- | --- | --- |
| T001 | W1 / V1 | 140 settings/codec/contract tests plus 45 architecture tests; focused Ruff and mypy passed |
| T002 | W2 / V2 | 31 detector tests; 1,625 independent exact centered-average comparisons; focused Ruff and mypy passed |
| T003 | W3 / V3 | 63 planner/range/manifest tests plus 45 architecture tests; 1,000 seeded exhaustive exact-cost comparisons with containment and silence-only overlap checks; focused Ruff and mypy passed |
| T004 | W4 / V4 | 52 CLI tests including installed entry points outside the repository; focused Ruff and mypy passed |
| T005 | W5 / V5 | 119 controlled Service, composition, artifact/PCM, Infrastructure, architecture, documentation and installed CLI tests; focused Ruff and mypy passed |
| T006 | W6 / V6 | 145 consumer tests passed, 1 native ASR test deselected; legacy tasks, overlapping WAV order and diarization union verified |

Final Orchestrator checks used the existing Python 3.12 environment and added
`.venv/bin` to PATH for installed CLI subprocesses:

- Combined suite excluding `real_vad`, `real_asr`, and `real_diarization`:
  **1,204 passed, 14 deselected**.
- `ruff check src`: passed.
- `mypy src`: passed, 47 source files.
- Required native VAD gate, executed outside the sandbox:
  `pytest tests/acceptance/test_sample_workflow.py --real-vad-required -q`:
  **11 passed**. Reference manifest differences remained diagnostic.
- `git diff --check`: passed.

Coverage review: T001/T002/T003/T004 establish settings, detection, exact optimal
partitioning, independent padding and CLI validation. T005 proves AC1–AC5 through
complete artifacts, exact PCM including reused silence, empty output, original
interval persistence, matching metadata, terminal artifact-specific failures and
custom settings through real composition. The native gate verifies project-owned
integration and artifact invariants. T003/T006 establish ordered overlap, legacy
consumer compatibility and diarization union under ADR-0002. No dependencies,
vendored sources, AGENTS.md files or historical specifications were changed.
Native ASR and diarization inference were not run for this preparation feature.
Existing ignore patterns were sufficient. No `.specify/extensions.yml` exists;
pre/post implementation hooks were skipped according to the skill.


## Phase 5: Convergence

- [X] T007 CRITICAL: Add explicit parameter and return annotations to all functions in `tests/unit/domain/test_segment_planning.py` per Constitution: Engineering Standards ("New or changed functions MUST declare parameter and return types where supported") and T003 (contradicts).

**Finding**: F1. All 19 functions in this new T003 test module lack return
annotations; helpers and parameterized tests also omit parameter annotations,
including the `bare` helper's keyword arguments. Existing production type checks
cover `src` and therefore do not establish compliance for this test module.

**Owner**: fresh Worker W7 (`gpt-6.1-sol`, low); **Validator**: distinct fresh V7
(`gpt-6.1-sol`, medium); root remains Orchestrator. Follow the existing three-cycle
review limit. **Dependencies**: T003; execute after the existing completed tasks.
**Exclusive file**: `tests/unit/domain/test_segment_planning.py`.
**Classification**: test code; outside the architecture entity-classification scope.
**Assumptions**: preserve every fixture, assertion, partition oracle, setting value
and runtime expectation. No production behavior, dependencies or configuration change.

1. Run the existing planner suite before editing -> verify: establish passing
   behavior for this annotation-only correction.
2. Annotate all helper and test parameters (including variadic keyword parameters)
   and returns using precise types for the existing valid and invalid-input cases
   -> verify: an AST inspection finds no missing function annotations in this file,
   with no behavior changes or blanket `Any` annotations merely to bypass typing.
3. Run the same planner suite and focused Ruff with `--no-force-exclude`; have V7
   inspect annotations against actual call sites and compare the outcome with T003
   and this acceptance -> verify: all existing tests pass and every function has
   explicit parameter and return types without weakening assertions.

**Acceptance criteria / test plan**: all 19 functions have complete explicit
annotations, including `ranges`, `bare`, `exhaustive`, and all parameterized tests;
existing algorithm and padding assertions remain intact; the existing planner
suite passes before and after, and focused Ruff passes. No new behavioral tests
or production changes are needed for this annotation-only work.


### T007 implementation evidence — 2026-11-13

Fresh W7 implemented the annotation-only correction; distinct fresh V7 accepted
cycle 1. All 19 functions have explicit parameter and return annotations, including
variadic keyword arguments and invalid-input test values, without `Any`.

- Planner suite: 35 passed before and after; V7 independently confirmed 35 passed.
- Focused Ruff with `--no-force-exclude`: passed for Worker and Validator.
- AST annotation audit: all 19 functions fully annotated.
- After removing annotations and the added `Sequence` import, executable AST hash
  matches the pre-edit baseline. Assertions, fixtures, settings and oracle are unchanged.

T001–T007 are complete. Existing combined, source-quality and native gate evidence
above remains applicable; annotation-only test changes did not justify repeating
those gates or native inference. No application code or checklist markers changed.
No `.specify/extensions.yml` exists; pre/post hooks were skipped.
