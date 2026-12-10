"""Comparison rules: how two files are judged equal, and which names are left out of a folder compare.

method
  quick    size and modified time only (fast; no file is read)
  content  byte by byte; text files that differ only by what the text rules ignore are "minor"
Text rules (content method, text files only)
  ignore_eol           CRLF / LF / CR differences (default on)
  ignore_trailing      spaces at line ends
  ignore_space_change  runs of spaces count as one
  ignore_all_space     every space and tab
  ignore_case
  ignore_blank_lines
minor_is_same  a minor difference counts as identical in filters and counts (default on)
"""
from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import asdict, dataclass, field

DEFAULT_EXCLUDES = [".git", ".svn", ".hg", "__pycache__", "*.pyc", "*.pyo", ".venv", "node_modules",
                    ".DS_Store", "Thumbs.db", "desktop.ini", ".twinspect"]

CASE_INSENSITIVE = os.name == "nt"
_WS = re.compile(r"[ \t]+")
_ALLWS = re.compile(r"[ \t]")


@dataclass
class Rules:
    method: str = "content"
    ignore_eol: bool = True
    ignore_trailing: bool = False
    ignore_space_change: bool = False
    ignore_all_space: bool = False
    ignore_case: bool = False
    ignore_blank_lines: bool = False
    minor_is_same: bool = True
    time_tolerance: float = 2.0
    excludes: list = field(default_factory=lambda: list(DEFAULT_EXCLUDES))
    includes: list = field(default_factory=list)
    case_insensitive_names: bool = CASE_INSENSITIVE

    @classmethod
    def from_dict(cls, d: dict | None) -> "Rules":
        r = cls()
        for k, v in (d or {}).items():
            if not hasattr(r, k):
                continue
            if k in ("excludes", "includes"):
                if isinstance(v, str):
                    v = [x.strip() for x in re.split(r"[;\n,]", v) if x.strip()]
                v = [str(x) for x in (v or [])]
            elif k == "time_tolerance":
                try:
                    v = max(0.0, float(v))
                except (TypeError, ValueError):
                    continue
            elif k == "method":
                v = v if v in ("quick", "content") else "content"
            else:
                v = bool(v)
            setattr(r, k, v)
        return r

    def to_dict(self) -> dict:
        return asdict(self)

    # -------------------------------------------------------------------------------------- text rules
    def text_rules_on(self) -> bool:
        return any((self.ignore_eol, self.ignore_trailing, self.ignore_space_change, self.ignore_all_space,
                    self.ignore_case, self.ignore_blank_lines))

    def norm(self, line: str) -> str:
        """A line as the text rules see it (the line has no line ending)."""
        s = line
        if self.ignore_all_space:
            s = _ALLWS.sub("", s)
        else:
            if self.ignore_space_change:
                s = _WS.sub(" ", s).strip(" ")
            if self.ignore_trailing:
                s = s.rstrip(" \t")
        if self.ignore_case:
            s = s.lower()
        return s

    def norm_lines(self, lines: list) -> list:
        out = [self.norm(x) for x in lines]
        if self.ignore_blank_lines:
            out = [x for x in out if x.strip()]
        return out

    # ------------------------------------------------------------------------------------- name filters
    def excluded(self, name: str, rel: str, is_dir: bool) -> bool:
        rel = rel.replace("\\", "/")
        for pat in self.excludes:
            p = pat.rstrip("/")
            if pat.endswith("/") and not is_dir:
                continue
            if fnmatch.fnmatch(name, p) or ("/" in p and fnmatch.fnmatch(rel, p)):
                return True
        if self.includes and not is_dir:
            return not any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) for p in self.includes)
        return False

    def key(self, name: str) -> str:
        return name.lower() if self.case_insensitive_names else name
