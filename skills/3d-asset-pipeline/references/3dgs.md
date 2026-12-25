# 3D 高斯（3DGS）资产的渲染与转换

适用于 `.ply`（binary_little_endian，属性 `x y z nx ny nz f_dc_* f_rest_* opacity scale_* rot_*`，`scale` 需 `exp`、`opacity` 需 `sigmoid`、颜色 `0.5 + SH_C0·f_dc`、SH_C0 = 0.28209479177387814）。FLiTo、Sprint3D 等图生 3D 输出的 `.ply` 即此格式。

## 1. 渲染器选择

| 场景 | 选择 | 依据（16 核 CPU、40–88 万高斯实测） |
|---|---|---|
| 需要看 3DGS 本身（出图/预览/后续训练） | **3dgs-warp-scratch**（`guoriyue/3dgs-warp-scratch`，Warp，AGPL-3.0） | 完整 EWA 投影 + tile 光栅 + SH；CPU 中位 2.4 s/帧 @256²（10–88 万高斯）；`DEVICE="cuda"` 可跑 GPU；带可微 `train.py` |
| 只需要快速多视角预览图 | cortiq `sculpt --render`（预编译 Rust 引擎，研究许可） | 一次加载出 4 视角；首帧 kernel JIT 约 2–4 s，之后单帧 <1 s（GPU） |
| 参考实现/对照 | 自写 NumPy EWA（约 15 s/帧） | 太慢，只用于核对投影公式 |
| 不推荐 | thomasantony/splat（Rust，0.5–1 s/帧但输出近黑，需重构）；frtkng/mini-3dgs（各向同性，13 s/帧）；gsplat-cpu-c99（单核 C，仅 2400 高斯 demo）；OpenSplat（训练框架，CPU 慢 ~100×） | 均实测或读代码确认 |

3DGS 不能套用三角网格 CPU 光栅（`CPURaster`、meshoptimizer 那条线）：高斯的投影结果是 2D 椭圆并做 α 混合，每像素要循环上千个高斯（65 万高斯的模型像素平均贡献 1474 个，最大 3 万），所以 CPU 上比 5 万面 GLB 的 9–11 ms 慢 2 个数量级；要交互得上 GPU 或降到 1–5 万高斯。

## 2. 相机与读图约定（踩过的坑）

- FLiTo `.ply` 在 [-1, 1]³ 单位盒内，**+z 朝向相机**。用 OpenCV 相机（x 右、y 下、z 前）：从 `(0,0,3)` 看向原点，`f = (W/2)/tan(fov/2)`，fov≈40°。3dgs-warp-scratch 的 `render_gaussians` 需要 COLMAP 式 row-vector 矩阵：`w2c` 转置后 `[3,:3] = -eye`，`proj = projection_matrix(fovx, fovy, 0.01, 100).T`，`full_proj = w2c @ proj`。
- 用 warp-scratch 时传 `antialiasing=True, clamped=False`，否则图像偏暗/过曝。
- SH 给 warp-scratch 时要 reshape 成 `[N,16,3]`（前 3 列为 f_dc），只给 `[N,15,3]` 会偏色。
- `rotation` 的 4 个分量是 `(w,x,y,z)`（即 ply 里的 `rot_0..3` 按 wxyz 排）。`opacity` 字段偶有 `inf`（sigmoid 直接变 1.0），读入时用 `np.nan_to_num` 或 clip 防 NaN。

## 3. 3DGS → GLB 的两条路线

先明确要哪种 GLB：

1. **仍由 3DGS 渲染器看（KHR_gaussian_splatting 扩展的 GLB）**：只是换容器，高斯一个不丢，不获得任何「网格 GLB」的兼容性。
   - `gotoeasy/gsbox`（Go 单文件 CLI，GPL-3.0，198 star）：`gsbox ply2glb -i in.ply -o out.glb`（`-of spz` 出 SPZ 压缩版）；**它也支持 `ply2splat / ply2spz / ply2sog` 压缩**，还在 `info` / `cut` / `autocut` 里提供 LOD 生成与合并。
   - `spz-ecosystem/spz2glb`（18 star）：仅 SPZ→GLB 无损封装。
   - 前提：查看器要认 `KHR_gaussian_splatting`（Three.js 现代分支、SuperSplat、gsbox 自家 viewer 等），GLB 体积不降反略增。
