"""Tables compared row by row and cell by cell (TBL-01): CSV / TSV / text tables and Excel workbooks (.xlsx,
.xlsm, read with the standard library only).

Rows are paired by key columns when given (the same key = the same row, wherever it is), else by their order
(the line matcher pairs rows that are equal and puts the rest side by side). Columns are paired by header name.
"""
from __future__ import annotations

import csv
import difflib
import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET

from . import archive, textio

TABLE_EXTS = (".csv", ".tsv", ".tab", ".xlsx", ".xlsm")
MAX_ROWS = 300000


class TableError(Exception):
    pass


def is_table(path: str) -> bool:
    return (path or "").lower().endswith(TABLE_EXTS)


def is_excel(path: str) -> bool:
    return (path or "").lower().endswith((".xlsx", ".xlsm"))


# ---------------------------------------------------------------------------------------------- reading
def read(path: str, sheet: str | None = None, delimiter: str | None = None, header: bool = True) -> dict:
    """{"header": [...], "rows": [[...]], "sheets": [...], "sheet", "delimiter", "truncated"}."""
    if not path or not archive.is_file(path):
        return {"header": [], "rows": [], "sheets": [], "sheet": None, "delimiter": None, "truncated": False,
                "exists": False}
    if is_excel(path):
        out = _read_xlsx(archive.read(path), sheet)
    else:
        out = _read_csv(archive.read(path), delimiter, path)
    rows = out.pop("cells")
    out["truncated"] = len(rows) > MAX_ROWS
    rows = rows[:MAX_ROWS + 1]
    width = max((len(r) for r in rows), default=0)
    rows = [r + [""] * (width - len(r)) for r in rows]
    if header and rows:
        head, rows = rows[0], rows[1:]
    else:
        head = [_col_name(i) for i in range(width)]
    out.update({"header": _unique([h.strip() or _col_name(i) for i, h in enumerate(head)]), "rows": rows[:MAX_ROWS],
                "exists": True})
    return out


def _col_name(i: int) -> str:
    s = ""
    i += 1
    while i:
        i, r = divmod(i - 1, 26)
        s = chr(65 + r) + s
    return s


def _unique(names: list) -> list:
    seen, out = {}, []
    for n in names:
        k = n.lower()
        seen[k] = seen.get(k, 0) + 1
        out.append(n if seen[k] == 1 else f"{n} ({seen[k]})")
    return out


def _read_csv(data: bytes, delimiter: str | None, path: str) -> dict:
    text, _enc = textio.decode(data)
    if delimiter in (None, "", "auto"):
        delimiter = "\t" if path.lower().endswith((".tsv", ".tab")) else _sniff(text)
    elif delimiter == "\\t":
        delimiter = "\t"
    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    while rows and not any(c.strip() for c in rows[-1]):
        rows.pop()
    return {"cells": rows, "sheets": [], "sheet": None, "delimiter": delimiter}


def _sniff(text: str) -> str:
    head = "\n".join(text.splitlines()[:50])
    best, score = ",", -1
    for d in (",", ";", "\t", "|"):
        counts = [ln.count(d) for ln in head.splitlines() if ln.strip()]
        if not counts or not counts[0]:
            continue
        same = sum(1 for c in counts if c == counts[0])
        s = same * 1000 + counts[0]
        if s > score:
            best, score = d, s
    return best


_NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
       "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
       "pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
_REF = re.compile(r"([A-Z]+)(\d+)")


def _read_xlsx(data: bytes, sheet: str | None) -> dict:
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise TableError("not a readable Excel workbook") from None
    with z:
        try:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
            rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        except (KeyError, ET.ParseError):
            raise TableError("not a readable Excel workbook") from None
        target = {r.get("Id"): r.get("Target") for r in rels.findall("pr:Relationship", _NS)}
        sheets = []
        for s in wb.findall("m:sheets/m:sheet", _NS):
            t = target.get(s.get("{%s}id" % _NS["r"]), "")
            t = t.lstrip("/")
            sheets.append((s.get("name"), t if t.startswith("xl/") else "xl/" + t))
        if not sheets:
            raise TableError("the workbook has no sheet")
        names = [n for n, _ in sheets]
        if sheet is not None and sheet not in names:          # a sheet this workbook lacks: an empty table (TBL-02)
            return {"cells": [], "sheets": names, "sheet": sheet, "delimiter": None, "missing": True}
        pick = next((x for x in sheets if x[0] == sheet), sheets[0])
        shared = []
        if "xl/sharedStrings.xml" in z.namelist():
            for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", _NS):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % _NS["m"])))
        try:
            root = ET.fromstring(z.read(pick[1]))
        except (KeyError, ET.ParseError):
            raise TableError(f"sheet '{pick[0]}' cannot be read") from None
    rows: list = []
    for row in root.iter("{%s}row" % _NS["m"]):
        rn = int(row.get("r") or len(rows) + 1)
        while len(rows) < rn - 1:
            rows.append([])
        cells: list = []
        for c in row.findall("m:c", _NS):
            m = _REF.match(c.get("r") or "")
            ci = _col_index(m.group(1)) if m else len(cells)
            while len(cells) < ci:
                cells.append("")
            cells.append(_cell(c, shared))
        rows.append(cells)
        if len(rows) > MAX_ROWS + 1:
            break
    while rows and not any(str(x).strip() for x in rows[-1]):
        rows.pop()
    return {"cells": rows, "sheets": names, "sheet": pick[0], "delimiter": None}


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def _cell(c, shared) -> str:
    t = c.get("t")
    if t == "inlineStr":
        return "".join(x.text or "" for x in c.iter("{%s}t" % _NS["m"]))
    v = c.find("m:v", _NS)
    if v is None or v.text is None:
        return ""
    s = v.text
    if t == "s":
        try:
            return shared[int(s)]
        except (ValueError, IndexError):
            return ""
    if t == "b":
        return "TRUE" if s == "1" else "FALSE"
    if t in (None, "n"):
        try:
            f = float(s)
            return str(int(f)) if f.is_integer() and "e" not in s.lower() else repr(f) if len(s) > 17 else s
        except ValueError:
            return s
    return s


