# Feature Specification: ASR Segment JSON

**Feature Branch**: `005-asr-segment-json`

**Created**: 2026-10-19

**Status**: Draft

**Input**: Create the next specification from `docs/plans/asr-segment-json.md`
and the six resolved interview decisions. Replace the flat ASR Transcript with
Segment Transcripts containing provider language and scored NFKC spans.

## Clarifications

### Session 2026-10-19

- Q1: Replacement contract? -> Replace the existing artifact at the same path,
  with exactly the requested fields; no compatibility mode or migration.
- Q2: Confidence semantics? -> Keep existing NFKC span boundaries and the minimum
  probability of contributing Recognition Tokens.
- Q3: Empty recognition? -> Keep every successful Speech Segment with `spans:[]`
  when appropriate; empty Segment Manifests remain invalid.
- Q4: Language evidence? -> Take the value from the initial `language ` marker
  received from the ASR provider.
- Q5: Language labels and mixed speech? -> Preserve the initial provider label;
  do not convert labels or split code-switched Speech Segments.
- Q6: Missing language marker? -> Use the string `"None"`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Consume text by Speech Segment (Priority: P1)

A Transcript consumer locates recognized text by the corresponding Speech Segment
filename and reads the segment's language and scored Normalization Spans.

**Why this priority**: Segment identity is the central requirement and allows
consumers to associate recognition with prepared audio.

**Independent Test**: Complete a task with controlled results for two differently
labelled segments; inspect exact keys, field sets, text, confidence, and ordering.

**Acceptance Scenarios**:

1. **Given** `segments/segment-0000.wav` recognized as English and
   `segments/segment-0001.wav` recognized as French, **When** ASR succeeds,
   **Then** `segments` contains `segment-0000` and `segment-0001`, each with
   its own language and spans, in Segment Manifest order.
2. **Given** tokens `e` at probability 0.9 and combining acute plus `.` at 0.7,
   **When** one segment is assembled, **Then** spans are `é` and `.`, each at
   confidence 0.7, subject to existing numeric serialization precision.
3. **Given** one segment ends with `e` and the next starts with a combining acute,
   **When** recognition completes, **Then** normalization never joins source text
   across the Speech Segment boundary.
4. **Given** a previous flat Transcript, **When** a new task succeeds, **Then**
   the same artifact path contains only the new grouped format.

---

### User Story 2 - Read the provider language (Priority: P1)

A consumer receives the exact initial provider label for each Speech Segment,
or the string `"None"` when the provider supplies no initial marker.

**Why this priority**: Per-segment language is required and must not be confused
with the language requested by the caller.

**Independent Test**: Supply initial, split, missing, and later literal markers
in controlled provider tokens and inspect published language and span text.

**Acceptance Scenarios**:

1. **Given** initial `language English<asr_text>` metadata spanning tokens or
   sharing a token with text, **When** adapted, **Then** language is `"English"`;
   only transcript text retains token identity and score after prefix removal.
2. **Given** marker-free successful non-empty text, **When** published,
   **Then** language is `"None"`, even if a different language was requested.
3. **Given** initial `language None<asr_text>`, **When** recognition succeeds,
   **Then** language is the string `"None"`, with or without following text.
4. **Given** code-switched speech with an initial English label and a later
   `language Russian<asr_text>` sequence, **When** adapted, **Then** language
   stays `"English"` and the later sequence remains literal transcript text.
5. **Given** any label accepted by existing initial-marker rules, **When**
   published, **Then** case, spelling, Unicode, and spaces remain exact.

---

### User Story 3 - Preserve empty segments and complete artifacts (Priority: P2)

A consumer retains every successfully processed Speech Segment, including empty
recognition. A failed task leaves the previous complete Transcript usable.

**Why this priority**: Empty results must not remove audio associations, and the
schema replacement must retain existing publication guarantees.

**Independent Test**: Include empty results in the combined successful workflow
case, then reuse existing failure tests against a previous artifact; inspect
segment coverage, prior bytes, and temporary files.

**Acceptance Scenarios**:

1. **Given** successful empty recognition with an English initial marker,
   **When** published, **Then** the segment has `language:"English"`, `spans:[]`.
2. **Given** an empty or absent whole token-probability list in an otherwise
   successful result, **When** published, **Then** the segment remains present
   with `language:"None"`, `spans:[]`.
3. **Given** a previous complete artifact and provider, normalization, cleanup,
   cancellation, or publication failure, **When** the attempt ends, **Then**
   prior bytes are unchanged and attempt-created temporary output is absent.
4. **Given** a Segment Manifest with no segments, **When** ASR is requested,
   **Then** the existing manifest failure occurs without publishing a success.

### Edge Cases

- Empty initial labels or initial `<asr_text>` without `language VALUE` remain
  malformed metadata and fail; missing-language handling does not hide failures.
- Incomplete prefixes and labels containing CR/LF remain literal text under the
  existing parser contract; language is `"None"` when no valid marker is extracted.
- A non-empty label consisting of spaces remains accepted and unchanged. Add no
  trimming, whitelist, translation, or label normalization.
- A present malformed token list, invalid token field, or abnormal completion
  remains a provider failure. An absent whole list retains empty-success behavior.
- A segment with no non-empty normalized spans retains an empty array.
- Index-derived filenames beyond `segment-9999` retain manifest order; do not
  lexically sort segment keys or assume a maximum four-digit suffix.
- A received `None` label and a missing marker intentionally publish the same
  string. Do not use JSON `null` or omit language.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Successful tasks MUST replace
  `transcripts-{model-id}/transcript.json` with an object containing exactly one
  top-level member, `segments`.
