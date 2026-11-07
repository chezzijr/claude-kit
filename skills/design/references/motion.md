# Motion

Motion explains a change: where a thing came from and where it went. If it explains nothing,
cut it.

## Tokens

| Token | Value | Use for |
|---|---|---|
| `motion.duration.press` | 100 to 160 ms | press, toggle, hover |
| `motion.duration.fast` | 150 to 200 ms | tooltip, small popover |
| `motion.duration.normal` | 200 to 250 ms | menu, dropdown, tab change |
| `motion.duration.slow` | 300 to 500 ms | dialog, drawer, sheet |
| `motion.ease.out` | `[0.23, 1, 0.32, 1]` | things that enter or leave |
| `motion.ease.in-out` | `[0.77, 0, 0.175, 1]` | things that move while on screen |
| `motion.ease.drawer` | `[0.32, 0.72, 0, 1]` | sheets and drawers |

Curves are DTCG `cubicBezier`. Colour and opacity changes can use plain ease; progress bars use
linear. Stagger a list by 30 to 80 ms per item, and stop after about 6 items.

## Rules

1. Frequency decides. An action done many times a day, or from the keyboard, gets no motion, or
   only a colour change.
2. Use ease-out for enter and exit. Never ease-in on UI: it feels slow at the start, when the
   user is waiting.
3. Keep UI motion under 300 ms. Only large surfaces (dialog, drawer) use `slow`.
4. Respond on pointer-down, not on release. Press state: scale to 0.97.
5. Never grow from scale 0. Enter from scale 0.9 to 0.97 together with a fade.
6. A popover grows out of the control that opened it, not from the screen centre.
7. Interruptible: a new change starts from the current value, not from the end value.
8. Leave the same way you came in, on the same path.
9. One orchestrated entrance per screen at most. Other blocks just appear.
10. Feedback grows with rarity: small for common events, larger for rare ones. One element owns
    each feedback event; don't let two parts react to the same thing.

## Springs

Use springs for direct manipulation: drag, swipe, pull. Tune them by damping and response, not
by duration. Store them on the curve token they replace:

```json
"out": { "$type": "cubicBezier", "$value": [0.23, 1, 0.32, 1],
         "$extensions": { "kit": { "spring": { "damping": 1.0, "response": 0.4 } } } }
```

- Damping is a ratio: 1.0 means no overshoot, lower values bounce. 1.0 is the default.
  Response is the spring's period in seconds: smaller is faster. At damping 1.0 it settles in
  about that time; with less damping it overshoots and takes longer.
- No exporter reads `$extensions.kit.spring`. Copy the two numbers by hand into the platform's
  spring API and name the token they come from in a comment. Map them as a ratio, never as a raw
  damping coefficient. Flutter: `SpringDescription.withDampingRatio(mass: 1, stiffness:
  (2π / response)², ratio: damping)`; the plain `SpringDescription(damping: 1.0)` takes a
  coefficient and bounces hard.
- Go down to about 0.8 only after a flick, when the object carries the user's speed.
- At a limit, stretch a little and spring back instead of a hard stop.

## Reduced motion

Reduced motion means fade instead of move, not no feedback. Keep press and focus states.
Replace slides, scales and parallax with a short opacity change. Turn off auto-playing motion.

## Per platform

| Platform | Curves | Reduced motion |
|---|---|---|
| Web, Tauri, Electron | `cubic-bezier()` from the exported vars | `prefers-reduced-motion: reduce` |
| Flutter | `Cubic` constants; `SpringDescription` for springs | `MediaQuery.disableAnimationsOf(context)` |
| Godot 4 | `Tween.tween_method` with a small bezier helper over the float arrays | a setting in your options menu |
| Unity UI Toolkit | USS has no cubic-bezier: use the nearest built-in easing, or animate in C# | a setting in your options menu |
| Qt | `QEasingCurve.BezierSpline` with `addCubicBezierSegment` | an app setting |
| Terminal | no curves; spinner and progress only | a `--no-anim` flag; no animation when output is not a TTY |
