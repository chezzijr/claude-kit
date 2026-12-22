#!/usr/bin/env python3
"""PreToolUse(Bash|PowerShell) guard. Blocks git commands that stage everything, skip hooks, rewrite commits,
or publish. Exit 2 + stderr = blocked (Claude sees the message). Exit 0 = no opinion.

A guard against habits, not a sandbox: it tokenizes like a shell (quotes, heredocs, ; & | ( ) $(...))
and finds git at command position. ponytail: `eval`, aliases, scripts and "$(git push)" inside double
quotes are not seen; use permission deny rules if you need a hard boundary.
"""
import json
import re
import shlex
import sys

WRAPPERS = {"sudo", "command", "builtin", "exec", "env", "time", "nohup", "nice", "xargs",
            "if", "then", "else", "elif", "do", "while", "until", "!", "{", "}"}
SEPARATORS = {";", "&", "&&", "|", "||", "(", ")", "\n", "$(", "`"}
GIT_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path", "--config-env"}
# commit short options that take a value: the rest of the cluster is that value (-mn = message "n")
COMMIT_VALUE_SHORTS = set("mFcCtSu")

HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2[ \t]*(?=\n|$|\))", re.S)
# PowerShell, first match wins, so nothing inside a string is read as syntax
PS_SYNTAX = re.compile(r"""(?P<here>@(['"])[ \t]*\r?\n.*?\n\2@) | (?P<single>'[^']*') | (?P<double>"(?:[^"`]|`.)*")
    | (?P<cont>`\r?\n) | (?P<esc>`.) | (?P<name>\$\{[^}]*\} | (?<=\S)@\{[^}]*\}) | (?P<block>[{}]|\$\()""", re.S | re.X)


def long_opt(arg, full, min_len):
    """git accepts any unambiguous prefix of a long option (--al = --all)."""
    name = arg.split("=", 1)[0]
    return len(name) >= min_len and full.startswith(name)


def ps_to_posix(m):
    """Rewrite one PowerShell construct so that shlex reads it the same way."""
    if m["single"]:
        return m[0]                                          # everything is literal, backticks too
    if m["double"]:
        return re.sub(r"`.", "_", m[0], flags=re.S)
    if m["cont"]:
        return " "
    if m["esc"]:
        return m[0][1] if m[0][1].isalnum() else "_"
    if m["block"]:
        return " ( " if m[0] == "$(" else " ; "
    return "_"                                               # here-string, ${var}, ref@{n}: one plain word


def tokens(cmd, powershell):
    if powershell:
        cmd = PS_SYNTAX.sub(ps_to_posix, cmd)
    else:
        cmd = HEREDOC.sub("<<HEREDOC", cmd)                  # heredoc bodies are data, not commands
        cmd = cmd.replace("$(", " ( ").replace("`", " ` ")
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=";&|()\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    lex.commenters = ""
    if powershell:
        lex.escape = ""                                      # C:\repo\ is a path, not an escape
    return list(lex)


def segments(cmd, powershell):
    seg = []
    for t in tokens(cmd, powershell):
        if t in SEPARATORS or set(t) <= set(";&|()\n"):
            if seg:
                yield seg
            seg = []
        else:
            seg.append(t)
    if seg:
        yield seg


def check(seg):
    i = 0
    while i < len(seg) and (seg[i] in WRAPPERS or re.fullmatch(r"\w+=.*", seg[i])
                            or (i > 0 and seg[i - 1] in WRAPPERS and seg[i].startswith("-"))):
        i += 1
    if i >= len(seg) or re.split(r"[\\/]", seg[i])[-1].lower() not in ("git", "git.exe"):
        return None
    i += 1
    while i < len(seg) and seg[i].startswith("-"):
        opt = seg[i]
        val = seg[i + 1] if opt in GIT_OPTS_WITH_ARG and i + 1 < len(seg) else opt.split("=", 1)[-1]
        if opt.startswith("-c") and val.lower().startswith("core.hookspath"):
            return "git -c core.hooksPath", "Don't bypass the repo's hooks."
        i += 2 if opt in GIT_OPTS_WITH_ARG else 1
    if i >= len(seg):
        return None
    sub, args = seg[i], seg[i + 1:]

    if sub == "push":
        return "git push", "Publishing is the user's call: say the branch is ready and let them push."

    if sub == "add":
        for a in args:
            if a == "--":
                break
            if (a in (".", "./", ":/", "*", "-A", "-u") or re.fullmatch(r"-[a-zA-Z]*[Au][a-zA-Z]*", a)
                    or long_opt(a, "--all", 4) or long_opt(a, "--update", 4)
                    or long_opt(a, "--no-ignore-removal", 6)):
                return f"git add {a}", "Stage files by name: git add path/to/file (see git status)."

    if sub == "commit":
        for a in args:
            if a == "--":
                break
            if long_opt(a, "--no-verify", 6):
                return f"git commit {a}", "Don't skip hooks. If a hook fails, show the user the failure."
            if long_opt(a, "--amend", 4):
                return f"git commit {a}", "Make a new commit instead; amending can rewrite pushed history."
            if long_opt(a, "--all", 4):
                return f"git commit {a}", "Stage files by name first, then commit without -a."
            if re.fullmatch(r"-[a-zA-Z]+", a):
                for ch in a[1:]:
                    if ch in COMMIT_VALUE_SHORTS:
                        break                                # rest of the cluster is the value
                    if ch == "n":
                        return f"git commit {a}", "Don't skip hooks (-n is --no-verify)."
                    if ch == "a":
                        return f"git commit {a}", "Stage files by name first, then commit without -a."
    return None


def main():
    try:
        h = json.load(sys.stdin.buffer)
        cmd = h.get("tool_input", {}).get("command") or ""
    except (json.JSONDecodeError, AttributeError):
        return 0                                             # not our input; don't break the session
    try:
        segs = list(segments(cmd, h.get("tool_name") == "PowerShell"))
    except ValueError:
        return 0                                             # unbalanced quotes: the shell will reject it anyway
    for seg in segs:
        hit = check(seg)
        if hit:
            print(f"git-guard: blocked `{hit[0]}`. {hit[1]}", file=sys.stderr)
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
