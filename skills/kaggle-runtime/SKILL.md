---
name: kaggle-runtime
description: 通过 AgentDock 或 NexusDock 在 CNB 直接连接已授权的 Kaggle 实时 Notebook，执行 CPU/GPU/TPU 实验、逐 Cell 调试与批量实验、经校验的 HTTP Range 并行文件下载、Quick Save 和会话释放核验。用于机器学习研究及连续实验，优先复用现有 kaggle-runtime 与私有 Notebook，缺失时恢复固定源码。默认不使用 PC2、Ego Lite、Playwright；无法证明释放时保持资源锁，不重复申请。
---

# Kaggle Runtime

## Connect
- 获取 AgentDock 上下文；多设备用 NexusDock，优先 CNB。搜索、inspect 已有 `kaggle-runtime`，健康 Kernel 直接执行，不重复安装或登录。
- 缺失/故障才按 [recovery.md](references/recovery.md) 部署固定源码。保留原有私有状态、Notebook、凭据及归属。禁止同账户跨宿主或跨任务重复启动；单进程启动锁不是跨任务租约。确认现有会话归属再运行或关闭。
- 默认复用用户长期私有 Notebook；按已知实际引用连接。已知会话恢复使用 `start_session=false,use_browser=false`。只有获授权、无未决启动/释放且已有明确释放证据时才申请一次，`start_session=true,background=true,use_browser=false`，默认不联网。以实际 schema 为准。

## Experiment
- `job_status` 确认 connected=true 后真实核验硬件；T4 的 nvidia-smi 必要时加 LD_LIBRARY_PATH=/usr/local/nvidia/lib64。保留同一 Kernel，跨 Cell 复用变量、模型和优化器。
- `run_code(code=...,keep_cell=true)` 保存真实实验代码。长任务 background，合理间隔观察，不重复申请/重装/无效保活。记录种子、配置、指标、Checkpoint；传输大文件核对哈希，只加载可信权重。
- 优先保持 CNB，不为减少 MCP 往返而迁移服务器。探索性调试用 `run_code` / `run_code_cell`；已有 Cell 用 `run_cells`；完整新代码实验优先使用已上线的 `run_experiment_batch`（先核对实际 schema），一次提交命名 Cell、可选产物和 Quick Save。旧版缺少该接口时回退原有接口，不编造调用。详见 [batch.md](references/batch.md)。

## Transfer
- 默认直接在 CNB 调用 `download_file(remote_path,local_path,overwrite=false)` 一次，整文件下载并核对 bytes/SHA-256；不要预先手动拆成 900KB 分块、串行多次 MCP 调用或经 PC2/ChatGPT/R2 中转。
- 当前固定补丁支持 Jupyter HTTP 二进制、>=4MiB 自动 4 路 Range、512KiB 有界队列、连接复用、SHA-256、原子发布。保留 Kernel/Base64 兜底；不删除 Kernel 串行锁。实际能力、异常处理、测速与限制见 [transfer.md](references/transfer.md)。
- 旧健康 Runtime 不一定包含新版下载；检查实际已部署源码或已验证的 transport 返回值。缺失新实现时，仅在无活动/未决会话且归属明确时按 recovery.md 安全升级，不覆盖旧状态，不为测速重复申请 GPU。
- 优先归档精简结果、完整 Notebook 和必要证据；大文件校验完成即关闭本任务会话。仅文件传输验收用已授权 CPU 会话，不申请 T4/TPU。

## Deliver
- Quick Save 不重跑。优先 include_outputs=true；HTTP400 时先完整归档本地 Notebook 与输出，再 source-only Quick Save，核对远端版本及源码，保留额外本地 Cell。不要覆盖用户成果。
- 仅停止本任务所属会话：`disconnect_kaggle(shutdown_kernel=true,stop_session=true)`。停止成功不等于释放。
- 用 `kaggle_connection_status(include_release_evidence=true)` 查询真实官方证据；pending 时新版自动采集。**COMPLETE + GPU reserved=0 在真实双 T4 运行时同样出现，绝不能确认释放**。详见 [release.md](references/release.md)。
- 独立官方释放证据缺失时保持 release_pending，禁止继续申请。优先直接 CNB 官方接口；目前公开 SDK 无已验证的会话级释放凭证。必要时用户在正常登录的 Kaggle Active Events 页面确认；PC2/Ego 仅在用户允许且必要时作为可选兼容途径，不作为默认依赖。不得伪造确认。

## Invariants
- 409/429、未知 Session ID、未决启动/释放时保留状态，按 recovery.md 恢复；不盲重试、不清除锁、不输出凭据或私有 Proxy URL。
- 区分本地测试、Notebook 状态、实际 Kernel、远端会话和已验证资源释放。没有证据就报告阻塞；不将模拟结果当真实实验。
