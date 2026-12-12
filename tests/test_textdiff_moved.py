"""Moved blocks (DIF-16)."""
import unittest

import helpers  # noqa: F401 - puts the package on the path
from twinspect import textdiff


def moved_left(a, b):
    return {r["l"]: r["moved"]["to"] for r in textdiff.diff(a, b)["rows"] if r.get("moved") and r["kind"] == "del"}


class TestMoved(unittest.TestCase):
    def test_dif16_moved_block_marked_both_sides(self):
        a = ["head", "def f():", "    return 1", "b", "c", "tail"]
        b = ["head", "b", "c", "def f():", "    return 1", "tail"]
        d = textdiff.diff(a, b)
        self.assertEqual(d["stats"]["moved"], 1)
        left = moved_left(a, b)                    # the diff picks which block moved; each pair is the same text
        self.assertEqual(len(left), 2)
        self.assertTrue(all(a[i] == b[j] for i, j in left.items()))
        right = {r["r"]: r["moved"]["from"] for r in d["rows"] if r.get("moved") and r["kind"] == "ins"}
        self.assertEqual(right, {j: i for i, j in left.items()})

    def test_dif16_changed_while_moved_is_no_move(self):
        a = ["alpha", "beta", "gamma", "delta"]
        b = ["gamma", "delta", "alpha2", "beta2"]
        self.assertEqual(moved_left(a, b), {})

    def test_dif16_one_short_line_or_blank_lines_are_no_move(self):
        self.assertEqual(moved_left(["}", "x", "y"], ["x", "y", "}"]), {})
        a = ["", "", "x", "y"]
        self.assertTrue(all(a[i].strip() for i in moved_left(a, ["x", "y", "", ""])))
        long = "result = compute_the_total(values)"
        self.assertEqual(moved_left([long, "x", "y"], ["x", "y", long]), {0: 2})
