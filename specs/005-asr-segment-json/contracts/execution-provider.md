# Execution Provider result contract

This contract replaces only feature 003's result-language omission and prefix
discard behavior in `specs/003-normalized-token-json/contracts/execution-provider.md`.
All request, completion, token-validation, and lifecycle rules remain in force.

## Successful result

One completed Speech Segment result contains:

- `tokens`: the existing ordered typed Recognition Tokens with original token ID,
  authoritative Unicode transcript text, and exposed log probability.
- `language`: non-empty single-line string, exact initial provider label or
  `"None"` when no initial marker was received in an otherwise successful result.

The Qwen Protocol result and provider-neutral Infrastructure result both carry
language. Composition explicitly maps both language and tokens. Infrastructure
validates the neutral string without importing Qwen syntax; Domain receives
language and segment identity as primitive arguments from Service.

## Qwen adaptation

Extract the initial `language VALUE<asr_text>` marker from the concatenated
provider-exposed Unicode token strings. Preserve non-empty `VALUE` exactly,
including case, Unicode and spaces; reject CR/LF as initial metadata under the
existing parser's literal-text behavior. Do not add a label whitelist.

The prefix may cross token boundaries. Control-only text contributes no transcript
span or score. When control metadata shares a token with transcript text, retain
the transcript substring with its original token ID and log probability.

| Returned token stream / outcome | Language | Transcript handling |
| --- | --- | --- |
| `language English<asr_text>Hello` | `English` | Retain `Hello` |
| Marker split across tokens | Exact initial value | Remove prefix across token boundaries |
| `language None<asr_text>` | String `None` | Empty successful tokens |
| `language None<asr_text>Hello` | String `None` | Retain `Hello` |
| Valid initial label consisting of spaces | Those exact spaces | Strip metadata only |
| No marker, non-empty tokens | String `None` | Retain all transcript tokens |
| Empty or absent whole probability list, successful completion | String `None` | Empty successful tokens |
| Later `language VALUE<asr_text>` after transcript begins | Initial value or `None` | Later sequence remains literal text |
| Incomplete prefix or value containing CR/LF | String `None` | Existing literal-text handling |
| Initial `<asr_text>` or `language <asr_text>` | No result | Existing malformed-metadata failure |

No result compares token strings with final assistant content or reconstructs text
from that content. Missing/non-text final content retains existing handling.
Requested language and request prefill never supply a missing returned label.
All early successful empty-list returns must carry the fallback string.

## Unchanged failures and lifecycle

Exactly one assistant choice and successful `finish_reason:"stop"` remain required.
Present malformed token lists, missing/invalid token fields, positive/NaN log
probabilities, and abnormal completion still fail. Negative infinity remains a
valid exposed token log probability and yields confidence zero when contributing.
The language fallback does not convert malformed provider data into success.

Keep recognition requests, context, readiness/recognition/cleanup deadlines,
process lifecycle, error mapping, and publication ordering unchanged. A provider
failure prevents the task's entire Transcript replacement, even if earlier segments
were already recognized.
