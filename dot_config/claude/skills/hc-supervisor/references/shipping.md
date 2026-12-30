# Shipping

Start when `merge` allows it, every serious finding is fixed, and the second look is done.

## 1. Last state

Tell the worker, in one message:

- Merge the base branch if it moved. Resolve conflicts, and keep the others' entries in shared files.
- With OpenSpec: check that all tasks are ticked and that no new requirement ID is taken on the base branch. Then
  archive the change.
- Run the whole check once on the final commit, bring `pull-request.md` up to date, and report the commit.

From here on, the branch changes only for problems.

## 2. Push and open

With a GitHub remote:

1. `git push -u origin <branch>`. Run it directly, never through a script or hc, so that the user's approval rules
   apply. A force-push needs the user's own ok.
2. `gh pr create` with the title and text from `pull-request.md`.
3. Watch the run of exactly this commit in hc. Right after a push, the list still shows the old run:

   ```sh
   gh run list --branch <branch> --limit 5 --json databaseId,headSha --jq '.[] | select(.headSha=="<commit>") | .databaseId'
   hc run --bg --name ci-<name> -- env PATH="$PATH" gh run watch <id> --exit-status --interval 30
   ```

If CI fails, read the log and send the worker the failure with your guess. A test that fails by chance is a bug in the
test: the worker fixes its cause. Don't just run it again until it passes.

## 3. Merge

- Merge only the checked commit: `gh pr merge <number> --squash --match-head-commit <commit>`, with a subject and a
  short body.
- If the base branch moved in a way that touches this work, go back to step 1 first.
- Without GitHub: `git merge --squash <branch>` in the main checkout, then commit, and push if there is a remote. Only
  if that checkout is on the base branch and clean. On a conflict, undo the merge and give it to the worker.
- Watch what the merge starts, such as a build or a deployment, and tell the user if it fails.

## 4. Clean up

1. Stop the servers you started for this feature, with `hc kill` and `hc rm`.
2. `sup finish <name>` from the main checkout. If it refuses, read why. Never remove by hand what it refused.
3. Bring the main checkout up to date with `git pull --ff-only`. Leave it alone if the user has changes there.
4. Tell the workers whose features build on this one.
5. Update `state.md`, tell the user what they can use now, and go on.
