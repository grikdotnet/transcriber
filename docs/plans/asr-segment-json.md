# ASR Transcript grouped by Speech Segment

**Date**: 2026-10-19
**Status**: Design interview complete; formalized in
[005-asr-segment-json](../../specs/005-asr-segment-json/spec.md) and its
[implementation plan](../../specs/005-asr-segment-json/plan.md).
The 2026-10-19 follow-up request authorized specification and planning artifacts;
implementation remains a separate phase.

## Confirmed requirements

- Replace the flat JSON Transcript with a top-level `segments` object.
- Key each Segment Transcript by the Speech Segment filename without its extension,
  for example `segment-0000` for `segments/segment-0000.wav`.
- Each Segment Transcript contains `language` and an ordered `spans` array.
- Each published span contains `span` and `confidence`, as in the requested example.
- The language belongs to the Segment Transcript and comes from that Speech Segment's ASR result.
- Replace `transcripts-{model-id}/transcript.json` in place. Do not add a compatibility
  mode or migrate existing artifacts.
- Preserve existing ICU NFKC span boundaries and confidence calculation:
  `exp(min(contributing token log probabilities))`.
- Include every successfully recognized Speech Segment, including segments whose
  `spans` array is empty. Continue rejecting a Segment Manifest with no Speech Segments.
- Extract language only from the initial `language VALUE<asr_text>` marker in the
  provider-exposed token stream. Do not substitute the requested language or infer
  language from transcript text. Do not add a final-assistant-content comparison.
- Preserve the language label received from the provider. A code-switched Speech
  Segment retains the one initial label and its existing segment boundary.
- Consequently, the provider label `None`, when present, is the string `"None"`,
  rather than an application-generated unknown-language label.
- When no valid initial language marker is present in an otherwise successful
  provider result, publish `"language":"None"`. This includes marker-free text,
  empty token lists, and absent whole token-probability lists accepted by the
  existing provider contract. Do not publish JSON `null` or omit the field.
- The published string `"None"` does not distinguish a received `None` label
  from the absence of an initial language marker.

```json
{"segments":{"segment-0000":{"language":"English","spans":[{"span":"H","confidence":0.93},{"span":"e","confidence":0.87}]}}}
```

## Design tree

- Artifact contract: grouping, field names, path, replacement behavior, empty
  segments, normalization, and confidence are settled (Q1-Q3).
- Segment language: initial provider marker is the source; preserve its label and
  keep code-switched speech in the existing Speech Segment (Q4-Q5).
  - Missing marker: use the string `"None"` and preserve successful recognition (Q6).
- Design confirmation: the follow-up request to create the next specification
  authorizes formalizing these decisions; production implementation is a later phase.

## Resolved interview decisions

| Question | Decision |
| --- | --- |
| Q1 | Replace the existing artifact at the same path with exactly the requested schema; no migration or compatibility mode. |
| Q2 | Keep the existing NFKC span boundaries and minimum contributing token probability as confidence. |
| Q3 | Keep every successfully recognized Speech Segment, including empty span arrays; empty Segment Manifests remain invalid. |
| Q4 | Take language from the initial `language VALUE<asr_text>` marker received from the ASR provider. |
| Q5 | Preserve the provider label; code-switched Speech Segments retain one label and existing boundaries. |
| Q6 | When there is no marker, publish the string `"None"`. |

For example, a successful empty recognition without a marker produces:

```json
{"segments":{"segment-0000":{"language":"None","spans":[]}}}
```

## Existing behavior relevant to the design

- The existing artifact contract is defined in
  `specs/003-normalized-token-json/contracts/transcript-json.md`.
- The Qwen codec removes an initial language marker from provider-exposed tokens and
  returns tokens without language in `src/transcriber/protocol/qwen_asr.py`.
- An explicitly requested language currently supplies an assistant prefix in the request.
  The requested value alone is not proof of language returned by recognition.
- The existing confidence is `exp(min(contributing token log probabilities))`.
- Normalization finishes independently for every Speech Segment; the Transcript then
  flattens the resulting spans in `src/transcriber/domain/transcript.py`.
- ASR rejects a Segment Manifest containing no Speech Segments.
- This document describes a future contract. Production code and historical feature
  specifications retain their existing behavior until a new specification is approved.

