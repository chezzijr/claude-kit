#!/usr/bin/env bash
# Run: bash tests/test_git_guard.sh
guard="$(dirname "$0")/../hooks/git-guard.sh"
fail=0

check() { # expected_exit command
  local want=$1 cmd=$2 got
  jq -n --arg c "$cmd" '{tool_input:{command:$c}}' | bash "$guard" 2>/dev/null
  got=$?
  if [ "$got" != "$want" ]; then echo "FAIL want=$want got=$got: $cmd"; fail=1; fi
}

# blocked
check 2 'git add -A'
check 2 'git add .'
check 2 'git add --all'
check 2 'git add -u'
check 2 'git commit --no-verify -m x'
check 2 'git commit -nm x'
check 2 'git commit --amend'
check 2 'git push'
check 2 'git push origin main'
check 2 'cd x && git add .'
check 2 'git -C repo push'

# allowed
check 0 'git add src/a.rs'
check 0 'git add ./src/a.rs'
check 0 'git commit -m "fix: x"'
check 0 'git status'
check 0 'echo "git push"'
check 0 'grep "git add ." notes.md'
check 0 'git commit -m "fix: handle -n flag"'

[ $fail = 0 ] && echo "all git-guard checks pass"
exit $fail
