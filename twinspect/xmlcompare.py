"""XML compare by structure: elements are matched by who they are, not by the line they sit on.

Who an element is (its identity), first that applies:
  1. a SHORT-NAME child (ARXML: packages, elements, containers)
  2. a DEFINITION-REF child (ARXML parameter and reference values); shown by the last part of the reference
  3. an attribute id / name / key (any case)
  4. a short child element called name or id
  5. none: the element is matched among its unnamed siblings of the same tag

Siblings are matched by (tag, identity). Where one key appears more than once (a list of values with the same
definition, unnamed items), equal subtrees pair first, then the rest in order. So moving an element, reordering a
list or re-indenting the file is no change; a value, an attribute, an added or a removed element is.
Attributes in rules.xml_ignore_attrs (default UUID) are left out.
"""
from __future__ import annotations

import hashlib
import os
from xml.parsers import expat

XML_EXTS = {".xml", ".arxml", ".xsd", ".xsl", ".xslt", ".xaml", ".xlf", ".resx", ".csproj", ".vcxproj", ".props",
            ".targets", ".config", ".manifest", ".plist", ".pom", ".wsdl", ".svg", ".kml", ".gpx", ".dita", ".fxml",
            ".xhtml", ".rss", ".atom"}
XML_LIMIT = 128 * 1024 * 1024
MAX_CHANGES = 20000
_ID_ATTRS = ("id", "name", "key")
_ID_CHILDREN = ("name", "id")


def is_xml(name) -> bool:
    return bool(name) and os.path.splitext(str(name))[1].lower() in XML_EXTS


def _local(tag: str) -> str:
    return tag.rsplit(":", 1)[-1]


class Node:
    __slots__ = ("tag", "attrs", "text", "kids", "line", "ident", "idlabel", "sig", "start", "tag_end", "end", "raw")

    def __init__(self, tag, attrs, line):
        self.tag, self.attrs, self.line = tag, attrs, line
        self.text, self.kids, self.ident, self.idlabel, self.sig = "", [], None, None, b""
        self.start = self.tag_end = self.end = 0             # byte offsets: '<', after the start tag, after the end
        self.raw = {}                                        # every attribute, the ignored ones too

    def label(self) -> str:
        return self.idlabel if self.ident is not None else self.tag


class XmlError(ValueError):
    pass


def _tag_close(data: bytes, i: int) -> int:
    """The offset after the '>' that closes the tag starting at i (quoted attribute values skipped)."""
    q = None
    n = len(data)
    while i < n:
        c = data[i]
        if q:
            if c == q:
                q = None
        elif c in (34, 39):
            q = c
        elif c == 62:
            return i + 1
        i += 1
    return n


def parse(data: bytes, ignore_attrs=("UUID",), encoding=None) -> Node:
    """The document as a Node tree with identities and content hashes. Raises XmlError when it is not XML.
    No DTD or external entity is ever loaded. `encoding` overrides the document's own (text from the window)."""
    ign = {a.lower() for a in (ignore_attrs or ())}
    p = expat.ParserCreate(encoding)
    p.buffer_text = True
    stack: list = []
    texts: list = []
    root: list = []

    def start(tag, attrs):
        n = Node(tag, {k: v for k, v in attrs.items() if k.lower() not in ign and _local(k).lower() not in ign},
                 p.CurrentLineNumber)
        n.raw = attrs
        n.start = p.CurrentByteIndex
        n.tag_end = _tag_close(data, n.start)
        if stack:
            stack[-1].kids.append(n)
        else:
            root.append(n)
        stack.append(n)
        texts.append([])

    def end(tag):
        n = stack.pop()
        i = p.CurrentByteIndex
        n.end = _tag_close(data, i) if data[i:i + 2] == b"</" else n.tag_end
        n.text = " ".join("".join(texts.pop()).split())
        _identify(n)
        h = hashlib.blake2b(digest_size=16)
        h.update(n.tag.encode())
        for k in sorted(n.attrs):
            h.update(b"\x01" + k.encode() + b"=" + n.attrs[k].encode())
        h.update(b"\x02" + n.text.encode())
        for s in sorted(k.sig for k in n.kids):          # order of children does not matter
            h.update(s)
        n.sig = h.digest()

    def chars(s):
        if texts:
            texts[-1].append(s)

    def no_entities(*_a):
        raise XmlError("the file declares entities; Twinspect does not load them")

    p.StartElementHandler, p.EndElementHandler, p.CharacterDataHandler = start, end, chars
    p.EntityDeclHandler = no_entities
    p.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    try:
        p.Parse(data, True)
    except expat.ExpatError as e:
        raise XmlError(f"not well-formed XML: {e}") from None
    if not root:
        raise XmlError("no root element")
    return root[0]


