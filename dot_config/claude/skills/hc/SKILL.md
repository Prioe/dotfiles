---
name: hc
description: Use when the session runs inside herdr-core (`$HC_TERMINAL_ID` is set) and you want to start helper agents, run slow builds, tests or CI watches without blocking, wait on a background program, or run commands and edit files on another machine with `hc`.
allowed-tools: Bash(hc --skill)
---

## Local rules (these override the manual below)

You start the terminals. The user looks into them to check on your work. So hc is for programs with output worth looking
at; everything else runs in your own tools.

### What runs where

| Kind of command                                                      | Run it with                        |
| -------------------------------------------------------------------- | ---------------------------------- |
| Server, dev or try app                                               | hc                                 |
| Build, test suite, checks, install                                   | hc                                 |
| Long job: copy, backup, download, recording, benchmark               | hc, with progress output           |
| CI run                                                               | hc, `gh run watch`                 |
| Helper agent                                                         | hc                                 |
| Only waits: for a condition, a lock, a comment, or retries a send    | Bash with `run_in_background`      |
| Watches something that has its own screen or log, for several events | Monitor                            |
| Done in a few seconds                                                | Bash                               |
| Git with a remote (fetch, pull, push, clone)                         | Bash: hc lacks Claude's git config |

Real work that first has to wait for a lock still belongs in hc. Print a line before the wait, because `flock` is
silent: `hc run --bg --name check "echo 'waiting for the lock'; flock $L sh -c 'echo started; mise run check'"`

### Start, then let hc notify you

- Always use `hc run --bg --name X`, without `--no-notify` or `--rm` (it deletes the output). Ignore the manual's "Slow
  commands" examples.
- Keep working, or end your turn. hc sends a note when X exits, and helper agents report with `hc send`. Then
  `hc read X --lines 60` and `hc rm X`.
- Use `hc wait` only when nothing else can happen first, such as a server that must be up. Keep the timeout short.
  `hc wait X --output "listening"` misses a line printed before the wait starts, so check `hc read X` first.
- Put `timeout 30m` (or what fits) in front of anything that could hang. A hung program never sends a note.

### Keep the output visible

- Filter when you read, not in the command: `hc read X --lines 400 | grep -E "FAIL|passed"`. In the command, leave out
  `> file`, `>/dev/null`, `| grep`, `| tail` and `--silent`. A pipe also reports a failed program as `exit 0`.
- hc keeps about 1,000 lines. To save everything and still show it: `script -qefc "mise run check" $S/check.log`
- Print a line before each step. Your own scripts print progress every few seconds (done, total, errors) and a result.

### Monitor

Monitor sends you a message for each line its command prints. Use it when an event before the end would change what you
do next: the first failure in a long test or CI run, a rollout that can go wrong, a copy the user started. The exit note
is enough if you only need the end. Every event costs a turn, so leave out progress and "still running" lines.

To monitor an hc program, start it with `script` as above and filter the log:

```sh
tail -n +1 --pid="$(hc get check | jq .pid)" -F "$S/check.log" | grep -E --line-buffered 'FAIL|rror|COMMAND_EXIT_CODE'
```

Match failures as well as success, and make the command end when the work ends, as `--pid` does here. A monitor stops
after 5 minutes unless you set `timeout_ms` (at most 30 minutes). Start it again if you still need it.

!`hc --skill`