## Entities, architectural layers, and relationships

| Entity or component | Layer | Responsibility and relationships |
| --- | --- | --- |
| `QwenRecognitionResult`, `decode_qwen_response`, initial-prefix extraction helper | Protocol | Extract the initial provider label alongside ordered transcript tokens; remove metadata while preserving transcript token provenance and scores. The prefix can cross token boundaries. |
| `RecognitionResult` and its validation | Infrastructure | Carry the provider-neutral language value alongside tokens without interpreting Qwen control syntax. |
| Qwen result mapping in `build_application` | Composition | Map Protocol language and tokens into the Infrastructure result. |
| `NormalizationSpan`, new `SegmentTranscript`, `Transcript` | Domain | A Segment Transcript associates one Speech Segment identity with its language and ordered spans. A Transcript owns Segment Transcripts in manifest order and derives full text/context from their spans. Preserve synchronous NFKC processing and scoring. |
| `RecognizeSegments.recognize` | Service | Associate each Recognition Result with the current manifest filename stem; complete one Segment Transcript per Speech Segment; publish only after successful recognition and cleanup. |

Domain accepts primitive language and segment identity values; Domain does not import
Infrastructure result types. Infrastructure does not import Qwen Protocol types;
Composition owns the mapping. Do not change Infrastructure file publication behavior,
CLI grammar, or add a new layer. Any changed helper belongs to the same layer as its
owning component above.

## Assumptions and scope

- This is a follow-up to feature 003. The next specification must explicitly replace
  feature 003's flat Transcript schema and requirements that language be discarded.
- Existing validated manifest filenames provide unique segment identities. Derive
  keys from filenames and preserve manifest order; do not lexically sort object keys
  or assume numbering stops at four digits. Consumers use the Segment Manifest for
  chronology rather than relying on JSON object ordering.
- Preserve compact UTF-8 JSON and one final LF. Publish exactly the requested fields.
- Preserve recognition context, token authority, score precision, later literal
  language-looking text, metadata validation, timeouts, progress, cancellation,
  provider cleanup, and atomic replacement. Missing language is successful and
  uses the string `"None"`.
- Keep existing request construction, including an explicitly requested language's
  assistant prefix. A supplied prefix is not returned language evidence.
- Preserve current malformed-metadata rules: empty initial label or initial
  `<asr_text>` without a label fails; incomplete prefixes and prefixes with a line
  break remain literal text under the existing parser contract. Missing-language
  policy uses `"None"` when no valid initial marker is extracted. The fallback
  does not turn an existing malformed-response failure into a success.
- Preserve any non-empty single-line label accepted by the current prefix parser;
  add no language whitelist, label translation, or normalization.
- Spans are NFKC Normalization Spans and can contain more than one character.
- No timestamps, diarization changes, language-based splitting, application language
  detection, migration tool, compatibility flag, or probability calibration.
- No ADR is needed for the straightforward schema change. Reconsider only if the
  interview produces a decision with substantial reversal cost and non-obvious trade-offs.

## Implementation tasks and parallel assignments

The root agent is Orchestrator. Each task receives a fresh Worker and a separate
fresh Validator with clean task-specific context. Workers use `gpt-6.1-sol` with
`low` reasoning; Validators use `gpt-6.1-sol` with `medium` reasoning. Each Worker
submits evidence to the named Validator; each Validator reports to Orchestrator.
Revisions reuse the same task's pair, for at most three review cycles, as required
by constitution 2.3.0.

### T1 — Carry provider language through recognition boundaries

**Owner**: Worker W1; **Validator**: V1; **Dependencies**: final design confirmation.
**Files**: Qwen Protocol codec, Infrastructure Recognition Result, Composition
mapping, and corresponding focused unit tests. T1 can run alongside T2.

1. Write tests for initial marker language extraction and mapping -> verify:
   cases cover prefixes spanning tokens, metadata sharing a token with transcript
   text, exact labels including `None`, later literal markers, and the `"None"`
   fallback for successful results without an initial marker.
2. Extend typed results and preserve the initial label -> verify: focused Protocol,
   Infrastructure, Composition, and architecture tests pass without changing token
   IDs, transcript text, or token log probabilities.

