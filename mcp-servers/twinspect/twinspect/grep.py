"""Search for a text inside the files of a folder comparison, on both sides (SRCH-01).

The page sends the pairs of files it shows (relative paths); each file is read once, binary files and files over
MAX_BYTES are left out, and for each pair the number of lines that hold the text on each side and the first such
line are returned. Bounded by file count and time, so a big tree answers instead of hanging.
"""
from __future__ import annotations

import os
import re
import time

from . import textio

MAX_FILES = 50000
MAX_BYTES = 32 * 1024 * 1024
SECONDS = 30.0


def _matcher(text: str, case: bool, regex: bool, word: bool):
    pat = text if regex else re.escape(text)
    if word:
        pat = r"(?<!\w)(?:" + pat + r")(?!\w)"
    return re.compile(pat, 0 if case else re.IGNORECASE)


def _hits(path: str, rx) -> tuple[int, int, str]:
    """(lines holding the text, first such line 1-based or 0, that line) - (0, 0, "") when unreadable or binary."""
    from . import archive
    try:
        st = archive.stat(path)
        if not st or st["size"] > MAX_BYTES:
            return -1, 0, ""
        data = archive.read(path)                       # a file, or a file inside a zip (CMP-15)
    except (OSError, archive.ArchiveError):
        return -1, 0, ""
    if textio.is_binary(data[:8192]):
        return -1, 0, ""
    text, _ = textio.decode(data)
    n, first, line = 0, 0, ""
    for i, ln in enumerate(text.splitlines(), 1):
        if rx.search(ln):
            n += 1
            if not first:
                first, line = i, ln.strip()[:200]
    return n, first, line


def search(left: str, right: str, pairs: list, text: str, case: bool = False, regex: bool = False,
           word: bool = False, seconds: float = SECONDS) -> dict:
    """pairs = [[left rel or None, right rel or None], ...]. Returns {hits: {index: {l, r, ll, rl, line}},
    files, skipped, took, truncated}; l / r = lines holding the text on that side (-1 = not read)."""
    if not text:
        raise ValueError("nothing to search for")
    try:
        rx = _matcher(text, case, regex, word)
    except re.error as e:
        raise ValueError(f"not a valid pattern: {e}") from None
    t0 = time.monotonic()
    hits, files, skipped, trunc = {}, 0, 0, False
    for i, (lr, rr) in enumerate(pairs[:MAX_FILES]):
        if time.monotonic() - t0 > seconds:
            trunc = True
            break
        got = {}
        for side, root, rel in (("l", left, lr), ("r", right, rr)):
            if not rel:
                continue
            path = os.path.realpath(os.path.join(root, rel))
            base = os.path.realpath(root)
            try:
                inside = not os.path.isabs(rel) and os.path.commonpath([path, base]) == base
            except ValueError:                                                   # another drive (Windows)
                inside = False
            if not inside:                                                       # only inside the roots
                continue
            files += 1
            n, first, line = _hits(path, rx)
            if n < 0:
                skipped += 1
            elif n:
                got[side], got[side + "l"] = n, first
                got.setdefault("line", line)
        if got:
            hits[i] = got
    return {"hits": hits, "files": files, "skipped": skipped, "took": round(time.monotonic() - t0, 2),
            "truncated": trunc or len(pairs) > MAX_FILES}
