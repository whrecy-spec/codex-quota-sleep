# Changelog

## 0.2.0-alpha.2 · Windows public alpha
- Local project wait history, anonymous JSON export and bounded retention.
- Reset-aware cache and bounded retries when the quota provider still returns an expired window.
- Account and project configuration are unchanged; the gate continues the original operation, not a new turn.

## 0.2.0-alpha.1 · local Windows desktop preview
- Single x64 WPF executable with private verified Python runtime; no separate installer, Python or terminal for everyday use.
- Project-first Chinese onboarding, adjustable per-project guard modes, observable callback/hold state, read-only quota cards and explicit official trust. Compatible managed v1 definitions can be adopted/restored without rewriting them. Unrelated configurations are never overwritten.
- Windows GUI automation covers onboarding, changing a threshold without changing hook hash and removal. No remote release.


## Previous development change — Desktop Markdown marker compatibility
- Recognize the isolated first-line opt-in marker with the single trailing backslash emitted by the Desktop composer. Preserve strict turn scope and reject repeated suffixes, text and non-first-line markers. Added LF/CRLF regression tests and documented the failed pre-fix live-host observations.

## 0.1.0-alpha.1 · local research preview
- Original state machine for a blocking quota check at UserPromptSubmit and PreToolUse, opt-in per project and turn.
- Standard-library Windows panel, CLI, reversible installation, cancellation and an offline demo.
- Added official app-server read-only adapter, dual-window validation, short sanitized cache and tests.
- Documented competing approaches and negative results. Real Desktop overnight same-turn recovery is pending; not advertised as supported.
