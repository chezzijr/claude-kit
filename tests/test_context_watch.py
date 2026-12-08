"""Run: python3 -m unittest discover tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks/context_watch.py"


def turn(tokens, sidechain=False):
    return json.dumps({"type": "assistant", "isSidechain": sidechain, "message": {"usage": {
        "input_tokens": 10, "cache_creation_input_tokens": 0, "cache_read_input_tokens": tokens - 10}}})


class ContextWatch(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.tr = Path(self.d.name) / "t.jsonl"
        self.env = {**os.environ, "CLAUDE_PLUGIN_DATA": self.d.name}

    def tearDown(self):
        self.d.cleanup()

    def run_hook(self, lines, event="PostToolUse", **extra):
        self.tr.write_text("\n".join(lines) + "\n")
        payload = {"session_id": "s1", "transcript_path": str(self.tr), "hook_event_name": event, **extra}
        r = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload),
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else None

    def test_quiet_below_limit(self):
        self.assertIsNone(self.run_hook([turn(120_000)]))

    def test_warns_once_per_band(self):
        msg = self.run_hook([turn(120_000), turn(310_000)])
        self.assertIn("310k", msg)
        self.assertIn("plan.md", msg)
        self.assertIn("## Decisions", msg)
        self.assertIn("replace its '## Status'", msg)
        self.assertIn("kit_handoff", msg)
        self.assertIn("claude --bg", msg)
        self.assertIn("claude attach", msg)
        self.assertIsNone(self.run_hook([turn(340_000)]))          # same 300k band: no repeat
        self.assertIn("405k", self.run_hook([turn(405_000)]))      # next band: warn again

    def test_uses_main_thread_not_sidechain(self):
        self.assertIsNone(self.run_hook([turn(100_000), turn(500_000, sidechain=True)]))

    def test_skips_subagent_events(self):
        self.assertIsNone(self.run_hook([turn(500_000)], agent_id="abc"))

    def test_tokens_payload_warns_once(self):
        def run(tokens):
            payload = {"session_id": "s3", "tokens": tokens, "hook_event_name": "PostToolUse"}
            r = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload),
                               capture_output=True, text=True, env=self.env)
            return json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"] if r.stdout.strip() else None
        self.assertIn("310k", run(310_000))
        self.assertIsNone(run(310_000))                            # same band: no repeat
        self.assertIsNone(run(120_000))

    def test_event_name_echoed(self):
        self.tr.write_text(turn(310_000) + "\n")
        payload = {"session_id": "s2", "transcript_path": str(self.tr), "hook_event_name": "UserPromptSubmit"}
        r = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload),
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_compact_boundary_hides_old_usage(self):
        boundary = json.dumps({"type": "system", "subtype": "compact_boundary"})
        self.assertIsNone(self.run_hook([turn(348_000), boundary]))
        self.assertIsNone(self.run_hook([turn(348_000), boundary, turn(70_000)]))

    def test_warns_again_after_dropping_below(self):
        self.assertIn("310k", self.run_hook([turn(310_000)]))
        self.assertIsNone(self.run_hook([turn(70_000)]))           # compacted: state reset
        self.assertIn("320k", self.run_hook([turn(320_000)]))

    def test_small_dip_does_not_rearm(self):
        self.assertIn("310k", self.run_hook([turn(310_000)]))
        self.assertIsNone(self.run_hook([turn(295_000)]))
        self.assertIsNone(self.run_hook([turn(305_000)]))

    def test_state_path_error_is_silent(self):
        (Path(self.d.name) / "context-watch-s1").mkdir()
        self.assertIsNone(self.run_hook([turn(10_000)]))

    def test_bad_input_is_silent(self):
        r = subprocess.run([sys.executable, "-I", str(HOOK)], input="not json", capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
