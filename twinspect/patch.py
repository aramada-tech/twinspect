"""Unified diffs ("patches") of a file pair or of a whole folder compare (DIF-14).

The patch holds the files as they are (no rule applied), so it applies with ``git apply`` or ``patch -p1``.
"""
from __future__ import annotations

import difflib
import os

from . import archive, textio
from . import folders as F
from .rules import Rules


def _lines(path: str):
    """The text lines with their endings kept, or None for a binary file; [] when the file is not there."""
    if not path or not archive.is_file(path):
        return []
    t = textio.read_text(path)
    if t["binary"]:
        return None
    eol = "\n"
    out = [x + eol for x in t["lines"]]
    if out and not t["final_newline"]:
        out[-1] = out[-1][:-1]
    return out


def file_patch(lpath: str, rpath: str, lname: str | None = None, rname: str | None = None, context: int = 3) -> str:
    a, b = _lines(lpath), _lines(rpath)
    la = "a/" + (lname or os.path.basename(lpath or rpath)).replace("\\", "/") if lpath and archive.is_file(lpath) else "/dev/null"
    lb = "b/" + (rname or os.path.basename(rpath or lpath)).replace("\\", "/") if rpath and archive.is_file(rpath) else "/dev/null"
    if a is None or b is None:
        return f"Binary files {la} and {lb} differ\n"
    out = []
    for ln in difflib.unified_diff(a, b, la, lb, n=max(0, int(context))):
        out.append(ln)
        if not ln.endswith("\n"):
            out.append("\n\\ No newline at end of file\n")
    return "".join(out)


def folder_patch(res: dict, rules: Rules | dict | None = None, context: int = 3) -> dict:
    """{"text", "files", "binary"} - every file that differs, is on one side only or (when minor does not count as
    identical) differs only by the rules, in tree order."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    parts, files, binary = [], 0, 0
    for n in F.flat_list(res["root"], "diffs", rules):
        lrel, rrel = (n.get("l") or {}).get("rel"), (n.get("r") or {}).get("rel")
        lp, rp = _vpath(res["left"], lrel), _vpath(res["right"], rrel)
        p = file_patch(lp, rp, lrel or rrel, rrel or lrel, context)
        if p:
            files += 1
            binary += p.startswith("Binary files")
            parts.append(p)
    return {"text": "".join(parts), "files": files, "binary": binary}


def _vpath(root: str, rel: str | None) -> str:
    if not rel:
        return ""
    sp = archive.split(rel)
    if sp:
        return os.path.join(root, *sp[0].split("/")) + archive.SEP + sp[1]
    return os.path.join(root, *rel.split("/"))
