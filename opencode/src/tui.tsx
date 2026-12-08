import { Plugin } from "@opencode/plugin/tui"
import { createSignal } from "solid-js"
import { isHandoffSession } from "./handoff"
import {
  PLANS,
  bar,
  estimateCost,
  money,
  parseGoModels,
  remaining,
  untilReset,
  type GoModel,
  type GoPlan,
} from "./usage"

type Meter = { percent: number; limited: boolean; resetsAt: number }
type Limits = { rolling: Meter; weekly: Meter; monthly: Meter }
type State = {
  limits: Limits | null
  models: GoModel[]
  usage: Record<string, number>
  capsAt: number
  error: string
  capsError: string
  usageError: string
}

const MODELS_URL = "https://opencode.ai/inference/go/v1/models"
// Stats rows carry a providerID; only requests through the Go provider draw on the shared Go meter.
const GO_PROVIDER = "opencode-go"
const PERIOD = 31 * 86_400_000
const FALLBACK = { green: "#8ec07c", amber: "#d79921", red: "#fb4934", accent: "#83a598" }

export default Plugin.define({
  id: "kit.usage",
  async setup(ctx) {
    const directory = () => (ctx.location ?? ctx.data.location.default()).directory
    const plan: GoPlan = PLANS.includes(ctx.options.plan as GoPlan) ? (ctx.options.plan as GoPlan) : "go"
    const text = ctx.theme.text as unknown as {
      base: string
      link?: { base?: string }
      feedback?: { success?: { base?: string }; warning?: { base?: string }; error?: { base?: string } }
    }
    const colors = {
      green: text.feedback?.success?.base ?? FALLBACK.green,
      amber: text.feedback?.warning?.base ?? FALLBACK.amber,
      red: text.feedback?.error?.base ?? FALLBACK.red,
      accent: text.link?.base ?? FALLBACK.accent,
    }
    const [state, setState] = createSignal<State>({
      limits: null,
      models: [],
      usage: {},
      capsAt: 0,
      error: "",
      capsError: "",
      usageError: "",
    })
    const [clock, setClock] = createSignal({ now: Date.now() })
    let cancelled = false
    let pending: ReturnType<typeof setTimeout> | undefined

    const update = (fn: (s: State) => void) =>
      setState((prev) => {
        const next = { ...prev }
        fn(next)
        return next
      })

    async function refreshLimits() {
      try {
        const res = await ctx.client.experimental.usage.limits({ location: { directory: directory() } })
        if (cancelled) return
        const go = res.data?.go ?? null
        update((s) => {
          s.limits = go
          s.error = go ? "" : "no Go allowance"
        })
      } catch (err) {
        if (cancelled) return
        update((s) => {
          s.error = err instanceof Error ? err.message : String(err)
        })
      }
    }

    async function refreshModels() {
      try {
        const res = await fetch(MODELS_URL, { signal: AbortSignal.timeout(5000) })
        if (!res.ok) throw new Error(`model list HTTP ${res.status}`)
        const models = parseGoModels(await res.json(), plan)
        if (cancelled) return
        update((s) => {
          s.models = models
          s.capsAt = Date.now()
          s.capsError = models.length ? "" : "model list had no paid models"
        })
      } catch (err) {
        if (cancelled) return
        update((s) => {
          s.capsError = err instanceof Error ? err.message : String(err)
        })
      }
    }

    // The Go API exposes one shared meter, not per-model spend. Local token counts split that
    // meter across models; list prices make the split independent of how many requests each took.
    async function refreshUsage() {
      // Prices not loaded yet: skip rather than record empty usage; the next tick or step retries.
      if (state().models.length === 0) return
      try {
        const to = Date.now()
        const reset = state().limits?.monthly.resetsAt
        const from = (reset ?? to) - PERIOD
        const stats = await ctx.client.experimental.session.stats({ from, to, tools: "none" })
        if (cancelled) return
        const prices = new Map(state().models.map((m) => [m.id, m.price]))
        const usage: Record<string, number> = {}
        for (const row of stats.models) {
          if (row.model.providerID !== GO_PROVIDER) continue
          const price = prices.get(row.model.id)
          if (!price) continue
          const cost = estimateCost(row.tokens, price)
          // Stats may split one model across rows (per variant); accumulate, don't overwrite.
          if (cost > 0) usage[row.model.id] = (usage[row.model.id] ?? 0) + cost
        }
        update((s) => {
          s.usage = usage
          s.usageError = ""
        })
      } catch (err) {
        if (cancelled) return
        update((s) => {
          s.usageError = err instanceof Error ? err.message : String(err)
        })
      }
    }

    async function refreshAll() {
      await refreshLimits()
      await refreshUsage()
    }

    void (async () => {
      await Promise.all([refreshLimits(), refreshModels()])
      await refreshUsage()
    })()

    const offStep = ctx.data.on("session.step.ended", () => {
      // Usage lands a moment after the step ends; one delayed read is enough.
      clearTimeout(pending)
      pending = setTimeout(() => void refreshAll(), 1500)
    })
    // The server tool cannot drive the TUI; its new session is marked, and this focuses it.
    // Children and forks inherit the parent's metadata, so only a root session counts.
    const offHandoff = ctx.data.on("session.created", (event) => {
      if (event.data.parentID || !isHandoffSession(event.data.metadata)) return
      const sessionID = event.data.sessionID
      if (!ctx.ui.tabs.focus(sessionID)) ctx.ui.router.navigate({ type: "session", sessionID })
    })
    const timers = [
      setInterval(() => setClock({ now: Date.now() }), 30_000),
      setInterval(() => void refreshAll(), 120_000),
      // Caps change rarely; refetch an hour after the last one.
      setInterval(() => {
        if (Date.now() - state().capsAt >= 3_600_000) void refreshModels()
      }, 600_000),
    ]

    const base = () => text.base

    function meterColor(m: Meter, left: number): string {
      if (m.limited) return colors.red
      if (left > 50) return colors.green
      if (left > 20) return colors.amber
      return colors.red
    }

    function meter(label: string, m: Meter, showReset: boolean) {
      const left = remaining(m.percent)
      const color = meterColor(m, left)
      return (
        <box flexDirection="row" gap={1}>
          <text fg={base()}>{label}</text>
          <text fg={color}>{bar(left)}</text>
          <text fg={color}>{Math.round(left)}%</text>
          {showReset ? <text fg={base()}>({untilReset(m.resetsAt, clock().now)})</text> : null}
        </box>
      )
    }

    function models(): GoModel[] {
      return [...state().models].sort((a, b) => b.cap - a.cap || a.name.localeCompare(b.name))
    }

    function modelRow(m: GoModel, selected: string | undefined) {
      const used = state().usage[m.id] ?? 0
      const pct = m.cap > 0 ? (used / m.cap) * 100 : 0
      const percent = pct === 0 ? "0%" : pct >= 10 ? `${Math.round(pct)}%` : `${pct.toFixed(1)}%`
      const raw = m.name.length > 14 ? `${m.name.slice(0, 13)}…` : m.name
      const label = `${selected === m.id ? "▸ " : "  "}${raw.padEnd(14)}`
      return (
        <text fg={selected === m.id ? colors.accent : base()}>
          {label}
          {money(used).padStart(6)}
          {percent.padStart(5)}
          {money(m.cap - used).padStart(6)}
        </text>
      )
    }

    function compactMeter(m: Meter) {
      const left = remaining(m.percent)
      return (
        <text wrapMode="none" fg={meterColor(m, left)}>
          {`5h ${bar(left)} ${Math.round(left)}% (${untilReset(m.resetsAt, clock().now)})`}
        </text>
      )
    }

    function Status() {
      return (
        <box flexDirection="row" gap={1}>
          {state().limits ? (
            <>
              {compactMeter(state().limits!.rolling)}
              {state().error ? <text fg={colors.amber}>(stale)</text> : null}
            </>
          ) : (
            <text fg={colors.red}>{state().error ? `Go: ${state().error}` : "Go: loading…"}</text>
          )}
        </box>
      )
    }

    function Sidebar() {
      // Only a Go-provider session draws on these caps; other providers' same-id rows stay unmarked.
      const current = ctx.ui.model.current()
      const selected = current?.providerID === GO_PROVIDER ? current?.modelID : undefined
      return (
        <box flexDirection="column">
          <text fg={base()}>Go usage</text>
          {state().limits ? (
            <box flexDirection="column">
              {meter("5h", state().limits!.rolling, true)}
              {meter("wk", state().limits!.weekly, false)}
              {meter("mo", state().limits!.monthly, false)}
              {state().error ? <text fg={colors.amber}>stale: {state().error}</text> : null}
            </box>
          ) : (
            <text fg={colors.red}>{state().error || "loading…"}</text>
          )}
          <box paddingTop={1} flexDirection="column">
            <text fg={base()}>{"model".padEnd(16)}{"used".padStart(6)}{"%".padStart(5)}{"left".padStart(6)}</text>
            {state().capsError ? <text fg={colors.amber}>{state().capsError}</text> : null}
            {state().models.length > 0 ? (
              models().map((m) => modelRow(m, selected))
            ) : state().capsError ? null : (
              <text fg={base()}>loading…</text>
            )}
            {state().usageError ? (
              <text fg={colors.amber}>usage: {state().usageError}</text>
            ) : (
              <text fg={base()}>est. from local tokens</text>
            )}
          </box>
        </box>
      )
    }

    const claims = [
      ctx.ui.slot({ append: "prompt.footer.status", render: () => <Status /> }),
      ctx.ui.slot({ append: "sidebar.content", render: () => <Sidebar /> }),
    ]

    return () => {
      cancelled = true
      offStep()
      offHandoff()
      clearTimeout(pending)
      for (const t of timers) clearInterval(t)
      for (const off of claims) off()
    }
  },
})
