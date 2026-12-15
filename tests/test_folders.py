"""CMP: folder compare, statuses, newer side, filters, rules, folder structure."""
import os

from helpers import TmpCase, write
from twinspect import folders as F
from twinspect.rules import Rules

DAY = 86400


def by_rel(res):
    return {(n["l"] or n["r"])["rel"]: n for n in F.walk(res["root"]) if n.get("id")}


class FolderTests(TmpCase):

    def demo(self):
        write(self.L, "same.txt", "a\n", age=DAY)
        write(self.R, "same.txt", "a\n", age=DAY)
        write(self.L, "src/changed.c", "int a;\n", age=3 * DAY)
        write(self.R, "src/changed.c", "int b;\n", age=DAY)
        write(self.L, "src/left.c", "x\n")
        write(self.R, "src/right.c", "y\n")
        write(self.L, "only_left_dir/a.txt", "a\n")
        write(self.L, "eol.h", "a\nb\n")
        write(self.R, "eol.h", "a\nb\n", eol="\r\n")

    def test_cmp01_statuses(self):
        self.demo()
        res = F.compare(self.L, self.R)
        n = by_rel(res)
        self.assertEqual(n["same.txt"]["status"], "same")
        self.assertEqual(n["src/changed.c"]["status"], "diff")
        self.assertEqual(n["src/left.c"]["status"], "left_only")
        self.assertEqual(n["src/right.c"]["status"], "right_only")
        self.assertEqual(n["only_left_dir"]["status"], "left_only")
        self.assertEqual(n["only_left_dir/a.txt"]["status"], "left_only")
        self.assertEqual(n["src"]["status"], "diff")                      # a folder sums its children
        c = res["counts"]
        self.assertEqual((c["diff"], c["left_only"], c["right_only"], c["minor"]), (1, 2, 1, 1))

    def test_cmp02_newer_side(self):
        self.demo()
        n = by_rel(F.compare(self.L, self.R))
        self.assertEqual(n["src/changed.c"]["newer"], "right")
        self.assertIsNone(n["same.txt"]["newer"])                         # identical files have no newer side

    def test_cmp03_excludes(self):
        self.demo()
        write(self.L, ".git/config", "x")
        write(self.R, "__pycache__/m.pyc", b"\x00\x01")
        n = by_rel(F.compare(self.L, self.R))                             # v2: only system files left out
        self.assertEqual(n[".git"]["status"], "left_only")
        self.assertEqual(n["__pycache__"]["status"], "right_only")
        write(self.L, "Thumbs.db", "a"); write(self.R, "Thumbs.db", "b")
        self.assertNotIn("Thumbs.db", by_rel(F.compare(self.L, self.R)))
        from twinspect.rules import OLD_DEFAULT_EXCLUDES, DEFAULT_EXCLUDES
        self.assertEqual(Rules.from_dict({"excludes": list(OLD_DEFAULT_EXCLUDES)}).excludes, DEFAULT_EXCLUDES)
        self.assertEqual(Rules.from_dict({"excludes": [".git"]}).excludes, [".git"])       # an own list is kept
        n = by_rel(F.compare(self.L, self.R, {"excludes": [".git", "__pycache__"]}))
        self.assertNotIn(".git", n)
        self.assertNotIn("__pycache__", n)
        n = by_rel(F.compare(self.L, self.R, {"excludes": ["*.c"]}))
        self.assertNotIn("src/changed.c", n)
        n = by_rel(F.compare(self.L, self.R, {"includes": ["*.h"]}))
        self.assertEqual(sorted(k for k, v in n.items() if v["kind"] == "file"), ["eol.h"])

    def test_cmp14_name_filter(self):
        self.demo()
        write(self.L, "src/old.bak", "x\n")
        write(self.L, "build/out.c", "x\n")
        write(self.R, "build/out.c", "y\n")
        files = lambda res: sorted(k for k, v in by_rel(res).items() if v["kind"] == "file")
        res = F.compare(self.L, self.R, {"includes": "*.c;*.h"})        # ; splits, as typed in the box
        self.assertEqual(files(res), ["build/out.c", "eol.h", "src/changed.c", "src/left.c", "src/right.c"])
        self.assertEqual(res["counts"]["files"], 5)
        shown = F.filter_tree(res["root"], "all", Rules.from_dict({"includes": "*.c;*.h"}))
        names = set(by_rel({"root": shown}))
        self.assertNotIn("only_left_dir", names)                        # a folder left with no file is hidden
        self.assertNotIn("same.txt", names)
        # -name leaves out; a name ending in / is a folder; leaving out alone keeps every other file
        res = F.compare(self.L, self.R, {"includes": ["*.c", "-build/", "!*left*"]})
        self.assertEqual(files(res), ["src/changed.c", "src/right.c"])
        res = F.compare(self.L, self.R, {"includes": "-*.bak"})
        self.assertNotIn("src/old.bak", files(res))
        self.assertIn("same.txt", files(res))
        self.assertIn("only_left_dir", by_rel(res))                     # leaving out only: folders as before
        self.assertIn("only_left_dir", by_rel({"root": F.filter_tree(res["root"], "all", Rules.from_dict({"includes": "-*.bak"}))}))
        # "*" / "*.*" = every file; -name without / leaves out files and folders of that name
        self.assertEqual(files(F.compare(self.L, self.R, {"includes": "*.*"})), files(F.compare(self.L, self.R)))
        self.assertEqual(files(F.compare(self.L, self.R, {"includes": "*.c;-src"})), ["build/out.c"])

    def test_cmp04_minor_text_rules(self):
        self.demo()
        n = by_rel(F.compare(self.L, self.R))
        self.assertEqual(n["eol.h"]["status"], "minor")
        self.assertIn("line endings", n["eol.h"]["note"])
        n = by_rel(F.compare(self.L, self.R, {"ignore_eol": False}))
        self.assertEqual(n["eol.h"]["status"], "diff")
        write(self.L, "ws.py", "a = 1\n")
        write(self.R, "ws.py", "a  =  1   \n")
        self.assertEqual(by_rel(F.compare(self.L, self.R))["ws.py"]["status"], "diff")
        self.assertEqual(by_rel(F.compare(self.L, self.R, {"ignore_space_change": True}))["ws.py"]["status"], "minor")

    def test_cmp05_quick_method(self):
        write(self.L, "a.txt", "aaaa", age=DAY)
        write(self.R, "a.txt", "bbbb", age=DAY)                              # same size, same time
        os.utime(os.path.join(self.R, "a.txt"), (os.path.getmtime(os.path.join(self.L, "a.txt")),) * 2)
        self.assertEqual(by_rel(F.compare(self.L, self.R, {"method": "quick"}))["a.txt"]["status"], "same")
        self.assertEqual(by_rel(F.compare(self.L, self.R, {"method": "content"}))["a.txt"]["status"], "diff")

    def test_cmp06_filters(self):
        self.demo()
        res = F.compare(self.L, self.R)
        rules = Rules()
        names = lambda flt: sorted(n["l"]["rel"] if n["l"] else n["r"]["rel"] for n in F.flat_list(res["root"], flt, rules))
        self.assertEqual(names("diffs"), ["only_left_dir/a.txt", "src/changed.c", "src/left.c", "src/right.c"])
        self.assertEqual(names("diffs_no_orphans"), ["src/changed.c"])
        self.assertEqual(names("no_orphans"), ["eol.h", "same.txt", "src/changed.c"])
        self.assertEqual(names("same"), ["eol.h", "same.txt"])
        self.assertEqual(names("orphans"), ["only_left_dir/a.txt", "src/left.c", "src/right.c"])
        self.assertEqual(names("right_newer"), ["src/changed.c"])
        self.assertEqual(names("left_newer"), [])
        self.assertEqual(names("left_newer_left_only"), ["only_left_dir/a.txt", "src/left.c"])
        self.assertEqual(names("right_newer_right_only"), ["src/changed.c", "src/right.c"])
        self.assertEqual(names("left_only"), ["only_left_dir/a.txt", "src/left.c"])
        self.assertEqual(names("right_only"), ["src/right.c"])
        self.assertEqual(len(names("all")), 6)
        self.assertEqual(set(F.FILTERS), {"all", "diffs", "no_orphans", "diffs_no_orphans", "same", "orphans", "left_newer", "right_newer",
                                          "left_newer_left_only", "right_newer_right_only", "left_only", "right_only"})
        with self.assertRaises(ValueError):
            F.file_matches({"status": "same"}, "nope", rules)

    def test_cmp12_only_compare_files_leaves_out_folders_without_files(self):
        """CMP-12: in `files`, a folder with no file below it is not shown and does not make its parent differ."""
        import os
        for side in (self.L, self.R):
            os.makedirs(os.path.join(side, "pkg"), exist_ok=True)
            with open(os.path.join(side, "pkg", "x.c"), "w") as f:
                f.write("x\n")
        os.makedirs(os.path.join(self.L, "pkg", "empty_left", "deeper"))
        tree = F.compare(self.L, self.R, structure="tree")
        files = F.compare(self.L, self.R, structure="files")
        pkg = lambda r: next(n for n in r["root"]["children"] if n["name"] == "pkg")
        self.assertEqual(pkg(tree)["status"], "diff")
        self.assertEqual(pkg(files)["status"], "same")
        self.assertEqual([c["name"] for c in pkg(files)["children"]], ["x.c"])
        self.assertEqual(files["structure"], "files")

    def test_cmp06_filter_tree_keeps_parents(self):
        self.demo()
        res = F.compare(self.L, self.R)
        t = F.filter_tree(res["root"], "right_only", Rules())
        self.assertEqual([c["name"] for c in t["children"]], ["src"])
        self.assertEqual([c["name"] for c in t["children"][0]["children"]], ["right.c"])

    def test_cmp07_ignore_folder_structure(self):
        write(self.L, "a/x.c", "1\n")
        write(self.R, "b/c/x.c", "1\n")
        write(self.L, "y.c", "1\n")
        res = F.compare(self.L, self.R, structure="flat")
        files = [n for n in F.walk(res["root"]) if n["kind"] == "file"]
        x = next(n for n in files if n["name"] == "x.c")
        self.assertEqual((x["status"], x["l"]["rel"], x["r"]["rel"]), ("same", "a/x.c", "b/c/x.c"))
        self.assertEqual(next(n for n in files if n["name"] == "y.c")["status"], "left_only")

    def test_cmp08_file_vs_folder_same_name(self):
        write(self.L, "thing", "file\n")
        write(self.R, "thing/inside.txt", "x\n")
        n = [x for x in F.walk(F.compare(self.L, self.R)["root"]) if x.get("id")]
        kinds = sorted((x["kind"], x["status"]) for x in n if x["name"] == "thing")
        self.assertEqual(kinds, [("dir", "right_only"), ("file", "left_only")])

    def test_cmp09_missing_folder(self):
        with self.assertRaises(FileNotFoundError):
            F.compare(self.L, os.path.join(self.tmp, "nope"))

    def test_cmp10_binary(self):
        write(self.L, "b.bin", b"\x00\x01\x02")
        write(self.R, "b.bin", b"\x00\x01\x03")
        n = by_rel(F.compare(self.L, self.R))
        self.assertEqual((n["b.bin"]["status"], n["b.bin"]["note"]), ("diff", "binary"))

    def test_cmp11_ignore_comments(self):
        from twinspect import textdiff
        write(self.L, "a.c", "/* header v1 */\nint x = 1; // one\nchar *s = \"// not a comment\";\n/* a\n   b */\nint y;\n")
        write(self.R, "a.c", "/* header v2 */\nint x = 1;\nchar *s = \"// not a comment\";\n// added note\nint y;\n")
        write(self.L, "b.c", "char *s = \"/* a */\";\n")
        write(self.R, "b.c", "char *s = \"/* b */\";\n")
        write(self.L, "c.c", "int a; /* x */\n")
        write(self.R, "c.c", "int b; /* x */\n")
        write(self.L, "n.txt", "a // one\n")
        write(self.R, "n.txt", "a // two\n")
        off = by_rel(F.compare(self.L, self.R))
        self.assertEqual(off["a.c"]["status"], "diff")
        n = by_rel(F.compare(self.L, self.R, {"ignore_comments": True}))
        self.assertEqual(n["a.c"]["status"], "minor")
        self.assertIn("comments", n["a.c"]["note"])
        self.assertEqual(n["b.c"]["status"], "diff")          # inside a string: not a comment
        self.assertEqual(n["c.c"]["status"], "diff")          # the code still differs
        self.assertEqual(n["n.txt"]["status"], "diff")        # not a C-style file
        a = open(os.path.join(self.L, "a.c"), encoding="utf-8").read().splitlines()
        b = open(os.path.join(self.R, "a.c"), encoding="utf-8").read().splitlines()
        d = textdiff.diff(a, b, {"ignore_comments": True}, "a.c")
        self.assertEqual(d["hunks"], [])
        self.assertIn("minor", {r["kind"] for r in d["rows"]})
        self.assertTrue(textdiff.diff(a, b, {"ignore_comments": True}, "a.txt")["hunks"])
        self.assertEqual(textdiff.diff(["x = a/*1*/b;"], ["x = a b;"], {"ignore_comments": True}, "f.c")["hunks"], [])

    def test_cmp11_ignore_comments_command_line(self):
        from twinspect import cli
        import contextlib
        import io
        a = write(self.L, "m.c", "/* v1 */\nint x; // a\nint y;\n")
        b = write(self.R, "m.c", "/* v2 */\nint x;\n// note\nint y;\n")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["diff", a, b]), 1)
            self.assertEqual(cli.main(["diff", "--ignore-comments", a, b]), 0)


