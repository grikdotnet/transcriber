# Quickstart: validate ASR Segment JSON

Run commands from the repository root **after implementation**. This planning
workflow creates design artifacts; production behavior still follows feature 003.
See [contracts/transcript-json.md](contracts/transcript-json.md) for the output
contract and [data-model.md](data-model.md) for association and state rules.

## Prerequisites

- Existing project Python 3.12/`uv` environment and locked dependencies, including
  PyICU. Reuse the repository's existing native build prerequisites if installation
  is needed; this feature adds no dependency.
- Controlled ASR checks require no ASR model, provider executable, or GPU.
- Optional real-ASR validation requires the existing llama.cpp executable, Qwen
  model/projector artifacts, and prepared task described in `docs/cli.md`.

```bash
uv sync --locked
```

Expected: the existing dependency lock is usable without changes for this feature.

## Controlled focused checks

Run only the focused checks for the task being changed. T1 owns the first command,
T2 the second, and T3 the third. These checks provide test-first feedback during
implementation; they are not a second mandatory pass after final integration.

```bash
uv run pytest tests/unit/protocol/test_qwen_asr.py tests/unit/infrastructure/test_execution_provider.py tests/unit/composition/test_asr_application.py -q
uv run pytest tests/unit/domain/test_transcript.py -q
uv run pytest tests/unit/service/test_recognize_segments.py tests/acceptance/test_asr_workflow.py tests/contract/test_asr_documentation_contract.py -m 'not real_asr' -q
```

Expected after the corresponding task: its focused checks pass. Coverage ownership
prevents repeating the same matrix through every layer:

1. Extend the existing Protocol matrix -> verify: initial/split/shared-token
   markers, exact unusual labels, `None`, missing marker/list, later literal
   markers, and existing malformed failures. Add language assertions to current
   cases instead of introducing a second parser matrix.
2. Check only neutral language values in Infrastructure and extend one existing
   Composition mapping test with a non-default label -> verify: field validation
   and propagation without repeating marker parsing.
3. Adapt existing Domain normalization/scoring/context/overflow tests and extend
   grouped encoding with one combined fixture -> verify: exact fields, separate
   labels, empty spans, UTF-8/final LF, and insertion order beyond 9999. Reuse
   existing boundary tests; Domain does not parse markers.
4. Extend Service order/context/progress assertions and one mixed acceptance case
   with distinct labels and an empty marker-free segment -> verify: filename
   association, language propagation, fallback, manifest order, and requested-language
   independence. Keep exhaustive parser cases in Protocol.
5. Adapt the existing parameterized 1/100-segment test and current replacement,
   empty-manifest, and failure cases -> verify: coverage is retained without a
   second scale or failure matrix. Existing byte-oriented publication tests need
   no schema rewrite and run in the final suite.
6. Update current documentation -> verify: existing documentation assertions and
   examples match the replacement contract.

## Final verification gate

After T1-T3 and their independent validations complete, run one integrated suite
and the quality checks. The integrated suite includes existing CLI, publication,
documentation, and architecture checks; separate repeat runs are unnecessary
unless a new change, failure, or unresolved concern justifies them.

```bash
uv run pytest -m 'not real_asr and not real_vad and not real_diarization' -q
uv run ruff check .
uv run mypy src
```

No second full-suite run selecting real-VAD or real-diarization tests is required.
Additional native checks need an affected integration to justify execution;
do not provision hardware or models solely for this schema change. Record any
optional native checks/skips accurately.

## Optional end-to-end local ASR

Prepare a task using the existing workflow in `docs/cli.md`, then run the unchanged
command grammar (replace the example absolute task path):

```bash
uv run transcriber-asr /absolute/path/to/task --model qwen3-asr-1.7b
uv run python -m json.tool /absolute/path/to/task/transcripts-qwen3-asr-1.7b/transcript.json
```

Expected: success reports the existing `transcript=.../transcript.json` path.
The artifact follows the grouped contract; each manifest segment appears once.
A missing returned marker produces `"None"` even if the request specified a language.
Do not assert language accuracy, probability calibration, or equality between
final assistant content and provider-exposed tokens.

The existing optional real-provider integration test may be run when provisioned:

```bash
uv run pytest tests/acceptance/test_asr_workflow.py -m real_asr -q
```

Its result mapping and artifact assertions must use the new schema. This command
does not replace the controlled language/error matrix above.
