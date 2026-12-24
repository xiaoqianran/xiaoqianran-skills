---
name: modal-inference-optimization
description: 优化 Modal 上模型推理的冷启动、JIT/torch.compile、Triton/CUDA 编译缓存、固定预热、动态形状及批量模型复用。适用于 LightX2V/RelayVSR、vLLM-Omni、SGLang、ComfyUI、DiffSynth、PyTorch 扩散及其他推理工作负载的同卡对照、持久编译缓存、性能质量验收。平台、账单、部署和资源释放使用 modal-runtime，SM75 专项使用 t4-optimization。不因阅读本 Skill 自动启动 GPU。
---

# Modal Inference Optimization

目标是降低同等质量的实际请求延迟和资源成本，而不是仅降低一个日志阶段、缓存文件数或代码行数。

## 1. 定位真实关键路径

- 读指定项目源码、锁文件、镜像和历史验收。检查实际输入、模型修订、精度、GPU、驱动、框架版本、容器身份；已有权重先验证复用，不盲目复制或下载。
- 分开记录 Image build/pull、排队、加载、JIT/编译、固定 warmup 的真实工作、首业务、热态推理、编码/保存、commit、传输及资源秒数。不要将嵌套 span 相加。实验记录未经计费 API 验证时不得写成实际账单。
- 阅读精确引擎版本的源码，确认是否每次请求启动 CLI、warmup 实际计算多少帧/Token、是否存在缓存或常驻服务。编译、模型初始化、GPU 进入、CUDA Graph capture、推理不是同一件事。
- 先确认 CPU 可执行验证、输入产物哈希、用户授权。GPU 由 `modal-runtime` 管理；无明确授权不运行付费实验。

## 2. 最小可证伪四臂

固定真实输入 SHA、模型/权重、精度、输出规格/编码参数、GPU 类型、框架与代码版本。短/长 workload 分开，不为验证而改变生产默认。

| 组 | 编译 | 显式固定预热 | 缓存 |
|---|---|---|---|
| A | 原始 | 原始 | 原始行为 |
| B | 关闭（真实 eager） | 关闭 | 无 |
| C | 开启 | 关闭 | 私有空目录；真实输入触发，成功后发布 |
| D | 开启 | 关闭 | 新容器从 C 可验证的不可变工件恢复 |

- 先做最小真实输入；短任务可能是 B 最快，长批次可能 C/D 更有优势。历史 A 必须标注非同期，不算严格同宿主 A/B。
- C 与 D 必须独立进程/容器且身份兼容；观察编译日志、真实 FX 命中/未命中、还原时间、文件数量/哈希与输出。仅看到 cache restored 不是证明没有任何重新编译；存在缓存不代表命中。
- 质量比较至少验证输出格式、尺寸、帧数、时序和原件 SHA，视觉比较使用控制源或解码像素；比较与 baseline 的 PSNR/SSIM 只能解释差异，不能证明更高画质。VFR 不支持时明确拒绝，不能用平均 FPS 冒充帧时序保持。
- 如果 D 由于硬件/ABI/shape 身份不同错过，不放宽门禁来制造命中率。只允许授权、有界复测；报告分层失败/未知。无稳定收益保留候选为 opt-in，不自动改默认。

## 3. 编译缓存的最小方案

优先复用项目已有的安全缓存实现；详见 [编译缓存契约](references/compiler-cache.md)。不要引入 Redis、全新调度器或通用任意 Pipeline API 只为持久化几类编译产物。

1. 运行时使用固定绝对、容器私有的本地缓存目录；设置版本验证过的 `TORCHINDUCTOR_CACHE_DIR`、`TORCHINDUCTOR_FX_GRAPH_CACHE=1`、`TRITON_CACHE_DIR`、`CUDA_CACHE_PATH`（视后端而定）。
2. 命名空间覆盖真实设备/ABI、固定镜像 digest、Python/PyTorch/Triton/CUDA/编译器、上游代码、模型权重身份、compile config、输入 shape/布局和并行方案。先保守隔离，再用严格实测证据收敛维度。不要跨 GPU 盲目复用二进制。
3. 只在成功、校验后的工作结束时，选择已知编译产物、打包、SHA-256、原子发布 manifest 并 commit；另一个容器完整读回证明可复用。禁止缓存用户输入、输出、密钥、临时下载、跨任务 KV 状态。
4. 只读已发布归档；先校验身份/长度/哈希，安全解包到私有临时目录，完整验证后才启用；缺失、过期或损坏回退到正常推理。编译器不要直接往云端共享小文件目录写；禁止竞争覆盖。不要每个请求重复发布已命中的缓存。
5. 可使用 Torch 的官方磁盘缓存或 `torch.compiler.save_cache_artifacts/load_cache_artifacts`，先检查安装版本/API 和实测收益。区分 native AOT wheel、JIT kernel、FX graph、autotune、CUDA Graph、进程状态与 Modal Snapshot。

## 4. 决策顺序

- 优先减掉无关的固定预热；eager 与 compile 分别测真实请求。保留质量、模型权重和精度。
- 再持久化实际可序列化编译缓存，验证 fresh-container 复用。
- 批量任务考虑一个串行常驻引擎复用模型/图；独立任务状态重置，保留幂等提交/回执/交付。适当短 idle，处理结束释放 GPU，不为监控保活。
- GPU Snapshot 只适合可以在捕获前加载、真正预热且安全恢复的常驻引擎。不是每次 CLI 启动的万能解法；不同捕获/容器 ID、平台 restore 日志与真实响应需共同验收。
- 如果主要瓶颈是 Image build，将公共基础层与硬件相关 native wheel 层分离，镜像 digest 和 wheel SHA 固定；不要将一次性的重建时间混入热推理。若改 digest 导致首轮 cache miss，明确记录该一次性成本。
- 对照 [实测证据与上游参考](references/evidence.md)。只保存可迁移的因果证据，拒绝以别的模型或不同 GPU 的倍率承诺当前模型提速。

## 5. 完成门槛

记录每臂固定输入与版本、实际设备/driver/CPU ABI、App/container/调用 ID、耗时分解、资源峰值、缓存身份与命中、帧/像素和 SHA 结果、局部失败、实际账单是否可得。成功/失败均使用 `modal-runtime` 核验 owned App stopped、owned containers empty、临时卷导出验证及删除。提交仅包含经验证的代码、测试及公开可分享证据；不包含私密路径、账号、token、模型权重和用户素材。
