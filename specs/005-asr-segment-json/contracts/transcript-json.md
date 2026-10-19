# Segment Transcript JSON artifact contract

## Publication and compatibility

Successful ASR Tasks atomically replace
`transcripts-{model-id}/transcript.json`. The CLI continues to report that path
through the existing success field. Publish only after every segment and provider
cleanup succeed. Failure/cancellation preserves previous complete bytes and removes
attempt-created temporary output. Existing artifacts are not migrated.

This contract replaces feature 003's flat Transcript schema and field names in
`specs/003-normalized-token-json/contracts/transcript-json.md`; the new provider
contract replaces language-discard requirements. Other 002/003 behavior remains
in force, including CLI grammar, progress, lifecycle, scoring, and normalization.
No legacy-format option or parallel output is introduced.

## Shape and byte representation

The document is compact UTF-8 JSON with exactly one final LF. The root has exactly
one member, `segments`, an object with one entry for every manifest Speech Segment.
Keys are filenames without parent path or extension. Emit entries in manifest
order, without lexical sorting. Use the Segment Manifest as chronology authority
when consuming a JSON object through a reader that does not retain member order.

Each entry has exactly these fields in order:

1. `language`: non-empty string, exact initial provider label or string `"None"`
   when no initial marker was received. JSON null and omitted fields are invalid.
2. `spans`: ordered array, including `[]` for successful empty recognition.

Each span has exactly these fields in order:

1. `span`: non-empty NFKC Normalization Span text.
2. `confidence`: finite JSON number in [0,1], using the existing minimum probability
   among contributing Recognition Tokens, with no new rounding or calibration.

Keep spaces and Unicode in labels and recognized text. Span boundaries follow
the existing ICU rules and need not correspond to characters, tokens, or words.
Joining `span` values within segments and then in manifest order reconstructs
the normalized Transcript text without invented separators or trimming.

Example document, followed by one LF in the actual file:

```json
{"segments":{"segment-0000":{"language":"English","spans":[{"span":"H","confidence":0.93},{"span":"e","confidence":0.87}]},"segment-0001":{"language":"None","spans":[]}}}
```

Exact successful empty-recognition bytes for one marker-free segment:

```text
{"segments":{"segment-0000":{"language":"None","spans":[]}}}\n
```

The `\n` above denotes the final LF byte rather than two literal characters.
All-empty tasks still retain every manifest entry. An empty Segment Manifest
remains an ASR failure; `{"segments":{}}` is not a successful task result.

## Language authority

Only a valid initial `language VALUE<asr_text>` prefix in returned provider tokens
supplies a label. Preserve `VALUE` exactly; no whitelist, translation, trimming,
case conversion, or Unicode normalization applies. A received `None` and a missing
marker intentionally publish the same string. A requested language, prefilled
request prefix, or final assistant content is not fallback evidence.

Later marker-looking sequences remain literal transcript text; code-switched
speech keeps one label and its original Speech Segment boundary. Existing malformed
metadata and provider errors retain their failures.

## Machine-readable validation

[transcript.schema.json](transcript.schema.json) defines the structural shape.
Additional semantic checks require the manifest and recognition fixtures:
exact filename correspondence, manifest emission order, NFKC span provenance,
confidence calculation, returned-label authority, final LF, and atomic publication.
The schema is a documentation/consumer artifact; no runtime validator dependency
or general-purpose transcript reader is required by this feature.
