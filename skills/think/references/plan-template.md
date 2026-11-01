# <topic>: plan

Research: `./research.md`. Date: <YYYY-MM-DD>. Repo: `<absolute path>`, branch `<branch>`.

## Goal
<one or two sentences: what changes for the user, and how we know it works>

## Affected sites
Copied from research.md. `build` ticks each one when handled.
- [ ] `path:line` | <change>
- [ ] ...

## Tasks
Each task is small enough to finish and verify in one go. Mark a task `(independent)` only when it
touches files no other task touches and needs no other task's result: build runs those first, in
parallel worktrees. Order the rest so each task builds on the one before.

### Task 1: <name>
- Files: `path`, `path`
- Test first: <the test, the command, and the failure you expect before the change>
- Change: <what to do, concretely; name functions, not "update the logic">
- Verify: `<command>` → <expected output>
- [ ] done

### Task 2: ...

## Status
<kit:build keeps this current: done, next, open issues, decisions made while building>

## Out of scope
<things discussed and deliberately left out>

## Risks
<what could go wrong, and how the build notices it>

---
Self-check before showing the plan (fix anything that fails):
- [ ] Every affected site in research.md appears above, or is listed in out of scope with a reason.
- [ ] Every task has a test-first line and a verify command with the expected result.
- [ ] No task says "update", "handle" or "refactor" without naming what exactly.
- [ ] Paths and APIs were checked against the code or docs, not guessed.
- [ ] Nothing is planned that the user did not agree to.
