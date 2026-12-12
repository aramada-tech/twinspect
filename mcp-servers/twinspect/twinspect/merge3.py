"""Three-way merge of text files (MRG-01): a common ancestor (base) and two versions made from it (left / local,
right / remote). The lines all three share are the anchors; between two anchors each side either kept the base,
changed it, or both changed it. A change made on one side only is taken; the same change on both sides is taken
once; different changes to the same place are a conflict for the person to decide.

    chunks = merge(base, left, right)       # [{"kind", "base", "left", "right"}, ...]
    lines, open_ = result(chunks, choices)  # choices: {index: "left" | "right" | "base" | "left+right" | "right+left" | [lines]}
"""
from __future__ import annotations

import os

from . import textio
from .textdiff import _line_ops

KINDS = ("same", "left", "right", "both", "conflict")
CHOICES = ("left", "right", "base", "left+right", "right+left")


def _matches(base: list, other: list) -> dict:
    """base line index -> the other's line index, for the lines the diff keeps equal."""
    m = {}
    for tag, i1, i2, j1, _j2 in _line_ops(base, other):
        if tag == "equal":
            for x in range(i2 - i1):
                m[i1 + x] = j1 + x
    return m


def _chunk(base, left, right) -> dict:
    if left == right:
        kind = "same" if left == base else "both"
    elif left == base:
        kind = "right"
    elif right == base:
        kind = "left"
    else:
        kind = "conflict"
    return {"kind": kind, "base": base, "left": left, "right": right}


def merge(base: list, left: list, right: list) -> list:
    """The merge as chunks in file order; "same" chunks hold the lines all three share."""
    base, left, right = list(base), list(left), list(right)
    ml, mr = _matches(base, left), _matches(base, right)
    out: list = []
    i = j = k = 0
    while True:
        s = i                                   # the next base line kept by both sides, in order
        while s < len(base) and not (s in ml and s in mr and ml[s] >= j and mr[s] >= k):
            s += 1
        if s >= len(base):
            i2, j2, k2 = len(base), len(left), len(right)
        else:
            i2, j2, k2 = s, ml[s], mr[s]
        if i2 > i or j2 > j or k2 > k:
            c = _chunk(base[i:i2], left[j:j2], right[k:k2])
            if c["kind"] == "conflict":
                out.extend(_split_conflict(c))
            else:
                out.append(c)
        if s >= len(base):
            break
        n = 0
        while i2 + n < len(base) and ml.get(i2 + n) == j2 + n and mr.get(i2 + n) == k2 + n:
            n += 1
        out.append({"kind": "same", "base": base[i2:i2 + n], "left": left[j2:j2 + n], "right": right[k2:k2 + n]})
        i, j, k = i2 + n, j2 + n, k2 + n
    merged: list = []                           # neighbouring chunks of one kind read as one
    for c in out:
        if merged and merged[-1]["kind"] == c["kind"] == "same":
            for s in ("base", "left", "right"):
                merged[-1][s] = merged[-1][s] + c[s]
        else:
            merged.append(c)
    return merged


def _split_conflict(c: dict) -> list:
    """Lines both sides start or end the same way (and the base does not have there) are taken out of a conflict,
    so the person decides only the lines that really differ."""
    left, right = c["left"], c["right"]
    p = 0
    while p < len(left) and p < len(right) and left[p] == right[p]:
        p += 1
    s = 0
    while s < len(left) - p and s < len(right) - p and left[-1 - s] == right[-1 - s]:
        s += 1
    if not p and not s:
        return [c]
    out = []
    if p:
        out.append({"kind": "both", "base": [], "left": left[:p], "right": right[:p]})
    out.append(_chunk(c["base"], left[p:len(left) - s], right[p:len(right) - s]))
    if s:
        out.append({"kind": "both", "base": [], "left": left[len(left) - s:], "right": right[len(right) - s:]})
    return out


def default_choice(c: dict):
    return {"same": "base", "left": "left", "right": "right", "both": "left"}.get(c["kind"])


def chosen(c: dict, choice) -> list | None:
    """The lines a choice gives for a chunk; None = still open (a conflict nobody decided)."""
    if isinstance(choice, list):
        return [str(x) for x in choice]
    choice = choice or default_choice(c)
    if choice is None:
        return None
    if choice == "left+right":
        return c["left"] + c["right"]
    if choice == "right+left":
        return c["right"] + c["left"]
    if choice in ("left", "right", "base"):
        return list(c[choice])
    raise ValueError(f"unknown choice {choice!r} (one of {', '.join(CHOICES)} or a list of lines)")


def result(chunks: list, choices: dict | None = None, names=("LOCAL", "BASE", "REMOTE"), show_base=True) -> tuple:
    """The merged lines and the number of conflicts left open; an open conflict is written with git's markers."""
    choices = {int(k): v for k, v in (choices or {}).items()}
    lines, open_ = [], 0
    for n, c in enumerate(chunks):
        got = chosen(c, choices.get(n))
        if got is None:
            open_ += 1
            lines.append(f"<<<<<<< {names[0]}")
            lines.extend(c["left"])
            if show_base:
                lines.append(f"||||||| {names[1]}")
                lines.extend(c["base"])
            lines.append("=======")
            lines.extend(c["right"])
            lines.append(f">>>>>>> {names[2]}")
        else:
            lines.extend(got)
    return lines, open_


def summary(chunks: list) -> dict:
    return {k: sum(c["kind"] == k for c in chunks) for k in KINDS if k != "same"}


def load(base: str, left: str, right: str) -> dict:
    """Read the three files and merge them. A missing or empty base = both sides added the file. Binary files and
    documents shown as text cannot be merged. The result keeps the left (local) file's encoding and line ending."""
    got = {}
    for side, p in (("base", base), ("left", left), ("right", right)):
        if side == "base" and (not p or not os.path.isfile(p)):
            got[side] = {"lines": [], "exists": False}
            continue
        t = textio.read_text(p)
        if t.get("binary") or t.get("too_big") or t.get("document"):
            why = "a document shown as text" if t.get("document") else "too big" if t.get("too_big") else "binary"
            raise ValueError(f"{os.path.basename(p)} is {why}: only text files can be merged.")
        t["exists"] = True
        got[side] = t
    keep = got["left"]
    chunks = merge(got["base"]["lines"], got["left"]["lines"], got["right"]["lines"])
    return {"chunks": chunks, "summary": summary(chunks), "eol": keep["eol"], "eol_name": textio.eol_name(keep["eol"]),
            "encoding": keep.get("encoding") or "utf-8", "final_newline": keep.get("final_newline", True),
            "base_exists": got["base"]["exists"]}
