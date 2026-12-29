# Modal Image 导入与复用

## 先分清要优化哪一段
- **新 OCI 导入**：Modal 将 Registry 镜像转换为自身 ImageFS（传输、解包、文件系统复制、保存）。只有导入后才可利用 ImageFS 文件索引、分层缓存与按需读取；GPU 新容器不意味着每次都重新完整拉取 Docker 镜像。
- **重复部署**：保存已构建的完整引擎 Image，使用版本化 Named Image 或已核对的 `im-...`。这是跳过导入，不是把首次导入本身加速；同一内容命中缓存时快，变更定义/锁/平台可能重建。
- **GPU 就绪**：分开调度、容器启动、Python import、引擎/权重/JIT/预热、首请求与热态；不可将任一内部 span 或 SDK wall time 当实际 GPU 计费。GPU Snapshot 只有部署后的真实捕获/新容器恢复验证可证明有效；首次捕获不算恢复。

## 默认决策
1. 先检查本账户、环境、项目现有锁与 Image ID；不凭镜像大小或 uv 安装秒数选方案。固定 OCI digest 或 wheel/依赖锁、架构、CUDA/ABI，并保留已验证路线。官方镜像、Slim+uv 均可；预编译优先。
2. 每种兼容引擎环境构建一次：稳定键包含 base、Python/平台、apt/uv lock、构建命令、CUDA/计算能力及构建所需 env。避免将项目版本、业务路径、模型缓存路径写入 Image 层；使用 Function/Class 的 `env=` 注入运行时设置，保留 PYTHONPATH/离线变量及所有 CPU/GPU 调用点。代码与配置最后用 `copy=False` 挂载；权重留在验证后的 Volume。
3. 独立 CPU 构建完成并验证后，再 `Image.publish("engine:version")`。部署只引用已验证的固定 ID（`Image.from_id`）或核对 Named Image 的解析 ID（`Image.from_name`）；标签可变，不承诺跨工作区 ID 可访问。升级通过新版本构建/回滚，不覆盖正常服务，不默认 `force_build`、`MODAL_IGNORE_CACHE`。同一工作区可显式发布到有权限的其他 environment。Named Image 不含 GPU 常驻承诺。
4. 首次导入大 OCI 时，官方 [eStargz](https://modal.com/docs/guide/fast-pull-from-registry) 是明确支持的专门快拉取路径。BuildKit >0.10，导出用 `--output type=registry,compression=estargz,force-compression=true,oci-mediatypes=true` 直接推到已授权的 Docker Hub/ECR/GAR，避免后续普通 docker push 转回 gzip。核对不可变 digest、`containerd.io/snapshot/stargz/toc.digest` 和原始 Modal 激活日志；未验证不宣称加速。GHCR 不在官方快拉支持列表；SOCI/Nydus/zstd-chunked 等没有确认的 Modal 专用快拉依据。重压缩、Registry 写权限、存储/流量成本及新一轮 CPU 导入先授权。
5. Hugging Face `cr.hf.co` 是标准 OCI Registry（[HF 文档](https://huggingface.co/docs/hub/en/containers)）。专用 `hf containers pull` 的并行 Xet/块缓存收益不能归给 Modal 的普通 `Image.from_registry`；未压缩 tar 避免 gzip 解压但仍需解包和保存，可能增加传输字节。[PyTorch/vLLM 共同公告](https://pytorch.org/blog/pytorch-and-vllm-partner-with-hugging-face-on-xet-optimized-container-images/)明确区分专用客户端与普通 pull。自行构建可选择稳定 wheel/硬件对应预编译内核；`Image.run_commands(volumes=...)` 可独立保留包管理缓存，不是调整 Registry 解包 CPU 的接口。官方 `Image.from_registry` 未公开解包线程/CPU 调参。
6. HF 模型权重仍走独立 CPU 下载器。modal-benchmark >=1.5.3 的 `cache_root` 按已解析清单隔离不同快照，独立下载器/进程并行；相同物理快照保留互斥/回读。不要把同一显式 `base` 当共享父目录，禁止为加速删除锁或在 GPU 中下载权重。

## 长期构建原则（2026-12-27 确定）
- **自主配置 + 上游预编译**：优先使用精简、自主锁定的 Modal Image 配方，安装官方 wheel 或原生二进制，不默认自行编译源码。满足同等功能、版本/ABI、稳定性且通过真实硬件验收后才切换；不因偏好否认上游 OCI。官方大镜像可保留作参考/回退，或用于暂时没有兼容预编译件的复杂环境（例如 cu134 显式 wheel index 路线尚待验证）。无论哪条配方，目标都是提前构建、共享、按不可变 Image ID 部署，而不是每次启动再安装。
- **预编译不等于零 JIT**：wheel 内的原生算子、预编译 cubin/PTX 与运行时 Triton/torch.compile/FlashInfer 的编译、调优、CUDA Graph 捕获分开记录。发现实际依赖源码编译时视为明确例外；持久化编译缓存按引擎/依赖版本、CUDA/驱动 ABI、实际 SM、编译选项与模型/shape 等适用参数隔离，不盲目跨 GPU 共用。
- **按真实芯片验收**：L4/L40S 为 SM89；RTX PRO 6000 为 SM120；B200 为 SM100；B300 为 SM103。Modal 的 B200+ 可能分配 B200 或 B300，且 B300 要求 CUDA 13.1+；同时支持两种硬件才开启该回退，记录实际 GPU、架构及驱动，不能仅凭 Blackwell 名称判断兼容。依据：[NVIDIA Compute Capability](https://developer.nvidia.com/cuda/gpus) · [Modal GPU](https://modal.com/docs/guide/gpu)。

项目盘点（`modal-vllm-sglang` main `51fd9b2`）：25 个模型目录/默认或候选配置，非实测部署数量：14 自主配置（001、002、005、006、008、009、013、020、021、023、026、027、032、033），6 Tela 薄环境（010、011、016、017、018、019），5 重型 OCI（007、012、024、025、034）。007 当前实际 app 使用外部 SGLang 环境，013 FlashVSR 为 CUDA 基础镜像加源码编译的明确例外，不能把这些计数等同于纯 wheel 或全部已预编译。具体配置以项目当前源码和 [image-build-policy.md](https://github.com/xiaoqianran/modal-vllm-sglang/blob/main/docs/image-build-policy.md) 为准。

## 自有实测（2026-12-27，单轮，不作为通用默认）
完整来源：[modal-vllm-sglang 的 image-build-policy.md](https://github.com/xiaoqianran/modal-vllm-sglang/blob/main/docs/image-build-policy.md)。工具：`tools.compare_environments`、`tools.compare_registry_imports`，默认 dry run；真机须明确授权。

| 项目 | 条件与实测 | 边界 |
|---|---|---|
| FLUX.3 Image Klein 环境 A/B | L40S 同权重、BF16、1024²、16 步；OCI/Slim+uv 首次部署 300.586/330.528s，重复 3.354/4.411s，引擎初始化 147.315/156.299s，热 SDK 中位 5.133/5.097s | 首次观察可能命中已有部分缓存；仅各一容器，非计费时长。 |
| OCI 导入拆分 | 12.217GB vLLM-Omni 0.34.0（52 gzip 层）base 266.45s，其中 copy ~13s、unpack156s、rootfs copy26.65s、save58.98s | copy 可能复用 blob；不能按尺寸/copy 时间推断网络传输速度。 |
| 同一已构建 Image Named/ID | 名称解析 0.288s、ID 0.320s；另建 runtime env 层17.79s；网络阻断 CPU ready RPC26.007s，Python import20.625s | 都是原 Image 复用。CPU import 不证明 CUDA 扩展或 GPU 推理可用；没有模型加载。 |
| 官方 vLLM 0.36 gzip/zstd | 41层，ordered rootfs diff IDs 相同；10.151/8.011GB，首次 SDK 导入 192.010/179.744s，重复 0.412/0.371s，ID 0.297/0.299s | 双 CPU 导入观察、未强制冷缓存；无 eStargz TOC，zstd 不是 eStargz。 |
| 官方 vLLM 0.34 Docker gzip/HF OCI tar | 40层、config 与 ordered diff IDs 相同；10.037/25.935GB，首次 SDK 导入 193.793/264.595s，重复 0.366/0.385s，ID 0.289/0.282s。builder 184.96/256.86s，transfer ~11/95s，unpack ~111/113s，copy15.06/10.36s，save39.38/32.28s | HF 此轮慢 70.802s（36.53%）；真实匿名 OCI 导入通过，无原生 Xet/eStargz 证据。跨 Registry/格式且缓存状态未知，不能归因于单一压缩算法。仅 CPU 镜像构建，无 GPU 或模型。 |
| PyTorch 2.7.1/cu128 + Diffusers 0.33.1 | OCI/Slim+uv CPU 导入验收均通过，130/56 个 Python 包；首次观察 112.037/35.023s，重复 1.472/0.877s；Python 3.11.13/3.11.18 | 普通 PyTorch 环境可优先小型 wheel 方案；非全量依赖或 GPU ABI 等价，缓存状态未知。 |
| vLLM 0.34.0 text | 官方 OCI 缓存命中 22.783s，wheel 构建 86.547s 且 CPU 导入通过 | 官方审计找不到 python 命令，未完成同条件 import（不是引擎失败）；FlashInfer 原生包内容有差异，不比较 GPU 性能或首次冷构建。 |
| SGLang 1.0.1 | 官方 OCI 原始导入耗时408.56s，客户端断连前未取得完整最终回执/审计；uv 0.12.5 拒绝 cu134 backend | 暂保留官方环境；候选方案使用官方显式 wheel index 并保持原锁与哈希，尚未验证，不为通过安装擅自降级。 |

以上三组共十个临时 CPU app 已停止，无 GPU。按实际依赖选择方案：普通 PyTorch/CPU/简单 Diffusers 优先精简锁定 wheel；vLLM/SGLang 等复杂 CUDA 引擎现有已验证环境先保留，优先评估自主锁定的官方预编译路线，完成版本、原生扩展和 GPU 真机验证才替换；不要将单轮首次观察或 CPU 软件包导入当作 GPU 冷启动/质量结论。

所有上述完成的临时实验已退出；缺少可归属的 Modal 用量资料时，不填“真实 GPU 计费秒数”。独立记录原始日志、首/重复命中、容器 ID、区域、分段耗时、实际输入/产物与释放状态。若为比较首次新导入，必须承认共享层/平台缓存不可控，不按单轮结果宣称普遍优越。

官方补充：[ImageFS](https://modal.com/blog/jono-containers-talk) · [Images](https://modal.com/docs/guide/images) · [Builder 迁移（2026.10）](https://modal.com/docs/guide/migrate-image-builder) · [Named Images](https://modal.com/docs/guide/named-images) · [SDK Image](https://modal.com/docs/sdk/py/latest/Image) · [Snapshot](https://modal.com/docs/guide/memory-snapshots) · [Billing](https://modal.com/docs/guide/billing)。

## Lumine2 SASH 预编译 A/B（2026-12-29）

来源：[modal-vllm-sglang 对照分支 3a01656](https://github.com/xiaoqianran/modal-vllm-sglang/tree/3a01656c0c8d653013c1e0c54f75f09cb0427aa1)。官方 SASH 固定源码 0faaf2ad8dc688fd5b193726e64d4433900103c0，LumineResearch/Lumine2 checkpoint 64536d015fde3c5b519b05b314ada4c64beb646f，11文件 / 19,326,378,362 B，modal-benchmark 4 CPU writer 43.063s。两次单 PRO6000、Python3.13.17 / Torch2.12.0+cu130、官方 FP8 KV/MTP/128K，合成首帧及12热轮内容 SHA 一致，各一轮，不是同一物理 GPU UUID；benchmark worker SHA一致。

| 配方 | CPU 构建 / 预检 | 真实 GPU（容器内端到端直接动作） |
|---|---|---|
| SASH 官方 portable | 复用基础层依赖层9.89s，官方 imports-only通过 | 首318.341ms，热P50 72.6065/P95 85.036ms，初始化84.044s，峰14915MiB |
| SASH 预编译 wheels（FA2 + native causal） | 复用基础层新增FA2 36.01s、causal 5.75s、imports17.31s、env2.15s，合计61.22s；CLI完整87.989s，原生双扩展导入通过 | 首269.636ms，热P50 66.8585/P95 76.069ms，初始化81.053s，峰14827MiB |
| 默认 Linux 源码 | 已编译 causal-conv1d，FlashAttention 仍未完成，18m22s 主动停止；不是完整耗时 | 未进行 |
| [社区 Docker 打包](https://github.com/LumineResearch/Lumine2/pull/20) | 官方维护者建议独立社区维护；fork Dockerfile 实际排除两扩展使用 portable，未找到可直接拉取的发布镜像 | 与 portable 同核心路线，不另称四套引擎 |

预编译候选实际使用：
- [mjun0812 FlashAttention v0.9.17](https://github.com/mjun0812/flash-attention-prebuild-wheels/releases/tag/v0.9.17) ：`flash_attn-2.8.3+cu130torch2.12-cp313-cp313-linux_x86_64.whl`，SHA256 `65396c44e7e4ad10d7a427eccdd7ddaca6ea3dde148dd5ea5cac15a00bc089ae`。
- [Astral causal-conv1d v1.6.2.post1-r2](https://github.com/astral-sh-build/build-causal-conv1d/releases/tag/v1.6.2.post1-r2) ：`causal_conv1d-1.6.2.post1+cu.13.0.torch.2.12-cp313-cp313-manylinux_2_24_x86_64.manylinux_2_28_x86_64.whl`，SHA256 `c1c555dde821b7aa5be4b8a766093cbcda6d54e088986803d8da83d008606421`；其构建 Torch2.12.1、metadata 2.12.*，不能仅靠版本名证明 ABI；本次2.12.0 CPU导入、PRO6000真实内核与动作通过才是运行证据。
- portable 不需要编译 FA2/causal，仍保留原生 SM120 CuTeDSL FP8 paged prefill 和主模型 decode，使用官方替代 attention/conv 路径。源码与 Docker 构建不等于现成 OCI；优先查 GitHub Releases、Astral GPU index、可审计社区构建，核对精确 Python/Torch/CUDA/SM、SHA、原生导入和 GPU smoke，不盲信包名或下载量。

此轮 wheels 热P50下降7.92%、P95下降10.55%，首轮下降15.30%；同一型号不同物理卡、仅单轮，且动作 token 数233/230、无长思考、无真实公网传输，不能推为统计因果结论或游戏长期速度。新部署显式优先 `--profile sash-wheels`；保留原 bare selector portable 避免改变既有App身份/URL，portable 为最快CPU构建及可靠回退。全部独立测试App已 stopped、所有测试容器释放；两次各一张GPU。不要因一次对比重新启动额外GPU或替换生产环境。

## 增量编译与可复用构建（2026-12-29）

原则：**只重建发生变化的层或原生扩展，不要因为一次业务修改重新编译整个引擎。** 保留已经验收的完整配方、锁文件、上游源码 commit、wheel SHA256 和运行时指纹；升级时创建新版本，旧版本继续作为回退。

```text
固定 OS / Python / CUDA / Torch 基础层
  ├─ 独立预编译扩展 A（FA2）
  ├─ 独立预编译扩展 B（causal-conv1d）
  └─ 引擎依赖及原生导入预检
      → 发布不可变 Image ID / 版本化名称
      → 挂载本次业务源码、配置和独立权重 Volume
      → GPU 首次 JIT / 调优（独立兼容缓存）
```

- **构建层**：将稳定、耗时的系统/框架依赖前置；每个大扩展尽量独立安装和验证。Modal 按层缓存，前层变化可能使后续层失效；若需要真正独立重建 A/B，分别构建并保存可验证的 wheel，再在最终 Image 中组合，而不是误认为线性镜像层是相互独立的。业务代码、prompt、模型参数变化不应触发依赖重编译；只有确需构建时读取的源码才提前复制。
- **原生扩展**：先搜索匹配的上游 release/wheel；没有兼容件才在 CPU builder 按目标 SM 交叉编译必要的扩展。使用稳定源码/编译器、Python ABI、Torch/CUDA、SM、C++ ABI、编译标志和依赖哈希构成缓存键，保存 wheel、manifest、构建日志和 SHA256；允许按扩展并行构建，但同一键只允许一个写入者，失败/半成品不可发布。CPU 验证不代替 GPU 原生 smoke。ccache/sccache 等是可评估的源码构建加速手段，尚未在本次对比验证。
- **运行时缓存**：将 Triton/Inductor/FlashInfer 等实际支持的 JIT、调优缓存与 Image 构建缓存区分开；按实际 GPU SM、驱动/工具链、引擎版本、模型指纹和影响编译的 shape/精度隔离。预热完成后再提交持久缓存和校验清单；新容器回读并验证命中，失效时只重建受影响项。不得跨未经验证的 GPU 架构或复用不完整缓存；GPU Snapshot 是另一层优化，不等于增量编译。
- **测量**：分别报告新增构建层、首次完整构建、重复构建缓存命中、GPU 初始化和热推理；记录未命中原因。Lumine2 本轮验证了复用基础层后的 portable 依赖层 9.89s 与 wheels 新增层合计 61.22s；源码路径 18m22s 时主动停止，非完整构建耗时。wheels 热态 P50 66.8585ms、portable 72.6065ms。不能把这些结果当作同条件全量冷构建或 ccache 增量编译提速的证据。
- **保留已验收配置**：Lumine2 新部署优先显式 `sash-wheels`；保留 `sash-portable` 和 `sash-source` 供回退/研究，保留原 bare selector 及既有 App 身份。此策略不自动切换生产或申请新的 GPU。
