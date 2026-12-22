"""Run: python3 -m unittest discover tests"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "skills/design/scripts/tokens.py"
EXAMPLE = ROOT / "skills/design/references/tokens.example.json"
sys.path.insert(0, str(SCRIPT.parent))
import tokens  # noqa: E402

TINY = {
    "color": {
        "bg": {"$type": "color", "$value": "#ffffff", "$extensions": {"mode": {"dark": "#101418"}}},
        "fg": {"$type": "color", "$value": "#000000", "$extensions": {"mode": {"dark": "#e6e7ea"}}},
        "text": {"$type": "color", "$value": "{color.fg}"},
    },
    "space": {"md": {"$type": "dimension", "$value": "16px"}},
}


def run(*args):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), *args], capture_output=True, text=True)


class Parse(unittest.TestCase):
    def test_flatten_and_alias(self):
        t = tokens.load_dict(TINY)
        self.assertEqual(t["color.text"]["value"], "#000000")
        self.assertEqual(t["color.text"]["dark"], "#e6e7ea")  # alias follows dark mode too
        self.assertEqual(t["space.md"]["type"], "dimension")

    def test_unknown_alias_fails(self):
        with self.assertRaises(ValueError):
            tokens.load_dict({"a": {"$type": "color", "$value": "{nope.x}"}})


class Contrast(unittest.TestCase):
    def test_ratio(self):
        self.assertAlmostEqual(tokens.contrast("#ffffff", "#000000"), 21.0, places=1)
        self.assertAlmostEqual(tokens.contrast("#777777", "#ffffff"), 4.48, places=2)

    def test_report_fails_low_pair(self):
        bad = json.loads(json.dumps(TINY))
        bad["color"]["fg"]["$value"] = "#dddddd"
        rows = tokens.contrast_report(tokens.load_dict(bad))
        self.assertTrue(any(r["pair"] == "fg/bg" and r["mode"] == "light" and not r["ok"] for r in rows))
        self.assertTrue(all(r["ok"] for r in rows if r["mode"] == "dark"))


class Export(unittest.TestCase):
    def setUp(self):
        self.t = tokens.load_dict(TINY)

    def test_css(self):
        css = tokens.export(self.t, "css")
        self.assertIn(":root {", css)
        self.assertIn("--color-bg: #ffffff;", css)
        self.assertIn('[data-theme="dark"]', css)
        self.assertIn("--color-bg: #101418;", css)
        self.assertIn("--space-md: 16px;", css)

    def test_tui(self):
        out = json.loads(tokens.export(self.t, "tui"))
        self.assertEqual(out["light"]["color-fg"]["truecolor"], "\x1b[38;2;0;0;0m")
        self.assertEqual(out["light"]["color-fg"]["ansi256"], 16)
        self.assertEqual(out["dark"]["color-bg"]["rgb"], [16, 20, 24])

    def test_every_target_has_every_token(self):
        t = tokens.load(EXAMPLE)
        for target in tokens.TARGETS:
            out = tokens.export(t, target)
            self.assertTrue(out.strip(), target)
            if target in ("qt", "tauri"):
                continue  # qt is a stylesheet using semantic colours; tauri = css
            for name, tok in t.items():
                if target == "tailwind" and name.startswith("breakpoint."):
                    self.assertIn(f'"{tok["value"]}"', out)  # media queries can't use var()
                    continue
                self.assertIn(tokens.ident(name, target), out, f"{target}: {name}")

    def test_cli_export(self):
        r = run("export", "css", str(EXAMPLE))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("--color-accent", r.stdout)


class Check(unittest.TestCase):
    def test_flags_raw_values(self):
        with tempfile.TemporaryDirectory() as d:
            ui = Path(d) / "button.css"
            ui.write_text(".b { color: #ff0000; padding: 13px; border: 1px solid var(--color-border); }\n")
            ok = Path(d) / "ok.tsx"
            ok.write_text("<div style={{ padding: 'var(--space-md)' }} />\n")
            tok = Path(d) / "tokens.css"
            tok.write_text(":root { --color-bg: #ffffff; }\n")
            r = run("check", d)
            self.assertEqual(r.returncode, 1)
            self.assertIn("button.css:1", r.stdout)
            self.assertIn("#ff0000", r.stdout)
            self.assertIn("13px", r.stdout)
            self.assertNotIn("1px", r.stdout.replace("13px", ""))
            self.assertNotIn("ok.tsx", r.stdout)
            self.assertNotIn("tokens.css", r.stdout)

    def test_clean_passes(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.css").write_text(".a { color: var(--color-fg); }\n")
            self.assertEqual(run("check", d).returncode, 0)


class ReviewFixes(unittest.TestCase):
    def test_check_scans_repo_under_a_build_dir(self):  # T1
        with tempfile.TemporaryDirectory() as d:
            app = Path(d) / "build" / "app"
            app.mkdir(parents=True)
            (app / "a.css").write_text(".a { color: #ff0000; }\n")
            (app / "node_modules").mkdir()
            (app / "node_modules" / "x.css").write_text(".x { color: #00ff00; }\n")
            r = run("check", str(app))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("#ff0000", r.stdout)
            self.assertNotIn("#00ff00", r.stdout)

    def test_check_missing_path_errors(self):  # T1
        self.assertEqual(run("check", "/nonexistent/kit-test").returncode, 2)

    def test_duration_object_form(self):  # T2
        t = tokens.load_dict({"motion": {"fast": {"$type": "duration", "$value": {"value": 200, "unit": "ms"}}}})
        self.assertIn("--motion-fast: 200ms;", tokens.export(t, "css"))
        self.assertIn("Duration(milliseconds: 200)", tokens.export(t, "flutter"))
        self.assertIn("0.2", tokens.export(t, "godot"))

    def test_alpha_kept_and_composited(self):  # T3
        self.assertLess(tokens.contrast("#00000000", "#ffffff"), 1.01)  # transparent fg = bg
        t = tokens.load_dict({"color": {"scrim": {"$type": "color", "$value": "#00000080"}}})
        self.assertIn("Color(0x80000000)", tokens.export(t, "flutter"))

    def test_alias_chain_type(self):  # T4
        t = tokens.load_dict({"color": {"base": {"$type": "color", "$value": "#123456"}},
                              "x": {"mid": {"$value": "{color.base}"}, "top": {"$value": "{x.mid}"}}})
        self.assertEqual(t["x.top"]["type"], "color")

    def test_contrast_with_no_pairs_fails(self):  # T5
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "t.json"
            p.write_text(json.dumps({"color": {"brand": {"$type": "color", "$value": "#ff0000"}}}))
            self.assertEqual(run("contrast", str(p)).returncode, 1)

    def test_tailwind_groups(self):  # T6
        t = tokens.load_dict({"size": {"icon": {"$type": "dimension", "$value": "20px"}},
                              "font": {"size": {"md": {"$type": "dimension", "$value": "15px"}}},
                              "z": {"modal": {"$type": "number", "$value": 50}}})
        out = tokens.export(t, "tailwind")
        self.assertNotIn('"extend": {\n    "extend"', out)
        self.assertIn('"spacing"', out)
        self.assertIn('"icon": "var(--size-icon)"', out)
        self.assertIn('"md": "var(--font-size-md)"', out)

    def test_string_font_weight(self):  # T7
        t = tokens.load_dict({"font": {"weight": {"b": {"$type": "fontWeight", "$value": "bold"}}}})
        self.assertIn("FontWeight.w700", tokens.export(t, "flutter"))

    def test_tailwind_is_valid_js(self):  # TEST1: at least one exporter is syntax-checked
        import shutil
        if not shutil.which("node"):
            self.skipTest("node not installed")
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "tailwind.config.mjs"
            f.write_text(tokens.export(tokens.load(EXAMPLE), "tailwind"))
            r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


CURVES = {"motion": {"ease": {"out": {"$type": "cubicBezier", "$value": [0.23, 1, 0.32, 1]}}}}


class CubicBezier(unittest.TestCase):
    def test_cubic_bezier_exports(self):
        t = tokens.load_dict(CURVES)
        self.assertIn("--motion-ease-out: cubic-bezier(0.23, 1, 0.32, 1);", tokens.export(t, "css"))
        self.assertIn('"transitionTimingFunction"', tokens.export(t, "tailwind"))
        flutter = tokens.export(t, "flutter")
        self.assertIn("Cubic(0.23, 1.0, 0.32, 1.0)", flutter)
        self.assertIn("import 'package:flutter/animation.dart';", flutter)
        self.assertIn("[0.23, 1.0, 0.32, 1.0]", tokens.export(t, "godot"))
        unity = tokens.export(t, "unity")
        self.assertNotIn("cubic-bezier", unity.split(":root")[1].split("}")[0])  # not a USS variable
        self.assertIn("cubic-bezier(0.23, 1, 0.32, 1)", tokens.export(t, "tui"))

    def test_cubic_bezier_invalid(self):
        for bad in ([1.5, 0, 0.3, 1], [0.2, 0, 0.3], ["a", 0, 0.3, 1], "ease-out",
                    [0.2, float("nan"), 0.3, 1], [0.2, 0, 0.3, float("inf")]):
            t = tokens.load_dict({"e": {"$type": "cubicBezier", "$value": bad}})
            with self.assertRaises(ValueError, msg=bad):
                tokens.export(t, "css")

    def test_check_flags_raw_cubic_bezier(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.css").write_text(".a { transition: opacity var(--motion-duration-fast) cubic-bezier(0.2, 0, 0, 1); }\n")
            (Path(d) / "ok.css").write_text(".a { transition-timing-function: var(--motion-ease-out); }\n")
            r = run("check", d)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("a.css:1", r.stdout)
            self.assertNotIn("ok.css", r.stdout)

    def test_tailwind_motion_keys(self):
        t = tokens.load_dict({"motion": {"duration": {"fast": {"$type": "duration", "$value": "160ms"}},
                                         **CURVES["motion"]}})
        out = tokens.export(t, "tailwind")
        self.assertIn('"fast": "var(--motion-duration-fast)"', out)
        self.assertIn('"out": "var(--motion-ease-out)"', out)

    def test_tailwind_motion_keys_dont_collide(self):
        dur = lambda v: {"$type": "duration", "$value": v}  # noqa: E731
        t = tokens.load_dict({"motion": {"duration": {"fast": dur("160ms")},
                                         "toast": {"duration": {"fast": dur("400ms")}}}})
        out = tokens.export(t, "tailwind")
        self.assertIn('"fast": "var(--motion-duration-fast)"', out)
        self.assertIn('"toast-fast": "var(--motion-toast-duration-fast)"', out)
        clash = tokens.load_dict({"motion": {"fast": dur("120ms"), "duration": {"fast": dur("160ms")}}})
        with self.assertRaises(ValueError):
            tokens.export(clash, "tailwind")

    def test_unity_curve_comment(self):
        out = tokens.export(tokens.load_dict(CURVES), "unity")
        self.assertIn("USS has no cubic-bezier", out)
        self.assertNotIn("take it inline", [l for l in out.splitlines() if "ease-out" in l][0])

    def test_check_flags_raw_dart_cubic(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.dart").write_text("final c = Cubic(0.2, 0, 0, 1);\n")
            r = run("check", d)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("Cubic(0.2, 0, 0, 1)", r.stdout)

    def test_check_ignores_cubic_outside_dart_literals(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.dart").write_text('Text("Cubic(x)");\n')
            (Path(d) / "b.py").write_text("curve = Cubic(0.2, 0, 0, 1)\n")
            r = run("check", d)
            self.assertEqual(r.returncode, 0, r.stdout)


ACCENTS = ["#b93a0b", "#2f6f4f", "#ffeb3b", "#0b1b3f", "#7c3aed", "#00bcd4"]
STRATEGIES = ["restrained", "committed", "full", "drenched"]
SLOTS = {"bg", "surface", "fg", "muted", "border", "accent", "accent-fg", "danger", "ok", "focus"}


def hue_gap(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


class Palette(unittest.TestCase):
    def test_roundtrip(self):
        for h in ["#b93a0b", "#ffffff", "#000000", "#2f6f4f"]:
            self.assertEqual(tokens.oklch_to_hex(*tokens.hex_to_oklch(h)), h)

    def test_passes_contrast(self):
        for a in ACCENTS:
            for s in STRATEGIES:
                rows = tokens.contrast_report(tokens.load_dict(tokens.palette(a, s)))
                self.assertTrue(rows, (a, s))
                bad = [r for r in rows if not r["ok"]]
                self.assertEqual(bad, [], (a, s))

    def test_neutrals_tinted(self):
        accent_h = tokens.hex_to_oklch("#2f6f4f")[2]
        t = tokens.load_dict(tokens.palette("#2f6f4f", "restrained"))
        for field in ("value", "dark"):
            self.assertLess(hue_gap(tokens.hex_to_oklch(t["color.bg"][field])[2], accent_h), 20, field)
        drenched = tokens.load_dict(tokens.palette("#2f6f4f", "drenched"))
        self.assertGreater(tokens.hex_to_oklch(drenched["color.bg"]["value"])[1],
                           tokens.hex_to_oklch(t["color.bg"]["value"])[1])

    def test_lightness_extremes(self):
        # L is exactly 0 for black; the start value itself must be tried
        for a in ("#000000", "#000", "#ffffff"):
            rows = tokens.contrast_report(tokens.load_dict(tokens.palette(a)))
            self.assertTrue(rows and all(r["ok"] for r in rows), a)

    def test_dark_values_are_lighter(self):
        for a in ACCENTS:
            t = tokens.load_dict(tokens.palette(a))
            for name in ("accent", "danger", "ok"):
                self.assertGreaterEqual(tokens.hex_to_oklch(t[f"color.{name}"]["dark"])[0], 0.69, (a, name))

    def test_cli(self):
        r = run("palette", "--accent", "#2f6f4f")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(set(json.loads(r.stdout)["color"]), SLOTS)
        r = run("palette", "--accent", "nothex")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(r.stdout, "")
        self.assertIn("not a hex colour: nothex", r.stderr)

    def test_rgba_rejects_non_hex_characters(self):
        for bad in ("nothex", "#gggggg", "#12g"):
            with self.assertRaisesRegex(ValueError, f"not a hex colour: {bad}"):
                tokens.rgba(bad)


class Preview(unittest.TestCase):
    def setUp(self):
        self.t = tokens.load(EXAMPLE)

    def test_one_file(self):
        page = tokens.preview_html([("example", self.t, None)])
        for name in tokens.colors(self.t):
            self.assertIn(tokens.ident(name, "css"), page)
        self.assertIn(self.t["color.accent"]["value"], page)
        self.assertIn(self.t["color.accent"]["dark"], page)
        for row in tokens.contrast_report(self.t):
            self.assertIn(row["pair"], page)
        self.assertIn("data-theme", page)
        self.assertIn("<button", page)
        for banned in ("<script src", "<link", "@import", "http"):
            self.assertNotIn(banned, page)

    def test_two_files_two_columns(self):
        page = tokens.preview_html([("a", self.t, None), ("b", tokens.load_dict(TINY), None)])
        self.assertEqual(page.count('<section class="cand '), 2)
        self.assertIn(".cand-1 {", page)
        self.assertIn(".cand-2 {", page)

    def test_escapes_text(self):
        page = tokens.preview_html([("x", self.t, "<script>alert(1)</script>")])
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", page)
        self.assertNotIn("<script>alert(1)", page)

    def test_rejects_markup_in_css(self):
        bad = json.loads(EXAMPLE.read_text())
        bad["font"]["family"]["body"]["$value"] = ["x</style><script>alert(1)</script>"]
        with self.assertRaises(ValueError):
            tokens.preview_html([("x", tokens.load_dict(bad), None)])

    def test_rejects_text_that_escapes_css(self):
        cases = {
            "attribute": ("color", 'x" onfocus="alert(1)', {"$type": "color", "$value": "#123456"}),
            "var": ("space", "y);background:url(//h/b", {"$type": "dimension", "$value": "4px"}),
            "colour": ("color", "extra", {"$type": "color", "$value": "url(//h/x)"}),
            "rule": ("radius", "z", {"$type": "dimension", "$value": "0; } body { color: red"}),
        }
        for why, (group, key, tok) in cases.items():
            bad = json.loads(EXAMPLE.read_text())
            bad[group][key] = tok
            with self.assertRaises(ValueError, msg=why):
                tokens.preview_html([("x", tokens.load_dict(bad), None)])

    def test_rejects_non_hex_in_colour_slots(self):
        def collide(b):
            b["color-bg"] = {"$type": "dimension", "$value": "url(//h/x.png)"}

        def retype(b):
            b["color"]["border"] = {"$type": "dimension", "$value": 'image-set("//h/y.png" 1x)'}

        def alias(b):
            b["zz"] = {"$value": "url(//h/z)"}
            b["color"]["border"] = {"$value": "{zz}"}

        def colour_object(b):
            b["color"]["bg"]["$value"] = {"colorSpace": "srgb", "components": [1, 1, 1]}

        for case in (collide, retype, alias, colour_object):
            bad = json.loads(EXAMPLE.read_text())
            case(bad)
            with self.assertRaises(ValueError, msg=case.__name__):
                tokens.preview_html([("x", tokens.load_dict(bad), None)])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "p.html"
            r = run("preview", str(EXAMPLE), "-o", str(out))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f"wrote {out}", r.stdout)
            self.assertIn('<section class="cand ', out.read_text())
        r = run("preview", "missing.json")
        self.assertEqual(r.returncode, 2)
        self.assertIn("no such file: missing.json", r.stderr)
        r = run("preview", *[str(EXAMPLE)] * 4)
        self.assertEqual(r.returncode, 2)
        self.assertIn("1 to 3", r.stderr)


class Encoding(unittest.TestCase):
    def test_never_uses_the_locale_encoding(self):  # Windows defaults to cp1252
        with tempfile.TemporaryDirectory() as d:
            ui = Path(d) / "a.css"
            ui.write_text("a { color: var(--color-fg); }\n", encoding="utf-8")
            for args in (
                ["contrast", str(EXAMPLE)],
                ["check", str(ui)],
                ["preview", str(EXAMPLE), "-o", str(Path(d) / "p.html")],
                ["export", "css", str(EXAMPLE), "-o", str(Path(d) / "t.css")],
            ):
                with self.subTest(args[0]):
                    r = subprocess.run(
                        [sys.executable, "-I", "-X", "warn_default_encoding", "-W", "error::EncodingWarning",
                         str(SCRIPT), *args], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
