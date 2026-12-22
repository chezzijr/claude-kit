---
name: visualize
description: Draw a diagram or small visual page so the user can see a problem instead of reading about it. A text diagram in chat for small ones, a standalone HTML file for larger or interactive ones. Use for flows, state machines, architecture, data shapes, timelines, before/after, or when the user says "show me", "draw", "visualize", "I don't get it".
argument-hint: "[what to show]"
---

# visualize

A picture earns its place only when the reader would otherwise need to hold 4+ things in their head
at once. Otherwise use a table or 3 lines of text.

| Content | Use |
|---|---|
| Comparison of options, 2 to 6 rows | table, no diagram |
| Flow, pipeline, call chain (3 to 11 nodes) | text diagram in chat |
| Messages between actors, races, async | text sequence in chat |
| States and transitions | text diagram in chat |
| 12+ nodes, layers, data you want to click or filter, timelines, side-by-side before/after | standalone HTML |

## Draw the real thing

- Use real names from the code (`exec.rs::latch_report`, not "Component B").
- Show the mechanism: what calls what, what holds which lock, where the value changes.
- Mark the important part (the broken edge, the hot path, the change) with one accent: a colour in
  HTML, a heavy border or `✗` in text. Leave everything else
  neutral.
- Label edges with what flows (`Token[]`, `lock(deadlock)`, `HTTP 429`).
- Under the diagram: one sentence on what to notice.

## Text diagram (in chat)

Chat renders no mermaid or images (terminal, desktop, IDE all show raw source). Draw with box and
arrow characters inside a plain code block, so it lines up in a monospace font:

```
lexer ──Token[]──▶ parser ──AST──▶ checker ··missing: generic bounds··▶ codegen
```

```
client            server            db
  │── POST /pay ──▶│                 │
  │                │── BEGIN ───────▶│
  │◀── 504 ────────│   (timeout)     │
  │── POST /pay ──▶│  ✗ second charge│
```

- Mark the important part with one of: `┃heavy┃` border, `✗`, or a `··dotted··▶` edge. No colours.
- Keep lines under 100 characters. Too wide or 12+ nodes: use HTML instead.

## HTML (larger or interactive)

1. Copy `references/html-shell.html` and fill in the `<main>`. Inline SVG and plain JS only, no
   external scripts or fonts, so it opens offline.
2. Save it next to the work it explains: the plan folder (`~/.claude/plans/<date>-<topic>/`) or the
   session scratch directory. Never inside the repo unless asked.
3. If the host has an Artifact tool, publish it there. Otherwise open it: `xdg-open <file>`
   (Linux), `open <file>` (macOS) or
   `powershell.exe -NoProfile -Command "Start-Process '<file>'"` (Windows, from Git Bash or
   PowerShell), and print the path.
4. Use the shell's colour variables so it works in light and dark mode. Text must stay readable at
   phone width.

Don't build a dashboard when one diagram answers the question.
