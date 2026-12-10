"""Folder compare: two folder trees side by side, every entry with a status.

File status
  same        identical (by the rules' method)
  minor       differs only in what the text rules ignore (counts as same when rules.minor_is_same)
  diff        differs
  left_only   only in the left folder ("orphan")
  right_only  only in the right folder
  error       could not be read
A differing file also carries newer = "left" | "right" | None (modified time, with the rules' tolerance).
A folder's status sums its children: left_only / right_only when on one side only, diff when anything below
differs or is on one side only, else same.

structure
  tree   pair by relative path (default): files and the folder structure
  files  only compare files: as tree, but a folder that holds no file on either side is left out, so folders
         count only by the files in them
  flat   ignore folder structure: pair files by name wherever they are
"""
from __future__ import annotations

import os
import stat
import time

from .rules import Rules
from . import textio, xmlcompare

FILTERS = {
    "all": "All",
    "diffs": "Differences",
    "no_orphans": "Both sides only (no orphans)",
    "diffs_no_orphans": "Differences, both sides only",
    "same": "Identical",
    "orphans": "One side only",
    "left_newer": "Left newer",
    "right_newer": "Right newer",
    "left_newer_left_only": "Left newer and left only",
    "right_newer_right_only": "Right newer and right only",
    "left_only": "Left only",
    "right_only": "Right only",
}


def _is_same(st: str, rules: Rules) -> bool:
    return st == "same" or (st == "minor" and rules.minor_is_same)


def file_matches(node: dict, flt: str, rules: Rules) -> bool:
    """Whether a file node shows under a filter (see FILTERS)."""
    st, newer = node["status"], node.get("newer")
    differs = st in ("diff", "error") or (st == "minor" and not rules.minor_is_same)
    if flt in ("", "all"):
        return True
    if flt == "diffs":
        return differs or st in ("left_only", "right_only")
    if flt == "no_orphans":
        return st not in ("left_only", "right_only")
    if flt == "diffs_no_orphans":
        return differs
    if flt == "same":
        return _is_same(st, rules)
    if flt == "orphans":
        return st in ("left_only", "right_only")
    if flt == "left_newer":
        return differs and newer == "left"
    if flt == "right_newer":
        return differs and newer == "right"
    if flt == "left_newer_left_only":
        return (differs and newer == "left") or st == "left_only"
    if flt == "right_newer_right_only":
        return (differs and newer == "right") or st == "right_only"
    if flt == "left_only":
        return st == "left_only"
    if flt == "right_only":
        return st == "right_only"
    raise ValueError(f"Unknown filter '{flt}'. Known: {', '.join(FILTERS)}")


def filter_tree(node: dict, flt: str, rules: Rules, text: str = "") -> dict | None:
    """A copy of the tree with only what the filter (and the name search) shows; folders kept when something
    below them shows, or when the folder itself is on one side only and the filter shows that side."""
    text = (text or "").lower()
    if node["kind"] == "file":
        ok = file_matches(node, flt, rules) and (not text or text in _label(node).lower())
        return dict(node) if ok else None
    kids = [k for k in (filter_tree(c, flt, rules, text) for c in node.get("children", [])) if k]
    one_side = node["status"] in ("left_only", "right_only") and node.get("id") != 0
    if kids or (one_side and not node.get("children") and file_matches(node, flt, rules)
                and (not text or text in _label(node).lower())):
        out = dict(node)
        out["children"] = kids
        return out
    if node.get("id") == 0:
        out = dict(node)
        out["children"] = []
        return out
    return None


def _label(node: dict) -> str:
    return node.get("name") or ""


# --------------------------------------------------------------------------------------------- scanning

def _entry(path: str):
    try:
        st = os.stat(path)
    except OSError:
        return None
    return {"size": st.st_size, "mtime": st.st_mtime, "dir": stat.S_ISDIR(st.st_mode)}


