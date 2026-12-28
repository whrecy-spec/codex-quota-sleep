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
