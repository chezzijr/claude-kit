#!/usr/bin/env python3
"""Design tokens: one DTCG tokens.json -> every UI platform. Standard library only.

  tokens.py export <css|tailwind|tauri|unity|godot|flutter|qt|tui> tokens.json [--mode dark] [-o FILE]
  tokens.py contrast tokens.json        # WCAG AA check of semantic colour pairs, exit 1 on failure
  tokens.py palette --accent HEX [--strategy restrained|committed|full|drenched]
                                        # print a contrast-safe DTCG colour group built in OKLCH
  tokens.py preview A.json [B.json C.json] [-o FILE]
                                        # one offline HTML page, one column per token file
  tokens.py check PATH...               # flag raw hex colours / px values in UI code, exit 1 if any

Light value lives in "$value", dark value in "$extensions.mode.dark" (falls back to light).
Motion: "duration" and DTCG "cubicBezier" ([x1, y1, x2, y2], x in 0..1) tokens.
"""
import argparse
import html
import json
import math
import re
import sys
from pathlib import Path

TARGETS = ["css", "tailwind", "tauri", "unity", "godot", "flutter", "qt", "tui"]


# ---------- load ----------

def load(path):
    return load_dict(json.loads(Path(path).read_text(encoding="utf-8")))


def load_dict(tree):
    raw = {}

    def walk(node, path, inherited_type):
        typ = node.get("$type", inherited_type)
        if "$value" in node:
            dark = node.get("$extensions", {}).get("mode", {}).get("dark")
            raw[".".join(path)] = {"type": typ, "value": node["$value"], "dark": dark}
            return
        for k, v in node.items():
            if not k.startswith("$") and isinstance(v, dict):
                walk(v, path + [k], typ)

    walk(tree, [], None)

    def resolve(name, field, seen=()):
        tok = raw[name]
        v = tok[field] if tok[field] is not None else tok["value"]
        if isinstance(v, str) and v.startswith("{") and v.endswith("}"):
            ref = v[1:-1]
            if ref not in raw:
                raise ValueError(f"{name}: unknown alias {v}")
            if ref in seen:
                raise ValueError(f"{name}: alias loop {v}")
            return resolve(ref, field, seen + (name,))
        return v

    def type_of(name, seen=()):
        tok = raw[name]
        v = tok["value"]
        if tok["type"] or not (isinstance(v, str) and v.startswith("{")) or name in seen:
            return tok["type"]
        ref = v[1:-1]
        return type_of(ref, seen + (name,)) if ref in raw else None

    out = {}
    for name in raw:
        out[name] = {"type": type_of(name), "value": resolve(name, "value"), "dark": resolve(name, "dark")}
    return out


# ---------- values ----------

def rgba(hexstr):
    h = hexstr.lstrip("#")
    if len(h) in (3, 4):
        h = "".join(c * 2 for c in h)
    if len(h) == 6:
        h += "ff"
    if not re.fullmatch(r"[0-9a-fA-F]{8}", h):
        raise ValueError(f"not a hex colour: {hexstr}")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4, 6)]


def rgb(hexstr):
    return rgba(hexstr)[:3]


def px(v):
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dict):  # DTCG 2025 {"value": 16, "unit": "px"}
        return float(v["value"]) * (16 if v.get("unit") == "rem" else 1)
    m = re.fullmatch(r"(-?[\d.]+)(px|rem)?", str(v).strip())
    if not m:
        raise ValueError(f"not a dimension: {v}")
    return float(m.group(1)) * (16 if m.group(2) == "rem" else 1)


def ms(v):
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dict):  # DTCG 2025 {"value": 200, "unit": "ms"}
        return float(v["value"]) * (1000 if v.get("unit") == "s" else 1)
    m = re.fullmatch(r"([\d.]+)(ms|s)", str(v).strip())
    if not m:
        raise ValueError(f"not a duration: {v}")
    return float(m.group(1)) * (1000 if m.group(2) == "s" else 1)


def bezier(v):
    ok = (isinstance(v, list) and len(v) == 4
          and all(isinstance(n, (int, float)) and not isinstance(n, bool) and math.isfinite(n) for n in v))
    if not ok or not (0 <= v[0] <= 1 and 0 <= v[2] <= 1):
        raise ValueError(f"not a cubicBezier [x1, y1, x2, y2] with x in 0..1: {v}")
    return [float(n) for n in v]


