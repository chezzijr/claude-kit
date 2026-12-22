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
| Hook | context-watch | Past 400k tokens (`KIT_CONTEXT_SOFT_LIMIT`), tells Claude once per 100k to finish the task, tick plan.md, update the plan's Status, then start a new session without asking if the user approved the plan: OpenCode `kit_handoff` focuses a fresh chat, Claude Code runs `claude --bg`. With no plan.md, it offers a handoff note and asks |
| Tool | `kit_handoff` (OpenCode) | Creates a fresh session seeded with "resume plan.md", tags it, and the TUI focuses it |
| Hook | git-guard | Blocks `git add -A/./-u/*`, `commit -a/--no-verify/-n/--amend`, `push` (needs Python 3) |

## Install

```bash
claude plugin marketplace add chezzijr/claude-kit
claude plugin install kit@chezzijr-kit
```

Set the output style in `~/.claude/settings.json`: `"outputStyle": "kit:plain"`.

Also set `"autoCompactWindow": 500000` there. The default auto-compact runs near 367k tokens, before
the kit's 400k limit, so without it the session compacts before the handoff.

On Windows the hooks need Git Bash and Python 3. This is not tested on a real Windows machine.

A plugin can't ship a `CLAUDE.md`. The skills expect the rules in `CLAUDE.example.md` (commits,
"before done", session state). Copy it to `~/.claude/CLAUDE.md`, or merge it into yours.

## OpenCode

`opencode/` is an OpenCode V2 plugin that loads the same skills, agents, hooks and style. It needs
OpenCode 2.x, Python 3 (the hooks) and `bun`.

```bash
git clone https://github.com/chezzijr/claude-kit ~/claude-kit
cd ~/claude-kit/opencode && bun install
```

Add to `~/.config/opencode/opencode.jsonc` (use your clone's absolute path):

```jsonc
{
  "plugins": ["/home/you/claude-kit/opencode"],
  "instructions": ["/home/you/claude-kit/output-styles/plain.md"]
}
```

| Claude Code | OpenCode |
|---|---|
| `/kit:think` | `@kit:think` (skills take no arguments; the rest of your message is the input) |
| subagent `kit:explorer` | subagent `kit:explorer`; every kit role, research included, maps to `deepseek-v4.1-flash` through the Go meter (9-13x cheaper than glm/kimi, $100/month cap) |
| git-guard, context-watch hooks | the plugin runs the same `hooks/*.py` |
| new session: `claude --bg`; reach it with `claude agents` or `claude attach <id>` | `kit_handoff`; the new chat opens focused |
| output style `kit:plain` | the `instructions` entry above |

Past the soft limit, with an approved plan.md being built, the new session starts by itself. OpenCode's `kit_handoff` sends the resume
prompt at creation, so the new chat is already working when it opens. Claude Code runs `claude --bg`
with `worktree.bgIsolation: none` for that session, so it edits the same checkout; `claude agents`
marks it "Needs input", where `Space` replies and `Enter` attaches, and `claude attach <id>` also
works. Ask for Claude Desktop to get a `claude://code/new` link opened instead: it fills in the
prompt, you confirm the folder, and you may need to press Enter.

Kit plan files live in `~/.config/opencode/plans/` under OpenCode: the plugin rewrites
`~/.claude/plans` to it in skill text and the context-watch handoff notice. If you copied
`CLAUDE.example.md` into `~/.config/opencode/AGENTS.md`, point its plan-path lines at the
same directory.

The plugin also adds OpenCode Go usage: the prompt footer shows the 5-hour remaining bar, and the
session sidebar shows all three windows plus every paid Go chat model with used dollars, percent of
its monthly cap, and dollars left. The Go API only reports one shared meter, so per-model dollars are
an estimate from local token counts at list price; the bars are the authoritative server values.
It reads the server's usage limits and the public Go model list (cached for an hour).
Caps default to the Go plan; on Go Plus or Go Teams, pass `options: {"plan": "go-plus"}` (or
`"go-teams"`) with the object form of the `plugins` entry.
A TUI part is discovered when the background service starts, so run `opencode service restart` once
after adding or updating the plugin.

OpenCode reads `~/.claude/CLAUDE.md` when `~/.config/opencode/AGENTS.md` does not exist.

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
cd opencode && bun test && bunx tsc --noEmit  # OpenCode plugin
```

## License

MIT, see [LICENSE](LICENSE).
