#!/usr/bin/env python3
"""Soft context limit. On UserPromptSubmit and PostToolUse, read the main thread's latest token
count from the transcript; past the limit, tell Claude once per 100k band to checkpoint at the next
task boundary. Dropping a band below the limit (a compact) re-arms the warning. Never blocks anything. Limit: KIT_CONTEXT_SOFT_LIMIT (default 400000). Plans dir: KIT_PLANS_DIR (default ~/.claude/plans).
A payload with an int `tokens` skips the transcript (the OpenCode plugin sends the step's count).
"""
import json
import os
import sys
import tempfile
from pathlib import Path

LIMIT = int(os.environ.get("KIT_CONTEXT_SOFT_LIMIT", "400000"))
PLANS = os.environ.get("KIT_PLANS_DIR", "~/.claude/plans")
BAND = 100_000
TAIL_BYTES = 4_000_000  # only the end of the transcript matters
SETTINGS = (Path(__file__).resolve().parent / "handoff-settings.json").as_posix()
BG = f'claude --bg --settings "{SETTINGS}" --name "resume: <plan>" "Resume <plan path>"'


def context_tokens(transcript):
    with open(transcript, "rb") as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - TAIL_BYTES))
        lines = f.read().decode("utf-8", "ignore").splitlines()
    for line in reversed(lines):
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") == "system" and e.get("subtype") == "compact_boundary":
            return 0                     # older usage is from before the compact
        u = e.get("message", {}).get("usage") if e.get("type") == "assistant" else None
        if u and not e.get("isSidechain"):
            return u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("cache_read_input_tokens", 0)
    return 0


def main():
    try:
        h = json.load(sys.stdin.buffer)
        if h.get("agent_id"):            # subagent tool call: its context isn't ours
            return
        tokens = h["tokens"] if isinstance(h.get("tokens"), int) else context_tokens(h["transcript_path"])
    except Exception:
        return                           # never break the session over a status hint
    state = Path(os.environ.get("CLAUDE_PLUGIN_DATA", tempfile.gettempdir())) / f"context-watch-{h.get('session_id', 'x')}"
    if tokens < LIMIT:
        if tokens < LIMIT - BAND:        # well under (a compact): warn again next time
            try:
                state.unlink(missing_ok=True)
            except OSError:
                pass
        return
    band = tokens // BAND
    try:
        if state.exists() and int(state.read_text() or 0) >= band:
            return
        state.write_text(str(band))
    except OSError:
        pass
    msg = (f"Context is at {tokens // 1000}k tokens (soft limit {LIMIT // 1000}k). Don't stop mid-task. "
           "Finish the current task, tick it in plan.md, and replace its '## Status' section (done, next, "
           "open issues; decisions go in '## Decisions'). Wait for or stop this session's own background work: two "
           "sessions must never edit one checkout. If this session already started a new session for this plan (an earlier "
           "`kit_handoff` or `claude --bg` call here; not sure after a compact: a `resume: <plan>` entry in "
           "`claude agents --json` with a `startedAt` newer than this session), don't start another: tell the user to continue "
           "there, and stop. Otherwise, if this session is building a plan.md the user approved, start the new session without asking: "
           f"OpenCode, call `kit_handoff` with the plan path; Claude Code, run `{BG}` with real values in place of the "
           "placeholders. Tell the user the context size and how to reach the new session (OpenCode focuses the new "
           "chat; Claude Code: `claude attach <id>`, or `claude agents`), then stop working here. If the start fails "
           "or is denied, show the error and the command, and ask the user what to do. "
           "Only if the user asked for Claude Desktop, open this link instead: "
           "`claude://code/new?q=<prompt>&folder=<repo path>`, where the prompt is `Resume <plan path>`, the folder is "
           "the absolute repo path, and both are URL-encoded. Open it with `xdg-open \"<url>\"` (Linux), "
           "`open \"<url>\"` (macOS) or `powershell.exe -NoProfile -Command \"Start-Process '<url>'\"` (Windows). "
           "Tell the user to confirm the folder, and that they may need to press Enter. "
           "Plan still waiting for approval: don't hand it off, ask the user. "
           f"No plan.md: offer to write a short handoff note to {PLANS}/ at the next natural break, and ask "
           "whether to start a new session from it. Don't suggest /compact or /clear.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": h.get("hook_event_name", "PostToolUse"),
                                             "additionalContext": msg}}))


if __name__ == "__main__":
    main()
