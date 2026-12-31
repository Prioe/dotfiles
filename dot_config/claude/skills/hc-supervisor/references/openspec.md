# Planning with OpenSpec

The plan of a feature is an OpenSpec change with the feature's name. Point to it instead of copying from it. Work that
changes no behaviour needs none, and two features must not change the same requirement at the same time.

- **Add to the brief:** "Use this project's OpenSpec skills to propose and apply the change `<name>`. Tick each task
  when it is done. Validate with `--strict`. Don't archive it before I tell you. Review findings become tasks of the
  change."
- **If the user approves plans,** they approve the proposal.
- **Add to the message for the last state:** check that all tasks are ticked and that no new requirement ID is taken on
  the base branch, then archive the change. `openspec archive --yes` does not check the tasks.
- **To add OpenSpec to a project,** give that to a worker, with `openspec init --scope project`. Without it, the skills
  land in the home folder, for all projects.
