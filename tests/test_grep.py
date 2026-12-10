"""SRCH-01: a text searched inside the files of a folder comparison, on both sides."""
from helpers import TmpCase, write
from twinspect import grep as G


class GrepTests(TmpCase):
    def setUp(self):
        super().setUp()
        L, R = self.tmp + "/L", self.tmp + "/R"
        write(L, "a.c", "int Limit = 1;\nint x;\nlimit again\n")
        write(R, "a.c", "int x;\nint LIMIT = 2;\n")
        write(L, "only_left.h", "#define LIMIT 4\n")
        write(R, "b.txt", "nothing here\n")
        write(L, "bin.dat", b"\x00\x01LIMIT\x00".decode("latin-1"), mode="w")
        self.L, self.R = L, R
        self.pairs = [["a.c", "a.c"], ["only_left.h", None], [None, "b.txt"], ["bin.dat", None]]

    def test_srch01_counts_lines_per_side_with_the_first_hit(self):
        r = G.search(self.L, self.R, self.pairs, "limit")
        self.assertEqual(r["hits"][0], {"l": 2, "ll": 1, "r": 1, "rl": 2, "line": "int Limit = 1;"})
        self.assertEqual(r["hits"][1]["l"], 1)
        self.assertNotIn(2, r["hits"])                          # no hit: not listed
        self.assertNotIn(3, r["hits"])                          # binary: not read
        self.assertEqual(r["skipped"], 1)
        self.assertEqual(r["files"], 5)

    def test_srch01_case_word_and_pattern(self):
        self.assertEqual(G.search(self.L, self.R, self.pairs, "LIMIT", case=True)["hits"][0], {"r": 1, "rl": 2, "line": "int LIMIT = 2;"})
        self.assertNotIn(0, G.search(self.L, self.R, self.pairs, "imi", word=True)["hits"])
        self.assertEqual(G.search(self.L, self.R, self.pairs, r"Limit\s*=", regex=True)["hits"][0]["l"], 1)
        with self.assertRaises(ValueError):
            G.search(self.L, self.R, self.pairs, "(", regex=True)
        with self.assertRaises(ValueError):
            G.search(self.L, self.R, self.pairs, "")

    def test_srch01_attack_paths_outside_the_roots_are_not_read(self):
        write(self.tmp, "secret.txt", "limit\n")
        r = G.search(self.L, self.R, [["../secret.txt", None], ["/etc/passwd", None]], "limit")
        self.assertEqual(r["hits"], {})
