---
name: build
description: Execute an approved plan.md written by kit:think, task by task, test first, with real verification output. Use when the user says "go", "build it", "implement the plan" after a plan exists, or names a plan.md. Never without an approved plan.
argument-hint: "[path to plan.md]"
---

# build

Build exactly what `$ARGUMENTS` (a plan.md) says. No path given: use the plan written earlier in
this conversation; if there is none, list `ls -t ~/.claude/plans/*/plan.md | head -5` and ask which
one. No approved plan at all: stop and offer `kit:think` instead.

## 0. Start

- Read plan.md and research.md next to it.
- Old-format plan (tasks have `Files:`, a separate `## Affected sites` list, no `## Decisions`):
  use each task's `Files:` as its Sites, and tick the old site boxes along with their task. Before
  you first replace `## Status`, move any decisions in it into a new `## Decisions` section.
- No `## Acceptance` section (older plan): treat it as `none (old plan)`. No `## Later` section:
  add it after `## Out of scope` the first time you need it.
- `git status --short` and `git branch --show-current`. If there are uncommitted changes that are
  not part of this plan, stop and ask: stash, commit first, or continue anyway.
- On `main`/`master` and the plan changes 4+ files: suggest a branch or worktree (`git worktree add ../<repo>-<topic> -b <topic>`).

## Resume (in a new session, after a crash, or after auto-compact)

plan.md is the checkpoint, not the conversation. Re-read plan.md and research.md, then:
1. The first wave with an unticked task is where you are. Ticked tasks are done; don't redo them.
2. `git status --short` and `git diff HEAD --stat`: changes in an unticked task's files mean it was
   half done. Run its verify command. Passes → tick it. Fails → finish it from the current state.
3. Leftover worktrees (`git worktree list`): merge any `done` work as in step 3, remove the rest.

Replace plan.md's `## Status` section after every task, never append (3 to 6 lines: done, next,
open issues). It's what a new session reads instead of this chat. Decisions made during the build
go in `## Decisions`; the task ticks already record what was done.

When the context-watch hook says context is past the soft limit: finish the current task, tick it,
update `## Status`, then tell the user the size and ask: continue here, or start a new session that
resumes this plan. Never stop mid-task. If they pick a new session, start it yourself: OpenCode,
call `kit_handoff` with the plan path (the new chat opens focused); Claude Code, run `claude --bg
--settings '{"worktree":{"bgIsolation":"none"}}' --name "resume: <plan>" "Resume <plan path>"` with
the real path in place of the placeholders, and give the user the `claude attach <id>` line. Claude Code lists it in `claude agents` too, where
`Space` replies and `Enter` attaches. Don't suggest `/compact` or `/clear`: the summary loses detail;
plan.md doesn't.

## 1. Each task (inline mode; delegated mode and waves in step 3)

1. Write the test from "Test first". Run it. Confirm it fails for the expected reason. A test that
   passes before the change tests nothing: fix the test.
2. Make the change. Smallest diff that fixes the root cause. Reuse what exists. No extra features.
   Never weaken, skip or delete a test to make it pass. Edit lint/type config only when the task
   names that change. If the test or config itself is wrong, say why and ask.
3. Run the task's verify command and the tests for the touched area. Show the real output. Short
   output: run it here. Long output (big test suites, noisy builds) and a run under ~4 minutes: send
   `kit:verifier` with `cwd:` and `commands:` (each wrapped in `timeout 240`), and show its report.
4. Tick the task's box in plan.md and stage its files by name (see step 3). In a wave of 2+ tasks,
   do both only after the wave's tests (Waves, step 4).

Commands:
- Wrap tests and builds in `timeout` (for example `timeout 600 cargo test -p vm`) so a hung run
  fails instead of stalling the session.
- Long runs (over ~4 minutes): run them here, in the background, and keep working or wait. Never
  give them to a subagent: subagent cache lives 5 minutes, so a long wait rebuilds its whole
  context. Implementers run only the task's fast, targeted tests, and `kit:verifier` gets only
  runs under ~4 minutes.

## 2. When reality differs from the plan

Stop and tell the user when:
- a step doesn't match the code (file moved, API differs, the fix needs a site the plan doesn't list),
- a test fails for a reason you don't understand after one honest look,
- the change grows past what the plan describes.

Say what you found (`path:line`), and offer: update the plan (small change, you edit plan.md and
continue) or go back to `/kit:think` (design change). Don't improvise new scope.

## 3. Mode: inline or delegated

Decide per task, by size, not by how many tasks the plan has:

Delegate a task to one `kit:implementer` if ANY of these is true; otherwise do it inline (step 1):
- it changes 4+ files,
- it needs 10+ files read that this session hasn't read yet,
- the context-watch hook has warned in this session (past the soft limit).

A fresh agent costs a cold start (system prompt, CLAUDE.md, tools, re-reading the plan and code),
so small tasks are cheaper inline. Delegate when the reading would bloat this session more than the
spawn costs. You still own order, review, ticking boxes, and commits.

Per task, dispatch `Agent` with `subagent_type: kit:implementer` (Claude Code) / the `subagent` tool
with agent `kit:implementer` (OpenCode) and a field-style brief:

```
plan: <abs path to plan.md>
task: <n> <name>
sites: <the task's Sites lines, repo-relative>
test-first: <from plan>
verify: <from plan>
constraints: work only in your current directory; smallest diff; touch only these sites; no commit;
  stop as blocked if the plan is wrong
shared-checkout: <yes when other tasks run in this checkout at the same time, else no>
```

