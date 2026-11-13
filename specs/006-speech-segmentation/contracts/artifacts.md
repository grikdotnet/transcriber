# Preparation Artifact Contracts

## Output directory

A successful preparation invocation creates these artifacts in the supplied task directory.

```text
task/
├── prepared.wav
├── detected-speech-intervals.json
├── manifest.json
└── segments/
    ├── segment-0000.wav
    └── ...
```

The segment count can be zero. Always create `segments/`, including for silent input. Each segment filename uses its zero-based manifest index padded to at least four digits. Every declared WAV contains exactly the half-open sample range from `prepared.wav`. Audio is mono 16 kHz signed-16-bit PCM. Reused silence appears in both WAVs when final ranges overlap within a gap.

## Detected Speech Intervals

`detected-speech-intervals.json` uses the shape in [detected-speech-intervals.schema.json](detected-speech-intervals.schema.json). Encode deterministic compact UTF-8 JSON followed by one LF. Use exactly `schema_version`, `audio`, and `intervals` at the root. Field order follows that sequence, and interval records emit `start_sample` then `end_sample`.

```json
{"schema_version":1,"audio":{"path":"prepared.wav","sample_rate_hz":16000,"channels":1,"sample_format":"pcm_s16le","total_samples":32000},"intervals":[{"start_sample":1600,"end_sample":9600},{"start_sample":16000,"end_sample":24000}]}
```

All interval boundaries are integer Canonical Audio sample indexes with inclusive start/exclusive end. Exclude booleans from numeric fields. Every range is positive and within `audio.total_samples`. Intervals are disjoint and ordered. The array is the exact Phase 1 result, preserving internal brief pauses, ending-silence trimming and original unpadded boundaries.

The audio fields exactly match the Segment Manifest. A silence-only recording has an empty interval array, even with positive audio length. Closed-schema decoding rejects missing/extra fields, malformed JSON, invalid types/constants, invalid ranges, overlap and out-of-order intervals. JSON Schema handles shape and primitive constraints, and the codec enforces comparisons between values.

## Segment Manifest

Use the existing version-1 manifest field shape and API from `src/transcriber/domain/manifest.py`. Audio fields, segment indexes, canonical filenames, duration equality and sample bounds retain their existing definitions. Accept segment ranges ordered by start sample even if their ends overlap the following range's start. Historical manifests with disjoint ranges are a valid subset.

Every persisted Detected Speech Interval must be fully contained in exactly one final segment. Where final ranges intersect, the intersection lies in a detector gap. These relationships require both artifacts and are validated during planning/preparation. A standalone manifest decoder validates its own structure and bounds and leaves those cross-artifact relationships to the producer.

For the default shared-padding example, two original segment ranges separated by 3,840 samples can each request 3,200 samples into the gap. Their WAVs then reuse 2,560 samples. Available padding is always computed from original unpadded neighbors, with independent per-side caps and no transfer of unused left/right padding.

## Publication and consumers

Create the exclusive task directory and `segments/` first. Encode both JSON documents after successful detection and planning. Publish the detected-interval document atomically, write and metadata-verify every WAV, and publish the final manifest atomically last. A failed step returns failure with the actual affected resource. Task success requires all files and the directory to exist. A failed attempt can leave partial outputs for diagnosis.

ASR uses the Segment Manifest and its named WAV files, recognizing each record exactly once in manifest order. Older prepared task directories remain consumable. Diarization uses the union of the padded manifest ranges under ADR-0002. The separate interval artifact supplies original speech ranges to the later Forced Alignment workflow, with coordinates on the same Canonical Audio timeline.
