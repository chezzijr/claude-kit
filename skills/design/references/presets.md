# Presets

A closed menu of directions. Pick 1 or 2 in the Direction step. With 2, one leads and the other
adds one trait (say which). A preset is a starting point: the brief and the mirror test can move
any field. Fonts are examples with open licences; swap them for the project's own.

Fields: **Use for** · **Type** · **Colour** (strategy and palette shape) · **Radius** · **Depth** ·
**Motion** · **Light/dark** · **Don't pair with**.

## Editorial
- Use for: long-form marketing, magazines, portfolios.
- Type: a serif with real contrast for headings (Source Serif 4, EB Garamond), a quiet sans for UI. Big size jumps (ratio 1.33+).
- Colour: restrained. Paper, ink, one strong accent used on links and one rule line.
- Radius: 0 to 2 px.
- Depth: none. Hairline rules and white space separate parts.
- Motion: almost none. Fades on page change only.
- Light/dark: light first; dark is a warm, low-glare paper.
- Don't pair with: Playful, Game.

## Calm reading
- Use for: docs, reading apps, notes, help centres.
- Type: a text serif or humanist sans (Literata, Source Sans 3) at 17 to 19 px, line height 1.5 to 1.7, about 65 characters a line.
- Colour: restrained. Tinted neutrals, low-chroma accent.
- Radius: 4 to 6 px.
- Depth: flat; one surface step for side panels.
- Motion: short fades; nothing moves while the user reads.
- Light/dark: both, chosen by the use scene. Dark text is off-white, never pure white.
- Don't pair with: Brutal, Game.

## Dense tool
- Use for: admin panels, editors, data entry, desktop apps used all day.
- Type: one sans (Source Sans 3, Atkinson Hyperlegible) at 13 to 14 px; tabular numbers in tables.
- Colour: restrained. Grey ladder of 4 to 5 surfaces, one accent for selection and the primary action.
- Radius: 3 to 4 px.
- Depth: borders, not shadows. A shadow only on menus and dialogs.
- Motion: press and hover only, on the `press` tier. No motion on keyboard actions.
- Light/dark: both; many users run it dark.
- Don't pair with: Editorial, Soft consumer.

## Console
- Use for: dashboards, monitoring, status walls.
- Type: sans for labels, mono with tabular digits for values. Values bigger than labels.
- Colour: committed. Dark neutral base, a status set (ok / warn / danger) that carries meaning, one brand accent kept away from status colours.
- Radius: 2 to 4 px.
- Depth: panels one step lighter than the page; no shadows.
- Motion: value changes tick or cross-fade; no layout motion.
- Light/dark: dark first for wall screens; light for office use.
- Don't pair with: Playful, Editorial.

## Developer tool
- Use for: CLIs with a web UI, IDE panels, API consoles.
- Type: sans for chrome, mono only for code, paths and IDs.
- Colour: restrained. Neutral base with one cool or warm accent; syntax colours live in their own tokens.
- Radius: 4 to 6 px.
- Depth: hairline borders; one shadow level for popovers.
- Motion: `press` tier for presses; palettes and menus open on the `fast` tier with `ease.out`.
- Light/dark: both; dark often first.
- Don't pair with: Soft consumer, Brutal.

## Playful
- Use for: kids' apps, hobby apps, onboarding, casual social.
- Type: a rounded or friendly sans (Nunito, Quicksand) with heavy weights for headings.
- Colour: full. 3 to 4 bright hues, each with a job; neutrals warm.
- Radius: 12 px or more; pills for buttons.
- Depth: soft shadows or solid colour blocks, one style only.
- Motion: springs with a little bounce on success moments only; normal UI still eases out.
- Light/dark: light first.
- Don't pair with: Console, Terminal.

## Game
- Use for: game menus, HUDs, launchers.
- Type: one display face that fits the game world, one plain face for numbers and settings. Large sizes for TV distance.
- Colour: drenched or full. Background art carries the colour; UI panels stay readable over it.
- Radius: follows the game's art (sharp for sci-fi, carved for fantasy). Same everywhere.
- Depth: panels with a clear edge (outline or inner glow) so they read over any scene.
- Motion: feedback grows with rarity: small for a menu move, big for a level-up. Focus moves are instant on gamepad.
- Light/dark: set by the game's art; check contrast over the brightest scene.
- Don't pair with: Dense tool, Calm reading.

## Terminal
- Use for: TUIs and text-only tools.
- Type: the user's terminal font. Hierarchy through bold, dim and reverse video, not size.
- Colour: restrained. Up to 6 semantic colours with a 256-colour fallback; never rely on colour alone.
- Radius: none (box-drawing characters if you need frames).
- Depth: none. Separate with blank lines and single rules.
- Motion: a spinner or progress bar only. Nothing else redraws on its own.
- Light/dark: both; test on a light and a dark terminal theme.
- Don't pair with: anything with shadows or gradients.

## Brutal
- Use for: art projects, bold launches, personal sites that want edge.
- Type: one heavy grotesque at very large sizes; system mono for small print.
- Colour: committed. Black, white and one loud colour in big flat areas.
- Radius: 0.
- Depth: thick borders; hard offset shadow is allowed here and only here.
- Motion: instant state changes or hard cuts; no easing curves on show.
- Light/dark: light first.
- Don't pair with: Soft consumer, Calm reading.

## Soft consumer
- Use for: health, finance and lifestyle apps for the general public.
- Type: a humanist sans (Source Sans 3, Nunito Sans) with generous line height.
- Colour: committed. Tinted surfaces from one hue family, one accent for actions, clear status colours.
- Radius: 10 to 16 px.
- Depth: 2 or 3 soft shadow levels, used in order.
- Motion: sheets and dialogs slide on the drawer curve; springs without bounce for drags.
- Light/dark: both; dark surfaces get lighter as they rise.
- Don't pair with: Brutal, Terminal.
