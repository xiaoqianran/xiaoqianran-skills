# xiaoqianran-skills 底层问题分析与梳理

分析对象：`/workspace/wk/xiaoqianran-skills` 当前工作树（8 个 skill，56 个文件，约 264 KB）。

## 1. 结论

结构层面有 4 个系统性问题，不修会直接影响 agent 按 skill 执行：

| 级别 | 问题 | 影响 |
|---|---|---|
| P0 | 相对链接失效：8 个 skill 的 SKILL.md 指向的 references 大量不存在 | 按 skill 指令读取参考文件时直接失败 |
| P0 | description 与系统目录不一致：当前 codebuddy 全局目录显示 8 个 skill 的 description 是被截断的短版，而 SKILL.md 里是完整版 | 路由/触发准确率下降 |
| P1 | 历史注释/路径写在正文中：`t4-optimization` 多处指向 `ledger.md`、`phase20-hot` 等已不存在的文件，并硬编码会话号 | agent 读到会误以为存在或试图访问不存在路径 |
| P1 | 中英混排 + 长段证据堆叠：约一半文件 MIXED，单文件 38 KB | token 成本高、检索时难以定位当前有效规则 |
| P2 | ID 命名不统一：`3d-asset-pipeline`、`t4-optimization` 有 `scripts/` 或 `agents/`，其他没有；`scientific-research` 无 references | 同类 skill 结构不一致 |
| P2 | 部分文件缺失：`scientific-research` 缺少 `references/catalog.md`；`modal-runtime` 缺少 `references/*` | 路由和按需加载依赖的目标不存在 |

## 2. 逐项分析

### 2.1 死链（P0，先修）
逐文件扫描 SKILL.md 中所有相对链接，以下目标不存在：

- `cinematic-director/SKILL.md`：`references/model-routing.md`、`references/remote-image-film.md`、`references/openai-imagegen/{guide,prompting,sample-prompts}.md`、`references/minimax-h3.md`、`references/official/...`、`references/official-index.md`、`references/kling-4.md`、`references/official-manifest.json`、`references/openai-imagegen/{manifest.json,LICENSE.txt}`
- `cnb-codebuddy-runtime/SKILL.md`：`references/interactive.md`（3 处）、`references/verified-cases.md`
- `gitcode-model-download/SKILL.md`：`references/benchmarks.md`
- `kaggle-runtime/SKILL.md`：`references/recovery.md`、`batch.md`、`transfer.md`、`release.md`
- `modal-runtime/SKILL.md`：`references/runtime.md`、`model-storage.md`、`image-gpu.md` 等整张表
- `t4-optimization/SKILL.md`：`references/decisions.md`、`operator-registry.md` 等实际存在，但 `references/hot-baseline.md`、`modal-lab.md`、`modal-m10.md` 被引用位置与文件名不一致（`modal-m10.md` 存在，但部分段落写 `modal-m10-md` 描述差异）

### 2.2 description 不一致（P0）
`manifest.json` 中的 description 与 SKILL.md frontmatter description 不是同一份：
- manifest：短句（74–182 字符）
- SKILL.md：完整触发描述（6 个为中文长描述 200+ 字符）
当前运行环境目录里显示的正是 manifest 短版，且 `3d-asset-pipeline` 等在目录里被截断。需要二选一并保持一处来源。

### 2.3 过时引用与硬编码（P1）
- `decisions.md` 首行声明续接入口改为仓库根目录 `ledger.md`，但 `ledger.md` 不在本仓库（只在私有 t4-optimization 仓库）。
- `hot-baseline.md` 引用 `/workspace/kaggle-integration/experiment-002/phase20-hot/` 和会话号 `381870151`，这些是历史 CNB 节点路径，当前不可用。
- `engine-suite.md`、`evidence.md`、`synchronized-load.md` 同样硬编码 `/workspace/kaggle-integration/...`。
- `modal-m10.md` 在 `operator-registry.md` 中被引用为 `[modal-m10]`，但对应文件是 `modal-m10.md`（存在，引用形式不统一）。

### 2.4 语言与体积（P1）
- 36 个 md 中 21 个中英混排，`modal-runtime/SKILL.md` 6.9 KB、`t4-optimization/references/evidence.md` 38 KB。
- `t4-optimization` 6 个 modal-m* 文件 23 KB，内容互相重叠（每次实验的结果都增量追加），有效决策只在 `decisions.md`/`operator-registry.md`。
- `cinematic-director/references` 只有 5 个 400–1700 字节的小文件，正文大段引用官方快照 manifest，但快照没有随仓库提供。

### 2.5 结构不统一（P2）
| skill | references | scripts | agents | 备注 |
|---|---|---|---|---|
| t4-optimization | 19 | 10 py | ✔ | 重资产，含测试 |
| 3d-asset-pipeline | 4 | ✘ | ✘ | 正常 |
| cinematic-director | 5 | ✘ | ✘ | 快照缺失 |
| cnb-codebuddy-runtime | 5 | ✔ | ✘ | 正常 |
| modal-runtime | ✘ | ✔ | ✘ | 表里引用的 references 缺失 |
| gitcode-model-download | ✘ | ✘ | ✘ | 表里引用的 references 缺失 |
| kaggle-runtime | ✘ | ✘ | ✘ | 表里引用的 references 缺失 |
| scientific-research | ✘ | ✘ | ✘ | 声称含 catalog.md 但不存在 |

### 2.6 manifest 本身
- `scope` 写 `user-authored GPT custom Skills only`，但仓库里 `3d-asset-pipeline` 标了 `source` 字段，`scientific-research` 标了 `upstream`，与声明不一致。
- 所有 `gpt_export_sha256` 指向的 zip 不在仓库里，无法复核；保留可以，但要明确是历史导出记录。
- 没有 `name` 与 SKILL frontmatter 的校验字段。

## 3. 梳理后的整改顺序

1. 生成死链报告脚本，修 8 个 SKILL.md 的相对链接：存在但改名的指向新名，不存在且无法恢复的降级为文字说明。
2. description 单一来源：生成时从 SKILL.md frontmatter 同步到 manifest.json，或在 manifest 里标明 manifest 为历史记录，当前目录以 frontmatter 为准。
3. 历史引用加 `(historical)` 标记并移到独立 `HISTORY.md`，正文只保留当前可用路径。
4. 统一文件大小阈值：单个 reference ≤ 10 KB；`evidence.md` 这类超长证据拆为 `evidence/` 目录按主题分文件。
5. 补齐或删除缺失的 references 表项，不保留指向不存在文件的表行。
6. 统一中英混排策略：面向 agent 的主文件用中文，引用保留英文原文。
7. `manifest.json` 增加 `name`、`frontmatter_description` 校验字段，并在 CI 里加死链检查。

## 4. 可复用的检查命令

```bash
cd /workspace/wk/xiaoqianran-skills && python3 - <<'PY'
import os,re
for root,_,fs in os.walk('.'):
  for f in fs:
    if f.endswith('.md'):
      p=os.path.join(root,f)
      for m in re.finditer(r'\[[^\]]+\]\(([^)#]+?)\)', open(p,encoding='utf-8').read()):
        t=m.group(1)
        if not t.startswith('http') and not os.path.exists(os.path.normpath(os.path.join(root,t))):
          print('DEAD', p, t)
PY
```