def _identify(n: Node) -> None:
    by = {}
    for k in n.kids:
        by.setdefault(_local(k.tag), k)
    sn = by.get("SHORT-NAME")
    if sn is not None and sn.text:
        n.ident, n.idlabel = "SN:" + sn.text, sn.text
        return
    dr = by.get("DEFINITION-REF")
    if dr is not None and dr.text:
        n.ident, n.idlabel = "DR:" + dr.text, dr.text.rstrip("/").rsplit("/", 1)[-1]
        return
    for k, v in n.attrs.items():
        if _local(k).lower() in _ID_ATTRS and v:
            n.ident, n.idlabel = "A:" + _local(k).lower() + "=" + v, v
            return
    for k in n.kids:
        if _local(k.tag).lower() in _ID_CHILDREN and not k.kids and k.text and len(k.text) <= 200:
            n.ident, n.idlabel = "C:" + k.text, k.text
            return


def _pairs(la: list, lb: list):
    """Pair two lists of same-key siblings: equal subtrees first, then the rest in order."""
    used_b = set()
    by_sig: dict = {}
    for j, y in enumerate(lb):
        by_sig.setdefault(y.sig, []).append(j)
    pairs, rest_a = [], []
    for x in la:
        js = by_sig.get(x.sig)
        if js:
            j = js.pop(0)
            used_b.add(j)
            pairs.append((x, lb[j]))
        else:
            rest_a.append(x)
    rest_b = [y for j, y in enumerate(lb) if j not in used_b]
    k = min(len(rest_a), len(rest_b))
    pairs += list(zip(rest_a[:k], rest_b[:k]))
    return pairs, rest_a[k:], rest_b[k:]


def _summary(n: Node, limit=160) -> str:
    """A short text for an added / removed element: its value if it has one, else what is inside it."""
    if (n.ident or "").startswith("SN:"):
        inner = [k for k in n.kids if _local(k.tag) != "SHORT-NAME"]
        vals = sum(1 for k in _walk(n) if k.text and not k.kids
                   and _local(k.tag) not in ("SHORT-NAME", "DEFINITION-REF")) if inner else 0
        return f"{n.idlabel} ({vals} value{'s' if vals != 1 else ''} inside)" if vals else n.idlabel
    if n.text and not n.kids:
        return n.text[:limit]
    vals = [k for k in n.kids if _local(k.tag) in ("VALUE", "VALUE-REF")]
    if vals and vals[0].text:
        return vals[0].text[:limit]
    return n.tag + (f" {n.idlabel}" if n.ident is not None else "")


def _walk(n: Node):
    stack = [n]
    while stack:
        x = stack.pop()
        yield x
        stack.extend(x.kids)


