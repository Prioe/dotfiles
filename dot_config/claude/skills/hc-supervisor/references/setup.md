# Setup

The result is `profile.toml` in the notes folder. Ask as little as possible: find out what you can, suggest the rest.

## 1. Look

Read only. Find:

- **Check command:** named in `AGENTS.md`, `CLAUDE.md` or the README, else mise tasks, `package.json`, Makefile, CI.
- **How the user can try a change:** a command that runs one worktree on its own port, with its own data.
- **Base branch,** CI, and whether a merge deploys something.
- **Task list:** roadmap file, issues, or none. Without one, `Next` in `state.md` is the list.
- **OpenSpec:** `openspec/config.yaml` exists.
- **Rules for parallel work:** files that every feature edits, approval points, things agents must not touch.
- **Earlier notes** of a supervisor or manager, also in Claude's memory of this project. Take over what still holds.

## 2. Ask for the level

One question: how much do you rely on AI in this project? Say what each means here, with your recommendation first:

- **close:** you approve plans, product choices and every merge. For work, study, or code that others depend on.
- **balanced:** you decide on the product and approve each feature once. For your own projects.
- **hands-off:** it plans, makes small choices and merges by itself. For projects where a mistake is cheap.

At every level, a fresh agent reviews the code, and permission prompts still come.

## 3. Show the whole profile

Show it as one short list in plain words, and say which values you found and which you suggest. The user says ok or
changes lines. If you found no check command or no way to try changes, say so, because the work gets worse without them.

**OpenSpec:** if the project has it, set `planning = "openspec"`. If not, suggest it only for software that many
features will shape over time, and say why. Not for texts, configuration, small tools or one-off jobs. If the user wants
it, adding it is the first worker's task. `openspec init` installs its skills for all projects by default, so the brief
asks for `--scope project`.

## 4. Save and check

1. Run `sup init`. If it says `NOT IGNORED`, add the line it names to the file it names.
2. Write `profile.toml`, only with lines that differ from `defaults.toml`:

   ```toml
   level = "balanced"

   [project]
   base = "origin/main"
   check = "mise run check"
   try = "TRY_PORT=<port> mise run try, then open http://127.0.0.1:<port>"
   tasks = "docs/roadmap.md"
   planning = "openspec"
   deploys_on_merge = true
   rules = ["In docs/roadmap.md change only your own row"]

   [policy]
   next = "queue"
   ```

   `rules` go to every worker and reviewer. The keys of `[policy]` and their values are in `defaults.toml`. Without a
   remote, `base` is the local branch, such as `main`.

3. Run `sup begin`. If it says that GitHub keeps merged branches, do what it says.
4. Write a first `state.md` and go on with the first steps in `SKILL.md`.
