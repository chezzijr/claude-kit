"""Run: python3 -m unittest tests/test_hooks_launch.py"""
import contextlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
SH = shutil.which("sh")


def bash_call(command):
    return json.dumps({"tool_input": {"command": command}}, ensure_ascii=False).encode()


class RunSh(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def shim(self, name, body):
        p = Path(self.d.name) / name
        p.write_text(f"#!{SH}\n{body}\n")
        p.chmod(0o755)

    def guard(self, command):
        return subprocess.run([SH, str(HOOKS / "run.sh"), "git_guard.py"], input=bash_call(command),
                              capture_output=True, env={**os.environ, "PATH": self.d.name})

    def assert_guards(self):
        r = self.guard("git push")
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn(b"git-guard: blocked", r.stderr)
        self.assertEqual(self.guard("git status").returncode, 0)

    def test_only_python(self):
        self.shim("python", f'exec "{sys.executable}" "$@"')
        self.assert_guards()

    def test_broken_python3_is_skipped(self):
        self.shim("python3", 'echo "Python was not found"; exit 49')   # the Microsoft Store stub
        self.shim("python", f'exec "{sys.executable}" "$@"')
        self.assert_guards()

    def test_no_python(self):
        r = self.guard("git push")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn(b"no working Python", r.stderr)


class Utf8Stdin(unittest.TestCase):
    def run_main(self, name, raw):
        spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        out = io.StringIO()
        with mock.patch.object(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw), encoding="cp1252")), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            return module.main(), out.getvalue()

    def test_guard(self):
        self.assertEqual(self.run_main("git_guard", bash_call('git commit -m "Á" && git push'))[0], 2)

    def test_context_watch(self):
        payload = {"session_id": "s1", "tokens": 900_000, "prompt": "Á"}
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_PLUGIN_DATA"}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tempfile, "tempdir", d), \
                mock.patch.dict(os.environ, env, clear=True):
            out = self.run_main("context_watch", json.dumps(payload, ensure_ascii=False).encode())[1]
            self.assertIn("900k", out)
            self.assertTrue((Path(d) / "context-watch-s1").exists())


class HooksJson(unittest.TestCase):
    def test_guard_covers_powershell(self):
        entry = json.loads((HOOKS / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
        for tool in ("Bash", "PowerShell"):
            self.assertTrue(re.fullmatch(entry["matcher"], tool), tool)


if __name__ == "__main__":
    unittest.main()
