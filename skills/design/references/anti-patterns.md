# Anti-patterns

These are the looks a model falls into when nobody decides. Each line is a ban a reviewer can
check with yes or no.

The brief wins. If the user or a locked `design/design.md` asks for one of these, keep it.
A ban only stops a default nobody chose.

Don't trade one cliché for another. Removing a purple gradient and adding cream, serif and
terracotta is the same mistake. Go back to the thesis instead.

## Portable (every platform)

| # | Ban | Check |
|---|---|---|
| 1 | Raw colours, sizes, curves or durations in UI code | `tokens.py check` passes (it finds colours, px sizes and curves); durations: read the code, `check` doesn't find raw `ms` |
| 2 | Dark mode on pure `#000` or with pure `#fff` text | dark `bg` and `fg` are tinted, not 0 % or 100 % lightness |
| 3 | Dark mode made by inverting light | every dark value was picked; raised surfaces get lighter |
| 4 | More than one accent spent on decoration | accent appears only in its allowed-use list |
| 5 | Purple-to-blue gradients, cyan glow on dark | no such gradient or glow unless the brief names it |
| 6 | Gradient-filled text | text uses a solid colour token |
| 7 | Glow, blur, glass or aurora as decoration | each effect has a job (focus, overlay, depth) |
| 8 | Near-black base with one acid-green or neon accent, unpinned | the palette came from the brief, not a habit |
| 9 | Cream, serif and terracotta, unpinned | same |
| 10 | Generic sans (Inter, Roboto, Poppins) as the display face, or a font AI tools pick as the "safe distinctive" choice (Fraunces, Playfair, Space Grotesk, IBM Plex, DM Sans) | the heading face was chosen for this product, with a reason |
| 11 | Mono type as a costume | mono shows only code, data, IDs or numbers |
| 12 | Emoji used as icons | icons come from one icon set |
| 13 | ALL-CAPS labels with wide tracking everywhere | caps only where the system lists them |
| 14 | One word in a heading set in italic or accent colour | headings use one style per line |
| 15 | Panel inside a panel inside a panel | at most one level of nested container |
| 16 | Coloured stripe on one side of cards or alerts | status shown by icon and text, plus colour |
| 17 | Hard offset shadow outside the Brutal preset | shadows follow the elevation table |
| 18 | The same entrance animation on every block | at most one orchestrated entrance per screen |
| 19 | Hover lift or bounce on every item | motion follows `motion.md` |
| 20 | Made-up numbers, quotes or praise | every figure and quote is real or marked as a placeholder |
| 21 | Buzzword copy ("seamless", "next-level", "unlock") | copy says what the product does |
| 22 | Everything centred: headings, body text and actions | paragraphs and lists are start-aligned; only short lines (titles, a hero line, empty states) are centred |
| 23 | Coloured status dots as decoration | a dot shows a real state that can change, next to a text label |

## Web only

| # | Ban | Check |
|---|---|---|
| 24 | Small label above every heading (eyebrow) | eyebrows only where the system lists them |
| 25 | 01 / 02 / 03 markers on things that are not steps | numbers mark a real order |
| 26 | Hero, three feature cards, CTA, footer as the whole page | the page layout follows the content |
| 27 | A row of identical icon + title + text cards | items differ in size or form when their weight differs |
| 28 | One giant metric as the hero | a big number appears only if it is the product's point |
| 29 | Meta strings joined by middle dots; arrows glued to every link | meta uses layout or labels |
| 30 | Placeholder gradient blobs or hand-drawn SVG as imagery | images are real, or the slot is marked empty |
| 31 | Decorative grid or dot backgrounds | backgrounds carry no pattern unless the preset says so |
| 32 | Bento grid of mixed-size rounded tiles as the feature section | tile sizes come from the content, not from a bento template |
| 33 | Three pricing tiers with the middle one badged "Most popular" | plans and the highlighted plan come from the real pricing, or the section is marked as a placeholder |
| 34 | "Trusted by" row of logos | every logo is a real customer or partner; otherwise no row |
