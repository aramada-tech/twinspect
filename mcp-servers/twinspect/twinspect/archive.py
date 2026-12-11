"""Zip files opened like folders (CMP-15).

A file inside a zip has a path of the form ``<path of the zip>!/<path inside>`` (``D:/x/lib.zip!/src/a.c``). Such a
path can be read (compare, text search, patch, hex) but never written: copy, delete and save refuse it.
"""
from __future__ import annotations

import os
import time
import zipfile

SEP = "!/"
EXTS = (".zip", ".jar", ".war", ".ear", ".whl", ".nupkg", ".vsix", ".apk")
MAX_MEMBER = 64 * 1024 * 1024          # a bigger member is compared by size and CRC only


class ArchiveError(Exception):
    pass


def is_archive(name: str) -> bool:
    return name.lower().endswith(EXTS)


def split(path: str):
    """(zip path, path inside) for a path into a zip, else None."""
    if not path or SEP not in path.replace("\\", "/"):
        return None
    p = path.replace("\\", "/")
    low = p.lower()
    for ext in EXTS:
        i = low.find(ext + SEP)
        if i >= 0:
            j = i + len(ext)
            outer = path[:j]
            return outer, p[j + len(SEP):]
    return None


def inside_archive(path_or_rel: str) -> bool:
    return split(path_or_rel or "") is not None


_CACHE: dict = {}


def members(zpath: str) -> dict:
    """inner path -> {"size", "mtime", "crc", "dir"} (folders implied by file paths included)."""
    try:
        st = os.stat(zpath)
    except OSError as e:
        raise ArchiveError(f"{zpath}: {e.strerror or e}") from None
    key = (os.path.abspath(zpath), st.st_size, st.st_mtime)
    got = _CACHE.get(key)
    if got is not None:
        return got
    out: dict = {}
    try:
        with zipfile.ZipFile(zpath) as z:
            for zi in z.infolist():
                name = zi.filename.replace("\\", "/").strip("/")
                if not name or any(p == ".." for p in name.split("/")):
                    continue
                try:
                    mt = time.mktime(zi.date_time + (0, 0, -1))
                except (OverflowError, ValueError):
                    mt = 0.0
                parts = name.split("/")
                for i in range(1, len(parts)):
                    d = "/".join(parts[:i])
                    out.setdefault(d, {"size": 0, "mtime": mt, "crc": 0, "dir": True})
                if zi.is_dir():
                    out.setdefault(name, {"size": 0, "mtime": mt, "crc": 0, "dir": True})
                else:
                    out[name] = {"size": zi.file_size, "mtime": mt, "crc": zi.CRC, "dir": False}
    except (zipfile.BadZipFile, OSError, RuntimeError, NotImplementedError) as e:
        raise ArchiveError(f"{os.path.basename(zpath)}: not a readable zip ({e})") from None
    if len(_CACHE) > 64:
        _CACHE.clear()
    _CACHE[key] = out
    return out


def children(zpath: str, inner_dir: str = "") -> dict:
    """name -> info for one folder level inside the zip."""
    pre = inner_dir.strip("/") + "/" if inner_dir.strip("/") else ""
    out = {}
    for p, info in members(zpath).items():
        if p.startswith(pre) and "/" not in p[len(pre):] and p != inner_dir.strip("/"):
            out[p[len(pre):]] = info
    return out


def read(path: str, limit: int | None = None) -> bytes:
    sp = split(path)
    if not sp:
        with open(path, "rb") as f:
            return f.read() if limit is None else f.read(limit)
    zpath, inner = sp
    try:
        with zipfile.ZipFile(zpath) as z, z.open(inner) as f:
            return f.read() if limit is None else f.read(limit)
    except KeyError:
        raise FileNotFoundError(path) from None
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as e:
        raise ArchiveError(f"{os.path.basename(zpath)}: {e}") from None


def stat(path: str):
    """{"size", "mtime"} of a file or of a file inside a zip; None when it is not there."""
    sp = split(path)
    if not sp:
        try:
            st = os.stat(path)
        except OSError:
            return None
        return {"size": st.st_size, "mtime": st.st_mtime, "dir": os.path.isdir(path)}
    try:
        info = members(sp[0]).get(sp[1].strip("/"))
    except ArchiveError:
        return None
    return dict(info) if info else None


def is_file(path: str) -> bool:
    s = stat(path)
    return bool(s) and not s.get("dir")
