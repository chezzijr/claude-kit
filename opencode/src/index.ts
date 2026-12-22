import type { Agent, Plugin, Skill } from "@opencode/plugin"
import { spawn, spawnSync } from "node:child_process"
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs"
import { basename, dirname } from "node:path"
import { fileURLToPath } from "node:url"
import { HANDOFF_KEY, handoffPath, handoffPrompt } from "./handoff"

// The plugin reads the Claude Code kit files in place, so skills/ and agents/ stay one source.
const repo = fileURLToPath(new URL("../..", import.meta.url)).replace(/\/$/, "")

// Claude Code resolves the agents' `model: sonnet/haiku` frontmatter itself; OpenCode maps kit
// roles onto Go-meter models instead. The team runs deepseek-v4.1-flash only: it is 9-13x cheaper
// at list price than glm/kimi and carries the largest usable cap ($100/mo), while scoring at or
// above them on coding boards. Every role, research included, runs it through the Go meter.
const GO_MODELS: Record<string, { providerID: string; id: string }> = {
  explorer: { providerID: "opencode-go", id: "deepseek-v4.1-flash" },
  research: { providerID: "opencode-go", id: "deepseek-v4.1-flash" },
  implementer: { providerID: "opencode-go", id: "deepseek-v4.1-flash" },
  tester: { providerID: "opencode-go", id: "deepseek-v4.1-flash" },
  verifier: { providerID: "opencode-go", id: "deepseek-v4.1-flash" },
  reviewer: { providerID: "opencode-go", id: "deepseek-v4.1-flash" },
}

