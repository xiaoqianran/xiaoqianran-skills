# 自有实验记录

以下均是 2026-12-22 在授权环境完成的实验，不是其他硬件、版本或生产吞吐保证。公开仓库 [modal-sprint3d](https://github.com/xiaoqianran/modal-sprint3d) 当时基于 `795fb69`；优化候选与预览实验在独立工作区，未直接推送或部署推理生产。

## 1. L40S 生成（Torch 2.7.1+cu128）

| 实验 | 结果 | 边界 |
|---|---|---|
| 四张 4K 纹理转换，9次交替 | CPU 176.22ms → 逐图 GPU 22.09ms；384→96MiB | 字节一致；局部转换，不代表整链8倍 |
| 同图首张/复拍 | 18.75/10.45s，FlexGEMM 18→0 misses | 5.15s 是首次调优记录，不解释全部差额 |
| 关闭跨请求缓存 | 仍在 CuMesh 原生分配阶段 OOM | 不是纹理转换本身失败 |
| L40S 安全调度与原生边界回收 | 5审计+7正常请求；12个合法4K PBR GLB，0 OOM | 剩余1请求因软预算未执行 |
| UV 流复用独立40次试验 | 新流32槽占用1024MiB→固定流32MiB，结果一致 | 有界池填满现象，不等于无限泄漏 |
| UV复用实际完整管线 | 5正常请求成功；热中位10.24s，Torch live固定19018.8MiB | 跨容器严审最早在UV前HR上采样不一致；UV复用仍为可选。非Torch近似值每请求约+30MiB，来源待查 |
| 10张不同公开参考图批量 | 10/10成功；L40S生成5.02–16.52s，中位7.50s；函数125.48s含模型加载30.60s、提交0.80s | Student，百万面目标，双4K PBR；不与Teacher直接比较 |
| CPU独立下载 | 557.65MiB，下载及校验168.39s | 先停止GPU，再CPU取件；全部SHA/UV/PBR检查通过 |

批量结果中部分模型面数低于百万；有门板缺失、椅子多余底片等外观问题。结构检查通过不代表复原完美。

## 2. CNB CPU 远程预览

| 方案 | 实测 |
|---|---|
| 原 Chromium 软件 WebGL + HTTP | 固定椅子拖动轨迹约2.24FPS，服务端帧 p50 389ms |
| 约19万面、WebSocket JPEG | 同轨迹外网7.95FPS，p50 108ms；HTTP回退7.03FPS |
| 独立 CPU 光栅极速模式 | 640×420、约5万面、1K颜色贴图、简化光照；椅子与咖啡车局部渲染含JPEG约9.2/11.3ms |
| 最终外网极速模式 | 椅子77.3、咖啡车67.5个不同画面解码FPS；浏览器刷新回调观察新画面59.3/56.9次/s（非物理屏测量） |
| 最终传输与退路 | 服务端p50 11/13ms，浏览器p50 32/36ms；约0.86/1.38MiB/s；HTTP回退20.7FPS |

实现：Python 3.12、NumPy 2.2.6、Numba 0.61.2、Pillow 11.3.0、Node/ws；meshoptimizer 1.3.0 派生索引。十个模型手机触控与停手恢复原始PBR检查通过，原始GLB SHA-256不变，客户端无GLB/贴图请求，静止零帧；未启动GPU。

更完整的原始实验记录在对应隔离工作区的 `evidence/STABILITY-REPORT.md`、`evidence/candidate.patch`、`render-turbo/evidence/browser-final.json` 及 `render-turbo/README.md`。按当前授权环境定位，不公开临时链接或凭据。

## 3. 后续 CPU 画质与性能对照（同日）

隔离 CNB 旁路，640×420，固定椅子和咖啡车的相机轨迹；主入口未修改，原始 GLB 哈希均不变。

| 方案 | 椅子 | 咖啡车 |
|---|---:|---:|
| 原5万面/1K，单核渲染含JPEG p50 | 10.22ms | 12.23ms |
| 同质量按单面材质剔背面，单核 p50 | 5.39ms | 6.57ms |
| 节能档外网服务端 p50 | 6ms | 7ms |
| 节能档浏览器端延迟 p50 | 26ms | 29ms |
| 高清档：190,000 / 201,802 面，外网服务端 p50 | 9ms | 10ms |
| 高清档外网解码不同画面/s | 71.3 | 71.5 |
| 高清档浏览器刷新回调新画面/s | 58.1 | 58.9 |

节能档每帧 CPU 核毫秒约减少47%；同角度椅子像素相同，咖啡车14/268,800像素不同。无背面剔除的分块并行虽减小单帧耗时，但可能增加总CPU计算量；以实际任务负载选择线程。高清采用4线程分箱并行、2K双线性与近似金属粗糙度高光，外网节拍13ms，服务端延迟和浏览器回调不等于物理屏帧率。核毫秒约18.7/23.1，约为旧5万面方案的2倍；视觉毛刺减少但不是完整PBR。建议同画质节能优先，高清可选；尚未切换原服务。

证据：隔离工作区的 `render-hq/README.md`、`evidence/quality-montage.jpg`、`browser-hq-public-13.json`、`browser-budget-public.json`。旁路已关闭，未使用Modal GPU；不能把两件外网短测当所有模型、长期吞吐的保证。

## 4. 下一步

若继续优化生成：固定同容器 A/A 与 UV-off/on/off，先定位跨容器早期HR差异，再做40–48次混合真实请求，记录显存基线和未知外部分配。不能将本轮短测当生产长期验收。

若继续优化预览：相同光照质量、LOD、分辨率对比多线程分块CPU光栅与通用后端。先验收画质再追帧率，不用插帧或降质掩盖真实性。

## 5. 3DGS 渲染器与 3DGS→GLB（2026-12-25，本地 16 核 CPU / 32 GB，无 GPU）

样本：FLiTo 1-step（`cortiq` CUDA，Modal L40S，`FLiTo-1step-f16.cmf`）对 20 张公开图生成的 20 个 3DGS `.ply`（441k–885k 高斯，共 3.0 GB；`cortiq` 生成器单步 0.37–0.41 s/图，整条 chain 约 1.3–1.4 s）。渲染条件：256×256，fov 40°，相机 (0,0,3)，`antialiasing=True, clamped=False`。

| 渲染器 | 20 个模型单帧中位 | 单帧范围 | 备注 |
|---|---:|---:|---|
| **3dgs-warp-scratch**（Warp 1.20.1，CPU，device=cpu） | **2.42 s** | 1.34–3.47 s | 图像与参考实现 mean 一致（如 0.212 vs 0.212）；512² 约 3.2–3.6 s；GPU 未测 |
| 自写 NumPy EWA（对照） | 15.4 s | 10.1–64.8 s | 只作公式核对 |
| thomasantony/splat（Rust，patched headless） | 0.74 s（800×600） | 0.51–1.01 s | 输出近黑（mean 0.002–0.013），相机/混合需重构，不采用 |
| frtkng/mini-3dgs（NumPy，各向同性） | 12.9 s（仅 1 例） | — | 简化投影，不采用 |

- 3DGS 为何远慢于同机 GLB 轻量档（5 万面约 9–11 ms）：像素级 α 混合，平均每像素 1474 个高斯贡献（max 30812），65 万高斯模型排序前 134 万 (高斯, tile) 对；CPU 交互不现实，需要 GPU 或降到 1–5 万高斯。
- 关键坑：warp 的 `viewmatrix` 是 COLMAP 行向量约定（转置后 `[3,:3] = -eye`）；`projection_matrix(...).T` 后 `full_proj = w2c @ proj`；SH 要 `[N,16,3]` 且 `clamped=False`。
- 3DGS→GLB 未做实测，仅调研：FLiTo 自带 SDF/PBR mesh（LiTo 体素解码）、`eugene-kamenev/ply2glb`（MIT）、`gotoeasy/gsbox`（GPL-3.0，198★，KHR_gaussian_splatting）、`Anttwo/SuGaR`（3613★，需重训）、`yanivw12/gs2mesh`（378★）、`Anttwo/MILo`（557★）。详见 `3dgs.md`。
