"""The Twinspect window: a local web server (standard library only) and the page in web/.

Only 127.0.0.1 is served. Every /api call must carry the token written into the page at start (header
X-Twinspect-Token) and a local Host header, so no other web page in the browser can drive the file operations.
"""
from __future__ import annotations

import json
import base64
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
import traceback
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import folders as F
from . import archive, hexdiff, ops, patch, report, tablediff, textdiff, textio, xmlcompare
from .rules import TEXT_PRESETS, Rules, DEFAULT_EXCLUDES, OLD_DEFAULT_EXCLUDES
from .sessions import Sessions
from .version import FULL, PRODUCT


def web_dir() -> str:
    """The window's page: studio/web of the extension (or of the packed exe)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "studio", "web")
    repo = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    return os.path.join(repo, "studio", "web")


TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".mjs": "text/javascript; charset=utf-8", ".css": "text/css",
         ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json"}


class App:
    """What one running window holds."""

    def __init__(self, left: str = "", right: str = "", home: str | None = None, merge: dict | None = None):
        self.token = secrets.token_urlsafe(24)
        self.start = {"left": left, "right": right, "merge": merge}
        self.merge_state: dict | None = None  # the merge window's last save (MRG-03: the exit code for git)
        self.comparer = F.Comparer()
        self.home = home or ops.home_dir()
        self.journal = ops.Journal(self.home)
        self.sessions = Sessions(self.home)
        self.lock = threading.Lock()          # file operations one at a time
        self.last_ping = 0.0                  # the page pings; the server ends a while after the window closes
        self.pages = {}                       # page id -> last ping; a closing page says bye (UI-20)
        self.bye_at = 0.0

    # ------------------------------------------------------------------------------------------- routes
    def api(self, route: str, a: dict):
        fn = getattr(self, "r_" + route.replace("/", "_"), None)
        if fn is None:
            raise KeyError(route)
        return fn(a)

    def r_version(self, a):
        return {"product": PRODUCT, "version": FULL, "home": self.home, "default_excludes": DEFAULT_EXCLUDES,
                "filters": F.FILTERS, "start": self.start, "rules": Rules().to_dict(), "old_default_excludes": OLD_DEFAULT_EXCLUDES, "os": os.name,
                "text_presets": {k: list(v) for k, v in TEXT_PRESETS.items()}}

    def r_ping(self, a):
        import time
        self.last_ping = time.time()
        if a.get("page"):
            self.pages[str(a["page"])] = self.last_ping
        return {"ok": True}

    def r_bye(self, a):
        """The window is closing (UI-20): forget the page; with no page left the server ends in a few seconds."""
        import time
        self.pages.pop(str(a.get("page") or ""), None)
        self.bye_at = time.time()
        return {"ok": True}

    def should_stop(self, now: float, grace: float = 3.0, idle: float = 90.0) -> bool:
        """Stop a few seconds after the last open page said bye (a reload pings again first), or when no page has
        pinged for `idle` seconds (closed without a bye, or the browser died)."""
        live = {k: t for k, t in self.pages.items() if now - t <= idle}
        if self.bye_at and not live and now - self.bye_at >= grace and self.last_ping <= self.bye_at:
            return True
        return bool(self.last_ping) and now - self.last_ping > idle

    def r_exists(self, a):
        p = (a.get("path") or "").strip().strip('"')
        return {"path": p, "kind": "dir" if os.path.isdir(p) else "file" if os.path.isfile(p) else "none"}

    def r_compare(self, a):
        left, right = _clean(a.get("left")), _clean(a.get("right"))
        res = F.compare(left, right, Rules.from_dict(a.get("rules")), a.get("structure") or "tree", self.comparer)
        try:
            self.sessions.touch(res["left"], res["right"])
        except OSError:
            pass
        return res

    def _side(self, path: str) -> dict:
        path = _clean(path)
        if not path:
            return {"path": "", "lines": [], "exists": False, "binary": False, "eol": "\n", "encoding": "utf-8",
                    "final_newline": True, "mtime": None, "size": 0}
        st = archive.stat(path)
        if not st or st.get("dir"):
            return {"path": path, "lines": [], "exists": False, "binary": False, "eol": "\n", "encoding": "utf-8",
                    "final_newline": True, "mtime": None, "size": 0}
        t = textio.read_text(path)
        zipped = archive.inside_archive(path)
        t.update({"path": path if zipped else os.path.abspath(path), "exists": True, "mtime": st["mtime"],
                  "eol_name": textio.eol_name(t["eol"]), "readonly": zipped or bool(t.get("document"))})
        return t

    def r_filediff(self, a):
        rules = Rules.from_dict(a.get("rules"))
        L, R = self._side(a.get("left")), self._side(a.get("right"))
        out = {"left": L, "right": R}
        if L["binary"] or R["binary"]:
            same = (L["exists"] and R["exists"] and L["size"] == R["size"]
                    and F.Comparer._bytes_equal(L["path"], R["path"]))
            out["binary"] = {"same": same, "too_big": L.get("too_big") or R.get("too_big")}
            out["diff"] = {"rows": [], "hunks": [], "stats": {}}
            return out
        out["diff"] = textdiff.diff(L["lines"], R["lines"], rules, a.get("left") or a.get("right"))
        return out

    def r_xmldiff(self, a):
        rules = Rules.from_dict(a.get("rules"))
        if a.get("a") is not None and a.get("b") is not None:          # the texts in the window, edits included
            try:
                return xmlcompare.compare_texts(a["a"], a["b"], rules.xml_ignore_attrs)
            except xmlcompare.XmlError as e:
                return {"error": str(e)}
        lp, rp = _clean(a.get("left")), _clean(a.get("right"))
        if not (lp and rp and os.path.isfile(lp) and os.path.isfile(rp)):
            return {"error": "Both files must exist for a structure compare."}
        try:
            return xmlcompare.compare_files(lp, rp, rules.xml_ignore_attrs)
        except (xmlcompare.XmlError, OSError) as e:
            return {"error": str(e)}

    def r_xmltable(self, a):
        """Both XML texts side by side, aligned by element (XML-07)."""
        rules = Rules.from_dict(a.get("rules"))
        try:
            return xmlcompare.table_texts(a.get("a") or [], a.get("b") or [], rules.xml_ignore_attrs)
        except xmlcompare.XmlError as e:
            return {"error": str(e)}

    def r_xmlcopyrow(self, a):
        rules = Rules.from_dict(a.get("rules"))
        try:
            return xmlcompare.copy_row(a.get("a") or [], a.get("b") or [], int(a.get("index", -1)), a.get("dir") or "",
                                       rules.xml_ignore_attrs, a.get("expect"))
        except (xmlcompare.XmlError, xmlcompare.CopyError) as e:
            return {"error": str(e)}

    def r_xmlcopy(self, a):
        rules = Rules.from_dict(a.get("rules"))
        try:
            return xmlcompare.copy_change(a.get("a") or [], a.get("b") or [], int(a.get("index", -1)),
                                          a.get("dir") or "", rules.xml_ignore_attrs, a.get("expect"))
        except (xmlcompare.XmlError, xmlcompare.CopyError) as e:
            return {"error": str(e)}

    def r_rediff(self, a):
        return textdiff.diff(a.get("a") or [], a.get("b") or [], Rules.from_dict(a.get("rules")), a.get("name"))

    def r_stat(self, a):
        """The time and size of the files open in tabs, so the window sees a change made elsewhere (UI-11)."""
        out = {}
        for p in (a.get("paths") or [])[:200]:
            if not isinstance(p, str) or not p:
                continue
            q = _clean(p)
            st = archive.stat(q)
            if st:
                out[p] = {"exists": not st.get("dir"), "mtime": st["mtime"], "size": st["size"]}
            else:
                out[p] = {"exists": False, "mtime": None, "size": None}
        return out

    def r_save(self, a):
        with self.lock:
            return ops.save_text(_clean(a["path"]), list(a.get("lines") or []), textio.eol_of(a.get("eol") or "LF"),
                                 a.get("encoding") or "utf-8", bool(a.get("final_newline", True)), self.journal,
                                 a.get("expect_mtime"))

    def r_copy(self, a):
        with self.lock:
            return ops.copy(_clean(a["left"]), _clean(a["right"]), a.get("items") or [], a.get("direction"),
                            Rules.from_dict(a.get("rules")), self.journal)

    def r_delete(self, a):
        with self.lock:
            return ops.delete(_clean(a["root"]), a.get("rels") or [], a.get("side") or "", self.journal)

    def r_undo(self, a):
        with self.lock:
            return self.journal.undo(a.get("id"))

    def r_history(self, a):
        return {"ops": self.journal.history()}

    def r_sessions(self, a):
        return self.sessions.all()

    def r_remember(self, a):
        """Two files the user compared, for Recent (UI-24); a file opened from a folder compare is not sent here."""
        left, right = _clean(a.get("left")), _clean(a.get("right"))
        table = all(os.path.splitext(p)[1].lower() in TABLE_EXT for p in (left, right))
        try:
            self.sessions.touch(left, right, "table" if table else "file")
        except OSError:
            pass
        return {"kind": "table" if table else "file"}

    def r_session_save(self, a):
        return self.sessions.save(a.get("name"), _clean(a.get("left")), _clean(a.get("right")), a.get("rules"),
                                  a.get("view"))

    def r_session_delete(self, a):
        return {"deleted": self.sessions.delete(a.get("name"))}

    def r_report(self, a):
        res = F.compare(_clean(a["left"]), _clean(a["right"]), Rules.from_dict(a.get("rules")),
                        a.get("structure") or "tree", self.comparer)
        return {"html": report.page(res, a.get("filter") or "diffs", bool(a.get("with_diffs", True)))}

    def r_locate(self, a):
        """Where does a folder or file dropped on the window live? (UI-10) Found by name near the folders on
        screen, the recent and saved comparisons and the home folder, kept only when its contents match."""
        from . import locate as LOC
        near = [_clean(x) for x in (a.get("near") or []) if isinstance(x, str)]
        try:
            d = self.sessions.all()
            near += [s.get(k) or "" for s in (d.get("recent") or []) + (d.get("saved") or []) for k in ("left", "right")]
        except (OSError, ValueError, AttributeError):
            pass
        return {"found": LOC.locate(a.get("name") or "", a.get("kind") or "", a.get("fp") or {}, near)}

    def r_grep(self, a):
        """Text inside the files of a folder comparison (SRCH-01)."""
        from . import grep as G
        pairs = [[(p[0] or None) if len(p) > 0 else None, (p[1] or None) if len(p) > 1 else None]
                 for p in (a.get("pairs") or []) if isinstance(p, list)]
        try:
            return G.search(_clean(a.get("left")), _clean(a.get("right")), pairs, str(a.get("text") or ""),
                            bool(a.get("case")), bool(a.get("regex")), bool(a.get("word")))
        except ValueError as e:
            return {"error": str(e)}

    # ---------------------------------------------------------------- patch, hex, table, sync, editor
    def r_patch(self, a):
        """A unified diff of a file pair, or of every differing file of a folder compare (DIF-14)."""
        ctx = int(a.get("context", 3) or 0)
        if a.get("kind") == "folder":
            res = F.compare(_clean(a["left"]), _clean(a["right"]), Rules.from_dict(a.get("rules")),
                            a.get("structure") or "tree", self.comparer)
            return patch.folder_patch(res, a.get("rules"), ctx)
        lp, rp = _clean(a.get("left")), _clean(a.get("right"))
        return {"text": patch.file_patch(lp, rp, a.get("lname"), a.get("rname"), ctx), "files": 1}

    def r_hex(self, a):
        return hexdiff.chunk(_clean(a.get("left")), _clean(a.get("right")), a.get("offset", 0), a.get("length", 4096))

    def r_hexnext(self, a):
        return hexdiff.next_diff(_clean(a.get("left")), _clean(a.get("right")), a.get("offset", 0), int(a.get("dir", 1)))

    def r_image(self, a):
        """Two pictures (IMG-01) or PDFs (PDF-01) as the page needs them: each side as a data URL, with its size."""
        out = {}
        for side in ("left", "right"):
            p = _clean(a.get(side))
            ext = os.path.splitext(p)[1].lower()
            st = archive.stat(p) if p else None
            if not st or st.get("dir"):
                out[side] = {"exists": False}
                continue
            if ext not in RAW_TYPES:
                raise ValueError(f"not a picture or a PDF: {p}")
            if st["size"] > IMAGE_LIMIT:
                out[side] = {"exists": True, "size": st["size"], "too_big": True}
                continue
            data = archive.read(p)
            out[side] = {"exists": True, "size": len(data), "type": RAW_TYPES[ext],
                         "url": f"data:{RAW_TYPES[ext]};base64," + base64.b64encode(data).decode("ascii")}
        return out

    def r_merge3(self, a):
        """Three files merged (MRG-01): the chunks in order, each same / left / right / both / conflict."""
        from . import merge3
        out = merge3.load(_clean(a.get("base")), _clean(a.get("left")), _clean(a.get("right")))
        out["choices"] = list(merge3.CHOICES)
        return out

    def r_compare3(self, a):
        """Three folders against their ancestor (MRG-04)."""
        from . import folders3
        return folders3.compare(_clean(a.get("base")), _clean(a.get("left")), _clean(a.get("right")), Rules.from_dict(a.get("rules")))

    def r_bringright(self, a):
        """The right's changes into the left; clean text conflicts merged (MRG-04). Undo through History."""
        from . import folders3
        with self.lock:
            return folders3.bring_right(_clean(a.get("base")), _clean(a.get("left")), _clean(a.get("right")),
                                        Rules.from_dict(a.get("rules")), self.journal, a.get("merge_clean", True) is not False)

    def r_mergesave(self, a):
        """The merge result written (MRG-02); `open` = conflicts still open (written with markers)."""
        path = _clean(a.get("path"))
        if not path:
            raise ValueError("Where should the result go? Give the output file.")
        with self.lock:
            done = ops.save_text(path, list(a.get("lines") or []), textio.eol_of(a.get("eol") or "LF"),
                                 a.get("encoding") or "utf-8", bool(a.get("final_newline", True)), self.journal)
        self.merge_state = {"path": done["path"], "open": int(a.get("open") or 0)}
        return done

    def r_hexsummary(self, a):
        return hexdiff.summary(_clean(a.get("left")), _clean(a.get("right")))

    def r_table(self, a):
        """Two tables (CSV / Excel) compared row by row (TBL-01)."""
        try:
            return tablediff.compare_files(_clean(a.get("left")), _clean(a.get("right")), a.get("keys") or None,
                                           a.get("opts") or {}, a.get("lsheet"), a.get("rsheet"), a.get("delimiter"),
                                           a.get("header", True) is not False)
        except tablediff.TableError as e:
            return {"error": str(e)}

    def r_workbook(self, a):
        """Two Excel workbooks as one session, a tab per sheet (TBL-02)."""
        try:
            return tablediff.workbook(_clean(a.get("left")), _clean(a.get("right")), a.get("opts") or {},
                                      a.get("header", True) is not False)
        except tablediff.TableError as e:
            return {"error": str(e)}

    def r_tablecsv(self, a):
        res = self.r_table(a)
        if res.get("error"):
            return res
        return {"csv": tablediff.to_csv(res)}

    def r_syncplan(self, a):
        """What a sync would copy and delete (OPS-08); nothing is changed."""
        rules = Rules.from_dict(a.get("rules"))
        res = F.compare(_clean(a["left"]), _clean(a["right"]), rules, a.get("structure") or "tree", self.comparer)
        out = ops.sync_plan(res["root"], a.get("mode") or "", rules)
        out.update({"left": res["left"], "right": res["right"]})
        return out

    def r_sync(self, a):
        with self.lock:
            return ops.sync(_clean(a["left"]), _clean(a["right"]), a.get("actions") or [], Rules.from_dict(a.get("rules")),
                            self.journal, a.get("title") or "Sync")

    def r_reveal(self, a):
        """Show a file in its folder (Explorer / Finder / the file manager) (UI-17)."""
        p = _clean(a.get("path"))
        sp = archive.split(p)
        if sp:
            p = sp[0]
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        reveal(p)
        return {"shown": p}

    def r_edit(self, a):
        """Open a file in the user's editor, at a line when the editor takes one (UI-17)."""
        p = self._real(_clean(a.get("path")))
        cmd = editor_cmd(a.get("editor") or "", p, a.get("line"))
        if not cmd:
            open_path(p)
            return {"opened": p, "with": "its program"}
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)  # noqa: S603 - the user's editor
        except OSError as e:
            return {"error": f"The editor could not be started: {cmd[0]} ({e.strerror or e}). Check Tools ▸ Editor."}
        return {"opened": p, "with": cmd[0]}

    def _real(self, p: str) -> str:
        """A file inside a zip is copied out (read only) so a program can open it."""
        sp = archive.split(p)
        if not sp:
            if not os.path.exists(p):
                raise FileNotFoundError(p)
            return p
        import hashlib
        import stat as _st
        d = os.path.join(self.home, "from_zip", hashlib.sha1(p.encode("utf-8")).hexdigest()[:12])
        os.makedirs(d, exist_ok=True)
        out = os.path.join(d, os.path.basename(sp[1]) or "file")
        if os.path.exists(out):
            os.chmod(out, _st.S_IWRITE | _st.S_IREAD)
        with open(out, "wb") as f:
            f.write(archive.read(p))
        os.chmod(out, _st.S_IREAD)
        return out

    def r_pick(self, a):
        return pick(a.get("kind") or "folder", _clean(a.get("start")), a.get("title") or "")

    def r_open(self, a):
        p = self._real(_clean(a.get("path")))
        open_path(p)
        return {"opened": p}


