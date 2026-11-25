---
name: design
description: Give any UI (web, desktop, game, mobile, terminal) a consistent look and feel. Turns a theme brief into design tokens (colour, type, spacing, radius, motion) plus a design system (layout, components and their states, UX rules), exports tokens per platform, and checks UI code uses tokens only. Use for "make it look good", a new UI, a theme or colour scheme, restyling, or any UI work in a project that has design/tokens.json.
argument-hint: "[theme brief, e.g. 'calm, dark-first, one warm accent']"
---

# design

An agent has no taste of its own, so it must follow a written system. Two layers:

| Layer | File | Enforced by |
|---|---|---|
| Tokens: colour, type, spacing, radius, motion, breakpoints | `design/tokens.json` | `tokens.py check` (raw values fail) and `tokens.py contrast` |
| Design system: layout, components, states, UX rules | `design/design.md` | `references/checklist.md` before calling UI done |

Script: `python3 -I ${CLAUDE_SKILL_DIR}/scripts/tokens.py` (standard library only): `export`,
`contrast`, `check`, `palette` (colour slots from one accent) and `preview` (1 to 3 token files on
one page).

## Project already has design/tokens.json

Read `design/tokens.json` and `design/design.md` before touching UI. Use token names only. Need a
value that doesn't exist? Add a token (and its dark value) to tokens.json, re-export, then use it.
Never invent a one-off colour or size in UI code.

## New system

1. **Brief.** Ask, one at a time with a recommended answer: mood (3 words), product mode
   (marketing / tool / reading / game), colour strategy (restrained / committed / full / drenched),
   accent colour, density (compact / comfortable), platforms, any brand colours or fonts. Skip what
   the user already said.
   - Use scene: one sentence on who uses it, where, and in what light. The scene decides light,
     dark or both. Never pick dark or light by habit.
   - "Clean and modern" is not a mood. Ask again until the 3 words would rule something out.
2. **Direction.** Pick 1 or 2 presets from `references/presets.md` that fit the mode and scene.
   Then write:
   - Thesis: one sentence that says what the UI puts first and what it gives up.
   - Signature: the one element people will remember. Spend the boldness there, nowhere else.
   - Mirror test: would a similar product get this exact result? If yes, change the preset mix,
     the signature or the accent, and test again.
   Show these Picks (presets, thesis, signature, mirror test answer) to the user. Then write 2 or
   3 candidate token files in the session scratch directory, one per preset mix or accent, with
   colours from `tokens.py palette`. Run
   `tokens.py preview <a.json> <b.json> -o <scratch>/pick.html`, open the page, and let the user
   pick by sight. Wait for an ok before writing tokens. The pick is the start of step 3.
   Candidate files never go in the repo.
3. **Tokens.** Write `design/tokens.json` in the DTCG format, shaped like
   `references/tokens.example.json`. Follow `references/palette-and-type.md` for colours and fonts:
   - colours start from `tokens.py palette --accent <hex> --strategy <brief's colour strategy>`,
   - font families `font.family.heading`, `font.family.body` and `font.family.mono`, the heading
     face chosen with a reason,
   - semantic colour names: `bg surface fg muted border accent accent-fg danger ok focus` (add
     more if needed, never name by hue like `orange-500` in UI code),
   - light value in `$value`, dark in `$extensions.mode.dark`,
   - a type scale with 4 to 6 steps (ratio about 1.2), a 4-px-based spacing scale, 3 radii,
   - motion: duration tiers `motion.duration.{press,fast,normal,slow}` and `cubicBezier` curves
     `motion.ease.{out,in-out,drawer}`. Spring values go in `$extensions.kit.spring` on a curve
     token. No exporter reads them: on platforms with springs, copy them by hand as a damping
     ratio (see `references/motion.md`).
4. **Contrast.** Run `tokens.py contrast design/tokens.json`. Fix every FAIL by changing the colour,
   not the threshold.
5. **System.** Write `design/design.md` from `references/design-system.md`. Fill every section for
   this project's components.
6. **Export** for each platform (table below) into the project's usual place. Generated files say
   "do not edit": change tokens.json and re-export instead.
7. **Show it.** Run `tokens.py preview design/tokens.json -o <scratch>/preview.html`, then add the
   project's own components to that page, every component in every state, in light and dark. Ask
   the user for changes before building real screens.

## Platforms

| Platform | Command | Use it as |
|---|---|---|
| Web | `export css` (+ `export tailwind`) | import `tokens.css` once; `var(--color-bg)`; Tailwind theme points at the vars. `data-theme="dark"` forces dark |
| Tauri / Electron | `export tauri` | same as web |
| Unity UI Toolkit | `export unity` | USS variables; add class `dark` on the root element |
| Godot 4 | `export godot` | `Tokens.COLOR_BG` constants; build the `Theme` in code from them; dark values in `Tokens.DARK` |
| Flutter | `export flutter` | `Tokens.colorBg`, `TokensDark.colorBg` into `ThemeData` |
| Qt / PySide | `export qt [--mode dark]` | base QSS for QWidget, buttons, inputs, cards; dynamic props `card`, `muted`, `error` |
| Terminal / TUI | `export tui` | JSON: per colour `hex`, `rgb`, `truecolor` escape, `ansi256` fallback |

## Rules for UI code

The brief wins: if the user pinned a look, a ban or preset rule never overrides it.

- No item from `references/anti-patterns.md`. Don't swap one cliché for another.
- Motion follows `references/motion.md`.
- Colours, sizes, spacing, radius and durations come from tokens. `0`, `1px` hairlines and
  percentages are fine.
- Every interactive element has all states from design.md: default, hover, pressed, focus
  (visible ring), disabled, plus loading and error where they apply.
- Every screen has its empty, loading and error state designed, not left blank.
- One primary action per screen. Hierarchy through size, weight and spacing before colour.
- Keyboard: every action reachable, focus order follows the visual order.
- Text: body 14 to 16 px equivalent, line length under about 75 characters, contrast passes AA.

## Before saying UI work is done

1. `tokens.py check <ui source dirs>`: no raw values (or each one marked `kit-allow` with a reason).
2. `tokens.py contrast design/tokens.json`: all ok.
3. Go through `references/checklist.md` for each screen you touched. Report anything you skipped.