2. **网格/带贴图的 GLB（任何 glTF 查看器/引擎都能开）**：这是真正的「3DGS → mesh」重建，必须选**按表面重建的方法**，而不是把透明大椭圆当成面。

### 2.1 网格重建路线（按效果排序，来自 GitHub 调研）

| 方法 | 仓库（star） | 原理 | 适用/注意 |
|---|---|---|---|
| **Apple 官方 LiTo 路线** | FLiTo 自带 `fastapi_flito_demo.py` 的 *SDF mesh* 与 *PBR mesh*（`lito_new_ft_voxel.ckpt`、`--enable_pbr_mesh` 走 TRELLIS.2-4B） | 从 LiTo latent tokens 解码体素占用→Marching Cubes/网格 | **目前对 FLiTo 输出效果最好、最省事**；PBR 网格仍标 WIP（复杂几何有 triangle soup），需 `setup_pbr_mesh`（约 2 分钟编译） |
| **Marching Cubes 体素 | `eugene-kamenev/ply2glb`（8 star，MIT，单文件 Python，`ply2glb.py`） | 按高斯密度场体素化（512³/1024³）→ marching cubes → 可选 cumesh 重网格/简化 → 贴图烘焙 2048² | 简单、无需训练；**对 AI 生成的「悬浮高斯」需要调 `--threshold`**，厚壳风险；有 CUDA 版可上 GPU |
| **SuGaR** | `Anttwo/SuGaR`（3613 star） | 把高斯对齐到表面后提取网格，CVPR 2024 | **需要重新训练/优化**，不能直接吃现成 `.ply`；对产品级 3DGS 网格效果公认好 |
| **GS2Mesh** | `yanivw12/gs2mesh`（378 star） | 用立体匹配深度约束表面，ECCV 2024 | 需原始多视角；无更新维护 |
| **MILo** | `Anttwo/MILo`（557 star，SIGGRAPH Asia 2025） | Mesh-in-the-loop，训练时直接产出网格 | 新 SOTA 方向，但同样要重新训练，不是转换器 |
| **DN-Splatter / PGSR / 2DGS** | `maturk/dn-splatter`（864）、`zju3dv/PGSR`（1151） | 深度/法线先验的 3DGS | 用于从多视角训练出可直接提网格的高斯；不适用于单图生成的 ply |
| 通用 3DGS 工具 | `harry7557558/spirula-studio`（3065 star，GPL-3.0） | 跨 vendor 3DGS 训练+mesh（Vulkan/CUDA） | 重型工具，非脚本转换 |

**实操建议**：单图 FLiTo 输出优先用 FLiTo 自带的 SDF/PBR mesh；要纯脚本批量化用 `ply2glb.py --resolution 512 --threshold 0.1 --texture_size 2048 --decimation_target 100000`，先出 1 个物件和 cortiq 4 视角肉眼对比，再批量；期望「像专业建模」的网格再上 SuGaR/MILo，但要重新训练。

### 验收

- 网格 GLB 按 `generation.md` 检查：可解析、面数、UV、材质、贴图尺寸，并渲染多视角看缺面/纹理错位。
- 分类/评价时同时保留原 `.ply` 与 SHA-256；GLB 是派生资产。
- 登记每步耗时：`ply2glb` 512³ 在 40–80 万高斯 CPU 上约分钟级；SuGaR/MILo 需 GPU 训练。

## 4. § 开源参考补充

- `guoriyue/3dgs-warp-scratch`（295★，AGPL-3.0，Warp CPU/GPU，可微训练）：本 skill 选定的通用 3DGS 渲染器。
- `apple/FLiTo` + `ml-flito`（ICLR 2027，研究许可）：一步图生 3DGS，体积 4.1 GB，H100/B200 0.2 s。
- `gotoeasy/gsbox`（198★，GPL-3.0）：3DGS 格式转换/压缩/LOD CLI。
- `eugene-kamenev/ply2glb`（MIT）、`spz-ecosystem/spz2glb`、`Anttwo/SuGaR`、`Anttwo/MILo`、`yanivw12/gs2mesh`。

## 5. 预编译 wheel（优先于源码编译）

FLiTo / TRELLIS.2 / ply2glb 的 CUDA 分支需要 `nvdiffrast`、`cumesh`、`flex_gemm`、`o_voxel`（都不在 PyPI）。**先找预编译 wheel，不要默认自己编译**：

