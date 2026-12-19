# Transfer and verification

## Transfer

- Use an authorized private R2 native signature or another verified transfer channel when transferring GPT Image originals to CNB. Never copy credentials or temporary signed URLs into logs, prompts, metadata or Git.
- Verify SHA-256, file presence and dimensions after transfer. Prefer atomic writes and skip identical existing files. Measure upload and download time separately from generation.
- Reuse an existing transfer script only after inspecting its current implementation and confirming that it preserves integrity checks, atomic output and duplicate handling.
- Do not route through R2 when the source and destination already share an authorized native transfer path that is faster and verifiable.

## Image verification

- Confirm the exact output path exists, file size is nonzero, the file decodes, and actual pixel dimensions match the recorded result.
- Inspect the actual image for subject identity, composition, anatomy, materials, lighting, text, references and requested changes. Do not treat a successful process exit as proof of a valid image.

## Video verification

- Use ffprobe to inspect actual container, codecs, duration, frame rate, resolution and audio streams.
- Run a full FFmpeg decode check when available. Review visual continuity, first-frame fidelity, motion, deformation, pacing and audio when relevant.
- Distinguish technical validity from aesthetic approval. Label unreviewed outputs honestly.

## Archive handoff

- Follow the Daily Assets repository's current `AGENTS.md` and `docs/archive.md`.
- Keep the theme JSON as the source of truth. Record actual prompts, models, parameters, references and outputs; never register nonexistent files.
- Upload only when requested or already agreed. The Hugging Face bucket is public; verify remote file sizes after upload.
