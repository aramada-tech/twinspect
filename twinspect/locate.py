"""Find where a folder or file dropped on the window lives.

A web page is told the NAME and the CONTENTS of what is dropped on it, never its path. So the page sends the name
and a fingerprint (the names of the folder's first entries with each file's size, or a file's size and time), and
this module looks for that name in the places a user compares from: around the folders on screen, the recent and
saved comparisons, the home folder and its usual folders. A place counts only when its contents match the
fingerprint - never by name alone. Bounded: a few hundred folders are listed at most.
"""
from __future__ import annotations

import os

MAX_LISTED = 400          # folders listed while looking, at most
NEAR_LEVELS = 2           # how far above a folder on screen to look


def _parents(p: str, levels: int) -> list[str]:
    out, p = [], os.path.abspath(p)
    for _ in range(levels + 1):
        if os.path.isdir(p):
            out.append(p)
        q = os.path.dirname(p)
        if q == p:
            break
        p = q
    return out


def roots(near: list[str], home: str | None = None) -> list[str]:
    """The folders to look in, nearest first, each once."""
    home = home if home is not None else os.path.expanduser("~")
    out = []
    for p in near:
        if p:
            out += _parents(p if os.path.isdir(p) else os.path.dirname(p), NEAR_LEVELS)
    if home and os.path.isdir(home):
        out.append(home)
        out += [os.path.join(home, d) for d in ("Desktop", "Downloads", "Documents", "OneDrive", "source", "repos",
                                                 "projects", "work")]
    if os.name == "nt":
        out += [f"{d}:\\" for d in "CDEFGH" if os.path.isdir(f"{d}:\\")]
    seen, res = set(), []
    for p in out:
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen and os.path.isdir(p):
            seen.add(k)
            res.append(p)
    return res


def matches(path: str, kind: str, fp: dict) -> bool:
    """Does the place at `path` hold what was dropped? Folder: the same entries (names, file sizes) as far as the
    page listed them, and as many in all; file: the same size (and time, when given, within 2 s)."""
    try:
        if kind == "file":
            if not os.path.isfile(path) or os.path.getsize(path) != int(fp.get("size", -1)):
                return False
            t = fp.get("mtime")
            return t is None or abs(os.path.getmtime(path) - float(t) / 1000.0) <= 2.0
        if not os.path.isdir(path):
            return False
        names = {e.name: e for e in os.scandir(path)}
    except (OSError, ValueError, TypeError):
        return False
    kids = fp.get("children") or []
    if fp.get("count") is not None and int(fp["count"]) != len(names):
        return False
    for k in kids:
        e = names.get(k.get("name"))
        if e is None:
            return False
        try:
            if bool(k.get("dir")) != e.is_dir():
                return False
            if not k.get("dir") and k.get("size") is not None and e.stat().st_size != int(k["size"]):
                return False
        except OSError:
            return False
    return True


def locate(name: str, kind: str, fp: dict, near: list[str], home: str | None = None) -> list[str]:
    """Every place named `name` that holds what was dropped: directly in a root, or one folder down."""
    name = os.path.basename(str(name or "").strip().rstrip("/\\"))
    if not name or name in (".", "..") or kind not in ("dir", "file"):
        return []
    found, listed, seen = [], 0, set()

    def consider(p):
        k = os.path.normcase(os.path.abspath(p))
        if k not in seen:
            seen.add(k)
            if matches(p, kind, fp):
                found.append(os.path.abspath(p))

    for r in roots(near, home):
        consider(os.path.join(r, name))
        if listed >= MAX_LISTED:
            continue
        try:
            subs = [e.path for e in os.scandir(r) if e.is_dir() and not e.name.startswith((".", "$"))]
        except OSError:
            continue
        for s in subs[: MAX_LISTED - listed]:
            listed += 1
            consider(os.path.join(s, name))
    return found
