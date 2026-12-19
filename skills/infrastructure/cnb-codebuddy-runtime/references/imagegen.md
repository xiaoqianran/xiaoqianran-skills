# ImageGen

Use CodeBuddy's built-in ImageGen, not code drawing or a substitute model. First complete the connection smoke test in [Connection and authentication](connection.md), then execute in the same verified tmux session.

1. Use an independent creation directory under `/workspace/wk`. Preserve prompt, requested model, reference images, dimensions and timestamps.
2. Use the explicitly requested image model. For HY Image 3.5 use `hy-image-3.5`; the main model is separate (verified `deepseek-v4.1-flash`). Query current model availability rather than assuming the historical ID remains enabled.
3. For explicitly authorized unattended generation in an isolated creation directory, use the verified command below. `-p` selects noninteractive mode; `-y` bypasses ordinary permission prompts for this process only. Do not use `-y` for unrelated tasks or without authorization. Keep strict MCP configuration; do not set `CODEBUDDY_IS_SANDBOX` or change global permissions.
   ```bash
   codebuddy -p -y --model deepseek-v4.1-flash \
     --text-to-image-model hy-image-3.5 \
     --strict-mcp-config --output-format stream-json -- \
     '仅调用内置 ImageGen 一次，指定 hy-image-3.5，生成一张图片并报告实际路径，不调用 Bash 或其他工具。'
   ```
4. If unattended authorization is absent, use interactive tmux and approve only the requested ImageGen call. Inspect actual tool arguments. Respect credits. Do not restrict `--tools` to `ToolSearch,DeferExecuteTool,REPL`: that combination hid ImageGen in testing. `--allowedTools` alone did not resolve noninteractive approval.
5. Verify actual output file exists, is nonempty, decodes as an image, and record actual dimensions and model evidence. Exit code 0 alone is insufficient. Measure generation and transfer separately.
6. Return a preview using Nexus `view_image` or an authorized file transfer. When archiving is requested or agreed, follow repository `AGENTS.md` and `docs/archive.md`. Group related images into a theme, preserve prompts and metadata, run `push-day`, and verify remote sizes. The HF bucket is public; never upload credentials or private assets.

## Verification evidence (2026-12-14, CNB chutianqiuer)

- Interactive tmux single approval: ImageGen succeeded in 19.4 s.
- Noninteractive `--allowedTools` alone: permission denied.
- `-p -y` with restricted `--tools`: ImageGen discovery failed.
- `-p -y` with default tools and strict MCP: successful single ImageGen call, explicit `hy-image-3.5`, PNG 1776 x 1296, 3,652,852 bytes; CLI wall time 27.719 s, reported duration 25.485 s. PNG header verified; transfer and HF archive not tested.

For multiple independent images, prefer parallel generation when authorized and the execution environment exposes ImageGen directly: issue independent calls together (for example with `Promise.all` in the REPL), each with its own `output_dir` and `name`, explicit model, resolution and aspect ratio. Inspect every returned payload, not only thrown errors, because a call may resolve with an `{"error":...}` object; verify each file and retry only failed jobs. HY Image 3.5 completed 5 concurrent 2K 16:9 images in one batch on 2026-12-16; do not assume identical concurrency for other models. On `UPSTREAM_BUSY`, `UPSTREAM_ERROR` or when a resumable CLI workflow is needed, wait and retry failed jobs sequentially or use the [Sequential ImageGen queue](batch-queue.md).

## Parallel evidence (2026-12-16, CNB)

- Built-in ImageGen via REPL `Promise.all`: 5 parallel `hy-image-3.5` calls (2K, 16:9) all completed; PNG 2688 x 1536, about 4.7–5.0 MB each.
- 5 parallel `kling-image-v4` calls: one completed immediately, two returned `UPSTREAM_BUSY` and two returned `UPSTREAM_ERROR`; after waiting, sequential retries all completed at 2720 x 1536. Parallel capacity is service-side and time-dependent; inspect results and retry only failed jobs rather than resubmitting the whole batch.
