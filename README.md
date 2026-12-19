# xiaoqianran-skills

The public registry for **seven custom GPT Skills authored or curated by xiaoqianran**.

This repository intentionally contains only these seven Skills:

1. T4 Optimization
2. Modal Runtime
3. Cinematic Director
4. Scientific Agent Skills
5. CNB CodeBuddy Runtime
6. Kaggle Runtime
7. GitCode Model Download

Descriptions shown in GPT (for example, “SM75 kernels and inference on Kaggle”, “Manage the lifecycle and execution…”, and “177 scientific workflows…”) are descriptions of these Skills, **not additional Skills**.

## Scope

- Only the seven listed GPT custom Skills belong here.
- Do not add generic OpenAI/plugin Skills, unrelated project Skills, examples, or other AgentDock-only Skills.
- `manifest.json` records the canonical Skill IDs, display names, original GPT export filenames and SHA-256 checksums.
- `scientific-research` is the actual Skill ID shown as “Scientific Agent Skills”; it routes to the pinned K-Dense upstream collection rather than vendoring all 177 upstream workflows.

## Install

Each Skill's canonical entry point is `skills/<skill-id>/SKILL.md`. Keep supporting references, scripts, assets and agent metadata alongside that file when syncing a complete export.

## Source integrity

The original GPT export archive names and SHA-256 values are recorded in `manifest.json`. Do not silently replace an export with a different project copy or rename a description into a separate Skill.
