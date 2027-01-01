# Shipping

Start when `policy.merge` allows it, every serious finding is fixed, and the second look is done. `shipping.route` and
`shipping.history` say how the work gets in. `shipping.notes` wins where it says something else.

## 1. Last state

Tell the worker, in one message:

- If the base branch moved, take it in, as `shipping.history` says. Keep the others' entries when resolving conflicts.
- Run the whole check once on the final commit, bring `request.md` up to date, and report the commit.

From here on, the branch changes only for problems. After a rebase, `git range-diff` shows whether the work itself is
still what was reviewed.

## 2. Get it in

Run every push directly, never through a script or hc, so that the user's approval rules apply. Ship exactly the checked
commit. If the base branch has moved in a way that touches this work, go back to step 1.

- **`request`:** push the branch, open the request with the text from `request.md`, watch the CI run of this commit, and
  merge it. The commands are in `github.md` and `gitlab.md`.
- **`direct`:** in the main checkout, only if it is clean, on the base branch and up to date. `squash`:
  `git merge --squash <branch>`, then commit. `rebase`: `git merge --ff-only <branch>`. `merge`:
  `git merge --no-ff <branch>`. On a conflict, `git reset --merge`, and the worker resolves it. Then push the base
  branch if there is a remote. CI runs only now, so the check in step 1 has to be complete.
- **`handover`:** tell the user the branch, the commit, what was checked and where `request.md` is. Go on with other
  work until they have merged it.

If CI fails, read the log and send the worker the failure with your guess. A test that fails by chance is a bug in the
test: the worker fixes its cause. Don't just run it again until it passes. If a merge starts a build or a deployment,
watch that too.

## 3. Clean up

1. Stop the preview and anything else you started for this feature, with `hc kill` and `hc rm`.
2. `sup finish <name>` from the main checkout. If it refuses, read why. Never remove by hand what it refused.
3. Update the main checkout with `git pull --ff-only`, unless the user has changes there.
4. Tell the workers whose features build on this one.
5. Update `state.md`, tell the user what they can use now, and go on.
