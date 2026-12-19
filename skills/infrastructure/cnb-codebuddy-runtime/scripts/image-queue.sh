#!/usr/bin/env bash
# Run only in an authenticated tmux shell after the runtime smoke test.
set -euo pipefail
[[ $# == 3 ]] || { echo "Usage: image-queue.sh PROMPTS_FILE CREATION_DIR IMAGE_MODEL" >&2; exit 2; }
prompts=$(realpath "$1")
mkdir -p "$2"
cd "$2"
[[ "$PWD" == /workspace/wk/* && "$PWD" != /workspace/wk/daily-assets* ]] || { echo "Use an isolated creation directory under /workspace/wk" >&2; exit 2; }
model=$3
main_model=${MAIN_MODEL:-deepseek-v4.1-flash}
exec 9>.queue.lock
flock -n 9 || { echo "Queue already running" >&2; exit 1; }
i=0
has_image() { [[ -n "$(find "$1" -type f \( -iname '*.png' -o -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.webp' \) -size +0c -print -quit)" ]]; }
while IFS= read -r prompt <&3 || [[ -n "$prompt" ]]; do
  [[ -n "$prompt" ]] || continue
  i=$((i+1)); d=$(printf '%02d' "$i"); mkdir -p "$d"
  if [[ -f "$d/started.txt" ]]; then
    if [[ -f "$d/exit.txt" && "$(cat "$d/exit.txt")" == 0 && -f "$d/prompt.txt" && "$(cat "$d/prompt.txt")" == "$prompt" && -f "$d/model.txt" && "$(cat "$d/model.txt")" == "$model" ]] && has_image "$d"; then
      echo "SKIP $d"; continue
    fi
    echo "STOP $d: existing attempt requires inspection; do not blindly retry" >&2; exit 1
  fi
  printf '%s\n' "$prompt" > "$d/prompt.txt"
  printf '%s\n' "$model" > "$d/model.txt"
  (
    cd "$d"
    date -Is > started.txt
    date +%s%N > started_ns.txt
    rc=0
    codebuddy -p -y --model "$main_model" --text-to-image-model "$model" --strict-mcp-config --output-format stream-json -- "仅调用内置 ImageGen 一次，指定 $model，生成一张图片并报告实际路径，不调用 Bash 或其他工具。用户已授权生成。画面：$prompt" </dev/null > run.jsonl 2>&1 || rc=$?
    date +%s%N > ended_ns.txt
    date -Is > ended.txt
    printf '%s\n' "$rc" > exit.txt
  )
  if [[ "$(cat "$d/exit.txt")" != 0 ]] || ! has_image "$d"; then
    echo "STOP $d: inspect actual tool result" >&2; exit 1
  fi
  echo "DONE $d (file present; visual/decode review pending)"
done 3< "$prompts"
