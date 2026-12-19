# xiaoqianran-skills

Personal Agent Skills maintained by **xiaoqianran**. This is the public source registry for skills authored or maintained across the author's GitHub projects.

## Current inventory\n\n28 skills imported from six author-owned GitHub repositories. The Grok Build collection is explicitly scoped to Grok Build; other skills declare their supported targets in `manifest.json`.\n\n## Principles

- One canonical copy per skill in this repository; source repositories remain intact.
- `manifest.json` records source repository, source commit, original path, supported agent targets, classification and SHA-256 for every packaged file.
- Project-specific skills stay scoped to their target (for example, Grok Build skills are not advertised as generic ChatGPT/AgentDock skills).
- Third-party collections and runtime-specific integrations are referenced rather than blindly copied.
- No credentials, tokens, `.env` files, browser cookies or local state are included.

## Layout

```text
skills/
  creative/          # cinematic production
  engineering/       # Modal runtime and T4 optimization
  infrastructure/    # CNB CodeBuddy runtime
  kaggle/            # Kaggle-specific workflows
  browser/           # isolated browser session automation
  grok-build/        # Grok Build project-specific skills
  examples/          # minimal Agent examples
sources/             # provenance and related repositories
manifest.json        # canonical registry and file hashes
```

## Install

Copy the desired skill directory into the agent's skill search path. Keep each skill's `SKILL.md`, `references/`, `scripts/` and `assets/` together. Use `manifest.json` to check compatibility and integrity.

## Scope and licensing

This repository does not grant a blanket license to files whose source repositories did not publish a license. The `bh-chrome-clone` skill retains its source MIT license. Skills marked `adapted` or `example` are identified in the manifest. Upstream dependencies remain under their respective licenses.

## Updating

Update the original skill in its source project first, then import the change here with its source commit and refreshed hashes. Do not edit installed copies independently.

