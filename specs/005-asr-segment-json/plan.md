# Implementation Plan: ASR Segment JSON

**Branch**: `005-asr-segment-json` | **Date**: 2026-10-19 | **Spec**: [spec.md](spec.md)

**Input**: `specs/005-asr-segment-json/spec.md`, derived from
`docs/plans/asr-segment-json.md` and the resolved design interview.

## Summary

Replace flat Transcript JSON in place with filename-keyed Segment Transcripts.
Protocol retains the initial provider language label or uses the string `"None"`.
Composition carries language through the typed Infrastructure result. Domain
retains each segment's ordered NFKC spans and encodes `span`/`confidence` fields.
Service supplies filename identity and language at each segment boundary, then
uses the existing atomic publication after successful provider cleanup.

## Technical Context

**Language/Version**: Python `>=3.12,<3.13`.

**Primary Dependencies**: Existing `PyICU==2.16.2`, standard-library dataclasses,
JSON and path handling, and bundled Qwen/llama.cpp adapter. No dependency change.

**Storage**: Existing local manifest/WAV artifacts and atomic
`transcripts-{model-id}/transcript.json`.

**Testing**: Existing pytest 9.0.2, ruff 0.15.5, mypy 1.19.1; controlled provider
fixtures and architecture checks. No new real-provider acceptance gate.

**Target Platform**: Existing local/offline transcription CLI environment.

**Project Type**: One Python CLI/service project with six existing layers.

**Performance Goals**: Preserve synchronous processing, existing 16,384-byte
pending-span bound, context limit, and one progress event per segment. No new
latency/throughput target or additional full-text source of truth.

**Constraints**: Exact replacement schema; no language inference/request fallback,
label conversion, new runtime, queue, output migration, or compatibility mode.

**Scale/Scope**: Reuse controlled 1/100-segment cases and one mixed multi-segment
case; cover numbering beyond 9999 in Domain grouping. Existing ASR workflow and
lifecycle remain unchanged.

**Clarification status**: All six interview decisions resolved, including missing
marker -> string `"None"`. Phase 0 findings are in [research.md](research.md).

## Constitution Check

**Before Phase 0 — PASS**:

- Test-first development: each behavior task writes tests before production changes.
- Architecture: all changed entities are assigned one existing layer below; Domain
  accepts primitives and Composition bridges provider result types.
- Simplicity: extend existing parser, accumulator, and atomic publisher; no new
  dependency, framework, alternate representation, or compatibility switch.
- Traceability: T1-T3 below map to FR-001–FR-017 and SC-001–SC-005.
- Completeness: tasks include owners, validators, dependencies, acceptance criteria,
  deterministic checks, assumptions, non-goals, and a test plan.

**After Phase 1 — PASS**: Research, entity model, public/provider contracts, schema,
and quickstart agree on marker authority, string fallback, empty segments, and
unchanged lifecycle. No unresolved clarification or constitution exception.
This planning command stops before implementation and before generating `tasks.md`.

## Project Structure

### Documentation (this feature)

```text
specs/005-asr-segment-json/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── checklists/requirements.md
└── contracts/
    ├── transcript-json.md
    ├── transcript.schema.json
    └── execution-provider.md
```

`tasks.md` is a later `$speckit-tasks` output, not part of this command.

### Source Code (repository root)

```text
src/transcriber/
├── protocol/qwen_asr.py
├── infrastructure/execution_provider.py
├── domain/transcript.py
├── service/recognize_segments.py
└── composition/application.py
tests/
├── unit/{protocol,infrastructure,domain,service,composition}/
├── integration/infrastructure/
├── contract/
├── acceptance/test_asr_workflow.py
├── architecture/test_layer_dependencies.py
└── support/asr.py
```

**Structure Decision**: Extend the existing single project. File publication,
Controllers, CLI grammar, segmentation, and diarization need no behavior changes.
README and `docs/cli.md` will describe the new current artifact; historical
specifications remain intact and are explicitly superseded by this feature.

## Entities, architectural layers, and relationships

| Changed entity / members | Layer | Responsibility and dependencies |
| --- | --- | --- |
| `QwenRecognitionResult`, `decode_qwen_response`, reworked initial-prefix helper | Protocol | Extract exact initial language with retained typed tokens; apply `"None"` to all successful no-marker paths. Reuse existing metadata rules. |
| `RecognitionResult` and `__post_init__` | Infrastructure | Carry a non-empty single-line string and typed tokens; validate neutral data without importing Protocol. |
| Nested `decode_qwen_recognition_response` in `build_application` | Composition | Explicitly map Protocol language and tokens into Infrastructure result. |
| New `SegmentTranscript`, existing `Transcript` accumulation, segment completion, span/text/context access, encoding | Domain | Own ordered segments and spans; consume primitive identity/language; preserve NFKC/scoring and pure existing encoding. No Infrastructure imports or I/O. |
| `NormalizationSpan` | Domain | Reuse existing `text`/`probability` fields and algorithm; public field names change only during encoding. No independent scoring change. |
| `RecognizeSegments.recognize` | Service | Consume provider result, derive validated filename stem, complete a Segment Transcript, retain lifecycle/progress, publish once. |