# -------------------------------------------------------------------------------------------- comparing
def _norm(v: str, o: dict) -> str:
    v = "" if v is None else str(v)
    if o.get("trim", True):
        v = " ".join(v.split())
    if o.get("ignore_case"):
        v = v.lower()
    if o.get("numbers", True):
        try:
            f = float(v.replace(",", ".")) if re.fullmatch(r"[-+]?\d+([.,]\d+)?([eE][-+]?\d+)?", v) else None
        except ValueError:
            f = None
        if f is not None:
            v = repr(float(f))
    return v


def compare(L: dict, R: dict, keys: list | None = None, opts: dict | None = None) -> dict:
    """{"columns": [[name, li|None, ri|None]], "rows": [{"st", "l", "r", "d": [column numbers that differ]}],
    "counts", "keys"}. st: same, diff, left_only, right_only."""
    o = dict(opts or {})
    lh, rh = L["header"], R["header"]
    rmap = {h.lower(): i for i, h in enumerate(rh)}
    cols, used = [], set()
    for i, h in enumerate(lh):
        j = rmap.get(h.lower())
        cols.append([h, i, j])
        if j is not None:
            used.add(j)
    for j, h in enumerate(rh):
        if j not in used:
            cols.append([h, None, j])
    ign = {c.lower() for c in (o.get("ignore_columns") or [])}
    both = [k for k, c in enumerate(cols) if c[1] is not None and c[2] is not None and c[0].lower() not in ign]

    def cell(row, i):
        return row[i] if i is not None and i < len(row) else ""

    def rowkey(row, side):
        return tuple(_norm(cell(row, cols[k][1 if side == "l" else 2]), o) for k in both)

    def diffs(lr, rr):
        out = []
        for k, (_n, i, j) in enumerate(cols):
            if cols[k][0].lower() in ign:
                continue
            if i is None or j is None:
                if (cell(lr, i) if i is not None else cell(rr, j)).strip():
                    out.append(k)
            elif _norm(cell(lr, i), o) != _norm(cell(rr, j), o):
                out.append(k)
        return out

    kcols = []
    for kname in keys or []:
        k = next((x for x, c in enumerate(cols) if c[0].lower() == str(kname).lower() and c[1] is not None and c[2] is not None), None)
        if k is None:
            raise TableError(f"key column '{kname}' is not on both sides")
        kcols.append(k)
    rows = []
    if kcols:
        def kv(row, side):
            return tuple(_norm(cell(row, cols[k][1 if side == "l" else 2]), o) for k in kcols)
        rindex: dict = {}
        for j, rr in enumerate(R["rows"]):
            rindex.setdefault(kv(rr, "r"), []).append(j)
        taken = set()
        for i, lr in enumerate(L["rows"]):
            lst = rindex.get(kv(lr, "l"))
            j = None
            while lst:
                j = lst.pop(0)
                if j not in taken:
                    break
                j = None
            if j is None:
                rows.append({"st": "left_only", "l": i, "r": None, "d": []})
            else:
                taken.add(j)
                d = diffs(lr, R["rows"][j])
                rows.append({"st": "diff" if d else "same", "l": i, "r": j, "d": d})
        # right-only rows after the row before them on the right
        pos = {r["r"]: n for n, r in enumerate(rows) if r["r"] is not None}
        extra = [j for j in range(len(R["rows"])) if j not in taken]
        for j in reversed(extra):
            before = max((p for p in range(j) if p in pos), default=None)
            at = pos[before] + 1 if before is not None else 0
            rows.insert(at, {"st": "right_only", "l": None, "r": j, "d": []})
            pos = {r["r"]: n for n, r in enumerate(rows) if r["r"] is not None}
    else:
        a = [rowkey(r, "l") for r in L["rows"]]
        b = [rowkey(r, "r") for r in R["rows"]]
        sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag == "equal":
                for x in range(i2 - i1):
                    d = diffs(L["rows"][i1 + x], R["rows"][j1 + x])
                    rows.append({"st": "diff" if d else "same", "l": i1 + x, "r": j1 + x, "d": d})
                continue
            for li, ri in _pair_block(a, b, i1, i2, j1, j2):
                if li is not None and ri is not None:
                    d = diffs(L["rows"][li], R["rows"][ri])
                    rows.append({"st": "diff" if d else "same", "l": li, "r": ri, "d": d})
                elif li is not None:
                    rows.append({"st": "left_only", "l": li, "r": None, "d": []})
                else:
                    rows.append({"st": "right_only", "l": None, "r": ri, "d": []})
    c = {"same": 0, "diff": 0, "left_only": 0, "right_only": 0}
    for r in rows:
        c[r["st"]] += 1
    c["cells"] = sum(len(r["d"]) for r in rows)
    return {"columns": cols, "rows": rows, "counts": c, "keys": [cols[k][0] for k in kcols]}


