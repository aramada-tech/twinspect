"""Saved sessions (a named pair of folders with its rules and view) and the recent pairs, in <home>/sessions.json."""
from __future__ import annotations

import json
import os
import time

from .ops import home_dir

RECENT = 15


class Sessions:
    def __init__(self, home: str | None = None):
        self.path = os.path.join(home or home_dir(), "sessions.json")

    def _load(self) -> dict:
        try:
            with open(self.path, encoding="utf-8") as f:
                d = json.load(f)
            if isinstance(d, dict):
                d.setdefault("saved", [])
                d.setdefault("recent", [])
                return d
        except (OSError, ValueError):
            pass
        return {"saved": [], "recent": []}

    def _store(self, d: dict) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        os.replace(tmp, self.path)

    def all(self) -> dict:
        return self._load()

    def save(self, name: str, left: str, right: str, rules: dict | None = None, view: dict | None = None) -> dict:
        name = (name or "").strip()
        if not name:
            raise ValueError("A session needs a name.")
        d = self._load()
        s = {"name": name, "left": left, "right": right, "rules": rules or {}, "view": view or {},
             "updated": time.strftime("%Y-%m-%d %H:%M")}
        d["saved"] = [x for x in d["saved"] if x.get("name") != name] + [s]
        d["saved"].sort(key=lambda x: x["name"].lower())
        self._store(d)
        return s

    def delete(self, name: str) -> bool:
        d = self._load()
        n = len(d["saved"])
        d["saved"] = [x for x in d["saved"] if x.get("name") != name]
        self._store(d)
        return len(d["saved"]) < n

    def touch(self, left: str, right: str, kind: str = "folder") -> None:
        """Remember a pair as recent (newest first). Folders, tables (Excel, CSV) and other files each keep their own
        newest RECENT pairs, so many of one kind never push the others out (UI-24)."""
        d = self._load()
        d["recent"] = [{"left": left, "right": right, "kind": kind, "time": time.strftime("%Y-%m-%d %H:%M")}] + [
            x for x in d["recent"] if (x.get("left"), x.get("right")) != (left, right)]
        seen, keep = {}, []
        for x in d["recent"]:
            k = x.setdefault("kind", "folder")                # an entry of an older version: only folders were kept
            seen[k] = seen.get(k, 0) + 1
            if seen[k] <= RECENT:
                keep.append(x)
        d["recent"] = keep
        self._store(d)
