# Quota Sleep · 额度守候

让 Codex 长任务在额度低时先等一等。到了提交任务或调用工具的节点，Quota Sleep 会读取五小时和每周额度；余量不足就留在原地，等自然重置后放行。早上回来，不用自己再发一句「继续」。

[下载 Windows x64 便携包](https://github.com/whrecy-spec/codex-quota-sleep/releases/download/v0.2.0-alpha.3/QuotaSleep-Windows-x64.zip) · [版本与更新](https://github.com/whrecy-spec/codex-quota-sleep/releases) · [English](README.en.md)

![额度守候桌面首页](docs/images/welcome.png)

**中英双语**：界面首次随 Windows 显示语言选择中文或英文；右上角可随时手动切换，偏好保存在本机，不改项目配置。

## 三步开始

1. **解压，打开 QuotaSleep.exe。** 使用 Windows x64、.NET Framework 4.8 和已登录的官方 Codex 客户端。无需额外安装 Python、打开终端或使用管理员权限。
2. **选择项目 → 开启项目守候。** 默认保护该项目之后的所有新任务；五小时或每周剩余额度 ≤ 8% 时进入等待。你可以在面板里把阈值改成 1–30%，也可以选择只守候首行带有 `[quota-sleep]` 的任务。
3. **首次在 Codex 确认。** 点「打开官方确认窗口」，输入 `/hooks`，分别核对并信任「提交任务前」和「执行工具前」两项。回到项目照常发任务。可以关面板，电脑和 Codex 要保持运行；若原会话没加载新配置，在同一项目新开一次会话即可。

## 等待时看什么？

点项目面板的 **守候记录**，可以看到哪一轮、在哪个节点开始等待，期间五小时和每周额度如何变化，以及什么时候放行。读到旧窗口时会尽快重查；看到「额度暂时读不到」代表读数失败，与 Codex 对话连接是两回事。

时间线只存在本机，显示最近七天的记录，全机最多保留 1,000 条。点「导出匿名记录」才会生成 JSON；你自己决定是否分享。导出的是时间、账户额度、状态和本报告内编号，不包含项目路径、命令或对话内容。

## 管理项目

- 随时调阈值或切换模式，无需重复授权；「停止此项目的等待」只停止所选项目里正在等待的任务。
- 首次接入只新增 `.codex/hooks.json` 和 `.codex/quota-sleep.receipt`，不要把这两份机器专属文件提交到 Git。「移除接入」不会覆盖其他工具的配置。
- 旧图形预览版项目仍使用接入时的运行库。要启用新时间线，等当前任务结束后移除原接入，再用新版接入。使用兼容源码版的项目可选择「沿用现有接入」。
- 想先看效果？展开「使用说明与管理」，可运行不使用账户额度的三秒演示。

## 开发

仓库是一套源码。图形界面位于 `desktop/`，额度策略和等待逻辑在 `quotasleep/`。

~~~sh
python -B -m unittest discover -s tests -v
# Windows x64
python tools/build_desktop.py
~~~

便携包内含固定版本、经过 SHA-256 校验的官方 CPython 运行库；代码为 [MIT](LICENSE)，其他组件见 [第三方许可](desktop/THIRD-PARTY.txt)。[开发架构](docs/ARCHITECTURE.md) · [测试记录](docs/VALIDATION.md) · [更新日志](CHANGELOG.md)
