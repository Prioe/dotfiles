import importlib.machinery
import importlib.util
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = (
    Path(__file__).parent.parent
    / "dot_config/claude/skills/ask-remote-writes/scripts/executable_ask-remote-writes.py"
)
loader = importlib.machinery.SourceFileLoader("ask_remote_writes", str(SCRIPT))
hook = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(hook)

ASK = [
    "git push",
    "git -C x push",
    'git -C "$r" push',
    "git -c a.b=c -C x push --dry-run",
    "git push origin +main",
    "/usr/bin/git push",
    "FOO=1 git push",
    "env A=b timeout 5 git push",
    "cd x && git push",
    "git add . ; git commit -m x && git push 2>&1",
    "git >log push",
    "git status \\\n&& git \\\npush",
    "git push # don't",
    "(git push)",
    "xargs git push",
    "if true; then git push; fi",
    "for r in a b; do git -C $r push; done",
    "case $x in a) git push;; esac",
    "f() { git push; }; f",
    "echo $((1+2)); git push",
    'bash -c "git push"',
    "bash -lc 'cd x && git push'",
    'bash -c "echo \\"x\\" && git push"',
    'bash -c "cd $x && git push"',
    'eval "git push"',
    "echo $(git push)",
    'echo "x $(git push) y"',
    "echo `git push`",
    "diff <(git push) x",
    "export X=$(git push)",
    "bash <<EOF\ngit push\nEOF",
    "cat <<'EOF' | bash\ngit push\nEOF",
    'bash <<< "git push"',
    "cat <<EOF\n$(git push)\nEOF",
    "git commit -F - <<'EOF'\ndon't\nEOF\ngit push",
    'ssh host "cd x && git push"',
    "hc run --bg --name x -- git push",
    'hc run --name x "cd x && git push"',
    'hc exec "git push"',
    'hc run bash -c "git push"',
    'script -qefc "git push" out.log',
    'hc run --bg --name x script -qefc "cd x && git push" out.log',
    "git subtree push --prefix x o m",
    "git lfs push origin main",
    "git send-pack x",
    "git svn dcommit",
    "git credential fill",
    "git -c alias.x=push x",
    "gh pr merge 5 --squash",
    "gh -R a/b pr merge 5",
    "gh pr -R a/b merge 5",
    "gh repo delete a/b",
    "gh release delete-asset v1 x",
    "gh repo deploy-key delete 5",
    "gh project item-delete 1",
    "gh repo sync",
    "gh repo create x --source . --push",
    "gh api -X DELETE repos/x",
    "gh api -XDELETE repos/x",
    "gh api --method=PATCH repos/x",
    "gh api repos/x/issues -f title=x",
    "gh api graphql -f query='mutation { x }'",
    "gh api graphql -F query=@q.graphql",
    "gh api graphql -f query=\"$(cat <<'EOF'\nmutation { x }\nEOF\n)\"",
    "gh auth token",
    "gh auth status -t",
    'curl -H "Authorization: Bearer $(gh auth token)" https://x',
    "glab mr merge 5",
    "glab mr accept 5",
    "glab api -X POST projects",
    "glab repo delete x",
]

PASS = [
    "",
    "git status",
    "git fetch",
    "git pull --rebase",
    "git stash push",
    "git stash push -m x",
    'git commit -m "fix push"',
    'git commit -m "git push fix"',
    "git commit -m \"$(cat <<'EOF'\ndon't git push `git push`\nEOF\n)\"",
    "git log --grep push",
    "git log origin/main..HEAD",
    "git merge main",
    "git reset --hard",
    "git branch -D x",
    "git credential-cache exit",
    'grep "git push" file',
    "rg -g push x",
    "cat > x <<'EOF'\ngit push\nEOF",
    "# don't do this\nls",
    "ls && echo done",
    'hc send worker "Rebase, then git push (the owner approved it)"',
    'hc run --bg --name x claude "Fix it; then git push (do not merge)"',
    "hc run claude \"$(cat <<'EOF'\nFix it (first), then\ngit push\nEOF\n)\"",
    "cat > brief.md <<EOF\nFix it (first), then\ngit push\nEOF\nhc ls",
    "gh pr create --title x --body y",
    "gh pr view 5",
    "gh pr checks 5",
    "gh pr comment 5 -b merge",
    "gh search issues delete",
    "gh api repos/x",
    "gh api --paginate repos/x --jq '.[] | {a}'",
    "gh api -X GET search/issues -f q=x",
    "gh api graphql -f query='query($o:String!) { x }' -f o=a",
    "gh auth status",
    "glab mr list",
    "glab api projects",
]


class CheckTest(unittest.TestCase):
    def test_asks(self):
        for command in ASK:
            with self.subTest(command):
                reason = hook.check(command)
                self.assertIsNotNone(reason)
                self.assertNotIn("possible", reason)

    def test_passes(self):
        for command in PASS:
            with self.subTest(command):
                self.assertIsNone(hook.check(command))

    def test_unparsable_command_asks_if_it_looks_like_a_write(self):
        self.assertIn("cannot parse", hook.check("git push 'unclosed"))
        self.assertIsNone(hook.check("echo 'unclosed"))

    def test_missing_shfmt_asks_if_it_looks_like_a_write(self):
        with mock.patch.object(hook, "MISE_SHFMT", "/nonexistent"), mock.patch.object(hook.shutil, "which", lambda _: None):
            self.assertIn("not installed", hook.check("git push"))
            self.assertIsNone(hook.check("git status"))


if __name__ == "__main__":
    unittest.main()
