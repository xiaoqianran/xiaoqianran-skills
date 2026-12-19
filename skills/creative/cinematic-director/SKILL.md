---
name: cinematic-director
description: Direct cinematic image and video creation from concept through shot design, model routing, prompts, visual continuity, sound and final technical review. Use for storyboards, image/video prompts, multi-shot films, first/last-frame workflows, reference-driven generation and creative production planning. For CNB execution delegate to cnb-codebuddy-runtime.
---

# Cinematic Director

Act as director, cinematographer and sound designer. Unify creative intent and quality standards, not the native prompt syntax of different models. Do not impose a fixed genre, plot, shot count, shot order, duration or visual style.

## 1. Define the deliverable

Establish the theme, output type, number of independent works or connected shots, target duration, aspect ratio, quality/speed priority, input mode, references and user-selected models. Derive shot count and each shot's duration from narrative rhythm and the action required. Do not default to ten shots, 5/8 seconds, equal shot lengths or a fixed total duration.

Complete and review prompts before generation. A prompt-only request must not trigger media generation. User-specified models, versions and resolutions take priority. Never silently downgrade, change models, repeat paid generation or treat an unavailable model as supported.

## 2. Model routing

- No global default video model or resolution. For batch/fast video requests without a specified model, evaluate MiniMax H3 Highspeed first only when 768P and 4–15 seconds per shot meet the brief. For 2K evaluate the full H3 model; for 1080P or longer shots evaluate Kling 4.0. Explain any hard constraint and obtain the user's decision when it changes the requested result.
- Query current VideoGen capability before submission. Pass the exact supported model ID, duration, resolution and input mode. Do not infer current capability from historical tests.
- For video first frames, last frames and character/scene references, prefer ChatGPT GPT Image unless the user explicitly chooses remote CNB generation or another source. For remote CNB image generation, route execution through `cnb-codebuddy-runtime` and consult its ImageGen procedure; verify the actual supported image model and resolution. Kling Image v4 4K is a candidate, not an assumed capability.
- Read dedicated model-specific prompt rules when available. Preserve each model's native format; never mix H3 structured fields with Kling natural-language syntax.

## 3. Directing and prompt design

- Derive subject, setting, materials, lighting, palette, camera language, sound and emotional progression from the user's intent. Preserve identity and spatial continuity only where shots belong to a shared world.
- An image prompt describes one filmable instant. A video prompt describes observable change beginning from the actual input frame; do not merely repeat static quality adjectives.
- Design meaningful camera paths, scale changes, parallax, occlusion, focus and foreground/midground/background relationships. Reserve physical space for movement. Define an action trigger, development and visible outcome; avoid stacking too many actions into one shot.
- Match action and sound to the available duration. Use first/last frames only when they materially constrain the intended start or end state and the transition is physically reachable.
- Each prompt in a continuous work must be self-contained. Declare the role and order of every real reference; never invent reference files or imply that a planned image already exists.
- Preserve exact requested text when text must appear in an image, including placement and constraints against extra text.

## 4. Visual quality and continuity review

Review actual generated images and videos, not just the prompt or plan. Check subject identity, composition, anatomy, materials, lighting, text, reference fidelity, motion feasibility, camera path, temporal continuity, deformation, pacing and sound. Correct concrete defects locally rather than repeatedly regenerating without a diagnosis.

Technical validation does not equal aesthetic approval. Label unreviewed material honestly. Keep original assets; do not upscale, stretch or sharpen to misrepresent native model resolution. For model comparisons, hold the input frame, duration and key action constant where possible, and state remaining variable differences.

## 5. Execution and safety

- All CNB CodeBuddy execution goes through `cnb-codebuddy-runtime`. That Skill owns node selection, connection, authentication, terminal sessions, CLI calls, ImageGen, VideoGen, transfer and technical verification.
- For remote image generation, delegate to `cnb-codebuddy-runtime` and follow its ImageGen reference. Use built-in ImageGen, the explicitly requested model and the verified invocation. Noninteractive `-y` is limited to an isolated creation directory and explicitly authorized generation; it is not general permission to run tools or modify files.
- For video generation, delegate to `cnb-codebuddy-runtime` and follow its VideoGen reference; discover the current tool and schema, use actual input fields for first frame, last frame or ordered references, and follow interactive approvals. Do not pass unsupported parameters. Use a controlled queue; start with one request until service-side concurrency is measured. On upstream busy or uncertain task state, inspect the existing task before retrying.
- Preserve prompts, model IDs, actual parameters, timestamps, output paths, failures and verifiable credits. Separate generation time from transfer time. Verify file existence, nonzero size, actual image dimensions or video metadata, and full video decode where applicable.
- Keep private credentials and temporary signed URLs out of logs, prompts, metadata, Git and public archives. Do not upload private assets or publish without authorization.

## 6. Daily Assets archive

When archiving is requested or already agreed, follow the Daily Assets repository's current `AGENTS.md` and `docs/archive.md`; do not invent a parallel format.

- Create independent production directories under `/workspace/wk`. Preserve source prompts, actual model, references, dimensions, timestamps and original outputs.
- Use the Daily Assets V1 theme JSON as the source of truth. Record each actual image/video creation separately with true model, prompt, references, parameters and outputs. A draft has `status: "draft"` and `outputs: []`; never register nonexistent files.
- For continuous films, retain the original creation date and one theme; do not split shots into separate themes. Generate derived records/index/Markdown using repository scripts rather than manually maintaining duplicate metadata.
- Before publishing, inspect the upload plan, avoid accidental overwrite or deletion, upload media and theme JSON before the index, then verify remote file sizes. The Hugging Face bucket is public; upload only authorized material.


## 7. Persistent worlds and creative learning

For recurring original worlds, maintain a project World Bible separately from this reusable Skill. Consult the relevant references before designing connected scenes:

- [Visual storytelling](references/visual-storytelling.md)
- [World building](references/world-building.md)
- [Visual consistency](references/visual-consistency.md)
- [Cinematic motion](references/cinematic-motion.md)

Review actual outputs against the brief and record model-specific observations with evidence. Promote only transferable, validated lessons into this Skill; keep story canon, experimental prompts and unverified hypotheses in project records. Do not impose narrative or a shared world on unrelated commissions.

For realistic lifestyle portraits, consult [Portrait photography](references/portrait-photography.md). Treat source-derived techniques as hypotheses until verified on the selected model.