def compare(a: Node, b: Node) -> dict:
    """The changes between two trees: {changes:[...], truncated, same_content}. Each change:
    kind added | removed | changed; where = names of the identified elements above ("/Pkg/Container");
    what = the tags below the last named one; left / right values; ll / rl = line numbers (1-based)."""
    out: list = []
    refs: list = []
    trunc = [False]

    def add(kind, where, what, lv, rv, ll, rl, ref=None):
        if len(out) >= MAX_CHANGES:
            trunc[0] = True
            return
        out.append({"kind": kind, "where": "/" + "/".join(where), "what": " / ".join(what), "left": lv, "right": rv,
                    "ll": ll, "rl": rl})
        refs.append(ref)

    def walk(x: Node, y: Node, where: list, what: list):
        if x.sig == y.sig or trunc[0]:
            return
        for k in sorted(set(x.attrs) | set(y.attrs)):
            if x.attrs.get(k) != y.attrs.get(k):
                kind = "changed" if k in x.attrs and k in y.attrs else ("added" if k in y.attrs else "removed")
                add(kind, where, what + ["@" + k], x.attrs.get(k), y.attrs.get(k), x.line, y.line,
                    ("attr", x, y, k))
        if x.text != y.text:
            add("changed", where, what, x.text, y.text, x.line, y.line, ("node", x, y))
        groups: dict = {}
        order: list = []
        for side, kids in ((0, x.kids), (1, y.kids)):
            for k in kids:
                key = (k.tag, k.ident)
                if key not in groups:
                    groups[key] = ([], [])
                    order.append(key)
                groups[key][side].append(k)
        done = []
        partner: dict = {}
        for key in order:
            la, lb = groups[key]
            if len(la) == 1 and len(lb) == 1:
                pairs, ra, rb = [(la[0], lb[0])], [], []
            else:
                pairs, ra, rb = _pairs(la, lb)
            for p_, q_ in pairs:
                partner[id(p_)], partner[id(q_)] = q_, p_
            done.append((la, lb, pairs, ra, rb))
        for la, lb, pairs, ra, rb in done:
            many = len(la) > 1 or len(lb) > 1
            for i, (p_, q_) in enumerate(pairs):
                walk(p_, q_, *_step(where, what, p_, i if many and p_.ident is None else None))
            for n in ra:
                w2, h2 = _step(where, what, n, None)
                add("removed", w2 if n.ident is not None and n.ident.startswith("SN:") else where,
                    h2 if not (n.ident or "").startswith("SN:") else [n.tag], _summary(n), None, n.line, y.line,
                    ("one", n, x, y, _anchor(n, x.kids, partner)))
            for n in rb:
                w2, h2 = _step(where, what, n, None)
                add("added", w2 if n.ident is not None and n.ident.startswith("SN:") else where,
                    h2 if not (n.ident or "").startswith("SN:") else [n.tag], None, _summary(n), x.line, n.line,
                    ("one", n, y, x, _anchor(n, y.kids, partner)))

    if a.tag != b.tag:
        add("changed", [], [], a.tag, b.tag, a.line, b.line, None)
    else:
        walk(a, b, *(_step([], [], a, None) if (a.ident or "").startswith("SN:") else ([], [])))
    res = {"changes": out, "truncated": trunc[0], "same_content": a.sig == b.sig}
    res["counts"] = {k: sum(c["kind"] == k for c in out) for k in ("changed", "added", "removed")}
    res["_refs"] = refs
    return res


def _anchor(n: Node, siblings: list, partner: dict):
    """The partner of the nearest sibling before n that has one (where a copy of n goes on the other side)."""
    i = next(k for k, s in enumerate(siblings) if s is n)
    for s in reversed(siblings[:i]):
        q = partner.get(id(s))
        if q is not None:
            return q
    return None


def _step(where, what, n: Node, idx):
    """The path one element further down: a SHORT-NAME starts a new name level; anything else adds to `what`."""
    if n.ident is not None and n.ident.startswith("SN:"):
        return where + [n.idlabel], []
    lab = f"{n.tag}[{n.idlabel}]" if n.ident is not None else (f"{n.tag}[{idx + 1}]" if idx is not None else n.tag)
    return where, what + [lab]


