# kit

A small Claude Code plugin: one skill per job, a plain output style for humans, terse agents for
agent-to-agent work, and a guard against unsafe git commands.

| Part | Name | What it does |
|---|---|---|
| Skill | `/kit:think` | Questions you, researches every affected site, writes `research.md` + `plan.md` to `~/.claude/plans/`, stops for go-ahead |
| Skill | `/kit:build <plan.md>` | Executes a plan task by task, test first, real verification output, then review |
| Skill | `/kit:debug` | Root cause before any fix: hypothesis, history, trace, diagram |
| Skill | `/kit:review` | Adversarial review: prosecutors, a defender, the main agent judges |
| Skill | `/kit:visualize` | A text diagram in chat, or a standalone HTML page when a picture beats text |
| Skill | `/kit:design` | Theme brief to design tokens + design system; palette helper builds contrast-safe colours from one accent, preview page compares token files side by side; exports for web, Tauri, Unity, Godot, Flutter, Qt, TUI |
| Output style | `kit:plain` | Answer first, example or table, no filler |
| Agents | `kit:explorer`, `kit:research`, `kit:reviewer`, `kit:verifier`, `kit:tester`, `kit:implementer` | Search our code (Sonnet), research docs, prior art and known errors outside the repo, review a diff, run checks and return only failures (Haiku), test the app as a user against the plan's Acceptance, implement one big task; fixed terse reports |
| Hook | context-watch | Past 300k tokens (`KIT_CONTEXT_SOFT_LIMIT`), tells Claude once per 100k to finish the task, tick plan.md, updates the plan's Status, then asks: continue here or resume in a new session |
| Hook | git-guard | Blocks `git add -A/./-u/*`, `commit -a/--no-verify/-n/--amend`, `push` (needs `python3`) |

## Install

```bash
claude plugin marketplace add chezzijr/claude-kit
claude plugin install kit@chezzijr-kit
```

Set the output style in `~/.claude/settings.json`: `"outputStyle": "kit:plain"`.

A plugin can't ship a `CLAUDE.md`. The skills expect the rules in `CLAUDE.example.md` (commits,
"before done", session state). Copy it to `~/.claude/CLAUDE.md`, or merge it into yours.

## Workflow

```
let's add defer to the VM               # think starts: questions, research, plan.md
go                                     # build starts: tests first, subagents for big tasks
```

No plan mode: the plan is a file you can read and edit.

## Develop

```bash
claude --plugin-dir .                         # try changes without installing
claude plugin validate .
bash tests/test_git_guard.sh
python3 -m unittest discover tests
```
