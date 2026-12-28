# Architecture / 开发说明

## 一条请求怎么走
1. 用户在自有可信项目启用本地 hook 并自行完成客户端审查。不同用户/工作树各自安装，单一源码，无「发布版」复制项目。
2. 宿主同步启动隔离模式 Python 进程。UserPromptSubmit 中标记仅限独立首行；仅兼容桌面编辑器产生的单个行尾 Markdown 反斜杠与 LF/CRLF，不识别正文子串或多反斜杠；状态主键绑定项目根目录、session_id、turn_id 的散列。PreToolUse 只处理已登记的同一轮。标记模式下没有标记不读取额度；桌面版还可对显式接入项目开启全新任务模式。子代理不隐式加入。
3. provider 使用独立官方 app-server 的标准输入输出，只发送 initialize、initialized、account/rateLimits/read。需要账号由官方客户端处理；代码不读 auth.json，不发送 prompts。只接受类型和时间均正常的 codex 双窗口。
4. 若任一窗口剩余量 ≤ 预留值，本次 hook 进程保持未返回。对已触发的窗口锁存刷新时间；剩余量充足且看到旧截止已过或刷新点前移才释放。每次释放都需要双窗口正向读数；过期/缺字段只算未知。窗口的前移是额外证据，不证明服务端刷新原因。
5. 成功输出空 JSON 对象，把原来的工具调用还给宿主，并不授予执行权。取消、最多六小时、连续读取失败（常规三次，重置边界五次）会返回「停止」并锁定该轮；客户端是否终止整轮取决于事件语义。绝不发「继续」开启新轮。
6. 另有本机首选项、最近一次选择的目录、版本化运行库，以及用户主动导出的报告。面板关掉不影响已启动的独立 hook 进程。没有服务/守护进程/定时任务。

| 层 | 文件 | 职责 |
| --- | --- | --- |
| 入口 | quota_sleep.py、Launch.cmd、quotasleep/cli.py | CLI、纯 JSON hook I/O、本地演示与诊断 |
| 呈现 | quotasleep/ui.py | Tk 面板、安装与取消确认、异步读取手动诊断 |
| 适配 | quotasleep/hooks.py、install.py | 事件/轮次绑定、绝对路径命令、变更后拒绝卸载 |
| 领域 | policy.py、gate.py | 双窗口校验和纯策略、可注入时钟、等待状态机 |
| 基础设施 | provider.py、store.py | 官方协议、限时子进程、SQLite 短缓存与读锁 |
| 验证 | tests/、tools/native_discovery.py | 离线故障演练及可选无模型宿主发现 |

## 并发、故障与安全
同一时刻的工具检查通过 SQLite 短租约共用一次额度读取；多个待执行工具仍分别拥有自己的宿主回调。这不是跨多个模型请求的全局配额锁。模型可能在两个检查之间用尽余额。后端更新时间、20 秒缓存和用户在其他设备/账号切换产生的不确定性必须保留。预计刷新点仅用于减少无谓探测，不用来猜测余额。

最大等待使用单调时钟；服务端刷新用 UTC Unix 时间；系统时钟跳动、睡眠恢复都可能导致保守停止。provider 默认 15 秒读超时；宿主 hook 请求 max-wait + 45 秒的超时。即使引擎保存了这一数值，也不说明桌面 UI、网络、外层工具没有更短超时。停止结果锁定在原轮，不尝试恢复失去的运行进程。

不记录 prompt、tool_input、transcript_path、绝对工作目录或原始账号响应。不要加入凭据读取、账号轮换、创建付费任务、修改宿主审批或私有端点。GUI 只在点按钮后更改选定项目；互不信任的多用户环境不在威胁模型内。

## 开发循环
在测试项目里提出一个小改动 → 先写失效/回归用例 → 修改对应层 → 跑离线全套 → 有需要才做匿名 native discovery → 更新验收矩阵、变更记录 → 提交。账号/真实长任务/发布均为另一步，由所有者明确确认。


Windows desktop layer: see [Desktop experience and lifecycle](DESKTOP.md) for the portable bootstrap, explicit local profile, compatible legacy adoption, official permission flow, and the release test matrix.

## 等待记录
journal.py 按项目、轮次和回调去重，保留等候起点、读数变化及恢复。导出重新编号，不包含路径、标识散列或第三方信息。状态正常且未等待的工具不会制造时间线噪音。过期窗口不再受 20 秒旧缓存影响；若上游本身仍未更新，重置附近以 5、15、30、60 秒间隔有限复查，正常轮询仍较慢。只有当前有效的双窗口读数才能放行。记录写入故障不会代替额度决策。