TABLE_EXT = (".xlsx", ".xlsm", ".csv", ".tsv", ".tab")
IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
               ".bmp": "image/bmp", ".webp": "image/webp", ".ico": "image/x-icon"}
IMAGE_LIMIT = 40 * 1024 * 1024
RAW_TYPES = dict(IMAGE_TYPES, **{".pdf": "application/pdf"})        # handed to the page as they are (IMG-01, PDF-01)


def _clean(p) -> str:
    return os.path.expanduser((p or "").strip().strip('"'))


def open_path(p: str) -> None:
    if os.name == "nt":
        os.startfile(p)  # noqa: S606 - the user's own file, by their click
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def reveal(p: str) -> None:
    if os.name == "nt":
        subprocess.Popen(f'explorer /select,"{os.path.normpath(p)}"')  # noqa: S602,S607 - shows the user's own file
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-R", p])
    else:
        subprocess.Popen(["xdg-open", p if os.path.isdir(p) else os.path.dirname(p)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def editor_cmd(editor: str, path: str, line=None) -> list | None:
    """The command that opens path in the editor; None = the file's own program. `editor` is a program (VS Code,
    Notepad++, Sublime, Vim... get their own line option) or a command with {path} and {line}."""
    import shlex
    ed = (editor or "").strip()
    if not ed:
        return None
    try:
        line = int(line) if line not in (None, "") else None
    except (TypeError, ValueError):
        line = None
    if "{path}" in ed:
        parts = shlex.split(ed, posix=os.name != "nt")
        parts = [x.strip('"') if os.name == "nt" else x for x in parts]
        return [x.replace("{path}", path).replace("{line}", str(line or 1)) for x in parts]
    prog = ed.strip('"')
    base = re.split(r"[\\/]", prog)[-1].lower()
    base = base[:-4] if base.endswith((".exe", ".cmd", ".bat")) else base
    if not line:
        return [prog, path]
    if base in ("code", "code-insiders", "codium", "cursor"):
        return [prog, "-g", f"{path}:{line}"]
    if base in ("notepad++",):
        return [prog, f"-n{line}", path]
    if base in ("subl", "sublime_text", "zed"):
        return [prog, f"{path}:{line}"]
    if base in ("vim", "gvim", "nvim", "nano", "emacs", "micro", "kate", "gedit"):
        return [prog, f"+{line}", path]
    if base in ("idea", "idea64", "pycharm", "pycharm64", "clion", "clion64"):
        return [prog, "--line", str(line), path]
    return [prog, path]


_DIALOG = {
    "folder": "p = fd.askdirectory(title=TITLE, initialdir=START or None, mustexist=True)",
    "file": "p = fd.askopenfilename(title=TITLE, initialdir=START or None)",
    "table": "p = fd.askopenfilename(title=TITLE, initialdir=START or None, filetypes=[('Excel and tables', "
             "'*.xlsx *.xlsm *.csv *.tsv *.tab'), ('All files', '*.*')])",
}


def pick(kind: str, start: str = "", title: str = "") -> dict:
    """A native dialog (Tk, in its own process, so the server never waits on it)."""
    body = _DIALOG.get(kind)
    if not body:
        return {"path": "", "error": f"Unknown dialog '{kind}'."}
    if start and os.path.isfile(start):
        start = os.path.dirname(start)
    code = ("import tkinter as tk, tkinter.filedialog as fd, sys\nTITLE, START = sys.argv[1], sys.argv[2]\n"
            "r = tk.Tk(); r.withdraw(); r.attributes('-topmost', True)\n" + body + "\nprint(p or '')\n")
    try:
        r = subprocess.run([sys.executable, "-c", code, title or "Choose a folder", start or ""],
                           capture_output=True, text=True, timeout=1800)
        path = (r.stdout or "").strip()
        if r.returncode != 0 and not path:
            return {"path": "", "error": "No folder dialog on this machine - type or paste the path."}
        return {"path": os.path.normpath(path) if path else ""}
    except Exception as e:  # noqa: BLE001
        return {"path": "", "error": f"No folder dialog: {e}"}


def make_handler(app: App):
    web = web_dir()

    class Handler(BaseHTTPRequestHandler):
        server_version = f"{PRODUCT}/{FULL}"

        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj, default=str).encode("utf-8"), "application/json")

        def _local_host(self) -> bool:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
            return host in ("127.0.0.1", "localhost", "::1")

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if not self._local_host():
                return self._send(403, b"forbidden", "text/plain")
            if u.path.startswith("/api/"):
                return self._api(u.path[5:], {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()})
            rel = "index.html" if u.path in ("", "/") else u.path.lstrip("/")
            f = os.path.normpath(os.path.join(web, rel))
            if not f.startswith(os.path.normpath(web) + os.sep) or not os.path.isfile(f):
                return self._send(404, b"not found", "text/plain")
            with open(f, "rb") as fh:
                body = fh.read()
            if rel == "index.html":
                body = body.replace(b"__TOKEN__", app.token.encode()).replace(b"__VERSION__", FULL.encode())
            self._send(200, body, TYPES.get(os.path.splitext(f)[1].lower(), "application/octet-stream"))

        def do_POST(self):
            if not self._local_host():
                return self._send(403, b"forbidden", "text/plain")
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._json(400, {"error": "The request is not JSON."})
            self._api(urllib.parse.urlparse(self.path).path[5:], body if isinstance(body, dict) else {})

        def _api(self, route: str, args: dict):
            given = self.headers.get("X-Twinspect-Token") or ""
            if route == "bye" and not given:          # sendBeacon carries no header: the token comes in the body (UI-20)
                given = str(args.get("token") or "")
            if not secrets.compare_digest(given, app.token):
                return self._json(403, {"error": "Not allowed (missing token). Reload the window."})
            try:
                return self._json(200, app.api(route, args))
            except KeyError as e:
                if route and not hasattr(app, "r_" + route.replace("/", "_")):
                    return self._json(404, {"error": f"Unknown route {route}"})
                return self._json(400, {"error": f"Missing value: {e}"})
            except (ops.OpError, FileNotFoundError, ValueError, PermissionError, IsADirectoryError) as e:
                return self._json(400, {"error": str(e)})
            except OSError as e:
                return self._json(400, {"error": f"{e.strerror or e}: {getattr(e, 'filename', '') or ''}"})
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                return self._json(500, {"error": f"{type(e).__name__}: {e}"})

    return Handler


