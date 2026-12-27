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
