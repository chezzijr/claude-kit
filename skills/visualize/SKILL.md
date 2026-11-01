---
name: visualize
description: Draw a diagram or small visual page so the user can see a problem instead of reading about it. Mermaid in chat for small diagrams, a standalone HTML file for larger or interactive ones. Use for flows, state machines, architecture, data shapes, timelines, before/after, or when the user says "show me", "draw", "visualize", "I don't get it".
argument-hint: "[what to show]"
---

# visualize

A picture earns its place only when the reader would otherwise need to hold 4+ things in their head
at once. Otherwise use a table or 3 lines of text.

| Content | Use |
|---|---|
| Comparison of options, 2 to 6 rows | table, no diagram |
| Flow, pipeline, call chain (3 to 15 nodes) | mermaid `flowchart LR` |
| Messages between actors, races, async | mermaid `sequenceDiagram` |
| States and transitions | mermaid `stateDiagram-v2` |
| 15+ nodes, layers, data you want to click or filter, timelines, side-by-side before/after | standalone HTML |

## Draw the real thing

- Use real names from the code (`exec.rs::latch_report`, not "Component B").
- Show the mechanism: what calls what, what holds which lock, where the value changes.
- Mark the important part (the broken edge, the hot path, the change) with one accent colour. Leave
  everything else neutral.
- Label edges with what flows (`Token[]`, `lock(deadlock)`, `HTTP 429`).
- Under the diagram: one sentence on what to notice.

## Mermaid (in chat)

```mermaid
flowchart LR
  A[lexer] -->|Token[]| B[parser]
  B -->|AST| C[checker]
  C -.->|missing: generic bounds| D[codegen]
  classDef hot stroke:#d33,stroke-width:3px
  class C hot
```

Keep it under 15 nodes. Split a bigger picture into two diagrams.

## HTML (larger or interactive)

1. Copy `references/html-shell.html` and fill in the `<main>`. Inline SVG and plain JS only, no
   external scripts or fonts, so it opens offline.
2. Save it next to the work it explains: the plan folder (`~/.claude/plans/<date>-<topic>/`) or the
   session scratch directory. Never inside the repo unless asked.
3. If the host has an Artifact tool, publish it there. Otherwise open it: `xdg-open <file>`
   (Linux) or `open <file>` (macOS), and print the path.
4. Use the shell's colour variables so it works in light and dark mode. Text must stay readable at
   phone width.

Don't build a dashboard when one diagram answers the question.