Then check the report yourself: mark the report's `new-files:` with
`git add --intent-to-add -- <new-files>` (untracked files don't show in a diff otherwise), read the
diff (`git diff -- <files> <new-files>`), re-run `verify:`. Only then tick the task in plan.md.
After a task or wave passes its checks, stage its files by name (`git add -- <files>`). The index
is the checkpoint: `git diff` then shows only work not yet checked, never an earlier wave's.
- `status: blocked` → step 2 (talk to the user). `notes:` names a file outside its sites (another
  task's half-done edit broke its build): run that task again after the wave, not a step 2 stop.
- `status: test-passes-before-change` → the test proves nothing or the behaviour already exists.
  Check which; fix the test in plan.md, or tick the task as already done with the evidence.

### Waves (parallel tasks in this checkout)

Each task has a `Wave:`. Run the waves in order; the tasks of one wave run at the same time.
1. Before the wave, check its tasks' Sites share no file. If two do, run those two one after the
   other and tell the user the plan's waves were wrong.
2. `Parallel tests: no` → run the wave's tasks one at a time (wave 1 may use worktrees, below).
3. Otherwise dispatch the wave's delegated tasks in one message (at most 3 implementers; more
   wait for the next batch), with `shared-checkout: yes` added to each brief. While they run, do
   the wave's inline tasks yourself, one at a time. Edit only your own task's Sites.
4. When every task of the wave has reported, check each one as above (diff of its own files,
   its `verify:`), then run the touched area's tests once for the whole wave. Then tick them.
5. One task `blocked`: the others in the wave still finish. Before the wave's tests, take the
   blocked task's partial edits out of the tree (you, not an implementer): save them with
   `git diff -- <its sites> > <plan dir>/blocked-<n>.patch`, then `git restore -- <its changed
   tracked files>` and delete its new files. Settle it (step 2) before the next wave starts.

A plan without `Wave:` lines (older plan): `(independent)` tasks form wave 1, every other task is
its own wave, in order. No `Parallel tests:` line: treat it as `no`. Tasks added during the build
(tester fails, review fixes) get waves after the last one, by the template's wave rules.

### Parallel worktrees (wave 1 only, when tests clash)

Worktrees branch from the last commit, and this build commits only at the end, so they can't see
earlier waves' work. So:
- Use worktrees only for wave 1, only when `Parallel tests: no` and 2+ of its tasks are big
  enough to delegate, and only when the clash is inside the repo (build dir, build lock, a database
  file in the repo). A fixed port or a shared database server clashes across worktrees too: run
  those tasks one at a time.
- Run them from the clean tree checked in step 0, before any other task.
- At most 3 at once, each dispatched with `isolation: "worktree"` in the same message. More than 3:
  next batch after the previous one is merged (they touch different files, so that's safe).
- OpenCode subagents have no worktree isolation: run those tasks one at a time instead.

When a worktree implementer reports `done`, bring its work into this checkout one task at a time:
1. In the worktree, mark its new files by name: `git -C <wt> add --intent-to-add -- <new-files>`.
2. `git -C <wt> diff HEAD --binary > /tmp/<task>.patch` then `git apply --3way /tmp/<task>.patch`.
   `--3way` stages the result; review it with `git diff HEAD -- <files>`.
3. Conflict? Stop parallel work, resolve it with the user, continue the rest one at a time.
4. Re-run the task's `verify:` and the touched area's tests here, after each merge, before the next.
5. Remove the worktree: `git worktree remove --force <wt>` and `git branch -D <its branch>`. Both
   need force because the worktree's work was never committed; it's already in this checkout.

## 4. Finish

Before saying "done":
1. Run the tests, build and lint for every touched area. Send the runs under ~4 minutes to one
   `kit:verifier` (`cwd:`, `commands:` each wrapped in `timeout 240`), run longer ones here in the background. Show the output.
2. Check every task in plan.md is ticked. Untick means not done.
3. Acceptance not `none`: dispatch one `kit:tester` with only `run:` and `scenarios:` copied from
   `## Acceptance`, `explore: yes` only when its `Data:` line is throwaway (otherwise `explore: no`),
   and `evidence-dir: <plan dir>/acceptance/`. Never pass the diff, the tasks or the tests: it
   judges as a user. Then:
   - each `fail` becomes a new plan task whose test first is an automated test reproducing it, built
     like the others; re-run the tester after,
   - the same scenario still fails after 2 fix rounds: stop and ask the user whether the scenario is
     wrong, flaky, or a real bug the plan can't fix,
   - `found` items go to the user, who decides: new task, or out of scope,
   - `cannot-run`: tell the user with the quoted error. Never skip it silently.
4. Run `/kit:review` on the whole diff, once. Every review finds something, so the rounds are capped.
   After it, add `Review: full review done <YYYY-MM-DD>` to `## Decisions`, so a resumed session
   knows the round is used:
   - critical and high: each becomes a new plan task (Sites, test first that reproduces the
     finding, verify), built like the others. Then re-run the checks.
   - medium and low: don't fix now. Add them to plan.md `## Later` and list them in the report;
     the user decides.
   - No second full review. Re-run `/kit:review` only when a fix changed 3+ files or touches auth,
     input handling, secrets or data deletion, and then only on the fix diff (re-run mode in
     kit:review). That run is final: its findings go to the user, not into another fix round.
   - A fix that changes behaviour an Acceptance scenario covers: run the tester again before the
     commit.
5. Commit per CLAUDE.md rules: stage files by name, single-line conventional message, show the
   staged list and message to the user first. Pushing is the user's call.

Report: what changed (files), the verify output, anything skipped and why.
