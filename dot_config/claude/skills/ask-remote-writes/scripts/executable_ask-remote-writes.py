#!/usr/bin/python3 -I
"""Claude PreToolUse hook: ask before git, gh and glab commands that write to a remote or print a token."""

import json
import os
import re
import shlex
import subprocess
import sys

SHELLS = {"bash", "sh", "zsh", "dash"}
COMMAND_RUNNERS = {"ssh", "hc", "watch"}
SHELL_KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "time", "noglob", "nocorrect"}
ZSH_PUSH_SHORTCUTS = {
    "gp", "gpd", "gpf", "gpf!", "gpoat", "gpod", "gpsup", "gpsupf", "gpu", "gpv",
    "ggf", "ggfl", "ggp", "ggpnp", "ggpush", "grename", "gsd", "git-svn-dcommit-push",
}  # fmt: skip
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}
FORGE_VALUE_OPTIONS = {"-R", "--repo", "--hostname"}

ASSIGNMENT = re.compile(r"[A-Za-z_]\w*\+?=")
HEREDOC = re.compile(r"^(.*?)<<-?[ \t]*(['\"\\]?)(\w+)['\"]?([^\n]*)\n(.*?)^[ \t]*\3[ \t]*$", re.S | re.M)
UNPARSED_WRITE = re.compile(
    r"\b(git|gh|glab|g)\b.*\b(push|send-pack|dcommit|credential|merge|accept|delete|sync|api|token)\b", re.S
)


def strip_heredocs(text: str) -> str:
    """Drop heredoc bodies that no shell executes, such as commit messages."""

    def replace(m: re.Match) -> str:
        before, quote, _, after, body = m.groups()
        line = before.rsplit("\n", 1)[-1] + after
        if any(os.path.basename(w) in SHELLS | COMMAND_RUNNERS for w in re.split(r"[\s;&|()\"]+", line)):
            kept = body
        elif quote:
            kept = ""
        else:
            kept = "\n".join(substitutions(body, heredoc=True))
        return f"{before} {after}\n{kept}\n"

    return HEREDOC.sub(replace, text)


def substitutions(text: str, heredoc: bool = False) -> list[str]:
    """The bodies of $(...), <(...), >(...) and backticks outside single quotes."""
    found = []
    i, double = 0, False
    while i < len(text):
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == '"' and not heredoc:
            double = not double
        elif c == "'" and not double and not heredoc:
            end = text.find("'", i + 1)
            i = len(text) if end < 0 else end
        elif c == "`":
            end = text.find("`", i + 1)
            end = len(text) if end < 0 else end
            found.append(text[i + 1 : end])
            i = end
        elif c in "$<>" and text[i + 1 : i + 2] == "(":
            depth, end = 1, i + 2
            while end < len(text) and depth:
                depth += {"(": 1, ")": -1}.get(text[end], 0)
                end += 1
            found.append(text[i + 2 : end - 1 if depth == 0 else end])
            i = end - 1
        i += 1
    return found


