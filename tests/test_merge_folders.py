"""Three folders against their ancestor (MRG-04)."""
import io
import os
from contextlib import redirect_stderr, redirect_stdout

from helpers import TmpCase, write
from twinspect import cli, folders3, ops


def tree(root, files):
    for rel, text in files.items():
        write(root, rel, text)


class TestThreeFolders(TmpCase):
    def setUp(self):
        super().setUp()
        self.B = os.path.join(os.path.dirname(self.L), "B")
        base = {"same.c": "x\n", "left.c": "a\n", "right.c": "a\n", "both.c": "a\n", "conf.c": "1\n2\n3\n4\n5\n",
                "clash.c": "k\n", "gone_r.c": "g\n", "src/deep.c": "d\n"}
        left = dict(base, **{"left.c": "A-left\n", "both.c": "B\n", "conf.c": "1-left\n2\n3\n4\n5\n", "clash.c": "L\n",
                             "new_l.c": "n\n"})
        right = dict(base, **{"right.c": "A-right\n", "both.c": "B\n", "conf.c": "1\n2\n3\n4\n5-right\n", "clash.c": "R\n",
                              "src/deep.c": "d2\n", "new_r.c": "m\n"})
        del right["gone_r.c"]
        tree(self.B, base), tree(self.L, left), tree(self.R, right)

    def test_mrg04_each_file_gets_what_each_side_did(self):
        res = folders3.compare(self.B, self.L, self.R)
        st = {x["rel"]: (x["status"], x["left_did"], x["right_did"], x.get("clean")) for x in res["rows"]}
        self.assertEqual(st["same.c"][0], "same")
        self.assertEqual(st["left.c"][:3], ("left", "changed", ""))
        self.assertEqual(st["new_l.c"][:3], ("left", "added", ""))
        self.assertEqual(st["right.c"][:3], ("right", "", "changed"))
        self.assertEqual(st["gone_r.c"][:3], ("right", "", "deleted"))
        self.assertEqual(st["src/deep.c"][0], "right")
        self.assertEqual(st["both.c"][0], "both")
        self.assertEqual(st["conf.c"], ("conflict", "changed", "changed", True))       # different lines: merges cleanly
        self.assertEqual(st["clash.c"], ("conflict", "changed", "changed", False))
        self.assertEqual(res["counts"]["conflict"], 2)
        self.assertEqual(res["counts"]["clean"], 1)

    def test_mrg04_bring_right_into_left_and_undo(self):
        j = ops.Journal(os.path.join(os.path.dirname(self.L), "home"))
        r = folders3.bring_right(self.B, self.L, self.R, journal=j)
        self.assertEqual((r["copied"], r["deleted"], r["merged"]), (3, 1, 1))
        self.assertEqual(r["left_for_you"], ["clash.c"])
        rd = lambda rel: open(os.path.join(self.L, rel)).read()  # noqa: E731
        self.assertEqual(rd("right.c"), "A-right\n")
        self.assertEqual(rd("src/deep.c"), "d2\n")
        self.assertEqual(rd("conf.c"), "1-left\n2\n3\n4\n5-right\n")
        self.assertEqual(rd("left.c"), "A-left\n")                                   # the left's own change kept
        self.assertEqual(rd("clash.c"), "L\n")                                       # needs a person: untouched
        self.assertFalse(os.path.exists(os.path.join(self.L, "gone_r.c")))
        after = folders3.compare(self.B, self.L, self.R)["counts"]
        self.assertEqual((after["right"], after["conflict"] - after["clean"]), (0, 1))     # only clash.c needs a person
        for op in reversed(r["ops"]):
            j.undo(op)
        self.assertEqual(rd("conf.c"), "1-left\n2\n3\n4\n5\n")
        self.assertTrue(os.path.exists(os.path.join(self.L, "gone_r.c")))

    def test_mrg04_command_line_lists_and_exit_code(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cli.main(["merge", self.B, self.L, self.R, "--auto"])
        self.assertEqual(code, 1)                                                    # clash.c needs a person
        self.assertIn("conflict  L~ R~  conf.c (merges cleanly)", out.getvalue())
        self.assertIn("right     L  R-  gone_r.c", out.getvalue())
        self.assertNotIn("same.c", out.getvalue())
        self.assertIn("2 conflict(s) (1 merge cleanly)", err.getvalue())
