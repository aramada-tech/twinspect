"""Two texts side by side: aligned rows, changed characters inside a line, and difference blocks (hunks).

diff(a_lines, b_lines, rules) -> {rows, hunks, stats}
  row  {l, r, kind, ls, rs}   l / r = 0-based line index on that side or None (a filler row)
       kind  same | minor (differs only by ignored text) | change | del (left only) | ins (right only)
       ls / rs  [[start, end], ...] changed character ranges inside a changed line ([] = whole line)
  hunk {first, last}  row indexes of one block of differences
"""
from __future__ import annotations

from difflib import SequenceMatcher

from .rules import Rules

INLINE_LIMIT = 3000          # longer lines are marked whole


def _spans(a: str, b: str) -> tuple[list, list, float]:
    if len(a) > INLINE_LIMIT or len(b) > INLINE_LIMIT:
        return [], [], 0.0
    sm = SequenceMatcher(None, a, b, autojunk=False)
    ls, rs = [], []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        if i2 > i1:
            ls.append([i1, i2])
        if j2 > j1:
            rs.append([j1, j2])
    return ls, rs, sm.ratio()


def _block(rows, a, b, na, nb, tag, i1, i2, j1, j2):
    if tag == "equal":
        for k in range(i2 - i1):
            same = a[i1 + k] == b[j1 + k]
            rows.append({"l": i1 + k, "r": j1 + k, "kind": "same" if same else "minor", "ls": [], "rs": []})
        return
    n = max(i2 - i1, j2 - j1)
    for k in range(n):
        li = i1 + k if i1 + k < i2 else None
        ri = j1 + k if j1 + k < j2 else None
        if li is not None and ri is not None:
            ls, rs, ratio = _spans(a[li], b[ri])
            if ratio < 0.25:
                ls, rs = [], []
            rows.append({"l": li, "r": ri, "kind": "change", "ls": ls, "rs": rs})
        elif li is not None:
            rows.append({"l": li, "r": None, "kind": "del", "ls": [], "rs": []})
        else:
            rows.append({"l": None, "r": ri, "kind": "ins", "ls": [], "rs": []})


def diff(a_lines: list, b_lines: list, rules: Rules | dict | None = None, name: str | None = None) -> dict:
    """`name` (a file name or path) tells the language, for the ignore_comments rule."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    a, b = list(a_lines), list(b_lines)
    ca, only_a = rules.code_lines(a, name)
    cb, only_b = rules.code_lines(b, name)
    na = [rules.norm(x) for x in ca]
    nb = [rules.norm(x) for x in cb]
    # common head and tail first: most edits are small, and this keeps big files fast
    p = 0
    while p < len(na) and p < len(nb) and na[p] == nb[p]:
        p += 1
    s = 0
    while s < len(na) - p and s < len(nb) - p and na[-1 - s] == nb[-1 - s]:
        s += 1
    rows: list = []
    _block(rows, a, b, na, nb, "equal", 0, p, 0, p)
    mid_a, mid_b = na[p:len(na) - s], nb[p:len(nb) - s]
    sm = SequenceMatcher(None, mid_a, mid_b, autojunk=len(mid_a) + len(mid_b) > 40000)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        _block(rows, a, b, na, nb, tag, p + i1, p + i2, p + j1, p + j2)
    _block(rows, a, b, na, nb, "equal", len(a) - s, len(a), len(b) - s, len(b))
    if only_a or only_b:                         # a line that holds only a comment counts as blank
        for r in rows:
            la = r["l"] is None or r["l"] in only_a or not a[r["l"]].strip()
            rb = r["r"] is None or r["r"] in only_b or not b[r["r"]].strip()
            if r["kind"] in ("del", "ins", "change") and la and rb and (r["l"] in only_a or r["r"] in only_b):
                r["kind"] = "minor"
    if rules.ignore_blank_lines:
        for r in rows:
            if r["kind"] in ("del", "ins"):
                t = a[r["l"]] if r["l"] is not None else b[r["r"]]
                if not t.strip():
                    r["kind"] = "minor"
            elif r["kind"] == "change" and not a[r["l"]].strip() and not b[r["r"]].strip():
                r["kind"] = "minor"
    hunks, cur = [], None
    for i, r in enumerate(rows):
        if r["kind"] in ("change", "del", "ins"):
            if cur is None:
                cur = {"first": i, "last": i}
            else:
                cur["last"] = i
        elif cur is not None:
            hunks.append(cur)
            cur = None
    if cur is not None:
        hunks.append(cur)
    stats = {"changed": sum(r["kind"] == "change" for r in rows), "deleted": sum(r["kind"] == "del" for r in rows),
             "inserted": sum(r["kind"] == "ins" for r in rows), "minor": sum(r["kind"] == "minor" for r in rows),
             "hunks": len(hunks), "left_lines": len(a), "right_lines": len(b)}
    return {"rows": rows, "hunks": hunks, "stats": stats}


def unified(a_lines: list, b_lines: list, a_name: str = "left", b_name: str = "right", context: int = 3,
            rules: Rules | None = None) -> str:
    """A unified diff (for the command line and reports); honours the rules by diffing the aligned rows."""
    d = diff(a_lines, b_lines, rules, a_name)
    rows = d["rows"]
    out = [f"--- {a_name}", f"+++ {b_name}"]
    spans = []                                   # hunks whose context touches are printed as one
    for h in d["hunks"]:
        lo, hi = max(0, h["first"] - context), min(len(rows) - 1, h["last"] + context)
        if spans and lo <= spans[-1][1] + 1:
            spans[-1][1] = hi
        else:
            spans.append([lo, hi])
    for lo, hi in spans:
        la = next((rows[i]["l"] for i in range(lo, hi + 1) if rows[i]["l"] is not None), None)
        rb = next((rows[i]["r"] for i in range(lo, hi + 1) if rows[i]["r"] is not None), None)
        nl = sum(rows[i]["l"] is not None for i in range(lo, hi + 1))
        nr = sum(rows[i]["r"] is not None for i in range(lo, hi + 1))
        out.append(f"@@ -{(la or 0) + 1},{nl} +{(rb or 0) + 1},{nr} @@")
        dels, adds = [], []
        for i in range(lo, hi + 1):
            r = rows[i]
            if r["kind"] in ("same", "minor"):
                out.extend(dels + adds)
                dels, adds = [], []
                out.append(" " + a_lines[r["l"]])
                continue
            if r["l"] is not None:
                dels.append("-" + a_lines[r["l"]])
            if r["r"] is not None:
                adds.append("+" + b_lines[r["r"]])
        out.extend(dels + adds)
    return "\n".join(out) + "\n"
