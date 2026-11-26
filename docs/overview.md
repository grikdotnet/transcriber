# Overview

High-level structure of the application and its processing pipeline.
Terms follow [CONTEXT.md](../CONTEXT.md).

## Structure

```mermaid
flowchart LR
    User((User)) --> GUI["GUI app (Tauri)<br/>control panel"]
    GUI -- "creates / opens" --> Dir[("Task Work Directory<br/>audio + manifests")]
    GUI -- "runs, one step at a time" --> Py["Python CLI scripts"]
    Py -- "read previous step's files<br/>write next step's files" --> Dir
```

- The user works with the GUI app; the GUI app is a control panel.
- In the GUI app the user creates a **Task Work Directory** for the media to process.
  The directory holds audio files and manifests.
- The GUI app does no processing. It launches Python CLI scripts, one pipeline step at a time.
- Each step is a **Task** (for example Media Preparation Task, Diarization Task, ASR Task).
- Steps communicate only through files: a Task reads the artifacts that earlier Tasks wrote
  to the same Task Work Directory and adds its own artifacts there.

## Processing pipeline

```mermaid
flowchart TD
    SM[/Source Media/] --> P1
    P1["1 · Extract Canonical Audio"] --> P2["2 · Detect Speech Intervals (VAD)"]
    P2 --> P3{{"3 · Diarization (optional)<br/>model A → model B"}}
    P2 --> P4
    P3 --> P4["4 · Create Speech Segments"]
    P4 --> P5["5 · ASR + normalization"]
    P5 --> P6["6 · Forced Alignment (iterative)"]
    P6 --> P7["7 · Post-processing"]
    P7 --> P8{{"8 · Assign text to speakers<br/>(if > 1 speaker)"}}
    P8 --> P9{{"9 · Translation (optional)"}}
    P9 --> P10["10 · Subtitles"]
    P9 --> P11{{"11 · Dubbing (optional)"}}
```

1. **Extract Canonical Audio** from the Source Media.
2. **Detect speech** with VAD → Detected Speech Intervals.
3. **Diarization** (optional): two models run sequentially; Diarization Fusion combines
   their predictions into Speaker Activity.
4. **Create Speech Segments** from Detected Speech Intervals, guided by the Split Target.
   - Optionally, overlapping speech gets separate Speech Segments per speaker.
   - Result: the Segment Manifest.
5. **ASR**: recognize each Speech Segment with the selected ASR Model; normalize the text into
   Normalization Spans → Transcript.
6. **Forced Alignment**: find word timestamps; repeat on smaller audio ranges to refine
   low-confidence timestamps.
7. **Post-processing**:
   - filter low-confidence text;
   - optionally remove filler words and repeats;
   - group words into sentences.
8. **Speaker assignment**: when diarization found more than one speaker, assign text to
   speakers using Speaker Activity.
9. **Translation** (optional) into the target language.
10. **Subtitles**: create subtitle files from the (translated) timed text.
11. **Dubbing** (optional):
    1. clone each speaker's voice;
    2. generate speech in the target language;
    3. create an audio track without speech;
    4. compose the final track from the speech-free track and the dubbed speech.

```mermaid
flowchart LR
    CA[/Canonical Audio/] --> BG["11.3 Track without speech"]
    CA --> VC["11.1 Voice cloning"]
    TT[/Translated timed text/] --> GEN["11.2 Generate target-language speech"]
    VC --> GEN
    BG --> MIX["11.4 Compose dubbed track"]
    GEN --> MIX
```