def compare_files(lpath: str, rpath: str, ignore_attrs=("UUID",)) -> dict:
    """Both files parsed and compared. Raises XmlError / OSError."""
    for p in (lpath, rpath):
        if os.path.getsize(p) > XML_LIMIT:
            raise XmlError(f"{os.path.basename(p)} is bigger than {XML_LIMIT // (1024 * 1024)} MB")
    with open(lpath, "rb") as f:
        a = parse(f.read(), ignore_attrs)
    with open(rpath, "rb") as f:
        b = parse(f.read(), ignore_attrs)
    res = compare(a, b)
    res.pop("_refs", None)
    return res


def compare_texts(a_lines: list, b_lines: list, ignore_attrs=("UUID",)) -> dict:
    """The two texts as shown in the window (unsaved edits included) compared by structure."""
    res = compare(*_parse_two(a_lines, b_lines, ignore_attrs)[:2])
    res.pop("_refs", None)
    return res


def _parse_two(a_lines, b_lines, ignore_attrs):
    da, db = "\n".join(a_lines).encode("utf-8"), "\n".join(b_lines).encode("utf-8")
    return parse(da, ignore_attrs, "UTF-8"), parse(db, ignore_attrs, "UTF-8"), da, db


# ------------------------------------------------------------------------------------------------- copying
class CopyError(ValueError):
    pass


def _line_start(d: bytes, i: int) -> int:
    return d.rfind(b"\n", 0, i) + 1


def _whole_lines(d: bytes, s: int, e: int):
    """(s, e) grown to whole lines when only spaces stand beside the element, else None."""
    ls = _line_start(d, s)
    if d[ls:s].strip(b" \t"):
        return None
    le = d.find(b"\n", e)
    le = len(d) if le < 0 else le
    if d[e:le].strip(b" \t\r"):
        return None
    return ls, (le + 1 if le < len(d) else le)


def _indent(d: bytes, s: int) -> bytes:
    ls = _line_start(d, s)
    pre = d[ls:s]
    return pre if not pre.strip(b" \t") else b""


def _reindent(block: bytes, old: bytes, new: bytes) -> bytes:
    if old == new:
        return block
    out = []
    for ln in block.split(b"\n"):
        out.append(new + ln[len(old):] if ln.startswith(old) else ln)
    return b"\n".join(out)


def _block(d: bytes, n: Node):
    """An element's text as whole lines when it stands on its own lines: (bytes, start, end, whole)."""
    w = _whole_lines(d, n.start, n.end)
    if w:
        return d[w[0]:w[1]], w[0], w[1], True
    return d[n.start:n.end], n.start, n.end, False


def _esc_attr(v: str) -> str:
    return v.replace("&", "&amp;").replace("<", "&lt;").replace('"', "&quot;")


def copy_change(a_lines: list, b_lines: list, index: int, direction: str, ignore_attrs=("UUID",),
                expect: dict | None = None) -> dict:
    """Make one side like the other for change number `index` of compare_texts(a, b):
    direction "lr" = left to right (the right text changes), "rl" = right to left.
    Changed value / element: the target element is replaced by the source element (indented like the target).
    Element on the source side only: inserted after the nearest matched sibling (or first in its parent).
    Element on the target side only: removed. Attribute: set, added or removed in the target's start tag.
    Returns {"side": "l"|"r", "lines": [...]}. Raises CopyError."""
    if direction not in ("lr", "rl"):
        raise CopyError("direction must be lr or rl")
    a, b, da, db = _parse_two(a_lines, b_lines, ignore_attrs)
    res = compare(a, b)
    if not 0 <= index < len(res["changes"]):
        raise CopyError("that change is gone - the list is refreshed")
    ch, ref = res["changes"][index], res["_refs"][index]
    if expect and any(expect.get(k) != ch.get(k) for k in ("kind", "where", "what")):
        raise CopyError("the files changed since the list was made - the list is refreshed")
    if ref is None:
        raise CopyError("the root elements differ; copy the whole file instead")
    lr = direction == "lr"
    side = "r" if lr else "l"
    src_d, dst_d = (da, db) if lr else (db, da)
    kind = ref[0]
    if kind == "node":
        sn, tn = (ref[1], ref[2]) if lr else (ref[2], ref[1])
        new = _replace(src_d, dst_d, sn, tn)
    elif kind == "attr":
        _, x, y, k = ref
        sn, tn = (x, y) if lr else (y, x)
        new = _set_attr(dst_d, tn, k, sn.raw.get(k))
    else:
        _, n, own_parent, other_parent, anchor = ref
        n_on_left = ch["kind"] == "removed"
        if n_on_left == lr:                       # the element is on the source side: insert it
            src = da if n_on_left else db
            new = _insert(src, dst_d, n, own_parent, other_parent, anchor)
        else:                                     # it is on the target side only: remove it
            new = _remove(dst_d, n)
    return {"side": side, "lines": new.decode("utf-8").split("\n")}


