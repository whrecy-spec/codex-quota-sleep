# Quota Sleep

[中文 / Bilingual README](README.md#中文) · [Download for Windows x64](https://github.com/whrecy-spec/codex-quota-sleep/releases/download/v0.2.0-alpha.3/QuotaSleep-Windows-x64.zip) · [Releases](https://github.com/whrecy-spec/codex-quota-sleep/releases)

Keep a long Codex Desktop task in the same turn across a natural quota reset. At a prompt or tool boundary, the guard checks both the five-hour and weekly windows, waits locally when either reaches your reserve, and releases the original operation once fresh headroom is available. No extra “continue” message is needed.

![English welcome screen](docs/images/welcome-en.png)

**English and Simplified Chinese in one portable app.** The interface follows the Windows display language by default. Switch languages at any time from the top-right menu; your preference is saved locally without changing project configuration.

## Getting started

1. **Unzip and double-click QuotaSleep.exe.** Use Windows x64, .NET Framework 4.8, and a signed-in official Codex client. No separate Python installation, terminal, or administrator privileges are needed.
2. **Choose project folder → Enable protection.** All new tasks in that project are protected by default. A wait starts when either the five-hour or weekly remaining quota is at or below 8%. Set your own reserve between 1% and 30%, or protect only tasks starting with `[quota-sleep]` on the first line.
3. **Review trust once in Codex.** Select **Open Codex trust review** and enter `/hooks`. Inspect and personally trust both the UserPromptSubmit and PreToolUse hooks. Then use Codex as usual. You can close the dashboard; keep your computer awake and online with Codex running. If an existing chat has not loaded the new configuration, let its task finish and open a new session in the same project.

## What happens during a wait?

Open **Wait history** to see which turn and boundary began waiting, the five-hour and weekly quota readings during the wait, and when the original operation was released. Stale quota windows are rechecked promptly. **Quota temporarily unavailable** concerns the quota read, not your Codex chat connection.

The timeline stays on your machine, shows the last seven days and is capped at 1,000 events across projects. **Export anonymous report** creates a JSON file only when you choose to. It contains timestamps, quota readings, states and report-local identifiers, not project paths, commands or conversations.

## Managing projects

- Adjust the reserve or protection mode without repeating the trust review. A wait already in progress keeps its original settings. **Stop waits in this project** only stops waits in the selected project.
- First-time integration creates `.codex/hooks.json` and `.codex/quota-sleep.receipt`. Keep these machine-specific files out of Git. **Remove this integration** does not overwrite configurations belonging to other tools.
- Projects connected through an older desktop preview still use that build's runtime. To use the new wait history, wait for any active task to finish, remove its integration from the original dashboard, then reconnect with the new app. Compatible source-based setups can instead select **Use existing setup**.
- To try the experience first, expand **Help and project management** and select **Try a 3-second demo (no quota used)**.

## Development

This repository maintains one source tree. The graphical desktop app lives in `desktop/`; quota policy and waiting logic live in `quotasleep/`.

~~~sh
python -B -m unittest discover -s tests -v
# Windows x64
python tools/build_desktop.py
~~~

The portable app bundles a pinned official CPython runtime verified with SHA-256. The source is [MIT](LICENSE) licensed; see the [third-party notices](desktop/THIRD-PARTY.txt) for bundled components.

[Architecture](docs/ARCHITECTURE.md) · [Desktop lifecycle](docs/DESKTOP.md) · [Validation](docs/VALIDATION.md) · [Changelog](CHANGELOG.md)
