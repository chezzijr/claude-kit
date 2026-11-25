# Palette and type

How to pick the colour and font tokens in step 3. Start from the brief: its colour strategy,
accent and fonts. The rules below fill what the brief leaves open.

## Colour

### Start from `palette`

```bash
python3 -I ${CLAUDE_SKILL_DIR}/scripts/tokens.py palette --accent "#1d6f7a" --strategy restrained
```

It prints a `{"color": {...}}` object with every slot (`bg surface fg muted border accent
accent-fg danger ok focus`), light in `$value`, dark in `$extensions.mode.dark`. Merge it into
`design/tokens.json`, then run `tokens.py contrast`.

### Why OKLCH

`palette` works in OKLCH: lightness (L, 0 to 1), chroma (C, how much colour) and hue (h, degrees).
OKLCH lightness matches what the eye sees, so the same L looks equally light at any hue. HSL does
not: yellow and blue at the same HSL lightness look far apart. That is why one fixed ladder works
for every accent.

### Lightness ladder

The neutral slots sit at these L values in every palette:

| Slot | Light | Dark |
|---|---|---|
| bg | 0.985 | 0.18 |
| surface | 0.995 | 0.22 |
| border | 0.88 | 0.32 |
| muted | 0.50 | 0.72 |
| fg | 0.22 | 0.93 |

- Surfaces are lighter than the page in both modes: a raised panel catches more light.
- No slot sits at 0 or 1, so there is no pure black page and no pure white text.

### Tint strength

Neutrals take the accent's hue at a chroma set by the colour strategy:

| Strategy | Neutral chroma | Feel |
|---|---|---|
| restrained | 0.008 | near grey, a hint of the accent |
| committed | 0.02 | neutrals visibly in the accent's family |
| full | 0.02 | as committed; add the extra hues by hand (below) |
| drenched | 0.05 | the page itself is coloured |

### Accent

- One accent. List its allowed uses in `design.md` (primary action, selection, links, focus ring)
  and use it nowhere else: no decoration (`anti-patterns.md` #4).
- Light: your accent as given, darkened in 0.01 L steps until it reaches 3.0 on `bg` and its
  `accent-fg` reaches 4.5 on it.
- Dark: same hue and chroma, L starts at 0.70 or the accent's own L if higher, and rises in 0.01
  steps until the same checks pass.
- `accent-fg` is a tinted near-white (L 0.99) or near-black (L 0.15), whichever contrasts more.
- `focus` points at `{color.accent}`.

### Status colours

| Slot | Hue | Chroma | Must pass |
|---|---|---|---|
| danger | 27 | 0.15 | 4.5 on `bg` and `surface`: it colours error text |
| ok | 150 | 0.15 | 3.0 on `bg`: icons and borders, not small text |

Chroma drops where a hue does not fit sRGB. Light mode starts at L 0.60 and darkens; dark mode
starts at 0.70 and lightens, both in 0.01 steps. Colour is never the only signal: a status also
has an icon and a text label (`anti-patterns.md` #16).

### Dark mode

Picked, not inverted. `palette` builds the dark values from their own ladder and starting
lightness; it never flips the light ones (`anti-patterns.md` #2, #3). When you edit by hand, edit
both modes and keep raised surfaces lighter.

### When to edit the output by hand

- The brand pins an exact colour that `palette` darkened. Keep the adjusted value in `accent`;
  the pinned value goes only where the brand rules require it (logo, brand mark).
- The accent hue is within about 30° of danger (red, orange or pink accents). The two then read
  as one colour. Move `danger` hue by hand, or keep them apart by form: a danger button carries
  its own label and icon, never only a different red.
- Strategy `full`: add 2 or 3 extra hues as their own tokens, each with a job (category, chart
  series), and a light and a dark value. Dark versions start at L 0.70, as `palette` does.
- Extra slots like `warn` or `info`: add them by hand with a light and a dark value. `contrast`
  checks only the slots above, so check new text colours against 4.5 yourself.
- Run `tokens.py contrast` after every edit. Fix a FAIL by changing the colour.

## Type

### Roles

| Token | Use |
|---|---|
| `font.family.heading` | titles and section headings |
| `font.family.body` | all other text, UI labels, buttons, inputs |
| `font.family.mono` | code, data, IDs and numbers only (`anti-patterns.md` #11) |

At most 2 families plus mono. One family for heading and body is often the right answer: set
`heading` to the same stack as `body` and build hierarchy with size and weight.

### Choosing the heading face

- Choose it for this product and write the reason in `design.md` (one sentence on what the face
  says that the body face does not).
- Not a generic sans (Inter, Roboto, Poppins) and not a default "safe distinctive" pick
  (Fraunces, Playfair, Space Grotesk, IBM Plex, DM Sans): `anti-patterns.md` #10.
- Serif headings over warm neutrals with an orange or red accent is `anti-patterns.md` #9. Use it
  only when the brief asks. `tokens.example.json` shows the file shape, not a look to copy.

### Pairing

- Pair by contrast in shape, not only in size: a serif heading over a sans body, or two sans with
  clearly different construction (geometric against humanist). Two similar sans look like a
  mistake; use one family instead.
- Match x-heights roughly, so a heading and body text on the same line sit together.
- Check both faces have the weights the type scale uses and cover the product's languages.
- Open licence (SIL OFL or similar), so the project can ship the font files.

### Fallback stacks

Put the chosen face first, then a local stack of the same kind, then the generic family:

| Kind | Stack |
|---|---|
| sans | `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif` |
| serif | `Georgia, "Times New Roman", serif` |
| mono | `ui-monospace, "SF Mono", Menlo, Consolas, monospace` |

In tokens.json a stack is a list: `["Source Serif 4", "Georgia", "serif"]`. The preview shows the
stack name, and renders the face only if it is installed.