| 来源 | 覆盖 | 适配 |
|---|---|---|
| `visualbruno/ComfyUI-Trellis2` → `wheels/Linux/Torch291/`（还有 Torch270、Torch2110） | cumesh、nvdiffrast、flex_gemm、o_voxel（+ nvdiffrec_render） | cp312 + torch 2.9.1，Linux x86_64；与 ml-flito 的 pytorch 2.9.1 一致 |
| `PRITHIVSAKTHIUR/prebuild-wheels-cp312` → `RTX_PRO_6000_Prebuild_Wheels/` | 同上 5 个 | cp312 + torch 2.11 + CUDA 13.0，RTX PRO 6000 |
| `V-Sekai-archive/pixal3d-cuda-wheels` | 同 5 个 | sm_86 / sm_89 / sm_120，GitHub Actions 构建，用 `cuobjdump --list-elf` 验证 SASS |
| `microsoft/TRELLIS.2` `o-voxel/`、`JeffreyXiang/CuMesh`、`FlexGEMM`、`NVlabs/nvdiffrast` | 源码 | 兜底：自编译（nvcc，多架构时每包数分钟；实测 nvdiffrast 7.6 分钟，cumesh >12 分钟） |

- 用法：`pip install <raw-wheels-url>` 或下载 `.whl` 放进 Modal Image。
- **选 wheel 前必须核对三元组：Python ABI（cp312 等）+ 对应 torch 版本 + GPU 计算能力（SASS 架构）。** 用 `cuobjdump --list-elf <so>` 看实际 SASS；`strings | grep sm_` 不可靠（nvdiffrast 会打印很多架构名，但只有发行版的那一个）。
- **实测矩阵（2026-12-25，ply2glb CUDA 贴图导出，69 万高斯，512³ + 2K 贴图 + 降面到 10 万面）**：

| GPU | 计算能力 | wheel 组 | torch | 结果 |
|---|---|---|---|---|
| L40S | 8.9 | Torch270 | 2.7.0+cu126 | cumesh/nvdiffrast/flex_gemm OK，o_voxel 缺 `c10::SymBool::guard_or_false`（torch≥2.9 才有）→ 未跑通 |
| L40S | 8.9 | Torch270 | 2.9.1+cu126 | o_voxel OK 但 nvdiffrast 缺 `c10::cuda::SetDevice` → 未跑通（Torch270 nvdiffrast 按 torch 2.7 编的） |
| B200 | 10.0 | Torch291 | 2.9.1+cu126 | 4 个包 import OK，但运行时 `no kernel image`（Torch291 轮子是 sm_120，B200 是 sm_100；且 cu126 的 torch 自身也不支持 sm_120） |
| RTX-PRO-6000 | 12.0 | Torch291 | 2.9.1+**cu128** | **4 个包 OK，整条 CUDA 转换成功，41.8 s，产出 9.9 万面 / 2K UV 贴图 / 10.9 MB GLB** |

- 要点：**sm_120 的 wheel（Torch291）只能跑在 sm_120 显卡（RTX-PRO-6000）；B200 是 sm_100，sm_120 轮子不能覆盖**。同一大版本架构内（cumesh 的 sm_86 在 sm_120 上）靠 PTX forward-compatible 能跑。torch 必须选支持目标卡计算能力的发行版（sm_120 要 cu128，cu126 不行）。
- 可以为了预编译 wheel 而调整 Python/torch/CUDA 版本与 GPU 型号，这比从源码编译（本次自编译 nvdiffrast 7.6 分钟、cumesh >12 分钟仍无结果）划算得多。
- **速度对比**：CUDA 路径 41.8 s 并不比 CPU 容器（31–44 s）快——splatting 那 12 s 仍是单线程 numba 跑在 CPU 上，CUDA 只加速 `to_glb` 后半段；价值在于带 UV 贴图、可降面、文件小 5 倍（10.9 MB vs 54.9 MB 顶点色）。按 Modal 价，RTX-PRO-6000 $3.39/h ≈ $0.040/模型，CPU 4 核容器 ≈ $0.004/模型，**纯成本还是 CPU 容器便宜 10 倍**；要省钱优化 splatting 多线程而不是换 GPU。
- 许可：CuMesh、FlexGEMM、TRELLIS 为 MIT；nvdiffrast 为 NVIDIA 源码许可（非商用）；Apple 的权重仍是研究许可。