def _replace(sd: bytes, td: bytes, sn: Node, tn: Node) -> bytes:
    sb, _, _, sw = _block(sd, sn)
    tw = _whole_lines(td, tn.start, tn.end)
    if sw and tw:
        sb = _reindent(sb, _indent(sd, sn.start), _indent(td, tn.start))
        if not sb.endswith(b"\n") and tw[1] > 0 and td[tw[1] - 1:tw[1]] == b"\n":
            sb += b"\n"
        return td[:tw[0]] + sb + td[tw[1]:]
    return td[:tn.start] + sd[sn.start:sn.end] + td[tn.end:]


def _remove(td: bytes, n: Node) -> bytes:
    _, s, e, _ = _block(td, n)
    return td[:s] + td[e:]


def _insert(sd: bytes, td: bytes, n: Node, src_parent: Node, tgt_parent: Node, anchor) -> bytes:
    sb, _, _, sw = _block(sd, n)
    s_ind = _indent(sd, n.start)
    if anchor is not None:
        aw = _whole_lines(td, anchor.start, anchor.end)
        if sw and aw:
            blk = _reindent(sb, s_ind, _indent(td, anchor.start))
            if aw[1] == len(td) and not td.endswith(b"\n"):
                blk = b"\n" + blk.rstrip(b"\n")
            return td[:aw[1]] + blk + td[aw[1]:]
        return td[:anchor.end] + sd[n.start:n.end] + td[anchor.end:]
    if tgt_parent.kids:                           # first in the parent: before its first child
        f = tgt_parent.kids[0]
        fw = _whole_lines(td, f.start, f.end)
        if sw and fw:
            return td[:fw[0]] + _reindent(sb, s_ind, _indent(td, f.start)) + td[fw[0]:]
        return td[:f.start] + sd[n.start:n.end] + td[f.start:]
    # the parent has no child on the target side
    p_ind = _indent(td, tgt_parent.start)
    step = s_ind[len(_indent(sd, src_parent.start)):] if s_ind.startswith(_indent(sd, src_parent.start)) else b"  "
    if p_ind.startswith(b"\t"):                                 # the target indents with tabs
        step = b"\t"
    elif b"\t" in step:
        step = b"  "
    blk = _reindent(sb if sw else sd[n.start:n.end], s_ind, p_ind + (step or b"  "))
    if not blk.endswith(b"\n"):
        blk += b"\n"
    if td[tgt_parent.tag_end - 2:tgt_parent.tag_end] == b"/>":      # <X/> becomes <X> ... </X>
        open_tag = td[tgt_parent.start:tgt_parent.tag_end - 2].rstrip() + b">"
        return (td[:tgt_parent.start] + open_tag + b"\n" + blk + p_ind + b"</" + tgt_parent.tag.encode() + b">"
                + td[tgt_parent.tag_end:])
    inner = td[tgt_parent.tag_end:tgt_parent.end]
    close = inner.rfind(b"</")
    at = tgt_parent.tag_end + close
    ls = _line_start(td, at)
    if not td[ls:at].strip(b" \t") and ls > tgt_parent.tag_end:  # the end tag stands on its own line
        return td[:ls] + blk + td[ls:]
    return td[:at] + b"\n" + blk + p_ind + td[at:]


