"""Two texts side by side: aligned rows, changed characters inside a line, and difference blocks (hunks).

diff(a_lines, b_lines, rules) -> {rows, hunks, stats}
  row  {l, r, kind, ls, rs}   l / r = 0-based line index on that side or None (a filler row)
       kind  same | minor (differs only by ignored text) | change | del (left only) | ins (right only)
       ls / rs  [[start, end], ...] the changed words inside a changed line, as character ranges (change rows only)
       lc / rc  [[start, end], ...] inside those words, the exact letters that differ
       ind  [left, right] the two indents in words, when indentation matters (Python, YAML) and it changed
  hunk {first, last}  row indexes of one block of differences
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher
from itertools import accumulate

from .rules import Rules, indent_of, indent_style, indent_words, keeps_indent

INLINE_LIMIT = 3000          # longer lines are marked whole
_TOK = re.compile(r"\w+|\s+|[^\w\s]")   # words, runs of spaces, single signs: what a change is marked by


def _spans(a: str, b: str, rules: Rules | None = None, keep_indent: bool = False) -> tuple[list, list, list, list]:
    """The changed words of two lines as character ranges on each side (ls, rs), and inside them the exact
    letters that differ (lc, rc). A word is marked whole (a change in one letter marks its word, and that
    letter is in lc / rc); spaces and text the rules ignore are not marked, except a changed indent where
    indentation matters. Two lines with no word in common are marked from the first word to the end."""
    if len(a) > INLINE_LIMIT or len(b) > INLINE_LIMIT:
        return [], [], [], []
    rules = rules or Rules()
    low = rules.ignore_case
    x, y = (a.lower(), b.lower()) if low else (a, b)
    if len(x) != len(a) or len(y) != len(b):         # a letter whose lower case is longer: compare as written
        x, y = a, b
    ka, kb = _TOK.findall(x), _TOK.findall(y)
    xs, ys = x, y
    ops = _token_ops(ka, kb)
    ta, tb = _offsets(ka), _offsets(kb)
    if not any(t == "equal" and any(k.strip() for k in ka[i1:i2]) for t, i1, i2, _, _ in ops):
        out = []
        for x in (a, b):
            st = len(x) - len(x.lstrip()) if not keep_indent else 0
            out.append([[st, len(x.rstrip())]] if x.strip() else [])
        return out[0], out[1], _letters(a, out[0]), _letters(b, out[1])
    ls, rs, lc, rc = [], [], [], []
    for tag, i1, i2, j1, j2 in ops:
        if tag == "equal":
            continue
        x = [ta[i1][0], ta[i2 - 1][1]] if i2 > i1 else None
        y = [tb[j1][0], tb[j2 - 1][1]] if j2 > j1 else None
        if x:
            ls.append(x)
        if y:
            rs.append(y)
        if x and y:                                  # a replaced word: which of its letters differ
            sa, sb = xs[x[0]:x[1]], ys[y[0]:y[1]]        # the letters between the same start and end
            na, nb = len(sa), len(sb)
            h = 0
            while h < na and h < nb and sa[h] == sb[h]:
                h += 1
            e = 0
            while e < na - h and e < nb - h and sa[na - 1 - e] == sb[nb - 1 - e]:
                e += 1
            if na - e > h:
                lc.append([x[0] + h, x[1] - e])
            if nb - e > h:
                rc.append([y[0] + h, y[1] - e])
        else:                                        # a word only on one side: every letter
            (lc if x else rc).append(x or y)
    ls, rs = _keep(a, ls, rules, keep_indent), _keep(b, rs, rules, keep_indent)
    return ls, rs, _letters(a, ls, lc), _letters(b, rs, rc)


class _offsets:
    """(start, end) of token i in its line (the tokens cover the line without gaps), worked out when asked."""
    __slots__ = ("st",)

    def __init__(self, toks: list):
        self.st = [0, *accumulate(map(len, toks))]

    def __getitem__(self, i: int) -> tuple:
        return self.st[i], self.st[i + 1]


def _token_ops(ka: list, kb: list) -> list:
    """The opcodes of two token lists, the same head and tail taken off first: most changed lines differ in one
    place, and the matcher then only sees that place."""
    n, m = len(ka), len(kb)
    p = 0
    while p < n and p < m and ka[p] == kb[p]:
        p += 1
    q = 0
    while q < n - p and q < m - p and ka[n - 1 - q] == kb[m - 1 - q]:
        q += 1
    ops = [("equal", 0, p, 0, p)] if p else []
    mid_a, mid_b = ka[p:n - q], kb[p:m - q]
    if (len(mid_a) == 1 and mid_a[0] not in mid_b) or (len(mid_b) == 1 and mid_b[0] not in mid_a):
        ops.append(("replace" if mid_a and mid_b else "delete" if mid_a else "insert", p, n - q, p, m - q))
    elif mid_a and mid_b:
        for t, i1, i2, j1, j2 in SequenceMatcher(None, mid_a, mid_b, autojunk=False).get_opcodes():
            ops.append((t, p + i1, p + i2, p + j1, p + j2))
    elif mid_a:
        ops.append(("delete", p, n - q, p, p))
    elif mid_b:
        ops.append(("insert", p, p, p, m - q))
    if q:
        ops.append(("equal", n - q, n, m - q, m))
    return ops


def _letters(s: str, words: list, letters: list | None = None) -> list:
    """The letter ranges that lie inside the kept word marks, without spaces (letters None = all of them)."""
    out = []
    for i, j in (words if letters is None else letters):
        for wi, wj in words:
            lo, hi = max(i, wi), min(j, wj)
            k = lo
            while k < hi:                            # split at spaces: only the letters are bold
                while k < hi and s[k] in " \t":
                    k += 1
                e = k
                while e < hi and s[e] not in " \t":
                    e += 1
                if e > k:
                    out.append([k, e])
                k = e
    return out


def _keep(s: str, spans: list, rules: Rules, keep_indent: bool) -> list:
    """Leave out the ranges that hold only what the rules ignore (spaces, matched text)."""
    spaces = rules.ignore_all_space or rules.ignore_space_change
    ignored = [m.span() for rx in rules._text_rx() for m in rx.finditer(s) if m.end() > m.start()]
    lead = len(s) - len(s.lstrip(" \t")) if s.strip() else 0
    out = []
    for i, j in spans:
        if not s[i:j].strip():
            if i < lead and keep_indent:
                out.append([i, j])
            elif not (spaces or (rules.ignore_trailing and j >= len(s))):
                out.append([i, j])
            continue
        if i < lead and keep_indent:                 # a changed indent and a changed word: two marks
            out.append([i, lead])
        while s[i] in " \t":                         # a word mark holds no spaces at its ends
            i += 1
        while s[j - 1] in " \t":
            j -= 1
        if any(x <= i and j <= y for x, y in ignored):
            continue
        out.append([i, j])
    return out


def _block(rows, a, b, tag, i1, i2, j1, j2, rules, keep_indent):
    if tag == "equal":
        for k in range(i2 - i1):
            same = a[i1 + k] == b[j1 + k]
            rows.append({"l": i1 + k, "r": j1 + k, "kind": "same" if same else "minor"})
        return
    n = max(i2 - i1, j2 - j1)
    for k in range(n):
        li = i1 + k if i1 + k < i2 else None
        ri = j1 + k if j1 + k < j2 else None
        if li is not None and ri is not None:
            ls, rs, lc, rc = _spans(a[li], b[ri], rules, keep_indent)
            row = {"l": li, "r": ri, "kind": "change", "ls": ls, "rs": rs, "lc": lc, "rc": rc}
            if keep_indent and a[li].strip() and b[ri].strip() and indent_of(a[li]) != indent_of(b[ri]):
                row["ind"] = [indent_words(indent_of(a[li])), indent_words(indent_of(b[ri]))]
            rows.append(row)
        elif li is not None:
            rows.append({"l": li, "r": None, "kind": "del"})
        else:
            rows.append({"l": None, "r": ri, "kind": "ins"})


SMALL = 400                 # stretches up to this many lines go straight to the matcher


def _line_ops(a: list, b: list) -> list:
    """Opcodes of two lists of lines, fast on big files. Lines that occur once in each list are anchors; the
    longest run of anchors in the same order on both sides cuts the lists into short stretches, and only those
    go to the matcher (the patience idea). Two lists with no line in common are one replace."""
    if not a or not b:
        return [("delete", 0, len(a), 0, 0)] if a else [("insert", 0, 0, 0, len(b))] if b else []
    if len(a) + len(b) <= SMALL:
        return SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    ca, cb = {}, {}
    for x in a:
        ca[x] = ca.get(x, 0) + 1
    for x in b:
        cb[x] = cb.get(x, 0) + 1
    if not any(x in cb for x in ca):
        return [("replace", 0, len(a), 0, len(b))]
    pos_b = {x: j for j, x in enumerate(b) if cb[x] == 1 and ca.get(x) == 1}
    pairs = [(i, pos_b[x]) for i, x in enumerate(a) if x in pos_b]
    anchors = _increasing(pairs)
    if not anchors:
        return SequenceMatcher(None, a, b, autojunk=len(a) + len(b) > 40000).get_opcodes()
    ops, i0, j0 = [], 0, 0
    for i, j in anchors + [(len(a), len(b))]:
        if i > i0 or j > j0:                         # the stretch between two anchors
            sub_a, sub_b = a[i0:i], b[j0:j]
            sub = (_line_ops(sub_a, sub_b) if len(sub_a) + len(sub_b) < len(a) + len(b) else
                   SequenceMatcher(None, sub_a, sub_b, autojunk=len(sub_a) + len(sub_b) > 40000).get_opcodes())
            ops.extend((t, i0 + x1, i0 + x2, j0 + y1, j0 + y2) for t, x1, x2, y1, y2 in sub)
        if i < len(a):
            ops.append(("equal", i, i + 1, j, j + 1))
        i0, j0 = i + 1, j + 1
    out = []                                         # one opcode per run of equal lines
    for op in ops:
        if out and op[0] == "equal" and out[-1][0] == "equal" and out[-1][2] == op[1] and out[-1][4] == op[3]:
            out[-1] = ("equal", out[-1][1], op[2], out[-1][3], op[4])
        else:
            out.append(op)
    return out


def _increasing(pairs: list) -> list:
    """The longest run of pairs whose second numbers grow (the first ones already do): O(n log n)."""
    from bisect import bisect_left
    tails, tails_j, back = [], [], [None] * len(pairs)
    for k, (_, j) in enumerate(pairs):
        n = bisect_left(tails_j, j)
        back[k] = tails[n - 1] if n else None
        if n == len(tails):
            tails.append(k); tails_j.append(j)
        else:
            tails[n] = k; tails_j[n] = j
    out, k = [], tails[-1] if tails else None
    while k is not None:
        out.append(pairs[k])
        k = back[k]
    return out[::-1]


def diff(a_lines: list, b_lines: list, rules: Rules | dict | None = None, name: str | None = None) -> dict:
    """`name` (a file name or path) tells the language: comments for the ignore_comments rule, and whether the
    indentation is part of the code (Python, YAML: a changed indent is always a difference, rows carry
    ind = [left, right] in words, and the result carries each side's indent style)."""
    rules = rules if isinstance(rules, Rules) else Rules.from_dict(rules)
    a, b = list(a_lines), list(b_lines)
    ca, only_a = rules.code_lines(a, name)
    cb, only_b = rules.code_lines(b, name)
    keep = keeps_indent(name)
    guard = keep and (rules.ignore_all_space or rules.ignore_space_change)   # else the indent is compared as written
    na = [rules.norm(x, guard) for x in ca]
    nb = [rules.norm(x, guard) for x in cb]
    # common head and tail first: most edits are small, and this keeps big files fast
    p = 0
    while p < len(na) and p < len(nb) and na[p] == nb[p]:
        p += 1
    s = 0
    while s < len(na) - p and s < len(nb) - p and na[-1 - s] == nb[-1 - s]:
        s += 1
    rows: list = []
    _block(rows, a, b, "equal", 0, p, 0, p, rules, keep)
    mid_a, mid_b = na[p:len(na) - s], nb[p:len(nb) - s]
    for tag, i1, i2, j1, j2 in _line_ops(mid_a, mid_b):
        _block(rows, a, b, tag, p + i1, p + i2, p + j1, p + j2, rules, keep)
    _block(rows, a, b, "equal", len(a) - s, len(a), len(b) - s, len(b), rules, keep)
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
    moved = _moves(rows, na, nb)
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
             "hunks": len(hunks), "left_lines": len(a), "right_lines": len(b),
             "indent": sum(bool(r.get("ind")) for r in rows if r["kind"] == "change"), "moved": moved}
    out = {"rows": rows, "hunks": hunks, "stats": stats}
    if keep:
        out["indent"] = {"left": indent_style(a), "right": indent_style(b)}
    return out