class ShownLikeTheFolderViewTests(TmpCase):
    def tree(self):
        write(self.L, "core/a.py", "x"); write(self.R, "core/a.py", "x"); write(self.R, "core/__pycache__/a.pyc", "b")
        write(self.L, "src/b.c", "1"); write(self.R, "src/b.c", "2"); write(self.R, "src/new.c", "n")
        write(self.L, "deep/in/a.c", "1"); write(self.L, "deep/in/b.c", "1"); write(self.R, "deep/in/a.c", "1")
        write(self.L, "Thumbs.db", "t"); write(self.R, "Thumbs.db", "u")

    def test_ui12_a_folder_with_only_one_side_items_inside_is_marked_purple(self):
        self.tree()
        n = by_rel(F.compare(self.L, self.R))
        self.assertTrue(n["core"].get("only_orphans"))
        self.assertTrue(n["deep"].get("only_orphans") and n["deep/in"].get("only_orphans"))
        self.assertFalse(n["src"].get("only_orphans"))                   # a real difference inside: red
        self.assertEqual(n["core"]["status"], "diff")                    # the filters and counts are unchanged

    def test_ui22_windows_attributes_as_letters(self):
        class St:
            st_file_attributes = 1 | 2 | 32                              # read-only, hidden, archive
        self.assertEqual(F._attrs("x", St()), "rh")
        class Plain:
            st_file_attributes = 32
        self.assertEqual(F._attrs("x", Plain()), "")
        self.assertEqual(F._side("a", {"size": 1, "mtime": 0, "attrs": "h"})["attrs"], "h")

    def test_ui23_left_out_items_listed_marked_and_never_counted(self):
        self.tree()
        plain = F.compare(self.L, self.R, {"excludes": ["__pycache__", "Thumbs.db"]})
        res = F.compare(self.L, self.R, {"show_left_out": True, "excludes": ["__pycache__", "Thumbs.db"]})
        n = by_rel(res)
        self.assertTrue(n["Thumbs.db"]["left_out"] and n["core/__pycache__"]["left_out"])
        self.assertTrue(n["core/__pycache__/a.pyc"]["left_out"])           # everything below a left-out folder
        self.assertEqual(n["core"]["status"], "same")                      # not counted in its folder
        self.assertEqual(res["counts"], plain["counts"])
        self.assertEqual(plain["root"]["status"], res["root"]["status"])
        self.assertNotIn("Thumbs.db", [x["name"] for x in F.flat_list(res["root"], "all")])