def _set_attr(td: bytes, tn: Node, k: str, v) -> bytes:
    import re
    tag = td[tn.start:tn.tag_end].decode("utf-8")
    m = re.search(r"(\s+)" + re.escape(k) + r"""\s*=\s*("[^"]*"|'[^']*')""", tag)
    if v is None:
        new = tag[:m.start()] + tag[m.end():] if m else tag
    elif m:
        q = m.group(2)[0]
        val = _esc_attr(v) if q == '"' else _esc_attr(v).replace("'", "&apos;")
        new = tag[:m.start(2)] + q + val + q + tag[m.end(2):]
    else:
        end = len(tag) - (2 if tag.endswith("/>") else 1)
        body = tag[:end].rstrip()
        new = body + f' {k}="{_esc_attr(v)}"' + tag[end:]
    return td[:tn.start] + new.encode("utf-8") + td[tn.tag_end:]


# ------------------------------------------------------------------------------------------ side by side
MAX_ROWS = 200000
_HIDDEN = ("SHORT-NAME",)          # its value is the name shown on its element's row


def _match(x: Node, y: Node):
    """x's and y's children matched as compare() matches them: (partner by id, left-only, right-only)."""
    groups: dict = {}
    order: list = []
    for side, kids in ((0, x.kids), (1, y.kids)):
        for k in kids:
            key = (k.tag, k.ident)
            if key not in groups:
                groups[key] = ([], [])
                order.append(key)
            groups[key][side].append(k)
    partner: dict = {}
    for key in order:
        la, lb = groups[key]
        pairs = [(la[0], lb[0])] if len(la) == 1 and len(lb) == 1 else _pairs(la, lb)[0]
        for p_, q_ in pairs:
            partner[id(p_)], partner[id(q_)] = q_, p_
    return partner


def _merged(x: Node, y: Node, partner: dict) -> list:
    """The children of a matched pair in reading order: (left, right) pairs and one-side items, each right-only
    item after the row of the nearest right sibling before it that has a partner."""
    items = [(k, partner.get(id(k))) for k in x.kids]
    pos = {id(k): i for i, (k, _) in enumerate(items)}
    after: dict = {}
    last = None                                   # the left partner of the last matched right sibling
    for k in y.kids:
        q = partner.get(id(k))
        if q is not None:
            last = q
        else:
            after.setdefault(-1 if last is None else pos[id(last)], []).append((None, k))
    out = after.get(-1, [])[:]
    for i, it in enumerate(items):
        out.append(it)
        out += after.get(i, [])
    return out


def _text(n: Node) -> str:
    """One element as a line of text: its tag, its name, its attributes and its value."""
    s = n.tag
    if (n.ident or "").startswith("SN:"):
        s += "  " + n.idlabel
    if n.attrs:
        s += " " + " ".join(f'{k}="{v}"' for k, v in n.attrs.items())
    if n.text and not n.kids:
        s += " = " + n.text
    elif n.text:
        s += " = " + n.text[:120]
    return s


