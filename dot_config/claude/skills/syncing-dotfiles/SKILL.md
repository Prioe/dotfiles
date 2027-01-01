---
name: syncing-dotfiles
description:
  Use when the user wants to sync, update, pull or apply their chezmoi dotfiles, check whether the dotfiles are in sync
  with the remote, or deploy and verify changes they just made in the dotfiles repo (~/.local/share/chezmoi). Runs a
  static check, pull, apply and verify script that never waits for input.
allowed-tools: Bash(~/.config/claude/skills/syncing-dotfiles/dotfiles-sync *)
---

# Syncing dotfiles

`~/.config/claude/skills/syncing-dotfiles/dotfiles-sync` does the work. It covers the base repo and, when
`~/.local/share/chezmoi-work` exists, the work layer after it. It never asks for input: anything that would need a
person is held back and reported.

| Command                                | What it does                                                        |
| -------------------------------------- | ------------------------------------------------------------------- |
| `dotfiles-sync check`                  | Fetches, shows the git state and the apply plan. Changes nothing.   |
| `dotfiles-sync sync`                   | Pulls, applies, then verifies.                                      |
| `dotfiles-sync sync --no-pull`         | Applies and verifies local changes only.                            |
| `dotfiles-sync sync --overwrite-drift` | Also overwrites files edited outside chezmoi, after a backup.       |
| `dotfiles-sync sync --with-secrets`    | Also renders 1Password-backed files. 1Password asks the user first. |
| `dotfiles-sync verify`                 | Runs only the after-apply checks.                                   |

Exit codes: `0` done, `1` something failed, `2` it needs the user. The report goes to stdout. The full output of every
command it ran is in `~/.local/state/dotfiles/dotfiles-sync.last.out`, and each run logs to `dotfiles-sync.log` next to
it.

## Flow

1. Run `check` and read the report: incoming commits, local commits and uncommitted changes, files the incoming commits
   also touch locally, and what apply would change or run.
2. Run `sync` (or `sync --no-pull` while developing; it applies the working tree, committed or not).
3. On exit `2` or `1`, act on each `NEEDS YOU` or `FAILED` line as described below, then run `sync` again. It is safe to
   repeat: a second run with nothing new reports `nothing pending`.
4. Tell the user what changed, what was held back and why, and what they must run themselves.

Do not commit or push unless the user asked. Mention local commits that are not pushed.

## What the script does on its own

- **Pull:** fast-forward when the checkout is clean, otherwise `git rebase --autostash`. On a conflict it aborts the
  rebase, which restores the checkout and the uncommitted changes.
- **Order:** scripts that run before files, then files, then scripts that run after files. It reads the status again
  between steps because some scripts become due only after files change.
- **Externals** (oh-my-zsh, themes, zellij plugins) refresh as `chezmoi apply` decides, also when files are held back.
- **Expected drift:** targets listed in `expected-drift` are rewritten by tools after every apply (`lazy-lock.json` by
  Lazy). The script keeps the live copy unless this sync changed that file in the repo.
- **Dev checks:** uncommitted files get a Prettier check, the same one as `mise run lint`.
- **Verify:** nothing unexpected still pending; changed JSON, TOML, YAML and shell files parse; `zsh -ic exit` prints no
  errors; no user unit failed during the sync; nvim starts cleanly if its config changed; no other tool logged an error
  through `dotlog` during the sync.

## When it needs the user

- **Edited outside chezmoi:** the live file differs from what chezmoi last wrote, and the report shows the diff. If the
  live change should stay, port it into the repo (for templates, into the template) and sync again. Otherwise rerun with
  `--overwrite-drift`; the old file is copied to `~/.local/state/dotfiles/sync-backups/<run>/` first.
- **Edited while the sync ran:** a file changed between the plan and the apply, so apply stopped partway. Run the same
  command again; the new report names the file.
- **Scripts that need sudo:** they are never run from here. Give the user the printed `chezmoi apply ...` command to run
  with `! ` in the prompt.
- **Config template changed:** `.chezmoi.toml.tmpl` prompts only in a terminal. Without one it writes default values
  (`gui = false`, empty `notesRepoUrl`), so never run `chezmoi init` yourself. Ask the user to run it.
- **Secret-backed files changed:** templates that call `onepasswordRead` are skipped by default because 1Password would
  ask for approval. Rerun with `--with-secrets` when the user is there to approve.
- **Rebase conflict:** nothing changed. Show the conflicting files and let the user decide how to merge.
- **No upstream:** the branch tracks nothing; ask which remote branch to use.
- **Fetch refused (no SSH key offered):** SSH uses the 1Password agent. Ask the user to unlock 1Password, or use
  `--no-pull` to apply local changes without fetching.

Never work around these with `--force`, `chezmoi init`, `sudo` or a direct `op` call.
