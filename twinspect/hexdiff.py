"""Binary files byte by byte (DIF-15): the bytes of both files at an offset, and where the next difference is.

Bytes are compared at the same offset (no shifting): what one file has past the other's end differs."""
from __future__ import annotations

from . import archive

BLOCK = 1 << 20
MAX_CHUNK = 64 * 1024


class _Reader:
    """Reads ranges of a file or of a file inside a zip (a zip member is read whole once)."""

    def __init__(self, path: str):
        self.path = path
        self.size = (archive.stat(path) or {}).get("size", 0) if path else 0
        self._data = archive.read(path) if path and archive.inside_archive(path) else None

    def get(self, off: int, n: int) -> bytes:
        if not self.path or off >= self.size:
            return b""
        if self._data is not None:
            return self._data[off:off + n]
        with open(self.path, "rb") as f:
            f.seek(off)
            return f.read(n)


def chunk(lpath: str, rpath: str, offset: int, length: int = 4096) -> dict:
    """{"offset", "l", "r" (hex text), "lsize", "rsize"}."""
    offset, length = max(0, int(offset)), max(0, min(int(length), MAX_CHUNK))
    a, b = _Reader(lpath), _Reader(rpath)
    return {"offset": offset, "l": a.get(offset, length).hex(), "r": b.get(offset, length).hex(),
            "lsize": a.size, "rsize": b.size}


def _first_diff(x: bytes, y: bytes) -> int:
    """Index of the first differing byte of two equal-length blocks, or -1."""
    if x == y:
        return -1
    lo, hi = 0, len(x)
    while hi - lo > 64:                              # halve until small, then walk
        mid = (lo + hi) // 2
        if x[lo:mid] != y[lo:mid]:
            hi = mid
        else:
            lo = mid
    for i in range(lo, hi):
        if x[i] != y[i]:
            return i
    return -1


def _last_diff(x: bytes, y: bytes) -> int:
    if x == y:
        return -1
    lo, hi = 0, len(x)
    while hi - lo > 64:
        mid = (lo + hi) // 2
        if x[mid:hi] != y[mid:hi]:
            lo = mid
        else:
            hi = mid
    for i in range(hi - 1, lo - 1, -1):
        if x[i] != y[i]:
            return i
    return -1


def next_diff(lpath: str, rpath: str, offset: int, direction: int = 1) -> dict:
    """{"at": byte offset of the next (direction 1, from offset on) or previous (-1, before offset) difference, or
    None, "end": the run of differing bytes ends before this offset (at most 64 KB looked at)}."""
    a, b = _Reader(lpath), _Reader(rpath)
    common, longest = min(a.size, b.size), max(a.size, b.size)
    offset = max(0, int(offset))
    at = None
    if direction >= 0:
        pos = offset
        while pos < common:
            n = min(BLOCK, common - pos)
            i = _first_diff(a.get(pos, n), b.get(pos, n))
            if i >= 0:
                at = pos + i
                break
            pos += n
        if at is None and longest > common and offset < longest:
            at = max(offset, common)
    else:
        if longest > common and offset > common:
            at = common
        if at is None:
            end = min(offset, common)
            while end > 0:
                n = min(BLOCK, end)
                i = _last_diff(a.get(end - n, n), b.get(end - n, n))
                if i >= 0:
                    at = end - n + i
                    break
                end -= n
            if at is not None:                           # go back to the start of that run
                while at > 0:
                    s = max(0, at - 4096)
                    x, y = a.get(s, at - s), b.get(s, at - s)
                    j = len(x) - 1
                    while j >= 0 and x[j] != y[j]:
                        j -= 1
                    if j >= 0:
                        at = s + j + 1
                        break
                    at = s
    if at is None:
        return {"at": None, "end": None, "lsize": a.size, "rsize": b.size}
    end = at
    if at >= common:
        end = longest
    else:
        n = min(MAX_CHUNK, common - at)
        x, y = a.get(at, n), b.get(at, n)
        j = 0
        while j < len(x) and x[j] != y[j]:
            j += 1
        end = at + j
    return {"at": at, "end": end, "lsize": a.size, "rsize": b.size}


def summary(lpath: str, rpath: str, limit: int = 256 * 1024 * 1024) -> dict:
    """How many bytes differ (looked at up to `limit` bytes) and where the first difference is."""
    a, b = _Reader(lpath), _Reader(rpath)
    common = min(a.size, b.size, limit)
    pos, first, ndiff = 0, None, 0
    while pos < common:
        n = min(BLOCK, common - pos)
        x, y = a.get(pos, n), b.get(pos, n)
        if x != y:
            i = _first_diff(x, y)
            if first is None:
                first = pos + i
            ndiff += sum(1 for p, q in zip(x, y) if p != q)
        pos += n
    extra = abs(a.size - b.size)
    if first is None and extra:
        first = min(a.size, b.size)
    return {"first": first, "differing_bytes": ndiff + extra, "lsize": a.size, "rsize": b.size,
            "complete": max(a.size, b.size) <= limit}
