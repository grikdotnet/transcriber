# Feature Specification: Two-phase Speech Segmentation

**Status** — Draft
**Created** — 2026-11-11

A Media Preparation Task must persist Detected Speech Intervals and produce Speech Segments that give ASR enough context. FireRedVAD supplies chronological frame probabilities over Canonical Audio. The project converts those probabilities to Detected Speech Intervals and then chooses and pads Speech Segments. Forced Alignment uses the recognized text, audio, and persisted intervals to refine timestamps over multiple iterations, cutting Speech Segments into smaller parts and narrowing areas with low-confidence timestamps.

## Assumptions and scope

- Canonical Audio uses a 16 kHz sample rate. All output ranges use integer sample coordinates with an inclusive start and exclusive end.
- FireRedVAD's native frontend and inference provide probabilities at a 10 ms frame step. The new algorithm replaces the upstream postprocessing and split-target behavior specified in feature 001. The CLI removes `--max-segment-duration-seconds` and rejects invocations that supply it.
- Each Speech Segment contains one or more consecutive Detected Speech Intervals. The Segment Manifest records the final padded sample ranges, and each WAV contains exactly the samples in its declared range. Diarization continues to use those persisted ranges as its mask, so padding contributes to the mask under ADR-0002.
- The Media Preparation Task also writes the complete Phase 1 Detected Speech Interval list to a separate file, preserving the original sample boundaries before grouping and padding.
- Infrastructure supplies frame probabilities and writes audio and JSON artifacts. The domain makes the two segmentation decisions from probabilities, intervals, and sample counts. The Media Preparation service coordinates these steps, persists the interval list, and assembles the Segment Manifest.

## Configurable segmentation settings

The numeric values below define the defaults. Each Media Preparation invocation may override the settings through CLI options. Validate the full settings object before creating task artifacts. Durations use integer milliseconds, and cost weights accept finite nonnegative decimal values. The configuration contract and conversions are defined in the implementation plan.

| Setting | Default | Meaning |
| --- | --- | --- |
| Smoothing window | 5 frames | Positive odd width of the centered average |
| Speech probability threshold | 0.3 | Inclusive speech decision threshold |
| Minimum speech | 100 ms | Consecutive qualifying frames needed to open an interval |
| Closing silence | 240 ms | Consecutive no-speech frames needed to close an interval |
| Hard-boundary gap | 4,000 ms | A strictly longer gap separates independent groups |
| Single-segment span threshold | 5,000 ms | A group with at most this span stays whole |
| Single-segment speech threshold | 2,000 ms | A longer group with at most this speech duration stays whole |
| Preferred segment duration | 10,000 ms | Unpadded span above which the excess cost applies |
| Minimum segment duration | 2,000 ms | Detected-speech shortfall threshold for cost and unpadded-span target for padding |
| Shortfall cost weight | 10 | Multiplier of squared speech shortfall |
| Excess cost weight | 1 | Multiplier of squared duration excess |
| Pause cost weight | 1 | Multiplier of the sum of squared internal gaps |
| Default padding | 50 ms | Requested padding per side for every segment, capped by available silence |

The algorithm and examples below describe these default settings. Custom settings replace the corresponding thresholds and multipliers while preserving branch inclusivity, first-choice ties, and independent padding requests. The single-segment speech threshold and the minimum segment duration are independent settings.

## Phase 1 — Detect speech intervals

1. At each frame, average its probability with up to two preceding and two following probabilities. At either edge, divide by the number of available frames. A smoothed probability of at least 0.3 marks a speech frame.
2. Open a Detected Speech Interval after 10 consecutive speech frames (100 ms). Backdate its start to the first frame in that run. A shorter run cannot open an interval.
3. Once an interval is open, each speech frame resets the silence count. Close the interval after 24 consecutive no-speech frames (240 ms) and set the end to the start of that silence run. Shorter internal silence stays inside the interval if speech resumes.
4. At the end of the probability sequence, close any open interval immediately after its last speech frame, including when fewer than 24 no-speech frames follow. An unconfirmed speech run produces no interval.
5. Frame index zero starts at sample zero. Multiply a frame index by 160 to obtain its sample boundary, capped at the Canonical Audio length. For a final speech frame, use the boundary of the next frame index as the exclusive end. Return positive-duration intervals in chronological order.