def _pair_block(a, b, i1, i2, j1, j2):
    """Rows of a changed block paired by likeness, in order: a row pairs with the next right row that shares at
    least half its cells (the first column counting double); the rest are one-side rows."""
    out, j = [], j1
    big = (i2 - i1) * (j2 - j1) > 40000
    for i in range(i1, i2):
        best, bs = None, 0
        if not big:
            for jj in range(j, j2):
                x, y = a[i], b[jj]
                s = sum(1 for p, q in zip(x, y) if p == q) + (1 if x and y and x[0] == y[0] else 0)
                if s > bs:
                    best, bs = jj, s
        elif j < j2:
            best, bs = j, len(a[i])
        if best is not None and bs * 2 >= max(1, len(a[i])):
            for jj in range(j, best):
                out.append((None, jj))
            out.append((i, best))
            j = best + 1
        else:
            out.append((i, None))
    for jj in range(j, j2):
        out.append((None, jj))
    return out


def compare_files(lpath: str, rpath: str, keys=None, opts=None, lsheet=None, rsheet=None, delimiter=None,
                  header=True) -> dict:
    L = read(lpath, lsheet, delimiter, header)
    R = read(rpath, rsheet, delimiter, header)
    if rsheet is None and L.get("sheet") and L["sheet"] in (R.get("sheets") or []) and R.get("sheet") != L["sheet"]:
        R = read(rpath, L["sheet"], delimiter, header)          # the sheet of the same name
    res = compare(L, R, keys, opts)
    res.update({"left": {k: L[k] for k in ("header", "rows", "sheets", "sheet", "delimiter", "truncated", "exists")},
                "right": {k: R[k] for k in ("header", "rows", "sheets", "sheet", "delimiter", "truncated", "exists")}})
    return res


def sheet_names(path: str) -> list:
    """The sheet names of a workbook in its own order (only xl/workbook.xml is read)."""
    try:
        with zipfile.ZipFile(io.BytesIO(archive.read(path))) as z:
            wb = ET.fromstring(z.read("xl/workbook.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError, OSError):
        raise TableError(f"{os.path.basename(path)}: not a readable Excel workbook") from None
    return [s.get("name") for s in wb.findall("m:sheets/m:sheet", _NS)]


def workbook(lpath: str, rpath: str, opts=None, header=True) -> dict:
    """Two workbooks like two folders (TBL-02): every sheet name of either side, in the left order then the right
    one's new sheets, each with its status (same, diff, left_only, right_only) and its row counts."""
    ln, rn = sheet_names(lpath), sheet_names(rpath)
    out = []
    for name in ln + [n for n in rn if n not in ln]:
        e = {"name": name, "l": name in ln, "r": name in rn}
        if e["l"] and e["r"]:
            c = compare_files(lpath, rpath, None, opts, name, name, None, header)["counts"]
            e["status"] = "same" if not (c["diff"] or c["left_only"] or c["right_only"]) else "diff"
        else:
            side = lpath if e["l"] else rpath
            c = {"same": 0, "diff": 0, "left_only": 0, "right_only": 0, "cells": 0}
            c["left_only" if e["l"] else "right_only"] = len(read(side, name, None, header)["rows"])
            e["status"] = "left_only" if e["l"] else "right_only"
        e["counts"] = c
        out.append(e)
    return {"sheets": out, "left": lpath, "right": rpath}


def to_csv(res: dict) -> str:
    """The compare as one CSV: status, key/row numbers, then left and right value of each column."""
    out = io.StringIO()
    w = csv.writer(out)
    cols = res["columns"]
    w.writerow(["status", "left row", "right row"] + [f"{c[0]} (left)" for c in cols] + [f"{c[0]} (right)" for c in cols])
    Lr, Rr = res["left"]["rows"], res["right"]["rows"]
    for r in res["rows"]:
        lr = Lr[r["l"]] if r["l"] is not None else None
        rr = Rr[r["r"]] if r["r"] is not None else None
        lv = [(lr[c[1]] if lr is not None and c[1] is not None and c[1] < len(lr) else "") for c in cols]
        rv = [(rr[c[2]] if rr is not None and c[2] is not None and c[2] < len(rr) else "") for c in cols]
        w.writerow([r["st"], "" if r["l"] is None else r["l"] + 2, "" if r["r"] is None else r["r"] + 2] + lv + rv)
    return out.getvalue()