def css_value(tok, field="value"):
    v = tok[field]
    if tok["type"] == "cubicBezier":
        bezier(v)
        return f"cubic-bezier({', '.join(str(n) for n in v)})"
    if tok["type"] == "fontFamily" and isinstance(v, list):
        return ", ".join(f'"{f}"' if " " in f else f for f in v)
    if tok["type"] == "dimension" and isinstance(v, dict):
        return f'{v["value"]}{v.get("unit", "px")}'
    if tok["type"] == "duration" and isinstance(v, dict):
        return f'{v["value"]}{v.get("unit", "ms")}'
    return str(v)


WEIGHTS = {"thin": 100, "hairline": 100, "extra-light": 200, "ultra-light": 200, "light": 300,
           "normal": 400, "regular": 400, "book": 400, "medium": 500, "semi-bold": 600, "demi-bold": 600,
           "bold": 700, "extra-bold": 800, "ultra-bold": 800, "black": 900, "heavy": 900}


def weight(v):
    return int(v) if not isinstance(v, str) or v.isdigit() else WEIGHTS[v.lower()]


def first_family(v):
    return v[0] if isinstance(v, list) else str(v).split(",")[0].strip().strip("\"'")


def ident(name, target):
    parts = re.split(r"[.\-]", name)
    if target in ("css", "tauri", "unity", "tailwind"):
        return "--" + "-".join(parts)
    if target == "tui":
        return "-".join(parts)
    if target == "godot":
        return "_".join(parts).upper()
    if target == "flutter":
        return parts[0] + "".join(p[:1].upper() + p[1:] for p in parts[1:])
    return name


def colors(t):
    return {n: tok for n, tok in t.items() if tok["type"] == "color"}


# ---------- contrast ----------

def luminance(hexstr):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in rgb(hexstr))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def composite(fg, bg):
    *f, a = rgba(fg)
    b = rgb(bg)  # ponytail: background treated as opaque
    a /= 255
    return "#" + "".join(f"{round(x * a + y * (1 - a)):02x}" for x, y in zip(f, b))


def contrast(a, b):
    a = composite(a, b)
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# (foreground, background, minimum ratio). 4.5 = WCAG AA body text, 3.0 = UI parts / focus rings.
PAIRS = [
    ("fg", "bg", 4.5), ("fg", "surface", 4.5), ("muted", "bg", 4.5), ("muted", "surface", 4.5),
    ("accent-fg", "accent", 4.5), ("accent", "bg", 3.0), ("danger", "bg", 4.5), ("danger", "surface", 4.5),
    ("ok", "bg", 3.0), ("focus", "bg", 3.0),
]


def contrast_report(t):
    rows = []
    for fg, bg, need in PAIRS:
        f, b = t.get(f"color.{fg}"), t.get(f"color.{bg}")
        if not f or not b:
            continue
        for mode, field in (("light", "value"), ("dark", "dark")):
            r = contrast(f[field], b[field])
            rows.append({"pair": f"{fg}/{bg}", "mode": mode, "ratio": round(r, 2), "need": need, "ok": r >= need})
    return rows


# ---------- export ----------

def _css_block(t, field):
    return "\n".join(f"  {ident(n, 'css')}: {css_value(tok, field)};" for n, tok in t.items())


def _dark_lines(t):
    return "\n".join(f"  {ident(n, 'css')}: {tok['dark']};" for n, tok in colors(t).items())


def export_css(t, mode="light"):
    dark_lines = _dark_lines(t)
    return (
        "/* generated by tokens.py, do not edit */\n"
        f":root {{\n{_css_block(t, 'value')}\n}}\n"
        f"@media (prefers-color-scheme: dark) {{\n  :root:not([data-theme=\"light\"]) {{\n"
        + "\n".join("  " + line for line in dark_lines.splitlines())
        + "\n  }\n}\n"
        f"[data-theme=\"dark\"] {{\n{dark_lines}\n}}\n"
    )


