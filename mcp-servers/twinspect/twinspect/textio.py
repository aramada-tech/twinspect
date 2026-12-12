"""Reading and writing text files without changing what the user did not touch: encoding, BOM, line endings,
final newline."""
from __future__ import annotations

import os

TEXT_LIMIT = 30 * 1024 * 1024          # bigger files are compared as bytes only
_BOMS = ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16"))


def is_binary(head: bytes) -> bool:
    if head.startswith((b"\xff\xfe", b"\xfe\xff")):
        return False
    return b"\x00" in head[:8192]


def sniff_binary(path: str) -> bool:
    from . import archive
    try:
        return is_binary(archive.read(path, 8192))
    except (OSError, archive.ArchiveError):
        return True


def decode(data: bytes) -> tuple[str, str]:
    for bom, enc in _BOMS:
        if data.startswith(bom):
            return data.decode(enc), enc
    try:
        return data.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        pass
    try:
        return data.decode("cp1252"), "cp1252"
    except UnicodeDecodeError:
        return data.decode("latin-1"), "latin-1"


def split_lines(text: str) -> tuple[list, str, bool]:
    """(lines without endings, the line ending used most, ends with a newline)."""
    crlf = text.count("\r\n")
    lf = text.count("\n") - crlf
    cr = text.count("\r") - crlf
    eol = max((crlf, "\r\n"), (lf, "\n"), (cr, "\r"))[1] if (crlf or lf or cr) else os.linesep
    t = text.replace("\r\n", "\n").replace("\r", "\n")
    final = t.endswith("\n")
    lines = t.split("\n")
    if final:
        lines.pop()
    if t == "":
        lines = []
    return lines, eol, final


def read_text(path: str) -> dict:
    """{lines, eol, encoding, final_newline, binary, size, too_big}."""
    from . import archive
    st = archive.stat(path)
    if st is None:
        raise FileNotFoundError(path)
    size = st["size"]
    if size > TEXT_LIMIT:
        return {"lines": [], "eol": "\n", "encoding": "", "final_newline": True, "binary": True, "size": size,
                "too_big": True}
    data = archive.read(path)
    from . import docs
    if docs.is_document(path):                    # DOC-01: an Office document as its text, read only
        try:
            lines = docs.text_lines(data, path)
            return {"lines": lines, "eol": "\n", "encoding": "", "final_newline": True, "binary": False,
                    "size": size, "too_big": False, "document": docs.kind(path)}
        except docs.DocError as e:
            out = from_bytes(data, size)
            out["document_error"] = str(e)
            return out
    return from_bytes(data, size)


def from_bytes(data: bytes, size: int | None = None) -> dict:
    size = len(data) if size is None else size
    if is_binary(data):
        return {"lines": [], "eol": "\n", "encoding": "", "final_newline": True, "binary": True, "size": size,
                "too_big": False}
    text, enc = decode(data)
    lines, eol, final = split_lines(text)
    return {"lines": lines, "eol": eol, "encoding": enc, "final_newline": final, "binary": False, "size": size,
            "too_big": False}


def eol_name(eol: str) -> str:
    return {"\r\n": "CRLF", "\n": "LF", "\r": "CR"}.get(eol, "LF")


def eol_of(name: str) -> str:
    return {"CRLF": "\r\n", "LF": "\n", "CR": "\r"}.get((name or "").upper(), "\n")


def encode_lines(lines: list, eol: str = "\n", encoding: str = "utf-8", final_newline: bool = True) -> bytes:
    text = eol.join(lines) + (eol if final_newline and lines else "")
    enc = encoding or "utf-8"
    if enc == "utf-16":
        return text.encode("utf-16")             # writes its own BOM
    return text.encode(enc)