class IgnoreTextTests(TmpCase):
    def test_cmp13_ignore_text_patterns_make_generated_stamps_minor(self):
        from twinspect import cli, textdiff
        from twinspect.rules import TEXT_PRESETS
        write(self.tmp + "/L", "gen.c", "/* Generated on 2026-12-01 10:00 */\n#define BUILT \"2026-12-01\"\nint a;\n")
        write(self.tmp + "/R", "gen.c", "/* Generated on 2026-12-09 17:42 */\n#define BUILT \"2026-12-09\"\nint a;\n")
        r = F.compare(self.tmp + "/L", self.tmp + "/R", {"ignore_text": [TEXT_PRESETS["dates"][0]]})
        n = r["root"]["children"][0]
        self.assertEqual((n["status"], n["note"]), ("minor", "ignored text (patterns)"))
        self.assertEqual(F.compare(self.tmp + "/L", self.tmp + "/R")["root"]["children"][0]["status"], "diff")
        self.assertEqual(Rules.from_dict({"ignore_text": "a,b\n\nc{1,2}"}).ignore_text, ["a,b", "c{1,2}"])
        self.assertEqual(textdiff.diff(["x 12:30:01 y"], ["x 09:01 y"], {"ignore_text": [TEXT_PRESETS["times"][0]]})["hunks"], [])
        self.assertEqual(textdiff.diff(["a"], ["b"], {"ignore_text": ["("]})["hunks"] != [], True)    # bad pattern skipped
        self.assertEqual(textdiff.diff(["$Id: a.c 12 $"], ["$Id: a.c 13 $"], {"ignore_text": [TEXT_PRESETS["stamps"][0]]})["hunks"], [])
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["diff", self.tmp + "/L/gen.c", self.tmp + "/R/gen.c"]), 1)
            self.assertEqual(cli.main(["diff", "--ignore-preset", "dates", self.tmp + "/L/gen.c", self.tmp + "/R/gen.c"]), 0)
            self.assertEqual(cli.main(["diff", "--ignore-text", r"\d{4}-\d\d-\d\d( \d\d:\d\d)?", self.tmp + "/L/gen.c", self.tmp + "/R/gen.c"]), 0)
