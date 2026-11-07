#!/usr/bin/env python3
"""Design tokens: one DTCG tokens.json -> every UI platform. Standard library only.

  tokens.py export <css|tailwind|tauri|unity|godot|flutter|qt|tui> tokens.json [--mode dark] [-o FILE]
  tokens.py contrast tokens.json        # WCAG AA check of semantic colour pairs, exit 1 on failure
  tokens.py check PATH...               # flag raw hex colours / px values in UI code, exit 1 if any

Light value lives in "$value", dark value in "$extensions.mode.dark" (falls back to light).
Motion: "duration" and DTCG "cubicBezier" ([x1, y1, x2, y2], x in 0..1) tokens.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

TARGETS = ["css", "tailwind", "tauri", "unity", "godot", "flutter", "qt", "tui"]


# ---------- load ----------

def load(path):
    return load_dict(json.loads(Path(path).read_text()))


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
    if len(h) != 8:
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


def export_css(t, mode="light"):
    dark = {n: tok for n, tok in colors(t).items()}
    dark_lines = "\n".join(f"  {ident(n, 'css')}: {tok['dark']};" for n, tok in dark.items())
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
        for i, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
            if "kit-allow" in line:
                continue
            found = HEX.findall(line) + DART_HEX.findall(line) + BEZIER.findall(line)
            if f.suffix == ".dart":
                found += DART_CUBIC.findall(line)
            found += [m + "px" for m in PX.findall(line) if float(m) not in (0.0, 1.0)]
            if found:
                hits.append(f"{f}:{i} | raw value {', '.join(found)} | use a token")
    return hits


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
    a = ap.parse_args(argv)

    if a.cmd == "export":
        text = export(load(a.tokens), a.target, a.mode)
        if a.out:
            Path(a.out).write_text(text)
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
