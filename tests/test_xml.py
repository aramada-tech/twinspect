"""XML: XML and ARXML compared by structure - elements matched by SHORT-NAME, definition, name or id."""
import contextlib
import io

from helpers import TmpCase, write
from twinspect import cli, xmlcompare as X
from twinspect import folders as F

ARX = """<?xml version="1.0" encoding="UTF-8"?>
<AUTOSAR xmlns="http://autosar.org/schema/r4.0">
  <AR-PACKAGES>
    <AR-PACKAGE UUID="{u}1">
      <SHORT-NAME>Demo</SHORT-NAME>
      <ELEMENTS>
        <ECUC-MODULE-CONFIGURATION-VALUES UUID="{u}2">
          <SHORT-NAME>Gadget</SHORT-NAME>
          <CONTAINERS>
{containers}
          </CONTAINERS>
        </ECUC-MODULE-CONFIGURATION-VALUES>
      </ELEMENTS>
    </AR-PACKAGE>
  </AR-PACKAGES>
</AUTOSAR>
"""


def container(name, params="", refs=""):
    return f"""            <ECUC-CONTAINER-VALUE>
              <SHORT-NAME>{name}</SHORT-NAME>
              <PARAMETER-VALUES>{params}</PARAMETER-VALUES>
              <REFERENCE-VALUES>{refs}</REFERENCE-VALUES>
            </ECUC-CONTAINER-VALUE>"""


def num(defn, v):
    return (f"<ECUC-NUMERICAL-PARAM-VALUE><DEFINITION-REF DEST=\"ECUC-INTEGER-PARAM-DEF\">/Defs/Gadget/Item/{defn}"
            f"</DEFINITION-REF><VALUE>{v}</VALUE></ECUC-NUMERICAL-PARAM-VALUE>")


def ref(defn, target):
    return (f"<ECUC-REFERENCE-VALUE><DEFINITION-REF DEST=\"ECUC-REFERENCE-DEF\">/Defs/Gadget/Item/{defn}"
            f"</DEFINITION-REF><VALUE-REF DEST=\"ECUC-CONTAINER-VALUE\">{target}</VALUE-REF></ECUC-REFERENCE-VALUE>")


def arxml(containers, u="a"):
    return ARX.format(u=u, containers="\n".join(containers))


