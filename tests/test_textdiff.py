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

    def test_dif02_changed_words(self):
        d = textdiff.diff(["#define MAX (3000u)"], ["#define MAX (3500u)"])
        r = d["rows"][0]
        self.assertEqual(r["kind"], "change")
        self.assertEqual(r["ls"], [[13, 18]])                      # the whole word 3000u, not one digit
        self.assertEqual(r["rs"], [[13, 18]])
        self.assertEqual((r["lc"], r["rc"]), ([[14, 15]], [[14, 15]]))  # inside it, the exact letter: 0 / 5
        r = textdiff.diff(["speed = limit"], ["speed = limitMax"])["rows"][0]
        self.assertEqual((r["ls"], r["lc"], r["rs"], r["rc"]), ([[8, 13]], [], [[8, 16]], [[13, 16]]))
        r = textdiff.diff(["x = foo(a, b)"], ["x = bar(a, c)"])["rows"][0]
        self.assertEqual(r["ls"], [[4, 7], [11, 12]])              # only foo and b; the rest is the same
        r = textdiff.diff(["alpha"], ["  beta gamma  "])["rows"][0]
        self.assertEqual((r["ls"], r["rs"]), ([[0, 5]], [[2, 12]]))  # nothing in common: first word to the end
        r = textdiff.diff(["Value = 1  "], ["value = 2"], {"ignore_case": True, "ignore_trailing": True})["rows"][0]
        self.assertEqual((r["ls"], r["rs"]), ([[8, 9]], [[8, 9]]))  # case and trailing spaces are not marked
        r = textdiff.diff(["ts 2026-01-02 x=1"], ["ts 2027-05-06 x=2"], {"ignore_text": [r"\d{4}-\d\d-\d\d"]})["rows"][0]
        self.assertEqual(r["ls"], [[16, 17]])                      # text an ignore pattern matches is not marked

    def test_dif08_python_indentation(self):
        a = ["def f(x):", "    if x:", "        return 1", "    return 0"]
        b = ["def f(x):", "    if x:", "        return 1", "        return 0"]   # moved into the if: other code
        loose = {"ignore_all_space": True, "ignore_space_change": True}
        self.assertEqual(textdiff.diff(a, b, loose, "m.c")["hunks"], [])      # elsewhere spaces are ignored
        d = textdiff.diff(a, b, loose, "pkg/m.py")
        self.assertEqual(len(d["hunks"]), 1)
        r = d["rows"][3]
        self.assertEqual((r["kind"], r["ind"]), ("change", ["4 spaces", "8 spaces"]))
        self.assertEqual((r["ls"], r["rs"]), ([[0, 4]], [[0, 8]]))            # the indent itself is marked
        self.assertEqual(d["stats"]["indent"], 1)
        self.assertEqual(d["indent"]["left"]["kind"], "spaces")
        self.assertEqual(d["indent"]["left"]["step"], 4)
        # spaces inside a line still follow the rules
        self.assertEqual(textdiff.diff(["    x = 1"], ["    x  =  1"], loose, "m.py")["hunks"], [])
        # a tab against spaces is a difference, and a file indented both ways is "mixed"
        d = textdiff.diff(["if x:", "    y = 1"], ["if x:", "\ty = 1"], loose, "m.py")
        self.assertEqual(d["rows"][1]["ind"], ["4 spaces", "1 tab"])
        mixed = textdiff.diff(["if a:", "\tb", "if c:", "    d"], [], None, "m.pyw")["indent"]["left"]
        self.assertEqual(mixed["kind"], "mixed")
        self.assertIn("indent", textdiff.diff(["a: 1"], ["a: 1"], None, "c.yaml"))  # YAML too
        self.assertNotIn("indent", textdiff.diff(["a"], ["a"], None, "c.txt"))
        # the folder compare agrees: a .py file whose indent changed is different, not minor
        from twinspect import folders
        write(self.L, "m.py", "\n".join(a) + "\n"); write(self.R, "m.py", "\n".join(b) + "\n")
        write(self.L, "m.txt", "\n".join(a) + "\n"); write(self.R, "m.txt", "\n".join(b) + "\n")
        kids = {n["name"]: n["status"] for n in folders.compare(self.L, self.R, loose)["root"]["children"]}
        self.assertEqual(kids, {"m.py": "diff", "m.txt": "minor"})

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

    def test_dif04_large_files_fast_and_aligned(self):
        import random
        import time
        rnd = random.Random(5)
        a = [f"    value_{i} = compute(alpha_{i % 97}, beta, {i})  # note {i}" for i in range(100000)]
        b = list(a)
        for i in rnd.sample(range(100000), 1000):              # 1,000 changes spread over the file
            b[i] = b[i].replace("beta", "gamma")
        del b[500:510]
        b[70000:70000] = ["inserted"] * 5
        t = time.perf_counter()
        d = textdiff.diff(a, b, None, "big.py")
        took = time.perf_counter() - t
        self.assertLess(took, 3.0, f"{took:.2f} s")             # about half a second on a normal PC
        self.assertEqual((d["stats"]["deleted"], d["stats"]["inserted"]), (10, 5))
        # the fast matching never gives a wrong alignment: both files come back whole and in order
        for trial in range(120):
            n = rnd.choice([60, 500, 2500])
            x = [f"l{rnd.randint(0, n // 3)}" if trial % 2 else f"x{i}" for i in range(n)]
            y = list(x)
            for _ in range(rnd.randint(1, 30)):
                k = rnd.randrange(len(y)); r = rnd.random()
                if r < .35: y.insert(k, f"new{rnd.random()}")
                elif r < .7: del y[k]
                else: y[k] += " changed"
            rows = textdiff.diff(x, y)["rows"]
            self.assertEqual([x[r["l"]] for r in rows if r["l"] is not None], x)
            self.assertEqual([y[r["r"]] for r in rows if r["r"] is not None], y)
            self.assertTrue(all(x[r["l"]] == y[r["r"]] for r in rows if r["kind"] == "same"))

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
