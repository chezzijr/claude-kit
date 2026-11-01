#!/usr/bin/env bash
# PreToolUse(Bash) guard: blocks git commands that stage everything, skip checks,
# rewrite commits, or publish. Exit 2 + stderr = blocked, Claude sees the message.
# ponytail: word splitting, not a shell parser. Quoted text is blanked first, so
# `echo "git push"` passes; exotic forms (eval, aliases) are not caught.

cmd=$(jq -r '.tool_input.command // empty')
[ -z "$cmd" ] && exit 0

# Blank quoted strings so their contents can't match.
stripped=$(printf '%s' "$cmd" | sed -E "s/\"([^\"\\\\]|\\\\.)*\"/Q/g; s/'[^']*'/Q/g")

block() { echo "git-guard: blocked \`$1\`. $2" >&2; exit 2; }

# Split into simple commands on && || ; | and newlines.
while IFS= read -r seg; do
  read -ra w <<<"$seg"
  i=0
  while [[ ${w[i]} == *=* && ${w[i]} != -* ]]; do ((i++)); done   # VAR=x prefixes
  [[ ${w[i]} == git ]] || continue
  ((i++))
  while [[ ${w[i]} == -* ]]; do                                    # git -C dir / -c k=v
    [[ ${w[i]} == -C || ${w[i]} == -c ]] && ((i++))
    ((i++))
  done
  sub=${w[i]}; args=("${w[@]:i+1}")
  case $sub in
    push)
      block "git push" "Publishing is the user's call: tell them the branch is ready and let them push." ;;
    add)
      for a in "${args[@]}"; do
        if [[ $a == --all || $a == --update || $a == . || $a == ./ || $a == :/ || $a =~ ^-[a-zA-Z]*[Au] ]]; then
          block "git add $a" "Stage files by name: git add path/to/file (check git status for what changed)."
        fi
      done ;;
    commit)
      for a in "${args[@]}"; do
        if [[ $a == --no-verify || $a =~ ^-[a-zA-Z]*n[a-zA-Z]*$ ]]; then
          block "git commit $a" "Don't skip hooks. If a hook fails, show the user the failure."
        fi
        if [[ $a == --amend ]]; then
          block "git commit --amend" "Make a new commit instead; amending can rewrite pushed history."
        fi
      done ;;
  esac
done < <(printf '%s\n' "$stripped" | sed -E 's/(&&|\|\||;|\|)/\n/g')

exit 0
