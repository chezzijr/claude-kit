import { describe, expect, test } from "bun:test"
import { fileURLToPath } from "node:url"
import plugin, { contextStep, findPython, guardShell } from "../src/index"
import { handoffPath, handoffPrompt, isHandoffSession, shouldFocusHandoff } from "../src/handoff"
import { chmodSync, mkdtempSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { basename } from "node:path"

const repo = fileURLToPath(new URL("../..", import.meta.url)).replace(/\/$/, "")

// Records what setup() registers, shaped like the parts of the plugin Context we use.
function fakeCtx() {
  const skills: any[] = []
  const agents = new Map<string, any>()
  const hooks: Record<string, Function> = {}
  const subscriptions: any[] = []
  const tools: any[] = []
  const created: any[] = []
  const prompts: any[] = []
  const ctx: any = {
    location: { directory: process.cwd() },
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
      transform: async (cb: (e: any) => void) => {
        cb({ add: (t: any) => tools.push(t) })
        return { dispose: async () => {} }
      },
    },
    session: {
      get: async ({ sessionID }: any) => ({
        id: sessionID,
        agent: "build",
        model: { providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "high" },
      }),
      create: async (input: any) => {
        created.push(input)
        return { id: "new1", title: input.title }
      },
      prompt: async (input: any) => prompts.push(input),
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
  return { ctx, skills, agents, hooks, subscriptions, tools, created, prompts }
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

describe("findPython", () => {
  const bin = (shims: Record<string, number>) => {
    const dir = mkdtempSync(`${tmpdir()}/kit-python-`)
    for (const [name, code] of Object.entries(shims)) {
      writeFileSync(`${dir}/${name}`, `#!/bin/sh\nexit ${code}\n`)
      chmodSync(`${dir}/${name}`, 0o755)
    }
    return { PATH: dir }
  }

  test("skips a python that exists but fails, like the Microsoft Store stub", () => {
    expect(findPython(bin({ python3: 49, python: 49, py: 0 }))).toBe("py")
    expect(findPython(bin({ python: 0 }))).toBe("python")
  })

  test("says so when none works", () => {
    expect(() => findPython(bin({}))).toThrow(/no working Python 3/)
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
    await contextStep(ctx, step("w1", 409_990))
    expect(notes).toHaveLength(1)
    expect(notes[0].sessionID).toBe("w1")
    expect(notes[0].text).toContain("410k")
    expect(notes[0].text).toContain("~/.config/opencode/plans")
    expect(notes[0].resume).toBe(false)
    await contextStep(ctx, step("w1", 430_000))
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
    expect(agents.get("kit:research").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "high" })
    expect(agents.get("kit:tester").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "high" })
    expect(agents.get("kit:verifier").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "low" })
    expect(agents.get("kit:implementer").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash" })
    expect(agents.get("kit:reviewer").model).toEqual({ providerID: "opencode-go", id: "deepseek-v4.1-flash" })
  })
})

describe("handoff", () => {
  function planFile() {
    const dir = mkdtempSync(`${tmpdir()}/kit-handoff-`)
    const plan = `${dir}/plan.md`
    writeFileSync(plan, "# plan\n")
    return { plan, topic: basename(dir), dir }
  }

  test("handoff sessions are marked in metadata", () => {
    expect(isHandoffSession({ "kit.handoff": "/p/plan.md" })).toBe(true)
    expect(isHandoffSession({})).toBe(false)
    expect(isHandoffSession(undefined)).toBe(false)
  })

  test("only a root handoff session takes focus", () => {
    const metadata = { "kit.handoff": "/p/plan.md" }
    expect(shouldFocusHandoff({ metadata })).toBe(true)
    expect(shouldFocusHandoff({ metadata, parentID: "parent" })).toBe(false)
    expect(shouldFocusHandoff({ metadata: {} })).toBe(false)
  })

  test("plan and note paths get the right first prompt", () => {
    expect(handoffPrompt("/p/plan.md")).toContain("Resume the plan")
    expect(handoffPrompt("/p/notes.md")).toContain("handoff note")
  })

  test("creates a fresh session and starts it on the plan", async () => {
    const { ctx, tools, created, prompts } = fakeCtx()
    await plugin.setup(ctx)
    const tool = tools.find((t) => t.name === "kit_handoff")
    expect(tool).toBeDefined()

    const { plan, topic } = planFile()
    const result = await tool.execute({ plan, note: "Keep the API stable." }, { sessionID: "s1" })

    expect(created[0]).toEqual({
      title: `kit: ${topic}`,
      metadata: { "kit.handoff": plan },
      agent: "build",
      model: { providerID: "opencode-go", id: "deepseek-v4.1-flash", variant: "high" },
    })
    expect(prompts[0].sessionID).toBe("new1")
    expect(prompts[0].delivery).toBe("queue")
    expect(prompts[0].text).toContain(plan)
    expect(prompts[0].text).toContain("Keep the API stable.")
    expect(result.content).toContain(`kit: ${topic}`)
    expect(result.content).toContain("new1")
  })

  test("resolves absolute, ~ and relative plan paths", () => {
    expect(handoffPath("/abs/plan.md", "/work")).toBe("/abs/plan.md")
    expect(handoffPath("~/notes.md", "/work", "/home/u")).toBe("/home/u/notes.md")
    expect(handoffPath("plan.md", "/work")).toBe("/work/plan.md")
  })

  test("resolves a relative plan path against the project", async () => {
    const { ctx, tools, created } = fakeCtx()
    const { plan, dir } = planFile()
    ctx.location = { directory: dir }
    await plugin.setup(ctx)
    const tool = tools.find((t) => t.name === "kit_handoff")

    await tool.execute({ plan: "plan.md" }, { sessionID: "s1" })
    expect(created[0].metadata["kit.handoff"]).toBe(plan)
  })

  test("refuses a plan that does not exist", async () => {
    const { ctx, tools, created } = fakeCtx()
    await plugin.setup(ctx)
    const tool = tools.find((t) => t.name === "kit_handoff")

    await expect(tool.execute({ plan: "/nope/plan.md" }, { sessionID: "s1" })).rejects.toThrow(/plan not found/)
    expect(created).toHaveLength(0)
  })
})
