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


if __name__ == "__main__":
    unittest.main()
