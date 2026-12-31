# Requests on GitLab

- **Open:**
  `glab mr create --source-branch <branch> --target-branch <base> --title "<title>" --description-file <file> --remove-source-branch --yes`
- **Find the pipeline of this commit:** `glab ci list --sha <commit> --output json --jq '.[0].id'`
- **Watch it:** `hc run --bg --name ci-<name> -- env PATH="$PATH" glab ci status --wait --pipeline-id <id>`. Read the
  result, don't rely on the exit code.
- **Merge:** `glab mr merge <number> --sha <commit> --auto-merge=false --yes`. For `squash`, add `--squash`.

Whether a merge makes a merge commit or a straight line is a setting of the GitLab project:
`glab api projects/:id --jq .merge_method` says `merge`, `rebase_merge` or `ff`.
