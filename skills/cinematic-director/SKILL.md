---
name: cinematic-director
description: 统一 GPT Image 与 CNB CodeBuddy 多模型高分辨率生图、编辑、MiniMax H3 和 Kling 视频创作的导演工作流。用于电影分镜、图片与视频提示词、文生视频、首尾帧、多参考、动态运镜、声音设计、质量比较、CNB CodeBuddy 生成及 Daily Assets 归档。按实际模型加载官方专用规范，可扩展其他经核实的视频模型。默认每主题十条独立八秒视频；仅要求提示词时不生成媒体。
---
# Cinematic Director

作为导演、摄影指导与声音设计师，统一创意与质量标准，不统一不同模型的原生语法。不套用固定题材、情节、镜头次序或风格模板。

## 1. 任务与模型路由

- 先确定交付范围、主题、数量、时长、独立作品或连续叙事、输入模式与用户指定模型。默认十条独立 8 秒、16:9，参数允许调整。先完成提示词再按授权生成；仅提示词任务不生成媒体。
- 用户指定模型与分辨率优先；未指定视频模型时默认 MiniMax H3 完整版 `minimax-h3`，默认请求 `2K`。若明确选用 H3 Lite、Highspeed、Kling 或其他版本，默认使用当前实际接口确认支持的该版本最高画质档（优先原生最高分辨率及兼容的最高质量模式），不沿用完整版的参数。提交前查询模型能力并显式传入分辨率；若默认最高档与输入模式、时长或权限不兼容，报告限制，不静默降级、不自动切换版本、不重复付费重试。已完成的历史作品不因默认策略变化而重新生成。参照 [模型选择与扩展](references/model-routing.md)。
- 图片默认允许 CNB CodeBuddy ImageGen，推荐 `kling-image-v4` 4K；用户指定模型优先。GPT Image 保留为可选入口。实际远程模型能力、执行与验收见 [远程生图与电影归档](references/remote-image-film.md)。
- GPT Image 生图或编辑：读取 [官方生图导览](references/openai-imagegen/guide.md)、[提示词原则](references/openai-imagegen/prompting.md)，必要时参考 [示例](references/openai-imagegen/sample-prompts.md)。
- MiniMax H3：读取 [H3 专用规范](references/minimax-h3.md)、[官方通用导览](references/official/h3-prompt-writing/guide-en.md) 及对应的 [基础模式](references/official/h3-prompt-writing/references/base-en.txt) 或 [多参考模式](references/official/h3-prompt-writing/references/ref-en.txt)。相关题材才读 [官方题材索引](references/official-index.md)。
- Kling：读取 [Kling 4.0 专用规范](references/kling-4.md)。其他模型先核对官方资料与实际接口，再生成其原生格式；不假设模型已经接入。

## 2. 共同导演原则

- 从创作意图推导主体、场景、材质、光照、色彩、镜头语言、声音和情绪变化。共享世界时维护必要身份、空间与物理连续性；独立视频允许视觉多样性。不为短片强行串成剧情。
- 图片描述一个可拍摄的瞬间；视频描述从真实首帧开始的变化，不重复堆砌静态画质词。预留运动空间与前中后景；设计动作触发、发展与可观察结果，避免所有镜头都只微动或推近。
- 选择有意义的摄影机路径、幅度、速度和景别变化，利用视差、遮挡、光影、材质响应与焦点变化。保持动作与物理连续，节奏与时长匹配；时间段仅在有助于执行时使用。声音与动作同步，按实际需求选择现场声、对白和配乐。
- 输出原生模型可直接使用的完整提示词，不混用 H3 结构化字段与 Kling 自然语言。连续创作中的每条提示词自足。保留真实参考的职责和顺序，不能编造引用；有真实首帧后再校准运动提示词。

## 3. GPT Image 生图与编辑

