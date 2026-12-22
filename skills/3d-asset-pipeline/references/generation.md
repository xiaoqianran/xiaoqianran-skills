# 图生 3D 与稳定性

## 1. 生成和交付

- 先读取当前 [Sprint3D 仓库](https://github.com/xiaoqianran/modal-sprint3d) 的实际入口、锁文件、默认 GPU 和既有回执。不要直接用论文的 H200 数据替代 L40S 或 PRO6000。
- 固定输入、seed、模型质量档、硬件、运行时、输出规格。优先 Student 等已有实测配置；需要较高质量时单独评估 Teacher，不把不同质量的差值算作优化。
- 对每件记录 pipeline、模型加载、首次调优、GLB 导出、Volume commit、下载、校验耗时。重叠阶段不能直接相加。
- 原件先写入隔离存储，关闭文件，生成 manifest（路径、大小、SHA-256），提交后独立回读。结束推理 App 并核实所属 GPU 容器已释放，再在 CPU 下载。下载、压缩、画廊不使用推理 GPU。
- GLB 检查：文件头和 chunk、accessor 索引范围、顶点法线、UV、三角面、实际 PBR 材质及嵌入贴图尺寸。4K PBR 档例的基础色、金属度/粗糙度贴图均应为 4096×4096。工具校验后还要渲染观察。

## 2. OOM 与性能优化

1. 先定位失败阶段。Torch allocated 是活跃张量、reserved 是其缓存分配器管理的内存；整卡 free 来自 `torch.cuda.mem_get_info()`。原生 CUDA 分配不一定经过 Torch；`total-free-reserved` 只是外部分配近似值，不能证明属于某个库。
2. 如果 CuMesh 的原生临时工作区 OOM，检查原生几何阶段是否与纹理 GPU 阶段并行竞争、是否跨请求保留缓存。优先复用已有安全调度：先完成 GPU 几何，再重叠 UV 与纹理；在明确安全边界释放未使用的 Torch 缓存并记录前后 free。不要在活跃 stream 上任意插入同步。GPU profile 独立验收。
3. 每次只启用一项候选（请求准备、allocator retain、atlas、texture pack、stream overlap）。`empty_cache` 不释放活跃张量，不是万能 OOM 修复。遇到 OOM 保留日志、释放实验资源，不掩盖或盲目重跑。
4. 对 4K 纹理可先在 GPU 将 float32 转成 uint8，再复制到 CPU；独立验证 clamp、NaN/Inf、舍入、逐像素一致性。384→96 MiB 是传输量变化，不是整条管线提速四倍。
5. 检查 CUDA stream 生命周期。PyTorch 2.7.1 cuBLAS workspace 按 handle/stream 缓存；设备 stream 池轮转可能增长后稳定。不每个请求重复建 UV stream；专用流需保持输入/输出同步，且不能与并发请求交叉使用。先测纯算子，再测真实管线；保留不通过的路径为 opt-in。
6. 首次新形状慢：记录 FlexGEMM/Triton miss、实际调优时间及热复拍。缓存指纹包括硬件、依赖、wheel、代码、配置；不同架构不能复用旧可执行缓存。Snapshot 记录 capture 与 restore 区别，不只看 load_s。

## 3. 验收门

- 数值与质量：同容器同模型、同形状、同 seed 先 A/A，再 A/B/A。核对 HR tokens、阶段与 decoder hashes；如原始 A/A 不稳定，先查首次差异，不降低验收门，也不把早期差异归因于后段优化。
- 性能：审计与正常推理分开；固定图重复与不同形状分别报告。至少记录实际样本、分段 p50 和最大值；小样本不虚报稳定 p95。
- 持续运行：单容器单输入，在发布前做 40–48 次混合图形请求，记录真实 free、Torch allocated/reserved 与同步后显存基线；该次数针对 32-stream 池现象，不代表无限运行保证。仍增长则定位，先不发布。
- 变更原生扩展时，单独验证 ABI、异常清理、wheel 哈希和真实 GLB；不凭源码修复声明已验收。最终报告实际已通过与未通过，付费实验结束按 modal-runtime 验证释放。

参考：[PyTorch CUDA 内存](https://docs.pytorch.org/docs/stable/torch_cuda_memory.html)、[empty_cache](https://docs.pytorch.org/docs/stable/generated/torch.cuda.memory.empty_cache.html)、[PyTorch 2.7.1 workspace](https://github.com/pytorch/pytorch/blob/v2.7.1/aten/src/ATen/cuda/CublasHandlePool.cpp)。