def split_commands(text: str) -> list[list[str]]:
    lexer = shlex.shlex(text.replace("\\\n", " "), posix=True, punctuation_chars=";&|()<>\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    lexer.commenters = ""
    commands = [[]]
    for word in lexer:
        if word and set(word) <= set(";&|()<>\n"):
            commands.append([])
        else:
            commands[-1].append(word)
    return [c for c in commands if c]


def split_options(args: list[str], value_options: set[str]) -> tuple[list[str], list[str]]:
    """Split args into the leading options with their values, and the rest."""
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in value_options else 1
    return args[:i], args[i:]


def check_git(args: list[str]) -> str | None:
    options, rest = split_options(args, GIT_VALUE_OPTIONS)
    if any(o.startswith("alias.") for o in options):
        return "git with an inline alias"
    match rest:
        case [("push" | "send-pack") as sub, *_]:
            return f"git {sub}"
        case ["subtree" | "lfs" as sub, *more] if "push" in more:
            return f"git {sub} push"
        case ["svn", *more] if "dcommit" in more:
            return "git svn dcommit"
        case ["credential", *more] if "fill" in more:
            return "git credential fill"
    return None


def check_api(tool: str, args: list[str]) -> str | None:
    method, fields = None, False
    for i, arg in enumerate(args):
        if arg in ("-X", "--method"):
            method = args[i + 1] if i + 1 < len(args) else ""
        elif arg.startswith("--method="):
            method = arg.split("=", 1)[1]
        elif arg.startswith("-X"):
            method = arg[2:].removeprefix("=")
        elif re.match(r"-[fF]|--(field|raw-field|input|form)\b", arg):
            fields = True
    if "graphql" in args:
        query = " ".join(args)
        return None if "{" in query and "mutation" not in query else f"{tool} api graphql mutation"
    if method is None:
        method = "POST" if fields else "GET"
    return None if method.upper() in ("GET", "HEAD") else f"{tool} api write"


def check_forge(tool: str, args: list[str]) -> str | None:
    words = []
    rest = args
    while rest:
        _, rest = split_options(rest, FORGE_VALUE_OPTIONS)
        words += rest[:1]
        rest = rest[1:]
    group, sub = (words + ["", ""])[:2]
    if group == "api":
        return check_api(tool, args)
    if group == "search":
        return None
    if (group, sub) in {("pr", "merge"), ("mr", "merge"), ("mr", "accept"), ("repo", "sync")}:
        return f"{tool} {group} {sub}"
    if (group, sub) == ("repo", "create") and any(a.startswith("--push") for a in args):
        return f"{tool} repo create --push"
    for word in words[1:3]:
        if word in ("delete", "delete-asset") or word.endswith("-delete"):
            return f"{tool} {group} {word}"
    if group == "auth" and sub in ("token", "git-credential"):
        return f"{tool} auth {sub}"
    if (group, sub) == ("auth", "status") and any(re.match(r"-\w*t|--show-token", a) for a in args):
        return f"{tool} auth status --show-token"
    if (group, sub) == ("config", "get") and "token" in words:
        return f"{tool} config get token"
    return None


def check_command(words: list[str]) -> str | None:
    start = 0
    while start < len(words) and (words[start] in SHELL_KEYWORDS or ASSIGNMENT.match(words[start])):
        start += 1
    words = words[start:]
    if not words:
        return None
    if words[0] in ZSH_PUSH_SHORTCUTS:
        return f"{words[0]} (pushes)"
    if words[0] == "g":
        words = ["git", *words[1:]]
    for i, word in enumerate(words):
        name, args = os.path.basename(word), words[i + 1 :]
        reason = None
        if name == "git":
            reason = check_git(args)
        elif name in ("gh", "glab"):
            reason = check_forge(name, args)
        elif name == "eval":
            reason = check(" ".join(args))
        elif name in SHELLS:
            flag = next((n for n, a in enumerate(args) if re.fullmatch(r"-\w*c", a)), None)
            if flag is not None and flag + 1 < len(args):
                reason = check(args[flag + 1])
        elif name in COMMAND_RUNNERS:
            reason = next((r for a in args if " " in a and (r := check(a))), None)
        if reason:
            return reason
    return None


def check(text: str) -> str | None:
    """Why the command needs approval, or None."""
    try:
        text = strip_heredocs(text)
        for words in split_commands(text):
            if reason := check_command(words):
                return reason
        return next((r for body in substitutions(text) if (r := check(body))), None)
    except (ValueError, RecursionError):
        return "possible remote write in a command the hook cannot parse" if UNPARSED_WRITE.search(text) else None


def log(reason: str, session: str) -> None:
    try:
        dotlog = os.path.expanduser("~/.local/bin/dotlog")
        args = [dotlog, "ask-remote-writes", "info", "asked for approval", f"rule={reason}", f"session={session}"]
        subprocess.run(args, timeout=2, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        pass


def main() -> None:
    raw = sys.stdin.read()
    session = ""
    try:
        event = json.loads(raw)
        session = event.get("session_id", "")
        reason = check(event["tool_input"]["command"])
    except Exception:
        reason = "possible remote write; the hook failed to check it" if UNPARSED_WRITE.search(raw) else None
    if not reason:
        return
    output = {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": f"Needs your approval: {reason}",
    }
    print(json.dumps({"hookSpecificOutput": output}), flush=True)
    log(reason, session)


if __name__ == "__main__":
    main()
