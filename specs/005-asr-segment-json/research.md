# Research: ASR Segment JSON

**Date**: 2026-10-19
**Input**: `spec.md`, `docs/plans/asr-segment-json.md`, repository inspection,
and a read-only Phase 0 research agent. All contract decisions are resolved.
No new technology or dependency is selected; external research is unnecessary.

## R1 — Extend existing normalization and scoring

**Decision**: Reuse Python 3.12, pinned PyICU 2.16.2, ICU boundary detection,
the 16,384-byte pending-span limit, and `exp(min(log probabilities))`.

**Rationale**: `src/transcriber/domain/transcript.py` already normalizes each
segment independently. The feature changes result association and encoding,
not normalization or probability semantics.

**Alternatives considered**: Replacing ICU or splitting by characters/words
would change approved span semantics. Maintaining a second normalized text
collection would introduce another source of truth.

## R2 — Extract language once in Protocol

**Decision**: Extend the existing initial-prefix helper and `QwenRecognitionResult`
in `src/transcriber/protocol/qwen_asr.py` to return language with retained tokens.
All successful no-marker paths, including early missing-list returns, use `"None"`.

**Rationale**: The existing helper already handles split markers, metadata/text
overlap, token provenance, and later literal markers. Preserve accepted non-empty
single-line labels exactly, including spaces and whitespace-only labels. Empty
labels and initial `<asr_text>` without a language still fail; incomplete prefixes
and CR/LF-containing labels retain existing literal-text behavior.

**Alternatives considered**: Parsing `message.content` again, requested-language
fallback, language detection, whitelisting, trimming, JSON null, or failure on
an absent marker conflict with the approved decisions or existing behavior.

## R3 — Carry a typed provider-neutral string

**Decision**: Add language to Infrastructure `RecognitionResult`, validate it as
non-empty text without CR/LF, and copy it explicitly through Composition's
`decode_qwen_recognition_response` mapper. The wire-format fallback is resolved
in Protocol; Domain receives primitive identity/language arguments.

**Rationale**: `architecture/layers.md` prohibits Infrastructure importing Protocol
or Domain and prohibits Domain importing Infrastructure. Existing Composition
mapping already bridges Protocol tokens and Infrastructure tokens.

**Alternatives considered**: Passing the entire Infrastructure result into Domain
or importing Qwen types into Infrastructure violates the layer rules. Untyped
result dictionaries lose existing boundary validation.

## R4 — Preserve segment identity and context

**Decision**: Add Domain `SegmentTranscript` and retain ordered completed segments.
Finish a segment using primitive filename stem and language arguments. Derive
Transcript text, any aggregate span view, and recognition context from segment
spans. Service derives the stem from the validated POSIX manifest path.

**Rationale**: `src/transcriber/domain/manifest.py` requires unique index-derived
filenames and order. `:04d` is a minimum width; lexical sorting differs from
manifest order after index 9999. Empty segments must remain represented.

**Alternatives considered**: Recreating IDs from loop counters ignores the filename
contract; sorting JSON keys can alter chronology; flattening and later attempting
to recover segment ownership loses empty results.

## R5 — Reuse atomic publication and request behavior

**Decision**: Keep Service's cleanup-before-publication sequence and Infrastructure's
existing atomic writer. Preserve request prefill, CLI, timeouts, and per-segment
progress. No new real-model checkpoint is required for this feature.

**Rationale**: `recognize_segments.py` already publishes once after all segments
and successful cleanup. `asr_files.py` and the atomic writer preserve prior bytes
and remove staged files. Controlled fixtures prove the new application-owned
extraction/mapping without claiming provider language accuracy.

**Alternatives considered**: Incremental output weakens failure guarantees;
changing request language behavior expands scope; a required hardware checkpoint
does not add evidence for controlled schema mapping.

## Verification implications

- Extend current unit, contract, integration, and acceptance tests, rather than
  adding a framework. Update local Protocol-to-Infrastructure test mappers too,
  including the existing optional real-ASR acceptance test.
- T1 provider propagation and T2 Domain grouping can run in parallel after agreeing
  the `finish_segment(*, segment_id: str, language: str)` seam. Shared fixture
  and Service integration changes follow both tasks.
- `uv run pytest -m 'not real_asr' -q` still includes `real_vad` and
  `real_diarization`; do not describe that command as universally hardware-free.
  Focused controlled ASR checks and a suite excluding all three real markers are
  available without models. Do not count skipped hardware checks as evidence.
- No existing ADR conflicts; the current ADRs concern diarization. The schema
  replacement needs no additional architectural decision record.
