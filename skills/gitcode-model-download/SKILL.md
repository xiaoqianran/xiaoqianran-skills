---
name: gitcode-model-download
description: 在用户已授权的 NexusDock/AgentDock GitCode（AtomGit）Linux Notebook 中，高效下载和验证 Git LFS 模型权重，包括 MiniMax H3、Qwen 及 Hugging Face 镜像仓库。用于连接 GitCode、选择组件、模型下载/续传、按 SHA-256 去重、并发与分块寻优、传输瓶颈诊断、真实大权重验收及维护下载器。优先复用已验证的 fast_model.py，不默认使用 CNB、PC1、PC2 中转，不处理 NPU 推理或模型引擎内部优化。
---

# GitCode 模型下载

## 1. 连接与准备

- 先调用 NexusDock `agentdock_context`，选择在线的 `gitcode-xiaoqianran`（或用户明确指定的 GitCode 节点），使用返回的 `node_id`；具体操作前调用 `workspace_context`。
- 已验证工作目录：`/opt/atomgit`；下载器：`/opt/atomgit/tools/fast_model.py`。检查实际 cgroup CPU、内存配额、磁盘、已有下载及其他任务，不以宿主机规格代替容器配额。多步骤任务使用 `task_create` / `task_manage`。
- 优先复用现有仓库和权重，不重复克隆、下载、安装依赖或删除文件；仅在用户明确要求时清理指定旧模型。勿停止其他任务。
- 验证 GitCode 仓库存在、origin 一致及 Git HEAD LFS 指针；按 OID 统计所选文件和独立对象大小，区分逻辑文件总量与去重下载量。

## 2. 默认下载路径

在目标节点运行，目标目录和组件按请求调整：

```bash
python -u /opt/atomgit/tools/fast_model.py \
  hf_mirrors/MiniMaxAI/MiniMax-H3 /opt/atomgit/MiniMax-H3 \
  --include 'FL2VA/*' --files 2 -j auto
```

- 依赖 Python、Git、requests；不要求 Git LFS CLI。 `--include` 可重复，未指定会下载整个仓库，务必符合用户范围。固定并发用 `-j 4`；必要时 `--files 1` 回退。
- V4：全局共享 Range 线程池，默认 2 活动文件；自动选择 4/8 并发、8/16/32 MiB 分块；基准 4 并发/16 MiB。单次 LFS Batch 最多 16 对象，预取地址后按需刷新；生产保持 HTTP/1.1 keep-alive。
- 每 2 GiB 生产窗口复核一项参数，基准及候选各 512 MiB；仅在完整窗口、无候选重试且提升 >15% 时切换（基准发生重试可优先选择无重试候选）。异常回退 4/16；所有探测使用实际所需字节，不重复下载。Auto 模式分块数据预算 ≤256 MiB（不含解释器/HTTP/系统缓存）。
- 通过 HEAD 中的 LFS OID 去重，先核验已有完整对象，再 reflink/本地复制；`--hardlink` 仅用于确定不可变的模型文件。 `--repair` 仅在明确允许替换已修改/损坏文件时使用。

## 3. 完整性与恢复红线

- 校验每次 Range 的 HTTP 206、Content-Range、精确字节数；签名 URL 不写入日志，不绕过限流或认证。保持有限重试与退避。
- 各文件按原始字节顺序写入、流式 SHA-256；不能合并各分块的独立 SHA-256 代替全文件哈希。只在 OID 匹配且落盘同步后原子发布。
- 断点保存连续且已 fsync 的前缀（约每 256 MiB），中断后截断未确认尾部并重算已有前缀哈希，不保存不可信哈希内部状态。校验失败拒绝发布；保留其他已验收对象。
- 日志中核对 `downloaded`/`deduplicated`/`scheduler_summary`、退出码、字节数、重试、哈希、总耗时和并发峰值。新代码或重要验收另行独立 SHA-256；常规已校验对象仍按 V4 规则复核，不默认跳过。

## 4. 维护与优化

- 先测瓶颈再修改：相同对象/总并发/分块，ABBA 或重复对照；区分短区间吞吐、完整端到端吞吐、协议请求时延，记录原始 JSONL。并发越多不一定越快。非同条件数据不得宣称因果加速。
- 修改候选版本并运行 `python /opt/atomgit/tools/test_fast_model.py`（改动后同时测试候选），通过真实权重校验后原子替换生产入口，保留上一可回滚版本。不要为优化而重新设计整个下载器。
- 现有证据与恢复路径见 [references/benchmarks.md](references/benchmarks.md)。HTTP/2 原生后端、可信校验缓存、无缝自适应、百 GB 级验收均属后续实验，未验收不得标为已实现。
- 结束前核验命令会话实际退出、报告下载范围及剩余权重、更新任务状态；仅报告已完成结果，不把运行中进度或估算当完成。
