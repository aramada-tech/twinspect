"""Find where a folder or file dropped on the window lives.

A web page is told the NAME and the CONTENTS of what is dropped on it, never its path. So the page sends the name
and a fingerprint (the names of the folder's first entries with each file's size, or a file's size and time), and
this module looks for that name in the places a user compares from: around the folders on screen, the recent and
saved comparisons, the home folder and its usual folders. A place counts only when its contents match the
fingerprint - never by name alone. Bounded: a few hundred folders are listed at most.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import time

MAX_LISTED = 400          # folders listed while looking, at most
NEAR_LEVELS = 2           # how far above a folder on screen to look
DEEP_LISTED = 6000        # folders listed by the deeper look, at most
DEEP_SECONDS = 4.0
DEEP_LEVELS = 4

# The folders open in Windows Explorer and the items selected in them: what is dragged from Explorer is selected
# there, so this is nearly always the exact path. Read through the Shell.Application COM object; nothing is changed.
_EXPLORER_PS = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$o = @()
foreach ($w in (New-Object -ComObject Shell.Application).Windows()) {
  try {
    $d = $w.Document
    $o += [pscustomobject]@{ folder = [string]$d.Folder.Self.Path; selected = @($d.SelectedItems() | ForEach-Object { [string]$_.Path }) }
  } catch {}
}
ConvertTo-Json -InputObject @($o) -Compress -Depth 3
"""


def explorer(run=None) -> dict:
    """{"folders": [...], "selected": [...]} from the open Explorer windows (Windows only; empty elsewhere or on
    any failure). `run` replaces the PowerShell call in tests: run(script) -> its standard output."""
    if run is None:
        if os.name != "nt":
            return {"folders": [], "selected": []}

        def run(script):
            enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
            r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", enc],
                               capture_output=True, timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.stdout.decode("utf-8", "replace")
    try:
        data = json.loads((run(_EXPLORER_PS) or "").strip() or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return {"folders": [], "selected": []}
    if isinstance(data, dict):
        data = [data]
    folders, selected = [], []
    for w in data if isinstance(data, list) else []:
        if not isinstance(w, dict):
            continue
        f = w.get("folder")
        if isinstance(f, str) and f and not f.startswith("::"):
            folders.append(f)
        sel = w.get("selected") or []
        selected += [s for s in (sel if isinstance(sel, list) else [sel]) if isinstance(s, str) and s and not s.startswith("::")]
    return {"folders": folders, "selected": selected}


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


def locate(name: str, kind: str, fp: dict, near: list[str], home: str | None = None, ex: dict | None = None,
           deep: bool = True) -> list[str]:
    """Every place named `name` that holds what was dropped. First the items selected in Windows Explorer (what
    is dragged from there is selected), then the roots and one folder down - the folders open in Explorer first
    - and last, when nothing is found, a deeper look under the same roots, bounded by count and time."""
    name = os.path.basename(str(name or "").strip().rstrip("/\\"))
    if not name or name in (".", "..") or kind not in ("dir", "file"):
        return []
    ex = explorer() if ex is None else ex
    want_dir = kind == "dir"
    picked = [os.path.abspath(p) for p in ex.get("selected") or []
              if os.path.basename(p.rstrip("/\\")).lower() == name.lower() and os.path.isdir(p) == want_dir
              and (os.path.isfile(p) or want_dir)]
    if picked:
        good = [p for p in picked if matches(p, kind, fp)]
        return good or picked                      # selected and named so: the contents may have changed since
    near = list(ex.get("folders") or []) + list(near)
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
    if found or not deep:
        return found
    t0, listed = time.monotonic(), 0
    queue = [(r, 0) for r in roots(near, home)]
    while queue and listed < DEEP_LISTED and time.monotonic() - t0 < DEEP_SECONDS:
        d, lev = queue.pop(0)
        try:
            ents = [e for e in os.scandir(d) if e.is_dir(follow_symlinks=False) and not e.name.startswith((".", "$"))
                    and e.name not in ("node_modules", "Windows", "Program Files", "Program Files (x86)", "AppData")]
        except OSError:
            continue
        listed += 1
        for e in ents:
            if e.name.lower() == name.lower() and want_dir:
                consider(e.path)
            if lev + 1 < DEEP_LEVELS:
                queue.append((e.path, lev + 1))
        if not want_dir:
            consider(os.path.join(d, name))
    return found
