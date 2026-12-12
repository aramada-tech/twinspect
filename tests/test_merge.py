"""Three-way merge (MRG-01 engine, MRG-03 command line and git; MRG-02 is the browser run)."""
import io
import os
import random
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from helpers import TmpCase, write
from twinspect import cli, merge3, server

BASE = ["a", "b", "c", "d", "e"]


class TestMergeEngine(unittest.TestCase):
    def test_mrg01_one_sided_changes_taken_both_sides_once(self):
        ch = merge3.merge(BASE, ["a", "B1", "c", "d", "e", "f"], ["a", "b", "c", "D2", "e"])
        self.assertEqual([c["kind"] for c in ch], ["same", "left", "same", "right", "same", "left"])
        self.assertEqual(merge3.result(ch), (["a", "B1", "c", "D2", "e", "f"], 0))
        ch = merge3.merge(BASE, ["a", "X", "c", "d", "e"], ["a", "X", "c", "d", "e"])
        self.assertEqual(merge3.summary(ch)["both"], 1)
        self.assertEqual(merge3.result(ch)[0], ["a", "X", "c", "d", "e"])

    def test_mrg01_conflict_markers_and_choices(self):
        ch = merge3.merge(BASE, ["a", "X", "c", "d", "e"], ["a", "Y", "c", "d", "e"])
        lines, open_ = merge3.result(ch)
        self.assertEqual(open_, 1)
        self.assertEqual(lines[1:8], ["<<<<<<< LOCAL", "X", "||||||| BASE", "b", "=======", "Y", ">>>>>>> REMOTE"])
        i = [c["kind"] for c in ch].index("conflict")
        for choice, want in (("right", ["Y"]), ("left+right", ["X", "Y"]), ("right+left", ["Y", "X"]), ("base", ["b"]),
                             (["mine"], ["mine"])):
            self.assertEqual(merge3.result(ch, {i: choice}), (["a"] + want + ["c", "d", "e"], 0), choice)
        with self.assertRaises(ValueError):
            merge3.result(ch, {i: "nonsense"})

    def test_mrg01_shared_start_and_end_taken_out_of_a_conflict(self):
        ch = merge3.merge(BASE, ["a", "b", "new1", "common", "c", "d", "e"], ["a", "b", "new2", "common", "c", "d", "e"])
        self.assertEqual([(c["kind"], c["left"]) for c in ch if c["kind"] != "same"], [("conflict", ["new1"]), ("both", ["common"])])

    def test_mrg01_same_as_git_merge_file(self):
        if not shutil.which("git"):
            self.skipTest("git not found")
        rnd, d = random.Random(7), tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)

        def edit(b):
            x = list(b)
            for _ in range(rnd.randint(1, 3)):
                op, p = rnd.choice("cdi"), rnd.randrange(len(x) + 1)
                if op == "c" and p < len(x):
                    x[p] += "_" + str(rnd.randint(0, 99))
                elif op == "d" and p < len(x):
                    del x[p]
                else:
                    x.insert(p, "new" + str(rnd.randint(0, 999)))
            return x
        clean = 0
        for _ in range(150):
            base = [f"line{i}" for i in range(rnd.randint(5, 30))]
            l, r = edit(base), edit(base)
            for nm, v in (("b", base), ("l", l), ("r", r)):
                with open(os.path.join(d, nm), "w") as f:
                    f.write("\n".join(v) + "\n")
            g = subprocess.run(["git", "merge-file", "-p", *(os.path.join(d, x) for x in "lbr")], capture_output=True, text=True)
            lines, open_ = merge3.result(merge3.merge(base, l, r))
            self.assertEqual(open_ == 0, g.returncode == 0, (base, l, r))
            if not open_:
                clean += 1
                self.assertEqual(lines, g.stdout.splitlines())
        self.assertGreater(clean, 50)


class TestMergeFiles(TmpCase):
    def files(self, left, right, base=BASE):
        p = {k: os.path.join(self.L, k + ".c") for k in ("base", "left", "right")}
        for k, v in (("base", base), ("left", left), ("right", right)):
            write(self.L, k + ".c", ("\r\n".join(v) + "\r\n").encode())
        return p

    def test_mrg03_auto_writes_the_result_exit_code_says_conflicts(self):
        p = self.files(["a", "B1", "c", "d", "e"], ["a", "b", "c", "D2", "e"])
        out = os.path.join(self.R, "out.c")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(cli.main(["merge", p["base"], p["left"], p["right"], "-o", out, "--auto"]), 0)
        with open(out, "rb") as f:
            self.assertEqual(f.read(), b"a\r\nB1\r\nc\r\nD2\r\ne\r\n")          # the left file's line ending kept
        self.assertIn("1 change(s) from local, 1 from remote", err.getvalue())
        p = self.files(["a", "X", "c", "d", "e"], ["a", "Y", "c", "d", "e"])
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["merge", p["base"], p["left"], p["right"], "--auto"]), 1)
        self.assertIn("<<<<<<< LOCAL", buf.getvalue())
        with redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(["merge", p["base"], p["left"], os.path.join(self.L, "gone.c"), "--auto"]), 2)

    def test_mrg03_no_base_both_added_and_binary_refused(self):
        p = self.files(["x", "y"], ["x", "z"])
        got = merge3.load(os.path.join(self.L, "missing"), p["left"], p["right"])
        self.assertFalse(got["base_exists"])
        self.assertEqual(merge3.summary(got["chunks"])["conflict"], 1)
        b = os.path.join(self.L, "b.bin")
        with open(b, "wb") as f:
            f.write(b"\x00\x01\x02" * 50)
        with self.assertRaises(ValueError):
            merge3.load("", b, p["right"])

    def test_mrg03_server_routes_and_exit_code_for_git(self):
        p = self.files(["a", "X", "c", "d", "e"], ["a", "Y", "c", "d", "e"])
        app = server.App(merge={"base": p["base"], "left": p["left"], "right": p["right"], "out": p["left"]})
        self.assertEqual(app.r_version({})["start"]["merge"]["out"], p["left"])
        m = app.r_merge3({"base": p["base"], "left": p["left"], "right": p["right"]})
        self.assertEqual(m["summary"]["conflict"], 1)
        self.assertEqual(m["eol_name"], "CRLF")
        self.assertIsNone(app.merge_state)
        app.r_mergesave({"path": p["left"], "lines": ["a", "Y", "c", "d", "e"], "eol": "CRLF", "open": 0})
        with open(p["left"], "rb") as f:
            self.assertEqual(f.read(), b"a\r\nY\r\nc\r\nd\r\ne\r\n")
        self.assertEqual(app.merge_state["open"], 0)

    def test_mrg03_git_mergetool_command(self):
        from twinspect import integrate
        cmds = {c[3]: c[4] for c in integrate.git_commands("--local", False)}
        self.assertIn('merge "$BASE" "$LOCAL" "$REMOTE" -o "$MERGED"', cmds["mergetool.twinspect.cmd"])
        self.assertEqual(cmds["mergetool.twinspect.trustExitCode"], "true")