def _list(folder: str, rel: str, rules: Rules, errors: list) -> dict:
    """name key -> (name, rel, info) for one folder level, excluded names left out."""
    out = {}
    try:
        names = os.listdir(folder)
    except OSError as e:
        errors.append(f"{folder}: {e.strerror or e}")
        return out
    for name in sorted(names, key=str.lower):
        full = os.path.join(folder, name)
        info = _entry(full)
        if info is None:
            continue
        r = f"{rel}/{name}" if rel else name
        if rules.excluded(name, r, info["dir"]):
            continue
        out[rules.key(name)] = (name, r, info)
    return out


class Comparer:
    """Compares files; remembers answers while the files stay unchanged (one per Studio process)."""

    def __init__(self):
        self.cache: dict = {}

    def file_status(self, lpath: str, rpath: str, li: dict, ri: dict, rules: Rules) -> tuple[str, str]:
        """(status, note)."""
        if rules.method == "quick":
            if li["size"] == ri["size"] and abs(li["mtime"] - ri["mtime"]) <= rules.time_tolerance:
                return "same", ""
            return "diff", "size or time differs"
        key = (lpath, li["size"], li["mtime"], rpath, ri["size"], ri["mtime"],
               tuple(sorted((k, str(v)) for k, v in rules.to_dict().items() if k not in ("excludes", "includes"))))
        if key in self.cache:
            return self.cache[key]
        ans = self._content(lpath, rpath, li, ri, rules)
        if len(self.cache) > 200000:
            self.cache.clear()
        self.cache[key] = ans
        return ans

    @staticmethod
    def _bytes_equal(a: str, b: str) -> bool:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            while True:
                x, y = fa.read(1 << 20), fb.read(1 << 20)
                if x != y:
                    return False
                if not x:
                    return True

    def _content(self, lpath, rpath, li, ri, rules: Rules) -> tuple[str, str]:
        try:
            if li["size"] == ri["size"] and self._bytes_equal(lpath, rpath):
                return "same", ""
            if rules.xml_smart and xmlcompare.is_xml(lpath) and xmlcompare.is_xml(rpath):
                try:
                    x = xmlcompare.compare_files(lpath, rpath, rules.xml_ignore_attrs)
                except (xmlcompare.XmlError, OSError):
                    x = None                                     # not XML after all: compare as text
                if x is not None:
                    n = len(x["changes"])
                    if not n:
                        return "minor", "same XML content (order or layout differs)"
                    return "diff", f"{n}{'+' if x['truncated'] else ''} XML change{'s' if n != 1 else ''}"
            if not rules.text_rules_on() or max(li["size"], ri["size"]) > textio.TEXT_LIMIT:
                return "diff", ""
            if textio.sniff_binary(lpath) or textio.sniff_binary(rpath):
                return "diff", "binary"
            a, b = textio.read_text(lpath), textio.read_text(rpath)
            if rules.norm_lines(a["lines"], lpath) == rules.norm_lines(b["lines"], rpath):
                why = []
                if a["eol"] != b["eol"] and rules.ignore_eol:
                    why.append(f"line endings {textio.eol_name(a['eol'])} / {textio.eol_name(b['eol'])}")
                if a["encoding"] != b["encoding"]:
                    why.append(f"encoding {a['encoding']} / {b['encoding']}")
                if a["final_newline"] != b["final_newline"]:
                    why.append("final newline")
                plain = Rules.from_dict(dict(rules.to_dict(), ignore_comments=False))
                no_text = Rules.from_dict(dict(rules.to_dict(), ignore_text=[]))
                if rules.ignore_comments and plain.norm_lines(a["lines"]) != plain.norm_lines(b["lines"]):
                    why.append("comments")
                elif rules.ignore_text and no_text.norm_lines(a["lines"], lpath) != no_text.norm_lines(b["lines"], rpath):
                    why.append("ignored text (patterns)")
                elif a["lines"] != b["lines"]:
                    why.append("ignored text differences")
                return "minor", ", ".join(why) or "ignored differences"
            return "diff", ""
        except OSError as e:
            return "error", e.strerror or str(e)


def _side(rel: str, info: dict) -> dict:
    return {"rel": rel, "size": info["size"], "mtime": info["mtime"]}


