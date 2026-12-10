"""Changing files: copy across, delete, save an edited file - each one undoable.

Before a file is overwritten or deleted, it is moved or copied to <home>/backups/<op id>/; the operation's
manifest lists what was there before and what was created. undo() puts back the last operation that has not been
undone yet (newest first). A file changed again after the operation is not touched by undo; it is reported.

Every path is a root plus a relative path that must stay inside the root.
"""
from __future__ import annotations

import json
import os
import shutil
import time
import uuid

from .rules import Rules
from . import textio

KEEP_OPS = 50


class OpError(Exception):
    pass


def inside(root: str, rel: str) -> str:
    """root/rel, refused when it leaves root."""
    if not root:
        raise OpError("No folder given.")
    rel = (rel or "").replace("\\", "/")
    if rel.startswith("/") or any(p == ".." for p in rel.split("/")) or os.path.isabs(rel) or ":" in rel:
        raise OpError(f"Path leaves the folder: {rel}")
    rel = rel.strip("/")
    base = os.path.realpath(root)
    full = os.path.realpath(os.path.join(base, *rel.split("/"))) if rel else base
    if full != base and not full.startswith(base.rstrip(os.sep) + os.sep):
        raise OpError(f"Path leaves the folder: {rel}")
    return full


def home_dir() -> str:
    h = os.environ.get("TWINSPECT_HOME") or os.path.join(os.path.expanduser("~"), ".twinspect")
    os.makedirs(h, exist_ok=True)
    return h


