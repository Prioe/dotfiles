import argparse
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import tempfile
import tomllib
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).parent.parent / "dot_config/claude/skills/hc-supervisor"
loader = importlib.machinery.SourceFileLoader("sup", str(SKILL / "scripts/executable_sup"))
sup = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(sup)

DEFAULTS = tomllib.loads((SKILL / "defaults.toml").read_text())
MIN = 60000
NOW = 1_000_000 * MIN


def git(cwd, *args):
    config = ("-c", "user.name=t", "-c", "user.email=t@t", "-c", "protocol.file.allow=always")
    out = subprocess.run(["git", *config, *args], cwd=cwd, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return out.stdout.strip()


def terminal(**over):
    labels = {f"sup.{k}": str(over.pop(k)) for k in ("told", "reported", "unsent", "role", "feature") if k in over}
    status = {"state": over.pop("status", "working")}
    base = {
        "name": "a",
        "address": "t1",
        "parent": "t0",
        "state": "live",
        "status": status,
        "status_ms": NOW,
        "labels": labels,
        "screen_since": NOW,
        "context": 10,
        "has_children": False,
        "cwd": "/",
        "die_with_parent": True,
    }
    return base | over


class FakeHc:
    """Stands in for the hc program: terminals by address, and the calls that change something."""

    def __init__(self, *terminals, send_code=0):
        self.terminals = {t["address"]: t for t in terminals}
        self.send_code = send_code
        self.calls = []

    def __call__(self, *args):
        out, code = {}, 0
        if args[0] == "ls":
            out = {"terminals": list(self.terminals.values())}
        elif args[0] == "get":
            out = self.terminals[args[1]]
        elif args[0] == "read":
            return subprocess.CompletedProcess(args, 0, "Context ███ 42% 1m", "")
        else:
            self.calls.append(args)
            code = self.send_code if args[0] == "send" else 0
            if args[0] == "label":
                for pair in args[2:]:
                    key, _, value = pair.partition("=")
                    self.terminals[args[1]]["labels"][key] = value
            if args[0] == "run":
                out = {"address": "t9"}
                self.terminals["t9"] = terminal(address="t9")
        return subprocess.CompletedProcess(args, code, json.dumps(out), "")


class InRepo(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name).resolve()
        self.repo = self.tmp / "My Repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q", "-b", "main")
        (self.repo / "a").write_text("a\n")
        git(self.repo, "add", "a")
        git(self.repo, "commit", "-q", "-m", "first")
        env = mock.patch.dict(os.environ, {"XDG_DATA_HOME": str(self.tmp / "data")})
        env.start()
        self.addCleanup(env.stop)
        for patch in (mock.patch.object(sup.time, "sleep"), mock.patch.object(sup, "log")):
            patch.start()
            self.addCleanup(patch.stop)

    def project(self, cwd=None):
        return sup.Project(cwd or self.repo)

    def command(self, action, cwd=None, **args):
        out = io.StringIO()
        with redirect_stdout(out):
            action(self.project(cwd), argparse.Namespace(**args))
        return out.getvalue()

    def set_up_profile(self, extra="", route="request", history="squash"):
        self.command(sup.cmd_init, name=None)
        shipping = f'[shipping]\nroute = "{route}"\nhistory = "{history}"\n'
        profile = self.project().notes / "profile.toml"
        profile.write_text(f'level = "balanced"\n{shipping}[project]\nbase = "main"\n{extra}')

    def use(self, hc):
        patch = mock.patch.object(sup, "hc", hc)
        patch.start()
        self.addCleanup(patch.stop)
        return hc


SHIPPING = {"shipping": {"route": "direct", "history": "squash"}}


