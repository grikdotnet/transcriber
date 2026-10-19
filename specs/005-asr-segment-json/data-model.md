# Data Model: ASR Segment JSON

See [spec.md](spec.md) for requirements and [plan.md](plan.md) for layer ownership.
This model extends existing ASR types without changing manifests or audio artifacts.

## Entities and relationships

| Entity | Fields / values | Relationships and validation |
| --- | --- | --- |
| Speech Segment | Existing `index`, POSIX `path`, timing/sample fields | Segment Manifest owns segments in chronological order. Existing validation requires unique `segments/segment-{index:04d}.wav` paths and contiguous indices. |
| Recognition Token | Existing `token_id: int`, `text: str`, `log_probability: float` | One result owns ordered tokens. Token text/log probability retain their existing validation and scoring semantics. |
| Qwen Recognition Result | Ordered Protocol tokens; `language: str` | One completed response for one segment. Protocol extracts the initial label, or uses `"None"` on every successful no-marker path. |
| Provider-neutral Recognition Result | Ordered Infrastructure tokens; `language: str` | Composition explicitly maps both fields. Validate language as non-empty text with no CR/LF; spaces and unusual labels remain valid. No Qwen syntax in Infrastructure. |
| Normalization Span | Existing internal `text: str`, `probability: float` | Non-empty NFKC text and finite minimum contributing token probability in [0,1]. One token may contribute to multiple spans and vice versa. Public fields are `span`/`confidence`. |
| Segment Transcript | `segment_id: str`, `language: str`, ordered `spans` | One completed Speech Segment. Identity is the validated filename stem. Zero spans is valid. Language is always a string, including fallback `"None"`. |
| Transcript | Ordered completed Segment Transcripts and current normalization state | Owns segment associations and derives aggregate spans/text/context; no independently stored full normalized text or second authoritative flat span list. |

## Cardinality and identity

- A successful ASR Task has one Transcript and at least one Segment Transcript.
- Each manifest Speech Segment corresponds to exactly one Segment Transcript.
- Every Normalization Span belongs to exactly one Segment Transcript.
- The published `segments` object uses `segment_id` as its key; do not repeat the
  ID as a field or replace the ID with array position or language.
- Segment identifiers use the filename's actual stem, with at least four index
  digits under the current manifest contract. Do not sort IDs lexically.

## Language extraction and validation

For provider-exposed concatenated token text beginning with a complete valid
`language VALUE<asr_text>` prefix, retain `VALUE` exactly and remove the prefix.
`VALUE` is non-empty and contains neither CR nor LF. Preserve case, Unicode,
spaces, whitespace-only labels, and `None`; do not strip or NFKC-normalize labels.
Initial metadata may span tokens or share a token with transcript text.

If no valid initial marker exists in an otherwise successful response, use the
string `"None"`. This includes empty or absent whole token-probability lists.
Do not obtain a label from requested language or final assistant content.
There is no optional/null language state in the completed application result.

Existing initial `<asr_text>` without a language and empty-value metadata fail.
Incomplete prefixes and values containing CR/LF remain literal text with fallback
language, as before. Malformed token fields and abnormal completion still fail.
Later marker-looking sequences never change the language or segment boundary.

## Segment completion and state transitions

1. Create a Transcript -> verify: there are no completed segments or pending spans;
   Service still rejects empty manifests before starting recognition.
2. Consume a successful provider result's tokens -> verify: existing NFKC boundary
   and score processing applies only to the current Speech Segment.
3. Call `finish_segment(*, segment_id: str, language: str)` -> verify: flush pending
   normalization, retain one completed Segment Transcript even with zero spans,
   and reset current-segment normalization state.
4. Request context for the next segment -> verify: context derives from completed
   segment span text in manifest order with existing length/trimming behavior;
   no language label, filename, or added separator enters context.
5. Complete all segments and stop the provider -> verify: only successful cleanup
   permits one grouped encoding and atomic publication.
6. Fail or cancel -> verify: unfinished state is not published and any prior
   complete artifact remains unchanged.

The Service is responsible for one completion call per validated manifest entry.
The Domain completion seam consumes primitives, not Infrastructure result objects.

## Serialization mapping

| Internal value | Published location |
| --- | --- |
| Segment Transcript identity | Member key under `segments` |
| Segment Transcript language | `segments.<id>.language` |
| Segment Transcript spans | `segments.<id>.spans`, preserving array order |
| Normalization Span `text` | `span` |
| Normalization Span `probability` | `confidence` |

No token ID, log probability, full transcript string, timestamp, count, requested
language, or duplicate segment identity is published. Full artifact constraints
are in [contracts/transcript-json.md](contracts/transcript-json.md).