class Journal:
    """The backups and manifests of the operations (one folder per operation)."""

    def __init__(self, home: str | None = None):
        self.home = home or home_dir()
        self.dir = os.path.join(self.home, "backups")
        os.makedirs(self.dir, exist_ok=True)

    def begin(self, kind: str, title: str) -> dict:
        oid = time.strftime("%Y%m%d_%H%M%S_") + uuid.uuid4().hex[:6]
        os.makedirs(os.path.join(self.dir, oid), exist_ok=True)
        return {"id": oid, "kind": kind, "title": title, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "entries": [], "undone": False}

    def stash(self, op: dict, path: str, move: bool = False) -> None:
        """Keep the current file or folder at path before it is replaced or removed."""
        if not os.path.lexists(path):
            op["entries"].append({"path": path, "existed": False})
            return
        dst = os.path.join(self.dir, op["id"], "files", str(len(op["entries"])))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        is_dir = os.path.isdir(path)
        if move:
            shutil.move(path, dst)
        elif is_dir:
            shutil.copytree(path, dst, symlinks=True)
        else:
            shutil.copy2(path, dst)
        op["entries"].append({"path": path, "existed": True, "backup": dst, "dir": is_dir})

    def created(self, op: dict, path: str) -> None:
        op["entries"].append({"path": path, "existed": False, "created": True,
                              "mtime": os.path.getmtime(path) if os.path.isfile(path) else None,
                              "dir": os.path.isdir(path)})

    def written(self, op: dict) -> None:
        """Note the time each replaced file has after the operation (undo skips a file changed since)."""
        for e in op["entries"]:
            if e.get("existed") and not e.get("dir") and os.path.isfile(e["path"]):
                e["after"] = os.path.getmtime(e["path"])

    def commit(self, op: dict) -> dict:
        with open(os.path.join(self.dir, op["id"], "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(op, f, indent=1)
        self._prune()
        return op

    def _prune(self) -> None:
        ids = sorted(d for d in os.listdir(self.dir) if os.path.isdir(os.path.join(self.dir, d)))
        for d in ids[:-KEEP_OPS]:
            shutil.rmtree(os.path.join(self.dir, d), ignore_errors=True)

    def history(self) -> list:
        out = []
        for d in sorted(os.listdir(self.dir), reverse=True):
            m = os.path.join(self.dir, d, "manifest.json")
            if os.path.isfile(m):
                try:
                    with open(m, encoding="utf-8") as f:
                        op = json.load(f)
                except (OSError, ValueError):
                    continue
                out.append({k: op.get(k) for k in ("id", "kind", "title", "time", "undone")}
                           | {"count": len(op.get("entries", []))})
        return out

    def undo(self, oid: str | None = None) -> dict:
        ops = [h for h in self.history() if not h["undone"]]
        if oid:
            ops = [h for h in ops if h["id"] == oid]
        if not ops:
            raise OpError("Nothing to undo.")
        m = os.path.join(self.dir, ops[0]["id"], "manifest.json")
        with open(m, encoding="utf-8") as f:
            op = json.load(f)
        restored, removed, skipped = [], [], []
        for e in reversed(op["entries"]):
            p = e["path"]
            if e.get("created"):
                if e.get("dir"):
                    try:
                        os.rmdir(p)                      # only when empty again
                        removed.append(p)
                    except OSError:
                        pass
                    continue
                if os.path.isfile(p) and (e.get("mtime") is None or abs(os.path.getmtime(p) - e["mtime"]) < 1e-3):
                    os.remove(p)
                    removed.append(p)
                elif os.path.exists(p):
                    skipped.append(f"{p} (changed since)")
                continue
            if e.get("existed"):
                if op["kind"] == "delete" and os.path.lexists(p):
                    skipped.append(f"{p} (made again since)")
                    continue
                if (not e.get("dir") and "after" in e and os.path.isfile(p)
                        and abs(os.path.getmtime(p) - e["after"]) > 1e-3):
                    skipped.append(f"{p} (changed since)")
                    continue
                if os.path.isdir(p) and e.get("dir"):
                    shutil.rmtree(p)
                elif os.path.isfile(p):
                    os.remove(p)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                if e.get("dir"):
                    shutil.copytree(e["backup"], p, symlinks=True)
                else:
                    shutil.copy2(e["backup"], p)
                restored.append(p)
            elif not e.get("existed") and os.path.isfile(p) and not e.get("created"):
                os.remove(p)
                removed.append(p)
        op["undone"] = True
        with open(m, "w", encoding="utf-8") as f:
            json.dump(op, f, indent=1)
        return {"id": op["id"], "title": op["title"], "restored": restored, "removed": removed, "skipped": skipped}


def _copy_file(journal: Journal, op: dict, src: str, dst: str) -> None:
    existed = os.path.exists(dst)
    if existed:
        if os.path.isdir(dst):
            raise OpError(f"A folder is in the way: {dst}")
        journal.stash(op, dst)
    _make_parents(journal, op, os.path.dirname(dst))
    shutil.copy2(src, dst)
    if not existed:
        journal.created(op, dst)


def _make_parents(journal: Journal, op: dict, folder: str) -> None:
    missing = []
    p = folder
    while p and not os.path.exists(p):
        missing.append(p)
        p = os.path.dirname(p)
    for d in reversed(missing):
        os.mkdir(d)
        journal.created(op, d)


def _copy_tree(journal: Journal, op: dict, src: str, dst: str, rel: str, rules: Rules) -> int:
    n = 0
    if not os.path.isdir(dst):
        _make_parents(journal, op, dst)
    for name in sorted(os.listdir(src)):
        s, d, r = os.path.join(src, name), os.path.join(dst, name), f"{rel}/{name}" if rel else name
        is_dir = os.path.isdir(s)
        if rules.excluded(name, r, is_dir):
            continue
        if is_dir:
            n += _copy_tree(journal, op, s, d, r, rules)
        else:
            _copy_file(journal, op, s, d)
            n += 1
    return n


def copy(left: str, right: str, items: list, direction: str, rules: Rules | dict | None = None,
         journal: Journal | None = None) -> dict:
    """Copy items left -> right (direction "lr") or right -> left ("rl").

    items: [{"l": rel or None, "r": rel or None}] as the compare gave them. An item missing on the source side is
    skipped (nothing to copy). The target path is the item's path on the target side, else its source path."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    journal = journal or Journal()
    if direction not in ("lr", "rl"):
        raise OpError("direction must be lr or rl")
    src_root, dst_root = (left, right) if direction == "lr" else (right, left)
    sk, dk = ("l", "r") if direction == "lr" else ("r", "l")
    arrow = "left to right" if direction == "lr" else "right to left"
    op = journal.begin("copy", f"Copy {len(items)} item(s) {arrow}")
    files, skipped = 0, []
    plan = []
    for it in items:
        srel = it.get(sk)
        if not srel:
            skipped.append(it.get(dk) or "?")
            continue
        drel = it.get(dk) or srel
        plan.append((srel, inside(src_root, srel), inside(dst_root, drel)))
    try:
        for srel, s, d in plan:
            if not os.path.exists(s):
                skipped.append(srel)
                continue
            if os.path.isdir(s):
                files += _copy_tree(journal, op, s, d, srel, rules)
            else:
                _copy_file(journal, op, s, d)
                files += 1
    finally:
        journal.written(op)
        journal.commit(op)
    return {"op": op["id"], "title": op["title"], "files": files, "skipped": skipped}


def delete(root: str, rels: list, side: str = "", journal: Journal | None = None) -> dict:
    """Move items to the backup (undo puts them back)."""
    journal = journal or Journal()
    paths = [inside(root, r) for r in rels if r]
    for p in paths:
        if os.path.realpath(p) == os.path.realpath(root):
            raise OpError("The compared folder itself cannot be deleted.")
    op = journal.begin("delete", f"Delete {len(paths)} item(s){' on the ' + side if side else ''}")
    done = 0
    try:
        for p in paths:
            if os.path.lexists(p):
                journal.stash(op, p, move=True)
                done += 1
    finally:
        journal.commit(op)
    return {"op": op["id"], "title": op["title"], "deleted": done}


def save_text(path: str, lines: list, eol: str, encoding: str, final_newline: bool,
              journal: Journal | None = None, expect_mtime: float | None = None) -> dict:
    """Write an edited text file (its encoding, line ending and final newline kept); the old one is backed up.
    expect_mtime: refuse when the file changed on disk since it was opened."""
    journal = journal or Journal()
    path = os.path.abspath(path)
    if expect_mtime is not None and os.path.isfile(path) and abs(os.path.getmtime(path) - expect_mtime) > 1e-3:
        raise OpError(f"{os.path.basename(path)} changed on disk since it was opened. Reload it first.")
    data = textio.encode_lines(lines, eol, encoding, final_newline)
    op = journal.begin("save", f"Save {os.path.basename(path)}")
    existed = os.path.exists(path)
    try:
        if existed:
            journal.stash(op, path)
        else:
            _make_parents(journal, op, os.path.dirname(path))
        with open(path, "wb") as f:
            f.write(data)
        if not existed:
            journal.created(op, path)
    finally:
        journal.written(op)
        journal.commit(op)
    return {"op": op["id"], "path": path, "mtime": os.path.getmtime(path), "bytes": len(data)}
