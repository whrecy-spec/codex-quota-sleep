# Compatibility research / 调研与验收

Target: a **pending host operation**, held before a tool executes. A synchronous PreToolUse command is a simpler boundary than a model voluntarily choosing to call an MCP wait tool. Returning a neutral result lets the existing host call continue through its normal approval path. No new chat message or turn is submitted. This is cooperative flow control, not a spending cap or a permission system.

- [Codex Hooks](https://developers.openai.com/codex/hooks): project-local hooks, trust review, command handlers, UserPromptSubmit/PreToolUse, commandWindows, timeout in seconds; most handlers default to 600 s. A timeout or abrupt crash can fail open. PreModelRequest is diagnostic, not a veto. Parallel requests, subagents and work already in flight cannot be frozen by our hook.
- [App Server](https://developers.openai.com/codex/app-server): initialize + account/rateLimits/read; use the selected subscription bucket (codex), duration, usedPercent and resetsAt. Waiting is local; successful probes involve the official backend but do not start a model turn. Never consume reset credits, rotate credentials or use private account endpoints.
- [MCP](https://developers.openai.com/codex/mcp): stdio tools have a configurable timeout, normally 60s. A blocking tool is possible, but it requires the model to remember to call it and the shorter applicable timeout wins.
- [Agent Quota Guard](https://github.com/raysonmeng/agent-quota-guard) (MIT): interactive CLI wait tool and checkpoints; no verified Windows Desktop same-turn multi-hour evidence in the project's support matrix. [Usage Auto Pause](https://github.com/jpwinans/usage-auto-pause) (MIT): synchronous tool-boundary gates for Unix. [Codex Auto Resume Windows](https://github.com/songyb111-gachon/codex-auto-resume-windows) (MIT): recovery via a continuation after interruption, intentionally different. These are references, not vendored implementations.

## Local evidence

On 2026-12-27 local Windows: installed OpenAI.Codex 26.1218.6710.0; bundled CLI 0.180.0-alpha.5.1; features list marks hooks stable and enabled. An available feature flag does **not** establish hook invocation in every Desktop surface. No long-haul result or account-wide zero consumption may be inferred from synthetic tests. See VALIDATION.md for the acceptance matrix.
