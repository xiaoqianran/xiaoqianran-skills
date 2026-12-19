---
name: cnb-codebuddy-runtime
description: 通过 NexusDock 或 AgentDock 在用户已授权的 CNB Linux 节点调用 CodeBuddy CLI。用于远程模型问答、代码任务、ImageGen/VideoGen、延迟工具发现、交互授权及认证/终端诊断。使用 CNB 登录 Shell 动态补齐 CLI 路径；需要确认的工具优先通过 tmux 真正的 PTY，不绕过权限检查。
---

# CNB CodeBuddy Runtime

## 原理

Nexus 默认 Shell 与 CNB 登录 Shell 的初始化环境不同。已验证 `bash -lc` 会加载 CNB/ACC 运行配置，但可能重置 PATH；在外层动态定位 CodeBuddy，然后在登录 Shell 中补回 CLI 所在目录并执行。凭据留在原授权环境，不读取、复制或输出其他进程的认证信息。

## 选择执行入口

- 纯模型问答：使用下方非交互脚本，禁用工具。
- 需要工具的非交互任务：按 CLI 实际能力限定权限；遇到延迟工具，保留 ToolSearch 与 DeferExecuteTool，不将 `--tools VideoGen` 当成完整工具链。
- 媒体生成或需要交互确认的任务：使用 [交互终端](references/interactive.md)，不反复重试已经被拒绝的非交互调用。

## 非交互模型问答

1. 调用 NexusDock `agentdock_context` 发现在线 CNB 节点；仅在唯一或用户指定时选择，不转移到 PC。涉及项目时先调用 `workspace_context`，使用明确的 workdir，遵守项目规则。复杂任务按节点要求匹配工作流、建立任务并记录进度。
2. 使用 `scripts/codebuddy.sh`：无参数为真实探测，单参数为只读模型问答（禁用工具、无会话持久化）。通过 `exec_command` 在目标节点执行脚本；如果脚本尚未部署，通过 `bash -s -- [prompt]` 与正确引用的 heredoc 传入脚本原文（已实测）。不要假定 GPT Skill 文件路径在远端存在。提示词始终作为单一参数传递，不拼接进 Shell 程序；CLI stdin 使用 `/dev/null`，防止吞掉脚本后续内容。
3. 探测设置 30 秒超时；要求退出码 0 且 stdout 恰为 `CODEBUDDY_OK`，无认证错误。实际请求检查 stdout、stderr 与退出状态；认证失败可能仍返回 0，禁止仅凭退出码宣布成功。正常问答无需先反复探测；新连接验收使用独立请求。
4. 无需脚本时，可执行等价核心命令（`PROMPT` 为安全传入的参数）：

```bash
CB_BIN=$(command -v codebuddy) && bash -lc '
  export PATH="$(dirname "$1"):$PATH"
  exec "$1" -p --tools "" --no-session-persistence -- "$2"
' bash "$CB_BIN" "$PROMPT" </dev/null
```

## 项目任务

- 默认脚本只做模型问答，不提供文件修改能力。需要项目操作时，先用 CLI help 确认当前版本参数，沿用相同登录 Shell 入口，显式限定工具与项目目录、权限和验收要求；不要关闭权限检查。先核对用户授权，独立检查文件差异及测试；提交推送须有授权。
- 默认单任务；用户授权批量媒体创作时，按 [交互终端与滚动队列](references/interactive.md) 控制在途数量。CNB 已观察四路 VideoGen 调用同时运行，暂以不超过四路为试验基准，不视为服务端并行计算或平台额度证明。空位才补任务，逐次确认，不重复提交状态不明的付费请求。

## 交互终端与延迟工具

Nexus `tty:true` 在 cnb-chutianqiuer 实测仅保持输入通道，三个标准流的 `isatty()` 均为 False。使用 CNB 已安装的 tmux 创建真正 PTY，再由登录 Shell 启动 CodeBuddy。完整命令、逐次确认与退出方式见 [interactive.md](references/interactive.md)。

- 先用 `/model:video-gen list` 或实际 ToolSearch 核实工具；`--tools default` 保留延迟加载。VideoGen 的工具名存在不代表已经成功生成。
- 正常展示并检查具体工具确认参数；只确认已获用户授权的本次调用，不自动批准未知命令或扩大到整会话权限。模型能力查询用 `list_models:true`，生成前按工具提示告知积分；遇到确认限制则报告，不使用 `-y` 或 bypassPermissions。
- 在结果中区分模型列表、能力查询、任务提交、实际输出和技术验收。退出只关闭本次拥有的会话，不影响其他用户任务。

## 故障与验收

- CLI 不存在：检查 `command -v codebuddy` 及官方安装状态；不要固定 NVM 版本或绝对历史路径。
- 认证失败：确认使用的是 `bash -lc`，必要时只检查相关变量是否存在，不输出值；若仍失败，报告授权入口不可用，使用官方登录流程，不扫描进程环境、不强制重新登录、不启动额外服务。
- 报告实际节点、退出码、脱敏模型输出、耗时及未验证项。容器重建后重新验收。历史结果见 [verified-cases.md](references/verified-cases.md)，不将历史成功视为当前成功。
