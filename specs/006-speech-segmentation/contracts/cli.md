# Preparation CLI and Configuration Contract

## Invocation

```text
transcriber-prepare SOURCE_MEDIA TASK_WORK_DIRECTORY [SEGMENTATION_OPTIONS]
```

Resolve source and task paths from the caller's current directory as the existing command does. All options are optional. Omitted values use the defaults below. Reject `--max-segment-duration-seconds` as an unknown option, including values accepted by previous versions.

| Option | Settings field | Default | Unit |
| --- | --- | --- | --- |
| `--smoothing-window-frames` | `smoothing_window_frames` | 5 | frames, positive and odd |
| `--speech-threshold` | `speech_threshold` | 0.3 | probability, inclusive threshold |
| `--min-speech-ms` | `min_speech_ms` | 100 | ms |
| `--min-silence-ms` | `min_silence_ms` | 240 | ms |
| `--hard-gap-ms` | `hard_gap_ms` | 4000 | ms |
| `--single-segment-max-span-ms` | `single_segment_max_span_ms` | 5000 | ms |
| `--single-segment-max-speech-ms` | `single_segment_max_speech_ms` | 2000 | ms |
| `--preferred-segment-ms` | `preferred_segment_ms` | 10000 | ms |
| `--min-segment-ms` | `min_segment_ms` | 2000 | ms |
| `--shortfall-weight` | `shortfall_weight` | 10 | decimal multiplier |
| `--excess-weight` | `excess_weight` | 1 | decimal multiplier |
| `--pause-weight` | `pause_weight` | 1 | decimal multiplier |
| `--padding-ms` | `padding_ms` | 50 | ms per side |

## Validation and effective units

Durations are whole milliseconds. Minimum speech, closing silence, single-segment span/speech thresholds, preferred duration and minimum segment duration must be positive. Padding and hard-gap duration can be zero. Threshold must be finite and within [0, 1]. Weights must be finite nonnegative decimals. Accept decimal exponent syntax through Decimal parsing and preserve exact decimal values. All-zero weights are permitted. Reject boolean numeric values supplied through the Python API.

For detection, divide minimum speech/silence milliseconds by 10 and round up. For Phase 2, multiply duration milliseconds by 16 to get integer samples. Default padding therefore requests 800 samples per side. Hard boundaries use a strict greater-than comparison, and single-segment shortcuts use inclusive less-than-or-equal comparisons.

Minimum segment duration determines both the detected-speech shortfall cost threshold and the unpadded-span padding target. The speech shortcut has an independent field. Preferred duration remains a soft cost threshold. Other values may be configured independently.

All command and settings validation precedes application construction and task-directory creation. Usage errors return status 2 with a concise diagnostic on stderr, no success output, and no created task directory. `--help` documents every option/default and exits successfully before application construction.

## Results

On status 0, stdout contains exactly these lines in this order.

```text
task_work_directory=/absolute/task
canonical_audio=/absolute/task/prepared.wav
manifest=/absolute/task/manifest.json
detected_speech_intervals=/absolute/task/detected-speech-intervals.json
segment_count=N
```

All paths are absolute and the count equals the number of declared segment WAVs. Stderr is empty on success. The output files and directory satisfy [artifacts.md](artifacts.md).

Runtime failure returns status 1, emits no success output, and writes one bounded line to stderr in the existing form.

```text
ERROR [stage]: operation and relevant resource
```

Add `segment-planning` and `detected-intervals` to the closed preparation failure-stage set. Preserve existing stage labels for the existing operations. Encoding or publishing the detected interval file identifies `detected-intervals` and its actual destination, even when the shared atomic writer raises its existing manifest-creation exception. Detector failures use `vad-postprocessing`, malformed detected ranges use `interval-validation`, and final WAV failures use `segment-files`.

## Direct callers

`PrepareCommand.segmentation` is a frozen validated `SegmentationSettings`, created by a default factory when omitted. Direct callers and the CLI use the same defaults, validation and effective conversions. A failed settings construction precedes preparation work. `PrepareSuccess.detected_speech_intervals` carries the absolute detected-interval artifact path and validates the fixed filename under the task directory.
