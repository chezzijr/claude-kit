---
name: build
description: Execute a plan.md written by kit:think, task by task, test first, with real verification output. Start it in a fresh session.
argument-hint: "[path to plan.md]"
disable-model-invocation: true
---

# build

Build exactly what `$ARGUMENTS` (a plan.md) says. If no path is given, list
`ls -t ~/.claude/plans/*/plan.md | head -5` and ask which one.

## 0. Start

- Read plan.md and research.md next to it.
- `git status --short` and `git branch --show-current`. If there are uncommitted changes that are
  not part of this plan, stop and ask: stash, commit first, or continue anyway.
- On `main`/`master` with 4+ tasks: suggest a branch or worktree (`git worktree add ../<repo>-<topic> -b <topic>`).

## 1. Each task, in order

1. Write the test from "Test first". Run it. Confirm it fails for the expected reason. A test that
   passes before the change tests nothing: fix the test.
2. Make the change. Smallest diff that fixes the root cause. Reuse what exists. No extra features.
3. Run the task's verify command and the tests for the touched area. Show the real output.
4. Tick the task's box (and its affected sites) in plan.md.

Commands:
- Wrap tests and builds in `timeout` (for example `timeout 600 cargo test -p vm`) so a hung run
  fails instead of stalling the session.
- Long runs (several minutes): run them in the background and keep working, or wait. Never run
  them inside a subagent: subagent cache lives 5 minutes, so a long wait rebuilds its whole context.

## 2. When reality differs from the plan

Stop and tell the user when:
- a step doesn't match the code (file moved, API differs, the fix needs a site the plan doesn't list),
- a test fails for a reason you don't understand after one honest look,
- the change grows past what the plan describes.

Say what you found (`path:line`), and offer: update the plan (small change, you edit plan.md and
continue) or go back to `/kit:think` (design change). Don't improvise new scope.

## 3. Subagents

Only for tasks marked `(independent)` that touch different files. Brief them in field style:
`task:`, `files:`, `test-first:`, `verify:`, `return: diff summary + verify output`. Review their diff
yourself before ticking the box.

## 4. Finish

Before saying "done":
1. Run the tests, build and lint for every touched area. Show the output.
2. Check every affected site in plan.md is ticked. Untick means not done.
3. Run `/kit:review` on the diff. Fix critical and high findings, re-run the checks.
4. Commit per CLAUDE.md rules: stage files by name, single-line conventional message, show the
   staged list and message to the user first. Pushing is the user's call.

Report: what changed (files), the verify output, anything skipped and why.
