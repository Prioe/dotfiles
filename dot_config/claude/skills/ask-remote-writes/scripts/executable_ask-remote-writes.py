#!/usr/bin/python3 -I
"""Claude PreToolUse hook: ask before git, gh and glab commands that write to a remote or print a token."""

import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator

SHELLS = {"bash", "sh", "zsh", "dash", "script"}
COMMAND_RUNNERS = {"ssh", "watch"}
HC_VALUE_OPTIONS = {"--name", "--cwd", "--on", "--label", "--parent", "--timeout"}
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--attr-source"}
FORGE_VALUE_OPTIONS = {"-R", "--repo", "--hostname"}

# Not the mise shim: it fails in projects whose mise config is not trusted.
MISE_SHFMT = os.path.expanduser("~/.local/share/mise/installs/shfmt/latest/shfmt")
# Stands in for expansions whose value is unknown; must stay valid shell.
UNKNOWN = "$_"
UNPARSED_WRITE = re.compile(
    r"\b(git|gh|glab)\b.*\b(push|send-pack|dcommit|credential|merge|accept|delete|sync|api|token)\b", re.S
)


class ParseError(Exception):
    pass


def parse(text: str) -> dict:
    shfmt = MISE_SHFMT if os.access(MISE_SHFMT, os.X_OK) else shutil.which("shfmt")
    if not shfmt:
        raise ParseError("shfmt is not installed")
    proc = subprocess.run([shfmt, "-ln", "bash", "--to-json"], input=text, capture_output=True, text=True, timeout=5)
    if proc.returncode != 0:
        raise ParseError("shfmt cannot parse the command")
    return json.loads(proc.stdout)


def nodes(tree: object) -> Iterator[dict]:
    if isinstance(tree, dict):
        yield tree
        tree = list(tree.values())
    if isinstance(tree, list):
        for child in tree:
            yield from nodes(child)


def word_text(word: dict, quoted: bool = False) -> str:
    """The value of a shell word, with UNKNOWN in place of expansions."""
    text = ""
    for part in word.get("Parts", []):
        value = part.get("Value", "")
        match part["Type"]:
            case "Lit":
                text += re.sub(r'\\([$`"\\\n])' if quoted else r"\\(.)", r"\1", value, flags=re.S)
            case "SglQuoted":
                text += value
            case "DblQuoted":
                text += word_text(part, quoted=True)
            case _:
                text += UNKNOWN
    return text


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


def check_hc(args: list[str]) -> str | None:
    """hc runs a single string as a shell command; other text is a prompt for an agent."""
    if args[:1] not in (["run"], ["exec"]):
        return None
    _, rest = split_options(args[1:], HC_VALUE_OPTIONS)
    return check(rest[0]) if len(rest) == 1 else None


def check_words(words: list[str]) -> str | None:
    """Check each word as a possible command name, to see through env, timeout, xargs and the like."""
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
        elif name == "hc":
            reason = check_hc(args)
        elif name in COMMAND_RUNNERS:
            reason = next((r for a in args if " " in a and (r := check(a))), None)
        if reason:
            return reason
    return None


def check(text: str) -> str | None:
    """Why the command needs approval, or None."""
    try:
        tree = parse(text)
    except (ParseError, OSError, ValueError, subprocess.SubprocessError) as e:
        cause = e if isinstance(e, ParseError) else "shfmt failed"
        return f"possible remote write ({cause})" if UNPARSED_WRITE.search(text) else None

    found = list(nodes(tree))
    commands = [[word_text(w) for w in n.get("Args", [])] for n in found if n.get("Type") == "CallExpr"]
    for words in commands:
        if reason := check_words(words):
            return reason

    names = {os.path.basename(w) for words in commands for w in words}
    if names & (SHELLS | COMMAND_RUNNERS):
        for node in found:
            body = node.get("Hdoc") or (node.get("Op") == "<<<" and node.get("Word"))
            if body and (reason := check(word_text(body))):
                return reason
    return None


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
        reason = "possible remote write (the hook failed to check it)" if UNPARSED_WRITE.search(raw) else None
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
