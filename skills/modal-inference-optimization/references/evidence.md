# 证据与上游参考

以下是历史特定 workload 的实测及参考方案，并非对其他模型、卡型、版本、尺寸或成本的保证。实际实施时重新查原项目与当前版本。

## 既有项目

- `modal-sprint3d/docs/MODAL.md`（2026-11-28）：RTX PRO 6000 三个独立容器，同两张样图。空缓存 81.12/25.14 s；仅 Triton 62.81/26.01 s；Triton + CUDA + FlexGEMM 26.42/9.43 s。压缩归档 38,076,599 B，恢复约 1.20 s，保存含 commit 2.49 s。GLB 结构和 SHA 检查通过，但最终网格面数有差异，非视觉/逐位一致结论。参考 `modal_app.py` 的 immutable kernel seed / restore、`modal_wheels.py` 的 `kernel_cache_key`。
- `modal-forge/005-jpezzulli-sglang-rtxpro6000`（2026-11-04）：实际 TileLang 编译事件 3 → 0，8K 预热 TTFT 7.174 → 0.826 s，35.70 MB 缓存恢复 1.748 s。API ready 252.08 → 273.78 s，因权重读取较慢未证明端到端启动速度提升。参考 `benchmarks/qwen_compiler_cache.py` 与 `docs/inference/QWEN_OPTIMIZATION_JIT_C4_PLE_FINAL_20261104.md`。
- `modal-vllm-sglang/docs/pika-snapshot-benchmark.md`：同业务 GPU Snapshot + warmup 之后再次冷启动 SDK 109.153 s，对照 off+warmup 238.047 s；后续试验的部分快照仅 1/2 命中。不能称快照永久有效。
- `modal-comfyui-caru-ini/docs/runtime-optimization.md`：小规模 H3 warmup graph 与 staged readiness、输入输出凭证、交付线程重叠。HTTP loopback benchmark 6.0493 → 1.7321 s，非 GPU 性能数据。
- `modal-benchmark/benchmarks/004-volume-v1-v2/README.md`：三文件一次 commit 两轮中位数 V1 7.108 s / V2 5.222 s；另一个容器回读 SHA。不能由此推断大模型权重 I/O 全部提速。

## RelayVSR 本轮案例

输入是无音轨固定 1280×720、16 帧、16 FPS、1 s 的 CFR MP4，输出 ×2 2560×1440。原始固定预热两尺寸各 106 帧，总 212 帧，另有模型加载/真实输入编译/编码等开销。

| 组 | 运行时执行 | 真实 pipeline | SDK 提交到结果 | 结果 |
|---|---:|---:|---:|---|
| A 历史，默认编译+预热 | 103.57 s | 17.87 s | 119.68 s | 输出有效 |
| B eager 无预热 | 31.82 s | 6.74 s | 48.49 s | 原件 MP4 SHA 与历史 A 相同 |
| C 冷编译无预热 | 52.69 s | 未保留（日志截断） | 69.68 s | 原件 SHA 与 A/B 相同；26,204,160 B、852 文件的 immutable seed，实测 3 次 FX cache miss |
| D 首次跨容器，身份不同 | 53.58 s | 未保留（日志截断） | 68.59 s | 正确拒绝跨身份恢复，生成第二份独立 seed，原件 SHA 相同 |
| D2 新容器匹配 C | 61.32 s | 6.318 s | 78.58 s | 恢复 26.204 MB 缓存 3.066 s；4 个真实 FX Graph cache hit，原件 SHA 与 A/B/C/D 完全一致 |

B/C 使用 L40S，A 是此前非同期参考，B 的首次不可变镜像导入/构建约 699.7 s 单列，非推理。D 与 C 的完整兼容身份差异只有实际报告的 GPU 总显存（46,068 MiB vs 49,140 MiB），严格命名空间正确 miss；有界 D2 与 C 匹配，日志实际显示 4 个 FX graph hit（包含 C 三个同名 miss key），无重复发布。同一输出原件逐字节一致。C→D2 真实编译复用成功，却未证明端到端提速：运行时 52.69→61.32 s（+16.4%）。历史 A 与 B 非同期参考，短片 eager 103.57→31.82 s（约 3.25 倍，降低 69.3%），不应据此改其他输入、GPU 或模型默认。保持缓存 opt-in，不放宽硬件门禁；缓存文件数与大小不代表所有 kernel 均可复用。长视频/连续模型驻留仍需另行验证。四组输出与历史 A 的 16 帧解码 SHA 序列完全一致（D2/A PSNR=inf，SSIM=1.0）；该夹具不证明所有真实视频画质。5 个测试 App 均 stopped，所属与账户容器为空，临时卷完整导出（87 个文件，57,384,206 B）后删除，旧权重保留；实际账单未取得。

## 官方技术参考

- [PyTorch Compile Time Caching Configuration](https://docs.pytorch.org/tutorials/recipes/torch_compile_caching_configuration_tutorial.html)
- [PyTorch Compile Time Caching](https://docs.pytorch.org/tutorials/recipes/torch_compile_caching_tutorial.html)
- [Modal FLUX 示例](https://github.com/modal-labs/modal-examples/blob/main/06_gpu_and_ml/stable_diffusion/flux.py) 与 [缓存+快照实践](https://modal.com/blog/flux-3x-faster)
- [Modal Memory Snapshots](https://modal.com/docs/guide/memory-snapshots) 与 [SGLang Snapshot 示例](https://modal.com/docs/examples/sglang_snapshot)
- [OpenBMB precompile.py](https://github.com/OpenBMB/MiniCPM-o-Demo/blob/main/precompile.py)
- [LightX2V Warmup and Compile](https://light-ai.top/LightX2V-BLOG/posts/Warmup-and-Compile/) 与 [RelayVSR 固定版本实现](https://github.com/ModelTC/LightX2V/blob/a013679eae617b47e5db207b253d8f018297e172/lightx2v/models/runners/relayvsr/relayvsr_runner.py)
- [Modal 示例中的 Volume 与快照 restore 目录冲突](https://github.com/modal-labs/modal-examples/issues/1558)：报告者的具体复现，并非所有使用 Volume 的快照都会失败。