class Settings(unittest.TestCase):
    def test_profile_beats_level_beats_defaults(self):
        profile = {"level": "close", "policy": {"merge": "auto"}, "worker": {"max": 1}} | SHIPPING
        got = sup.load_settings(profile, DEFAULTS)
        self.assertEqual(got["policy"]["plan"], "approve")
        self.assertEqual(got["policy"]["merge"], "auto")
        self.assertEqual(got["worker"]["max"], 1)
        self.assertEqual(got["worker"]["compact_at"], DEFAULTS["worker"]["compact_at"])
        self.assertNotIn("levels", got)

    def test_every_level_sets_the_same_keys(self):
        self.assertEqual(len({tuple(sorted(level)) for level in DEFAULTS["levels"].values()}), 1)

    def test_refuses_unknown_values_and_paths(self):
        good = {"level": "close"} | SHIPPING
        sup.load_settings(good, DEFAULTS)
        for reason, bad in {
            "level": {"level": "wild"},
            "paths": {"paths": {"notes": "/x"}},
            "policy.merge": {"policy": {"merge": "sometimes"}},
            "shipping.route": {"shipping": {"history": "squash"}},
            "shipping.history": {"shipping": {"route": "direct"}},
            "project.planning": {"project": {"planning": "guess"}},
            "unknown setting project.chek": {"project": {"chek": "make test"}},
            "unknown setting wacth.quiet_minutes": {"wacth": {"quiet_minutes": 5}},
        }.items():
            with self.subTest(reason), self.assertRaisesRegex(sup.SupError, reason):
                sup.load_settings(good | bad, DEFAULTS)

    def test_every_history_has_a_rule_for_commits(self):
        self.assertEqual(set(DEFAULTS["commits"]), set(DEFAULTS["meaning"]["history"]))


class Places(InRepo):
    def test_name_comes_from_the_remote(self):
        for url in (
            "git@github.com:Owner/Repo.git",
            "https://github.com/Owner/Repo",
            "https://me:token@github.com/Owner/Repo.git",
            "ssh://git@github.com:22/Owner/Repo.git",
        ):
            with self.subTest(url):
                git(self.repo, "config", "remote.origin.url", url)
                self.assertEqual(self.project().name, "github.com/owner/repo")

    def test_name_without_a_usable_remote_is_the_folder(self):
        self.assertEqual(self.project().name, "my-repo")
        for url in (str(self.tmp / "x.git"), f"file://{self.tmp}/x.git"):
            git(self.repo, "config", "remote.origin.url", url)
            self.assertEqual(self.project().name, "my-repo")

    def test_forge_comes_from_the_host_unless_it_is_set(self):
        settings = {"shipping": {"forge": ""}}
        for url, expected in {
            "https://me:token@github.com/o/r.git": "github",
            "git@gitlab.example.org:group/sub/r.git": "gitlab",
            "git@git.example.org:gitlab/r.git": "none",
            str(self.tmp / "github.git"): "none",
        }.items():
            with self.subTest(url):
                git(self.repo, "config", "remote.origin.url", url)
                self.assertEqual(sup.forge(self.project(), settings), expected)
        self.assertEqual(sup.forge(self.project(), {"shipping": {"forge": "gitlab"}}), "gitlab")

    def test_a_remote_cannot_leave_the_notes_root(self):
        git(self.repo, "config", "remote.origin.url", "git@host:../../etc")
        self.assertEqual(self.project().name, "host/etc")

    def test_main_checkout_from_worktree_and_subfolder(self):
        git(self.repo, "worktree", "add", "-q", "-b", "x", str(self.tmp / "wt"))
        (self.repo / "sub").mkdir()
        for cwd in (self.repo, self.repo / "sub", self.tmp / "wt"):
            self.assertEqual(sup.main_checkout(cwd), self.repo)

    def test_main_checkout_of_bare_repository_and_submodule(self):
        git(self.tmp, "clone", "-q", "--bare", str(self.repo), "bare.git")
        git(self.tmp / "bare.git", "worktree", "add", "-q", "-b", "x", str(self.tmp / "wt"))
        self.assertEqual(sup.main_checkout(self.tmp / "wt"), self.tmp / "wt")
        git(self.tmp, "init", "-q", "outer")
        git(self.tmp / "outer", "submodule", "add", "-q", str(self.repo), "inner")
        self.assertEqual(sup.main_checkout(self.tmp / "outer/inner"), self.tmp / "outer/inner")


