---
name: modal-runtime
description: 优化 Modal 云平台的运行效率、稳定性和成本。用于 Modal CLI/SDK、Image 构建与层缓存、CPU/GPU 资源选择、云区域、RPC、Functions/Servers/Sandboxes/Clusters 与容器调度、HF/Xet 并行下载、Volume V2 与发布、跨容器文件缓存、CPU/GPU Memory Snapshot、弹性扩缩容、任务恢复、CPU 独立交付、HF/R2 传输、资源释放、可观测性、账单和平台基准实验。Windows Sandbox 的 Windows Server 2025 桌面、noVNC 实时查看与 computer-use 控制。优先复用已授权 CNB 环境，按用户要求可使用 PC2。适用于任何运行在 Modal 的模型或计算任务；不负责 vLLM/SGLang/ComfyUI 引擎内部算法、量化、KV Cache、推测解码、CUDA Graph shape 或算子调优，这些交给专项 Skill。
---

# Modal Runtime — 平台工程

## 1. 边界与执行授权
- 仅优化 Modal 平台可控因素及其与业务的接口。引擎参数、模型版本、精度和质量固定为对照条件；引擎内部阶段可用于定位平台瓶颈，但不在此 Skill 给出调参配方。需要引擎专项优化时交给对应 Skill，保留相同 Modal 环境进行验收。
- 优先 CNB 已授权 CLI/SDK；按用户要求使用 PC2 等主机。通过 NexusDock/AgentDock 发现节点、workspace_context 和已有任务；不硬编码账号/路径。先读项目规则、当前配置、锁文件和实验，区分历史与现行配置。
- 预检 `modal --version`、`modal profile current`、`modal app list --json`、`modal container list --json`、`modal volume list` 及已安装版本 help。确认 workspace/environment、资源归属。状态/续跑查原 App/call/container/receipt，不启动新 GPU，不泄露凭据。
- 源码审计、离线预览、认证检查不授权付费资源。明确 GPU/CPU/RAM、并发上限、超时、预计费用、构建/存储成本和结束条件。超时不是费用上限。未经授权不扩容、切换 GPU/profile、创建 Volume、下载权重或部署。
- 查询 Modal 官方文档时，必须先读取 docs 索引 [llms.txt](https://modal.com/docs/llms.txt)：它是 Modal 官方文档的总目录与入口清单，包含各主题页面的标题、链接和简介。先通过索引定位与当前问题对应的 SDK 签名、guide、changelog、示例等具体页面，再按需读取该页面正文，不要盲目猜测文档路径或整站抓取。无法访问外网时使用镜像仓库 `xiaoqianran/modal-docs`，其内容为同一来源的 `llms.txt` 与文档索引。
- 文档内容与本地实际安装的 Modal SDK/CLI 版本及账户能力冲突时，以实际安装版本和账户能力为准；在线文档用于确认最新签名、限制与官方能力，不替代本地 probe 和实测证据。官方 [Modal Skill](https://github.com/modal-labs/modal-client/blob/main/py/modal/skills/modal/SKILL.md) 是 API 基础知识，本 Skill 是平台优化决策与实测证据补充，不替代它。官方生产规模、客户自报、文档能力、自己实测、研究假设分别标记。

## 2. 平台优化工作流
1. **基线**：固定业务 workload/model revision/engine/image/quality，测控制面、排队、Image build/pull、容器 entry、应用初始化、首业务、热态、commit、交付、缩容尾部及累计资源秒数。独立阶段不可与嵌套 span 重复相加。
2. **Image**：固定依赖，复用长期依赖层，隔离架构相关 Wheel 与常变代码。能在 CPU 构建则不占 GPU；GPU 构建/验证限必要步骤。**预编译优先（并核对三元组：Python ABI + torch 版本 + GPU 计算能力）**：安装 CUDA 扩展或自定义算子（nvdiffrast、cumesh、flex_gemm、o_voxel、flash-attn、xformers、gsplat 等）前，先找现成的预编译 wheel/镜像/他人构建产物（GitHub release、ComfyUI/TRELLIS 社区仓库的 wheels 目录、HuggingFace 上的预编译包、crates.io/Docker Hub），允许为兼容预编译而调整 Python/torch/CUDA/镜像版本；只搜 PyPI 没找到不等于只能编译，必须再搜一轮社区。找不到才从源码编译，并记录编译耗时与架构列表。精确传输源文件，不上传整个仓库或秘密。验证实际解释器、二进制 ABI 和真实最小功能。
   - **版本化 Image 实现**：项目 main [df88191](https://github.com/xiaoqianran/modal-vllm-sglang/commit/df8819132e4ddc8ea7d5c592be02d0062d20ad8b) 提供 opt-in `run.py image plan/build/verify` 与 `deploy --image-receipt`；构建指纹不是 Image 内容 SHA，按已验证的固定 ID 部署。真实 CPU 小镜像构建、命名版本读回、V2 跨层缓存已验证；`CCACHE_DIR` 不会自动启动 ccache，实际 GPU 编译提速尚未验证。保持原生产默认不变。
   - **部署与导入分离**：预构建完整引擎 Image，按依赖锁/平台/CUDA 复用版本化 Named Image 或已核对 ID；模型路径、版本与离线变量放运行时 env，代码/配置最后 copy=False，权重留 Volume。不要把首次 OCI 解包、重复 Image 解析、GPU 冷启动混算。具体 eStargz/HF Registry 方案与实测见 [image-import.md](references/image-import.md)。
3. **模型准备**：CPU 下载并验证固定 revision/组件；优先已验证 Volume、`modal-benchmark` Native Xet；缺失任务动态领取、批量 commit、独立回读再发布 ready。公开模型默认匿名；门禁显式授权。GPU 不重复下载/物化权重。
4. **跨容器缓存**：区分 Volume 权重、宿主页缓存、文件级编译缓存、进程状态、Modal Memory Snapshot。用兼容性指纹、实际命中回执、独立容器验证；缓存存在不等于命中，新容器不等于后端冷。避免重复写入/全量复制；保留原生验证。
5. **执行与扩缩容**：按工作负载选择 Function/Class、Server、Sandbox 或 Cluster；请求路由区域与计算区域分开；Function 与 Server 的 routing_region 选项和 SDK 调用限制不同，存量 Function 的路由迁移须创建新身份，先做小载荷 RPC/HTTP 对照。见 [regional-routing.md](references/regional-routing.md)。实验默认 `modal run` / `with app.run()`（main guard），单卡 min=0/max=1、短 scaledown、明确 timeout/retries=0。一次有界调用完成兼容热态试验；持久服务仅按请求部署。控制面/CPU 状态查询不触发 GPU health。扩容按剩余工作、启动延迟、费用、实际容器重叠判断；租约、原值及回退核验不可省略。
   - **Sticky Sessions**：适合长会话／游戏状态固定容器，而非多用户状态隔离。Lumine2 实验候选 [649819e](https://github.com/xiaoqianran/modal-vllm-sglang/commit/649819ebff7816aa8775672ee8d77f201f2a064f) 仅允许单 owner、拒绝不同 session、保留原直连；离线 26 项通过，真实云端 header/source 隔离与会话回收仍需验收，不自动启用。Snapshot 不因 Volume 权重文件更新而失效，必须绑定模型版本、容器/镜像版本并重新捕获验证。
6. **Snapshot**：使用独立、授权的部署（官方 Memory Snapshot 需要部署）；按业务与硬件实测 off/on × warmup off/on；记录捕获、恢复、miss、自然缩容、首业务、热态、资源秒数。CPU snapshot 不保存 GPU 权重；不能将 post hook 耗时当完整 restore。引擎内部 warmup 内容由专项 Skill 确定；固定正式业务质量。
7. **任务与交付**：冻结 intent/attempt、记录 call/receipt；不确定提交先查询而非重发。原始产物先 commit，再发布校验凭证并独立回读。大结果走 Volume/HF/R2，小指标直接 JSON；CPU 独立完成传输、归档、衍生和恢复，不让 GPU 等待外部网络。交付失败不重新推理。
   - **原生完成事件**：`FunctionCall.logs.stream()` 仅作诊断，日志退出也可能只是空闲超时。用 `get.aio()` 的实际结果与业务发布凭证确认成功；对已保存 call ID 并行等待，按实际观测完成顺序启动后续步骤，不重发任务。modal-benchmark main 已新增 `iter_download_completions`（[85051a6](https://github.com/xiaoqianran/modal-benchmark/commit/85051a616c33294029417ed525e630dfa63fec70)；仍未发布新版 PyPI），双独立 CPU 下载回执恢复实测先后 ready 相差 3.736s，非大型权重或网络延迟 A/B。
8. **释放**：实验归档后退出 App context；授权取消仅针对精确所属 App ID。核对终态与所属容器均退出；查询失败报告未知，不盲目补开。部署服务 scale-to-zero 与停止部署分开；不影响其他任务，不删共享缓存。

## 3. 默认决策与反例
- 选 GPU 比较同质量单位产出总费用，先通过真实硬件/兼容性门禁；不按单价或 GPU 名称排序。单卡算子研究交给专项 Skill。Modal 节点 CPU/RAM/PCIe/后端存储可能不同。**预编译优先于源码编译**：需要 CUDA 扩展时先找现成 wheel/镜像，为兼容预编译可调整依赖版本；只查 PyPI 就下“只能编译”的结论是错的（反例：ply2glb 的 nvdiffrast/cumesh/flex_gemm/o_voxel 不在 PyPI，却在 ComfyUI-Trellis2 等社区仓库有 Linux cp312 预编译 wheel，自编译花了一小时）。**选 wheel 必须核对三元组：Python ABI + torch 版本 + GPU 计算能力（SASS 架构）**；用 `cuobjdump --list-elf` 查真实 SASS，`strings | grep sm_` 不可靠。实测：Torch291 轮子是 sm_120，只能在 RTX-PRO-6000 上跑（B200 是 sm_100，报 no kernel image）；L40S(sm_89) 用 Torch270 轮子时 cumesh/nvdiffrast/flex_gemm 可 import 但 o_voxel 需要 torch≥2.9 ABI，无现成可用组合。**为匹配预编译轮子可以换 GPU 型号，且 torch 发行版要支持该卡计算能力**（sm_120 需 cu128，cu126 的 torch 自身不支持 sm_120）。
- Native Xet 为历史稳健基线；不要默认强制云厂商/区域、更多 Worker、Range 接管或慢节点替换。按缺失文件、启动成本、吞吐、区域倍率和实测决定；包默认与应用配置分开。
- Volume V2 适合并行发布但不保证读速优于 V1。不同 writer 用独立路径；Volume 不是事务/分布式锁。关闭文件再 commit/reload；失败/丢回复重新核验，不合并有因果依赖的屏障。
- 磁盘缓存跨容器复用与 Snapshot 是不同机制；只因某个引擎阶段缩短不能宣称 Modal 冷启动或费用下降。优先实测完整请求和资源占用。
- Functions 的排队/retry 与 Servers 的 503/429、应用层重试不同；best-effort affinity 不保证正确性，sticky session 不等于持久存储。GPU Cluster 的容器数按 cluster size 计。
- 并发 HTTP、多个容器与真实并行工作分开；健康/模型查询可能触发 GPU 或刷新 idle。禁止为监控而保活。临时 autoscaler override 无可靠服务器 TTL 时硬终止可能残留，需恢复并核验。
- **提交规范（阿里规范 / Angular 风格）**：所有 git commit 用 `<type>(<scope>): <subject>`，type ∈ feat/fix/docs/chore/refactor/test/perf/build/ci/style，subject 中文简洁；有改动的提交要推送（`git push origin <branch>`）并回报 commit hash 与推送结果。改完 skill/规范后同样按此提交推送。

## 4. 按需加载（不全读）
| 任务 | 参考 |
|---|---|
| 官方文档索引（llms.txt，按主题定位后读取） | https://modal.com/docs/llms.txt（镜像：`xiaoqianran/modal-docs`） |
| CLI/SDK、RPC、区域、执行原语、停止 | [runtime.md](references/runtime.md) |
| Function/Server 地域路由、费用、低延迟 HTTP、实测与安全迁移 | [regional-routing.md](references/regional-routing.md) |
| HF/Xet、Worker、Volume/ImageFS/对象存储 | [model-storage.md](references/model-storage.md) |
| Image、Wheel、CPU/GPU、Cluster/RDMA | [image-gpu.md](references/image-gpu.md) |
| OCI 导入、完整引擎 Image、Named/ID、gzip/zstd/eStargz、HF Registry | [image-import.md](references/image-import.md) |
| 硬件 probe 与平台迁移验证 | [gpu-validation.md](references/gpu-validation.md) |
| Modal 冷启动、跨容器缓存、Snapshot | [cold-start.md](references/cold-start.md) |
| Functions/Servers/Sandboxes、扩缩容、恢复、交付 | [serving-delivery.md](references/serving-delivery.md) |
| 官方/企业/自有证据及缺口 | [project-evidence.md](references/project-evidence.md) |
| 设计、计时、可观测性、成本与数据查询 | [benchmarking.md](references/benchmarking.md)、[benchmark-data.csv](references/benchmark-data.csv) |


- **Modal 654 实测（2026-12-29）**：先 [Sticky Sessions CPU 10/10](https://github.com/xiaoqianran/modal-vllm-sglang/commit/af162089431d68ea95af977c139f57a3592f2be1)，再 [Function 3/3 & SASH Server 单 PRO6000 19/19](https://github.com/xiaoqianran/modal-vllm-sglang/commit/1c3f98cceff4838f653c6e2097c7c7d58177c48c)；原生热 P50 63.561ms，公网经 PC2 代理 P50 392.435ms，确定持锁后真实409，reset 清 KV/episode 但非跨 owner 清理。普通授权 Bearer 不带/错误401、正确请求受保护 CPU Tasks /openapi.json 200；SDK start 和专用 session token 独立通过。最后 [GPU Snapshot 实验](https://github.com/xiaoqianran/modal-vllm-sglang/commit/3477b759ce4ac005001aa4bf772972af57d6802a) 首容器真实20/20，初始化屏障证明无 owner/请求/持锁，首 ready142.349s，原生 pre98.119s、post-hook port0.277s；平台日志仅开始 Creating GPU memory snapshot，TaskGetInfo snapshot_behavior UNSPECIFIED，**未证明捕获完成或新容器恢复**，未启动第2次，不能称0.277s是快照恢复延迟。GPU Snapshot默认关闭。全部实验App已停止、容器空。开发/验收仅用已有授权的 Modal CLI/官方 SDK，不用Chrome DevTools或网页登录。Windows CLI若系统代理已启用但SDK RPC失败，检查官方 `modal[api-proxy-support]`（1.7.1）及复用现有代理的临时进程 HTTP_PROXY/HTTPS_PROXY、PYTHONUTF8/PYTHONIOENCODING=utf-8；不改全局代理，不输出凭据。

## 5. 验收与报告
- 记录 source/config/image/model revision、workspace（无凭据）、实际硬件/driver、App/call/container/capture ID、资源配置、原始日志、分段时延、独立样本数、质量、费用或估算、产物凭证与释放状态。
- 区分官方量化实验、官方生产统计、客户自报、文档能力、历史自有实测、本地实测、模拟、费用估算和待验证假设。只复用同口径历史数据；不因单轮胜出改通用默认。无新假设不重复花钱。引擎性能数据不作为平台归因证明。
- `scripts/t4_smoke.py` 可选单卡硬件探针，仅获明确付费 GPU 授权后运行；无下载、部署、创建卷。 `python -m unittest discover -s scripts -p 'test_*.py'` 仅验证本地解析，不代表真实 GPU 测试。

## 6. Windows Sandbox 桌面（按需）
- 用 `modal/base/windows-server:latest` 创建 Windows Server 2025 microVM；脚本 [computer_use_windows_desktop.py](scripts/computer_use_windows_desktop.py) 首次安装 TightVNC + Python + websockify + Pillow/pyautogui + noVNC，发布命名镜像 `modal-windows-vnc:v1` 后复用。
- 无内置桌面 UI：入口运行 TightVNC（5900）+ websockify/noVNC（6080），用 `sandbox.create_connect_token(port=6080)` 生成 `vnc.html?autoconnect=1&resize=scale&show_dot=true&_modal_connect_token=...`；VNC 密码 `modalvnc`。
- 必配：`HKLM:\SOFTWARE\TightVNC\Server\AllowLoopback=1` 并重启 `tvnserver`（否则报 loopback denied）；重启后清理 session≠0 的 TightVNC 控制界面进程避免弹窗抢焦点；链接加 `show_dot=true` 解决 TightVNC 初始不发送光标。
- 剪贴板：脚本向 noVNC 的 `app/ui.js` 注入两个按钮——「发送本机剪贴板」（`navigator.clipboard.readText()` 后 `UI.rfb.clipboardPasteFrom`）和「复制远端到本机」（`navigator.clipboard.writeText`）；浏览器需 HTTPS + 用户授权。
- 操作经 `Sandbox.exec` 调 `C:\agent\desktop.py`：截图（base64 PNG）、click/move/scroll/drag/type_text/press_key/launch/wait；`exec` 启动的后台进程随其退出，持久应用用入口或计划任务。
- 限制：仅 x86_64、无 GPU、仅 Sandboxes（不支持 Functions/Classes/Endpoints）、无目录快照、内存最小 2048 MiB、磁盘 512 GiB。