def table(a: Node, b: Node) -> dict:
    """Both trees side by side, aligned row by row, every element (SHORT-NAME on its parent's row):
    {rows:[{d, l, r, ll, rl, st, kids}], truncated, counts}; st = same | changed (its own value or attributes)
    | inner (something below differs) | lo (left only) | ro (right only). Row refs for copy_row in res["_refs"]."""
    rows: list = []
    refs: list = []
    trunc = [False]

    def put(d, xn, yn, st, ref):
        if len(rows) >= MAX_ROWS:
            trunc[0] = True
            return False
        kids = any(_local(k.tag) not in _HIDDEN for k in (xn or yn).kids)
        rows.append({"d": d, "l": _text(xn) if xn is not None else None, "r": _text(yn) if yn is not None else None,
                     "ll": xn.line if xn is not None else None, "rl": yn.line if yn is not None else None,
                     "st": st, "kids": kids})
        refs.append(ref)
        return True

    def one(n: Node, d: int, side: str, ref):
        if not put(d, n if side == "l" else None, n if side == "r" else None, "lo" if side == "l" else "ro", ref):
            return
        for k in n.kids:
            if _local(k.tag) not in _HIDDEN:
                one(k, d + 1, side, ref)

    def pair(x: Node, y: Node, d: int):
        own = x.text != y.text or x.attrs != y.attrs
        st = "same" if x.sig == y.sig else ("changed" if own else "inner")
        if not put(d, x, y, st, ("pair", x, y)):
            return
        partner = _match(x, y)
        for p_, q_ in _merged(x, y, partner):
            node = p_ if p_ is not None else q_
            if _local(node.tag) in _HIDDEN:
                continue
            if p_ is not None and q_ is not None:
                pair(p_, q_, d + 1)
            elif p_ is not None:
                one(p_, d + 1, "l", ("one", p_, x, y, _anchor(p_, x.kids, partner), "l"))
            else:
                one(q_, d + 1, "r", ("one", q_, y, x, _anchor(q_, y.kids, partner), "r"))
            if trunc[0]:
                return

    if a.tag != b.tag:
        one(a, 0, "l", None)
        one(b, 0, "r", None)
    else:
        pair(a, b, 0)
    counts = {k: sum(1 for r in rows if r["st"] == k) for k in ("same", "changed", "inner", "lo", "ro")}
    return {"rows": rows, "truncated": trunc[0], "counts": counts, "same_content": a.sig == b.sig, "_refs": refs}


def table_texts(a_lines: list, b_lines: list, ignore_attrs=("UUID",)) -> dict:
    res = table(*_parse_two(a_lines, b_lines, ignore_attrs)[:2])
    res.pop("_refs", None)
    return res


def copy_row(a_lines: list, b_lines: list, index: int, direction: str, ignore_attrs=("UUID",),
             expect: dict | None = None) -> dict:
    """Make row `index` of table_texts(a, b) on one side like the other: "lr" = the right takes the left.
    A row on both sides: the target element (with all inside it) is replaced by the source element. A row on one
    side only: inserted on the other side after the nearest matched sibling, or removed from its side when the
    copy goes the other way. Returns {"side", "lines"}. Raises CopyError."""
    if direction not in ("lr", "rl"):
        raise CopyError("direction must be lr or rl")
    a, b, da, db = _parse_two(a_lines, b_lines, ignore_attrs)
    res = table(a, b)
    if not 0 <= index < len(res["rows"]):
        raise CopyError("that row is gone - the table is refreshed")
    row, ref = res["rows"][index], res["_refs"][index]
    if expect and any(expect.get(k) != row.get(k) for k in ("l", "r")):
        raise CopyError("the files changed since the table was made - the table is refreshed")
    if ref is None:
        raise CopyError("the root elements differ; copy the whole file instead")
    lr = direction == "lr"
    src_d, dst_d = (da, db) if lr else (db, da)
    if ref[0] == "pair":
        x, y = ref[1], ref[2]
        if x.sig == y.sig:
            raise CopyError("this row is the same on both sides")
        sn, tn = (x, y) if lr else (y, x)
        new = _replace(src_d, dst_d, sn, tn)
    else:
        _, n, own_parent, other_parent, anch, side = ref
        if (side == "l") == lr:                   # the element is on the source side: insert it
            new = _insert(da if side == "l" else db, dst_d, n, own_parent, other_parent, anch)
        else:                                     # it is on the target side only: remove it
            new = _remove(dst_d, n)
    return {"side": "r" if lr else "l", "lines": new.decode("utf-8").split("\n")}


