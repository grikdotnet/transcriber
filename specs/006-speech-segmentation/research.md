# Research for Speech Segmentation

**Date** — 2026-11-13

The local repository supplies the integration facts for this design. Research covered the current preparation service and CLI, native probability boundary, domain interval and manifest validators, filesystem/WAV adapters, architecture rules, constitution, and existing tests. A research Worker independently reviewed configuration, cost evaluation, overlap, and publication behavior. Decisions below resolve the planning questions.

## Configuration entry point and units

**Decision** — Expose explicit optional CLI flags and a frozen Protocol `SegmentationSettings` value on `PrepareCommand`. Defaults reproduce the agreed algorithm. Express durations as integer milliseconds, smoothing width as an odd frame count, threshold as a finite probability, and weights as finite nonnegative decimal values. Validate before building the application. The CLI contract lists all names and defaults.

**Rationale** — `controller/cli.py` already constructs and validates `PrepareCommand` before composition. Python's `decimal.Decimal` supports exact configurable cost multipliers. Whole milliseconds convert to exact 16 kHz samples by multiplying by 16. Speech/silence confirmation uses ceiling division by the 10 ms frame step, so configured minimum durations are satisfied. The single-segment speech shortcut has its own setting. The minimum segment setting drives both speech shortfall cost and span padding.

**Alternatives considered** — A settings file introduces file discovery, parsing, and I/O failures. Integer-only weights restrict user tuning. Float costs introduce approximate equality at partition ties. CLI flags and decimal weights fit the existing entry point with explicit validation.

## Dynamic program and deterministic costs

**Decision** — Evaluate the specified suffix dynamic program per hard-gap group using speech-duration and squared-gap prefix sums. Use integer sample durations and normalize Decimal weights to common-scale integer multipliers. Candidate cost is computed in constant time. Examine candidate ends in ascending order and replace a choice only for a strictly lower cost.

**Rationale** — There is no existing project-owned optimizer to reuse. Prefix sums give quadratic time and linear auxiliary storage per group. All candidates have costs scaled by the same sample-rate square, preserving the seconds-based objective. Normalize all three finite decimal weights to a common exponent once. Python integer arithmetic then preserves comparisons exactly without depending on a mutable Decimal precision context.

**Alternatives considered** — Repeated scans inside candidate evaluation take cubic time. A maximum-duration pruning rule would alter the accepted solution space. Floating-point tolerance would add a different tie rule.

## Padding and validation ownership

**Decision** — Compute available silence from original interval boundaries. Each neighboring segment may reuse the full gap, independently capped by its request. Detected Speech Intervals are disjoint. Padded ranges are ordered by start and can overlap. The planner validates silence-only overlap using the detected intervals. The standalone manifest validates start order, sample bounds, positive duration, paths, indexes, and exact declared duration.

**Rationale** — Both current `domain/segments.py` and `domain/manifest.py` reject any overlap. Those assertions must change for final segments. The manifest alone has no information identifying silence. `WaveSegmentWriter` already writes arbitrary requested ranges, and ASR file preflight checks each file independently. `mask_activity` merges intersecting output per speaker, matching ADR-0002's union of persisted Speech Segments.

**Alternatives considered** — Dividing a gap at its midpoint conflicts with the user's explicit permission to reuse silence. Loading the interval file inside the manifest decoder would violate its pure boundary and break consumers of older task directories.

## Frame mapping

**Decision** — Clip decision-step sample boundaries to Canonical Audio. Confirmation uses smoothed frames. End speech at the first frame of the terminating silence, or immediately after the last speech frame at end of input. Drop ranges that have no samples after clipping.

**Rationale** — The current adapter's extra 400-sample trailing extension belongs to the retired upstream adaptation. The new interval end rule uses frame steps of 160 samples. The probability decoder validates its reported array count and primitive values. Domain must also validate direct-call inputs and keep every emitted range within audio bounds.

**Alternatives considered** — Inferring an expected frame count from native feature-extraction mathematics would reproduce third-party internals. Extending intervals by the native feature-window length would change the agreed boundary semantics.

## Interval artifact and codecs

**Decision** — Add a Protocol interval document and pure codec. Reuse existing Domain `SampleInterval` and `FinalSpeechSegment` for algorithms. Service explicitly maps the document records to/from Domain intervals. Keep the manifest's existing public encoder/decoder entry points and version-1 field shape, updating the Domain range invariant for padded overlap.

**Rationale** — Protocol cannot import Domain under the architecture gate. New wire records are necessary at that boundary. Separate records permit the interval codec to validate its closed JSON schema independently. ASR and diarization can continue reading the manifest using the existing API, including task directories prepared before this feature.

**Alternatives considered** — Moving every existing manifest codec and consumer into new modules would widen this feature. Putting the new interval codec in Infrastructure or importing Domain into Protocol would fail the architecture rules.

## Publication, completion, and failures

**Decision** — Reuse `AtomicFileWriter` for both JSON artifacts. Publish the detected-interval document after successful planning/validation and encoding, write and metadata-verify all WAVs, and publish the final manifest last. Service wraps publication errors with the actual destination and a public artifact-specific failure stage. Success requires all outputs.

**Rationale** — `FilePublicationFailure` currently reports `manifest-creation`, and `_failure_result` maps that label to the manifest path. Reusing that translation for the interval document would misidentify the failure. An exclusive task directory prevents mixing a retry with stale WAVs. Partial outputs may exist on failure, and the terminal failure result identifies that attempt.

**Alternatives considered** — A cross-file transaction or cleanup framework adds lifecycle work beyond the requirement. Runtime PCM comparison would duplicate the slice writer's work. The runtime reopens each written WAV for metadata, and controlled acceptance tests verify exact PCM equality.

## Architectural seams

**Decision** — Classify the new settings and interval codec as Protocol, detection/planning as Domain, artifact I/O as Infrastructure, and orchestration as Service. Move the preparation I/O structural interfaces out of Service into the modules owning their Infrastructure implementations. Make the VAD interface generic over its decoded document, parameterized by Service.

**Rationale** — The constitution requires interfaces and implementations to share a layer. Existing Service-local `FfmpegBoundary`, `WorkDirectoryBoundary`, `VadBoundary`, `SegmentWriterBoundary`, and publisher interfaces require correction within the changed preparation path. Generic VAD return typing keeps Infrastructure independent of Protocol imports.

**Alternatives considered** — Keeping new or edited Service interfaces as abstractions for Infrastructure implementations would leave an unjustified architecture-gate violation.

## Workflow setup

**Decision** — Run setup with explicit feature 006 environment overrides and disable feature-pointer persistence for this planning invocation.

**Rationale** — The first setup resolved the stale stored feature 005 and skipped its existing plan. Explicit `SPECIFY_FEATURE` and `SPECIFY_FEATURE_DIRECTORY` selected the requested branch and directory. Feature 005 artifacts were preserved. The setup then copied the plan template into feature 006 successfully.

**Alternatives considered** — Relying on the stored pointer would plan the wrong specification.