class Init(InRepo):
    def test_creates_notes_and_link_that_worktrees_find(self):
        self.command(sup.cmd_init, name=None)
        git(self.repo, "worktree", "add", "-q", "-b", "x", str(self.tmp / "wt"))
        notes = self.tmp / "data/hc-supervisor/my-repo"
        self.assertEqual((self.repo / ".agents/supervisor").resolve(), notes)
        self.assertEqual(self.project(self.tmp / "wt").notes, notes)
        self.command(sup.cmd_init, name=None)

    def test_says_what_git_does_not_ignore(self):
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.tmp / "config"), "HOME": str(self.tmp)}):
            self.assertEqual(self.command(sup.cmd_init, name=None).count("NOT IGNORED"), 2)
            (self.repo / ".git/info/exclude").write_text(".agents/supervisor\n")
            self.assertIn("NOT IGNORED: add '.claude/worktrees'", self.command(sup.cmd_init, name=None))
            (self.repo / ".git/info/exclude").write_text(".agents/supervisor\n.claude/worktrees\n")
            self.assertNotIn("NOT IGNORED", self.command(sup.cmd_init, name=None))
            self.assertEqual(git(self.repo, "status", "--porcelain"), "")

    def test_leaves_a_real_folder_and_a_foreign_link_alone(self):
        link = self.repo / ".agents/supervisor"
        link.mkdir(parents=True)
        with self.assertRaises(sup.SupError):
            self.command(sup.cmd_init, name=None)
        link.rmdir()
        (self.tmp / "other").mkdir()
        link.symlink_to(self.tmp / "other")
        with self.assertRaises(sup.SupError):
            self.command(sup.cmd_init, name=None)
        self.assertEqual(link.resolve(), self.tmp / "other")

    def test_two_checkouts_with_one_name(self):
        self.set_up_profile()
        second = self.tmp / "deeper/My Repo"
        second.parent.mkdir()
        git(self.tmp, "clone", "-q", str(self.repo), str(second))
        with self.assertRaises(sup.SupError):
            self.project(second).settings
        with self.assertRaises(sup.SupError):
            self.command(sup.cmd_init, cwd=second, name=None)
        self.command(sup.cmd_init, cwd=second, name="second")
        self.assertEqual(self.project(second).name, "second")

    def test_begin_without_profile_asks_for_the_setup_and_changes_nothing(self):
        self.assertIn("NO PROFILE", self.command(sup.cmd_begin))
        self.assertFalse((self.repo / ".agents").exists())
        self.assertFalse((self.tmp / "data").exists())


