# ImageGen batches: parallel first, sequential fallback

Independent images are not inherently serial. After connection and model checks, when generation is explicitly authorized and the execution environment exposes ImageGen directly (for example the REPL), submit independent calls concurrently rather than one by one:

- Build one complete prompt per shot, with consistent character/style text where the shots share a world.
- Issue all jobs together with `Promise.all`, each with a unique `output_dir` and `name`, explicit `model`, `resolution` and aspect ratio.
- Inspect every resolved payload for an `{"error":...}` object in addition to catching thrown errors; a completed tool call does not mean an image exists.
- Verify each output file exists, is nonempty, decodes, and record actual dimensions, model and timestamps.
- On `UPSTREAM_BUSY`, `UPSTREAM_ERROR` or an uncertain task state, do not resubmit the whole batch: wait and retry only the failed jobs sequentially, checking existing task identifiers where available.
- Concurrency is model- and service-dependent; measure it instead of assuming all models behave like HY Image 3.5. Do not repeat paid generation blindly.

Observed on 2026-12-16: 5 parallel `hy-image-3.5` calls at 2K 16:9 all completed (2688 x 1536); 5 parallel `kling-image-v4` calls partially returned `UPSTREAM_BUSY` / `UPSTREAM_ERROR` and succeeded after waiting and sequential retries (2720 x 1536).

# Sequential ImageGen queue (CLI fallback)

Use only after connection.md smoke test, current model verification and explicit unattended generation authorization. Prepare one complete single-line prompt per image in a UTF-8 file. Use an independent production directory. From the authenticated idle tmux pane:
```bash
bash /workspace/wk/daily-assets/skills/cnb-codebuddy-runtime/scripts/image-queue.sh /workspace/wk/my-production/prompts.txt /workspace/wk/my-production hy-image-3.5
```
The blocking CLI call finishes before the next begins; no sleep or polling between jobs. Read prompts on FD 3 and redirect CLI stdin from /dev/null to avoid consuming subsequent prompts. Each task has its own numbered directory, prompt, model, stream log, exit status and nanosecond timestamps. A lock prevents concurrent runs in the same directory. Resume with the same immutable prompt list and model: skip only matching successful attempts with a nonempty image; stop on ambiguous or failed attempts for manual inspection. Never blindly repeat paid generation. Do not reorder the prompt list. Inspect actual tool results, decode images, verify dimensions and review visuals separately; file presence is not full validation. Do not publish unless authorized.
Observed on 2026-12-14: original sequential queue generated six images; task 02 ended and task 03 started in the same second. Original stdin-sharing bug was corrected with /dev/null. The reusable script adds locking and stronger resume checks.