## Persist the Detected Speech Intervals

Write `detected-speech-intervals.json` alongside `manifest.json` in the Media Preparation Task work directory. The file contains the exact ordered Phase 1 output consumed by Phase 2. Each interval has integer `start_sample` and `end_sample` fields in Canonical Audio coordinates. The boundaries enclose the detected interval before segment padding. All intervals must have positive duration, be disjoint and chronological, and remain within Canonical Audio.

Use a versioned UTF-8 JSON document with `schema_version`, `audio`, and `intervals` fields. Set `schema_version` to 1. The `audio` object uses the same fields and values as the Segment Manifest's `audio` object, including the task-relative Canonical Audio path, sample rate, channels, sample format, and total sample count. Array position identifies each interval in chronological order.

For example, a two-second recording with two Detected Speech Intervals can produce this file.

```json
{
  "schema_version": 1,
  "audio": {
    "path": "prepared.wav",
    "sample_rate_hz": 16000,
    "channels": 1,
    "sample_format": "pcm_s16le",
    "total_samples": 32000
  },
  "intervals": [
    {"start_sample": 1600, "end_sample": 9600},
    {"start_sample": 16000, "end_sample": 24000}
  ]
}
```

For audio with no detected speech, write the document with an empty `intervals` array. A successful Media Preparation Task requires the interval file, Segment Manifest, and declared WAV artifacts to be written successfully. Report the interval-file path in the CLI success output and identify interval-file creation failures in the task failure report.

## Phase 2 — Choose Speech Segments

### Group intervals

Start a new group whenever the gap between consecutive Detected Speech Intervals exceeds 64,000 samples. Each group spans from its first interval's start through its last interval's end. Its speech duration is the sum of its interval durations, including short pauses retained inside those intervals. Its full duration includes gaps between intervals.

- If the full duration is at most 80,000 samples (5 seconds), select the entire group as one Speech Segment.
- If the full duration exceeds 80,000 samples and the speech duration is at most 32,000 samples (2 seconds), select the entire group as one Speech Segment.
- Otherwise, use dynamic programming to find the lowest-cost partition. A candidate can contain any consecutive intervals from the group. Cuts fall between intervals, and the entire group is a valid candidate even when it contains one long interval.

### Minimize the total cost

Score each candidate using its unpadded boundaries. In the pseudocode, durations are in seconds.

```text
shortfall = max(0, 2 - sum of included interval durations)
excess = max(0, candidate span duration - 10)
pause_cost = sum of square(gap duration) for each gap inside the candidate
segment_cost = 10 * square(shortfall) + square(excess) + pause_cost
```

The 10-second duration is a preference. There is no separate cut charge or maximum segment duration. Computing the same cost in samples, with 32,000 and 160,000 as the thresholds, scales every cost by the same factor and allows exact tie comparisons.

```text
best_cost[after_last_interval] = 0

for first from last_interval down to first_interval:
    best_cost[first] = infinity
    for last from first through last_interval:
        cost = segment_cost(first, last) + best_cost[last + 1]
        if cost < best_cost[first]:
            best_cost[first] = cost
            chosen_end[first] = last

first = first_interval
while first is inside the group:
    last = chosen_end[first]
    select intervals first through last as one Speech Segment
    first = last + 1
```

Candidates with equal total cost keep the first choice encountered, so the earlier cut wins.

### Pad the selected Speech Segments

Apply padding to every selected Speech Segment after choosing the partition, including Speech Segments produced by dynamic programming. Request at least 800 samples (50 ms) on each side. For an unpadded segment under 32,000 samples, also compute the shortfall from 32,000 and split it evenly, assigning any odd sample to the right. The request on each side is the larger of 800 samples and that side's share of the shortfall.

A no-speech gap can supply padding to both neighboring Speech Segments. Each segment may use its requested padding up to the full length of the adjacent gap, even when its neighbor uses some of the same samples. Measure the available gap between the unpadded boundaries. At the recording edges, the start or end of Canonical Audio bounds the available padding. Cap each side independently at the available no-speech samples. A side with no available silence gets zero padding. Unused padding on one side stays unused.

For example, two segments separated by a 3,840-sample gap (240 ms) may each request 3,200 samples of padding into that gap. Each receives all 3,200 samples, and the resulting WAVs share 2,560 no-speech samples.

