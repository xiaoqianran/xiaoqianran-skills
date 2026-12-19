# VideoGen

Use this procedure for CodeBuddy VideoGen operations. Model and mode support must be discovered from the current account and tool schema on the selected node.

1. Use the authenticated interactive tmux session. Discover the current VideoGen tool and its schema; use the actual interactive tool path (ToolSearch followed by DeferExecuteTool when required) and approve only the requested operation.
2. Do not infer model unavailability from noninteractive permission denial. Do not assume restricting CLI tools to `VideoGen` alone exposes the full interactive workflow. Do not bypass user approvals or alter global permissions.
3. Verify the actual model ID and supported mode before submission. Pass the exact schema fields for `first_frame`, `last_frame` or ordered references. Do not pass unsupported fields such as `generate_audio` unless the current schema explicitly supports them.
4. Use the user's requested model, resolution and duration. Do not silently substitute another model. If a hard constraint cannot be met, explain the conflict before paid submission.
5. Start with one request until service-side concurrency has been measured. Use a controlled queue for authorized batches. On `UPSTREAM_BUSY` or uncertain task state, inspect the existing task before retrying; do not blindly resubmit.
6. Preserve the original request, exact parameters, model ID, task identifier, timestamps, output path, actual duration, failures and verifiable credits. Check the actual first frame, action, camera movement, end state and continuity for every shot.

## Historical evidence (not a current capability guarantee)

- Earlier tests verified first-frame mode for two full versions and a paid Kling 4.0 first-frame generation on the then-current node. Artistic quality required a separate review.
- Current model availability, input modes, duration, resolution and schema must always be re-queried before execution.