Any added standalone helper belongs to the owning component's layer above. No
helper may bypass the documented dependency rules. Existing Infrastructure
publication adapters and Controller entities stay unchanged.

**Agreed implementation seam**: retain `Transcript.append_token(text,
log_probability)` and complete the current segment using
`Transcript.finish_segment(*, segment_id: str, language: str) -> None`.
Expose ordered completed Segment Transcripts. Derive aggregate span/text views
from segment spans instead of retaining a second flattened authoritative collection.
The existing `Transcript.encode()` remains the pure artifact encoding entry point.
Service calls completion once per provider result, including empty results.
Service extracts identity using POSIX filename-stem semantics on `segment.path`.

## Implementation work items and parallel boundaries

Orchestrator is the root agent. Each separate task receives a fresh Worker and
distinct fresh Validator with clean task-specific context. Workers use
`gpt-6.1-sol` / `low`; Validators use `gpt-6.1-sol` / `medium`. W1 submits to V1,
W2 to V2, and W3 to V3; Validators report independently to Orchestrator.
Revisions reuse the same task's pair, for at most three review cycles. Unresolved
work after cycle 3 stops for the constitution's manual-review summary and approval.

### T1 — Propagate provider language

**Owner**: W1; **Validator**: V1; **Order/dependencies**: first, parallel with T2.
**Owned files**: `protocol/qwen_asr.py`, `infrastructure/execution_provider.py`,
Composition mapper, focused unit tests for those components. Do not edit shared
`tests/support/asr.py` or Service/Domain files in T1.

1. Extend existing Protocol tests before changing the decoder -> verify: Protocol
   alone owns the exhaustive matrix for split/shared-token markers, exact unusual
   labels, explicit `None`, no marker, absent whole lists, literal later markers,
   and existing malformed failures. Add language assertions to current cases
   rather than creating a second parser matrix.
2. Add focused result-validation assertions and extend the existing Composition
   mapping test -> verify: Infrastructure covers only valid/invalid language
   values; one non-default language proves Composition copies the field. Neither
   layer repeats Protocol marker parsing cases.
3. Add language to typed results and map it explicitly -> verify: focused Protocol,
   Infrastructure, and Composition tests pass; retained token IDs,
   text, scores, and request bytes remain equivalent.

**Acceptance**: FR-007–FR-011; SC-002. Every successful result has a non-empty
single-line string language, exact returned label or `"None"`; no requested-language
or assistant-content fallback. Existing validation/completion failures persist.

### T2 — Group and encode Segment Transcripts

**Owner**: W2; **Validator**: V2; **Order/dependencies**: first, parallel with T1.
**Owned files**: `domain/transcript.py`, `tests/unit/domain/test_transcript.py`.
Use the agreed primitive segment-completion seam; do not edit shared fixtures.

1. Adapt existing normalization, scoring, context, boundary, and overflow tests
   to the segment-completion seam before production changes -> verify: existing
   expectations remain applicable without adding a parallel regression matrix.
2. Extend grouped encoding coverage -> verify: one combined fixture covers
   separate labels, empty spans, exact fields, UTF-8/final LF, and insertion order
   around IDs 9999/10000. Domain tests label pass-through, not marker parsing.
3. Add Segment Transcript ownership and grouped encoding -> verify: focused Domain
   tests pass, text/context match the old concatenation, and source spans never
   cross segment boundaries. Retain existing overflow behavior.

**Acceptance**: FR-004–FR-006 and FR-012–FR-013; SC-003–SC-004. Segment spans are
the sole retained source of normalized text; empty completed segments are kept.

### T3 — Integrate manifest association and document the contract

**Owner**: W3; **Validator**: V3; **Order/dependencies**: second, T1/T2 accepted.
**Owned files**: recognition Service, `tests/support/asr.py`, existing Service and
ASR acceptance tests, affected integration fixtures, README, `docs/cli.md`, and
applicable documentation assertions. Update local result mappers to copy language,
including the existing optional real-ASR test mapper. CLI grammar/static contract
tests need no new schema assertions.

1. Extend existing Service order/context/progress assertions and prepare one mixed
   controlled acceptance case before Service changes -> verify: differently
   labelled segments plus an empty marker-free segment cover filename stems,
   association, manifest order, progress, and requested-language independence.
   Retain and adapt the existing parameterized 1/100-segment test; add no second
   scale or exhaustive language matrix.
