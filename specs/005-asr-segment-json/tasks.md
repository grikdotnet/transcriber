# Tasks: ASR Segment JSON

**Feature**: `005-asr-segment-json`
**Input**: [spec.md](spec.md), [plan.md](plan.md), [research.md](research.md),
[data-model.md](data-model.md), [contracts/](contracts/), [quickstart.md](quickstart.md).
**Status**: Complete; T001–T003 independently accepted and final verification passed.

**Tests**: Test-first work is required by the project constitution and approved
plan. Tests, minimum implementation, and verification stay inside each task;
do not split them into extra tasks or duplicate existing regression matrices.

**Organization**: Exactly three independently reviewable tasks, organized by
primary user story. T003 integrates the components for all three stories. Setup
and foundation add no work; final verification is a gate, not a fourth task.
File paths below are relative to the repository root.

## Execution contract and assumptions

- Preserve the approved schema and six interview decisions: filename-stem keys,
  exact initial provider label, string `"None"` for no marker, retained empty
  segments, and unchanged NFKC/confidence semantics.
- Keep `Transcript.append_token(text, log_probability)` and complete segments
  through `Transcript.finish_segment(*, segment_id: str, language: str) -> None`.
  Domain consumes primitives, never Infrastructure result objects.
- Existing unique POSIX manifest filenames supply identity and order. No dependency,
  CLI grammar, request construction, migration, compatibility mode, publication
  adapter, or diarization behavior change is needed.
- Protocol owns exhaustive marker parsing; Infrastructure owns neutral value
  validation; Composition proves field mapping once; Domain owns grouping and
  encoding; Service/acceptance prove association and integrated behavior.
- Existing normalization, context, 1/100-segment, and failure regressions are
  adapted where needed. Acceptance scenarios may share fixtures and test functions.
- Read `AGENTS.md`, `docs/agents/domain.md`, `CONTEXT.md`,
  `.specify/memory/constitution.md`, and `architecture/layers.md` before execution.
  Do not edit AGENTS.md or historical specifications.

## Ownership and plan mapping

Task IDs follow user-story order; the plan names provider propagation before
Domain grouping. The mapping below preserves the plan's exact ownership.

| Executable task | Plan work item | Worker -> Validator | Dependencies |
| --- | --- | --- | --- |
| T001 / US1 | T2: Domain grouping | W2 -> V2 | None; primitive completion seam agreed above |
| T002 / US2 | T1: Provider language | W1 -> V1 | None; parallel with T001 |
| T003 / US3, integrating US1/US2 | T3: Integration and documentation | W3 -> V3 | T001 and T002 independently accepted |

The root agent is Orchestrator. Create a fresh Worker and a distinct fresh
Validator for each task, with clean task-specific context. Workers use
`gpt-6.1-sol` / `low`; Validators use `gpt-6.1-sol` / `medium`. Each Validator
checks the result against the task criteria, approved plan, tests, layers, and
scope, then reports to Orchestrator. Revisions reuse that task's same pair for
at most three review cycles; unresolved cycle-3 work stops for the constitution's
manual-review summary and authorization. Do not launch a Codex CLI inside an agent.

## Phase 1: Setup (shared infrastructure)

No new initialization, dependency, or tooling task. Reuse the existing Python 3.12,
PyICU, pytest, ruff, and mypy environment. `quickstart.md` records prerequisites;
do not add a setup checkbox solely to reread documents or run unchanged tooling.

## Phase 2: Foundational (blocking prerequisites)

No new shared infrastructure. The approved primitive segment-completion seam and
existing typed result boundaries permit T001/T002 to start independently. Keep
shared ASR fixtures and Service changes in T003 to avoid concurrent file edits.

## Phase 3: User Story 1 — Consume text by Speech Segment (P1)

**Goal**: Assemble and encode ordered Segment Transcripts while preserving existing
normalization, confidence, text, and context behavior.

**Independent test criterion**: A pure Domain fixture with explicit identities,
labels, tokens, and an empty segment yields the exact grouped JSON, preserves
insertion order beyond index 9999, and reconstructs unchanged text/context.
The public CLI is connected in T003; this checkpoint proves the Domain component.

