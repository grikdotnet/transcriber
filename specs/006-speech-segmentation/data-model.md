# Data Model for Speech Segmentation

## SegmentationSettings

A frozen Protocol value in `src/transcriber/protocol/segmentation.py` stores one invocation's configuration. `PrepareCommand.segmentation` contains this value and has a default factory. The CLI flags in [contracts/cli.md](contracts/cli.md) populate the same fields available to direct Python callers.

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

Reject boolean values as numeric inputs. CLI weights are parsed from decimal strings directly to Decimal. Direct Python callers supply Decimal or integer weights, normalizing integers to Decimal without converting through float. Validate every field during construction. Cross-field inequalities are unnecessary because preference, shortcut thresholds, and cost/padding target serve different purposes. All-zero weights are valid and select the first candidate on each tie.

Duration properties derive values from the configuration without retaining another authoritative settings object. For `min_speech_ms` and `min_silence_ms`, effective frame count is `ceil(milliseconds / 10)`. For Phase 2, sample count is `milliseconds * 16`. Thresholds may differ freely, including a preferred duration below the padding target. The sample rate and frame step are Canonical Audio/provider contract constants.

`min_segment_ms` has two defined uses. Candidate cost uses the deficit in total detected speech, and padding uses the deficit in unpadded full-span duration. `single_segment_max_speech_ms` controls only the single-segment shortcut.

## Domain intervals and final segments

Reuse `SampleInterval(start_sample, end_sample)` and `FinalSpeechSegment(index, start_sample, end_sample, duration_samples)` in `domain/segments.py`.

A Detected Speech Interval is represented by a `SampleInterval` returned by `detect_speech_intervals(probabilities, total_samples, settings)`. Direct domain input validation requires integer nonnegative total samples and finite numeric probabilities in 0 through 1. Empty probability input yields no intervals. Use the actual decision array and the public sample length, and discard a candidate with no sample extent after clipping. Return intervals satisfying `0 <= start_sample < end_sample <= total_samples` with chronological disjoint ranges.

`plan_speech_segments(intervals, audio, settings)` validates interval bounds/order, chooses groups and partitions, pads the unpadded ranges, and produces `FinalSpeechSegment` values. Their indexes match output order, their duration is `end_sample - start_sample`, and starts are chronological. Positive overlap between final ranges is allowed only where the detector returned a gap. Each input interval is contained exactly once. Use original input boundaries to determine available padding, so padding applied to one segment cannot consume another segment's budget.

The planner owns original interval membership while constructing a partition. Use the contiguous input index range for each chosen segment during planning rather than materializing a second authoritative interval collection. Output files recover the association through exact sample containment.

## Cost state

Store cumulative detected-speech durations and cumulative squared gaps for a group. For a candidate from interval `first` to `last`, prefix subtraction yields the speech total and internal squared-gap sum. Its full span is `end[last] - start[first]`.

```text
shortfall_samples = max(0, min_segment_samples - candidate_speech_samples)
excess_samples = max(0, candidate_span_samples - preferred_segment_samples)
cost = shortfall_multiplier * square(shortfall_samples)
     + excess_multiplier * square(excess_samples)
     + pause_multiplier * sum_of_squared_internal_gaps
```

To create integer multipliers, take each finite decimal weight's coefficient and exponent. Choose the smallest exponent across the weights and multiply each coefficient by the corresponding nonnegative power of ten. This gives all weights the same positive scale, preserving every candidate comparison exactly. Use Python arbitrary-precision integers for multipliers, prefix sums and costs. Iterate ends ascending and update only for a smaller total. Do not use a float infinity in arithmetic with costs, use an unset incumbent or the first candidate to initialize it.

The suffix DP keeps one best cost and chosen end per interval, plus a zero terminal suffix. Planning takes O(n²) candidate comparisons and O(n) auxiliary storage per hard-gap group.

## DetectedSpeechIntervalsDocument

Protocol owns `DetectedSpeechIntervalRecord`, `DetectedSpeechAudio`, `DetectedSpeechIntervalsDocument`, and their encode/decode functions. The record contains `start_sample` and `end_sample`. The document contains version 1, canonical `audio` metadata, and an ordered tuple of records. The encoder emits an array in chronological order. Service constructs records from the exact domain interval values and matches all audio fields to `SegmentManifest.audio`.

Validate exact JSON fields, integer sample counts excluding booleans, canonical constants, positive interval ranges, order, disjointness and audio bounds. The JSON Schema defines the primitive shape, while the codec owns cross-field semantics. The document can carry an empty interval list for silent or zero-length audio. See [contracts/artifacts.md](contracts/artifacts.md).

## SegmentManifest and consumer relationships

Keep the existing manifest API and version-1 field shape. Change final-segment order validation from comparison with the previous end to comparison with the previous start. Keep all current index, path, numeric type, positive-duration, duration-equality and audio-bounds validation. Legacy disjoint manifests remain valid.

A standalone manifest decoder has no evidence of detected silence. The planner and preparation validation jointly establish silence-only overlap, exact-one interval containment and matching audio metadata. ASR preflight validates each named WAV against its declared duration and processes the WAVs in manifest order. Diarization masks against the union of padded ranges according to ADR-0002. Forced Alignment can later read both documents and express subdivisions in Canonical Audio sample coordinates.

## Preparation command, result and failures

`PrepareCommand` contains source and task paths plus the settings object. Remove split-target values and conversion. `PrepareSuccess` adds `detected_speech_intervals`, requiring exactly `task_work_directory / "detected-speech-intervals.json"` alongside existing artifact-path validation. The count equals the number of final WAVs.

Reuse existing public failure stages for source/task/extraction/native/metadata/manifest errors. Use `vad-postprocessing` for detector failures, `interval-validation` for invalid detected ranges, `segment-planning` for partition/padding validation, and `detected-intervals` for the new codec/publication failure. Keep segment-file failures identified by exact WAV path and operation. Service wraps publication calls by destination because the shared writer's generic failure currently has a historical manifest-specific label.

## Preparation lifecycle

```text
ARGUMENTS_VALIDATED
  -> MEDIA_VALIDATED
  -> WORK_DIRECTORY_CREATED
  -> AUDIO_EXTRACTED
  -> VAD_INFERRED
  -> SPEECH_DETECTED
  -> INTERVALS_VALIDATED
  -> SPEECH_SEGMENTS_PLANNED
  -> ARTIFACTS_ENCODED
  -> INTERVALS_PUBLISHED
  -> SEGMENTS_CREATED
  -> MANIFEST_PUBLISHED
  -> SUCCEEDED
```

A failure from any stage goes to `FAILED` and prevents subsequent steps. Both documents are constructed and encoded before publication. Publish the interval file, write all WAVs with metadata verification, and publish the manifest last. For an empty interval list, keep both empty arrays and the already-created empty `segments/` directory. Task success follows all required artifacts, and partial failed-attempt artifacts remain in the exclusive directory for diagnosis.