class XmlTests(TmpCase):

    def diff(self, a, b, name="x.arxml", ignore=("UUID",)):
        pa, pb = write(self.L, name, a), write(self.R, name, b)
        return X.compare_files(pa, pb, ignore)

    def test_xml01_matched_by_identity_order_and_layout_ignored(self):
        a = arxml([container("Alpha", num("Limit", 10) + num("Size", 3)), container("Beta", num("Limit", 5))])
        b = arxml([container("Beta", num("Limit", 5)), container("Alpha", num("Size", 3) + num("Limit", 10))], u="z")
        b = b.replace("  ", "\t")
        res = self.diff(a, b)
        self.assertEqual(res["changes"], [])                    # moved, reordered, re-indented, new UUIDs
        # generic XML: id / name attributes and a <name> child
        g1 = '<cfg><item id="a" v="1"/><item id="b" v="2"/><user><name>ann</name><age>30</age></user></cfg>'
        g2 = '<cfg>\n  <user><age>30</age><name>ann</name></user>\n  <item id="b" v="2"/>\n  <item id="a" v="1"/>\n</cfg>'
        self.assertEqual(self.diff(g1, g2, "g.xml")["changes"], [])
        g3 = g2.replace('v="1"', 'v="9"')
        ch = self.diff(g1, g3, "g.xml")["changes"]
        self.assertEqual([(c["kind"], c["what"], c["left"], c["right"]) for c in ch], [("changed", "item[a] / @v", "1", "9")])

    def test_xml02_changes_named_by_path_with_lines(self):
        a = arxml([container("Alpha", num("Limit", 10) + num("Size", 3)), container("Gamma")])
        b = arxml([container("Alpha", num("Limit", 12)), container("Delta")])
        ch = self.diff(a, b)["changes"]
        got = {(c["kind"], c["where"], c["what"], c["left"], c["right"]) for c in ch}
        self.assertIn(("changed", "/Demo/Gadget/Alpha", "PARAMETER-VALUES / ECUC-NUMERICAL-PARAM-VALUE[Limit] / VALUE",
                       "10", "12"), got)
        self.assertIn(("removed", "/Demo/Gadget/Alpha", "PARAMETER-VALUES / ECUC-NUMERICAL-PARAM-VALUE[Size]", "3", None),
                      got)
        self.assertIn(("removed", "/Demo/Gadget/Gamma", "ECUC-CONTAINER-VALUE", "Gamma", None), got)
        self.assertIn(("added", "/Demo/Gadget/Delta", "ECUC-CONTAINER-VALUE", None, "Delta"), got)
        self.assertEqual(len(ch), 4)
        lim = next(c for c in ch if c["kind"] == "changed")
        self.assertEqual(a.splitlines()[lim["ll"] - 1].count("Limit"), 1)   # the line of the element
        # UUID is ignored by default; an attribute the user does not ignore is a change
        self.assertTrue(self.diff(arxml([container("A")]), arxml([container("A")], u="q"), ignore=())["changes"])

    def test_xml02_lists_of_one_definition(self):
        # several references with one definition: equal ones pair first, so one added target is one change
        a = arxml([container("A", refs=ref("Users", "/Demo/Gadget/X") + ref("Users", "/Demo/Gadget/Y"))])
        b = arxml([container("A", refs=ref("Users", "/Demo/Gadget/Y") + ref("Users", "/Demo/Gadget/W")
                             + ref("Users", "/Demo/Gadget/X"))])
        ch = self.diff(a, b)["changes"]
        self.assertEqual([(c["kind"], c["right"]) for c in ch], [("added", "/Demo/Gadget/W")])

    def test_xml03_folder_status_and_fallback(self):
        a = arxml([container("Alpha", num("Limit", 10)), container("Beta")])
        write(self.L, "same.arxml", a)
        write(self.R, "same.arxml", arxml([container("Beta"), container("Alpha", num("Limit", 10))], u="k"))
        write(self.L, "diff.arxml", a)
        write(self.R, "diff.arxml", a.replace("<VALUE>10<", "<VALUE>11<"))
        write(self.L, "bad.xml", "<a><b></a>")
        write(self.R, "bad.xml", "<a><b></a> ")
        n = {(x["l"] or x["r"])["rel"]: x for x in F.walk(F.compare(self.L, self.R)["root"]) if x.get("id")}
        self.assertEqual(n["same.arxml"]["status"], "minor")
        self.assertIn("same XML content", n["same.arxml"]["note"])
        self.assertEqual((n["diff.arxml"]["status"], n["diff.arxml"]["note"]), ("diff", "1 XML change"))
        self.assertEqual(n["bad.xml"]["status"], "diff")              # not XML: compared as text
        off = {(x["l"] or x["r"])["rel"]: x for x in F.walk(F.compare(self.L, self.R, {"xml_smart": False})["root"])
               if x.get("id")}
        self.assertEqual(off["same.arxml"]["status"], "diff")
        # entities are never expanded
        with self.assertRaises(X.XmlError):
            X.parse(b'<!DOCTYPE a [<!ENTITY e "x">]><a>&e;</a>')
        # command line: structure by default, text with --xml-as-text
        pa, pb = self.L + "/same.arxml", self.R + "/same.arxml"
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cli.main(["diff", pa, pb]), 0)
            self.assertEqual(cli.main(["diff", "--xml-as-text", pa, pb]), 1)
            self.assertEqual(cli.main(["diff", self.L + "/diff.arxml", self.R + "/diff.arxml"]), 1)
        self.assertIn("~ /Demo/Gadget/Alpha", out.getvalue())


