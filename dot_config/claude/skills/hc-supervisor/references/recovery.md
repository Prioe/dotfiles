# When something hangs

Look before you act: `hc get <name>` for the state, `hc read <name> --lines 60` for the screen. Text after the `❯` of a
stopped Claude is usually its own suggestion, not something the user typed. If the screen says `Interrupted`, the user
probably did it: ask before you send the worker on. Afterwards start `sup watch` again.

- **Stopped without a report:** mostly it forgot, or it waits for something that is gone. Ask with `sup tell` where it
  is, and tell it to go on.
- **Says working, but nothing moves:** find what it waits for: a lock, a program that wants input, a dead run. Stop only
  that program, or ask the worker to.
- **Context almost full:** let it finish its step, save `progress.md` and report. Then `sup compact <name>`.
- **Report could not be delivered:** the end of `features/<name>/reports.md` is the report.
- **hc says blocked:** a question or a permission prompt. Permission prompts belong to the user: tell them the whole
  command and what it does.
- **hc says error, "Prompt is too long":** the context is full, nothing is lost. `sup compact <name>`.
- **hc says exited:** its commits are safe. `sup start <name>` starts a new one in the same worktree.

If waking it twice does not help, start a new worker: `hc kill` and `hc rm`, then `sup start <name>`. Say in the brief
what is already done.

If the user asks whether something is stuck, check everything before you answer: `sup status`, `hc ls --table`, your own
background tasks, and whether each thing you wait for still exists.

Tell the user if a hang cost time.

# Handover to a fresh session

A full session stops for good. Hand over before that, when no merge is half done:

1. Bring `state.md` up to date. Compare it with `sup status`, the open pull requests and `hc ls --table`.
2. Write down what only you know: why things were decided, what the user was promised, what you were about to do.
3. Tell the user: "I'm at <n>% and ready to hand over. Type `/clear`, then `/hc-supervisor`." Workers, servers and the
   watcher keep running, and reports keep arriving, because the terminal stays the same.

If the supervisor's program ended instead, its workers ended with it. Their commits and notes are still there. After
`/hc-supervisor`, run `sup start <name>` for each feature that is not done.
