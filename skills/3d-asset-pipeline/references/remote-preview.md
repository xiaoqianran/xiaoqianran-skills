# 远程 3D 预览

## 1. 选架构

- 本地 WebGL：客户端下载 GLB/纹理再渲染，适合网络快且显卡可用的设备；只加载当前模型，避免一次加载全部百万面模型。
- 远程渲染：GLB 留在服务器，用户端仅发送相机/操作状态，接收图像或视频。可用无界面 Chromium 软件 WebGL 验证；服务器 CPU 能渲染不等于浏览器 GPU 可用或已实际显示。
- 先确定安全的现有端口、访问权限、资源和依赖；优先复用服务，保留原入口与回滚。服务端不返回未经授权的数据或模型文件。

## 2. 性能优化顺序

1. 采样相同模型、相同轨迹、分辨率和质量，分开记录投影/绘制、截图/readback、编码、服务端排队、网络、客户端解码和显示回调。先查真实瓶颈。
2. 原始 GLB 照常保留。使用 meshoptimizer 等有 UV/法线约束的网格简化方法得到派生 LOD，不随机删三角形。检查轮廓、UV、贴图与法线，失败模型回落原网格。
3. 轻量交互：拖动时降低面数、纹理分辨率或光照成本。CPU 快速路径可用 NumPy 存储数据，Numba JIT 投影、三角覆盖、Z-buffer、透视修正 UV 采样与简化光照，直接生成图像并编码 JPEG，绕过浏览器截图。不要将轻量画面描述为完整 PBR。
4. 停手时恢复原始 GLB、材质、相机角度与完整贴图，不重读/覆盖原始资产，不跳视角。提供关闭极速模式的入口。
5. 帧流优先可真实访问的 WebSocket 二进制 JPEG，保留 HTTP 按需回退。只处理最新相机状态，限制队列与帧率，处理慢客户端背压；每帧不等待一个新的 HTTP 往返。静止不发送图像。WebSocket JPEG 帧流不是 WebRTC；视频编码协议另行测试。
6. 支持拖动、滚轮、手机触控及模型切换，单活动模型和有界渲染任务。校验模型白名单、参数范围、访问权限与请求限制。不把认证令牌写进公共仓库、文档或日志。

## 3. 实际验收

- 从真正可访问的外网浏览器验证 WebSocket 握手、HTTP 回退、加载、转动、缩放、切换、停手恢复、触控；不能以 HTTP 200 替代实际画面检查。
- 网络记录必须证明客户端没有请求 GLB 或纹理，静止没有新增图像帧。提供真实渲染截图与输入对照。
- 同轨迹对比 p50、帧数/时间和传输量。不同相机角度的真实渲染帧才计入 FPS；区分服务端生成、客户端收到和解码、浏览器刷新回调观察到的新画面、物理屏刷新。不能把插帧或重复图像算成真实 FPS。
- 60 FPS 每帧预算约 16.7 ms。拖动轻量与完整 PBR 要分别报告性能和质量。测试不支持 WebSocket 时的可用性。
- 原始 GLB 重新计算 SHA-256，与之前一致。记录依赖版本、启动和关闭方式、资源占用，以及回滚路径。

## 4. 开源参考

- [meshoptimizer](https://github.com/zeux/meshoptimizer)：网格简化与优化。
- [TinyRenderer](https://github.com/ssloy/tinyrenderer)：学习投影、三角形光栅化和深度缓冲。
- [LLVMpipe](https://docs.mesa3d.org/drivers/llvmpipe.html) / [SwiftShader](https://github.com/google/swiftshader)：通用 CPU 图形后端。
- [artdien/rasterizer](https://github.com/artdien/rasterizer)：多线程分块软件光栅、glTF/PBR 参考；采用前核对许可证和 headless 支持。
- [trame-rca](https://github.com/Kitware/trame-rca) / [Open3D Web Visualizer](https://www.open3d.org/docs/latest/tutorial/visualization/web_visualizer.html)：远程交互与传输。未在同一 CNB 条件对比，不断言其更快。