- [X] T001 [P] [US1] Implement test-first Segment Transcript grouping and grouped JSON encoding in `src/transcriber/domain/transcript.py`, adapting and extending `tests/unit/domain/test_transcript.py` under the acceptance criteria below.

**Owner**: W2; **Validator**: V2; **Dependencies**: none; **Plan item**: T2.
**Layer**: Domain, including `SegmentTranscript`, `Transcript`, and reused
`NormalizationSpan`. Owned production/test files are exactly those in the checkbox.

1. Adapt existing normalization, scoring, context, segment-boundary, and overflow
   tests to explicit segment completion before changing production code -> verify:
   existing behavioral expectations remain, with no second regression matrix.
2. Extend grouped encoding coverage with one combined fixture -> verify: distinct
   exact labels, an empty span array, exact field sets/order, UTF-8 and final LF,
   and insertion order around `segment-9999` / `segment-10000` are specified.
3. Add Segment Transcript ownership and grouped encoding -> verify:
   `uv run pytest tests/unit/domain/test_transcript.py -q` passes; full text/context
   derive from segment spans, without duplicated authoritative flattened storage.

**Acceptance criteria**:

- Each completed segment retains its supplied identity, exact label, and ordered
  spans, including an empty segment. Domain does not parse language markers.
- Encoding uses only root `segments`, segment `language`/`spans`, and span
  `span`/`confidence`, with compact UTF-8 JSON and one final LF.
- Existing NFKC boundaries, minimum-token confidence, overflow limit, independent
  segment normalization, and 2048-code-point context behavior remain unchanged.
- FR-004–FR-006, FR-012–FR-013; SC-003–SC-004 have focused evidence. Leave Service,
  provider types, and shared ASR fixtures for their owning tasks.

## Phase 4: User Story 2 — Read the provider language (P1)

**Goal**: Retain the exact initial provider label and propagate a validated string
through Protocol, Composition, and Infrastructure results.

**Independent test criterion**: Controlled Qwen response bytes produce the specified
language and retained tokens; neutral result tests validate values, and one
Composition test proves a non-default label is copied without reinterpretation.

- [X] T002 [P] [US2] Implement test-first language extraction and typed result propagation in `src/transcriber/protocol/qwen_asr.py`, `src/transcriber/infrastructure/execution_provider.py`, and `src/transcriber/composition/application.py`, extending `tests/unit/protocol/test_qwen_asr.py`, `tests/unit/infrastructure/test_execution_provider.py`, and `tests/unit/composition/test_asr_application.py`.

**Owner**: W1; **Validator**: V1; **Dependencies**: none; **Plan item**: T1.
**Layers**: Qwen result/decoder/prefix helper -> Protocol; provider-neutral
`RecognitionResult` and validation -> Infrastructure; nested response mapper
in `build_application` -> Composition. No shared ASR fixture or Domain/Service edits.

1. Extend existing Protocol tests before the decoder -> verify: the existing
   parsing matrix asserts exact labels for initial/split/shared-token markers,
   unusual labels including whitespace, explicit `None`, absent marker, empty or
   absent whole probability lists, and later literal markers. Existing malformed
   metadata/token/completion cases retain failures. No parallel parser matrix.
2. Add neutral language-value validation assertions and extend the existing
   Composition token-mapping test with one non-default label -> verify:
   Infrastructure tests only value validity and Composition tests field copying;
   neither layer repeats Protocol marker cases.
3. Extend typed results, reuse the initial-prefix parser, cover all successful
   early returns with `"None"`, and map language explicitly -> verify:
   `uv run pytest tests/unit/protocol/test_qwen_asr.py tests/unit/infrastructure/test_execution_provider.py tests/unit/composition/test_asr_application.py -q`
   passes without changing retained token IDs/text/scores or request bytes.

**Acceptance criteria**:

- Language is always a non-empty string without CR/LF in completed result types.
  Preserve label case, Unicode, spaces, whitespace-only values, and `None` exactly.
- An otherwise successful no-marker result carries string `"None"`, never JSON
  null, requested language, or final-assistant-content fallback.
- Strip initial control text only, preserving transcript substrings and original
  token scores/IDs. Later marker-looking text remains literal.
- Preserve malformed-marker/token validation and successful-completion rules.
  Infrastructure imports no Protocol types; Composition owns the conversion.