_MARK = {"same": "=", "inner": "~", "changed": "!", "lo": "<", "ro": ">"}
STATUS_WORDS = {"same": "Same", "changed": "Changed", "inner": "Something inside differs", "lo": "Only left",
                "ro": "Only right"}


def _name(s):
    if s is None:
        return ""
    head = s.split(" = ", 1)[0].split()
    return head[1] if len(head) > 1 and "=" not in head[1] else (head[0] if head else s)


def _shown(rows: list, only: bool) -> list:
    """Indexes of the rows to show; only = the rows that differ and the rows above them."""
    if not only:
        return list(range(len(rows)))
    return [i for i, r in enumerate(rows) if r["st"] != "same"]


def table_as_text(res: dict, width: int = 160, only: bool = False) -> str:
    """The side-by-side table as text: left | mark | right, indented like the files. Marks: = same, ~ something
    inside differs, ! changed, < only left, > only right."""
    half = max(20, (width - 5) // 2)
    cut = lambda s: s if len(s) <= half else s[: half - 1] + "…"
    out = []
    for i in _shown(res["rows"], only):
        r = res["rows"][i]
        ind = "  " * r["d"]
        lt = cut(f"{r['ll'] or '':>5} {ind}{r['l']}") if r["l"] is not None else ""
        rt = cut(f"{r['rl'] or '':>5} {ind}{r['r']}") if r["r"] is not None else ""
        out.append(f"{lt:<{half}} {_MARK[r['st']]} {rt}".rstrip())
    c = res["counts"]
    out.append(f"-- {c['changed']} changed, {c['lo']} only left, {c['ro']} only right, {c['same']} same"
               + (" (table cut short)" if res.get("truncated") else ""))
    return "\n".join(out) + "\n"


def table_as_csv(res: dict, only: bool = False) -> str:
    """The side-by-side table as CSV (Excel opens it): status, path, element, left / right value, lines."""
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["Status", "Path", "Element", "Left value", "Right value", "Left line", "Right line"])
    path: list = []
    keep = set(_shown(res["rows"], only))
    val = lambda s: s.split(" = ", 1)[1] if s and " = " in s else ""
    for i, r in enumerate(res["rows"]):
        del path[r["d"]:]
        path.append(_name(r["l"] if r["l"] is not None else r["r"]))
        if i in keep:
            w.writerow([STATUS_WORDS[r["st"]], "/" + "/".join(path), (r["l"] or r["r"]).split(" ")[0], val(r["l"]),
                        val(r["r"]), r["ll"] or "", r["rl"] or ""])
    return buf.getvalue()


def table_files(lpath: str, rpath: str, ignore_attrs=("UUID",)) -> dict:
    for p in (lpath, rpath):
        if os.path.getsize(p) > XML_LIMIT:
            raise XmlError(f"{os.path.basename(p)} is bigger than {XML_LIMIT // (1024 * 1024)} MB")
    with open(lpath, "rb") as f:
        a = parse(f.read(), ignore_attrs)
    with open(rpath, "rb") as f:
        b = parse(f.read(), ignore_attrs)
    res = table(a, b)
    res.pop("_refs", None)
    return res


def as_text(res: dict) -> str:
    """The changes as plain lines (command line)."""
    lines = []
    sign = {"changed": "~", "added": "+", "removed": "-"}
    for c in res["changes"]:
        at = c["where"] + (f"  {c['what']}" if c["what"] else "")
        if c["kind"] == "changed":
            lines.append(f"~ {at}: {c['left']!r} -> {c['right']!r}  (lines {c['ll']} / {c['rl']})")
        else:
            v = c["right"] if c["kind"] == "added" else c["left"]
            ln = c["rl"] if c["kind"] == "added" else c["ll"]
            lines.append(f"{sign[c['kind']]} {at}: {v!r}  (line {ln})")
    if res.get("truncated"):
        lines.append(f"... stopped after {MAX_CHANGES} changes")
    return "\n".join(lines) + ("\n" if lines else "")
