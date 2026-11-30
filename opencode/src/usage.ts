export type Price = { input: number; cacheRead: number; cacheWrite: number; output: number }
export type GoModel = { id: string; name: string; cap: number; price: Price }
export type GoPlan = "go" | "go-plus" | "go-teams"

export const PLANS: readonly GoPlan[] = ["go", "go-plus", "go-teams"]

export function remaining(percent: number): number {
  return Math.max(0, Math.min(100, 100 - percent))
}

export function bar(percent: number, width = 8): string {
  const filled = Math.round((Math.max(0, Math.min(100, percent)) * width) / 100)
  return "█".repeat(filled) + "░".repeat(width - filled)
}

export function untilReset(at: number, now = Date.now()): string {
  const diff = at - now
  if (!Number.isFinite(diff) || diff <= 0) return "now"
  const hours = Math.floor(diff / 3_600_000)
  if (hours >= 24) return `${Math.floor(hours / 24)}d${hours % 24}h`
  const minutes = Math.floor((diff % 3_600_000) / 60_000)
  return hours > 0 ? `${hours}h${String(minutes).padStart(2, "0")}m` : `${minutes}m`
}

export function money(value: number): string {
  const n = Math.max(0, value)
  if (n === 0) return "$0"
  if (n >= 10) return Number.isInteger(n) ? `$${n}` : `$${n.toFixed(1)}`
  if (n >= 1) return `$${n.toFixed(1).replace(/\.0$/, "")}`
  // Sub-cent estimates right after a reset would render as "$0.0"; show a clean zero.
  if (n < 0.01) return "$0"
  return `$${n.toFixed(2).replace(/0$/, "")}`
}

export type Tokens = { input: number; output: number; reasoning: number; cache: { read: number; write: number } }

/** List-price cost of a token bundle, used only to split the Go meter across models. */
export function estimateCost(tokens: Tokens, price: Price): number {
  return (
    (tokens.input * price.input +
      tokens.cache.read * price.cacheRead +
      tokens.cache.write * price.cacheWrite +
      (tokens.output + tokens.reasoning) * price.output) /
    1_000_000
  )
}

/** Reads the public Go model list: paid chat models with their monthly cap and list price. */
export function parseGoModels(input: unknown, plan: GoPlan = "go"): GoModel[] {
  const data = (input as { data?: unknown } | null)?.data
  if (!Array.isArray(data)) return []
  const out: GoModel[] = []
  for (const raw of data) {
    const m = raw as {
      id?: unknown
      name?: unknown
      type?: unknown
      go?: { monthly_usage?: Record<string, unknown> }
      cost?: {
        text?: {
          input?: { price?: unknown; cache?: { read?: unknown; write?: unknown } }
          output?: { price?: unknown }
        }
      }
    }
    if (m?.type !== "chat") continue
    const cap = Number(m.go?.monthly_usage?.[plan] ?? 0)
    if (!Number.isFinite(cap) || cap <= 0) continue
    const input = Number(m.cost?.text?.input?.price ?? 0)
    out.push({
      id: String(m.id),
      name: String(m.name ?? m.id),
      cap,
      price: {
        input,
        cacheRead: Number(m.cost?.text?.input?.cache?.read ?? 0),
        cacheWrite: cacheWritePrice(m.cost?.text?.input?.cache?.write, input),
        output: Number(m.cost?.text?.output?.price ?? 0),
      },
    })
  }
  return out
}

// Catalogs list cache-write as a flat price, TTL tiers, or not at all; the input price is the floor.
function cacheWritePrice(write: unknown, input: number): number {
  if (typeof write === "number" && Number.isFinite(write)) return write
  if (write && typeof write === "object") {
    const tiers = Object.values(write).filter((v): v is number => typeof v === "number" && Number.isFinite(v))
    if (tiers.length > 0) return Math.min(...tiers)
  }
  return input
}
