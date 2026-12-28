# Modal 区域路由、低延迟 HTTP 与验收

最后核对：2026-12-29（UTC+08）。官方能力与自有实测分开记录。修改前先定位 [llms.txt](https://modal.com/docs/llms.txt) 对应页面，并确认实际 SDK/CLI、账户套餐、Function/Server 类型；不要只凭模型服务名称推断 API。

## 1. 路由区域与计算区域分别选择

| 对象 | 控制请求入口 | 控制容器计算位置 |
|---|---|---|
| Function / Class / Web Function | `routing_region=` | `region=` |
| Modal Server（独立的低延迟 HTTP 原语） | `routing_region=` | `compute_region=` |
| Sandbox | 普通操作直接连容器，非 Function routing_region 机制 | `region=` |

Function 的有效入口（2026-12-29 官方 guide）：`us-east`（默认，弗吉尼亚）、`us-west`（俄勒冈）、`eu-west`（都柏林）、`ap-south`（孟买）。Server guide 另列 `ca-central` 和 `ap-southeast-2`。不要把 Server 的选项传给 Function，也不要把计算区域 `ap-northeast`、`ap-southeast`、`jp` 等当成 Function 请求入口选项。

**计费边界：** 官方 Functions guide 明确计算区域选择有倍率、routing region 选择没有倍率。只修改 routing_region 不增加区域选择附加费；不能因此宣称整个请求免费或总账单一定不变。普通计算、传输、资源时间均按实际计费。明确指定宽计算区域（例如 `ap`）×1.15，窄计算区域（例如 `ap-south`）×1.75；区域限制还会缩小可调度资源、改变排队和实际冷启动。Localized placement 是另一种有位置偏好与额外费用的机制。默认计算区域先保持原配置，按证据再决定调整。

来源：[Region selection](https://modal.com/docs/guide/region-selection)、[Functions](https://modal.com/docs/guide/functions)、[Servers](https://modal.com/docs/guide/servers)、[Localized placement](https://modal.com/docs/guide/localized)、[Pricing](https://modal.com/pricing)。

## 2. 迁移不可混同

- Function 的 routing_region 只可首次部署时设定，存量 Function 改入口必须创建新的 Function 身份。保留旧入口，先新建、独立验收、切换客户端后再由获得授权的操作停旧；不假定普通 redeploy 能迁移旧路由。
- 非 us-east 的 Function SDK 调用只支持官方列明的 remote()/map() 及 Web Function HTTP。不要全局覆盖包含 spawn()、异步回执、队列 fan-out、定时器、后台下载等流程的 Function/Class；先逐个审查调用点并测试现有入口。
- 大于 2 MiB 的 Function SDK 输入/输出仍由 us-east 对象存储中转。不要直接把这一规则套用于原生 HTTP 流式响应或 Server；对各协议单独测。低延迟交互优先小 payload，原始大结果走 Volume/HF/R2 交付，与 GPU 推理生命周期分离。
- 对亚洲交互客户端，先对比 Function 的 ap-south 与现有 us-east。选择离客户端合理的入口不等于容器也位于该地区。记录真实 MODAL_REGION / CLOUD_PROVIDER；不要把地域变化的结果归因于入口一项。
- 新配置应显式、枚举校验、默认兼容，不隐式改变现有 App 的 URL、认证、计算位置、GPU 费用或会话隔离。状态化实时模型（例如 Lumine2 SASH）直连独立服务，不能放进普通多用户异步任务队列；单会话模型不会因为 proxy affinity 而自动支持多租户。
- Server 与 Web Function 是不同运行原语：Server 提供较低开销的 HTTP 代理，面向实时流/长连接；Function 提供平台托管执行、队列和回执。迁移时检查超时、503/429、重试、健康检查、鉴权、扩缩容、客户端重连、异步语义。原生 Proxy Auth 在容器前拦截非法请求；不得用未鉴权公开 GPU 接口验证性能。

## 3. 官方性能数据（不是自己的 A/B）

- Modal [2026-08 I/O Plane 更新](https://modal.com/blog/product-updates-sidecars-models-dashboard) / [I/O 网络路径说明](https://modal.com/blog/bringing-serverless-functions-closer-to-the-speed-of-wire)：Function 新路由架构报告 P50 约降低 80 ms。该数值是官方平台改造统计，不是我们 ap-south 的实测收益。
- [Modal Servers 官方技术文章](https://modal.com/blog/serverless-servers)：平台请求开销 P50 从 Web Function 39 ms 到 Server 6 ms，相对下降约 84.6%。它不等于互联网往返延迟、模型 TTFT、完整业务时间，也不是 routing_region 单变量收益。
- 参考 [官方低延迟 SGLang 示例](https://modal.com/docs/examples/sglang_low_latency)：重视客户端、路由与计算容器的地理关系，以及连接复用、会话/缓存与自动缩容成本。

## 4. 自有 CPU 历史基线（2026-12-29）

来源：modal-vllm-sglang PC2 独立真实 Modal 云端 CPU 压测，Modal SDK 1.7.1，GPU 分配 0。使用真实 Dict、Volume V2、HTTP 和 CPU worker；业务 GPU 为测试替身。App 临时 Bearer 鉴权；原生 Proxy Auth 未授权拒绝另测 HTTP401，不能把临时 App 鉴权混成生产完整链路。

| 指标 | 实测 |
|---|---:|
| 两个 CPU 容器首个成功请求（含启动及网络） | 6.172 s / 6.053 s |
| 热健康检查 P50/P95 | 390.51 / 614.2 ms |
| 热查询 P50/P95 | 483.99 / 822.36 ms |
| 48 路重复提交 | 48×202，实际 CPU spawn 1 次 |
| 5轮×16并发轮询 | 80×200，仅8次后端读取；人工注入0.7秒后端延迟 |
| 16 MiB 合成 MP4 全部读回 | TTFB2.514 s，全程14.702 s，SHA-256 一致 |
| 4条受控慢流活动时 | 第5条429，正常查询200（525.78 ms）；4流200且SHA一致 |

先前本地模拟 80→5 的数字不能代替云端实际 80→8。首个 HTTP 延迟包含调度、容器/应用初始化和网络；未经分段计时不要断言是哪一个因素。热延迟约0.5秒不是每秒只能处理2个请求。保留并发16/target12、提交8、下载4作为该轮基准，不将其武断推广到所有模型。全部测试 App 已停止，所属容器为空、匿名测试 Dict/Volume 内文件与键清空；匿名对象物理回收由平台处理。

## 5. 可重复的区域路由实验

1. 先建立独立短生命周期 CPU-only 测试：各入口独立函数身份；同 SDK、代码、镜像及计算区域配置（先不限定计算位置或固定相同宽区域作受控对照），不动任何已有生产服务或 GPU。
2. 用同一客户端、相同 HTTP/SDK 路径、等量 payload 和认证（正常鉴权；未授权拒绝另测）、一致连接方式。至少记录每组独立首请求（包括冷启动，排除启动时间混淆）及足量预热后样本的 P50/P95、失败率、吞吐、实际容器位置；按轮交错采样而非只挑最快一次。同一客户端复用连接，另行测新连接/TLS。可同时从亚洲不同位置及美国客户端读同一组入口；记录测点及实际网络位置，不用地名猜 RTT。
3. 将排队/容器启动和纯 HTTP 网络基准分别报告；热健康检查不替代真实业务 P50/P95。若 region 未固定且 actual placement 不同，明确是整条路径的性能而非因果入口差值。
4. 成本对照：先仅改变 routing_region；计算放置约束与 warm pool 作为独立实验因素。标注资源秒、估价和账单之间的差别。CPU 保持 min=0，有限并发、超时及小 idle window；不要为了检测而反复启动真实 GPU。
5. 完成后停精确测试 App 并验证 owned containers=[]；清空测试合成对象，保留原始数值与日志。已有其他任务的活动容器绝不能停止，也不能报告账户全部空。实际云端授权/SDK不支持则标明未验证，不用公开匿名接口规避权限。

新区域实测完成后追加独立实验数据及代码版本；未验收前不将 ap-south 设为全仓库无条件默认。

## 6. 区域路由真实 CPU A/B（2026-12-29）

PC2、Modal 1.7.1、同一账号、Azure、CPU-only、真实 SDK `.remote()`；每组24次预热后的请求，总共144个热样本。相同 CPU 函数与小 payload；以下“计算不限”未约束实际容器位置，故是整条实际路径的对比，不是严格固定物理位置的路由因果实验。

| routing_region | region | 实际 MODAL_REGION | 首次请求 s | 热 P50 ms | 热 P95 ms |
|---|---|---|---:|---:|---:|
| us-east | 不限 | us-east | 3.30 | 532.45 | 598.30 |
| us-west | 不限 | us-east | 3.97 | 473.54 | 1139.79 |
| eu-west | 不限 | ca | 4.25 | 689.89 | 1155.49 |
| ap-south | 不限 | us-east | 5.89 | 926.65 | 1546.65 |

第二个独立 A/B 保持 ap-south 路由，单独比较是否附加宽计算区域约束：

| region | 实际计算区域 | 首次请求 s | 热 P50 ms | 热 P95 ms |
|---|---|---:|---:|---:|
| 不限 | us-east | 5.248 | 909.10 | 1367.55 |
| ap | ap-south | 4.826 | 906.50 | 1017.03 |

此轮 PC2 到 ap-south 的中位延迟并未获得改善：第一组比美东慢约74%；第二组约束 `region="ap"` 后中位仅下降约0.3%，P95下降约25.6%，同时计算地域倍率1.15。不能由单轮数据断言孟买入口普遍慢或地理共置无效。**保留美东默认**，按真实客户端线路试选近端入口；不要为这点中位改善直接支付长期计算区域溢价。

HTTP 对照：PC2 系统代理与直接连接、已授权 JP 客户端都未获得可用 HTTP 样本；独立新建正式部署的默认/显式美东/孟买三臂均 ReadTimeout（25.71/25.69/26.03s）。默认也失败，因此不能归咎于 ap-south 或把 SDK RPC 数值冒充 HTTP。不要继续扩大成本，先排查 HTTP 入口链路。

实现：[modal-vllm-sglang 独立路由分支，954310c](https://github.com/xiaoqianran/modal-vllm-sglang/tree/feat/modal-routing-region-1229)。93项回归、43子测试通过；只给独立活跃 LLM HTTP 服务提供经验证的显式区域配置与不同身份的新入口，不修改现有 production URL；包含 `benchmarks.modal_routing_rpc --mode routes|placement --output ...` 复测入口（offline help/compile 已检验，144个样本来自对应原始真实脚本，未额外重跑）。7个临时 App 均 stopped、所属容器为空、无 GPU、命名 Volume 无改变；另有其他任务 CPU 容器未触碰。原始结果和清理证据保存在 PC2。

## 7. 后续 HTTP 对照与媒体下载（2026-12-29）

第 6 节的超时仅适用于早期实验。后续 PC2 用 HTTPX（trust_env=False）访问临时 CPU Web Function，三组共 132 次鉴权请求成功。每个入口每组一次首请求、十次热请求。以下为热 P50（毫秒），与 SDK RPC 分开统计。

| 计算区域 | us-east 入口 | us-west 入口 | eu-west 入口 | ap-south 入口 |
|---|---:|---:|---:|---:|
| 不限，实际落点不同 | 498 | 380 | 274.5 | 302.5 |
| us-east | 308.5 | 979.5 | 358.5 | 537 |
| ap-south | 481 | 447 | 383 | 178.5 |

[完整 HTTP 数据](https://github.com/xiaoqianran/modal-vllm-sglang/blob/899a5b6b79c8f4ef40e8301fcd57b7921944adbf/docs/modal-routing.md) · [视频逐轮数据](https://github.com/xiaoqianran/modal-vllm-sglang/blob/899a5b6b79c8f4ef40e8301fcd57b7921944adbf/docs/cloudflare-media.md)

### PC2 的线路选择（2026-12-29）

- **小请求**。计算固定美东时，美东入口热 P50 为 308.5 ms，孟买为 537 ms。计算固定孟买时，美东为 481 ms，孟买为 178.5 ms。保留现有入口，新服务先按实际计算位置选候选区。单改 `routing_region` 无额外区域费。指定计算区域时，宽区域按 1.15 倍、窄区域按 1.75 倍计费。不要把 Modal Server 与 Web Function 的架构差异计入换区收益。
- **视频下载**。本轮 PC2 原生连接使用中国出口（CN）直连 Cloudflare，命中私有 R2 时由 Cloudflare 返回视频，未命中时由 Worker 从 Modal 存储取回。SDK 会话经代理显示美国出口（US），两者当时均接入 LAX。清单请求和回退下载仍可走 SDK。无需全局关闭代理，修改 Function 入口也不会改变这条 R2 线路。
- **稳定性**。未启用 Argo。R2 已有缓存，215,049,011 字节视频每组冷、热各三次，均校验 SHA-256。四路双栈预热后，冷连接首个有效响应头中位数从 3142 降至 2152 ms，整文件冷、热中位速度分别从 21.14、23.17 提至 22.34、25.21 MB/s。最慢一次仅 16.04 MB/s，尚未稳定达到 30–50 MB/s。冷连接指新客户端进程，不能据此推算回源耗时。
