# <topic>: plan

Research: `./research.md`. Date: <YYYY-MM-DD>. Repo: `<absolute path>`, branch `<branch>`.

## Goal
<one or two sentences: what changes for the user, and how we know it works>

## Acceptance
Run: `<command, URL or entry point that starts the app locally>`
Data: <how the app starts with throwaway data (temp DB, fresh data dir, seed script), or
shared (<reason>). kit:tester explores (double submit, junk input) only on throwaway data>
1. <user action> → <what the user sees>
2. ...
<3 to 8 scenarios from the user's view, agreed with the user. Or: none (<reason>), for example a
library, a refactor with no visible change, or docs only. kit:build hands this section, and only
this section, to kit:tester>

## Decisions
<what the user decided and why, one line each. build adds decisions made while building>

## Tasks
A task is one unit one test can check. Changes to the same file or module that one test checks are
one task, not several. One task is fine; more than 6 usually means over-splitting. Size is files and
tests touched, never hours or days.

Waves: build runs the tasks of one wave at the same time, in this checkout, and the waves in order.
Put two tasks in the same wave only when all of these hold:
- their Sites share no file,
- neither needs the other's result (a function, type, file or config the other adds or changes),
- neither changes a shared generated file (lockfile, package manifest, migration number, snapshot),
- they aren't in the same compile unit when the language builds a whole unit at once (Rust crate,
  Go package, TypeScript project, Java module): one task's half-done edit breaks the other's build.
Different files alone is not enough. When unsure, use the next wave.

Parallel tests: <yes | no (<reason>)>. `no` when two test runs at once clash (same database, port,
build lock or temp dir). Then build runs a wave's tasks one at a time, or in worktrees when the
clash is inside the repo (build dir, lock, database file).

### Task 1: <name>
- Wave: <n>
- Sites: `path:line` | <change> (one site per line; a new file is `path (new)`)
- Test first: <the test, the command, and the failure you expect before the change>
- Change: <what to do, concretely; name functions, not "update the logic">
- Verify: `<command>` → <expected output>
- [ ] done

### Task 2: ...

## Status
<3 to 6 lines: done, next, open issues. kit:build replaces this after every task, never appends>

## Out of scope
<things discussed and deliberately left out>

## Later
<medium and low review findings that build did not fix, one line each with path:line. The user
decides: new plan, or drop>


## Risks
<what could go wrong, and how the build notices it>

---
Self-check before showing the plan (fix anything that fails):
- [ ] Every affected site in research.md is in one task's Sites, or in Out of scope with a reason.
- [ ] Acceptance has a Run line and 3 to 8 user scenarios, or none with a reason.
- [ ] Every task has a test-first line and a verify command with the expected result.
- [ ] No task says "update", "handle" or "refactor" without naming what exactly.
- [ ] No two tasks could merge without making their test unclear. If they could, merge them.
- [ ] Every task has a Wave. No two tasks in one wave share a file or need each other's result.
- [ ] The Parallel tests line says yes or no with a reason.
- [ ] No time estimates in human days or weeks.
- [ ] Paths and APIs were checked against the code or docs, not guessed.
- [ ] Nothing is planned that the user did not agree to.
