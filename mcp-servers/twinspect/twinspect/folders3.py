"""Three folders against their common ancestor (MRG-04): base, left and right, file by file.

Each file path in any of the three gets, per side, what that side did to it since the base (added, changed,
deleted or nothing) and one status:
    same      nobody changed it
    left      only the left changed it (added, changed or deleted)
    right     only the right changed it
    both      both did the same (the same new content, or both deleted it)
    conflict  both did something different; a text file both changed is tried with the three-way merge (MRG-01):
              "clean": True when it merges without a conflict.
`bring_right(...)` takes the right's changes into the left: the right's one-sided changes copied / deleted, and the
clean conflicts written merged; conflicts that need a person are left alone. Everything goes through the journal,
so History / Undo puts it back.
"""
from __future__ import annotations

import filecmp
import os

from . import merge3, ops, textio
from .rules import Rules

STATUSES = ("same", "left", "right", "both", "conflict")


def _files(root: str, rules: Rules) -> dict:
    out = {}
    if not root or not os.path.isdir(root):
        return out
    for here, dirs, files in os.walk(root):
        rel_here = os.path.relpath(here, root).replace(os.sep, "/")
        rel_here = "" if rel_here == "." else rel_here + "/"
        dirs[:] = sorted(d for d in dirs if not rules.excluded(d, rel_here + d, True))
        for f in files:
            rel = rel_here + f
            if not rules.excluded(f, rel, False):
                out[rel] = os.path.join(here, f)
    return out


def _same(a: str | None, b: str | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    try:
        return os.path.getsize(a) == os.path.getsize(b) and filecmp.cmp(a, b, shallow=False)
    except OSError:
        return False


def _did(base: str | None, side: str | None) -> str:
    if base is None:
        return "added" if side is not None else ""
    if side is None:
        return "deleted"
    return "" if _same(base, side) else "changed"


def compare(base: str, left: str, right: str, rules: Rules | dict | None = None) -> dict:
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    for name, p in (("left", left), ("right", right)):
        if not os.path.isdir(p):
            raise ValueError(f"The {name} folder is not there: {p}")
    B, L, R = _files(base, rules), _files(left, rules), _files(right, rules)
    rows = []
    for rel in sorted(set(B) | set(L) | set(R), key=lambda r: (r.count("/") == 0, r.lower())):
        b, l, r = B.get(rel), L.get(rel), R.get(rel)
        dl, dr = _did(b, l), _did(b, r)
        if not dl and not dr:
            st = "same"
        elif dl and not dr:
            st = "left"
        elif dr and not dl:
            st = "right"
        elif _same(l, r):
            st = "both"
        else:
            st = "conflict"
        row = {"rel": rel, "status": st, "left_did": dl, "right_did": dr, "base": bool(b), "left": bool(l), "right": bool(r)}
        if st == "conflict" and l and r:
            row.update(_try_merge(b, l, r))
        rows.append(row)
    counts = {s: sum(x["status"] == s for x in rows) for s in STATUSES}
    counts["clean"] = sum(bool(x.get("clean")) for x in rows)
    return {"base": base, "left": left, "right": right, "rows": rows, "counts": counts}


def _try_merge(b, l, r) -> dict:
    try:
        if max(os.path.getsize(l), os.path.getsize(r)) > textio.TEXT_LIMIT:
            return {"text": False}
        got = merge3.load(b or "", l, r)
    except (ValueError, OSError):
        return {"text": False}
    _lines, open_ = merge3.result(got["chunks"])
    return {"text": True, "clean": open_ == 0, "conflicts": open_}


def bring_right(base: str, left: str, right: str, rules: Rules | dict | None = None,
                journal: ops.Journal | None = None, merge_clean: bool = True) -> dict:
    """The right's changes into the left (see the module text). Returns what was done and what still needs a person."""
    journal = journal or ops.Journal()
    res = compare(base, left, right, rules)
    copy = [x["rel"] for x in res["rows"] if x["status"] == "right" and x["right_did"] in ("added", "changed")]
    gone = [x["rel"] for x in res["rows"] if x["status"] == "right" and x["right_did"] == "deleted"]
    clean = [x for x in res["rows"] if x["status"] == "conflict" and x.get("clean")] if merge_clean else []
    done = {"copied": 0, "deleted": 0, "merged": 0, "ops": []}
    if copy:
        c = ops.copy(left, right, [{"l": rel, "r": rel} for rel in copy], "rl", rules, journal)
        done["copied"], done["ops"] = c["files"], done["ops"] + [c["op"]]
    if gone:
        d = ops.delete(left, gone, "left", journal)
        done["deleted"], done["ops"] = d["deleted"], done["ops"] + [d["op"]]
    for x in clean:
        rel = x["rel"]
        got = merge3.load(os.path.join(base, rel) if x["base"] else "", ops.inside(left, rel), ops.inside(right, rel))
        lines, open_ = merge3.result(got["chunks"])
        if open_:
            continue
        s = ops.save_text(ops.inside(left, rel), lines, got["eol"], got["encoding"], got["final_newline"], journal)
        done["merged"] += 1
        done["ops"].append(s["op"])
    done["left_for_you"] = [x["rel"] for x in res["rows"] if x["status"] == "conflict" and not (merge_clean and x.get("clean"))]
    return done
