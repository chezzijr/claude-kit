#!/usr/bin/env bash
# Run: bash tests/test_git_guard.sh
guard="$(dirname "$0")/../hooks/git_guard.py"
fail=0

check() { # expected_exit command
  local want=$1 cmd=$2 got
  jq -n --arg c "$cmd" '{tool_input:{command:$c}}' | python3 -I "$guard" 2>/dev/null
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
# bypasses found in review (G1, G2)
check 2 '"git" push'
check 2 '\\git push'
check 2 'command git push'
check 2 'sudo git push'
check 2 'true & git push'
check 2 '(git push)'
check 2 'echo $(git push)'
check 2 'if true; then git push; fi'
check 2 'git add "."'
check 2 'git commit -am x'
check 2 'git commit --all -m x'
check 2 'git add --no-ignore-removal'
check 2 'git add *'
check 2 'git add --al'
check 2 'git add --up'
check 2 'git commit --amen'
check 2 'git commit --no-verif -m x'
check 2 'git -c core.hooksPath=/dev/null commit -m x'
check 2 'git --git-dir .git push'
check 2 $'git status\ngit push'

# allowed
check 0 'git add src/a.rs'
check 0 'git add ./src/a.rs'
check 0 'git commit -m "fix: x"'
check 0 'git status'
check 0 'echo "git push"'
check 0 'grep "git add ." notes.md'
check 0 'git commit -m "fix: handle -n flag"'
# false positives found in review (G3)
check 0 $'git commit -m "$(cat <<\'EOF\'\nfix: git push is now blocked\nEOF\n)"'
check 0 $'cat > notes.md <<EOF\ngit add .\nEOF'
check 0 'git commit -mn'
check 0 'git add -p src/a.rs'
check 0 'git commit -m x --author "A <a@b.c>"'
check 0 'git -c user.name=x commit -m y'
check 0 'git log --all --oneline'
check 0 'git -C ../wt add --intent-to-add -- src/new.rs'
check 0 'git -C ../wt diff HEAD --binary > /tmp/t1.patch && git apply --3way /tmp/t1.patch'

# Windows names and paths
check 2 'git.exe push'
check 2 'GIT push'
check 2 '/usr/bin/git push'
check 0 'digit push'

# PowerShell: backslash is a plain character, backtick is the escape
check_ps() { # expected_exit command
  local want=$1 cmd=$2 got
  jq -n --arg c "$cmd" '{tool_name:"PowerShell",tool_input:{command:$c}}' | python3 -I "$guard" 2>/dev/null
  got=$?
  if [ "$got" != "$want" ]; then echo "FAIL ps want=$want got=$got: $cmd"; fail=1; fi
}
check_ps 2 'git push'
check_ps 2 'cd C:\repo\; git push'
check_ps 2 'cd "C:\repo\"; git push'
check_ps 2 '& "C:\Program Files\Git\cmd\git.exe" push'
check_ps 2 'C:\Git\cmd\git.exe push'
check_ps 2 $'git add `\n-A'
check_ps 2 $'git add `\r\n-A'
check_ps 2 'if ($ok) { git push }'
check_ps 2 'if ($ok) {git push}'
check_ps 2 $'git commit -m @\'\nfix: don\'t crash\n\'@; git push'
check_ps 0 $'git commit -m @\'\nfix: don\'t crash; git push\n\'@'
check_ps 0 'git add C:\repo\src\a.rs'
check_ps 0 'Write-Output "git push"'
check_ps 0 'git commit -m "fix: x"'
check_ps 0 'git show stash@{0}'
# found in review: quotes, ${var} and ref@{n} must not hide the rest of the command
check_ps 2 $'git commit -m \'fix: rename `foo`\'; git push'
check_ps 2 $'git commit -m \'fix `foo`\' --no-verify'
check_ps 0 $'git commit -m \'fix `a`\' -m \'guard; git push `b`\''
check_ps 2 'git -C ${repo} push'
check_ps 2 'git -C ${env:REPO} add -A'
check_ps 2 'git commit -m ${msg} --no-verify'
check_ps 2 'git commit --fixup HEAD@{1} -a'
check_ps 2 'git commit -m "say `"hi`" {x}"; git push'
check_ps 0 'git commit -m "say `"hi`"; {git push}"'
check_ps 2 $'git commit -m \'don\'\'t\'; git push'

[ $fail = 0 ] && echo "all git-guard checks pass"
exit $fail