The final ranges must be positive, ordered by start sample, and within Canonical Audio. Neighboring ranges may overlap within their shared no-speech gap. Padding stops at the neighboring Detected Speech Interval, so every Detected Speech Interval appears in exactly one range. Segment Manifest validation and consumers must support this permitted overlap, superseding feature 001's requirement for non-overlapping Speech Segments. With no Detected Speech Intervals, the task produces an interval file with an empty interval list, an empty Segment Manifest, and no segment WAVs.

## Consumer contract for iterative Forced Alignment

ASR consumes the padded Speech Segment WAVs and associates recognized text with each Speech Segment. Forced Alignment consumes that text and audio together with the Detected Speech Intervals contained by the Speech Segment's Canonical Audio range. Containment in sample coordinates establishes the relationship between the two files, including when one Speech Segment contains several intervals and internal pauses.

## Acceptance criteria

1. A successful VAD / Media Preparation invocation creates `prepared.wav`, `detected-speech-intervals.json`, `manifest.json`, and a `segments/` directory in the requested task work directory. Segment WAV creation completes within this invocation, before task success.
2. For every selected and padded Speech Segment, create exactly one `segments/segment-NNNN.wav`, using its zero-based manifest index with at least four digits. The directory contains exactly the segment WAV files declared in the manifest. Each WAV must contain mono 16 kHz signed-16-bit PCM with the declared sample count and sample content equal to the declared half-open range of Canonical Audio. Include both copies of reused silence in the respective WAVs.
3. With no detected speech, create the `segments/` directory with zero WAVs, an empty manifest segment array, and an empty detected-interval array. A failure to create a required file or a mismatch in generated WAV metadata prevents task success and reports the affected artifact.
4. CLI success output reports the task directory, Canonical Audio path, Segment Manifest path, detected-interval file path, and segment count. ASR can consume the generated segment folder and manifest directly.
5. A custom configuration changes the relevant detection, grouping, cost, and padding behavior independently. Omitting options uses the defaults above. Invalid settings produce a usage error before task artifacts are created.

The following algorithm and artifact criteria also apply.

| Behavior | Acceptance criteria |
| --- | --- |
| Speech detection | Five-frame smoothing is centered and uses the available frames at both edges. Exactly 0.3 qualifies. A 9-frame speech run fails to open an interval and a 10-frame run opens at its first frame. A 23-frame internal pause stays inside a continued interval and a 24-frame pause closes at its first frame. A short speech run inside an open interval resets the silence count. The final interval trims trailing silence, uses half-open sample coordinates, and stays within the audio length. |
| Interval file | Verify that JSON round-tripping preserves every Phase 1 interval exactly, including when Phase 2 groups several intervals into one Speech Segment or adds padding. Check integer coordinates, ordering, positive duration, disjointness, audio bounds, and matching audio metadata across the two files. Silence-only input produces an empty array. File-write failure prevents task success and identifies the interval artifact. |
| Grouping and cost | A gap of 64,000 samples stays within a group and 64,001 samples splits it. The 5-second span and 2-second speech boundaries take their specified branches. A single long interval stays whole. For small interval lists, compare the selected partition with exhaustive enumeration. With 1.7 and 1.1 seconds of speech separated by 3 seconds, the split and merge both cost 9 in seconds-based units, so the split wins. |
| Padding | Every segment gets 800 samples per side when the available gap permits it. Verify that two neighbors each receive 3,200 samples from the same 3,840-sample gap, sharing 2,560 no-speech samples. Each side can use the entire available gap, independently of the other segment's padding request. A segment shorter than 2 seconds requests additional padding, including after dynamic programming. Verify odd shortfall allocation, insufficient silence, and a segment touching a recording edge. Padding can raise the final duration above 2 seconds when the 800-sample minimum requires it. |
| Service and CLI | Verify manifest ranges ordered by start sample, permitted overlap confined to no-speech gaps, exact WAV sample counts including reused padding, and containment of each persisted Detected Speech Interval in exactly one Speech Segment. Verify that manifest encoding, decoding, and downstream consumers accept shared padding. Exercise a synthetic silence-only input and one producing multiple Speech Segments from the two phases. Verify the separate interval-file path in success output and that the removed flag is absent from help and rejected if supplied. |