def compare(left: str, right: str, rules: Rules | dict | None = None, structure: str = "tree",
            comparer: Comparer | None = None) -> dict:
    """The whole compare: {root, counts, errors, took, left, right, structure, rules}."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    comparer = comparer or Comparer()
    left, right = os.path.abspath(left), os.path.abspath(right)
    for side, p in (("Left", left), ("Right", right)):
        if not os.path.isdir(p):
            raise FileNotFoundError(f"{side} folder not found: {p}")
    t0 = time.time()
    errors: list = []
    ids = iter(range(1, 10 ** 9))
    if structure == "flat":
        kids = _flat(left, right, rules, comparer, ids, errors)
    else:
        kids = _tree(left, right, "", rules, comparer, ids, errors)
        if structure == "files":
            kids = _files_only(kids, rules)
    root = {"id": 0, "name": "", "kind": "dir", "l": {"rel": "", "size": 0, "mtime": 0},
            "r": {"rel": "", "size": 0, "mtime": 0}, "children": kids}
    root["status"] = _dir_status(kids, rules)
    root["newer"] = None
    return {"root": root, "counts": counts(root, rules), "errors": errors, "took": round(time.time() - t0, 3),
            "left": left, "right": right, "structure": structure, "rules": rules.to_dict()}


def _file_node(nid, name, lp, rp, lrel, rrel, li, ri, rules, comparer) -> dict:
    n = {"id": nid, "name": name, "kind": "file", "l": _side(lrel, li) if li else None,
         "r": _side(rrel, ri) if ri else None, "newer": None, "note": ""}
    if li and ri:
        n["status"], n["note"] = comparer.file_status(lp, rp, li, ri, rules)
        if n["status"] in ("diff", "minor", "error"):
            d = li["mtime"] - ri["mtime"]
            n["newer"] = "left" if d > rules.time_tolerance else "right" if -d > rules.time_tolerance else None
    else:
        n["status"] = "left_only" if li else "right_only"
    return n


def _one_side_tree(folder: str, rel: str, side: str, rules: Rules, ids, errors) -> list:
    out = []
    for _k, (name, r, info) in _list(folder, rel, rules, errors).items():
        full = os.path.join(folder, name)
        s = _side(r, info)
        n = {"id": next(ids), "name": name, "kind": "dir" if info["dir"] else "file",
             "l": s if side == "left" else None, "r": s if side == "right" else None,
             "status": f"{side}_only", "newer": None, "note": ""}
        if info["dir"]:
            n["children"] = _one_side_tree(full, r, side, rules, ids, errors)
        out.append(n)
    return out


def _tree(left, right, rel, rules, comparer, ids, errors) -> list:
    lf = os.path.join(left, *rel.split("/")) if rel else left
    rf = os.path.join(right, *rel.split("/")) if rel else right
    L = _list(lf, rel, rules, errors)
    R = _list(rf, rel, rules, errors)
    keys = sorted(set(L) | set(R), key=lambda k: (not (L.get(k) or R.get(k))[2]["dir"], k.lower()))
    out = []
    for k in keys:
        lt, rt = L.get(k), R.get(k)
        nid = next(ids)
        if lt and rt and lt[2]["dir"] != rt[2]["dir"]:          # a file on one side, a folder on the other
            for side, t in (("left", lt), ("right", rt)):
                out.extend(_one_side_entry(t, lf if side == "left" else rf, side, rules, ids, errors))
            continue
        t = lt or rt
        name, r, info = t
        if info["dir"]:
            n = {"id": nid, "name": name, "kind": "dir", "newer": None, "note": "",
                 "l": _side(lt[1], lt[2]) if lt else None, "r": _side(rt[1], rt[2]) if rt else None}
            if lt and rt:
                n["children"] = _tree(left, right, r, rules, comparer, ids, errors)
                n["status"] = _dir_status(n["children"], rules)
            else:
                side = "left" if lt else "right"
                n["children"] = _one_side_tree(os.path.join(lf if lt else rf, name), r, side, rules, ids, errors)
                n["status"] = f"{side}_only"
            out.append(n)
        else:
            out.append(_file_node(nid, rt[0] if (rt and not lt) else name,
                                  os.path.join(lf, lt[0]) if lt else "", os.path.join(rf, rt[0]) if rt else "",
                                  lt[1] if lt else "", rt[1] if rt else "", lt[2] if lt else None,
                                  rt[2] if rt else None, rules, comparer))
    return out


def _one_side_entry(t, folder, side, rules, ids, errors) -> list:
    name, r, info = t
    s = _side(r, info)
    n = {"id": next(ids), "name": name, "kind": "dir" if info["dir"] else "file", "status": f"{side}_only",
         "newer": None, "note": "", "l": s if side == "left" else None, "r": s if side == "right" else None}
    if info["dir"]:
        n["children"] = _one_side_tree(os.path.join(folder, name), r, side, rules, ids, errors)
    return [n]


def _all_files(root: str, rules: Rules, errors: list) -> list:
    out, stack = [], [("", root)]
    while stack:
        rel, folder = stack.pop()
        for _k, (name, r, info) in _list(folder, rel, rules, errors).items():
            if info["dir"]:
                stack.append((r, os.path.join(folder, name)))
            else:
                out.append((name, r, info))
    return sorted(out, key=lambda t: t[1].lower())


def _flat(left, right, rules, comparer, ids, errors) -> list:
    """Ignore folder structure: pair files by name; several files of one name pair in path order."""
    groups: dict = {}
    for side, root in (("l", left), ("r", right)):
        for name, r, info in _all_files(root, rules, errors):
            groups.setdefault(rules.key(name), {"l": [], "r": []})[side].append((name, r, info))
    out = []
    for k in sorted(groups, key=str.lower):
        g = groups[k]
        for i in range(max(len(g["l"]), len(g["r"]))):
            lt = g["l"][i] if i < len(g["l"]) else None
            rt = g["r"][i] if i < len(g["r"]) else None
            name = (lt or rt)[0]
            out.append(_file_node(next(ids), name,
                                  os.path.join(left, *lt[1].split("/")) if lt else "",
                                  os.path.join(right, *rt[1].split("/")) if rt else "",
                                  lt[1] if lt else "", rt[1] if rt else "", lt[2] if lt else None,
                                  rt[2] if rt else None, rules, comparer))
    return out


def _files_only(kids: list, rules: Rules) -> list:
    """Only compare files: drop every folder that holds no file below it; a folder on both sides takes its status
    from what is left."""
    out = []
    for n in kids:
        if n["kind"] != "dir":
            out.append(n)
            continue
        n["children"] = _files_only(n.get("children") or [], rules)
        if not n["children"]:
            continue
        if n.get("l") and n.get("r"):
            n["status"] = _dir_status(n["children"], rules)
        out.append(n)
    return out


def _dir_status(kids: list, rules: Rules) -> str:
    st = "same"
    for c in kids:
        s = c["status"]
        if s in ("diff", "error", "left_only", "right_only") or (s == "minor" and not rules.minor_is_same):
            return "diff"
        if s == "minor":
            st = "minor"
    return st


def walk(node: dict):
    yield node
    for c in node.get("children", []) or []:
        yield from walk(c)


def counts(root: dict, rules: Rules) -> dict:
    c = {"files": 0, "left_files": 0, "right_files": 0, "same": 0, "minor": 0, "diff": 0, "left_only": 0,
         "right_only": 0, "error": 0, "left_newer": 0, "right_newer": 0}
    for n in walk(root):
        if n["kind"] != "file":
            continue
        c["files"] += 1
        c["left_files"] += 1 if n.get("l") else 0
        c["right_files"] += 1 if n.get("r") else 0
        c[n["status"]] = c.get(n["status"], 0) + 1
        if n["status"] in ("diff", "minor", "error") and n.get("newer"):
            c[n["newer"] + "_newer"] += 1
    c["identical"] = c["same"] + (c["minor"] if rules.minor_is_same else 0)
    c["different"] = c["diff"] + c["error"] + (0 if rules.minor_is_same else c["minor"])
    return c


def flat_list(root: dict, flt: str = "all", rules: Rules | None = None) -> list:
    """Every file node that shows under the filter, in tree order (for reports and the command line)."""
    rules = rules or Rules()
    return [n for n in walk(root) if n["kind"] == "file" and file_matches(n, flt, rules)]
