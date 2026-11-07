# UI checklist (per screen touched)

Direction
- [ ] The screen follows the thesis in design.md
- [ ] The signature element is used where design.md says, and boldness is spent only there
- [ ] Mirror test: a similar product would not get this exact screen

Bans
- [ ] Nothing from `anti-patterns.md`, unless design.md lists it as an exception

Tokens
- [ ] `tokens.py check` passes for the changed files
- [ ] No new colour or size outside tokens.json

Hierarchy and layout
- [ ] One clear primary action; secondary actions look secondary
- [ ] Spacing follows the scale; related things closer than unrelated things
- [ ] Aligned to the grid; nothing off by a few pixels
- [ ] Works at the smallest supported width / window size / resolution

States
- [ ] Every interactive element: hover, pressed, focus, disabled
- [ ] Loading, empty and error states exist and say what to do next
- [ ] Long text, missing data and large numbers don't break the layout

Accessibility
- [ ] Contrast passes in light and dark
- [ ] Keyboard (or gamepad) can reach and trigger everything; focus is visible
- [ ] State isn't shown by colour alone

Consistency
- [ ] Same component looks and behaves the same everywhere
- [ ] Copy is short and uses the same words for the same things
- [ ] Checked in both light and dark mode (if the product has both)