def export_tailwind(t, mode="light"):
    groups = {"colors": {}, "spacing": {}, "borderRadius": {}, "fontSize": {}, "fontFamily": {},
              "fontWeight": {}, "transitionDuration": {}, "transitionTimingFunction": {}, "screens": {}}
    for n, tok in t.items():
        top, key = n.split(".")[0], "-".join(n.split(".")[1:]) or n
        var = f"var({ident(n, 'tailwind')})"
        if tok["type"] == "color":
            groups["colors"][key] = var
        elif top == "space":
            groups["spacing"][key] = var
        elif top == "radius":
            groups["borderRadius"][key] = var
        elif top == "breakpoint":
            groups["screens"][key] = css_value(tok)  # media queries can't use var()
        elif tok["type"] == "fontFamily":
            groups["fontFamily"][n.split(".")[-1]] = var
        elif tok["type"] == "fontWeight":
            groups["fontWeight"][n.split(".")[-1]] = var
        elif tok["type"] in ("duration", "cubicBezier"):
            # drop the group word: class `duration-fast`, not `duration-duration-fast`
            group = "transitionDuration" if tok["type"] == "duration" else "transitionTimingFunction"
            mkey = "-".join(p for p in n.split(".")[1:] if p not in ("duration", "ease")) or key
            if mkey in groups[group]:
                raise ValueError(f"tailwind: {n} and {groups[group][mkey]} both map to {group}.{mkey}; rename one")
            groups[group][mkey] = var
        elif tok["type"] == "dimension" and top == "font":
            groups["fontSize"][n.split(".")[-1]] = var
        elif tok["type"] == "dimension":  # other sizes (icons, widths) are usable via w-/h-/p- utilities
            groups["spacing"][key] = var
        else:
            groups.setdefault(top, {})[key] = var
    body = json.dumps({k: v for k, v in groups.items() if v}, indent=2)
    return ("// generated by tokens.py. Values are CSS variables from tokens.css (import it once).\n"
            f"/** @type {{import('tailwindcss').Config}} */\nexport default {{\n  theme: {{ extend: {body} }}\n}};\n")


def export_unity(t, mode="light"):
    light = "\n".join(f"  {ident(n, 'unity')}: {css_value(tok)};" for n, tok in t.items()
                      if tok["type"] not in ("duration", "cubicBezier"))
    dark = "\n".join(f"  {ident(n, 'unity')}: {tok['dark']};" for n, tok in colors(t).items())
    notes = {"duration": "USS transitions take it inline",
             "cubicBezier": "USS has no cubic-bezier: use the nearest built-in easing, or animate in C#"}
    durations = "\n".join(f"/* {ident(n, 'unity')}: {css_value(tok)} ({notes[tok['type']]}) */"
                          for n, tok in t.items() if tok["type"] in notes)
    return (f"/* generated by tokens.py. Add .dark to the root VisualElement for dark mode. */\n"
            f":root {{\n{light}\n}}\n.dark {{\n{dark}\n}}\n{durations}\n")


def _gd(tok, field="value"):
    v, typ = tok[field], tok["type"]
    if typ == "color":  # numeric form is a valid constant expression in GDScript
        r, g, b, a = rgba(v)
        return f"Color({r / 255:.4f}, {g / 255:.4f}, {b / 255:.4f}, {a / 255:.4f})"
    if typ == "dimension":
        return str(int(px(v)) if px(v).is_integer() else px(v))
    if typ == "duration":
        return str(ms(v) / 1000)
    if typ == "cubicBezier":  # no bezier easing in Tween: sample it with a Curve resource or custom code
        return json.dumps(bezier(v))
    if typ == "fontFamily":
        return f'"{first_family(v)}"'
    return json.dumps(v)


def export_godot(t, mode="light"):
    # ponytail: GDScript constants, not a Theme .tres. Build the Theme from these in code
    # (see the platform table in SKILL.md); generate a .tres when a project needs editor-side theming.
    lines = ["# generated by tokens.py, do not edit", "class_name Tokens", ""]
    lines += [f"const {ident(n, 'godot')} := {_gd(tok)}" for n, tok in t.items()]
    lines += ["", "const DARK := {"]
    lines += [f'\t"{ident(n, "godot")}": {_gd(tok, "dark")},' for n, tok in colors(t).items()]
    lines += ["}", ""]
    return "\n".join(lines)


def _dart(tok, field="value"):
    v, typ = tok[field], tok["type"]
    if typ == "color":
        r, g, b, a = rgba(v)
        return f"Color(0x{a:02X}{r:02X}{g:02X}{b:02X})"
    if typ == "dimension":
        return f"{px(v)}"
    if typ == "duration":
        return f"Duration(milliseconds: {int(ms(v))})"
    if typ == "cubicBezier":
        return f"Cubic({', '.join(str(n) for n in bezier(v))})"
    if typ == "fontFamily":
        return f"'{first_family(v)}'"
    if typ == "fontWeight":
        return f"FontWeight.w{weight(v)}"
    return json.dumps(v)


