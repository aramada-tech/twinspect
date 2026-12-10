"""UI-10: a folder or file dropped on the window is found by name near the folders in use, kept only when its
contents match what was dropped."""
import os
import tempfile
import unittest

from twinspect import locate as LOC


def _mk(root, rel, text="x"):
    p = os.path.join(root, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)
    return p


class TestLocate(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        r = self.root = self.t.name
        _mk(r, "work/rel_1/a.c", "int a;")            # the folder on screen
        _mk(r, "work/rel_2/a.c", "int a2;")           # beside it: the one dropped
        _mk(r, "work/rel_2/sub/b.c", "b")
        _mk(r, "other/rel_2/a.c", "different")        # same name, other contents
        self.home = os.path.join(r, "home")
        os.makedirs(self.home)
        self.fp = {"children": [{"name": "a.c", "dir": False, "size": 7}, {"name": "sub", "dir": True}], "count": 2}

    def tearDown(self):
        self.t.cleanup()

    def test_ui10_found_beside_the_folder_on_screen_by_contents(self):
        """UI-10: rel_2 beside rel_1 matches; the other rel_2 (other contents) does not."""
        got = LOC.locate("rel_2", "dir", self.fp, [os.path.join(self.root, "work", "rel_1")], self.home)
        self.assertEqual(got, [os.path.join(self.root, "work", "rel_2")])

    def test_ui10_same_name_other_contents_is_never_taken(self):
        fp = {"children": [{"name": "a.c", "dir": False, "size": 99}], "count": 1}
        self.assertEqual(LOC.locate("rel_2", "dir", fp, [os.path.join(self.root, "work", "rel_1")], self.home), [])
        fp = dict(self.fp, count=5)                    # more entries than the place has
        self.assertEqual(LOC.locate("rel_2", "dir", fp, [os.path.join(self.root, "work", "rel_1")], self.home), [])

    def test_ui10_several_matches_are_all_given(self):
        _mk(self.root, "work/copy/rel_2/a.c", "int a2;")
        os.makedirs(os.path.join(self.root, "work", "copy", "rel_2", "sub"))
        got = LOC.locate("rel_2", "dir", self.fp, [os.path.join(self.root, "work", "rel_1")], self.home)
        self.assertEqual(len(got), 2)

    def test_ui10_a_file_by_size_and_time(self):
        p = _mk(self.root, "work/rel_1/x.arxml", "<a/>")
        fp = {"size": 4, "mtime": os.path.getmtime(p) * 1000}
        self.assertEqual(LOC.locate("x.arxml", "file", fp, [os.path.join(self.root, "work", "rel_2")], self.home), [p])
        fp["mtime"] += 60000
        self.assertEqual(LOC.locate("x.arxml", "file", fp, [os.path.join(self.root, "work", "rel_2")], self.home), [])

    def test_ui10_attack_names_that_climb_are_refused(self):
        for bad in ("", ".", "..", "../work"):
            got = LOC.locate(bad, "dir", {}, [os.path.join(self.root, "work", "rel_1")], self.home)
            self.assertTrue(all(os.path.basename(g) not in ("", ".", "..") for g in got))
        self.assertEqual(LOC.locate("rel_2", "other", self.fp, [self.root], self.home), [])

    def test_ui10_explorer_selection_gives_the_exact_path(self):
        """UI-10 v2: what is selected in a Windows Explorer window is taken first, even far from any root."""
        far = os.path.join(self.root, "deep", "a", "b", "c", "rel_2")
        _mk(far, "a.c", "int a2;")
        os.makedirs(os.path.join(far, "sub"))
        ex = {"folders": [os.path.dirname(far)], "selected": [far, os.path.join(self.root, "nothing")]}
        self.assertEqual(LOC.locate("rel_2", "dir", self.fp, [], self.home, ex=ex), [far])
        ex = {"folders": [os.path.dirname(far)], "selected": []}       # not selected: an open folder is a root
        self.assertEqual(LOC.locate("rel_2", "dir", self.fp, [], self.home, ex=ex, deep=False), [far])
        self.assertEqual(LOC.locate("rel_2", "file", {}, [], self.home, ex={"folders": [], "selected": [far]},
                                    deep=False), [])              # a folder is not taken for a file

    def test_ui10_explorer_answer_is_read_safely(self):
        self.assertEqual(LOC.explorer(lambda s: '[{"folder":"C:\\\\w","selected":["C:\\\\w\\\\x"]},{"folder":"::{20D04FE0}"}]'),
                         {"folders": ["C:\\w"], "selected": ["C:\\w\\x"]})
        self.assertEqual(LOC.explorer(lambda s: '{"folder":"D:\\\\p","selected":"D:\\\\p\\\\f"}'),
                         {"folders": ["D:\\p"], "selected": ["D:\\p\\f"]})
        for bad in ("", "not json", "42", "[1, null]"):
            self.assertEqual(LOC.explorer(lambda s, b=bad: b), {"folders": [], "selected": []})
        self.assertIn("SelectedItems", LOC._EXPLORER_PS)

    def test_ui10_deeper_look_finds_a_folder_further_down(self):
        far = os.path.join(self.root, "work", "x", "y", "rel_9")
        _mk(far, "a.c", "int a2;")
        fp = {"children": [{"name": "a.c", "dir": False, "size": 7}], "count": 1}
        near = [os.path.join(self.root, "work", "rel_1")]
        none = {"folders": [], "selected": []}
        self.assertEqual(LOC.locate("rel_9", "dir", fp, near, self.home, ex=none, deep=False), [])
        self.assertEqual(LOC.locate("rel_9", "dir", fp, near, self.home, ex=none), [far])


if __name__ == "__main__":
    unittest.main()
