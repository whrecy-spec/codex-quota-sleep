# Contributing

1. Start with a small reproducible case using fake per-window readings and a fake clock. Cite official host documentation when claiming hook or API behavior.
2. Read AGENTS.md and docs/ARCHITECTURE.md. Do not paste tokens, raw app-server data, account quotas, screenshots containing private conversations, or local logs into issues.
3. Add a regression test; run python -B -m unittest discover -s tests -v. Keep demo/install/uninstall understandable for a first-time Windows user.
4. Document whether a result is simulated, a real read-only metadata check, or live Desktop verification. For public distribution, maintainers must separately review scope, MIT attribution, artifacts and publication.

No dependencies are required for offline tests. We read the linked upstream documentation/designs for comparison. No third-party source was vendored. MIT applies to original code; do not attribute endorsement to OpenAI or comparison projects.
