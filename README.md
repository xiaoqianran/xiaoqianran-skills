# xiaoqianran-skills

The public registry for custom GPT Skills authored or curated by xiaoqianran.

## Scope

- `manifest.json` records the canonical Skill IDs, display names, original GPT export filenames and SHA-256 checksums where available. Repository-native Skills are marked with source: repo-native and have no export checksum until an export exists.
- `scientific-research` is the actual Skill ID shown as “Scientific Agent Skills”; it routes to the pinned K-Dense upstream collection rather than vendoring all 177 upstream workflows.

## Install

Each Skill's canonical entry point is `skills/<skill-id>/SKILL.md`. Keep supporting references, scripts, assets and agent metadata alongside that file when syncing a complete export.

## Source integrity

The original GPT export archive names and SHA-256 values are recorded in `manifest.json`. Do not silently replace an export with a different project copy or rename a description into a separate Skill.
