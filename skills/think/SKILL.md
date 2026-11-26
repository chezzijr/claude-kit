---
name: think
description: Plan, brainstorm, or discuss a design before any code. Questions the user until the problem is clear, researches the codebase, writes research.md and plan.md to ~/.claude/plans/, then stops for go-ahead. Use for "let's plan", "let's discuss", "how should we build X", "brainstorm", a new feature, a non-trivial fix, or a ticket.
argument-hint: "[idea, ticket, or question]"
---

# think

Turn an idea into a plan that `kit:build` can execute. You never write production code here.
No plan mode: the plan is a file.

Input: `$ARGUMENTS` (may be empty: then ask for the idea in one or two sentences).

## 0. Context (silently, before the first question)

- `git status --short`, `git log --oneline -15`, project `CLAUDE.md`.
- `ls -t ~/.claude/plans | head`. If a plan for the same topic exists, ask: extend it, replace it,
  or build it as is.
- Small and clear request (one file, obvious fix)? Say so and offer to skip the plan. Don't force
  the process on a one-line change.
- Greenfield (no existing code to change) or docs-only work? Use light mode: research.md has only
  Constraints and Open questions, and docs tasks use an `rg` check as their test first.

## 1. Question the user (one topic at a time)

- Ask with `AskUserQuestion` (Claude Code) / `question` (OpenCode) whenever the answer has 2 to 4 likely options (most questions do):
  recommended option first, labelled `(Recommended)`, each option's description says the trade-off.
  The user can always pick "Other" and type. Up to 4 independent questions per call.
- Plain-text questions only for open answers ("describe the feature"). Still give your best guess.
- Ask only what the code can't answer. Look it up instead of asking.
- Stop asking once goal, scope, constraints and "done means..." are clear. For an app with users,
  "done means" is 3 to 8 acceptance scenarios from the user's view ("open /login, enter a wrong
  password → see 'Wrong password', stay on the page"). Agree them with the user before any code.

Push back, once, when you see:
- **YAGNI**: a feature, config or abstraction nobody needs yet. Offer the smaller version.
- **Mixed scope**: 3+ subsystems at once. Split, and plan the first part only.
- **Duplication**: the repo already has most of it. Cite `path:line` and ask why not extend it.
- **Wrong premise**: the request contradicts the code or docs. Show the evidence.

## 2. Research

Write `~/.claude/plans/<YYYY-MM-DD>-<topic>/research.md`:

```
# <topic>: research
## What exists      path:line facts that matter
## Affected sites   EVERY place the change touches. See below.
## Constraints      versions, APIs (checked against docs), performance, compatibility
## Open questions   anything still unknown, and how to settle it
```

research.md holds checked facts only. The user's answers from step 1 go in plan.md `## Decisions`.

**Affected sites is the most important section** (skip it in light mode). Plans fail review when
they fix one site and miss its siblings. Find them all:
- every caller of each function you will change (`rg -n "<symbol>\b"`),
- every place with the same pattern or the same root cause, written differently,
- tests, docs, configs, and other platforms or backends that mirror the code.

List each site as `path:line | why it's affected | change needed`, and write the search commands
you ran. For broad searches, send `kit:explorer` subagents with a field-style brief (`question:`,
`scope:`, `return: path:line | fact`). Check API and library behaviour in the docs, not from memory.
For library or API behaviour, and for "how do others solve this?", send `kit:research` (`question:`,
`kind: docs|prior-art`, `context:` versions, `return:`). `kit:explorer` stays for our own code.

## 3. Agree the design

Show the user, short:
- the design in one paragraph of plain words,
- trade-offs you accepted (2 to 4 bullets),
- what's out of scope.

Ask: "Write the plan? (yes / no / change X)". Wait for a clear yes. On "change X", go back to the
relevant question.

## 4. Write plan.md

Write `~/.claude/plans/<YYYY-MM-DD>-<topic>/plan.md` from `references/plan-template.md`. Group
related changes into few tasks: every task costs a test cycle, and a delegated one a fresh agent.
Never estimate in human time (days, weeks); an agent does a "week" of human work in one session. Put
every research site into one task's `Sites:` line (or Out of scope with a reason). Give each task a
`Wave:` by the template's rules, and fill `Parallel tests:` after checking how the tests run (shared
database, fixed port, build lock). Put the step 1
answers into `## Decisions`, and the agreed scenarios into `## Acceptance` (or `none (<reason>)`). Then check it against the template's self-check list and fix what fails before showing it.

Never `git add` or commit plan files. They live outside the repo by design.

## 5. Hand off

End with:

> Plan: `<path>/plan.md`. Say "go" to build it here.

If this session is already past ~300k tokens (status line yellow), suggest building in a fresh
session instead: `/kit:build <path>/plan.md` there. Big tasks are built by subagents, so this
session stays small either way.
