"""Twinspect from other programs: git difftool / mergetool (INT-01), Explorer's Send to menu or right-click entries (INT-02)."""
import os
import subprocess
import sys

from helpers import REPO, TmpCase, write
from twinspect import cli
from twinspect import integrate as I


class HomeCase(TmpCase):
    def setUp(self):
        super().setUp()
        for k in ("HOME", "USERPROFILE"):
            old = os.environ.get(k)
            os.environ[k] = self.H
            self.addCleanup(lambda k=k, v=old: os.environ.__setitem__(k, v) if v is not None else os.environ.pop(k))


class TestGit(HomeCase):
    def test_int01_git_tool_defined_and_removed(self):
        if not subprocess.run(["git", "--version"], capture_output=True).returncode == 0:
            self.skipTest("no git")
        subprocess.run(["git", "init", "-q", self.L], check=True)
        run = lambda c, **kw: subprocess.run(c, cwd=self.L, **kw)  # noqa: E731
        msg = I.setup_git("--local", default=True, run=run)
        self.assertIn("git difftool -t twinspect", msg)
        get = lambda k: subprocess.run(["git", "config", "--local", k], cwd=self.L, capture_output=True,  # noqa: E731
                                       text=True).stdout.strip()
        cmd = get("difftool.twinspect.cmd")
        self.assertIn("twinspect_open.pyw", cmd)
        self.assertTrue(cmd.endswith('difftool "$LOCAL" "$REMOTE"'))
        self.assertIn('merge "$BASE" "$LOCAL" "$REMOTE" -o "$MERGED"', get("mergetool.twinspect.cmd"))
        self.assertEqual(get("diff.tool"), "twinspect")
        self.assertEqual(get("merge.tool"), "twinspect")
        I.setup_git("--local", remove=True, run=run)
        self.assertEqual(get("difftool.twinspect.cmd"), "")

    def test_int01_launcher_runs_the_command_line_from_anywhere(self):
        write(self.L, "a.txt", "one\n")
        write(self.R, "a.txt", "two\n")
        r = subprocess.run([sys.executable, I.LAUNCHER, "compare", self.L, self.R], cwd=self.tmp,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertTrue(os.path.isfile(os.path.join(REPO, "studio", "twinspect_open.pyw")))

    def test_int01_difftool_refuses_a_missing_file(self):
        write(self.L, "a.txt", "x\n")
        self.assertEqual(cli.main(["difftool", os.path.join(self.L, "a.txt"), os.path.join(self.L, "nope")]), 2)


class TestExplorer(HomeCase):
    def test_int02_send_to_entry_no_registry(self):
        folder = os.path.join(self.H, "SendTo")
        with self.assertRaises(OSError):
            I.setup_sendto(folder=folder)                                     # no Send to folder: refused
        os.makedirs(folder)
        msg = I.setup_sendto(folder=folder)
        self.assertIn("Send to", msg)
        with open(os.path.join(folder, "Twinspect.cmd"), encoding="utf-8", newline="") as f:
            text = f.read()
        self.assertTrue(text.startswith("@echo off\r\n"))
        self.assertIn('start "" ', text)
        self.assertTrue(text.rstrip().endswith(" pick %*"))                    # every selected item passed on
        self.assertIn(os.path.basename(I.LAUNCHER), text)
        I.setup_sendto(remove=True, folder=folder)
        self.assertFalse(os.path.exists(os.path.join(folder, "Twinspect.cmd")))

    def test_int02_two_items_sent_together_are_compared(self):
        a, b = write(self.L, "a.txt", "1\n"), write(self.R, "b.txt", "2\n")
        self.assertEqual(I.pair(a, b), (os.path.abspath(a), os.path.abspath(b)))
        for bad in ((a, self.R), (a, a), (a, os.path.join(self.L, "gone.txt"))):
            with self.assertRaises(OSError):
                I.pair(*bad)
        self.assertEqual(cli.main(["pick", a, self.R]), 2)                   # a file and a folder: refused

    def test_int02_menu_entries_for_files_and_folders(self):
        e = I.registry_entries()
        keys = {k for k, n, v in e if n == ""}
        self.assertIn(r"Software\Classes\*\shell\TwinspectLeft", keys)
        self.assertIn(r"Software\Classes\Directory\shell\TwinspectCompare\command", keys)
        cmds = [v for k, n, v in e if k.endswith(r"\command")]
        self.assertEqual(len(cmds), 4)
        self.assertTrue(all(' pick "%1"' in c for c in cmds))
        self.assertEqual(sum(c.endswith("--left") for c in cmds), 2)
        labels = {v for k, n, v in e if n == "" and not k.endswith("command")}
        self.assertEqual(labels, {"Twinspect: select as left", "Twinspect: compare with the selected left"})
        if os.name != "nt":
            with self.assertRaises(OSError):
                I.setup_explorer()

    def test_int02_pick_first_then_compare(self):
        a, b = write(self.L, "a.txt", "1\n"), write(self.R, "b.txt", "2\n")
        self.assertEqual(I.pick(a, now=1000), ("wait", a))
        self.assertEqual(I.pick(b, now=1010), ("compare", a, b))
        self.assertFalse(os.path.exists(os.path.join(self.H, ".twinspect", "pick.json")))   # forgotten
        self.assertEqual(I.pick(a, now=2000)[0], "wait")
        with self.assertRaises(OSError):
            I.pick(a, now=2001)                                                              # the same item twice
        with self.assertRaises(OSError):
            I.pick(self.R, now=2002)                                                         # a folder and a file
        self.assertEqual(I.pick(b, now=2000 + I.PICK_TTL + 5), ("wait", b))                 # too old: starts again
        self.assertEqual(I.pick(a, left=True, now=2000 + I.PICK_TTL + 6), ("wait", a))      # select as left resets
        self.assertEqual(I.pick(b, now=2000 + I.PICK_TTL + 7)[0], "compare")
        self.assertEqual(cli.main(["pick", a, "--left"]), 0)
        with self.assertRaises(OSError):
            I.pick(os.path.join(self.L, "missing"))