- FR-007–FR-011; SC-002 have focused evidence without a real-model accuracy check.

## Phase 5: User Story 3 — Preserve empty segments and complete artifacts (P2)

**Goal**: Connect filename identities and provider labels to grouped output,
retain empty segments and publication guarantees, and document the current contract.

**Independent test criterion**: One mixed controlled workflow publishes differently
labelled segments and an empty marker-free segment under their filename stems.
Existing replacement/failure cases still preserve prior bytes and temporary-file
cleanup. This integration checkpoint completes the public behavior of US1/US2 too.

- [X] T003 [US3] Integrate and document the grouped contract test-first in `src/transcriber/service/recognize_segments.py`, `tests/support/asr.py`, `tests/unit/service/test_recognize_segments.py`, `tests/acceptance/test_asr_workflow.py`, `README.md`, `docs/cli.md`, and affected assertions in `tests/contract/test_asr_documentation_contract.py`.

**Owner**: W3; **Validator**: V3; **Dependencies**: T001 and T002 accepted;
**Plan item**: T3. **Layer**: Service for `RecognizeSegments.recognize`; shared
fixtures are test support, and consumer examples are documentation.

1. Extend current Service order/context/progress assertions and prepare one mixed
   acceptance case before Service changes -> verify: two non-empty differently
   labelled segments and an empty marker-free segment cover actual filename stems,
   association, manifest order, progress, and requested-language independence.
   Reuse the existing parameterized 1/100-segment case, replacement, empty-manifest,
   cancellation, malformed-response, overflow, and cleanup/publication-failure cases.
2. Update controlled result fixtures and all local Protocol-to-Infrastructure
   acceptance mappers, including the optional real-ASR mapper -> verify: fixtures
   carry explicit language where needed rather than silently dropping metadata.
   Existing neutral byte-oriented publication fixtures need no schema rewrite.
3. Derive each identity from the validated POSIX filename stem, pass that identity
   and returned language to segment completion, and retain existing lifecycle ->
   verify: every manifest segment appears exactly once, even when empty; context
   and progress remain unchanged; publication still follows successful cleanup.
4. Update README/CLI examples and affected documentation assertions -> verify:
   `uv run pytest tests/unit/service/test_recognize_segments.py tests/acceptance/test_asr_workflow.py tests/contract/test_asr_documentation_contract.py -m 'not real_asr' -q`
   passes and examples agree with `contracts/transcript-json.md`.

**Acceptance criteria**:

- FR-001–FR-003 and FR-014–FR-017; SC-001/SC-005 have evidence. The mixed case
  also proves cross-layer label propagation/fallback for SC-002.
- Empty marker-free recognition publishes `language:"None"`, `spans:[]`;
  marker-bearing empty recognition retains its exact label. Reuse existing empty
  cases or parameterization rather than introducing a second workflow matrix.
- Existing failures preserve prior artifact bytes and remove attempt-created
  temporary output. Existing empty-manifest failure and status/progress remain.
- Current docs describe replacement at the same path with no legacy mode or migration.
  CLI/static contract tests need no new schema assertions. Domain's numbering edge
  and Protocol's exhaustive marker matrix are not repeated at Service level.
- No Infrastructure publication, Controller, segmentation, diarization, model,
  dependency, historical-specification, or AGENTS.md behavior/edit scope is added.

## Phase 6: Polish and cross-cutting concerns — final gate

Documentation is already part of T003. No separate polish task, new test matrix,
or fourth Worker/Validator pair is needed.

**Owner**: Orchestrator; **Dependencies**: T001-T003 independently accepted.

1. Run one integrated suite and quality checks -> verify: the commands below pass
   and include existing CLI, atomic-publication, documentation, and architecture
   checks without a second full-suite pass.
2. Review all task evidence against `spec.md`, `plan.md`, FR-001–FR-017 and
   SC-001–SC-005 -> verify: all criteria have evidence, scope and layers agree,
   and missing optional native checks are not presented as executed tests.

```bash
uv run pytest -m 'not real_asr and not real_vad and not real_diarization' -q
uv run ruff check .
uv run mypy src
```

Additional native checks require an affected integration. Do not provision models
or hardware solely for this schema change. Repeat checks only for a new change,
failure, or unresolved concern; focused task feedback followed by final integration
is intentional and does not require replaying every task command afterward.