**Acceptance criteria**: language reaches the provider-neutral result unchanged;
requested language and assistant content cannot supply a missing label; malformed
tokens and abnormal completion retain their existing failures. An otherwise
successful result without an initial marker carries the string `"None"`.

### T2 — Assemble and encode Segment Transcripts

**Owner**: Worker W2; **Validator**: V2; **Dependencies**: final design confirmation.
**Files**: Domain Transcript and focused Domain tests. T2 can run alongside T1;
T2 uses primitive language inputs and does not change shared provider fixtures.

1. Write Domain tests for grouped spans and exact JSON -> verify: cases specify
   segment keys, separate labels, empty spans, `"None"` labels, NFKC boundaries,
   scores, full text, and recognition context.
2. Add Segment Transcript ownership and grouped encoding -> verify: Domain tests
   pass, spans never cross Speech Segment boundaries, and context equals the
   existing concatenation without added separators.

**Acceptance criteria**: one entry per completed Speech Segment in insertion order;
only `language` and `spans` inside each entry; only `span` and `confidence` inside
each span; unchanged normalization/scoring, UTF-8 encoding, and final LF.

### T3 — Associate results with manifest segments and verify publication

**Owner**: Worker W3; **Validator**: V3; **Dependencies**: T1 and T2 accepted.
**Files**: recognition Service, shared ASR test fixtures, Service tests, contract
tests, acceptance tests, and affected integration fixtures.

1. Write workflow tests before Service changes -> verify: fixtures specify two
   different segment labels, an empty result, manifest filename stems and order,
   existing context/progress, and previous-artifact preservation on failure.
2. Connect each provider result to its Segment Transcript -> verify: focused
   workflow, contract, and atomic-publication tests pass.

**Acceptance criteria**: every manifest segment appears once in successful output;
no segment overwrites another; no partial Transcript is published; failures,
cancellation, cleanup failures, and progress retain their existing behavior,
including successful marker-free recognition with the `"None"` label.

### T4 — Document and validate the public contract

**Owner**: Worker W4; **Validator**: V4; **Dependencies**: T3 accepted.
**Files**: README/current CLI documentation, new feature contract and examples,
and any existing real-provider test assertions that consume the old schema.

1. Update consumer examples and assertions -> verify: examples match the exact new
   schema and explain empty spans, label authority, and missing-language behavior.
2. Run the required checks -> verify: `uv run pytest -m 'not real_asr' -q`,
   `uv run ruff check .`, and `uv run mypy src` pass; review changes against
   the approved specification, task criteria, and architecture classifications.

**Acceptance criteria**: current documentation describes the replacement format;
historical specifications are explicitly superseded by the new specification
rather than silently rewritten; controlled tests verify application behavior.
Real-provider checks, if run, verify parsing/mapping and never language accuracy.

## Test plan

Write behavioral tests before production code within each task. Use controlled
provider responses and existing fakes; no model download or GPU is needed to
verify the schema and application-owned language extraction.

- Protocol: exact initial labels, split markers, shared control/text tokens,
  marker-only empty recognition, literal later markers, missing tokens/marker,
  malformed metadata, and unchanged token provenance and validation.
- Boundary mapping: language survives Protocol -> Composition -> Infrastructure;
  no substitution from requested language or assistant content.
- Domain: multiple segments with different labels, empty spans, exact field sets,
  confidence precision, compatibility expansions and combining sequences, and
  normalization reset at segment boundaries. Reuse existing NFKC/scoring tests.
- Service/contract: filename-derived keys in manifest order, per-segment progress,
  unchanged normalized recognition context, one final LF, and complete replacement
  of a previous artifact only after provider cleanup.
- Failure paths: provider failure, malformed response, cancellation, span overflow,
  cleanup failure, and publication failure preserve previous artifact bytes and
  leave no attempt-created temporary Transcript artifact.
- Missing-language success cases across Protocol, Service, and public artifact
  tests: marker-free non-empty tokens, explicitly empty tokens, absent whole
  token-probability lists, and explicit requested language with a marker-free
  result all publish `"language":"None"`. A received `None` label publishes the
  same string. A malformed initial marker still fails under existing rules.
- Run focused checks per task, then the full non-real suite, lint, type checks,
  and architecture checks once integrated. Do not test provider language accuracy
  or assert that final assistant content equals the exposed token stream.
