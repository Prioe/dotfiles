# Setup

The result is `profile.toml` in the notes folder. Ask as little as possible: find out what you can, suggest the rest.

## 1. Look

Read only. Find:

- **Check command:** named in `AGENTS.md`, `CLAUDE.md` or the README, else in the task runner or CI.
- **Preview:** a command that runs one worktree with its own data, so that the user can look at a change.
- **How changes get in today:** request numbers and merge commits in the history of the base branch, merge methods the
  server allows, contribution rules, CI, and whether a merge deploys something.
- **Task list:** roadmap file, issues, or none. Without one, `Next` in `state.md` is the list.
- **OpenSpec:** `openspec/config.yaml` exists.
- **Rules for parallel work:** files that every feature edits, things agents must not touch.
- **Earlier notes** of a supervisor or manager, also in Claude's memory of this project. They may be out of date: check
  each one before you take it over.

## 2. Ask for the level

One question: how much do you rely on AI in this project? Say what each means here, with your recommendation first:

- **close:** you approve plans, product choices and every merge. For work, study, or code that others depend on.
- **balanced:** you decide on the product and approve each feature once. For your own projects.
- **hands-off:** it plans, makes small choices and merges by itself. For projects where a mistake is cheap.

At every level, a fresh agent reviews the code, and permission prompts still come.

## 3. Show the whole profile

One short list in plain words. Say which values you found and which you suggest. The user says ok or changes lines.

- **Route and history** have no default. Suggest what the project already does. Very small projects often want `direct`.
- **No check command or no preview?** Say so, because the work gets worse without them.
- **OpenSpec:** on if the project has it. Else suggest it only for software that many features will shape over time.
- **Rules** go to every worker and reviewer, so keep them few and leave out what `AGENTS.md` already says. What only you
  need goes into `supervisor.notes`.

## 4. Save and check

1. Run `sup init`. If it says `NOT IGNORED`, add the line it names to the file it names.
2. Write `profile.toml`, only with lines that differ from `defaults.toml`. The possible values are there, too:

   ```toml
   level = "balanced"

   [project]
   base = "origin/main" # without a remote: "main"
   check = "make check"
   preview = "PORT=<port> make run, then open http://127.0.0.1:<port>"
   tasks = "docs/roadmap.md"
   rules = ["In docs/roadmap.md change only your own row"]

   [shipping]
   route = "request"
   history = "squash"
   ```

3. Run `sup begin`. If it says that GitHub keeps merged branches, do what it says.
4. Write a first `state.md` and go on with the first steps in `SKILL.md`.