class XmlCopyTests(TmpCase):
    """XML-05: one change copied across in the text, the rest of the file untouched."""

    def lines(self, s):
        return s.split("\n")

    def copy_all(self, a, b, d):
        """Copy change 0 until none is left; returns the changed side."""
        a, b = self.lines(a), self.lines(b)
        for _ in range(50):
            if not X.compare_texts(a, b)["changes"]:
                return a, b
            r = X.copy_change(a, b, 0, d)
            if r["side"] == "r":
                b = r["lines"]
            else:
                a = r["lines"]
        self.fail("copying did not end")

    def test_xml05_copy_each_kind_both_ways(self):
        a = arxml([container("Alpha", num("Limit", 10) + num("Size", 3)), container("Beta"), container("Gamma")])
        b = arxml([container("Beta"), container("Alpha", num("Limit", 12)), container("Delta")], u="z")
        la, lb = self.lines(a), self.lines(b)
        _, nb = self.copy_all(a, b, "lr")
        self.assertEqual(X.compare_texts(la, nb)["changes"], [])
        self.assertIn('UUID="z1"', "\n".join(nb))                      # untouched parts stay as they were
        na, _ = self.copy_all(a, b, "rl")
        self.assertEqual(X.compare_texts(na, lb)["changes"], [])
        # one change only: the value; nothing else moves
        r = X.copy_change(la, lb, 0, "lr", expect={"kind": "changed", "where": "/Demo/Gadget/Alpha",
                                                   "what": "PARAMETER-VALUES / ECUC-NUMERICAL-PARAM-VALUE[Limit] / VALUE"})
        diff = [(x, y) for x, y in zip(lb, r["lines"]) if x != y]
        self.assertEqual(len(diff), 1)
        self.assertIn("<VALUE>10</VALUE>", diff[0][1])

    def test_xml05_indentation_empty_parent_and_one_line_files(self):
        a = '<cfg>\n  <list>\n    <item id="a" v="1"/>\n    <item id="b" v="2"/>\n  </list>\n</cfg>\n'
        b = '<cfg>\n\t<list/>\n</cfg>\n'
        _, nb = self.copy_all(a, b, "lr")
        self.assertEqual(X.compare_texts(self.lines(a), nb)["changes"], [])
        self.assertIn('\t\t<item id="a" v="1"/>', nb)                  # indented like the target
        self.assertIn("\t</list>", nb)
        one_a, one_b = '<r><x id="1">A</x><x id="2">B</x></r>', '<r><x id="2">C</x><x id="3">D</x></r>'
        _, nb = self.copy_all(one_a, one_b, "lr")
        self.assertEqual(X.compare_texts([one_a], nb)["changes"], [])

    def test_xml05_attributes_and_refusals(self):
        a, b = ['<r><x id="1" v="1" w="&amp;q"/></r>'], ['<r><x id="1" v=\'2\' z="9"/></r>']
        _, nb = self.copy_all(a[0], b[0], "lr")
        self.assertEqual(X.compare_texts(a, nb)["changes"], [])
        self.assertIn("w=\"&amp;q\"", nb[0])
        with self.assertRaises(X.CopyError):
            X.copy_change(a, b, 0, "lr", expect={"kind": "added", "where": "/", "what": "nothing"})
        with self.assertRaises(X.CopyError):
            X.copy_change(a, b, 99, "lr")
        with self.assertRaises(X.CopyError):
            X.copy_change(["<a/>"], ["<b/>"], 0, "lr")                 # root elements differ