class Workers(InRepo):
    def setUp(self):
        super().setUp()
        self.set_up_profile('rules = ["Only your own roadmap row"]\n')

    def brief(self, feature, text="Build it."):
        folder = self.project().feature(feature)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "brief.md").write_text(text)

    def start(self, feature="wheel", role="worker"):
        return self.command(sup.cmd_start, feature=feature, role=role, brief=None, branch=None, base=None)

    def test_start_creates_worktree_task_and_terminal(self):
        hc = self.use(FakeHc())
        self.brief("wheel")
        self.start()
        tree = self.repo / ".claude/worktrees/wheel"
        self.assertEqual(git(tree, "branch", "--show-current"), "wheel")
        task = (self.project().feature("wheel") / "worker-task.md").read_text()
        self.assertIn("Build it.", task)
        self.assertIn("Only your own roadmap row", task)
        self.assertIn(DEFAULTS["commits"]["squash"], task)
        self.assertNotRegex(task, r"## Reviewing|\{\w+\}")
        call = hc.calls[0]
        self.assertEqual(call[call.index("--cwd") + 1], str(tree))
        self.assertNotIn("--no-notify", call)

    def test_start_refuses_above_the_limit_but_not_for_reviewers(self):
        busy = [terminal(name=f"w{i}", address=f"t{i}", role="worker") for i in range(1, 4)]
        self.use(FakeHc(*busy))
        self.brief("wheel")
        with self.assertRaisesRegex(sup.SupError, "limit"):
            self.start()
        (self.repo / ".claude/worktrees/wheel").mkdir(parents=True)
        (self.project().feature("wheel") / "review-brief.md").write_text("Look.")
        self.assertIn("wheel-rv", self.start(role="reviewer"))

    def test_start_refuses_bad_names_and_a_missing_brief(self):
        self.use(FakeHc())
        for feature in ("../x", "Upper", "a" * 29, "nothing-written"):
            with self.subTest(feature), self.assertRaises(sup.SupError):
                self.start(feature)
        self.assertFalse((self.repo / ".claude").exists())

    def test_tell_marks_that_a_report_is_expected(self):
        me = terminal(told=1, reported=2)
        self.use(FakeHc(me))
        self.command(sup.cmd_tell, name="a", text=["go", "on"])
        self.assertGreater(sup.stamp(me, "told"), sup.stamp(me, "reported"))

    def test_tell_does_not_hide_a_failed_send(self):
        me = terminal(told=1, reported=2)
        self.use(FakeHc(me, send_code=sup.HC_BLOCKED))
        with self.assertRaisesRegex(sup.SupError, "NOT SENT"):
            self.command(sup.cmd_tell, name="a", text=["go on"])
        self.assertEqual(sup.stamp(me, "told"), 1)

    def test_compact_types_the_command_and_sends_the_worker_on(self):
        me = terminal(status="done", told=1, reported=2)
        hc, screens = FakeHc(me), iter(["Context █ 80%", "❯ /compact\nContext █ 80%", "Context █ 80%", "Context █ 4%"])
        self.use(lambda *a: subprocess.CompletedProcess(a, 0, next(screens), "") if a[0] == "read" else hc(*a))
        self.command(sup.cmd_compact, name="a", text=["Then fix B."])
        self.assertEqual(hc.calls[0], ("keys", "t1", *"/compact"))
        self.assertEqual(hc.calls[1], ("keys", "t1", "enter"))
        self.assertIn("Then fix B.", hc.calls[2][2])
        self.assertGreater(sup.stamp(me, "told"), sup.stamp(me, "reported"))

    def test_compact_refuses_a_working_worker(self):
        hc = self.use(FakeHc(terminal()))
        with self.assertRaisesRegex(sup.SupError, "working"):
            self.command(sup.cmd_compact, name="a", text=[])
        self.assertEqual(hc.calls, [])

    def report(self, hc, going_on=False, text="All done."):
        self.use(hc)
        with mock.patch.dict(os.environ, {"HC_TERMINAL_ID": "t1"}), redirect_stdout(io.StringIO()):
            sup.cmd_report(None, argparse.Namespace(text=[text], going_on=going_on))

    def reporter(self):
        me = terminal(told=1)
        me["labels"]["sup.reports"] = str(self.tmp / "f/reports.md")
        return me

    def test_report_is_saved_sent_and_marked(self):
        me = self.reporter()
        hc = FakeHc(me)
        self.report(hc)
        self.assertIn("All done.", (self.tmp / "f/reports.md").read_text())
        self.assertEqual(hc.calls[0], ("send", "t0", "[a] All done."))
        self.assertGreater(sup.stamp(me, "reported"), sup.stamp(me, "told"))
        self.assertEqual(sup.stamp(me, "unsent"), 0)

    def test_report_to_a_blocked_supervisor_is_kept(self):
        me = self.reporter()
        self.report(FakeHc(me, send_code=sup.HC_BLOCKED))
        self.assertIn("All done.", (self.tmp / "f/reports.md").read_text())
        self.assertTrue(sup.stamp(me, "unsent"))

    def test_report_while_going_on_still_expects_another(self):
        me = self.reporter()
        self.report(FakeHc(me), going_on=True)
        self.assertGreater(sup.stamp(me, "told"), sup.stamp(me, "reported"))

    def test_long_report_is_shortened_but_saved_whole(self):
        hc = FakeHc(self.reporter())
        self.report(hc, text="x" * 5000)
        self.assertLess(len(hc.calls[0][2]), 2000)
        self.assertIn("x" * 5000, (self.tmp / "f/reports.md").read_text())


