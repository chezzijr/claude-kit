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
        self.assertIsNone(self.run_hook([turn(390_000)]))

    def test_warns_once_per_band(self):
        msg = self.run_hook([turn(120_000), turn(410_000)])
        self.assertIn("410k", msg)
        self.assertIn("plan.md", msg)
        self.assertIn("## Decisions", msg)
        self.assertIn("replace its '## Status'", msg)
        self.assertIn("kit_handoff", msg)
        self.assertIn("claude --bg", msg)
        self.assertIn("claude attach", msg)
        self.assertIsNone(self.run_hook([turn(440_000)]))          # same 400k band: no repeat
        self.assertIn("505k", self.run_hook([turn(505_000)]))      # next band: warn again

    def test_active_plan_starts_new_session_without_asking(self):
        msg = self.run_hook([turn(410_000)])
        settings = HOOK.parent / "handoff-settings.json"
        self.assertIn(f'--settings "{settings.as_posix()}"', msg)
        self.assertEqual(json.loads(settings.read_text()), {"worktree": {"bgIsolation": "none"}})
        self.assertIn("without asking", msg)
        self.assertNotIn("continue here", msg)
        self.assertIn("claude://code/new?q=", msg)

    def test_handoff_only_once_and_only_for_an_approved_plan(self):
        msg = self.run_hook([turn(410_000)])
        order = msg.index("start the new session without asking")
        self.assertLess(msg.index("don't start another"), order)       # the notice repeats: 500k, or after a compact
        self.assertLess(msg.index("Handed off from session s1"), order)   # recorded in plan.md, so a compact can't lose it
        self.assertLess(msg.index("the user approved"), order)
        self.assertIn("still waiting for approval", msg)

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
        self.assertIn("410k", run(410_000))
        self.assertIsNone(run(410_000))                            # same band: no repeat
        self.assertIsNone(run(120_000))

    def test_event_name_echoed(self):
        self.tr.write_text(turn(410_000) + "\n")
        payload = {"session_id": "s2", "transcript_path": str(self.tr), "hook_event_name": "UserPromptSubmit"}
        r = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload),
                           capture_output=True, text=True, env=self.env)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")

    def test_compact_boundary_hides_old_usage(self):
        boundary = json.dumps({"type": "system", "subtype": "compact_boundary"})
        self.assertIsNone(self.run_hook([turn(448_000), boundary]))
        self.assertIsNone(self.run_hook([turn(448_000), boundary, turn(70_000)]))

    def test_warns_again_after_dropping_below(self):
        self.assertIn("410k", self.run_hook([turn(410_000)]))
        self.assertIsNone(self.run_hook([turn(70_000)]))           # compacted: state reset
        self.assertIn("420k", self.run_hook([turn(420_000)]))

    def test_small_dip_does_not_rearm(self):
        self.assertIn("410k", self.run_hook([turn(410_000)]))
        self.assertIsNone(self.run_hook([turn(395_000)]))
        self.assertIsNone(self.run_hook([turn(405_000)]))

    def test_state_path_error_is_silent(self):
        (Path(self.d.name) / "context-watch-s1").mkdir()
        self.assertIsNone(self.run_hook([turn(10_000)]))

    def test_bad_input_is_silent(self):
        r = subprocess.run([sys.executable, "-I", str(HOOK)], input="not json", capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
