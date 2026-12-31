"""Zip as folders, sync, patch, bytes, tables, the editor command (0.1.0.009)."""
import os
import re
import shutil
import subprocess
import zipfile

from helpers import TmpCase, write
from twinspect import archive, hexdiff, ops, patch, server, tablediff
from twinspect import folders as F
from twinspect.rules import Rules


def by_rel(res):
    out = {}
    for n in F.walk(res["root"]):
        rel = (n.get("l") or n.get("r") or {}).get("rel")
        if rel:
            out[rel] = n
    return out


def zipped(path, files):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)


def xlsx(path, rows, sheet="Data"):
    ss, body = [], ""
    for ri, row in enumerate(rows, 1):
        cells = ""
        for ci, v in enumerate(row):
            ref = chr(65 + ci) + str(ri)
            if isinstance(v, str):
                ss.append(v)
                cells += f'<c r="{ref}" t="s"><v>{len(ss) - 1}</v></c>'
            else:
                cells += f'<c r="{ref}"><v>{v}</v></c>'
        body += f'<row r="{ri}">{cells}</row>'
    zipped(path, {
        "xl/workbook.xml": '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://'
                           'schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Other" '
                           f'sheetId="1" r:id="rId2"/><sheet name="{sheet}" sheetId="2" r:id="rId1"/></sheets></workbook>',
        "xl/_rels/workbook.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                      '<Relationship Id="rId1" Target="worksheets/sheet1.xml" Type="x"/>'
                                      '<Relationship Id="rId2" Target="/xl/worksheets/sheet2.xml" Type="x"/></Relationships>',
        "xl/sharedStrings.xml": '<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                                + "".join(f"<si><t>{s}</t></si>" for s in ss) + "</sst>",
        "xl/worksheets/sheet1.xml": '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                                    f"<sheetData>{body}</sheetData></worksheet>",
        "xl/worksheets/sheet2.xml": '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                                    '<sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>x</t></is></c></row></sheetData></worksheet>',
    })