## Dependencies and user-story completion order

```text
Existing setup/foundation + agreed primitive seam
         |                              |
         v                              v
T001 [US1] Domain                 T002 [US2] Provider
         |                              |
         +---------------+--------------+
                         v
             T003 [US3 + US1/US2 integration]
                         |
                         v
                 Final verification gate
```

US1's Domain and US2's provider results are independently testable in the first
wave. US3 requires both components and completes public task-level behavior for
all three stories. Do not claim an independently releasable US1 CLI before T003.

## Parallel examples by user story

- **US1**: W2 executes T001 in Domain source/tests while W1 executes T002 in
  Protocol/Infrastructure/Composition source/tests. No shared file edits.
- **US2**: W1 executes T002 concurrently with T001; V1 reviews provider evidence
  independently of V2 reviewing Domain evidence. Respect the available agent-slot
  limit by scheduling validation as capacity becomes available.
- **US3**: W3 starts T003 only after both earlier tasks are accepted. No internal
  parallel split is needed: fixture, Service, acceptance, and documentation changes
  form one reviewable integration outcome and stay in the same task.

## Coverage and contract mapping

| Story / contract | Primary task | Shared completion evidence |
| --- | --- | --- |
| US1: segment grouping; Transcript JSON shape and schema | T001 | T003 manifest association and 1/100-segment output |
| US2: provider result language; exact label/fallback contract | T002 | T003 mixed workflow with requested-language independence |
| US3: empty coverage and complete publication | T003 | Existing Domain empty case, provider no-marker/list cases, and unchanged atomic-publication matrix |

Use `plan.md`'s test-ownership table for full FR/SC mapping. The JSON schema is a
consumer/documentation artifact; no validator dependency or new artifact reader
is an implementation task.

## Implementation strategy and MVP

1. Implement/test T001 and T002 in parallel -> verify: separate Validators accept
   both component outcomes and the agreed completion seam is preserved.
2. Integrate once through T003 -> verify: all three stories' public acceptance
   outcomes and current documentation agree without duplicate matrices.
3. Complete the final gate -> verify: the integrated feature is ready for review.

The smallest releasable MVP is the complete grouped contract across T001-T003:
language and empty-segment behavior are mandatory parts of US1's output format.
Do not introduce a temporary flat/grouped compatibility mode to release a partial
story. Primary task counts: US1 = 1, US2 = 1, US3 = 1; total = 3.


## Implementation evidence — 2026-10-19

All three Workers wrote or adapted tests before production changes. Each task was
accepted on review cycle 1 by a distinct Validator; no unresolved findings remain.

| Task | Worker / Validator | Independent validation |
| --- | --- | --- |
| T001 | W2 / V2 | 22 Domain tests; focused Ruff and mypy passed |
| T002 | W1 / V1 | 146 focused tests and 45 architecture tests; focused Ruff passed |
| T003 | W3 / V3 | 136 Service, acceptance, documentation, integration, and architecture tests passed; 1 real-ASR test deselected; focused Ruff passed |

Final Orchestrator verification used `UV_CACHE_DIR=/tmp/transcriber-uv-cache`:

- `uv run pytest -m 'not real_asr and not real_vad and not real_diarization' -q`:
  993 passed, 14 deselected.
- `uv run ruff check .`: passed.
- `uv run mypy src`: passed, 44 source files.
- `git diff --check`: passed.

Requirement review: T001 covers grouping, exact encoding/order, normalization,
confidence, and context (FR-004–FR-006, FR-012–FR-013; SC-003–SC-004). T002
covers exact provider labels, fallback, provenance, and retained validation
(FR-007–FR-011; SC-002). T003 covers filename association, empty segments,
replacement, progress/lifecycle, failure preservation, and documentation
(FR-001–FR-003, FR-014–FR-017; SC-001/SC-005), including integrated SC-002.
No new dependencies, CLI grammar, publication adapters, historical specifications,
or AGENTS.md changes were introduced. Existing ignore patterns were sufficient.
No `.specify/extensions.yml` exists; pre/post implementation hooks were skipped.
Optional native ASR, VAD, and diarization checks were not executed.