class Finish(InRepo):
    def setUp(self):
        super().setUp()
        self.set_up_profile()
        self.tree = self.repo / ".claude/worktrees/wheel"
        git(self.repo, "worktree", "add", "-q", "-b", "wheel", str(self.tree))
        (self.tree / "b").write_text("b\n")
        git(self.tree, "add", "b")
        git(self.tree, "commit", "-q", "-m", "work")

    def finish(self):
        return self.command(sup.cmd_finish, feature="wheel")

    def squash(self):
        git(self.repo, "merge", "-q", "--squash", "wheel")
        git(self.repo, "commit", "-q", "-m", "squashed")

    def test_removes_squash_merged_work(self):
        hc = self.use(FakeHc(terminal(feature="wheel", role="worker", cwd=str(self.tree))))
        self.squash()
        (self.repo / "c").write_text("later\n")
        git(self.repo, "add", "c")
        git(self.repo, "commit", "-q", "-m", "main moved on")
        self.finish()
        self.assertFalse(self.tree.exists())
        self.assertEqual(git(self.repo, "branch", "--list", "wheel"), "")
        self.assertEqual([c[:2] for c in hc.calls], [("kill", "t1"), ("rm", "t1")])

    def move_main(self):
        (self.repo / "c").write_text("other work\n")
        git(self.repo, "add", "c")
        git(self.repo, "commit", "-q", "-m", "other")

    def finishes(self):
        self.use(FakeHc())
        self.finish()
        self.assertFalse(self.tree.exists())

    def test_removes_rebased_work(self):
        self.move_main()
        git(self.tree, "rebase", "-q", "main")
        git(self.repo, "merge", "-q", "--ff-only", "wheel")
        self.finishes()

    def test_removes_work_that_the_server_rebased(self):
        self.move_main()
        git(self.repo, "cherry-pick", "wheel")
        self.finishes()

    def test_removes_work_with_a_merge_commit(self):
        self.move_main()
        git(self.repo, "merge", "-q", "--no-ff", "--no-edit", "wheel")
        self.finishes()

    def believes(self, url, program, answer):
        """Whether the server's word counts once main has changed the same lines, so that git cannot tell."""
        git(self.repo, "config", "remote.origin.url", url)
        self.squash()
        (self.repo / "b").write_text("changed again\n")
        git(self.repo, "commit", "-q", "-a", "-m", "later")
        real, project = sup.run, self.project()

        def run(*args, cwd=None):
            if args[0] == program:
                return subprocess.CompletedProcess(args, 0, json.dumps([answer]), "")
            return real(*args, cwd=cwd)

        with mock.patch.object(sup, "run", run), mock.patch.object(sup.shutil, "which", return_value="/bin/x"):
            head = git(self.tree, "rev-parse", "HEAD")
            return sup.is_merged(project, project.settings, "wheel", head, "main")

    def on_github(self, head):
        answer = {"number": 7, "state": "MERGED", "headRefName": "wheel", "headRefOid": head}
        return self.believes("git@github.com:o/r.git", "gh", answer)

    def on_gitlab(self, head):
        answer = {"iid": 7, "state": "merged", "source_branch": "wheel", "sha": head}
        return self.believes("git@gitlab.example.org:o/r.git", "glab", answer)

    def test_github_says_merged(self):
        self.assertTrue(self.on_github(git(self.tree, "rev-parse", "HEAD")))

    def test_github_merged_another_commit(self):
        self.assertFalse(self.on_github("0" * 40))

    def test_gitlab_says_merged(self):
        self.assertTrue(self.on_gitlab(git(self.tree, "rev-parse", "HEAD")))

    def test_gitlab_merged_another_commit(self):
        self.assertFalse(self.on_gitlab("0" * 40))

    def refuses(self, reason, *terminals):
        hc = self.use(FakeHc(*terminals))
        with self.assertRaisesRegex(sup.SupError, reason):
            self.finish()
        self.assertTrue(self.tree.exists())
        self.assertEqual(hc.calls, [])

    def test_refuses_unmerged_work(self):
        self.refuses("not what was merged")

    def test_refuses_a_commit_after_the_merge(self):
        self.squash()
        (self.tree / "b").write_text("more\n")
        git(self.tree, "commit", "-q", "-a", "-m", "late")
        self.refuses("not what was merged")

    def test_refuses_changed_files(self):
        self.squash()
        (self.tree / "new").write_text("x")
        self.refuses("has changes")

    def load_submodule(self):
        """Adds a submodule to the feature, gets it in, and returns the loaded copy in the worktree."""
        library = self.tmp / "library"
        library.mkdir()
        git(library, "init", "-q", "-b", "main")
        git(library, "commit", "-q", "--allow-empty", "-m", "library")
        git(self.tree, "submodule", "--quiet", "add", str(library), "dep")
        git(self.tree, "commit", "-q", "-m", "use the library")
        self.squash()
        return self.tree / "dep"

    def test_removes_a_worktree_with_a_loaded_submodule(self):
        self.load_submodule()
        self.finishes()

    def test_refuses_changed_files_in_a_submodule(self):
        (self.load_submodule() / "new").write_text("x")
        self.refuses("has changes")

    def test_refuses_commits_that_only_the_submodule_has(self):
        dep = self.load_submodule()
        git(dep, "switch", "-q", "-c", "fix")
        git(dep, "commit", "-q", "--allow-empty", "-m", "never pushed")
        git(dep, "switch", "-q", "main")
        self.refuses("never pushed")

    def test_refuses_a_stash_in_a_submodule(self):
        dep = self.load_submodule()
        (dep / "new").write_text("x")
        git(dep, "stash", "push", "-q", "-u", "-m", "kept for later")
        self.refuses("kept for later")

    def test_work_saved_while_the_worker_stops_is_kept(self):
        self.load_submodule()
        hc = FakeHc(terminal(feature="wheel", role="worker", cwd=str(self.tree)))

        def writes_on_exit(*args):
            if args[0] == "kill":
                (self.tree / "last words").write_text("x")
            return hc(*args)

        self.use(writes_on_exit)
        with self.assertRaisesRegex(sup.SupError, "last words"):
            self.finish()
        self.assertTrue((self.tree / "last words").exists())

    def test_refuses_while_a_foreign_program_runs_there(self):
        self.squash()
        self.refuses("still running", terminal(address="t5", name="try", parent="t0", cwd=str(self.tree)))

    def test_a_program_that_ends_with_the_worker_is_no_reason_to_refuse(self):
        self.squash()
        worker = terminal(feature="wheel", role="worker", cwd=str(self.tree))
        self.use(FakeHc(worker, terminal(address="t5", name="try", parent="t1", cwd=str(self.tree))))
        self.finish()
        self.assertFalse(self.tree.exists())


