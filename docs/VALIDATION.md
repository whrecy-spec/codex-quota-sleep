# Validation / 测试记录

## Desktop, natural quota rollover

| Entry point | Observation |
| --- | --- |
| Submission | In one Windows Desktop submission, a selected task waited about 50 minutes. Shared five-hour headroom reached 0% and then naturally refreshed to 100%. The same turn returned one intended file read, without a new user prompt. |
| In-progress tool boundary | A real ongoing Desktop task was observed holding before the reset with 4% five-hour headroom. Following the scheduled rollover, the official reader showed 100%, then 99%. The same turn became ready and four subsequent command completions were observed, without a new user prompt. This does not establish the start time of its first wait or the absence of concurrent model activity. |
| Host connection | A separate observation reported an interrupted Codex stream. The prior status table overwrote earlier observations, so a causal link to the interruption or the rate of account-wide consumption cannot be established. The new journal measures local hook/provider activity, not host networking. |
| Short tool fixture | A synthetic quota change held one actual Desktop PreToolUse invocation for approximately ten seconds. The original operation then ran once. |

These natural resets were observed on the earlier guard before the new recorder was installed. Exact private paths, prompts, raw thread/tool IDs and account details are not included. No one needs to deliberately exhaust a subscription to repeat the offline cases.

## Release regression checks

Run **python -B -m unittest discover -s tests -v**. Coverage includes simulated hold → zero → expired reading at reset → verified fresh read → release, provider errors and recovery, stop/cancel, both quota windows, concurrency and de-duplication, report-local identifiers, retention and omitted private fields. No tests purchase credits, alter trust or require a model request.

The ordinary packaged x64 executable is exercised via **tools/desktop_journey.ps1** in a disposable Windows project/profile: enable, see pending trust, change the reserve without rewriting the hook, open the populated wait timeline, check that manual export is enabled, then remove. The shipped executable’s isolated QA also writes and parses a report using the same JSON writer as the Save dialog. The test never approves official Codex permissions.

For an optional native schema check run **python -B tools/native_discovery.py --fixture-profile**. The test uses a temporary empty profile and does not copy account credentials. A second Windows installation and long laptop sleep/resume are useful future compatibility checks.

## Historical regression

The first real runs did not enroll a task whose marker had been serialized with a single Markdown hard-break backslash. Regression tests now accept this exact first-line marker for LF and CRLF and reject extra text, repeated backslashes or a marker inside the body.


## Bilingual desktop (v0.2.0-alpha.3)
- Added catalog and XAML checks, a packaged-layout bridge error regression, and an isolated language-preference executable fixture. The WPF QA journey now checks initial locale, live English/Chinese text, editable threshold preservation and an unchanged project hook.
- Cloud verification uses the public v0.2.0-alpha.2 tree, Windows .NET Framework 4.8 reference assemblies for compilation, and disposable projects/profiles. Native WPF rendering, OS dialog layout, and full Windows GUI automation require a Windows run; cross-compilation alone does not validate them.


### Windows acceptance of the bilingual desktop

All 66 Python tests passed on Windows x64. The packaged executable (extracted from the ZIP) ran its isolated WPF QA on a Chinese-language Windows system: startup, live English/Chinese switching without losing an unsaved threshold, unchanged hook definitions, and local report export. The English welcome screenshot in the README comes from this run.

For the ordinary window journey, run `tools/desktop_journey.ps1 -Language en -PackagedExe <extracted-exe>` and repeat with `zh`. Both passed: enable a synthetic project, locate the trust-review control (without opening Codex or granting trust), save a reserve, open a populated Wait history, verify export availability, run the three-second no-quota demo, and remove only the fixture. The fixture supplies its own project directory instead of interacting with a user's folder picker.

`tests/LocaleRelaunchFixture.cs` independently starts the identical packaged entry point twice, once for each process. It sets en-US UI culture only in the test host, not in Windows. A fresh profile selected English automatically; switching to Chinese took effect immediately and persisted on the second process; choosing System default returned it to English. The welcome screen's primary controls fit within the window at 850 and 640 logical pixels. The native Windows folder picker and official Codex review window use their own languages.
