# Judgment Rubric (main agent)

The **main agent** is the judge — not a subagent. After the defender returns, you rule. You have the full conversation, the diff, and repo access; you can spot-check anything.

## Procedure

1. Take the defender's per-charge verdicts.
2. **`dismissed` charges** — drop them, unless the defender's evidence is itself wrong. Spot-check only if the dismissal looks suspicious (e.g. cites a test that doesn't assert what's claimed). Read the cited `file:line` to confirm.
3. **`upheld` charges** — these are your candidate findings. Spot-check the cited `file:line` to confirm the failure path is real before reporting.
4. **`needs-info` charges** — report separately as open questions; do not present as confirmed bugs.
5. Cross-check survivors against `references/false-positives.md` — if a charge matches a documented FP pattern, drop it (or downgrade to `needs-info`) even if the defender upheld it.

## Severity scale

| Severity | Meaning |
|---|---|
| **critical** | Data loss, security breach, money wrong, crash on a common path. Block merge. |
| **high** | Wrong behavior on a realistic input/state; silent corruption. Fix before merge. |
| **medium** | Edge-case bug, missing error handling, contract drift. Fix soon. |
| **low** | Code smell, latent risk, clarity issue. Optional. |

Lens 4 charges use the scope severity in the Lens 4 block of prosecutor-prompt.md.

## Final report format

Report ONLY surviving (upheld + confirmed) charges, ranked by severity. Per finding:

```
[SEVERITY] file:line — <the bug>
  Charge:    <prosecutor's claim + the rule/mechanism it violates>
  Challenge: <defender's verdict + evidence>
  Ruling:    <your call — confirmed real, and the concrete trigger>
```

Then a one-line tally: `N confirmed (X critical, Y high, …), M dismissed by defense, K open questions.`

Surface the dismissed count so the user sees the false-positive filter did work — that's the skill's value, not hidden overhead.

## Calibration

- A run that confirms **zero** charges is a valid, good outcome — report it plainly. Do not promote weak charges to fill a report.
- Never present an `upheld` charge as fixed. Findings are possibilities to verify, not certainties (never fix a finding without verifying it first).
- If you genuinely disagree with both prosecutor and defender on a charge, say so and explain — you are the judge, not a vote-counter.