def export_flutter(t, mode="light"):
    lines = ["// generated by tokens.py, do not edit", "import 'package:flutter/animation.dart';",
             "import 'package:flutter/widgets.dart';", "",
             "abstract final class Tokens {"]
    lines += [f"  static const {ident(n, 'flutter')} = {_dart(tok)};" for n, tok in t.items()]
    lines += ["}", "", "abstract final class TokensDark {"]
    lines += [f"  static const {ident(n, 'flutter')} = {_dart(tok, 'dark')};" for n, tok in colors(t).items()]
    lines += ["}", ""]
    return "\n".join(lines)


def export_qt(t, mode="light"):
    # QSS has no variables, so this is a base stylesheet built from the semantic colours.
    field = "dark" if mode == "dark" else "value"

    def c(name, fallback):
        tok = t.get(f"color.{name}") or t.get(f"color.{fallback}")
        if not tok:
            raise ValueError(f"qt export needs color.{name} (or color.{fallback})")
        return tok[field]

    def d(name, default):
        tok = t.get(name)
        return f"{int(px(tok['value']))}px" if tok else default

    fam = t.get("font.family.body")
    family = first_family(fam["value"]) if fam else "sans-serif"
    return f"""/* generated by tokens.py ({mode}), do not edit */
QWidget {{ background: {c('bg', 'bg')}; color: {c('fg', 'fg')}; font-family: "{family}"; font-size: {d('font.size.md', '14px')}; }}
QFrame[card="true"] {{ background: {c('surface', 'bg')}; border: 1px solid {c('border', 'muted')}; border-radius: {d('radius.md', '6px')}; }}
QLabel[muted="true"] {{ color: {c('muted', 'fg')}; }}
QPushButton {{ background: {c('accent', 'fg')}; color: {c('accent-fg', 'bg')}; border: none; border-radius: {d('radius.md', '6px')}; padding: {d('space.sm', '8px')} {d('space.md', '16px')}; }}
QPushButton:hover {{ border: 2px solid {c('fg', 'fg')}; }}
QPushButton:pressed {{ background: {c('fg', 'fg')}; color: {c('bg', 'bg')}; }}
QPushButton:focus {{ border: 2px solid {c('focus', 'accent')}; }}
QPushButton:disabled {{ background: {c('border', 'muted')}; color: {c('muted', 'fg')}; }}
QLineEdit, QTextEdit, QPlainTextEdit {{ background: {c('surface', 'bg')}; border: 1px solid {c('border', 'muted')}; border-radius: {d('radius.sm', '4px')}; padding: {d('space.xs', '4px')}; }}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{ border: 2px solid {c('focus', 'accent')}; }}
QLineEdit:disabled {{ color: {c('muted', 'fg')}; }}
QLineEdit[error="true"] {{ border: 2px solid {c('danger', 'accent')}; }}
"""


def _ansi256(r, g, b):
    def q(x):
        return 0 if x < 48 else 1 if x < 115 else (x - 35) // 40
    ci = 16 + 36 * q(r) + 6 * q(g) + q(b)
    cube = [0, 95, 135, 175, 215, 255]
    cd = sum((a - cube[q(x)]) ** 2 for a, x in zip((r, g, b), (r, g, b)))
    gray = max(0, min(23, round((sum((r, g, b)) / 3 - 8) / 10)))
    gv = 8 + 10 * gray
    gd = sum((a - gv) ** 2 for a in (r, g, b))
    return 232 + gray if gd < cd else ci


def export_tui(t, mode="light"):
    out = {}
    for m, field in (("light", "value"), ("dark", "dark")):
        out[m] = {}
        for n, tok in colors(t).items():
            r, g, b = rgb(tok[field])
            out[m][ident(n, "tui")] = {"hex": tok[field], "rgb": [r, g, b],
                                       "truecolor": f"\x1b[38;2;{r};{g};{b}m", "ansi256": _ansi256(r, g, b)}
    out["sizes"] = {ident(n, "tui"): css_value(tok) for n, tok in t.items() if tok["type"] != "color"}
    return json.dumps(out, indent=2) + "\n"


