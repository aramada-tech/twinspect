"""DIF: file compare - aligned rows, changed characters, hunks, rules, encodings, unified output."""
from helpers import TmpCase, write
from twinspect import textdiff, textio


class TextDiffTests(TmpCase):

    def test_dif01_alignment(self):
        a = ["one", "two", "three", "four"]
        b = ["one", "TWO", "three", "3.5", "four"]
        d = textdiff.diff(a, b)
        kinds = [(r["kind"], r["l"], r["r"]) for r in d["rows"]]
        self.assertEqual(kinds, [("same", 0, 0), ("change", 1, 1), ("same", 2, 2), ("ins", None, 3), ("same", 3, 4)])
        self.assertEqual(d["stats"]["hunks"], 2)
        self.assertEqual([(h["first"], h["last"]) for h in d["hunks"]], [(1, 1), (3, 3)])

    def test_dif02_changed_characters(self):
        d = textdiff.diff(["#define MAX (3000u)"], ["#define MAX (3500u)"])
        r = d["rows"][0]
        self.assertEqual(r["kind"], "change")
        self.assertEqual(r["ls"], [[14, 15]])
        self.assertEqual(r["rs"], [[14, 15]])

    def test_dif03_rules(self):
        a, b = ["x = 1", "", "y"], ["x  =  1", "y"]
        self.assertTrue(textdiff.diff(a, b)["hunks"])
        d = textdiff.diff(a, b, {"ignore_space_change": True, "ignore_blank_lines": True})
        self.assertEqual(d["hunks"], [])
        self.assertIn("minor", {r["kind"] for r in d["rows"]})
        self.assertEqual(textdiff.diff(["ABC"], ["abc"], {"ignore_case": True})["hunks"], [])

    def test_dif04_delete_and_big(self):
        a = [f"line {i}" for i in range(20000)]
        b = a[:100] + a[101:] + ["tail"]
        d = textdiff.diff(a, b)
        self.assertEqual(d["stats"]["deleted"], 1)
        self.assertEqual(d["stats"]["inserted"], 1)

    def test_dif05_read_keeps_format(self):
        p = write(self.L, "w.c", "a\nb\n", eol="\r\n")
        t = textio.read_text(p)
        self.assertEqual((t["lines"], t["eol"], t["final_newline"], t["encoding"]), (["a", "b"], "\r\n", True, "utf-8"))
        p = write(self.L, "bom.txt", b"\xef\xbb\xbfhi")
        t = textio.read_text(p)
        self.assertEqual((t["lines"], t["encoding"], t["final_newline"]), (["hi"], "utf-8-sig", False))
        p = write(self.L, "latin.txt", "caf\xe9\n".encode("cp1252"))
        self.assertEqual(textio.read_text(p)["lines"], ["caf\xe9"])
        self.assertTrue(textio.read_text(write(self.L, "x.bin", b"ab\x00cd"))["binary"])
        self.assertEqual(textio.encode_lines(["a", "b"], "\r\n", "utf-8-sig", True), b"\xef\xbb\xbfa\r\nb\r\n")

    def test_dif06_unified(self):
        a = ["a", "b", "c", "d", "e", "f", "g", "h"]
        b = ["a", "B", "c", "d", "e", "F", "g", "h"]
        u = textdiff.unified(a, b, "l", "r")
        self.assertEqual(u.count("@@"), 2)                                   # one hunk: the context touches
        self.assertIn("-b\n+B", u)
        self.assertIn("-f\n+F", u)
        self.assertEqual(textdiff.unified(a, a, "l", "r"), "--- l\n+++ r\n")
