#!/usr/bin/env python3
"""Soft context limit. On UserPromptSubmit and PostToolUse, read the main thread's latest token
count from the transcript; past the limit, tell Claude once per 100k band to checkpoint at the next
task boundary. Dropping a band below the limit (a compact) re-arms the warning. Never blocks anything. Limit: KIT_CONTEXT_SOFT_LIMIT (default 300000). Plans dir: KIT_PLANS_DIR (default ~/.claude/plans).
A payload with an int `tokens` skips the transcript (the OpenCode plugin sends the step's count).
"""
import json
import os
import sys
import tempfile
from pathlib import Path

LIMIT = int(os.environ.get("KIT_CONTEXT_SOFT_LIMIT", "300000"))
PLANS = os.environ.get("KIT_PLANS_DIR", "~/.claude/plans")
BAND = 100_000
TAIL_BYTES = 4_000_000  # only the end of the transcript matters
BG = ("claude --bg --settings '{\"worktree\":{\"bgIsolation\":\"none\"}}' "
      "--name \"resume: <plan>\" \"Resume <plan path>\"")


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
           "open issues; decisions go in '## Decisions'). Then tell the user the context size and ask: continue here, or "
           "resume the plan in a new session. If they pick a new session, start it: OpenCode, call `kit_handoff` "
           f"with the plan path; Claude Code, run `{BG}` with the real plan path in place of the placeholders. "
           "OpenCode focuses the new chat. Claude Code lists it in "
           "`claude agents` (Space replies, Enter attaches) or `claude attach <id>`. Don't suggest /compact or "
           f"/clear. No plan.md active? Offer to write a short handoff note to {PLANS}/ at the next natural break.")
    print(json.dumps({"hookSpecificOutput": {"hookEventName": h.get("hook_event_name", "PostToolUse"),
                                             "additionalContext": msg}}))


if __name__ == "__main__":
    main()
