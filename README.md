# Quota Sleep · 额度守候

[中文](#中文) · [English](#english) · [English-only README](README.en.md)

[下载 Windows x64 便携包 / Download for Windows x64](https://github.com/whrecy-spec/codex-quota-sleep/releases/download/v0.2.0-alpha.3/QuotaSleep-Windows-x64.zip) · [版本与更新 / Releases](https://github.com/whrecy-spec/codex-quota-sleep/releases)

---

## 中文

让 Codex 长任务在额度低时先等一等。到了提交任务或调用工具的节点，Quota Sleep 会读取五小时和每周额度；余量不足就留在原地，等自然重置后放行。早上回来，不用自己再发一句「继续」。

![额度守候桌面首页](docs/images/welcome.png)

**中英双语**：界面首次随 Windows 显示语言选择中文或英文；右上角可随时手动切换，偏好保存在本机，不改项目配置。

### 三步开始

1. **解压，打开 QuotaSleep.exe。** 使用 Windows x64、.NET Framework 4.8 和已登录的官方 Codex 客户端。无需额外安装 Python、打开终端或使用管理员权限。
2. **选择项目文件夹 → 开启项目守候。** 默认保护该项目之后的所有新任务；五小时或每周剩余额度 ≤ 8% 时进入等待。你可以在面板里把阈值改成 1–30%，也可以选择只守候首行带有 `[quota-sleep]` 的任务。
3. **首次在 Codex 确认。** 点「打开官方确认窗口」，输入 `/hooks`，分别核对并信任提交任务前（UserPromptSubmit）和执行工具前（PreToolUse）的两项接入。回到项目照常发任务。可以关面板，电脑需要保持唤醒、联网，Codex 保持运行；若原会话没加载新配置，等该任务结束后在同一项目新开会话即可。

### 等待时看什么？

点项目面板的 **守候记录**，可以看到哪一轮、在哪个节点开始等待，期间五小时和每周额度如何变化，以及什么时候放行。读到旧窗口时会尽快重查；看到「暂时无法读取额度」代表读数失败，与 Codex 对话连接是两回事。

时间线只存在本机，显示最近七天的记录，全机最多保留 1,000 条。点「导出匿名记录」才会生成 JSON；你自己决定是否分享。导出的是时间、账户额度、状态和本报告内编号，不包含项目路径、命令或对话内容。

### 管理项目

- 随时调阈值或切换模式，无需重复授权；已开始的等待沿用原设置。「停止此项目的等待」只停止所选项目里正在等待的任务。
- 首次接入只新增 `.codex/hooks.json` 和 `.codex/quota-sleep.receipt`，不要把这两份机器专属文件提交到 Git。「移除此项目的接入」不会覆盖其他工具的配置。
- 旧图形预览版项目仍使用接入时的运行库。要启用新时间线，等当前任务结束后用原面板移除原接入，再用新版接入。使用兼容源码版的项目可选择「沿用现有接入」。
- 想先看效果？展开「使用说明与管理」，点「看 3 秒演示（不耗额度）」。

### 开发

仓库是一套源码。图形界面位于 `desktop/`，额度策略和等待逻辑在 `quotasleep/`。

~~~sh
python -B -m unittest discover -s tests -v
# Windows x64
python tools/build_desktop.py
~~~

便携包内含固定版本、经过 SHA-256 校验的官方 CPython 运行库；代码为 [MIT](LICENSE)，其他组件见 [第三方许可](desktop/THIRD-PARTY.txt)。

[开发架构](docs/ARCHITECTURE.md) · [桌面端接入机制](docs/DESKTOP.md) · [测试记录](docs/VALIDATION.md) · [更新日志](CHANGELOG.md)

[English ↓](#english)

---

## English

Keep a long Codex Desktop task in the same turn across a natural quota reset. At a prompt or tool boundary, the guard checks both the five-hour and weekly windows, waits locally when either reaches your reserve, and releases the original operation once fresh headroom is available. No extra “continue” message is needed.

![English welcome screen](docs/images/welcome-en.png)

**English and Simplified Chinese in one portable app.** The interface follows the Windows display language by default. Switch languages at any time from the top-right menu; your preference is saved locally without changing project configuration.

### Getting started

1. **Unzip and double-click QuotaSleep.exe.** Use Windows x64, .NET Framework 4.8, and a signed-in official Codex client. No separate Python installation, terminal, or administrator privileges are needed.
2. **Choose project folder → Enable protection.** All new tasks in that project are protected by default. A wait starts when either the five-hour or weekly remaining quota is at or below 8%. Set your own reserve between 1% and 30%, or protect only tasks starting with `[quota-sleep]` on the first line.
3. **Review trust once in Codex.** Select **Open Codex trust review** and enter `/hooks`. Inspect and personally trust both the UserPromptSubmit and PreToolUse hooks. Then use Codex as usual. You can close the dashboard; keep your computer awake and online with Codex running. If an existing chat has not loaded the new configuration, let its task finish and open a new session in the same project.

### What happens during a wait?

Open **Wait history** to see which turn and boundary began waiting, the five-hour and weekly quota readings during the wait, and when the original operation was released. Stale quota windows are rechecked promptly. **Quota temporarily unavailable** concerns the quota read, not your Codex chat connection.

The timeline stays on your machine, shows the last seven days and is capped at 1,000 events across projects. **Export anonymous report** creates a JSON file only when you choose to. It contains timestamps, quota readings, states and report-local identifiers, not project paths, commands or conversations.

### Managing projects

- Adjust the reserve or protection mode without repeating the trust review. A wait already in progress keeps its original settings. **Stop waits in this project** only stops waits in the selected project.
- First-time integration creates `.codex/hooks.json` and `.codex/quota-sleep.receipt`. Keep these machine-specific files out of Git. **Remove this integration** does not overwrite configurations belonging to other tools.
- Projects connected through an older desktop preview still use that build's runtime. To use the new wait history, wait for any active task to finish, remove its integration from the original dashboard, then reconnect with the new app. Compatible source-based setups can instead select **Use existing setup**.
- To try the experience first, expand **Help and project management** and select **Try a 3-second demo (no quota used)**.

### Development

This repository maintains one source tree. The graphical desktop app lives in `desktop/`; quota policy and waiting logic live in `quotasleep/`.

~~~sh
python -B -m unittest discover -s tests -v
# Windows x64
python tools/build_desktop.py
~~~

The portable app bundles a pinned official CPython runtime verified with SHA-256. The source is [MIT](LICENSE) licensed; see the [third-party notices](desktop/THIRD-PARTY.txt) for bundled components.

[Architecture](docs/ARCHITECTURE.md) · [Desktop lifecycle](docs/DESKTOP.md) · [Validation](docs/VALIDATION.md) · [Changelog](CHANGELOG.md)

[中文 ↑](#中文)
