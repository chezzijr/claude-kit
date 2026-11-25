# <project>: design system

Tokens: `design/tokens.json` (source of truth). This file says how to use them.

## Character
<3 words for the mood, and one sentence on what the UI should feel like to use>
- Presets: <1-2 from presets.md; which one leads>
- Thesis: <one sentence: what the UI puts first and what it gives up>
- Signature: <the one element people remember; where it appears>
- Mirror test: <why a similar product would not land on this exact result>

## Layout
- Grid: <columns, gutters (token), max content width>
- Density: <compact | comfortable>; default gap between related items `space.sm`, between groups `space.lg`
- Breakpoints: <what changes at breakpoint.sm / breakpoint.lg>
- Alignment: <left-aligned text, where actions sit (bottom-right of dialogs, etc.)>

## Typography
| Role | Family token | Size token | Weight | Use |
|---|---|---|---|---|
| Title | font.family.heading | font.size.xl | bold | one per screen |
| Heading | font.family.heading | font.size.lg | bold | section titles |
| Body | font.family.body | font.size.md | regular | default text |
| Caption | font.family.body | font.size.sm | regular | hints, metadata (colour `muted`) |

## Colour roles
| Token | Use for | Never use for |
|---|---|---|
| bg / surface | page / cards, panels, inputs | text |
| fg / muted | main text / secondary text | backgrounds |
| accent / accent-fg | the primary action, selection, links | decoration |
| danger | destructive actions, errors | warnings that aren't errors |
| ok | success confirmation | primary actions |
| focus | focus ring (2px, offset 2px) | anything else |

Accent allowed uses (nothing else gets it): <e.g. primary action, selection, links, focus ring>

## Dark mode
- Designed, not inverted: pick every dark value by hand.
- No pure `#000` page, no pure `#fff` text: tint both toward the base hue.
- Raised surfaces get lighter, about one step per elevation level. Shadows mostly off; use a
  hairline border instead.
- Accent: same hue, a bit lighter and less saturated than in light mode.
- Images are never inverted.

## Elevation
| Level | Use | Light | Dark |
|---|---|---|---|
| 0 | page | `bg`, no shadow | `bg` |
| 1 | cards, panels | `surface` + `border` | one step lighter |
| 2 | menus, popovers | one step darker or lighter surface + `border` | two steps lighter + hairline |
| 3 | dialogs | strongest surface step + `border`, page dimmed behind | three steps lighter + hairline |

Don't skip levels. Levels are surface colour steps and `border` tokens. `tokens.py` can't export
DTCG shadow tokens yet: if the design needs a shadow, list it under Known gaps and ask the user.
<which components never get a shadow>

## Components
For each component: anatomy, sizes, and every state. Fill one block per component the project uses.

### Button
- Variants: primary (accent), secondary (surface + border), ghost (text only), danger
- Size: height <n> via padding `space.sm` × `space.md`, radius `radius.md`
- States: default · hover · pressed · focus (ring) · disabled (border bg, muted text) · loading (spinner, label kept, not clickable)

### Text input
- States: default · hover · focus (ring) · disabled · error (danger border + message below) · read-only

### Card / panel, List / table row, Dialog, Menu, Tabs, Toast
<same pattern: anatomy, spacing tokens, states>

## Feedback
- Loading: <skeleton vs spinner, when each>; show after <n> ms, not instantly
- Empty state: <icon/illustration?, one sentence, the action that fills it>
- Error: <inline near the cause; what the message says (what happened + what to do)>
- Success: <toast vs inline; auto-dismiss time>

## Motion
Rules: `references/motion.md` in the design skill. Fill in what this project uses.
- `motion.duration.press` for press and hover, `motion.duration.normal` for menus,
  `motion.duration.slow` for dialogs and drawers. Curves: `motion.ease.out` for enter/exit,
  `motion.ease.in-out` for moves, `motion.ease.drawer` for sheets.
- The one orchestrated entrance: <where, or "none">
- Reduced motion: fades replace movement; press and focus states stay.

## Accessibility
- Contrast: AA (4.5:1 text, 3:1 UI parts), checked by `tokens.py contrast`
- Target size: at least 32 px (desktop) / 44 px (touch)
- Keyboard: every action reachable; visible focus; Esc closes overlays
- Don't signal state by colour alone (add an icon or text)

## Do's and Don'ts
Each line has a number or a name, so a reviewer can check it.
- Do: <e.g. body weight 400, headings 600; nothing in between>
- Do: <e.g. radius.md on every control; radius.lg only on dialogs>
- Don't: <e.g. accent on more than one element per card>
- Don't: <e.g. shadows on buttons>
- Bans: `references/anti-patterns.md` in the design skill, except: <bans this brief overrides, with reason>

## Platform notes
<anything specific: game UI scaling, terminal 256-colour fallback, native controls kept>

## Known gaps
<what this file does not decide yet; the agent asks the user before inventing it. Shadow tokens
are not supported by tokens.py yet>
