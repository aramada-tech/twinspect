"""Office documents compared as their text (DOC-01): Word (.docx .docm .dotx), PowerPoint (.pptx) and OpenDocument
text / presentation (.odt .odp) are zip files of XML, read with the standard library only. One paragraph per line;
a heading starts with '#' per level, a list item with '- ', a table row is its cells split by ' | ', each slide starts
with '--- Slide N ---'. Headers, footers and footnotes of Word follow the body under their own '--- ... ---' line.
The text is read only: saving would lose the document's layout. Old binary .doc / .ppt are not read."""
from __future__ import annotations

import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET

WORD = (".docx", ".docm", ".dotx")
POWERPOINT = (".pptx", ".pptm")
OPENDOC = (".odt", ".odp")
EXTS = WORD + POWERPOINT + OPENDOC
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
TXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
TBL = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
MAX_XML = 64 * 1024 * 1024


class DocError(Exception):
    pass


def is_document(path: str) -> bool:
    return os.path.splitext(str(path))[1].lower() in EXTS


def kind(path: str) -> str:
    e = os.path.splitext(str(path))[1].lower()
    return "Word" if e in WORD else "PowerPoint" if e in POWERPOINT else "OpenDocument" if e in OPENDOC else ""


def _xml(z: zipfile.ZipFile, name: str):
    info = z.getinfo(name)
    if info.file_size > MAX_XML:
        raise DocError(f"{name} is too big")
    return ET.fromstring(z.read(name))


# ---------------------------------------------------------------------------------------------- Word
def _w_text(p) -> str:
    out = []
    for el in p.iter():
        t = el.tag
        if t == W + "t":
            out.append(el.text or "")
        elif t == W + "tab":
            out.append("\t")
        elif t in (W + "br", W + "cr"):
            out.append(" ")
        elif t == W + "noBreakHyphen":
            out.append("-")
    return "".join(out)


def _w_par(p) -> str:
    text = _w_text(p)
    ppr = p.find(W + "pPr")
    if ppr is not None:
        st = ppr.find(W + "pStyle")
        sv = (st.get(W + "val") or "") if st is not None else ""
        m = re.match(r"(?i)^(?:heading|berschrift|titre)\s*(\d)$", sv)
        if m and text.strip():
            return "#" * int(m.group(1)) + " " + text
        if sv.lower() == "title" and text.strip():
            return "# " + text
        if ppr.find(W + "numPr") is not None and text.strip():
            return "- " + text
    return text


def _w_block(el, out: list) -> None:
    for ch in el:
        if ch.tag == W + "p":
            out.append(_w_par(ch))
        elif ch.tag == W + "tbl":
            for tr in ch.iter(W + "tr"):
                cells = [" ".join(_w_par(p) for p in tc.iter(W + "p")).strip() for tc in tr.findall(W + "tc")]
                out.append(" | ".join(cells))
        elif ch.tag in (W + "sdt", W + "sdtContent", W + "body", W + "hdr", W + "ftr", W + "footnote",
                        W + "endnote", W + "customXml"):
            _w_block(ch, out)


def _word(z: zipfile.ZipFile) -> list:
    out: list = []
    _w_block(_xml(z, "word/document.xml"), out)
    names = sorted(n for n in z.namelist() if re.match(r"word/(header|footer|footnotes|endnotes)\d*\.xml$", n))
    for n in names:
        part: list = []
        root = _xml(z, n)
        if root.tag in (W + "footnotes", W + "endnotes"):
            for fn in root:
                if fn.get(W + "type") in (None, "normal"):
                    _w_block(fn, part)
        else:
            _w_block(root, part)
        if any(x.strip() for x in part):
            out += ["", f"--- {os.path.splitext(os.path.basename(n))[0]} ---"] + part
    return out


# ---------------------------------------------------------------------------------------------- PowerPoint
def _pptx(z: zipfile.ZipFile) -> list:
    slides = sorted((n for n in z.namelist() if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                    key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
    out: list = []
    for i, n in enumerate(slides, 1):
        out.append(f"--- Slide {i} ---")
        for p in _xml(z, n).iter(A + "p"):
            t = "".join((r.text or "") if r.tag == A + "t" else "\t" if r.tag == A + "tab" else ""
                        for r in p.iter() if r.tag in (A + "t", A + "tab"))
            if t.strip():
                out.append(t)
        notes = n.replace("slides/slide", "notesSlides/notesSlide")
        if notes in z.namelist():
            txt = [t for t in ("".join(x.text or "" for x in p.iter(A + "t")) for p in _xml(z, notes).iter(A + "p"))
                   if t.strip() and not t.strip().isdigit()]
            if txt:
                out += ["  Notes:"] + ["  " + t for t in txt]
    return out


# ---------------------------------------------------------------------------------------------- OpenDocument
def _o_text(el) -> str:
    out = [el.text or ""]
    for ch in el:
        if ch.tag == TXT + "tab":
            out.append("\t")
        elif ch.tag == TXT + "s":
            out.append(" " * int(ch.get(TXT + "c") or 1))
        elif ch.tag == TXT + "line-break":
            out.append(" ")
        else:
            out.append(_o_text(ch))
        out.append(ch.tail or "")
    return "".join(out)


def _o_block(el, out: list, in_list: bool = False) -> None:
    for ch in el:
        if ch.tag == TXT + "h":
            out.append("#" * int(ch.get(TXT + "outline-level") or 1) + " " + _o_text(ch))
        elif ch.tag == TXT + "p":
            t = _o_text(ch)
            out.append(("- " + t) if in_list and t.strip() else t)
        elif ch.tag == TXT + "list":
            _o_block(ch, out, True)
        elif ch.tag == TBL + "table":
            for tr in ch.iter(TBL + "table-row"):
                out.append(" | ".join(" ".join(_o_text(p) for p in tc.iter(TXT + "p")).strip()
                                      for tc in tr.findall(TBL + "table-cell")))
        elif ch.tag.endswith("}page"):                   # a presentation's slide
            out.append(f"--- Slide {sum(1 for x in out if x.startswith('--- Slide')) + 1} ---")
            _o_block(ch, out, in_list)
        else:
            _o_block(ch, out, in_list or ch.tag == TXT + "list-item")


def _odf(z: zipfile.ZipFile) -> list:
    out: list = []
    _o_block(_xml(z, "content.xml"), out)
    return out


def text_lines(data: bytes, path: str) -> list:
    """The document's text, one paragraph per line. DocError when it is not a document of its kind."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise DocError("not a zip file - an old binary document is not read")
    with z:
        try:
            k = kind(path)
            lines = _word(z) if k == "Word" else _pptx(z) if k == "PowerPoint" else _odf(z)
        except KeyError as e:
            raise DocError(f"not a {kind(path)} document ({e.args[0]} missing)")
        except ET.ParseError as e:
            raise DocError(f"unreadable XML: {e}")
    while lines and not lines[-1].strip():
        lines.pop()
    return [ln.rstrip() for ln in lines]
