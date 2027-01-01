# Requests on GitHub

- **Open:** `gh pr create --base <base> --head <branch> --title "<title>" --body-file <file>`
- **Find the run of this commit.** Right after a push, the list still shows the old one:
  `gh run list --branch <branch> --json databaseId,headSha --jq '.[] | select(.headSha=="<commit>") | .databaseId'`
- **Watch it:** `hc run --bg --name ci-<name> -- gh run watch <id> --exit-status --interval 30`
- **Merge:** `gh pr merge <number> --<squash|rebase|merge> --match-head-commit <commit>`. Except with `--rebase`, add
  `--subject "<title> (#<number>)"` and a short `--body`.
