# Contributor / agent guide

Single source tree. Keep rules in policy.py, waiting in gate.py, host I/O in hooks.py and provider.py, local state in store.py and presentation in cli.py/ui.py. Prefer minimal changes with regression tests before adding new integration surfaces. Use synthetic traces for development and don't store live traces here.

No model API in the polling loop; no hidden account endpoints, credential import, automatic approval, credit purchase/redemption or chat recreation. Unknown/stale quota cannot imply safety. Never edit a user's real project, global Codex configuration or live task merely to test. User-controlled trust only. An untrusted hook shown by a host is not proof that it ran.

Run python -B -m unittest discover -s tests -v. Validate the entry point used. Update docs/VALIDATION.md and CHANGELOG.md, make focused Git commits and don't publish/push without owner permission.
