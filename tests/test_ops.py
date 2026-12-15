"""OPS: copy across, delete, save - each with a backup and undo; paths stay inside the compared folders."""
import os

from helpers import TmpCase, write
from twinspect import ops
from twinspect.sessions import Sessions


class OpsTests(TmpCase):

    def j(self):
        return ops.Journal(self.H)

    def test_ops01_copy_and_undo(self):
        write(self.L, "a.c", "new\n")
        write(self.R, "a.c", "old\n")
        write(self.L, "dir/b.c", "b\n")
        write(self.L, "dir/Thumbs.db", "secret")
        j = self.j()
        r = ops.copy(self.L, self.R, [{"l": "a.c", "r": "a.c"}, {"l": "dir", "r": None}], "lr", journal=j)
        self.assertEqual(r["files"], 2)
        self.assertEqual(self.read(self.R, "a.c"), "new\n")
        self.assertEqual(self.read(self.R, "dir/b.c"), "b\n")
        self.assertFalse(os.path.exists(os.path.join(self.R, "dir", "Thumbs.db")))  # excluded names are not copied
        u = j.undo()
        self.assertEqual(self.read(self.R, "a.c"), "old\n")
        self.assertFalse(os.path.exists(os.path.join(self.R, "dir")))
        self.assertEqual(u["skipped"], [])
        with self.assertRaises(ops.OpError):
            j.undo()                                                            # nothing left

    def test_ops01_copy_right_to_left_skips_missing_source(self):
        write(self.R, "r.txt", "r\n")
        r = ops.copy(self.L, self.R, [{"l": None, "r": "r.txt"}, {"l": "x.txt", "r": None}], "rl", journal=self.j())
        self.assertEqual((r["files"], r["skipped"]), (1, ["x.txt"]))
        self.assertEqual(self.read(self.L, "r.txt"), "r\n")

    def test_ops02_undo_skips_a_file_changed_since(self):
        write(self.L, "a.c", "new\n")
        write(self.R, "a.c", "old\n")
        j = self.j()
        ops.copy(self.L, self.R, [{"l": "a.c", "r": "a.c"}], "lr", journal=j)
        p = os.path.join(self.R, "a.c")
        write(self.R, "a.c", "edited by hand\n")
        os.utime(p, (os.path.getmtime(p) + 5,) * 2)
        u = j.undo()
        self.assertEqual(len(u["skipped"]), 1)
        self.assertEqual(self.read(self.R, "a.c"), "edited by hand\n")

    def test_ops03_delete_and_undo(self):
        write(self.L, "d/a.txt", "a\n")
        j = self.j()
        r = ops.delete(self.L, ["d"], "left", journal=j)
        self.assertEqual(r["deleted"], 1)
        self.assertFalse(os.path.exists(os.path.join(self.L, "d")))
        j.undo()
        self.assertEqual(self.read(self.L, "d/a.txt"), "a\n")
        with self.assertRaises(ops.OpError):
            ops.delete(self.L, ["."], journal=j)                                 # never the folder itself

    def test_ops04_paths_stay_inside(self):
        for bad in ("../x", "a/../../x", "/etc/passwd", "C:/x"):
            with self.assertRaises(ops.OpError, msg=bad):
                ops.inside(self.L, bad)
        with self.assertRaises(ops.OpError):
            ops.copy(self.L, self.R, [{"l": "../right/x", "r": None}], "lr", journal=self.j())

    def test_ops05_save_keeps_format_and_refuses_stale(self):
        p = write(self.L, "w.c", "a\nb", eol="\r\n")
        mt = os.path.getmtime(p)
        j = self.j()
        ops.save_text(p, ["a", "B"], "\r\n", "utf-8", False, j, expect_mtime=mt)
        self.assertEqual(self.read(self.L, "w.c"), "a\r\nB")
        with self.assertRaises(ops.OpError):                                     # changed on disk since opened
            ops.save_text(p, ["x"], "\n", "utf-8", True, j, expect_mtime=mt - 100)
        j.undo()
        self.assertEqual(self.read(self.L, "w.c"), "a\r\nb")
        new = os.path.join(self.R, "sub", "new.c")
        ops.save_text(new, ["n"], "\n", "utf-8", True, j)                        # a missing side is created
        self.assertEqual(self.read(self.R, "sub/new.c"), "n\n")

    def test_ops06_history_kept_and_pruned(self):
        j = self.j()
        write(self.L, "a", "1")
        for _ in range(3):
            ops.copy(self.L, self.R, [{"l": "a", "r": None}], "lr", journal=j)
        self.assertEqual(len(j.history()), 3)
        old = ops.KEEP_OPS
        ops.KEEP_OPS = 2
        try:
            ops.copy(self.L, self.R, [{"l": "a", "r": None}], "lr", journal=j)
        finally:
            ops.KEEP_OPS = old
        self.assertEqual(len(j.history()), 2)

    def test_ops07_sessions(self):
        s = Sessions(self.H)
        s.save("Pair", self.L, self.R, {"method": "quick"}, {"filter": "diffs"})
        s.save("Pair", self.L, self.R, {"method": "content"})                     # same name replaces
        s.touch(self.L, self.R)
        s.touch(self.R, self.L)
        s.touch(self.L, self.R)
        d = s.all()
        self.assertEqual([x["name"] for x in d["saved"]], ["Pair"])
        self.assertEqual(d["saved"][0]["rules"]["method"], "content")
        self.assertEqual([(x["left"], x["right"]) for x in d["recent"]], [(self.L, self.R), (self.R, self.L)])
        self.assertTrue(s.delete("Pair"))
        with self.assertRaises(ValueError):
            s.save("  ", self.L, self.R)