EXPORTERS = {"css": export_css, "tauri": export_css, "tailwind": export_tailwind, "unity": export_unity,
             "godot": export_godot, "flutter": export_flutter, "qt": export_qt, "tui": export_tui}


def export(t, target, mode="light"):
    return EXPORTERS[target](t, mode)


# ---------- check ----------

UI_EXT = {".css", ".scss", ".less", ".html", ".vue", ".svelte", ".jsx", ".tsx", ".js", ".ts",
          ".uss", ".uxml", ".qss", ".qml", ".gd", ".tscn", ".dart", ".rs", ".py", ".kt", ".swift"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", "target", ".venv", "__pycache__", "design"}
HEX = re.compile(r"(?<![\w&/])#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
DART_HEX = re.compile(r"Color\(0x[0-9a-fA-F]{8}\)")
PX = re.compile(r"(?<![\w.-])(\d*\.?\d+)px\b")
BEZIER = re.compile(r"cubic-bezier\([^)]*\)")
NUM = r"\s*-?\d*\.?\d+\s*"
DART_CUBIC = re.compile(rf"\bCubic\((?:{NUM},){{3}}{NUM}\)")  # Dart only, 4 number literals


def check(paths):
    # ponytail: regex scan. `#add` as a CSS id selector false-matches; mark a line with
    # `kit-allow` to skip it. Upgrade to per-language parsing only if noise gets bad.
    hits = []
    files = []
    for p in map(Path, paths):
        if not p.exists():
            raise FileNotFoundError(p)
        if p.is_file():
            files.append(p)
        else:
            files += [f for f in p.rglob("*") if f.is_file() and not SKIP_DIRS & set(f.relative_to(p).parts[:-1])]
    for f in files:
        if f.suffix not in UI_EXT or f.name.startswith("tokens"):
            continue
        for i, line in enumerate(f.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if "kit-allow" in line:
                continue
            found = HEX.findall(line) + DART_HEX.findall(line) + BEZIER.findall(line)
            if f.suffix == ".dart":
                found += DART_CUBIC.findall(line)
            found += [m + "px" for m in PX.findall(line) if float(m) not in (0.0, 1.0)]
            if found:
                hits.append(f"{f}:{i} | raw value {', '.join(found)} | use a token")
    return hits


# ---------- palette ----------

def _to_linear(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _from_linear(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055


def hex_to_oklch(hexstr):
    r, g, b = (_to_linear(c) for c in rgb(hexstr))
    # Oklab matrices from Björn Ottosson, https://bottosson.github.io/posts/oklab/
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    a = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    bb = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(a, bb), math.degrees(math.atan2(bb, a)) % 360


def _oklch_to_linear(L, C, h):
    a, b = C * math.cos(math.radians(h)), C * math.sin(math.radians(h))
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def oklch_to_hex(L, C, h):
    def inside(c):
        return all(-1e-4 <= x <= 1 + 1e-4 for x in _oklch_to_linear(L, c, h))
    if not inside(C):  # out of sRGB gamut: keep L and h, find the largest chroma that fits
        lo, hi = 0.0, C
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if inside(mid) else (lo, mid)
        C = lo
    chans = (_from_linear(min(1.0, max(0.0, x))) for x in _oklch_to_linear(L, C, h))
    return "#" + "".join(f"{round(x * 255):02x}" for x in chans)


# Neutral tint chroma per brief colour strategy; "full" adds its extra hues by hand.
TINT = {"restrained": 0.008, "committed": 0.02, "full": 0.02, "drenched": 0.05}
# OKLCH lightness of the neutral slots. Dark raised surfaces get lighter; no pure black or white.
LADDER = {
    "value": {"bg": 0.985, "surface": 0.995, "border": 0.88, "muted": 0.50, "fg": 0.22},
    "dark": {"bg": 0.18, "surface": 0.22, "border": 0.32, "muted": 0.72, "fg": 0.93},
}
STATUS = {"danger": (27, 0.15), "ok": (150, 0.15)}
DARK_MIN_L = 0.70


def _need(fg, bg):
    return next(n for f, b, n in PAIRS if (f, b) == (fg, bg))


def _fit(name, L, C, h, step, passes):
    # Walk lightness one step at a time until the colour passes its contrast pairs.
    while 0 <= L <= 1:
        hx = oklch_to_hex(L, C, h)
        if passes(hx):
            return hx
        L += step
    raise ValueError(f"no lightness gives {name} enough contrast")


def palette(accent, strategy="restrained"):
    aL, aC, h = hex_to_oklch(accent)
    tint = TINT[strategy]
    out = {}
    for field, ladder in LADDER.items():
        n = {k: oklch_to_hex(L, tint, h) for k, L in ladder.items()}
        light = field == "value"
        fgs = (oklch_to_hex(0.99, tint, h), oklch_to_hex(0.15, tint, h))

        def best_fg(acc):
            return max(fgs, key=lambda f: contrast(f, acc))

        def accent_ok(acc):
            return (contrast(acc, n["bg"]) >= _need("accent", "bg")
                    and contrast(best_fg(acc), acc) >= _need("accent-fg", "accent"))
        # Light mode darkens the accent toward white text; dark mode lightens it toward dark text.
        # Dark starts at DARK_MIN_L or above, so dark colours are picked, not copied from light.
        n["accent"] = _fit("accent", aL if light else max(aL, DARK_MIN_L), aC, h,
                           -0.01 if light else 0.01, accent_ok)
        n["accent-fg"] = best_fg(n["accent"])
        for name, (sh, sc) in STATUS.items():
            pairs = [(name, bg) for f, bg, _ in PAIRS if f == name]
            n[name] = _fit(name, 0.6 if light else DARK_MIN_L, sc, sh, -0.01 if light else 0.01,
                           lambda c, ps=pairs: all(contrast(c, n[b]) >= _need(f, b) for f, b in ps))
        for k, v in n.items():
            out.setdefault(k, {})[field] = v
    order = ["bg", "surface", "fg", "muted", "border", "accent", "accent-fg", "danger", "ok"]
    color = {k: {"$type": "color", "$value": out[k]["value"], "$extensions": {"mode": {"dark": out[k]["dark"]}}}
             for k in order}
    color["focus"] = {"$type": "color", "$value": "{color.accent}"}
    return {"color": color}


# ---------- preview ----------

PREVIEW_CSS = """
* { box-sizing: border-box; }
:root { color-scheme: light dark; }
:root[data-theme="light"] { color-scheme: light; }
:root[data-theme="dark"] { color-scheme: dark; }
body { margin: 0; padding: 16px; background: Canvas; color: CanvasText; font: 15px/1.5 system-ui, sans-serif; }
header { display: flex; gap: 16px; align-items: baseline; margin-bottom: 16px; }
header h1 { font-size: 18px; margin: 0; }
main { display: grid; gap: 16px; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); }
.cand { background: var(--color-bg); color: var(--color-fg); font-family: var(--font-family-body, inherit);
  padding: 20px; border: 1px solid var(--color-border, currentColor); min-width: 0; }
.cand h2, .cand h3 { font-family: var(--font-family-heading, inherit); margin: 0 0 8px; }
.cand h3 { margin-top: 24px; font-size: 1em; }
.cand .muted { color: var(--color-muted); }
.sw { display: grid; grid-template-columns: 28px 1fr; gap: 4px 8px; align-items: center; font-size: 13px; }
.chip { width: 28px; height: 28px; border: 1px solid var(--color-border, currentColor); }
table { border-collapse: collapse; font-size: 13px; width: 100%; }
td, th { text-align: left; padding: 2px 6px; border-bottom: 1px solid var(--color-border, currentColor); }
.fail { color: var(--color-danger); font-weight: 600; }
.bar { height: 8px; background: var(--color-muted); }
.rad { display: inline-block; width: 48px; height: 48px; margin-right: 8px; border: 1px solid var(--color-fg); }
.row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
.btn { font: inherit; padding: var(--space-sm, 8px) var(--space-md, 16px); border-radius: var(--radius-md, 0);
  border: 1px solid var(--color-border, currentColor); background: var(--color-surface); color: var(--color-fg);
  transition: background-color var(--motion-duration-press, 0ms) var(--motion-ease-out, ease); cursor: pointer; }
.btn.primary { background: var(--color-accent); color: var(--color-accent-fg); border-color: var(--color-accent); }
.btn:hover { background: var(--color-border); }
.btn.primary:hover { background: var(--color-fg); border-color: var(--color-fg); color: var(--color-bg); }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn:focus-visible, .inp:focus-visible { outline: 2px solid var(--color-focus); outline-offset: 2px; }
.inp { font: inherit; padding: var(--space-sm, 8px); border-radius: var(--radius-sm, 0); width: 100%;
  border: 1px solid var(--color-border, currentColor); background: var(--color-surface); color: var(--color-fg); }
.card { background: var(--color-surface); border: 1px solid var(--color-border, currentColor);
  border-radius: var(--radius-lg, 0); padding: var(--space-md, 16px); margin-top: 8px; }
.alert { border: 1px solid currentColor; border-radius: var(--radius-sm, 0); padding: var(--space-sm, 8px); margin-top: 8px; }
.alert.danger { color: var(--color-danger); }
.alert.ok { color: var(--color-ok); }
"""

PREVIEW_JS = """
document.getElementById("theme").onclick = () => {
  const d = document.documentElement;
  const now = d.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  d.dataset.theme = now === "dark" ? "light" : "dark";
};
"""


def _group(t, prefix):
    return sorted(((n, tok) for n, tok in t.items() if n.startswith(prefix)), key=lambda x: px(x[1]["value"]))


def _candidate(i, label, t, description):
    e = html.escape
    out = [f'<section class="cand cand-{i}">', f"<h2>{e(label)}</h2>"]
    if description:
        out.append(f'<p class="muted">{e(description)}</p>')
    out.append(
        "<h3>Components</h3>"
        '<div class="row"><button class="btn primary">Save</button><button class="btn">Cancel</button>'
        '<button class="btn" disabled>Disabled</button></div>'
        '<input class="inp" placeholder="Text input" aria-label="Text input">'
        '<div class="card"><h3 style="margin-top: 0">Card title</h3><p class="muted" style="margin: 0">'
        "Secondary text on a surface.</p></div>"
        '<div class="alert danger">Error: the file could not be saved.</div>'
        '<div class="alert ok">Saved: all changes are stored.</div>'
    )
    out.append("<h3>Colour</h3><div class=\"sw\">")
    for n, tok in colors(t).items():
        out.append(f'<span class="chip" style="background: var({ident(n, "css")})"></span>'
                   f"<span>{e(n)} <span class=\"muted\">{e(tok['value'])} · dark {e(tok['dark'])}</span></span>")
    out.append("</div><h3>Contrast</h3><table><tr><th>pair</th><th>mode</th><th>ratio</th><th>need</th><th></th></tr>")
    for r in contrast_report(t):
        verdict = "ok" if r["ok"] else '<span class="fail">FAIL</span>'
        out.append(f"<tr><td>{e(r['pair'])}</td><td>{r['mode']}</td><td>{r['ratio']}</td><td>{r['need']}</td><td>{verdict}</td></tr>")
    out.append("</table>")
    fams = [(n, tok) for n, tok in t.items() if tok["type"] == "fontFamily"]
    sizes = _group(t, "font.size.")
    if fams or sizes:
        out.append("<h3>Type</h3>")
        for n, tok in fams:
            out.append(f'<p class="muted">{e(n)}: {e(css_value(tok))}</p>')
        for n, tok in reversed(sizes):
            out.append(f'<p style="font-size: var({ident(n, "css")}); margin: 0 0 4px">'
                       f'<span style="font-family: var(--font-family-heading, inherit)">Heading {e(n)}</span> '
                       f"<span>body text at {e(css_value(tok))}</span></p>")
    for title, prefix, cls, prop in (("Spacing", "space.", "bar", "width"), ("Radius", "radius.", "rad", "border-radius")):
        group = _group(t, prefix)
        if group:
            out.append(f"<h3>{title}</h3>")
            for n, tok in group:
                out.append(f'<div class="row"><span class="{cls}" style="{prop}: var({ident(n, "css")})"></span>'
                           f'<span class="muted">{e(n)} {e(css_value(tok))}</span></div>')
    out.append("</section>")
    return "\n".join(out)


def _css_safe(t, label):
    # Token files are untrusted: names land in style="" attributes, values in <style>.
    # --color-* vars feed `background`, so they must be hex whatever the token's type says.
    seen = set()
    for n, tok in t.items():
        name = ident(n, "css")
        if not re.fullmatch(r"--[A-Za-z0-9_-]+", name):
            raise ValueError(f"preview: {label}: token name {n!r} is not a plain CSS name")
        if name in seen:
            raise ValueError(f"preview: {label}: two tokens map to CSS name {name}")
        seen.add(name)
        is_colour = tok["type"] == "color" or name.startswith("--color-")
        fields = ("value", "dark") if tok["type"] == "color" else ("value",)
        for field in fields:
            if is_colour:
                if not isinstance(tok[field], str):
                    raise ValueError(f"preview: {label}: colour {n} must be a hex string")
                rgba(tok[field])
            if re.search(r"[;{}<>\\]", css_value(tok, field)):
                raise ValueError(f"preview: {label}: token {n} value contains one of ; {{ }} < > \\")


def preview_html(cands):
    """cands: list of (label, flat tokens, description or None). Returns one standalone page."""
    css = []
    for i, (label, t, _) in enumerate(cands, 1):
        _css_safe(t, label)
        light, dark = _css_block(t, "value"), _dark_lines(t)
        css.append(f".cand-{i} {{\n{light}\n}}\n"
                   f"@media (prefers-color-scheme: dark) {{\n  :root:not([data-theme=\"light\"]) .cand-{i} {{\n{dark}\n  }}\n}}\n"
                   f"[data-theme=\"dark\"] .cand-{i} {{\n{dark}\n}}\n")
    body = "\n".join(_candidate(i, label, t, d) for i, (label, t, d) in enumerate(cands, 1))
    return ("<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\">\n"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">\n"
            "<title>Token preview</title>\n<style>" + PREVIEW_CSS + "\n".join(css) + "</style>\n</head>\n<body>\n"
            "<header><h1>Token preview</h1><button id=\"theme\" class=\"btn\" type=\"button\">Light / dark</button></header>\n"
            f"<main>\n{body}\n</main>\n<script>{PREVIEW_JS}</script>\n</body>\n</html>\n")


# ---------- cli ----------

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export")
    e.add_argument("target", choices=TARGETS)
    e.add_argument("tokens")
    e.add_argument("--mode", choices=["light", "dark"], default="light", help="qt only")
    e.add_argument("-o", "--out")
    c = sub.add_parser("contrast")
    c.add_argument("tokens")
    k = sub.add_parser("check")
    k.add_argument("paths", nargs="+")
    p = sub.add_parser("palette")
    p.add_argument("--accent", required=True)
    p.add_argument("--strategy", choices=list(TINT), default="restrained")
    v = sub.add_parser("preview")
    v.add_argument("tokens", nargs="+")
    v.add_argument("-o", "--out")
    a = ap.parse_args(argv)

    if a.cmd == "preview":
        if not 1 <= len(a.tokens) <= 3:
            print("preview takes 1 to 3 token files", file=sys.stderr)
            return 2
        cands = []
        for path in a.tokens:
            if not Path(path).is_file():
                print(f"no such file: {path}", file=sys.stderr)
                return 2
            tree = json.loads(Path(path).read_text(encoding="utf-8"))
            cands.append((Path(path).stem, load_dict(tree), tree.get("$description")))
        page = preview_html(cands)
        if a.out:
            Path(a.out).write_text(page, encoding="utf-8")
            print(f"wrote {a.out}")
        else:
            sys.stdout.write(page)
        return 0

    if a.cmd == "palette":
        try:
            pal = palette(a.accent, a.strategy)
        except ValueError as e:
            print(f"palette --accent {a.accent}: {e}", file=sys.stderr)
            return 2
        print(json.dumps(pal, indent=2))
        return 0

    if a.cmd == "export":
        text = export(load(a.tokens), a.target, a.mode)
        if a.out:
            Path(a.out).write_text(text, encoding="utf-8")
            print(f"wrote {a.out}")
        else:
            sys.stdout.write(text)
        return 0
    if a.cmd == "contrast":
        rows = contrast_report(load(a.tokens))
        for r in rows:
            print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['mode']:5} {r['pair']:18} {r['ratio']:>5} (need {r['need']})")
        if not rows:
            print("FAIL no semantic colour pairs found (need color.fg + color.bg at least)")
            return 1
        return 0 if all(r["ok"] for r in rows) else 1
    try:
        hits = check(a.paths)
    except FileNotFoundError as e:
        print(f"no such path: {e}", file=sys.stderr)
        return 2
    print("\n".join(hits) if hits else "no raw values found")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
