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
  ignore_comments      /* */ and // comments in C-style source files (.c .h .cpp .java .js ...); a line that
                       holds only a comment counts as blank
                       Python and YAML files (.py .pyw .pyi .yaml .yml) keep their indentation under the space
                       rules: it is part of the code there, so a changed indent is always a difference
  ignore_text          regular expressions; the text they match is left out of every line (dates and times,
                       "generated on" headers, version stamps). A pattern that is not valid is skipped.
xml_smart          XML / ARXML files compare by structure: elements matched by SHORT-NAME, name or id, order
                   and layout ignored (default on; see xmlcompare.py)
xml_ignore_attrs   attributes left out of the XML compare (default UUID)
minor_is_same  a minor difference counts as identical in filters and counts (default on)
"""
from __future__ import annotations

import fnmatch
import os
import re
from dataclasses import asdict, dataclass, field

# CMP-03 v2: only the operating system's own files are left out by default - .git, __pycache__, .venv and the
# like are compared (a folder holding one on one side only shows it). OLD_DEFAULT_EXCLUDES is the list before
# 0.1.0.021: a page that saved it unchanged is moved to the new one.
DEFAULT_EXCLUDES = [".DS_Store", "Thumbs.db", "desktop.ini", ".twinspect"]
OLD_DEFAULT_EXCLUDES = [".git", ".svn", ".hg", "__pycache__", "*.pyc", "*.pyo", ".venv", "node_modules",
                        ".DS_Store", "Thumbs.db", "desktop.ini", ".twinspect"]

CASE_INSENSITIVE = os.name == "nt"
_WS = re.compile(r"[ \t]+")
_ALLWS = re.compile(r"[ \t]")

# Files whose comments are /* ... */ and // ... (C and the languages that took its comment syntax).
C_STYLE = {".c", ".h", ".cc", ".cpp", ".cxx", ".c++", ".hh", ".hpp", ".hxx", ".h++", ".inl", ".ipp", ".tpp",
           ".java", ".js", ".mjs", ".cjs", ".jsx", ".ts", ".tsx", ".cs", ".go", ".rs", ".swift", ".kt", ".kts",
           ".scala", ".dart", ".m", ".mm", ".php", ".groovy", ".gradle", ".proto", ".jsonc"}

# Files where the indentation is part of the meaning: the space rules never touch a line's leading whitespace.
INDENT_SIGNIFICANT = {".py", ".pyw", ".pyi", ".yaml", ".yml"}


def keeps_indent(name) -> bool:
    """True when the file name says indentation matters (Python, YAML)."""
    return bool(name) and os.path.splitext(str(name))[1].lower() in INDENT_SIGNIFICANT


def indent_of(line: str) -> str:
    """The leading spaces and tabs of a line ('' for a blank line)."""
    return "" if not line.strip() else line[:len(line) - len(line.lstrip(" \t"))]


def indent_words(ws: str) -> str:
    """An indentation in words: '4 spaces', '1 tab', '1 tab + 2 spaces', 'none'."""
    if not ws:
        return "none"
    t, sp = ws.count("\t"), ws.count(" ")
    part = [f"{t} tab{'s' if t > 1 else ''}"] if t else []
    part += [f"{sp} space{'s' if sp > 1 else ''}"] if sp else []
    return " + ".join(part)


def indent_style(lines: list) -> dict:
    """How a file indents: {kind: spaces | tabs | mixed | none, step: the usual step in spaces, tabs: lines
    indented with a tab, spaces: lines indented with spaces, both: lines whose indent holds both}."""
    tabs = spaces = both = 0
    widths = {}
    prev = 0
    for line in lines:
        c = line[:1]
        if c != " " and c != "\t":                  # most lines: no indent at all, or empty
            if c:
                prev = 0
            continue
        rest = line.lstrip(" \t")
        if not rest.strip():                         # a blank line
            continue
        ws = line[:len(line) - len(rest)]
        has_t, has_s = "\t" in ws, " " in ws
        both += has_t and has_s
        tabs += has_t and not has_s
        spaces += has_s and not has_t
        if has_s and not has_t:
            w = len(ws)
            if w > prev:
                widths[w - prev] = widths.get(w - prev, 0) + 1
            prev = w
    kind = "none" if not (tabs or spaces or both) else "mixed" if both or (tabs and spaces) else "tabs" if tabs else "spaces"
    step = max(widths, key=lambda k: (widths[k], -k)) if widths else 0
    return {"kind": kind, "step": step, "tabs": tabs, "spaces": spaces, "both": both}

# Ready-made patterns for ignore_text (shown in the rules dialog, --ignore-preset on the command line).
TEXT_PRESETS = {
    "dates": (r"\d{4}[-/.]\d{1,2}[-/.]\d{1,2}([ T]\d{1,2}:\d{2}(:\d{2}(\.\d+)?)?)?|\b\d{1,2}[-/.]\d{1,2}[-/.]\d{4}\b",
              "Dates (2026-12-10, 10.12.2026) with an optional time"),
    "times": (r"\b\d{1,2}:\d{2}(:\d{2})?\b", "Times (13:45, 13:45:02)"),
    "generated": (r"(?i)^.*\b(generated|created|exported|written)\b.*\b(on|at|by|with)\b.*$",
                  "Whole lines like \"Generated on ...\", \"Created by ...\""),
    "stamps": (r"\$(Id|Revision|Rev|Date|Author|Header|Source)\b[^$]*\$", "Version-control stamps ($Id ...$, $Date ...$)"),
}


def compile_patterns(patterns) -> tuple[list, list]:
    """The patterns that compile, and the ones that do not (pattern, reason)."""
    good, bad = [], []
    for p in patterns or []:
        try:
            good.append(re.compile(p))
        except re.error as e:
            bad.append((p, str(e)))
    return good, bad


def has_c_comments(name) -> bool:
    """True when the file name says its comments are C-style (/* */ and //)."""
    return bool(name) and os.path.splitext(str(name))[1].lower() in C_STYLE


def strip_c_comments(lines: list) -> tuple[list, set]:
    """The lines with every /* */ and // comment taken out (strings and character literals kept), and the
    numbers of the lines a comment was taken from. A block comment inside a line becomes one space, so
    `a/*x*/b` stays two words; a line that lost a comment loses its trailing spaces too."""
    out, touched = [], set()
    in_block = False
    for i, line in enumerate(lines):
        buf, j, n, quote, cut = [], 0, len(line), "", in_block
        while j < n:
            c = line[j]
            if in_block:
                k = line.find("*/", j)
                if k < 0:
                    j = n
                else:
                    in_block, j = False, k + 2
                    buf.append(" ")
                continue
            if quote:
                buf.append(c)
                if c == "\\" and j + 1 < n:
                    buf.append(line[j + 1])
                    j += 2
                    continue
                if c == quote:
                    quote = ""
                j += 1
                continue
            if c in "\"'":
                quote = c
                buf.append(c)
                j += 1
                continue
            if c == "/" and j + 1 < n and line[j + 1] == "/":
                cut = True
                j = n
                continue
            if c == "/" and j + 1 < n and line[j + 1] == "*":
                cut, in_block = True, True
                j += 2
                continue
            buf.append(c)
            j += 1
        s = "".join(buf)
        if cut:
            touched.add(i)
            s = s.rstrip(" \t")
        out.append(s)
    return out, touched


@dataclass
class Rules:
    method: str = "content"
    ignore_eol: bool = True
    ignore_trailing: bool = False
    ignore_space_change: bool = False
    ignore_all_space: bool = False
    ignore_case: bool = False
    ignore_blank_lines: bool = False
    ignore_comments: bool = False
    ignore_text: list = field(default_factory=list)
    xml_smart: bool = True
    xml_ignore_attrs: list = field(default_factory=lambda: ["UUID"])
    minor_is_same: bool = True
    time_tolerance: float = 2.0
    excludes: list = field(default_factory=lambda: list(DEFAULT_EXCLUDES))
    includes: list = field(default_factory=list)
    open_archives: bool = True
    case_insensitive_names: bool = CASE_INSENSITIVE
    show_left_out: bool = False        # UI-23: left-out names listed (marked left_out), never counted

    @classmethod
    def from_dict(cls, d: dict | None) -> "Rules":
        r = cls()
        for k, v in (d or {}).items():
            if not hasattr(r, k):
                continue
            if k == "ignore_text":                       # patterns hold commas: one per line only
                v = [x for x in (v.split("\n") if isinstance(v, str) else [str(x) for x in (v or [])]) if x.strip()]
                setattr(r, k, v)
                continue
            if k in ("excludes", "includes", "xml_ignore_attrs"):
                if isinstance(v, str):
                    v = [x.strip() for x in re.split(r"[;\n,]", v) if x.strip()]
                v = [str(x) for x in (v or [])]
                if k == "excludes" and v == OLD_DEFAULT_EXCLUDES:
                    v = list(DEFAULT_EXCLUDES)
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
                    self.ignore_case, self.ignore_blank_lines, self.ignore_comments, bool(self._text_rx())))

    def _text_rx(self) -> list:
        key = tuple(self.ignore_text or ())
        if getattr(self, "_rx_key", None) != key:
            object.__setattr__(self, "_rx", compile_patterns(key)[0])
            object.__setattr__(self, "_rx_key", key)
        return self._rx

    def norm(self, line: str, keep_indent: bool = False) -> str:
        """A line as the text rules see it (the line has no line ending). keep_indent: the leading spaces and
        tabs stay exactly as written whatever the space rules say (Python, YAML)."""
        if keep_indent:
            lead = indent_of(line)
            if lead:
                return lead + self.norm(line[len(lead):])
        s = line
        for rx in self._text_rx():
            s = rx.sub("", s)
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

    def code_lines(self, lines: list, name=None) -> tuple[list, set]:
        """The lines with comments taken out when ignore_comments is on and the file is C-style (else as they
        are), and the numbers of the lines that held only a comment (blank once it is taken out)."""
        if not (self.ignore_comments and has_c_comments(name)):
            return list(lines), set()
        out, touched = strip_c_comments(lines)
        return out, {i for i in touched if not out[i].strip()}

    def norm_lines(self, lines: list, name=None) -> list:
        code, only_comment = self.code_lines(lines, name)
        keep = keeps_indent(name) and (self.ignore_all_space or self.ignore_space_change)
        out = [self.norm(x, keep) for i, x in enumerate(code) if i not in only_comment]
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
        if self.includes:                              # the name filter (CMP-14): "-x" / "!x" leaves x out
            pos, neg = self._name_filter()
            for p, dir_only in neg:
                if (is_dir or not dir_only) and (fnmatch.fnmatch(name, p) or ("/" in p and fnmatch.fnmatch(rel, p))):
                    return True
            if pos and not is_dir:
                return not any(fnmatch.fnmatch(name, p) or fnmatch.fnmatch(rel, p) for p in pos)
        return False

    def _name_filter(self):
        """(patterns a file must match one of, [(pattern to leave out, folders only)]) from `includes`."""
        key = tuple(self.includes)
        got = getattr(self, "_nf", None)
        if got is None or got[0] != key:
            pos, neg = [], []
            for x in self.includes:
                x = x.strip()
                if x[:1] in "-!" and len(x) > 1:
                    neg.append((x[1:].rstrip("/"), x.endswith("/")))
                elif x and x not in ("*", "*.*"):
                    pos.append(x)
            got = (key, pos, neg)
            object.__setattr__(self, "_nf", got)
        return got[1], got[2]

    @property
    def name_filtered(self) -> bool:
        """Whether the name filter keeps only some files (then folders left with no file are hidden)."""
        return bool(self.includes and self._name_filter()[0])

    def key(self, name: str) -> str:
        return name.lower() if self.case_insensitive_names else name