def serve(app: App, port: int = 8840, tries: int = 30):
    last = None
    for p in range(port, port + tries):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), make_handler(app))
            srv.daemon_threads = True
            return srv
        except OSError as e:
            last = e
    raise OSError(f"No free port from {port}: {last}")


def app_window(url: str) -> bool:
    """Open url as an application window (Edge / Chrome --app), else in the default browser."""
    cands = []
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
                     os.environ.get("LOCALAPPDATA", "")):
            cands += [os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                      os.path.join(base, "Google", "Chrome", "Application", "chrome.exe")]
    elif sys.platform == "darwin":
        cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                  "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    else:
        cands += [shutil.which(n) or "" for n in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser")]
    for exe in cands:
        if exe and os.path.isfile(exe):
            try:
                subprocess.Popen([exe, f"--app={url}", "--window-size=1500,920"], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
                return True
            except OSError:
                continue
    return webbrowser.open(url)


def _watch(app: App, srv) -> None:
    """End the server when the window closes, like a desktop program (UI-20)."""
    import time
    while True:
        time.sleep(1)
        if app.should_stop(time.time()):
            print("Window closed - stopping.", flush=True)
            srv.shutdown()
            return


def run(left: str = "", right: str = "", port: int = 8840, window: bool = True, merge: dict | None = None) -> int:
    """The window; with `merge` a three-way merge, and the exit code tells git whether it was resolved (MRG-03):
    0 when the result was saved with no conflict open, else 1."""
    app = App(left, right, merge=merge)
    srv = serve(app, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print(f"{PRODUCT} {FULL} at {url}", flush=True)
    if window:
        app_window(url)
        threading.Thread(target=_watch, args=(app, srv), daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    if merge:
        st = app.merge_state
        return 0 if st and not st["open"] else 1
    return 0
