---
name: hc
description: Use when the session runs inside herdr-core (`$HC_TERMINAL_ID` is set) and you want to start helper agents, run slow builds, tests or CI watches without blocking, wait on a background program, or run commands and edit files on another machine with `hc`.
allowed-tools: Bash(hc --skill)
---

## Local rules (these override the manual below)

Slow programs: start, then let hc notify you. Don't wait on them.

- Start slow work (builds, test suites, CI watches, installs) with `hc run --bg --name X`. Never pass `--no-notify`,
  and don't use a foreground `hc run` for anything that takes longer than a few seconds.
- Don't follow it with `hc wait X`. Keep working on something else, or end your turn if nothing is left. hc sends an
  exit note when X ends, and that note starts your next turn. Then `hc read X --lines 60` and `hc rm X`.
- The same goes for helper agents: their `hc send` report reaches you without `hc wait --children`.
- Use `hc wait` only when nothing else can happen until it returns: a server must be up before you can test it, or a
  plain-launched agent must be ready before you send its task. Keep the timeout short.
- Run git commands that contact a remote (fetch, pull, push, clone) directly in Bash, never through `hc run` or
  `hc exec`. hc does not pass on Claude's git settings, so git would use SSH and open a 1Password prompt.
- The manual's "Slow commands" examples (`--no-notify` followed by `hc wait`) are outdated here. Ignore them.

!`hc --skill`
