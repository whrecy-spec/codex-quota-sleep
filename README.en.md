# Quota Sleep

Keep a long Codex Desktop task in the same turn across a natural quota reset. At a prompt or tool boundary, the guard checks both the five-hour and weekly windows, waits locally when either reaches your reserve, and releases the original operation once fresh headroom is available.

[Download for Windows x64](https://github.com/whrecy-spec/codex-quota-sleep/releases/download/v0.2.0-alpha.3/QuotaSleep-Windows-x64.zip) · [Releases](https://github.com/whrecy-spec/codex-quota-sleep/releases) · [中文](README.md)

**English and Simplified Chinese in one portable app:**

![English welcome screen](docs/images/welcome-en.png)

1. Unzip and double-click **QuotaSleep.exe**. The portable app includes its own Python runtime and uses Windows .NET Framework 4.8. The top-right language menu lets you choose English, Simplified Chinese, or the Windows display-language default. Your choice is saved locally without changing the project hooks. Sign in to the official Codex client as usual.
2. Choose **Choose project folder**, then **Enable protection**. Protect all new tasks there, or opt into specific tasks with a first-line marker. Either window at or below the default 8% reserve starts a wait; set your own reserve between 1% and 30%.
3. Select **Open Codex trust review** and enter **/hooks**. Inspect and personally trust the two project hooks. Then use Codex as usual. You can close the dashboard; keep the machine and Codex running. If an existing chat has not loaded the new configuration, open a new one in that project.

**Wait history.** Open **Wait history** for per-turn waits, tool/submit boundaries, quota samples and release times. The timeline is local, shows up to seven days and is capped at 1,000 events across projects. The optional JSON export uses report-local numbers, never prompts, commands, paths or account identifiers. Nothing is uploaded. A provider failure here concerns the quota read; it does not monitor your chat connection.

**Upgrading an older desktop preview.** Once any active task ends, remove its old project hook and reconnect from the new app to use the new runtime. Settings changes within a build do not rewrite trusted hook definitions. Existing compatible source-based setups can instead be adopted in place.

**Build & test:** run `python -B -m unittest discover -s tests -v`; on Windows x64 run `python tools/build_desktop.py`. See [architecture](docs/ARCHITECTURE.md), [desktop lifecycle](docs/DESKTOP.md), [validation](docs/VALIDATION.md), [MIT](LICENSE) and [runtime notices](desktop/THIRD-PARTY.txt).
