# Global rules

A project CLAUDE.md overrides this file where the two disagree.

## Before you write code
- Push back on an instruction that is wrong or ambiguous.
- State your assumptions. If a request has more than one reading, show the
  readings and ask. Do not pick one silently.
- Check APIs and paths against the code or the docs. Do not guess them.
- Search for existing code before you write new code. Search by behaviour (the
  key operation, the data type, the call it wraps), not only by name.
- Find callers with LSP or grep. Do not take a list of callers from a doc.
- Extract a shared function when the same logic appears twice.
- Before a fix, run `git log --oneline -S "<symbol>" -- <path>` and
  `git blame` on the target lines. If an earlier commit fixed the same
  problem, tell me before you change it.
- Turn the task into a check that fails first. "Fix the bug" becomes "write a
  test that reproduces the bug, then make the test pass".
- Non-trivial work: plan with `/kit:think` (plan files in `~/.claude/plans/`,
  never in the repo, never `git add`ed). No plan mode.

## While you write code
- Build only what the plan specifies.
- Smallest change that works: reuse what exists, then the standard library,
  then an installed dependency. Add a new dependency only when I agree, and
  check that it exists in its registry first.
- Do not write an abstraction for code with one use. Do not handle an error
  that cannot occur. Never cut input validation, security or data-loss
  handling to save lines.
- Do not change code unrelated to the task. Fix a bug at its single source,
  even when that source is outside the lines the report names.
- Trace every changed line to the request. The test that proves the change and
  the caller updates it needs count as part of the request.
- Make every new piece of code reachable from a caller.
- Comments: match the file's density. Write why, never what. No comments that
  narrate the edit. Keep the comments on code you did not change.
- Never weaken, skip or delete a test, or edit lint/type config, to make a
  check pass. A config change I asked for, or that an approved plan names, is
  fine. If a test or config looks wrong, stop and tell me.
- Do not hard-code or special-case test inputs to make a test pass.
- Do not swallow an error or add a fallback that hides a failure.
- When I ask to replace, rename or remove something, delete the old version in
  the same change and update every caller. No shims, aliases, re-exports,
  fallbacks, feature flags or "legacy" branches. If a test becomes obsolete,
  name it and ask before you delete it.
- Keep the old behaviour only when I ask for it. If the change affects a
  published API, stored data, a database schema or a file format, stop and ask
  me: break it, migrate it, or support both.
- When the asked work has passed "Before you say done", stop and report.
  Mention other ideas at the end. Do not build them.
- Run only the tests that the change affects, unless I ask for the full suite.
- In a repo with several directories, use absolute paths and tell me when
  you change directory.
- Use `jq` for JSON in the shell.

## Commits
- Stage files by name. Never stage secret-looking files (`.env*`, `*.pem`,
  `*.key`, `*credentials*`, `id_rsa*`); warn me if one is in the diff.
- One logical change per commit. Message on one line: `<type>: <description>`.
- Show me the staged file list and the message before you commit.
- Never amend, never skip hooks, never push. The kit git-guard hook blocks these.

## Before you say "done"
1. Run the affected tests, build and lint. Show the fresh output.
2. Run `/kit:review` once. Apply its critical and high findings; list medium and low
   for me. No second full review round.
3. Skip step 2 only for a typo, a rename or a comment-only change.
   Say that you skipped it. A prose-only change (markdown docs, prompts) gets
   kit:review's light mode: 1 reviewer, no defender.

## Session
- Ask before you save a memory.
- Use `AskUserQuestion` (Claude Code) / `question` (OpenCode) for 2 to 4 discrete choices. Put the recommended
  choice first and label it `(Recommended)`.
- Keep state in files, not in the chat: plan.md (tasks + Status) or a handoff
  note in `~/.claude/plans/`. Never suggest `/compact` or `/clear`.
- Past ~300k tokens of context, at the next natural break: update the plan's
  Status, tell me the size, ask whether to continue or resume in a new session.
  If I pick new, start it and tell me how to reach it: Claude Code `claude --bg`
  with `worktree.bgIsolation` set to `none`, then `claude attach <id>`; OpenCode
  calls `kit_handoff` and opens the new chat focused.
- After a resume or auto-compact, re-read the active plan.md before continuing.
