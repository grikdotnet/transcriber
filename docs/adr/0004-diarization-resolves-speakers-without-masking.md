# Diarization resolves speakers without masking

The Diarization Task runs after speech detection and before Speech Segment creation. It assigns speaker identities across the complete Canonical Audio and publishes the fused Speaker Activity without removing any of it; no mask by Speech Segments or Detected Speech Intervals is applied. Speech Segments are created later from Detected Speech Intervals; when the option to separate overlapping speech is enabled, segmentation uses Speaker Activity to create separate Speech Segments per speaker.

This decision supersedes ADR-0002 and replaces the masking steps in ADR-0003 (masking after fusion, and the masked Nemotron-only fallback, which becomes unmasked Nemotron-only activity). The ADR-0002 mask required Speech Segments to exist before diarization, which the new order makes impossible, and segmentation now depends on diarization rather than the reverse.
