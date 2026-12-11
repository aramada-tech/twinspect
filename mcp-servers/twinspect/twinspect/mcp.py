"""Twinspect as an MCP server (Model Context Protocol, stdio): an AI assistant asks what differs between two
folders or files and gets short answers, instead of reading every file itself (MCP-01..04).

    python -m twinspect mcp

Standard library only. JSON-RPC 2.0, one message per line on stdin / stdout; nothing else is written to stdout.
Every tool only reads - none copies, deletes or saves. Text differences are answered as unified diffs (the format
of `git diff`); folder results, the XML table and text search as short lines, longest lists cut with a note.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

from . import folders as F
from . import grep as G
from . import textdiff, textio, xmlcompare
from .rules import TEXT_PRESETS, Rules
from .version import FULL, PRODUCT

PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_LINES = 400                     # the longest answer, in lines, unless the call asks for fewer

_MARK = {"diff": "≠", "left_only": "<", "right_only": ">", "same": "=", "minor": "≈", "error": "!"}
_RULES_SCHEMA = {
    "type": "object",
    "description": "Comparison rules (all optional): method content|quick, ignore_eol, ignore_trailing, "
                   "ignore_space_change, ignore_all_space, ignore_case, ignore_blank_lines, ignore_comments "
                   "(C-style /* */ and //), ignore_text (list of regular expressions left out of every line), "
                   "ignore_preset (list of: " + ", ".join(sorted(TEXT_PRESETS)) + "), excludes, includes "
                   "(file filter: name patterns, ; splits, -name leaves out), xml_smart, xml_ignore_attrs.",
}
TOOLS = [
    {"name": "compare_folders",
     "description": "Compare two folders: counts, then one line per file that shows under the filter "
                    "(≠ differs, < left only, > right only, = same, ≈ differs only in what the rules ignore), "
                    "with the newer side. Read only.",
     "inputSchema": {"type": "object", "required": ["left", "right"], "properties": {
         "left": {"type": "string"}, "right": {"type": "string"},
         "filter": {"type": "string", "enum": list(F.FILTERS), "default": "diffs"},
         "structure": {"type": "string", "enum": ["tree", "files", "flat"], "default": "tree",
                       "description": "flat = pair files by name wherever they sit"},
         "rules": _RULES_SCHEMA, "limit": {"type": "integer", "default": 200}}}},
    {"name": "diff_files",
     "description": "Compare two text files as a unified diff (the format of git diff), honouring the rules. "
                    "For XML / ARXML by element, use xml_compare. Read only.",
     "inputSchema": {"type": "object", "required": ["left", "right"], "properties": {
         "left": {"type": "string"}, "right": {"type": "string"},
         "context": {"type": "integer", "default": 3}, "rules": _RULES_SCHEMA,
         "limit": {"type": "integer", "default": MAX_LINES}}}},
    {"name": "xml_compare",
     "description": "Compare two XML / ARXML files by structure: elements matched by SHORT-NAME, definition, "
                    "name or id, so order and layout are no change. view=changes: one line per change with its "
                    "path; view=table: both files side by side (= same, ~ inside differs, ! changed, < only left, "
                    "> only right). Read only.",
     "inputSchema": {"type": "object", "required": ["left", "right"], "properties": {
         "left": {"type": "string"}, "right": {"type": "string"},
         "view": {"type": "string", "enum": ["changes", "table"], "default": "changes"},
         "only_diffs": {"type": "boolean", "default": True, "description": "table: only the rows that differ"},
         "width": {"type": "integer", "default": 160}, "rules": _RULES_SCHEMA,
         "limit": {"type": "integer", "default": MAX_LINES}}}},
    {"name": "search_text",
     "description": "Find a text inside every file of two folders: the files that hold it, the number of lines "
                    "on each side and the first such line. Binary files and files over 32 MB are left out. "
                    "Read only.",
     "inputSchema": {"type": "object", "required": ["left", "right", "text"], "properties": {
         "left": {"type": "string"}, "right": {"type": "string"}, "text": {"type": "string"},
         "case": {"type": "boolean", "default": False}, "regex": {"type": "boolean", "default": False},
         "word": {"type": "boolean", "default": False}, "rules": _RULES_SCHEMA,
         "limit": {"type": "integer", "default": 200}}}},
    {"name": "open_in_window",
     "description": "Show two folders or files in the Twinspect window, for a person to review and copy. "
                    "Starts the window; changes nothing.",
     "inputSchema": {"type": "object", "required": ["left", "right"], "properties": {
         "left": {"type": "string"}, "right": {"type": "string"}}}},
]


class ToolError(ValueError):
    pass


def _rules(a: dict) -> Rules:
    d = dict(a.get("rules") or {})
    pats = list(d.pop("ignore_text", None) or [])
    for k in d.pop("ignore_preset", None) or []:
        if k not in TEXT_PRESETS:
            raise ToolError(f"unknown ignore_preset '{k}' - one of {', '.join(sorted(TEXT_PRESETS))}")
        pats.append(TEXT_PRESETS[k][0])
    if pats:
        d["ignore_text"] = pats
    return Rules.from_dict(d)


def _path(a: dict, k: str, kind: str | None = None) -> str:
    p = a.get(k)
    if not isinstance(p, str) or not p.strip():
        raise ToolError(f"'{k}' is required: a path")
    p = os.path.abspath(os.path.expanduser(p.strip().strip('"')))
    if kind == "dir" and not os.path.isdir(p):
        raise ToolError(f"{k}: not a folder: {p}")
    if kind == "file" and not os.path.isfile(p):
        raise ToolError(f"{k}: not a file: {p}")
    if kind is None and not os.path.exists(p):
        raise ToolError(f"{k}: not found: {p}")
    return p


def _limit(a: dict, default: int) -> int:
    try:
        return max(1, min(int(a.get("limit", default)), 5000))
    except (TypeError, ValueError):
        return default


def _cut(lines: list, limit: int, what: str) -> str:
    if len(lines) <= limit:
        return "\n".join(lines)
    return "\n".join(lines[:limit] + [f"... {len(lines) - limit} more {what} not shown (raise 'limit' or narrow it)"])


def compare_folders(a: dict) -> str:
    left, right = _path(a, "left", "dir"), _path(a, "right", "dir")
    flt = a.get("filter") or "diffs"
    if flt not in F.FILTERS:
        raise ToolError(f"unknown filter '{flt}' - one of {', '.join(F.FILTERS)}")
    structure = a.get("structure") or "tree"
    if structure not in ("tree", "files", "flat"):
        raise ToolError("structure is tree, files or flat")
    rules = _rules(a)
    res = F.compare(left, right, rules, structure)
    c = res["counts"]
    head = [f"Left : {left}", f"Right: {right}",
            f"{c['files']} files: {c['different']} different, {c['left_only']} left only, "
            f"{c['right_only']} right only, {c['identical']} identical"
            + (f" ({c['minor']} minor)" if c.get("minor") else "") + f" - shown: {F.FILTERS[flt]}", ""]
    lines = []
    for n in F.flat_list(res["root"], flt, rules):
        st = n["status"]
        mark = _MARK.get(st, "?")
        rel = (n.get("l") or n.get("r") or {}).get("rel", n.get("name", ""))
        extra = []
        if n.get("newer"):
            extra.append(f"newer {n['newer']}")
        if n.get("note"):
            extra.append(n["note"])
        lines.append(f"{mark} {rel}" + (f"  ({'; '.join(extra)})" if extra else ""))
    if res.get("errors"):
        lines.append(f"! {len(res['errors'])} item(s) could not be read")
    return "\n".join(head) + _cut(lines, _limit(a, 200), "files") if lines else "\n".join(head) + "Nothing to show."


def diff_files(a: dict) -> str:
    left, right = _path(a, "left", "file"), _path(a, "right", "file")
    rules = _rules(a)
    x, y = textio.read_text(left), textio.read_text(right)
    if x["binary"] or y["binary"]:
        return "Binary files are identical." if F.Comparer._bytes_equal(left, right) else "Binary files differ."
    try:
        ctx = max(0, min(int(a.get("context", 3)), 50))
    except (TypeError, ValueError):
        ctx = 3
    d = textdiff.diff(x["lines"], y["lines"], rules, left)
    if not d["hunks"]:
        return "No differences" + (" (under the rules)" if rules.text_rules_on() else "") + "."
    u = textdiff.unified(x["lines"], y["lines"], left, right, ctx, rules).rstrip("\n").split("\n")
    s = d["stats"]
    note = f"{len(d['hunks'])} difference(s): {s['changed']} changed, {s['deleted']} only left, {s['inserted']} only right"
    if xmlcompare.is_xml(left) and xmlcompare.is_xml(right):
        note += " - XML: xml_compare matches elements by name"
    return note + "\n" + _cut(u, _limit(a, MAX_LINES), "diff lines")


def xml_compare(a: dict) -> str:
    left, right = _path(a, "left", "file"), _path(a, "right", "file")
    rules = _rules(a)
    try:
        if (a.get("view") or "changes") == "table":
            res = xmlcompare.table_files(left, right, rules.xml_ignore_attrs)
            try:
                width = max(60, min(int(a.get("width", 160)), 400))
            except (TypeError, ValueError):
                width = 160
            txt = xmlcompare.table_as_text(res, width, a.get("only_diffs", True) is not False).rstrip("\n").split("\n")
            return _cut(txt[:-1], _limit(a, MAX_LINES), "rows") + "\n" + txt[-1]
        res = xmlcompare.compare_files(left, right, rules.xml_ignore_attrs)
    except xmlcompare.XmlError as e:
        raise ToolError(f"not compared as XML: {e} - use diff_files") from None
    c = res["counts"]
    if not res["changes"]:
        return "Same XML content (order or layout may differ)."
    head = f"{len(res['changes'])}{'+' if res['truncated'] else ''} change(s): {c['changed']} changed, " \
           f"{c['removed']} only left, {c['added']} only right"
    return head + "\n" + _cut(xmlcompare.as_text(res).rstrip("\n").split("\n"), _limit(a, MAX_LINES), "changes")


def search_text(a: dict) -> str:
    left, right = _path(a, "left", "dir"), _path(a, "right", "dir")
    text = a.get("text")
    if not isinstance(text, str) or not text:
        raise ToolError("'text' is required")
    res = F.compare(left, right, Rules.from_dict(dict(_rules(a).to_dict(), method="quick")), "tree")
    files = [n for n in F.walk(res["root"]) if n["kind"] == "file"]
    pairs = [[(n.get("l") or {}).get("rel"), (n.get("r") or {}).get("rel")] for n in files]
    try:
        r = G.search(left, right, pairs, text, bool(a.get("case")), bool(a.get("regex")), bool(a.get("word")))
    except ValueError as e:
        raise ToolError(str(e)) from None
    if not r["hits"]:
        return f"'{text}' is in none of the {r['files']} file(s) read."
    lines = []
    for i, h in sorted(r["hits"].items()):
        rel = pairs[i][0] or pairs[i][1]
        side = f"left {h.get('l', 0)} line(s)" + (f" first {h['ll']}" if h.get("ll") else "") + \
               f", right {h.get('r', 0)} line(s)" + (f" first {h['rl']}" if h.get("rl") else "")
        lines.append(f"{rel}: {side}: {h.get('line', '')}")
    head = f"'{text}' is in {len(r['hits'])} file(s) of {r['files']} read" + \
           (f", {r['skipped']} binary or too big left out" if r["skipped"] else "") + \
           (" - stopped early (time or file limit)" if r["truncated"] else "")
    return head + "\n" + _cut(lines, _limit(a, 200), "files")


def open_in_window(a: dict) -> str:
    left, right = _path(a, "left"), _path(a, "right")
    if os.path.isdir(left) != os.path.isdir(right):
        raise ToolError("one side is a folder and the other a file")
    exe = sys.executable
    if os.name == "nt" and exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
        exe = exe[:-10] + "pythonw.exe"
    cmd = [exe] + ([] if getattr(sys, "frozen", False) else ["-m", "twinspect"]) + [left, right]
    kw = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
          "cwd": os.path.dirname(os.path.dirname(os.path.abspath(__file__)))}
    if os.name == "nt":
        kw["creationflags"] = 0x00000008 | 0x00000200          # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    else:
        kw["start_new_session"] = True
    subprocess.Popen(cmd, **kw)  # noqa: S603 - our own program with the paths checked above
    return f"The Twinspect window is opening with\n  {left}\n  {right}"


HANDLERS = {"compare_folders": compare_folders, "diff_files": diff_files, "xml_compare": xml_compare,
            "search_text": search_text, "open_in_window": open_in_window}


# ---------------------------------------------------------------------------------------------- protocol
def handle(msg: dict) -> dict | None:
    """One JSON-RPC message in, the reply out (None for a notification)."""
    mid, method = msg.get("id"), msg.get("method")
    if mid is None:
        return None
    ok = lambda result: {"jsonrpc": "2.0", "id": mid, "result": result}
    err = lambda code, text: {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": text}}
    p = msg.get("params") or {}
    if method == "initialize":
        want = p.get("protocolVersion")
        return ok({"protocolVersion": want if want in PROTOCOLS else PROTOCOLS[0],
                   "capabilities": {"tools": {}},
                   "serverInfo": {"name": "twinspect", "title": PRODUCT, "version": FULL},
                   "instructions": "Compare two folders or files without reading every file: compare_folders "
                                   "first, then diff_files or xml_compare for one pair, search_text for a word in "
                                   "both trees. Every tool only reads; open_in_window shows a pair to a person."})
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        fn = HANDLERS.get(p.get("name"))
        if fn is None:
            return err(-32602, f"unknown tool '{p.get('name')}'")
        try:
            text, bad = fn(p.get("arguments") or {}), False
        except (ToolError, OSError, ValueError) as e:
            text, bad = f"Error: {e}", True
        return ok({"content": [{"type": "text", "text": text}], "isError": bad})
    return err(-32601, f"method not found: {method}")


def serve(inp=None, out=None) -> int:
    inp = inp or sys.stdin.buffer
    out = out or sys.stdout.buffer
    real_stdout, sys.stdout = sys.stdout, sys.stderr          # stray prints must never reach the protocol stream
    try:
        for raw in inp:
            raw = raw.strip()
            if not raw:
                continue
            try:
                msg = json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw)
            except (ValueError, UnicodeDecodeError):
                reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
            else:
                if not isinstance(msg, dict):
                    reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
                else:
                    try:
                        reply = handle(msg)
                    except Exception as e:  # noqa: BLE001 - one bad call never stops the server
                        reply = {"jsonrpc": "2.0", "id": msg.get("id"),
                                 "error": {"code": -32603, "message": f"internal error: {e}"}}
            if reply is not None:
                data = json.dumps(reply, ensure_ascii=False) + "\n"
                out.write(data.encode("utf-8") if not isinstance(out, __import__("io").TextIOBase) else data)
                out.flush()
    finally:
        sys.stdout = real_stdout
    return 0
