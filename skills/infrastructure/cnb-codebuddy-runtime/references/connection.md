# Connection and authentication

Use this procedure before any CodeBuddy invocation. Do not start with a bare noninteractive Nexus CLI call: it may lack CNB authentication and shell initialization.

1. Query Nexus context, select the requested online node, verify CLI availability and tmux. Never hardcode node IDs or process IDs.
2. Default to a dedicated persistent tmux session. Reuse it across Nexus calls; never kill unrelated sessions.
   ```bash
   tmux has-session -t daily-assets-codebuddy 2>/dev/null ||
     tmux new-session -d -s daily-assets-codebuddy -c /workspace/wk/daily-assets
   tmux capture-pane -p -t daily-assets-codebuddy:0.0 -S -30
   ```
3. Inspect the pane before sending commands. If busy, wait rather than interrupting. Send literal commands then Enter separately. Explicitly cd because login shell initialization may override the initial directory.
   ```bash
   tmux send-keys -t daily-assets-codebuddy:0.0 -l "cd /workspace/wk/daily-assets && codebuddy -p --model deepseek-v4.1-flash --tools '' --strict-mcp-config --no-session-persistence --max-turns 1 '只回复 CODEBUDDY_OK'"
   tmux send-keys -t daily-assets-codebuddy:0.0 Enter
   tmux capture-pane -p -t daily-assets-codebuddy:0.0 -S -30
   ```
4. Poll for a fresh actual CODEBUDDY_OK response (not the echoed prompt or an older response). Only then run downstream tasks in the same terminal. Do not treat successful send-keys as task completion.
5. If authentication fails, prefer normal authorized CNB terminal initialization/login. If an existing authorized CodeBuddy process is available, reuse its environment locally on the same node and account; never print, persist, commit or transfer credentials. If no authorized environment exists, request normal login. tmux alone does not establish authentication. MODEL_NOT_IN_LIST requires an account-supported model.
6. Keep the session alive after work. Record actual elapsed time, result and blockers. Never change global permissions or credentials.

## Verified on cnb-chutianqiuer

- 2026-12-14: bare Nexus noninteractive CLI returned Authentication required. Authorized process environment reuse with deepseek-v4.1-flash returned CODEBUDDY_OK in 3.237 s; default hy4-preview returned MODEL_NOT_IN_LIST.
- 2026-12-14: tmux 3.4 installed. Created daily-assets-codebuddy, verified command execution, then received actual CODEBUDDY_OK using the command above without manually copying credentials. Session retained. Persistence across CNB container restarts is not guaranteed.
