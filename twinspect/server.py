"""The Twinspect window: a local web server (standard library only) and the page in web/.

Only 127.0.0.1 is served. Every /api call must carry the token written into the page at start (header
X-Twinspect-Token) and a local Host header, so no other web page in the browser can drive the file operations.
"""
from __future__ import annotations

import json
import os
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
from . import ops, report, textdiff, textio, xmlcompare
from .rules import TEXT_PRESETS, Rules, DEFAULT_EXCLUDES
from .sessions import Sessions
from .version import FULL, PRODUCT


def web_dir() -> str:
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "twinspect", "web")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")


TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css",
         ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json"}


class App:
    """What one running window holds."""

    def __init__(self, left: str = "", right: str = "", home: str | None = None):
        self.token = secrets.token_urlsafe(24)
        self.start = {"left": left, "right": right}
        self.comparer = F.Comparer()
        self.home = home or ops.home_dir()
        self.journal = ops.Journal(self.home)
        self.sessions = Sessions(self.home)
        self.lock = threading.Lock()          # file operations one at a time
        self.last_ping = 0.0                  # the page pings; the server ends a while after the window closes

    # ------------------------------------------------------------------------------------------- routes
    def api(self, route: str, a: dict):
        fn = getattr(self, "r_" + route.replace("/", "_"), None)
        if fn is None:
            raise KeyError(route)
        return fn(a)

    def r_version(self, a):
        return {"product": PRODUCT, "version": FULL, "home": self.home, "default_excludes": DEFAULT_EXCLUDES,
                "filters": F.FILTERS, "start": self.start, "rules": Rules().to_dict(), "os": os.name,
                "text_presets": {k: list(v) for k, v in TEXT_PRESETS.items()}}

    def r_ping(self, a):
        import time
        self.last_ping = time.time()
        return {"ok": True}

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
        if not os.path.isfile(path):
            return {"path": path, "lines": [], "exists": False, "binary": False, "eol": "\n", "encoding": "utf-8",
                    "final_newline": True, "mtime": None, "size": 0}
        t = textio.read_text(path)
        t.update({"path": os.path.abspath(path), "exists": True, "mtime": os.path.getmtime(path),
                  "eol_name": textio.eol_name(t["eol"])})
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
            try:
                st = os.stat(q)
                out[p] = {"exists": os.path.isfile(q), "mtime": st.st_mtime, "size": st.st_size}
            except OSError:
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

    def r_pick(self, a):
        return pick(a.get("kind") or "folder", _clean(a.get("start")), a.get("title") or "")

    def r_open(self, a):
        p = _clean(a.get("path"))
        if not os.path.exists(p):
            raise FileNotFoundError(p)
        open_path(p)
        return {"opened": p}


def _clean(p) -> str:
    return os.path.expanduser((p or "").strip().strip('"'))


def open_path(p: str) -> None:
    if os.name == "nt":
        os.startfile(p)  # noqa: S606 - the user's own file, by their click
    elif sys.platform == "darwin":
        subprocess.Popen(["open", p])
    else:
        subprocess.Popen(["xdg-open", p], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


_DIALOG = {
    "folder": "p = fd.askdirectory(title=TITLE, initialdir=START or None, mustexist=True)",
    "file": "p = fd.askopenfilename(title=TITLE, initialdir=START or None)",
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
            if not secrets.compare_digest(self.headers.get("X-Twinspect-Token") or "", app.token):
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


def _watch(app: App, srv, idle: float = 180.0) -> None:
    """End the server when the window has stopped pinging (closed) for a while."""
    import time
    while True:
        time.sleep(5)
        if app.last_ping and time.time() - app.last_ping > idle:
            print("Window closed - stopping.", flush=True)
            srv.shutdown()
            return


def run(left: str = "", right: str = "", port: int = 8840, window: bool = True) -> int:
    app = App(left, right)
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
    return 0
