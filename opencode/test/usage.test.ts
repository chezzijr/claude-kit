import { describe, expect, test } from "bun:test"
import { bar, estimateCost, money, parseGoModels, remaining, untilReset } from "../src/usage"

describe("remaining", () => {
  test("turns used percent into remaining percent", () => {
    expect(remaining(0)).toBe(100)
    expect(remaining(30)).toBe(70)
    expect(remaining(100)).toBe(0)
  })

  test("clamps outside 0..100", () => {
    expect(remaining(-5)).toBe(100)
    expect(remaining(120)).toBe(0)
  })
})

describe("bar", () => {
  test("fills from the left", () => {
    expect(bar(0)).toBe("░░░░░░░░")
    expect(bar(50)).toBe("████░░░░")
    expect(bar(100)).toBe("████████")
  })

  test("rounds to the nearest cell", () => {
    expect(bar(99)).toBe("████████")
    expect(bar(1)).toBe("░░░░░░░░")
  })
})

describe("untilReset", () => {
  const now = Date.UTC(2026, 10, 29, 8, 0, 0)

  test("minutes and hours", () => {
    expect(untilReset(now + 45 * 60_000, now)).toBe("45m")
    expect(untilReset(now + 90 * 60_000, now)).toBe("1h30m")
  })

  test("days past 24h", () => {
    expect(untilReset(now + (2 * 24 + 3) * 3_600_000, now)).toBe("2d3h")
  })

  test("past or missing reset is now", () => {
    expect(untilReset(now - 1, now)).toBe("now")
    expect(untilReset(0, now)).toBe("now")
  })
})

describe("parseGoModels", () => {
  test("keeps paid chat models and drops free, non-chat and junk", () => {
    const models = parseGoModels({
      data: [
        { id: "glm-5.3", name: "GLM-5.3", type: "chat", go: { monthly_usage: { go: 200 } } },
        { id: "free", name: "Free", type: "chat", go: { monthly_usage: { go: 0 } } },
        { id: "embed", name: "Embed", type: "embedding", go: { monthly_usage: { go: 10 } } },
        { id: "broken", name: "Broken", type: "chat" },
      ],
    })
    expect(models).toEqual([
      {
        id: "glm-5.3",
        name: "GLM-5.3",
        cap: 200,
        price: { input: 0, cacheRead: 0, cacheWrite: 0, output: 0 },
      },
    ])
  })

  test("returns an empty list for a bad payload", () => {
    expect(parseGoModels(null)).toEqual([])
    expect(parseGoModels({ data: "nope" })).toEqual([])
  })

  test("reads the cap for the selected plan", () => {
    const payload = {
      data: [
        { id: "hy3", name: "Hy3", type: "chat", go: { monthly_usage: { go: 60, "go-plus": 240 } } },
      ],
    }
    expect(parseGoModels(payload)[0].cap).toBe(60)
    expect(parseGoModels(payload, "go-plus")[0].cap).toBe(240)
  })

  test("carries the list price", () => {
    const payload = {
      data: [
        {
          id: "deepseek-v4.1-flash",
          name: "DeepSeek",
          type: "chat",
          go: { monthly_usage: { go: 100 } },
          cost: { text: { input: { price: 0.15, cache: { read: 0.003 } }, output: { price: 0.6 } } },
        },
      ],
    }
    expect(parseGoModels(payload)[0].price).toEqual({ input: 0.15, cacheRead: 0.003, cacheWrite: 0.15, output: 0.6 })
  })

  test("carries the cache-write price: flat number, cheapest TTL tier, or the input price", () => {
    const payload = {
      data: [
        { id: "kimi-k3", name: "Kimi K3", type: "chat", go: { monthly_usage: { go: 15 } },
          cost: { text: { input: { price: 3, cache: { read: 0.3, write: 3 } }, output: { price: 15 } } } },
        { id: "gpt-6-luna", name: "Luna", type: "chat", go: { monthly_usage: { go: 15 } },
          cost: { text: { input: { price: 0.1, cache: { read: 0.01, write: { "30m": 0.125, "12h": 0.25 } } }, output: { price: 0.5 } } } },
      ],
    }
    expect(parseGoModels(payload)[0].price.cacheWrite).toBe(3)
    expect(parseGoModels(payload)[1].price.cacheWrite).toBe(0.125)
  })
})

describe("estimateCost", () => {
  test("prices input, cache reads, cache writes and output with reasoning", () => {
    const price = { input: 0.15, cacheRead: 0.003, cacheWrite: 0.19, output: 0.6 }
    const tokens = { input: 1_000_000, output: 500_000, reasoning: 500_000, cache: { read: 10_000_000, write: 0 } }
    expect(estimateCost(tokens, price)).toBeCloseTo(0.15 + 0.03 + 0.6)
  })

  test("prices cache writes", () => {
    const price = { input: 0.15, cacheRead: 0.003, cacheWrite: 0.19, output: 0.6 }
    const tokens = { input: 0, output: 0, reasoning: 0, cache: { read: 0, write: 2_000_000 } }
    expect(estimateCost(tokens, price)).toBeCloseTo(0.38)
  })

  test("is zero for free tokens", () => {
    expect(estimateCost({ input: 0, output: 0, reasoning: 0, cache: { read: 0, write: 0 } }, { input: 1, cacheRead: 1, cacheWrite: 1, output: 1 })).toBe(0)
  })
})

describe("money", () => {
  test("keeps small values readable", () => {
    expect(money(200)).toBe("$200")
    expect(money(30)).toBe("$30")
    expect(money(99.7)).toBe("$99.7")
    expect(money(7.5)).toBe("$7.5")
    expect(money(0.27)).toBe("$0.27")
    expect(money(0.3)).toBe("$0.3")
    expect(money(0.0015)).toBe("$0")
    expect(money(0.01)).toBe("$0.01")
    expect(money(0)).toBe("$0")
  })
})
