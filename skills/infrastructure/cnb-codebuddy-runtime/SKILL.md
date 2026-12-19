---
name: cnb-codebuddy-runtime
description: Single execution entrypoint for authorized CodeBuddy CLI work on CNB Linux through NexusDock. Use for node selection, connection and authentication, persistent terminals, model probes, code tasks, ImageGen, VideoGen, file transfer, verification and diagnostics.
---

# CNB CodeBuddy Runtime

This is the only top-level Skill for executing CodeBuddy work on CNB. It owns the complete execution lifecycle; creative direction and prompt design remain in the calling Skill (for example, `cinematic-director`).

## 1. Select the execution environment

1. Query NexusDock context and select the requested online CNB node. Never hardcode node IDs or process IDs; do not silently move work to a PC or another machine.
2. For project operations, call `workspace_context` with the exact workdir before operating and follow its AGENTS.md instructions.
3. For substantial multi-step work, create and maintain a recoverable Nexus task. Use the selected node's capabilities and actual connected tools.
4. Check CLI availability and current CLI help before relying on flags. Do not assume a historical model ID or tool is still available.

## 2. Establish and verify the connection

Follow [Connection and authentication](references/connection.md) before any CodeBuddy invocation. Use the dedicated persistent tmux terminal for interactive or generation work. Inspect the pane before sending commands; reuse it and do not kill unrelated sessions.

A successful command submission is not proof of execution. Verify a fresh model response or actual tool result. Authentication failures may still return exit code 0; inspect stdout, stderr and exit status. Do not read, copy, print, persist, commit or transfer credentials. Do not change global permissions, sandbox flags or account authorization to bypass a prompt. If authorization is unavailable, stop and ask for normal login/approval.

## 3. Choose the execution procedure

- **Read-only model probe or prompt call:** use the authenticated CNB login shell route. Keep the prompt as a single safely passed argument; do not interpolate user text into shell program source. Use `</dev/null` for noninteractive read-only probes when appropriate.
- **ImageGen:** follow [ImageGen](references/imagegen.md). Use built-in ImageGen, the explicitly requested model and the verified invocation. The narrowly scoped noninteractive `-y` procedure is permitted only for explicitly authorized generation in an isolated creation directory; never generalize it to unrelated tasks.
- **VideoGen:** follow [VideoGen](references/videogen.md). Discover current tools and schemas, use interactive approval where required, and never infer model support from a permission error.
- **Code/project tasks:** explicitly scope the repository/workdir, tools, permissions and acceptance criteria. The default probe is read-only and is not a file-editing agent. Inspect diffs independently and run relevant tests.

## 4. Transfer and technical verification

Follow [Transfer and verification](references/verification.md). Preserve original outputs and record actual model IDs, prompts, input references, parameters, timestamps, output paths, failures and verifiable credits. Separate generation time from transfer time.

For images, verify file existence, nonzero size, decodability and actual dimensions. For videos, inspect metadata with ffprobe and run a full decode check with FFmpeg where available; check first-frame/reference fidelity and audio when relevant. Technical validation does not equal aesthetic approval.

## 5. Safety and reporting

- Keep private credentials, cookies, environment values and temporary signed URLs out of logs, prompts, metadata, Git and public archives.
- Do not upload private assets or publish without authorization. The Daily Assets Hugging Face bucket is public.
- Do not repeat paid generation on uncertain task state. On `UPSTREAM_BUSY` or ambiguous completion, inspect the existing task before retrying.
- Default to one task for VideoGen and unverified services. For ImageGen, independent images may be generated in parallel when authorized: run concurrent calls with isolated output paths and names, inspect every result payload (a call may resolve with an error object), verify files, and retry only failures sequentially on `UPSTREAM_BUSY` or `UPSTREAM_ERROR`. Measure service-side concurrency rather than assuming all models share the same limit.
- Commit and push only when authorized. Preserve unrelated changes and use the repository's contribution conventions.
- Report the actual node, command outcome, sanitized model output, elapsed time, files changed, tests and unverified items. Revalidate after a container restart; historical success is evidence, not proof of current state.

## Reference index

- [Connection and authentication](references/connection.md)
- [ImageGen](references/imagegen.md)
- [VideoGen](references/videogen.md)
- [Transfer and verification](references/verification.md)

- [ImageGen batches](references/batch-queue.md): parallel generation for independent images, sequential fallback queue, isolated logs and conservative resume.