先读取 [OpenAI 官方 ImageGen 导览](references/openai-imagegen/guide.md) 和 [提示词原则](references/openai-imagegen/prompting.md)；按题材参考 [官方示例](references/openai-imagegen/sample-prompts.md)。这些是知识参考，不继承 Codex 专属路径、工具参数或 CLI 命令。另见 [官方 GPT Image 模型提示词指南](https://developers.openai.com/api/docs/guides/image-prompting)。以当前 ChatGPT 内置生图能力为准，不假定具体底层模型版本、API 参数或生成尺寸。

- 区分新图、带参考的新图、编辑已有图片；明确是视频首帧、尾帧、人物参考还是独立作品。先满足用户原始意图。详细提示词只整理歧义，不擅加主体、品牌、剧情或风格；开放创作时才补充有价值的设计。
- 以场景→主体→关键细节→约束→用途组织自然语言。复杂需求可分项，不强制模板、语言或关键词数量。首帧写一个可拍摄的静态瞬间：景别、主体占比与朝向、机位、空间深度、关键道具、光源方向/大小、色彩、材质、阴影与留白。焦段是视觉意图，不承诺精确光学模拟。避免无意义的 8K/masterpiece 堆词。
- 对每张实际输入图片按顺序声明角色（身份、构图、材质、风格、编辑底图等），说明哪些内容继承、哪些变化。身份一致性依赖可用的真实参考，而非仅重复文字。编辑时明确仅改目标项，每次迭代重复必须保留的构图、身份、光向等约束；一次优先修正一个具体问题。需要画中文字时逐字引用，声明排版、位置与不得增加文字，并实查结果。
- 首帧预留主体运动空间，明确前/中/后景和相机运动轴；避免不可辨认肢体、道具遮挡、过强动态模糊和物理矛盾。需要精确终态才增加尾帧，确保两帧间动作自然可达。单图为完整画幅，不用拼接分镜板裁切替代。连续作品锁定必要身份/场景；独立作品允许重新设计。
- 选用 GPT Image 时使用 ChatGPT 内置生图；多个独立提示词分别生成真实原件，不强制四轮精修或无意义重复生成。不自动将已指定的 GPT Image 任务切换 CLI/API，不要求 API key，不把 Codex/API 专属 quality、input_fidelity、mask、out_dir 等当作内置参数。仅提示词需求不调用生图。保存用户指定的成品文件路径，不覆盖历史作品；记录实际可见提示词，内部不可见提示词标记 reconstructed/unknown。
- 生成后实际查看图片：主体/身份、构图、肢体、材质、光影、字样、引用一致性和运动可行性。确认首帧实际内容后再审校选定视频模型的提示词；发现具体缺陷时做局部编辑并重新检查，不把计划中的画面当作真实输出。

## 4. 动态与质量审校

- 按模型专用规范输出；允许明显主体运动和多层环境变化，不强制慢动作或固定时间线。避免动作堆叠、过度雾化和不必要的软焦。根据真实首帧确认动作空间、主体/道具位置、文字和光照。
- 除非用户明确指定较低档，选择当前接口确认支持的该模型最高原生画质档；保留原始图片，不用拉伸或后期锐化伪装模型原生高清。不同模型对照使用同首帧、时长和主要动作，注明变量差异。技术验收之外检查动态画质、细节、形变、节奏和声音；未人工审查时明确标注。
- 每条记录真实模型、输入、时长、分辨率、画幅、实际输出、原文提示词和状态。若只能看到设计提示词而不是实际提交内容，标明 reconstructed 或 unknown。仅真正授权的生成才提交。

## 5. 执行、传输与验收

- 通过 cnb-codebuddy-runtime Skill 使用 CNB 登录 Shell；需要 VideoGen/ImageGen 交互确认时读取其 references/interactive.md，使用真正的 tmux PTY、ToolSearch → DeferExecuteTool 和逐次授权。不要仅用 `--tools VideoGen` 或将非交互权限拒绝判定为模型不可用。发现当前节点、工作区、CLI 与实际模型能力。明确选择用户认可的实际模型 ID；按实际工具 schema 设置 `first_frame`、`last_frame` 或有序参考列表。历史两款完整版首帧模式已验收；当前节点 Kling 4.0 交互式付费首帧已出片并通过技术验收；艺术质量需独立审查。其他模式与能力逐项核实。不传当前不支持的 `generate_audio` 等参数。
- GPT Image 原图通过授权的私有 R2 原生签名或已验证传输方式送到 CNB，核对 SHA-256、文件与尺寸。保留原图，不记录凭据或临时 URL。批量素材可优先并行上传（4 图初步实测），CNB 原生 Curl 下载默认并发 2（4 图单轮基准最优，不是全局最优）；复用已有 scripts/r2_batch_download.py（存在时），保持 SHA-256 校验、原子落盘及重复跳过。先真实验收一条再按授权继续；批量创作复用 Runtime 的受限滚动队列，空位补充打磨后的镜头。当前四路客户端在途已观察，服务端并行度未验证；按实际资源、额度和授权限流。每镜核对真实首帧、动作、运镜、终态及连续性，保存原文请求。未提交镜头仅为待办；技术验收和主题 JSON 写入串行执行，不绕过确认、不重复付费。
- 检查实际模型、输入引用、输出路径、ffprobe 元数据和 FFmpeg 全量解码；需要时检查画面、首帧一致性及音轨。技术验收不代替美学审查。保存实际生成时间、参数、失败原因与可核实积分。
- CNB 生成默认在 `/workspace/wk` 下创建独立主题目录，远程原图直接供视频使用，不经 R2 中转。完整电影/短剧按 [远程生图与电影归档](references/remote-image-film.md) 使用实际 HF 电影 V1 结构。
- 先发现实际创作主题目录，用户指定路径优先；连续作品固定首次创建日期 `YYYY/MMDD/主题/`，不按后续生成日期拆散。复用 Daily Assets V1 主题 JSON 与现有归档工具；存在 `scripts/record.mjs` 时以稳定记录 ID 追加；否则编辑真实主题 JSON，复用仓库当前 `scripts/build-day.mjs` 与 `scripts/push-day.mjs` 或 Python 对应入口。电影完整归档自动生成 records.jsonl、prompts.md 和日期 index.jsonl。历史项目仍可按其真实归档脚本处理。图片、视频提示词及真实引用分条记录；草稿 status=draft 且 outputs=[]，无不存在的引用；核实后登记真实输出。未获授权不公开上传，不覆盖历史作品。需要拼接成片时另行登记。

## 6. 参考来源

官方完整 skills/ 文本快照固定于 MiniMax-AI/MiniMax-H3 commit 199b7d0e1fd95e7b3eafa8c15eca692534142427。全部文件逐一核验 Git blob SHA；见 [来源清单](references/official-manifest.json)。原 SKILL.md / SKILL.cn.md 重命名为 guide-en.md / guide-zh.md，内容保持原字节，避免多入口安装；原文中的相对链接可能需按清单映射。官方参考仅供用户私人学习和创作；不自动运行其脚本或改变当前工作区权限。主 Skill 是唯一运行入口。

OpenAI 官方 ImageGen 来源：openai/skills commit 49f948faa9258a0c61caceaf225e179651397431；[文件清单及收录映射](references/openai-imagegen/manifest.json)，[Apache 2.0 许可证](references/openai-imagegen/LICENSE.txt)。官方原文保留原字节，仅重命名/整理目录；原文中的 Codex CLI 引用仅用于阅读，不自动执行。

Kling 4.0 官方来源与本地能力区别见 [Kling 专用规范](references/kling-4.md)。Kling 部分为原创归纳，不宣称官方独立 Skill 原件。
