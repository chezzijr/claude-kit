# <project>: design system

Tokens: `design/tokens.json` (source of truth). This file says how to use them.

## Character
<3 words for the mood, and one sentence on what the UI should feel like to use>

## Layout
- Grid: <columns, gutters (token), max content width>
- Density: <compact | comfortable>; default gap between related items `space.sm`, between groups `space.lg`
- Breakpoints: <what changes at breakpoint.sm / breakpoint.lg>
- Alignment: <left-aligned text, where actions sit (bottom-right of dialogs, etc.)>

## Typography
| Role | Size token | Weight | Use |
|---|---|---|---|
| Title | font.size.xl | bold | one per screen |
| Heading | font.size.lg | bold | section titles |
| Body | font.size.md | regular | default text |
| Caption | font.size.sm | regular | hints, metadata (colour `muted`) |

## Colour roles
| Token | Use for | Never use for |
|---|---|---|
| bg / surface | page / cards, panels, inputs | text |
| fg / muted | main text / secondary text | backgrounds |
| accent / accent-fg | the primary action, selection, links | decoration |
| danger | destructive actions, errors | warnings that aren't errors |
| ok | success confirmation | primary actions |
| focus | focus ring (2px, offset 2px) | anything else |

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
- `motion.fast` for hover and press, `motion.normal` for open/close. No motion over 300ms.
- Respect reduced-motion settings: no movement, only fades.

## Accessibility
- Contrast: AA (4.5:1 text, 3:1 UI parts), checked by `tokens.py contrast`
- Target size: at least 32 px (desktop) / 44 px (touch)
- Keyboard: every action reachable; visible focus; Esc closes overlays
- Don't signal state by colour alone (add an icon or text)

## Platform notes
<anything specific: game UI scaling, terminal 256-colour fallback, native controls kept>