MOVE_MIN_LINES = 2          # a moved block: at least this many lines, or one line of MOVE_MIN_CHARS or more
MOVE_MIN_CHARS = 20


def _moves(rows: list, na: list, nb: list) -> int:
    """DIF-16: a block of lines deleted in one place and inserted unchanged in another (by the text rules) is a
    move. Its rows stay deleted / inserted (they still differ in place) and carry moved = {"id", "to"} (the left
    rows: the right line it went to) or {"id", "from"} (the right rows). Blank lines never start a move.
    Returns the number of moved blocks."""
    dels = [i for i, r in enumerate(rows) if r["kind"] == "del"]
    ins = [i for i, r in enumerate(rows) if r["kind"] == "ins"]
    if not dels or not ins or len(dels) > 20000 or len(ins) > 20000:
        return 0
    at: dict = {}
    for k in ins:
        t = nb[rows[k]["r"]]
        if t.strip():
            at.setdefault(t, []).append(k)
    used, n = set(), 0

    def run(d, k):                                   # rows d.. (del) against k.. (ins), line by line
        m = 0
        while (d + m < len(rows) and k + m < len(rows) and rows[d + m]["kind"] == "del" and rows[k + m]["kind"] == "ins"
               and (k + m) not in used and (d + m) not in used
               and (m == 0 or (rows[d + m]["l"] == rows[d]["l"] + m and rows[k + m]["r"] == rows[k]["r"] + m))
               and na[rows[d + m]["l"]] == nb[rows[k + m]["r"]]):
            m += 1
        return m

    for d in dels:
        if d in used or not na[rows[d]["l"]].strip():
            continue
        best, bk = 0, None
        for k in at.get(na[rows[d]["l"]], [])[:50]:
            if k in used:
                continue
            m = run(d, k)
            if m > best:
                best, bk = m, k
        if bk is None or not (best >= MOVE_MIN_LINES or len(na[rows[d]["l"]].strip()) >= MOVE_MIN_CHARS):
            continue
        n += 1
        for x in range(best):
            rows[d + x]["moved"] = {"id": n, "to": rows[bk + x]["r"]}
            rows[bk + x]["moved"] = {"id": n, "from": rows[d + x]["l"]}
            used.update((d + x, bk + x))
    return n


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
