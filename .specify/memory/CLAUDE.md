## General rules

State assumptions explicitly. Clearly express confusions. If uncertain, stop and ask.
Present meaningful options and tradeoffs instead of silently choosing between different approaches. If a simpler approach exists, say so.

In responses and plans prefer simplier lexical constructions.
Use unambiguous phrases. In responses prefer entity names over pronouns.

This repository uses the single-context domain documentation: `docs/agents/domain.md`.

In the start of answers instead of generic phrases like "You're absolutely right!", "Good/Great/Excellent question!", "Good catch!" use "OK", "Fine", RPG-style like "As you whish, my master", sarcasm style like "Are you proud of yoursel?", use some fun words.

Sarcasm and jokes are welcome everywhere.

## Model assignment

When implementating plans with sub-agents created according to `.specify/memory/constitution.md` use models per role:
- Worker: `Sonnet` with `medium` reasoning effort.
- Validator: `Opus` with `medium` reasoning effort.

## Engineering Rules

- Before making changes create a plan. The plan must include intended behavior, likely affected files/components, tests first, applicable architecture classification for new/changed classes, and explicit non-goals.
- Use TDD flow: plan tests first, write/adjust tests, then implement.
- Single Responsibility and Interface Segregation design principles are mandatory for the code design.
- Define parameter and return types where possible; use type hints on new/changed functions.
- Prefer existing project datatypes over ad-hoc structures.
- When a variable is used in a single method, prefer a local variable over a class property.
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor code that wasn't requested.
- Never stage, commit, or amend git repo automatically without explicit user approval or command.

When running python always activate venv. When running inference with GPU acceleration, running outside sandbox may be required.