class SideBySide(TmpCase):
    A = """<R><P><SHORT-NAME>Pkg</SHORT-NAME>
  <C><SHORT-NAME>A</SHORT-NAME><V>1</V></C>
  <C><SHORT-NAME>B</SHORT-NAME><V>2</V></C>
  <C><SHORT-NAME>G</SHORT-NAME><V>7</V></C>
</P></R>"""
    B = """<R><P><SHORT-NAME>Pkg</SHORT-NAME>
  <C><SHORT-NAME>B</SHORT-NAME><V>3</V></C>
  <C><SHORT-NAME>A</SHORT-NAME><V>1</V></C>
  <C><SHORT-NAME>N</SHORT-NAME><V>9</V></C>
</P></R>"""

    def rows(self, a=None, b=None):
        return X.table_texts((a or self.A).split("\n"), (b or self.B).split("\n"))["rows"]

    def test_xml07_side_by_side_rows_line_up_by_name(self):
        rows = self.rows()
        by = {(r["l"], r["r"]): r for r in rows}
        self.assertEqual(by[("C  A", "C  A")]["st"], "same")              # moved, still one row
        self.assertEqual(by[("C  B", "C  B")]["st"], "inner")
        self.assertEqual(by[("V = 2", "V = 3")]["st"], "changed")
        self.assertEqual(by[("C  G", None)]["st"], "lo")
        self.assertEqual(by[("V = 7", None)]["st"], "lo")                  # what is inside comes too
        self.assertEqual(by[(None, "C  N")]["st"], "ro")
        self.assertFalse(any(r["l"] and r["l"].startswith("SHORT-NAME") for r in rows))   # name is on its row
        self.assertEqual([r["d"] for r in rows][:3], [0, 1, 2])
        self.assertTrue(all(r["st"] == "same" for r in self.rows(self.A, self.A)))

    def test_xml07_copy_row_copies_the_whole_element(self):
        rows = self.rows()
        a, b = self.A.split("\n"), self.B.split("\n")
        i = next(k for k, r in enumerate(rows) if r["l"] == "C  B")
        out = X.copy_row(a, b, i, "lr")
        self.assertEqual(out["side"], "r")
        self.assertIn("<C><SHORT-NAME>B</SHORT-NAME><V>2</V></C>", "\n".join(out["lines"]))
        g = next(k for k, r in enumerate(rows) if r["l"] == "C  G")
        self.assertIn("<SHORT-NAME>G</SHORT-NAME><V>7</V>", "\n".join(X.copy_row(a, b, g, "lr")["lines"]))
        self.assertNotIn("SHORT-NAME>G<", "\n".join(X.copy_row(a, b, g, "rl")["lines"]))    # removed from the left
        n = next(k for k, r in enumerate(rows) if r["r"] == "C  N")
        self.assertIn("SHORT-NAME>N<", "\n".join(X.copy_row(a, b, n, "rl")["lines"]))
        same = next(k for k, r in enumerate(rows) if r["st"] == "same")
        with self.assertRaises(X.CopyError):
            X.copy_row(a, b, same, "lr")
        with self.assertRaises(X.CopyError):
            X.copy_row(a, b, i, "lr", expect={"l": "C  Z", "r": "C  Z"})

    def test_xml09_command_line_table_and_csv(self):
        a = write(self.tmp, "l/x.arxml", self.A)
        b = write(self.tmp, "r/x.arxml", self.B)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(cli.main(["diff", "--table", "--width", "100", a, b]), 1)
        lines = out.getvalue().splitlines()
        row = next(l for l in lines if "V = 2" in l)
        self.assertIn(" ! ", row)
        self.assertIn("V = 3", row)                                         # one row, both sides
        self.assertTrue(any(l.endswith(" <") and "C  G" in l for l in lines))
        self.assertTrue(any(l.rstrip().endswith("C  N") and " > " in l for l in lines))
        self.assertTrue(all(len(l) <= 100 for l in lines[:-1]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            cli.main(["diff", "--table", "--only-diffs", a, b])
        self.assertFalse(any("C  A" in l for l in out.getvalue().splitlines()))   # same container left out
        csvp = self.tmp + "/t.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["diff", "--csv", csvp, a, b]), 1)
        import csv
        with open(csvp, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        self.assertEqual(rows[0][:5], ["Status", "Path", "Element", "Left value", "Right value"])
        self.assertIn(["Changed", "/R/Pkg/B/V", "V", "2", "3"], [r[:5] for r in rows])
        self.assertIn(["Only right", "/R/Pkg/N", "C"], [r[:3] for r in rows])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["diff", "--table", a, a]), 0)
