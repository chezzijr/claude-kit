import { describe, expect, test } from "bun:test"
import { fileURLToPath } from "node:url"
import plugin, { contextStep, guardShell } from "../src/index"
import { mkdtempSync } from "node:fs"
import { tmpdir } from "node:os"

const repo = fileURLToPath(new URL("../..", import.meta.url)).replace(/\/$/, "")

// Records what setup() registers, shaped like the parts of the plugin Context we use.
function fakeCtx() {
  const skills: any[] = []
  const agents = new Map<string, any>()
  const hooks: Record<string, Function> = {}
  const subscriptions: any[] = []
  const ctx: any = {
    permission: {
      hook: async (name: string, cb: Function) => {
        hooks[`permission.${name}`] = cb
        return { dispose: async () => {} }
      },
    },
    tool: {
      hook: async (name: string, cb: Function) => {
        hooks[name] = cb
        return { dispose: async () => {} }
      },
    },
    event: {
      subscribe: (options: any) => {
        subscriptions.push(options)
        return (async function* () {})()
      },
    },
    skill: {
      transform: async (cb: (e: any) => void) => {
        cb({ add: (s: any) => skills.push(s) })
        return { dispose: async () => {} }
      },
    },
    agent: {
      transform: async (cb: (e: any) => void) => {
        cb({
          update: (id: string, fn: (a: any) => void) => {
            const a = agents.get(id) ?? { id, name: id, mode: "primary", hidden: false, permissions: [] }
            fn(a)
            agents.set(id, a)
          },
        })
        return { dispose: async () => {} }
      },
    },
  }
  return { ctx, skills, agents, hooks, subscriptions }
}

function shellEvent(command: string, tool = "shell") {
  return { tool, input: { command }, sessionID: "s1", agent: "build", messageID: "m1", id: "c1", codemode: false } as any
}

describe("read-only agents", () => {
  test("edits by a read-only kit agent are denied even when config says ask", async () => {
    const { ctx, hooks } = fakeCtx()
    await plugin.setup(ctx)
    const evaluate = hooks["permission.evaluate"]
    const ev = (agent: string, action: string, effect: string) => ({ sessionID: "s1", agent, action, resources: ["a.txt"], effect }) as any

    const explorerEdit = ev("kit:explorer", "edit", "ask")
    await evaluate(explorerEdit)
    expect(explorerEdit.effect).toBe("deny")
    expect(explorerEdit.message).toContain("read-only")

    const implementerEdit = ev("kit:implementer", "edit", "allow")
    await evaluate(implementerEdit)
    expect(implementerEdit.effect).toBe("allow")

    const explorerRead = ev("kit:explorer", "read", "allow")
    await evaluate(explorerRead)
    expect(explorerRead.effect).toBe("allow")
  })
})

describe("git-guard", () => {
  test("setup registers the shell guard and the step subscription", async () => {
    const { ctx, hooks, subscriptions } = fakeCtx()
    await plugin.setup(ctx)
    expect(typeof hooks["execute.before"]).toBe("function")
    expect(subscriptions[0].types).toEqual(["session.step.ended"])
  })

  test("blocks git push with the hook's message", async () => {
    await expect(guardShell(shellEvent("git push"))).rejects.toThrow(/^git-guard: blocked `git push`/)
  })

  test("allows git status", async () => {
    await expect(guardShell(shellEvent("git status"))).resolves.toBeUndefined()
  })

  test("ignores other tools", async () => {
    await expect(guardShell(shellEvent("git push", "read"))).resolves.toBeUndefined()
  })
})

describe("context-watch", () => {
  process.env.CLAUDE_PLUGIN_DATA = mkdtempSync(`${tmpdir()}/kit-test-`)

  function sessionCtx(parentID?: string) {
    const notes: any[] = []
    const ctx: any = {
      session: {
        get: async ({ sessionID }: any) => ({ id: sessionID, parentID }),
        synthetic: async (input: any) => notes.push(input),
      },
    }
    return { ctx, notes }
  }
  const step = (sessionID: string, read: number) => ({
    sessionID,
    tokens: { input: 10, output: 5, reasoning: 0, cache: { read, write: 0 } },
  }) as any

  test("warns once per band past the soft limit", async () => {
    const { ctx, notes } = sessionCtx()
    await contextStep(ctx, step("w1", 309_990))
    expect(notes).toHaveLength(1)
    expect(notes[0].sessionID).toBe("w1")
    expect(notes[0].text).toContain("310k")
    expect(notes[0].text).toContain("~/.config/opencode/plans")
    expect(notes[0].resume).toBe(false)
    await contextStep(ctx, step("w1", 330_000))
    expect(notes).toHaveLength(1)
  })

  test("stays quiet below the limit", async () => {
    const { ctx, notes } = sessionCtx()
    await contextStep(ctx, step("w2", 100_000))
    expect(notes).toHaveLength(0)
  })

  test("skips subagent sessions", async () => {
    const { ctx, notes } = sessionCtx("parent")
    await contextStep(ctx, step("w3", 500_000))
    expect(notes).toHaveLength(0)
  })
})

describe("skills and agents", () => {
  test("registers the six skills as kit:<name> with Claude-only variables replaced", async () => {
    const { ctx, skills } = fakeCtx()
    await plugin.setup(ctx)
    expect(skills.map((s) => s.id).sort()).toEqual(
      ["kit:build", "kit:debug", "kit:design", "kit:review", "kit:think", "kit:visualize"],
    )
    for (const s of skills) {
      expect(s.path).toBe(`${repo}/skills/${s.name}/SKILL.md`)
      expect(s.description.length).toBeGreaterThan(20)
      expect(s.content.startsWith("---")).toBe(false)
      expect(s.content).not.toContain("$ARGUMENTS")
      expect(s.content).not.toContain("${CLAUDE_SKILL_DIR}")
      expect(s.content).not.toContain("~/.claude/plans")
    }
    expect(skills.find((s) => s.id === "kit:think").content).toContain("~/.config/opencode/plans")
    const design = skills.find((s) => s.id === "kit:design")
    expect(design.content).toContain(`${repo}/skills/design/scripts/tokens.py`)
  })

  test("registers the six agents as kit:<name> subagents", async () => {
    const { ctx, agents } = fakeCtx()
    await plugin.setup(ctx)
    expect([...agents.keys()].sort()).toEqual(
      ["kit:explorer", "kit:implementer", "kit:research", "kit:reviewer", "kit:tester", "kit:verifier"],
    )
    const denyEdit = { action: "edit", resource: "*", effect: "deny" }
    for (const a of agents.values()) {
      expect(a.mode).toBe("subagent")
      expect(a.description.length).toBeGreaterThan(20)
      const body = (await Bun.file(`${repo}/agents/${a.id.slice(4)}.md`).text()).split(/^---$/m).slice(2).join("---").trim()
      expect(a.system).toBe(body)
      if (a.id === "kit:implementer") expect(a.permissions).not.toContainEqual(denyEdit)
      else expect(a.permissions.at(-1)).toEqual(denyEdit)
    }
    expect(agents.get("kit:explorer").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "low" })
    expect(agents.get("kit:research").model).toEqual({ providerID: "opencode", id: "deepseek-v4.1-flash-free", variant: "high" })
    expect(agents.get("kit:tester").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "high" })
    expect(agents.get("kit:verifier").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "low" })
    expect(agents.get("kit:implementer").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash" })
    expect(agents.get("kit:reviewer").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash" })
  })
})