// Kit frontmatter is flat `key: value` lines, so no YAML parser is needed.
export function readFrontmatter(text: string): { data: Record<string, string>; body: string } {
  const m = text.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/)
  if (!m) return { data: {}, body: text.trim() }
  const data: Record<string, string> = {}
  for (const line of m[1].split("\n")) {
    const i = line.indexOf(":")
    if (i < 1) continue
    data[line.slice(0, i).trim()] = line.slice(i + 1).trim().replace(/^(["'])(.*)\1$/, "$2")
  }
  return { data, body: m[2].trim() }
}

function names(dir: string, file: (name: string) => string): string[] {
  return readdirSync(`${repo}/${dir}`).filter((n) => existsSync(file(n))).sort()
}

export function loadSkills(): Skill.Info[] {
  const file = (n: string) => `${repo}/skills/${n}/SKILL.md`
  return names("skills", file).map((name) => {
    const { data, body } = readFrontmatter(readFileSync(file(name), "utf8"))
    // Claude Code substitutes these in SKILL.md; OpenCode does not, and skills take no arguments.
    // Plans belong to the OpenCode config dir on this side, not ~/.claude/plans.
    const content = body
      .replaceAll("${CLAUDE_SKILL_DIR}", `${repo}/skills/${name}`)
      .replaceAll("`$ARGUMENTS`", "the user's message")
      .replaceAll("$ARGUMENTS", "the user's message")
      .replaceAll("~/.claude/plans", "~/.config/opencode/plans")
    return { id: `kit:${name}`, name, description: data.description, path: file(name), content } as unknown as Skill.Info
  })
}

type AgentDef = Pick<Agent.Info, "id" | "name" | "description" | "mode" | "system" | "model" | "permissions">

export function loadAgents(): AgentDef[] {
  const file = (n: string) => `${repo}/agents/${n}`
  return names("agents", file).filter((n) => n.endsWith(".md")).map((n) => {
    const { data, body } = readFrontmatter(readFileSync(file(n), "utf8"))
    const name = data.name ?? n.slice(0, -3)
    const target = GO_MODELS[name]
    const blocked = (data.disallowedTools ?? "").split(",").map((t) => t.trim())
    return {
      id: `kit:${name}`,
      name,
      description: data.description,
      mode: "subagent",
      system: body,
      model: target ? { providerID: target.providerID, id: target.id, ...(data.effort ? { variant: data.effort } : {}) } : undefined,
      permissions: blocked.includes("Edit") || blocked.includes("Write")
        ? [{ action: "edit", resource: "*", effect: "deny" }]
        : [],
    } as unknown as AgentDef
  })
}

// Same lookup as hooks/run.sh: Windows often has no `python3`, or only a Microsoft Store stub that fails.
export function findPython(env: NodeJS.ProcessEnv = process.env): string {
  const found = ["python3", "python", "py"].find((p) => spawnSync(p, ["-I", "-c", ""], { env }).status === 0)
  if (!found) throw new Error("kit hooks: no working Python 3 found (tried python3, python, py)")
  return found
}

let python: string | undefined

// Both hooks stay Python so Claude Code and OpenCode share one implementation of each rule.
// `env` lets the OpenCode caller redirect Claude-specific defaults (plans dir) per hook run.
export function runHook(script: string, payload: unknown, env: Record<string, string> = {}): Promise<{ code: number; stdout: string; stderr: string }> {
  return new Promise((resolve, reject) => {
    const p = spawn((python ??= findPython()), ["-I", `${repo}/hooks/${script}`], { env: { ...process.env, ...env } })
    let stdout = ""
    let stderr = ""
    p.stdout.on("data", (d) => (stdout += d))
    p.stderr.on("data", (d) => (stderr += d))
    p.on("error", reject)
    p.on("close", (code) => resolve({ code: code ?? -1, stdout, stderr }))
    p.stdin.end(JSON.stringify(payload))
  })
}

type ShellEvent = { tool: string; input: unknown }

export async function guardShell(event: ShellEvent): Promise<void> {
  if (event.tool !== "shell") return
  const command = (event.input as { command?: unknown } | undefined)?.command
  if (typeof command !== "string") return
  const r = await runHook("git_guard.py", { tool_input: { command } })
  if (r.code === 2) throw new Error(r.stderr.trim())
  // A guard that crashed must not let the command through unseen.
  if (r.code !== 0) throw new Error(`git-guard failed (exit ${r.code}): ${r.stderr.trim()}`)
}

type StepEnded = { sessionID: string; tokens: { input: number; cache: { read: number; write: number } } }

export async function contextStep(ctx: Pick<Plugin.Context, "session">, data: StepEnded): Promise<void> {
  const session = await ctx.session.get({ sessionID: data.sessionID })
  if (session.parentID) return // subagent session: its context isn't ours
  const tokens = data.tokens.input + data.tokens.cache.read + data.tokens.cache.write
  // The handoff notice must point OpenCode users at the OpenCode plans dir, not ~/.claude/plans.
  const r = await runHook("context_watch.py", { session_id: data.sessionID, tokens, hook_event_name: "PostToolUse" }, { KIT_PLANS_DIR: "~/.config/opencode/plans" })
  if (!r.stdout.trim()) return
  const text = JSON.parse(r.stdout).hookSpecificOutput.additionalContext
  // resume: false queues the notice for the next turn instead of starting one, like Claude's additionalContext.
  await ctx.session.synthetic({ sessionID: data.sessionID, text, resume: false })
}

type Evaluation = { agent?: string; action: string; effect: string; message?: string }

// User config rules (for example `"edit": "ask"`) are appended after an agent's own rules and the last
// match wins, so the deny rule alone does not keep read-only agents read-only.
export function readOnlyGuard(ids: Set<string>) {
  return (e: Evaluation) => {
    if (e.action !== "edit" || !e.agent || !ids.has(e.agent)) return
    e.effect = "deny"
    e.message = `${e.agent} is read-only: report the change instead of making it.`
  }
}

const plugin: Plugin.Plugin = {
  id: "kit",
  async setup(ctx) {
    await ctx.tool.hook("execute.before", guardShell)
    await ctx.tool.transform((editor) =>
      editor.add({
        name: "kit_handoff",
        description:
          "Start a fresh session that resumes a plan file or handoff note. Use at the context soft limit when a plan.md is active, or when the user asks to hand off to a new chat.",
        input: {
          type: "object",
          properties: {
            plan: { type: "string", description: "Absolute path to plan.md or a handoff note to resume." },
            note: { type: "string", description: "Extra instruction for the new session." },
          },
          required: ["plan"],
          additionalProperties: false,
        },
        async execute(input: unknown, context: { sessionID: string }) {
          const { plan: raw, note } = input as { plan: string; note?: string }
          // The skills show paths with ~, and a model may pass a path relative to the project.
          const plan = handoffPath(raw, ctx.location.directory)
          if (!existsSync(plan) || !statSync(plan).isFile()) throw new Error(`handoff: plan not found: ${plan}`)
          // Every plan file is called plan.md; the topic directory is the useful title.
          const file = basename(plan)
          const title = `kit: ${file === "plan.md" ? basename(dirname(plan)) : file}`
          // A new session starts on the defaults, not the caller's choices; keep the current model/agent.
          const source = await ctx.session.get({ sessionID: context.sessionID })
          const created = await ctx.session.create({
            title,
            metadata: { [HANDOFF_KEY]: plan },
            agent: source.agent,
            model: source.model,
          })
          await ctx.session.prompt({ sessionID: created.id, text: handoffPrompt(plan, note), delivery: "queue" })
          // The TUI part focuses the new session; a headless run just gets the id back.
          return { content: `Started ${created.title ?? created.id} (${created.id}). Continue there.` }
        },
      }),
    )
    const stop = new AbortController()
    const steps = ctx.event.subscribe({ types: ["session.step.ended"], signal: stop.signal })
    void (async () => {
      for await (const e of steps) {
        // A status hint must never break the session, so log and keep watching.
        await contextStep(ctx, e.data).catch((err) => console.error("kit context-watch:", err))
      }
    })()
    const skills = loadSkills()
    const agents = loadAgents()
    await ctx.skill.transform((editor) => skills.forEach((s) => editor.add(s)))
    // update() on a missing ID creates the agent from OpenCode's defaults; our rules go last so they win.
    await ctx.agent.transform((editor) =>
      agents.forEach((def) =>
        editor.update(def.id, (a) => {
          a.name = def.name
          a.description = def.description
          a.mode = def.mode
          a.system = def.system
          if (def.model) a.model = def.model
          a.permissions.push(...def.permissions)
        }),
      ),
    )
    const readOnly = new Set(agents.filter((a) => a.permissions.some((p) => p.action === "edit" && p.effect === "deny")).map((a) => a.id))
    await ctx.permission.hook("evaluate", readOnlyGuard(readOnly))
    return () => stop.abort()
  },
}

export default plugin
