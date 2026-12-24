# 不可变编译缓存：实现与审查契约

## 何时采用

若日志证明 TorchInductor/Triton/JIT 或 autotune 是真实瓶颈，先用短任务判定 eager 是否更快，再考察跨容器复用。不要把模型权重、文件缓存、进程内 graph、Kernel 二进制、autotune 参数和 CUDA Graph 混称为一种缓存。

## 实现形态

```text
stable namespace / manifest
 └─ immutable <sha256>.tar
    ├─ torchinductor/
    ├─ triton/
    └─ cuda/
       ↓ validate + extract
private /tmp/<namespace>/
       ↓ launch exact model process
successful output + receipt
       ↓ pack only accepted cache subtrees and publish once
Volume commit
```

- 使用同一绝对私有本地路径，编译工件可能含绝对路径；局部缓存身份中应包含路径规范与格式版本。
- 身份按 **实际** 探针生成：GPU 名称、计算能力、驱动、CPU ABI/flags、架构、镜像 digest、Python、框架/CUDA/Triton/编译器和库版本、模型权重及源码校验、精度、编译选项/shape/并行策略。不能只按 GPU 名或用户请求的设备。完全相同 GPU SKU 仍可能报告不同显存、驱动或 CPU；未知身份安全 miss。
- 安全归档：已批准的相对路径白名单，限制字节/文件数量、拒绝 symlink/hardlink、绝对路径、路径穿越、重复成员、未知条目。解包前验证整包 SHA、大小、manifest 版本/身份，解包完成原子提升，失败清理局部目录。仅从可信的自己生成的工件执行二进制。
- 发布顺序：成功完成真实业务和校验 → 完整归档（无打开写句柄）→ SHA/长度 → 不覆盖同 key/digest 的历史 seed → manifest last → commit。多个写者采用独立内容地址，不使用远端目录作为互斥锁。已有完整种子不重复发布；缓存不影响正确的业务凭证。
- 不要将 Inductor 下所有用户目录、host 日志与环境变量一起打包。专门隔离编译输出，不含凭据、权重、视频、用户输入、KV 状态或其他临时文件。
- 恢复后新 shape 若仍编译，报告真实 miss。只接受具备相同形状与版本的对照，持久工件不是完整 GPU Snapshot；内存初始化和 CUDA Graph 重建可能仍发生。

## 典型客户端实践

对于 LightX2V/RelayVSR：在实际 GPU 容器探针生成身份，然后只在实验或用户选择的 cached 模式导出环境变量，再由实际 CLI 消费。固定 `warmup=false`，`use_compile=true` 让真实请求触发 JIT；eager 比较设置两者为 false。实际引擎启动脚本可能重写环境变量，必须检查 subprocess 最终生效的值。监控编译日志、archive SHA/size 和输出。用户没有授权改变质量时，不混入低精度、skip steps、替换权重等处理。

对于 vLLM/SGLang/ComfyUI，优先检查其原生缓存配置和模型生命周期；等价的变量名称不保证引擎使用了该目录。CUDA Snapshot 与 Volume 直接挂载缓存可能发生恢复时目录映射不一致，优先验证受控独立容器。不要默认引入新持久服务。

## 验收和回退

- 同一固定输入、相同配置和 seed，比较无缓存/eager/编译构建/恢复。在支持的框架启用实际 compile logs 或 profiler，确认编译事件变化。探针、SHA、打包、恢复时间单列，不把全部差值归因于编译。
- 若 restore hit 且同 shape 仍有 Triton/Inductor 缺失、CUDA Graph capture 或模型加载开销，定位失败阶段后再决定是否进一步优化。
- 缓存损坏、身份不同、磁盘限额、worker 失败均不中断可正常运行的 baseline；不重复提交一个不确定的 GPU job。质量下降或性能不稳定则保留原默认。
- 保留授权有限的指标、证据和资源释放记录。生产缓存发布需用户授权和独立验证，测试临时卷可在原件/manifest 完整回读后清理。
