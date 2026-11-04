---
name: debug
description: Find the root cause of a bug, test failure, or unexpected behaviour before any fix. Confirms the hypothesis, checks git history, traces the flow, draws the broken path, names the cause in one sentence. Use for "why does X fail", "this is broken", a failing test, a crash, a regression.
argument-hint: "[symptom and your guess why]"
---

# debug

No fix before the root cause is shown. A patch on a symptom is a second bug.

Input: `$ARGUMENTS`.

## 1. Lock the hypothesis

Restate it as: "You think **X** happens because **Y**. Correct?"
- Missing the symptom (X) or the guess (Y)? Ask for it. Don't search yet.
- No guess at all? Fine: Y = "unknown", go to step 2 and build one.

## 2. Reproduce

Get the failure on screen: the exact command, input and output (quote the error text exactly).
Can't reproduce? Say so, and collect what would let you (logs, versions, inputs). Don't guess past it.

## 3. History

For the central symbol and file:
1. `git log --oneline -S "<symbol>" -- <path>`: commits that added or removed it. Read the top 3.
2. `git log --oneline -10 -- <path>`: recent changes.
3. `git blame -L <a>,<b> <path>` on the suspect lines.

If an earlier commit fixed this same problem, stop and show it (`git show <hash>`): was the fix
reverted, broken later, or never merged?

## 4. Trace

- `rg -n "<symbol>\b"`: every call site. Follow the value from where it is created to where the
  symptom appears. Note each place it is copied, converted, defaulted or compared.
- Find a similar path that works and diff the two. The difference is usually the bug.
- Crossing components (process, thread, network, FFI)? Check the value at each boundary instead of
  reasoning about it.
- Wide search (5+ files)? Send `kit:explorer` with `question:`, `scope:`, `return: path:line | fact`.
- Error comes from a library or tool? Send `kit:research` with `kind: known-problem`, the exact
  error text in `question:`, and the versions in `context:`. Someone may have hit it already.

## 5. Test one hypothesis at a time

Change one thing (a log line, an assert, a minimal input) to confirm or kill the hypothesis. Write
down what each test showed. After 3 dead hypotheses, stop and tell the user: the model of the
system is wrong, and you need to step back together.

## 6. Show it

Draw the path where reality leaves the expected path (rules in `kit:visualize`). Small bug, a text diagram:

```
parser ──▶ validator ──expected: trimmed──▶ storage
                └─····actual: untrimmed····──▶ storage
```

Then one sentence: **Root cause:** `<path:line>` <what it does wrong and why>.
Add the failing test that proves it (or the command that reproduces it).

## 7. Hand off

Don't patch here. Offer:
- (Recommended for fixes over a few lines, or with affected sites elsewhere) `/kit:think` to plan the fix.
- Direct fix: only for 1 to 2 lines with no sibling sites. Then: failing test first, fix, show
  the test passing.