class MoreTests(TmpCase):
    def test_cmp15_zip_as_folder(self):
        zipped(os.path.join(self.L, "lib.zip"), {"src/a.c": "int a = 1;\n", "src/same.h": "x\n", "eol.txt": "a\nb\n", "gone.txt": "g"})
        zipped(os.path.join(self.R, "lib.zip"), {"src/a.c": "int a = 2;\n", "src/same.h": "x\n", "eol.txt": "a\r\nb\r\n", "new/n.txt": "n"})
        zipped(os.path.join(self.L, "solo.jar"), {"k.txt": "k"})
        write(self.L, "broken.zip", "not a zip")
        write(self.R, "broken.zip", "not a zip either")
        n = by_rel(F.compare(self.L, self.R))
        self.assertTrue(n["lib.zip"]["arc"])
        self.assertEqual(n["lib.zip"]["kind"], "dir")
        self.assertEqual(n["lib.zip"]["status"], "diff")
        self.assertEqual(n["lib.zip!/src/a.c"]["status"], "diff")
        self.assertEqual(n["lib.zip!/src/same.h"]["status"], "same")
        self.assertEqual(n["lib.zip!/eol.txt"]["status"], "minor")                 # the text rules apply inside
        self.assertEqual(n["lib.zip!/gone.txt"]["status"], "left_only")
        self.assertEqual(n["lib.zip!/new"]["status"], "right_only")
        self.assertEqual(n["solo.jar"]["status"], "left_only")
        self.assertEqual(n["solo.jar!/k.txt"]["status"], "left_only")
        self.assertEqual(n["broken.zip"]["kind"], "file")                         # unreadable: compared as a file
        self.assertEqual(n["broken.zip"]["status"], "diff")
        off = by_rel(F.compare(self.L, self.R, {"open_archives": False}))
        self.assertEqual(off["lib.zip"]["kind"], "file")
        self.assertNotIn("lib.zip!/src/a.c", off)
        # the name filter reaches inside
        self.assertNotIn("lib.zip!/eol.txt", by_rel(F.compare(self.L, self.R, {"includes": "*.c;*.h"})))
        # read through the window's server: text, read only; writes refused
        app = server.App(self.L, self.R, home=os.path.join(self.tmp, "home"))
        vp = os.path.join(self.L, "lib.zip") + "!/src/a.c"
        d = app.api("filediff", {"left": vp, "right": os.path.join(self.R, "lib.zip") + "!/src/a.c"})
        self.assertEqual(d["left"]["lines"], ["int a = 1;"])
        self.assertTrue(d["left"]["readonly"])
        self.assertEqual(len(d["diff"]["hunks"]), 1)
        with self.assertRaises(ops.OpError):
            app.api("save", {"path": vp, "lines": ["x"]})
        with self.assertRaises(ops.OpError):
            app.api("copy", {"left": self.L, "right": self.R, "items": [{"l": "lib.zip!/src/a.c", "r": "lib.zip!/src/a.c"}], "direction": "lr"})
        with self.assertRaises(ops.OpError):
            app.api("delete", {"root": self.L, "rels": ["lib.zip!/gone.txt"]})
        self.assertEqual(archive.split(self.L + "\\lib.ZIP!\\src\\a.c")[1], "src/a.c")
        from twinspect import grep as G                                             # text search reads inside
        g = G.search(self.L, self.R, [["lib.zip!/src/a.c", "lib.zip!/src/a.c"]], "int a")
        self.assertEqual((g["hits"][0]["l"], g["hits"][0]["r"]), (1, 1))

    def test_ops08_sync(self):
        write(self.L, "same.txt", "s\n"); write(self.R, "same.txt", "s\n")
        write(self.L, "new_left.txt", "new\n", age=0); write(self.R, "new_left.txt", "old\n", age=86400)
        write(self.L, "new_right.txt", "old\n", age=86400); write(self.R, "new_right.txt", "new\n", age=0)
        write(self.L, "lonly/a.txt", "a\n"); write(self.R, "ronly.txt", "r\n")
        res = F.compare(self.L, self.R)

        def acts(mode):
            return sorted((a["act"], a.get("dir") or a.get("side"), a.get("l") or a.get("r") or a.get("rel"))
                          for a in ops.sync_plan(res["root"], mode)["actions"])
        self.assertEqual(acts("mirror_lr"), [("copy", "lr", "lonly"), ("copy", "lr", "new_left.txt"),
                                             ("copy", "lr", "new_right.txt"), ("delete", "r", "ronly.txt")])
        self.assertEqual(acts("update_lr"), [("copy", "lr", "lonly"), ("copy", "lr", "new_left.txt")])
        self.assertEqual(acts("update_both"), [("copy", "lr", "lonly"), ("copy", "lr", "new_left.txt"),
                                               ("copy", "rl", "new_right.txt"), ("copy", "rl", "ronly.txt")])
        self.assertEqual(acts("mirror_rl"), [("copy", "rl", "new_left.txt"), ("copy", "rl", "new_right.txt"),
                                             ("copy", "rl", "ronly.txt"), ("delete", "l", "lonly")])
        plan = ops.sync_plan(res["root"], "update_lr")
        self.assertEqual(len(plan["skipped"]), 1)                                   # right newer: left alone
        with self.assertRaises(ops.OpError):
            ops.sync_plan(res["root"], "sideways")
        j = ops.Journal(os.path.join(self.tmp, "home"))
        r = ops.sync(self.L, self.R, ops.sync_plan(res["root"], "mirror_lr")["actions"], journal=j)
        self.assertEqual((r["copied"], r["deleted"]), (3, 1))
        after = F.compare(self.L, self.R)
        self.assertEqual(after["root"]["status"], "same")                          # the right is like the left
        j.undo()
        back = by_rel(F.compare(self.L, self.R))
        self.assertEqual(back["ronly.txt"]["status"], "right_only")                 # one undo puts it all back
        self.assertEqual(back["new_left.txt"]["status"], "diff")
        self.assertNotIn("lonly", {k for k, v in back.items() if v["status"] == "same"})

    def test_dif14_patch(self):
        write(self.L, "a.c", "one\ntwo\nthree\n"); write(self.R, "a.c", "one\n2\nthree\nfour")
        write(self.L, "gone.txt", "bye\n"); write(self.R, "added.txt", "hi\n")
        write(self.L, "bin.dat", b"\x00\x01"); write(self.R, "bin.dat", b"\x00\x02")
        write(self.L, "same.txt", "s\n"); write(self.R, "same.txt", "s\n")
        p = patch.file_patch(os.path.join(self.L, "a.c"), os.path.join(self.R, "a.c"), "a.c", "a.c")
        self.assertTrue(p.startswith("--- a/a.c\n+++ b/a.c\n"))
        self.assertIn("-two\n+2\n", p)
        self.assertIn("+four\n\\ No newline at end of file\n", p)
        self.assertEqual(patch.file_patch(os.path.join(self.L, "same.txt"), os.path.join(self.R, "same.txt")), "")
        res = F.compare(self.L, self.R)
        fp = patch.folder_patch(res)
        self.assertEqual((fp["files"], fp["binary"]), (4, 1))
        self.assertIn("--- a/gone.txt\n+++ /dev/null", fp["text"])
        self.assertIn("--- /dev/null\n+++ b/added.txt", fp["text"])
        self.assertIn("Binary files a/bin.dat and b/bin.dat differ", fp["text"])
        self.assertNotIn("same.txt", fp["text"])
        git = shutil.which("git") or shutil.which("patch")
        if git:                                                                     # the patch applies
            work = os.path.join(self.tmp, "apply")
            shutil.copytree(self.L, work)
            text = "".join(x for x in fp["text"].splitlines(True) if not x.startswith("Binary files"))
            cmd = ["git", "apply", "-"] if git.endswith("git") or git.endswith("git.exe") else ["patch", "-p1", "-s"]
            subprocess.run(cmd, input=text.encode(), cwd=work, check=True, capture_output=True)
            self.assertEqual(open(os.path.join(work, "a.c"), "rb").read(), open(os.path.join(self.R, "a.c"), "rb").read())
            self.assertFalse(os.path.exists(os.path.join(work, "gone.txt")))
            self.assertTrue(os.path.exists(os.path.join(work, "added.txt")))

    def test_dif15_bytes(self):
        a = bytes(range(256)) * 4096                                                # 1 MB
        b = bytearray(a); b[10] = 0; b[11] = 0; b[700000] ^= 0xFF
        write(self.L, "x.bin", a); write(self.R, "x.bin", bytes(b) + b"\xAA\xBB\xCC")
        lp, rp = os.path.join(self.L, "x.bin"), os.path.join(self.R, "x.bin")
        self.assertEqual(hexdiff.next_diff(lp, rp, 0), {"at": 10, "end": 12, "lsize": len(a), "rsize": len(a) + 3})
        self.assertEqual(hexdiff.next_diff(lp, rp, 12)["at"], 700000)
        self.assertEqual(hexdiff.next_diff(lp, rp, 700001)["at"], len(a))          # past the shorter file's end
        self.assertIsNone(hexdiff.next_diff(lp, rp, len(a) + 3)["at"])
        self.assertEqual(hexdiff.next_diff(lp, rp, len(a) + 2, -1)["at"], len(a))
        self.assertEqual(hexdiff.next_diff(lp, rp, len(a), -1)["at"], 700000)
        self.assertEqual(hexdiff.next_diff(lp, rp, 700000, -1)["at"], 10)           # the start of that run
        self.assertIsNone(hexdiff.next_diff(lp, rp, 10, -1)["at"])
        s = hexdiff.summary(lp, rp)
        self.assertEqual((s["first"], s["differing_bytes"]), (10, 6))
        c = hexdiff.chunk(lp, rp, 8, 4)
        self.assertEqual((c["l"], c["r"]), ("08090a0b", "08090000"))
        self.assertLessEqual(len(hexdiff.chunk(lp, rp, 0, 10 ** 9)["l"]) // 2, hexdiff.MAX_CHUNK)
        zipped(os.path.join(self.L, "z.zip"), {"f.bin": a[:100]})
        zipped(os.path.join(self.R, "z.zip"), {"f.bin": bytes(b[:100])})
        self.assertEqual(hexdiff.next_diff(os.path.join(self.L, "z.zip") + "!/f.bin", os.path.join(self.R, "z.zip") + "!/f.bin", 0)["at"], 10)

    def test_tbl01_tables(self):
        write(self.L, "t.csv", "id;name;val\n1;alpha;10\n2;beta;20\n3;gamma;30\n")
        write(self.R, "t.csv", "id;name;val;note\n2;beta;20.0;\n1;Alpha;11;x\n4;delta;40;\n")
        lp, rp = os.path.join(self.L, "t.csv"), os.path.join(self.R, "t.csv")
        r = tablediff.compare_files(lp, rp, ["id"])
        self.assertEqual(r["left"]["delimiter"], ";")
        self.assertEqual([c[0] for c in r["columns"]], ["id", "name", "val", "note"])
        st = {(x["l"], x["r"]): (x["st"], [r["columns"][k][0] for k in x["d"]]) for x in r["rows"]}
        self.assertEqual(st[(0, 1)], ("diff", ["name", "val", "note"]))
        self.assertEqual(st[(1, 0)], ("same", []))                                  # 20 = 20.0 by value
        self.assertEqual(st[(2, None)], ("left_only", []))
        self.assertEqual(st[(None, 2)], ("right_only", []))
        r2 = tablediff.compare_files(lp, rp, ["id"], {"ignore_case": True, "numbers": False})
        st2 = {(x["l"], x["r"]): [r2["columns"][k][0] for k in x["d"]] for x in r2["rows"]}
        self.assertEqual(st2[(0, 1)], ["val", "note"])
        self.assertEqual(st2[(1, 0)], ["val"])
        with self.assertRaises(tablediff.TableError):
            tablediff.compare_files(lp, rp, ["note"])
        o = tablediff.compare_files(lp, rp)                                         # by order: like rows pair
        self.assertEqual(o["counts"]["left_only"] + o["counts"]["right_only"] + o["counts"]["diff"] + o["counts"]["same"], len(o["rows"]))
        self.assertIn("status,left row,right row", tablediff.to_csv(r))
        xlsx(os.path.join(self.L, "b.xlsx"), [["Name", "Value"], ["speed", 10], ["limit", 2.5]])
        xlsx(os.path.join(self.R, "b.xlsx"), [["Name", "Value"], ["speed", 12], ["limit", 2.5], ["new", True]])
        x = tablediff.compare_files(os.path.join(self.L, "b.xlsx"), os.path.join(self.R, "b.xlsx"))
        self.assertEqual(x["left"]["sheets"], ["Other", "Data"])
        self.assertEqual(x["left"]["sheet"], "Other")                               # the first sheet by default
        x = tablediff.compare_files(os.path.join(self.L, "b.xlsx"), os.path.join(self.R, "b.xlsx"), ["Name"], lsheet="Data")
        self.assertEqual(x["right"]["sheet"], "Data")                               # the sheet of the same name
        self.assertEqual(x["left"]["rows"], [["speed", "10"], ["limit", "2.5"]])
        self.assertEqual([(y["st"], y["d"]) for y in x["rows"]], [("diff", [1]), ("same", []), ("right_only", [])])
        self.assertEqual(tablediff.read(os.path.join(self.L, "b.xlsx"), "Data", header=False)["header"], ["A", "B"])

    def test_tbl03_the_first_column_is_the_anchor(self):
        auto = {"auto_key": True}

        def go(left, right, **o):
            write(self.L, "k.csv", left)
            write(self.R, "k.csv", right)
            r = tablediff.compare_files(os.path.join(self.L, "k.csv"), os.path.join(self.R, "k.csv"), None, dict(auto, **o))
            return r, [(x["st"], x["l"], x["r"], x["d"]) for x in r["rows"]]
        # moved, changed almost whole, added, removed: each row meets the row of its key
        r, rows = go("id,a,b\nR1,1,1\nR2,2,2\nR3,3,3\nR4,4,4\n", "id,a,b\nR3,3,3\nR9,9,9\nR1,7,8\nR2,2,2\n")
        self.assertEqual((r["keys"], r["auto"]["used"], r["reordered"]), (["id"], True, True))
        self.assertEqual(rows, [("diff", 0, 2, [1, 2]), ("same", 1, 3, []), ("same", 2, 0, []), ("right_only", None, 1, []),
                                ("left_only", 3, None, [])])
        # a key that repeats: the equal row first, then the most alike
        r, rows = go("id,a,b\nX,1,1\nX,2,2\nY,5,5\nZ,6,6\n", "id,a,b\nX,2,2\nX,1,9\nY,5,5\nZ,6,6\n")
        self.assertEqual(rows[:2], [("diff", 0, 1, [2]), ("same", 1, 0, [])])
        # an empty key cell belongs to the key above (merged cells)
        r, rows = go("id,a\nA,1\n,2\nB,1\n,2\n", "id,a\nB,1\n,2\nA,1\n,3\n")
        self.assertEqual(rows, [("same", 0, 2, []), ("diff", 1, 3, [1]), ("same", 2, 0, []), ("same", 3, 1, [])])
        # a first column that cannot name the rows: by order, with the reason
        for left, right, why in (
                ("n,a\n1,x\n2,y\n3,z\n", "n,a\n1,w\n2,x\n3,y\n4,z\n", "it only numbers the rows"),
                ("t,a\nok,1\nok,2\nok,3\n", "t,a\nok,1\nok,2\nok,4\n", "its values repeat too often"),
                ("t,a\n,1\n,2\nq,3\n", "t,a\n,1\n,2\nq,4\n", "most of its cells are empty"),
                ("t,a\nq,1\nw,2\n", "t,a\ne,1\nr,2\n", "the two sides share too few of its values"),
                ("t,a\nq,1\n", "u,a\nq,1\n", "the first column is not on both sides")):
            r, rows = go(left, right)
            self.assertEqual((r["keys"], r["auto"]["used"], r["auto"]["why"]), ([], False, why))
        r, rows = go("n,a\n1,x\n2,y\n3,z\n", "n,a\n1,w\n2,x\n3,y\n4,z\n")
        self.assertEqual(r["counts"]["right_only"], 1)
        # a chosen key wins over the first column
        r = tablediff.compare_files(os.path.join(self.L, "k.csv"), os.path.join(self.R, "k.csv"), ["a"], auto)
        self.assertEqual((r["keys"], r["auto"], r["counts"]["same"]), (["a"], None, 0))
        js = open(os.path.join(server.web_dir(), "tableview.js"), encoding="utf-8").read()
        self.assertIn("auto_key: o.key === AUTO", js)

    def test_ui20_server_ends_soon_after_the_window_closes(self):
        from twinspect import server
        app = server.App("", "")
        self.assertFalse(app.should_stop(1000.0))                       # never pinged: nothing to watch yet
        app.pages, app.last_ping = {"a": 1000.0}, 1000.0
        self.assertFalse(app.should_stop(1050.0))                       # open, pinging
        app.r_bye({"page": "a"}); app.bye_at = 1001.0
        self.assertFalse(app.should_stop(1002.0))                       # within the 3 s grace
        self.assertTrue(app.should_stop(1004.5))                        # closed: ends within seconds
        app.r_ping({"page": "b"}); app.last_ping = app.pages["b"] = 1003.0
        self.assertFalse(app.should_stop(1004.5))                       # a reload pinged again: keep running
        app2 = server.App("", ""); app2.pages = {"x": 1000.0, "y": 1000.0}; app2.last_ping = 1000.0
        app2.r_bye({"page": "x"}); app2.bye_at = 1001.0
        self.assertFalse(app2.should_stop(1010.0))                      # another window still open
        self.assertTrue(app2.should_stop(1091.0))                       # ... until it is silent 90 s
        js = open(os.path.join(server.web_dir(), "app.js"), encoding="utf-8").read()
        self.assertIn('window.addEventListener("pagehide"', js); self.assertIn('navigator.sendBeacon("/api/bye"', js)

    def test_ui19_about_lists_every_feature_group(self):
        from twinspect import server as _srv; web = _srv.web_dir()
        js = open(os.path.join(web, "about.js"), encoding="utf-8").read()
        req = open(os.path.join(web, "..", "..", "doc", "REQUIREMENTS.md"), encoding="utf-8").read()
        for sec in re.findall(r"^## (.+)$", req, re.M):
            if sec.strip() in ("Requirements", "How to read"):
                continue
            self.assertIn(f'["{sec.strip()}", [', js, sec)                   # one group per requirement section
        self.assertIn("aboutHtml(S.info.version, S.info.home)", open(os.path.join(web, "app.js"), encoding="utf-8").read())
        self.assertIn('<script src="about.js"></script>', open(os.path.join(web, "index.html"), encoding="utf-8").read())

    def test_tbl01_two_panes_side_by_side(self):
        from twinspect import server as _srv; web = _srv.web_dir()
        js = open(os.path.join(web, "tableview.js"), encoding="utf-8").read()
        css = open(os.path.join(web, "app.css"), encoding="utf-8").read()
        self.assertIn('id="tv-hl"', js); self.assertIn('id="tv-hr"', js)                 # a scroll bar under each pane
        self.assertIn('grid.style.setProperty("--hx"', js)                               # both panes move together
        self.assertIn(".tv-row .half { display: flex; flex: 1 1 0; min-width: 0; overflow: hidden; }", css)   # half each
        self.assertIn("overflow-y: auto; overflow-x: hidden;", css)                     # the grid never scrolls one wide strip

    def test_tbl02_workbook_sheets_as_tabs(self):
        def book(path, sheets):
            files, ws, rels = {}, "", ""
            for i, (name, rows) in enumerate(sheets.items(), 1):
                body = "".join(f'<row r="{ri}">' + "".join(f'<c r="{chr(65 + ci)}{ri}" t="inlineStr"><is><t>{v}</t></is></c>'
                                                         for ci, v in enumerate(row)) + "</row>" for ri, row in enumerate(rows, 1))
                files[f"xl/worksheets/s{i}.xml"] = ('<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
                                                   f"<sheetData>{body}</sheetData></worksheet>")
                ws += f'<sheet name="{name}" sheetId="{i}" r:id="r{i}"/>'
                rels += f'<Relationship Id="r{i}" Target="worksheets/s{i}.xml" Type="x"/>'
            files["xl/workbook.xml"] = ('<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://'
                                        f'schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>{ws}</sheets></workbook>')
            files["xl/_rels/workbook.xml.rels"] = ('<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                                                  f"{rels}</Relationships>")
            zipped(path, files)
        lp, rp = os.path.join(self.L, "w.xlsx"), os.path.join(self.R, "w.xlsx")
        book(lp, {"Main": [["k", "v"], ["a", "1"], ["b", "2"]], "Same": [["x"], ["1"]], "Old": [["x"], ["1"], ["2"]]})
        book(rp, {"Same": [["x"], ["1"]], "Main": [["k", "v"], ["a", "1"], ["b", "3"]], "New": [["y"], ["9"]]})
        self.assertEqual(tablediff.sheet_names(rp), ["Same", "Main", "New"])
        w = {s["name"]: s for s in tablediff.workbook(lp, rp)["sheets"]}
        self.assertEqual(list(w), ["Main", "Same", "Old", "New"])                   # left order, then the right's new ones
        self.assertEqual([w[n]["status"] for n in w], ["diff", "same", "left_only", "right_only"])
        self.assertEqual(w["Main"]["counts"]["diff"], 1)
        self.assertEqual(w["Old"]["counts"]["left_only"], 2)
        self.assertEqual(w["New"]["counts"]["right_only"], 1)
        x = tablediff.compare_files(lp, rp, None, None, "Old", "Old")                 # a sheet the right lacks: empty, not its first
        self.assertTrue(x["right"]["exists"])
        self.assertEqual((x["right"]["rows"], x["counts"]["left_only"]), ([], 2))
        app = open(os.path.join(server.web_dir(), "app.js"), encoding="utf-8").read()
        self.assertIn('api("workbook"', app)
        self.assertIn('e.key === "PageDown"', app)

    def test_ui18_compare_all_and_select_hides_same(self):
        from twinspect import server as _srv; web = _srv.web_dir()
        fj = open(os.path.join(web, "folders.js"), encoding="utf-8").read()
        aj = open(os.path.join(web, "app.js"), encoding="utf-8").read()
        self.assertIn("label: `Compare all (${F.sel.size} selected)`, run: compareSelected", fj)
        self.assertIn("Folders.compareSelected()", aj)
        body = fj.split("function selectDiffs(pred, flt) {", 1)[1].split("\n  }", 1)[0]
        self.assertIn("setFilter(flt)", body)
        for lab, flt in (("Select the differences", "diffs_no_orphans"), ("Select the orphans (one side only)", "orphans"),
                         ("Select left only", "left_only"), ("Select right only", "right_only"),
                         ("Select newer on the left", "left_newer"), ("Select newer on the right", "right_newer")):
            line = fj.split(f'label: "{lab}", run: () => selectDiffs(', 1)[1].split("\n", 1)[0]
            self.assertTrue(line.endswith(f', "{flt}") }},'), (lab, line))    # the view shows exactly what is selected
        self.assertNotIn("Folders.selectWhere((n) => n.status", aj)          # Edit menu hides the same too

    def test_ui17_editor_command(self):
        p = os.path.join(self.tmp, "a b.c")
        self.assertIsNone(server.editor_cmd("", p, 3))
        self.assertEqual(server.editor_cmd("code", p, 12), ["code", "-g", f"{p}:12"])
        self.assertEqual(server.editor_cmd(r"C:\Program Files\Notepad++\notepad++.exe", p, 7)[1:], ["-n7", p])
        self.assertEqual(server.editor_cmd("subl", p, 4), ["subl", f"{p}:4"])
        self.assertEqual(server.editor_cmd("nvim", p, 9), ["nvim", "+9", p])
        self.assertEqual(server.editor_cmd("code", p, None), ["code", p])
        self.assertEqual(server.editor_cmd("myedit --line {line} {path}", "/x/y.c", 5), ["myedit", "--line", "5", "/x/y.c"])
        self.assertEqual(server.editor_cmd("other", p, 5), ["other", p])
        app = server.App(self.L, self.R, home=os.path.join(self.tmp, "home"))
        zipped(os.path.join(self.L, "z.zip"), {"d/f.txt": "inside"})
        out = app._real(os.path.join(self.L, "z.zip") + "!/d/f.txt")                 # copied out to open it
        self.assertEqual(open(out).read(), "inside")
        self.assertFalse(os.access(out, os.W_OK) and os.name != "nt" and os.geteuid() != 0)
        with self.assertRaises(FileNotFoundError):
            app.api("reveal", {"path": os.path.join(self.L, "missing.txt")})


class RecentFiles(TmpCase):
    """UI-24: Excel and other file compares stand in Recent beside the folders."""

    def app(self):
        return server.App(home=os.path.join(self.tmp, "home"))

    def test_ui24_files_are_remembered_by_kind(self):
        app = self.app()
        self.assertEqual(app.r_remember({"left": "/x/a.XLSX", "right": "/y/b.xlsm"})["kind"], "table")
        self.assertEqual(app.r_remember({"left": "/x/a.csv", "right": "/y/b.c"})["kind"], "file")
        app.r_remember({"left": "/x/a.XLSX", "right": "/y/b.xlsm"})                       # again: once, on top
        self.assertEqual([(r["left"], r["kind"]) for r in app.r_sessions({})["recent"]],
                         [("/x/a.XLSX", "table"), ("/x/a.csv", "file")])

    def test_ui24_many_files_do_not_push_the_folders_out(self):
        app = self.app()
        app.sessions._store({"saved": [], "recent": [{"left": "/old/l", "right": "/old/r", "time": ""}]})   # an older version's entry
        for i in range(40):
            app.r_remember({"left": f"/x/{i}.xlsx", "right": "/y/b.xlsx"})
        rec = app.r_sessions({})["recent"]
        self.assertEqual([r["left"] for r in rec if r["kind"] == "folder"], ["/old/l"])
        self.assertEqual(len([r for r in rec if r["kind"] == "table"]), 15)

    def test_ui24_the_excel_dialog_is_known(self):
        self.assertIn("*.xlsx", server._DIALOG["table"])
        compile(server._DIALOG["table"], "dialog", "exec")