2. Supply each result's filename identity and language to segment completion ->
   verify: focused Service and controlled acceptance tests pass, including existing
   replacement, empty-manifest, failure, and cleanup cases. Update affected
   fixtures/assertions without adding another failure matrix. Reuse unchanged
   byte-oriented atomic-publication tests during the final integrated run.
3. Update current consumer examples -> verify: README, `docs/cli.md`, and existing
   documentation assertions agree on grouped fields, provider-label authority,
   `"None"` fallback, and empty spans. Historical specifications and AGENTS.md
   remain intact.

**Acceptance**: FR-001–FR-003 and FR-014–FR-017; SC-001/SC-005. No missing or
overwritten segment; unchanged publication and CLI behavior; current documentation
matches the contract. The numbering edge belongs to T2 and needs no duplicate
Service case or 10001 provider calls.

### Final verification gate

**Owner**: Orchestrator; **Dependencies**: T1-T3 accepted by their independent
Validators. This is the completion gate for the three tasks, not another
implementation task or another Worker/Validator pair.

1. Run one integrated suite excluding all three real-provider markers, plus lint
   and mypy -> verify: commands in `quickstart.md` pass. The suite includes existing
   publication, documentation, CLI, and architecture tests; do not rerun those
   files separately after the same successful integrated run without a new change
   or unresolved concern.
2. Review task evidence and scope -> verify: FR-001–FR-017 and SC-001–SC-005 have
   coverage and independent validation, with no unrelated behavior or dependency.

**Acceptance**: all success criteria have controlled evidence and final checks pass.
Native checks are optional and need an affected integration to justify execution;
there is no required second full-suite run or hardware provisioning task.

## Assumptions and non-goals

- The six interview decisions are fixed; this request authorizes specification and
  design artifact creation, not production implementation.
- Reuse existing validated unique filenames, request construction, ICU data,
  token authority, confidence calculation, 2048-code-point context behavior,
  metadata validation, and atomic publication.
- Preserve labels including whitespace exactly. Default missing language to the
  string `"None"`; do not distinguish absence from a received `None` label.
- Preserve partial-prefix/CR/LF literal handling and existing malformed-prefix
  failures. The fallback applies only to otherwise successful responses.
- No migration, legacy switch, code splitting by language, timestamps, language
  detection, new ASR model/runtime, score calibration, or diarization changes.
- No real-model accuracy gate or new required real-provider checkpoint.

## Test plan and independent verification

Each behavior task follows tests -> minimum implementation -> focused checks ->
refactor with the same checks. Required tests precede production changes; no
implementation is performed during this planning workflow.

| Coverage | Requirements / outcomes | Deterministic checks |
| --- | --- | --- |
| Initial/split/shared marker, exact labels including spaces/None, missing marker/list, malformed data, literal later markers | FR-007–FR-011; SC-002 | T1 extends existing Protocol matrix only |
| Neutral language value validation; explicit field propagation | FR-007–FR-009; SC-002 | T1 Infrastructure value tests and one existing Composition mapping test with a non-default label; no parser matrix |
| Grouping, empty spans, exact fields, label pass-through, UTF-8/final LF, order after 9999 | FR-004, FR-012–FR-013; SC-003–SC-004 | T2 combined Domain encoding fixture; no marker parsing or Service numbering duplicate |
| Scores, Unicode boundaries, segment reset, full text/context, overflow | FR-005–FR-006, FR-011; SC-003 | T2 adapts existing Domain regressions; no new normalization matrix |
| Filename association, distinct labels, empty fallback, requested-language independence, order/progress | FR-001–FR-003, FR-008–FR-009, FR-014; SC-001/SC-002 | T3 extends Service assertions and uses one mixed acceptance case |
| 1/100-segment coverage, replacement, empty-manifest rejection, failure/cancellation/cleanup/publication preservation | FR-011, FR-014–FR-017; SC-001/SC-005 | T3 adapts existing workflow fixtures/assertions; existing atomic-publication matrix runs unchanged at final gate |
| Current examples, CLI invariants, architecture, lint/types | all relevant FR/SC | Documentation changes in T3; existing suites, lint and mypy at final gate |

Each exhaustive matrix has one owning layer. Small mapping and end-to-end checks
prove boundaries are connected without replaying the matrix at every layer.
Acceptance scenarios may share test functions and fixtures. Existing regressions
are retained and adapted where necessary; this optimization removes duplicate new
work, not regression coverage. Focused checks during a task and one final integrated
run remain necessary because the final run verifies the combined changes.

Commands and expected outcomes are in [quickstart.md](quickstart.md). Focused ASR
checks require no model/GPU; the final suite excludes all three real markers.
Real-ASR assertions, if run, verify schema adaptation rather than language accuracy
or equality between final assistant content and exposed token strings.

## Complexity Tracking

No constitution violations or additional abstractions require an exception.