class Alarms(unittest.TestCase):
    def setUp(self):
        self.settings = sup.load_settings({"level": "balanced"} | SHIPPING, DEFAULTS)
        self.seen = {}

    def alarms(self, *terminals, now=NOW):
        return sup.alarms(list(terminals), self.settings, now, self.seen)

    def test_stopped_without_a_report(self):
        for status in ("done", "idle"):
            self.seen = {}
            silent = terminal(status=status, told=5, reported=3, status_ms=NOW - 11 * MIN)
            self.assertEqual(len(self.alarms(silent)), 1)
            self.assertEqual(self.alarms(silent), [], "each alarm comes once")

    def test_stopped_is_fine_after_a_report_or_for_a_short_time(self):
        self.assertEqual(self.alarms(terminal(status="done", told=3, reported=5, status_ms=NOW - 99 * MIN)), [])
        self.assertEqual(self.alarms(terminal(status="done", told=5, status_ms=NOW - 9 * MIN)), [])

    def test_a_worker_with_running_programs_gets_more_time(self):
        waiting = terminal(status="done", told=5, has_children=True, status_ms=NOW - 20 * MIN)
        self.assertEqual(self.alarms(waiting), [])
        self.assertEqual(len(self.alarms(waiting, now=NOW + 11 * MIN)), 1)

    def test_working_but_frozen(self):
        self.assertEqual(self.alarms(terminal(screen_since=NOW - 29 * MIN)), [])
        self.assertEqual(len(self.alarms(terminal(screen_since=NOW - 31 * MIN))), 1)

    def test_full_context_comes_again_only_after_it_was_lower(self):
        full, empty = terminal(context=71), terminal(context=5)
        self.assertEqual(len(self.alarms(full)), 1)
        self.assertEqual(self.alarms(full), [])
        self.assertEqual(self.alarms(empty), [])
        self.assertEqual(len(self.alarms(full)), 1)

    def test_undelivered_report(self):
        self.assertEqual(len(self.alarms(terminal(unsent=7))), 1)

    def test_context_is_read_from_the_screen(self):
        pattern = DEFAULTS["worker"]["context_pattern"]
        self.assertEqual(sup.context_of("x\n  Context ███░░ 48% │ Usage", pattern), 48)
        self.assertIsNone(sup.context_of("nothing", pattern))
        self.assertIsNone(sup.context_of("Context ██ 48%", ""))


class Watching(InRepo):
    def test_moving_timers_do_not_count_as_progress(self):
        self.set_up_profile()
        screens = iter(["Running tests 1m 2s ✻", "Running tests 31m 9s ✶", "Running lint 1s ✻"])
        hc = FakeHc(terminal())
        self.use(lambda *a: subprocess.CompletedProcess(a, 0, next(screens), "") if a[0] == "read" else hc(*a))
        project, seen = self.project(), {}
        times = [NOW, NOW + MIN, NOW + 2 * MIN]
        since = [sup.observe(project, project.settings, seen, now)[0]["screen_since"] for now in times]
        self.assertEqual(since, [NOW, NOW, NOW + 2 * MIN])


if __name__ == "__main__":
    unittest.main()
