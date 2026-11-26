---
name: review
description: "Adversarial code review of a diff: 3-4 isolated prosecutor agents treat the change as guilty, a defender refutes weak charges with evidence, the main agent judges and reports only confirmed findings. Use before calling work done, for /kit:review, 'review this', 'stress-test this change', or when false positives must be filtered out."
---

# review

Prosecute a code change, defend it, then judge. Three roles, 4-5 agents, sequential. It asks **"is this finding REAL"**: every charge survives a defense stage before it reaches the user, so false positives die in-loop instead of in the user's lap.

## Roles

| Role | Who | Count | Job |
|---|---|---|---|
| **Prosecutor** | subagent | 3 default, 4 on risk | Guilty-until-proven-innocent; file charges with file:line + mechanism |
| **Defender** | subagent | 1 | Refute weak charges with code evidence, or concede; kills false positives |
| **Judge** | **main agent (you)** | — | Spot-check survivors, rank, report only real findings |

Keeping the judge in the main loop holds this at 4 agents, or 5 on risk diffs.

## Protocol

### Phase 0 — Scope
Identify the **diff / changed lines** as the subject (e.g. `git diff`, a PR, or named files). The diff is what gets prosecuted; the full repo is *readable* for context but never preloaded into prompts.

**Re-run mode.** This change was already reviewed once (in this session, or plan.md `## Decisions` has `Review: full review done`) and the findings were fixed: the subject is only the fix diff (the lines the fix tasks changed), with 1 prosecutor plus the defender. The prosecutor uses Lens 3 when the fix diff touches auth, input handling, secrets or crypto, otherwise Lens 1. Charges about lines outside the fix diff are out of scope. This run is final: report its findings to the user, never start another fix-and-review round.

**Light mode.** The diff changes only prose: markdown docs, or prompt files (skills, agent definitions, output styles) that agents read. No code, config or scripts. Then run 1 prosecutor (Lens 2, "do the files agree with each other, is any case undefined") and no defender: you judge each charge yourself by reading the cited lines.

**Decide prosecutor count:** default **3** (State & Lifecycle + Contract & Spec + Scope & Simplicity). Scale to **4** (add Security & Trust) when the diff touches auth, authz, payments, input handling, secrets, or crypto.

### Phase 1 — Prosecution (parallel)
Dispatch one `Agent` with `subagent_type: kit:reviewer` (Claude Code) / `subagent` tool with agent `kit:reviewer` (OpenCode) (read-only tools) per prosecutor **in a single message** (parallel). Build each prompt from `references/prosecutor-prompt.md`: concatenate the isolation clause + review procedure + field→skill menu + **one distinct lens** + **one persona wrapper**, then append the diff and repo path.

The Lens 2 prosecutor's `Agent` call passes `model: "sonnet"`: a different model has different blind spots, and the defender filters its charges. The other prosecutors pass no model.

- Each prosecutor gets a **different lens** (1, 2, 4, and — if scaling — 3). Never two prosecutors on the same lens.
- **Pass only the diff + file paths. Never pass the conversation history, the author's rationale, or the implementation plan.** That isolation is the whole point — enforce it in what you put in the `Agent` prompt. **One exception:** the Lens 4 prosecutor also gets a `TASK:` block: the user's request, or the plan's Goal, task names and Sites, with reasons removed. Never include plan Decisions, rationale or chat. If no task is known (for example a review of a named PR or path), pass `TASK: unknown`.
- Agents have read-only tools and can run tests to prove a charge; don't pre-digest rules, the menu tells them what to invoke.

Collect the charges, and start each Lens 4 charge with `[Lens 4]` so the defender knows which charges use the `TASK:` block. If every prosecutor returns `NO CHARGES`, report that and stop — no defense needed.

### Phase 2 — Defense (1 agent)
Dispatch ONE `Agent` with `subagent_type: kit:reviewer` (Claude Code) / `subagent` tool with agent `kit:reviewer` (OpenCode) as defender, built from `references/defense-protocol.md`: isolation clause + defender role + refute procedure + evidence standard + field→skill menu, then append **the collected charges + the diff + repo path**, plus the `TASK:` block when a charge comes from Lens 4. The defender returns a verdict per charge: `upheld` / `dismissed (+evidence)` / `needs-info`.

### Phase 3 — Judgment (you, the main agent)
Follow `references/judgment-rubric.md`: drop `dismissed`, spot-check `upheld` at the cited file:line, cross-check survivors against `references/false-positives.md`, rank by severity, and report **only confirmed charges** — each showing Charge / Challenge / Ruling, plus a tally that surfaces how many the defense dismissed.

## Rules

- **Isolation is non-negotiable.** A reviewer prompt that leaks who wrote the code, why, or what was discussed is a broken run — the cold, contextless eye is what catches what warm passes rationalize away. The Lens 4 TASK block says only what was asked, never why.
- **No vibe charges.** Every charge names a concrete trigger + the rule/mechanism. Enforced by the prosecutor procedure.
- **Concede and dismiss without hedging.** The defender's value is a clean upheld/dismissed split, not diplomatic mush.
- **Findings are possibilities, not certainties.** Never auto-fix an upheld charge without verifying it first.
- **Zero confirmed is a valid result.** Don't promote weak charges to fill a report.

## Files

- `references/prosecutor-prompt.md` — prosecutor prompt template: isolation clause, review procedure, field→skill menu, 4 lenses, persona wrappers.
- `references/defense-protocol.md` — defender prompt template: refute procedure, evidence standard (what counts as a valid dismissal).
- `references/judgment-rubric.md` — your (judge) procedure, severity scale, report format.
- `references/false-positives.md` — documented FP patterns; consult during judgment.
