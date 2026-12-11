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
from . import archive, textio

KEEP_OPS = 50


class OpError(Exception):
    pass


def inside(root: str, rel: str) -> str:
    """root/rel, refused when it leaves root or lies inside a zip (zip contents are read only)."""
    if not root:
        raise OpError("No folder given.")
    rel = (rel or "").replace("\\", "/")
    if archive.inside_archive(rel):
        raise OpError(f"{rel} is inside a zip file: what is in a zip is read only here.")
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
    if archive.inside_archive(path):
        raise OpError(f"{path} is inside a zip file: what is in a zip is read only here.")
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


# ------------------------------------------------------------------------------------------ sync (OPS-08)
SYNC_MODES = {
    "mirror_lr": "Make the right like the left (copy the left's differing and left-only items, delete right-only)",
    "mirror_rl": "Make the left like the right (copy the right's differing and right-only items, delete left-only)",
    "update_lr": "Update the right (copy what is newer or only on the left; nothing deleted)",
    "update_rl": "Update the left (copy what is newer or only on the right; nothing deleted)",
    "update_both": "Update both (the newer file wins on each side, one-side items copied across; nothing deleted)",
}


def sync_plan(root: dict, mode: str, rules: Rules | dict | None = None) -> dict:
    """What a sync would do, from a folder compare's tree: {"actions": [...], "skipped": [...]}.

    An action: {"act": "copy", "dir": "lr"|"rl", "l": rel|None, "r": rel|None, "kind", "why"} or
    {"act": "delete", "side": "l"|"r", "rel", "kind", "why"}. A folder on one side only is one action. A zip
    is copied as one file; nothing is ever written inside one."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    if mode not in SYNC_MODES:
        raise OpError(f"Unknown sync mode '{mode}'. Known: {', '.join(SYNC_MODES)}")
    actions, skipped = [], []

    def differs(n):
        st = n["status"]
        return st in ("diff", "error") or (st == "minor" and not rules.minor_is_same)

    def copy(n, d, why):
        actions.append({"act": "copy", "dir": d, "l": (n.get("l") or {}).get("rel"), "r": (n.get("r") or {}).get("rel"),
                        "kind": "file" if n.get("arc") else n["kind"], "why": why})

    def delete(n, side, why):
        actions.append({"act": "delete", "side": side, "rel": n[side]["rel"], "kind": "file" if n.get("arc") else n["kind"],
                        "why": why})

    def visit(n):
        st, arc = n["status"], n.get("arc")
        if st == "left_only":
            if mode in ("mirror_lr", "update_lr", "update_both"):
                copy(n, "lr", "only on the left")
            elif mode == "mirror_rl":
                delete(n, "l", "not on the right")
            return
        if st == "right_only":
            if mode in ("mirror_rl", "update_rl", "update_both"):
                copy(n, "rl", "only on the right")
            elif mode == "mirror_lr":
                delete(n, "r", "not on the left")
            return
        if n["kind"] == "dir" and not arc:
            for c in n.get("children") or []:
                visit(c)
            return
        if arc and st in ("same", "minor"):
            return
        if not (differs(n) or (arc and st != "same")):
            return
        newer = n.get("newer")
        if mode == "mirror_lr" or (mode == "update_lr" and newer == "left"):
            copy(n, "lr", "differs" + (", left newer" if newer == "left" else ""))
        elif mode == "mirror_rl" or (mode == "update_rl" and newer == "right"):
            copy(n, "rl", "differs" + (", right newer" if newer == "right" else ""))
        elif mode == "update_both" and newer in ("left", "right"):
            copy(n, "lr" if newer == "left" else "rl", f"{newer} newer")
        else:
            skipped.append({"l": (n.get("l") or {}).get("rel"), "r": (n.get("r") or {}).get("rel"),
                            "why": "differs, not newer on the side to copy from" if newer else "differs, same time on both sides"})

    for c in root.get("children") or []:
        visit(c)
    return {"mode": mode, "title": SYNC_MODES[mode], "actions": actions, "skipped": skipped}


def sync(left: str, right: str, actions: list, rules: Rules | dict | None = None, journal: Journal | None = None,
         title: str = "Sync") -> dict:
    """Run the actions of a sync plan as one operation (one undo puts everything back)."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    journal = journal or Journal()
    roots = {"l": left, "r": right}
    plan = []
    for a in actions:
        if a.get("act") == "copy":
            sk, dk = ("l", "r") if a.get("dir") == "lr" else ("r", "l")
            srel = a.get(sk)
            if not srel:
                continue
            plan.append(("copy", srel, inside(roots[sk], srel), inside(roots[dk], a.get(dk) or srel)))
        elif a.get("act") == "delete" and a.get("side") in ("l", "r"):
            p = inside(roots[a["side"]], a.get("rel") or "")
            if os.path.realpath(p) == os.path.realpath(roots[a["side"]]):
                raise OpError("The compared folder itself cannot be deleted.")
            plan.append(("delete", a["rel"], p, None))
    op = journal.begin("sync", f"{title}: {len(plan)} action(s)")
    copied = deleted = 0
    missing = []
    try:
        for kind, rel, s, d in plan:
            if kind == "copy":
                if not os.path.exists(s):
                    missing.append(rel)
                    continue
                if os.path.isdir(s):
                    copied += _copy_tree(journal, op, s, d, rel, rules)
                else:
                    _copy_file(journal, op, s, d)
                    copied += 1
            elif os.path.lexists(s):
                journal.stash(op, s, move=True)
                deleted += 1
    finally:
        journal.written(op)
        journal.commit(op)
    return {"op": op["id"], "title": op["title"], "copied": copied, "deleted": deleted, "missing": missing}