- **FR-002**: `segments` MUST be an object with exactly one entry for every
  manifest Speech Segment, including segments with no spans.
- **FR-003**: Each key MUST be the segment filename without parent path or
  extension, such as `segment-0000` for `segments/segment-0000.wav`.
- **FR-004**: Each Segment Transcript MUST contain exactly `language` (string)
  and `spans` (ordered array). Each span MUST contain exactly `span` and `confidence`.
- **FR-005**: `span` MUST retain existing non-empty NFKC Normalization Span text.
  `confidence` MUST retain the minimum contributing token probability as a finite
  number in [0,1], without new rounding or calibration.
- **FR-006**: Spans MUST preserve recognition order within independently normalized
  segments. Joining span text in manifest order MUST reconstruct the existing
  normalized Transcript text without inserted separators or trimmed whitespace.
- **FR-007**: Language MUST be the exact initial `language VALUE<asr_text>` label
  in provider-exposed tokens. Remove the prefix while preserving retained text,
  token identities, and log probabilities. Control-only tokens contribute no score.
- **FR-008**: Otherwise successful results without a valid initial marker MUST use
  `"None"`, including marker-free text, empty token lists, and absent whole
  token-probability lists accepted by the existing contract.
- **FR-009**: The application MUST NOT infer language, substitute requested
  language, convert the label, inspect final assistant content for a fallback,
  or change language based on later marker-looking transcript text.
- **FR-010**: An initial `None` label MUST remain the string `"None"`.
  Code-switched speech MUST retain one initial label and existing segment boundaries.
- **FR-011**: Existing malformed-metadata, token-field, completion, and span-overflow
  validation MUST remain in force. Missing-language fallback MUST NOT hide failures.
- **FR-012**: Segment entries MUST be emitted in manifest order. Consumers MUST
  use the Segment Manifest for chronology independently of JSON object ordering.
- **FR-013**: The artifact MUST remain compact UTF-8 JSON with exactly one final
  LF and existing numeric precision. Emit `language`, `spans` in that order within
  segments, and `span`, `confidence` in that order within spans.
- **FR-014**: Recognition context, progress, CLI grammar, reported success path,
  status codes, provider lifecycle, and timeouts MUST remain unchanged.
- **FR-015**: Publication MUST follow successful recognition of every segment
  and successful provider cleanup. Failure/cancellation MUST preserve prior complete
  bytes and remove attempt-created temporary Transcript output.
- **FR-016**: Do not migrate existing artifacts or add a legacy output mode.
  An existing artifact changes only through a new successful task.
- **FR-017**: An empty Segment Manifest MUST continue to fail ASR; do not publish
  `{"segments":{}}` as a successful task result.

### Key Entities *(include if feature involves data)*

- **Transcript**: Ordered collection of Segment Transcripts for one ASR Task.
- **Segment Transcript**: One Speech Segment identity, its language label, and
  ordered scored Normalization Spans.
- **Recognized Language**: Provider-reported label for one segment; the published
  representation is `"None"` when no initial marker is available.
- **Normalization Span**: Existing non-empty independently normalized source span
  with the minimum probability of contributing Recognition Tokens.
- **Recognition Token**: Provider-emitted identity, Unicode text, and log probability
  after control removal; not itself published as an output entry.
- **Speech Segment / Segment Manifest**: Existing validated audio portion and
  ordered manifest supplying segment identity and chronology.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The existing controlled 1/100-segment cases and one mixed
  multi-segment case with distinct labels and an empty result produce exactly one
  correctly named entry per manifest segment, without lost, duplicate, or
  reassociated spans or labels.
- **SC-002**: Every language-matrix case (initial/split/shared-token marker,
  unusual exact label, `None`, absent marker, empty tokens, absent whole list,
  requested-language mismatch, and later literal marker) produces the specified
  language and retained transcript text.
- **SC-003**: Existing normalization/scoring fixtures retain equivalent span text,
  confidence, full Transcript text, and recognition context after grouping;
  no span combines source text from different Speech Segments.
- **SC-004**: Every controlled successful artifact has exactly the required field
  sets, string language, finite confidence, compact UTF-8 encoding, and final LF,
  including segments with empty span arrays.
- **SC-005**: Every controlled failure/cancellation case preserves prior bytes and
  leaves no attempt-created temporary Transcript. Existing CLI/progress checks
  pass without behavior changes.

## Assumptions

- The source interview is `docs/plans/asr-segment-json.md`; this specification
  formalizes the six decisions and introduces no new recognition capability.
- This feature builds on 002/003. It explicitly supersedes 003's flat Transcript
  schema, `text`/`probability` output fields, empty artifact `{"text":[]}`, and
  clauses requiring language to be discarded or absent from recognition results
  and Transcripts. All other requirements remain in force.
- Existing manifest validation already guarantees unique stems. Do not generalize
  accepted paths or change segmentation or manifest validation.
- Provider-exposed token text stays authoritative; existing final-content divergence
  remains accepted without comparison or reconstruction.
- Existing request construction, including explicit-language assistant prefill,
  remains unchanged. A supplied prefix alone is not returned language evidence.
- Controlled fixtures verify application extraction, mapping, association,
  serialization, and errors. Model language accuracy and probability calibration
  are outside acceptance criteria; no new real-model checkpoint is required.
- Acceptance scenarios describe observable outcomes, not separate required test
  functions. Reuse existing tests and combine compatible scenarios in one fixture;
  the implementation plan assigns each exhaustive behavior matrix to one layer.
- Timestamps, language-based splitting, diarization changes, language detection,
  additional output modes, and artifact migration are outside scope.
