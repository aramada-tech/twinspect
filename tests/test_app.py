"""UI / SEC / CLI / RPT: the server routes, its guards, the page files, the command line and the report."""
import io
import json
import os
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from contextlib import redirect_stdout

from helpers import REPO, TmpCase, write
from twinspect import cli, report, server
from twinspect import folders as F

WEB = os.path.join(REPO, "studio", "web")


def _src(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        return f.read()


class ServerTests(TmpCase):

    def setUp(self):
        super().setUp()
        write(self.L, "a.c", "int a;\n")
        write(self.R, "a.c", "int b;\n")
        write(self.L, "only.c", "x\n")
        self.app = server.App(home=self.H)
        self.srv = server.serve(self.app, 18840)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"

    def test_ui11_stat_sees_a_change_made_elsewhere(self):
        """UI-11: the window asks for the time and size of its open files; a change or a deletion shows."""
        import os, time
        a = os.path.join(self.L, "a.c")
        _, s1 = self.call("stat", {"paths": [a, os.path.join(self.L, "none.c")]})
        self.assertTrue(s1[a]["exists"]); self.assertFalse(s1[os.path.join(self.L, "none.c")]["exists"])
        with open(a, "w") as f:
            f.write("int a = 1;\n")
        os.utime(a, (time.time() + 5, time.time() + 5))
        _, s2 = self.call("stat", {"paths": [a]})
        self.assertNotEqual((s1[a]["mtime"], s1[a]["size"]), (s2[a]["mtime"], s2[a]["size"]))
        os.remove(a)
        _, s3 = self.call("stat", {"paths": [a, 5, ""]})
        self.assertEqual(list(s3), [a]); self.assertFalse(s3[a]["exists"])

    def test_ui10_locate_route_answers_found_paths(self):
        """UI-10: /api/locate gives the places that hold what was dropped (here: none for a made-up name)."""
        st, r = self.call("locate", {"name": "no-such-folder-xyz", "kind": "dir", "fp": {"count": 0}, "near": [self.L]})
        self.assertEqual((st, r), (200, {"found": []}))

    def call(self, route, body=None, token=True, host=None):
        req = urllib.request.Request(self.base + "/api/" + route, data=json.dumps(body or {}).encode(), method="POST")
        req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("X-Twinspect-Token", self.app.token)
        if host:
            req.add_header("Host", host)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            body = e.read()
            try:
                return e.code, json.loads(body or b"{}")
            except ValueError:
                return e.code, {"text": body.decode(errors="replace")}

    def test_sec01_token_and_host(self):
        self.assertEqual(self.call("version", token=False)[0], 403)
        self.assertEqual(self.call("version", host="evil.example:80")[0], 403)
        self.assertEqual(self.call("version")[0], 200)
        with urllib.request.urlopen(self.base + "/") as r:
            page = r.read().decode()
        self.assertIn(self.app.token, page)                                    # only the page itself gets it
        self.assertEqual(self.call("nope")[0], 404)

    def test_sec02_static_files_stay_in_web(self):
        for bad in ("/../server.py", "/%2e%2e/server.py"):
            try:
                urllib.request.urlopen(self.base + bad)
                code = 200
            except urllib.error.HTTPError as e:
                code = e.code
            self.assertEqual(code, 404, bad)

    def test_ui01_routes(self):
        code, v = self.call("version")
        self.assertEqual(code, 200)
        self.assertIn("diffs", v["filters"])
        code, res = self.call("compare", {"left": self.L, "right": self.R})
        self.assertEqual((code, res["counts"]["diff"], res["counts"]["left_only"]), (200, 1, 1))
        code, fd = self.call("filediff", {"left": os.path.join(self.L, "a.c"), "right": os.path.join(self.R, "a.c")})
        self.assertEqual((code, fd["diff"]["stats"]["changed"]), (200, 1))
        code, rd = self.call("rediff", {"a": ["x"], "b": ["x"]})
        self.assertEqual(rd["hunks"], [])
        code, c = self.call("copy", {"left": self.L, "right": self.R, "direction": "lr", "items": [{"l": "only.c", "r": None}]})
        self.assertEqual((code, c["files"]), (200, 1))
        self.assertTrue(os.path.isfile(os.path.join(self.R, "only.c")))
        code, h = self.call("history")
        self.assertEqual(len(h["ops"]), 1)
        self.assertEqual(self.call("undo")[0], 200)
        self.assertFalse(os.path.exists(os.path.join(self.R, "only.c")))
        code, s = self.call("save", {"path": os.path.join(self.R, "a.c"), "lines": ["int c;"], "eol": "LF"})
        self.assertEqual(code, 200)
        self.assertEqual(self.read(self.R, "a.c"), "int c;\n")
        code, rep = self.call("report", {"left": self.L, "right": self.R, "filter": "diffs"})
        self.assertIn("Folder comparison", rep["html"])
        self.assertEqual(self.call("session_save", {"name": "S", "left": self.L, "right": self.R})[0], 200)
        self.assertEqual([x["name"] for x in self.call("sessions")[1]["saved"]], ["S"])
        self.assertEqual(self.call("exists", {"path": self.L})[1]["kind"], "dir")

    def test_ui02_errors_are_answers(self):
        code, e = self.call("compare", {"left": self.L, "right": os.path.join(self.tmp, "missing")})
        self.assertEqual(code, 400)
        self.assertIn("not found", e["error"])
        code, e = self.call("copy", {"left": self.L, "right": self.R, "direction": "lr", "items": [{"l": "../x", "r": None}]})
        self.assertEqual(code, 400)

    def test_ui03_parallel_requests(self):
        out = []
        th = [threading.Thread(target=lambda: out.append(self.call("compare", {"left": self.L, "right": self.R})[0])) for _ in range(8)]
        [t.start() for t in th]
        [t.join() for t in th]
        self.assertEqual(out, [200] * 8)


class PageTests(TmpCase):

    def test_ui04_page_files(self):
        html = _src("index.html")
        for f in re.findall(r'src="([^"]+\.js)"', html) + ["app.css", "icon.svg"]:
            self.assertTrue(os.path.isfile(os.path.join(WEB, f)), f)
        self.assertIn("__TOKEN__", html)
        js = "".join(_src(f) for f in os.listdir(WEB) if f.endswith(".js"))
        self.assertNotIn("http://", js.replace("http://127.0.0.1", ""))           # nothing from the internet
        for view in ("Twin.VIEWS.folders", "Twin.VIEWS.file"):
            self.assertIn(view, js)
        for k in F.FILTERS:                                                        # the page knows every filter
            self.assertIn(f'"{k}"', js)

    def test_ui05_page_and_engine_filters_agree(self):
        js = _src("folders.js")
        cases = re.findall(r'case "(\w+)"', js)
        self.assertEqual(sorted(cases), sorted(k for k in F.FILTERS if k != "all"))


class CliTests(TmpCase):

    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main(list(args))
        return code, buf.getvalue()

    def test_cli01_compare_exit_codes(self):
        write(self.L, "a.txt", "1\n")
        write(self.R, "a.txt", "1\n")
        self.assertEqual(self.run_cli("compare", self.L, self.R)[0], 0)
        write(self.R, "b.txt", "2\n")
        code, out = self.run_cli("compare", self.L, self.R)
        self.assertEqual(code, 1)
        self.assertIn("Right only  b.txt", out)
        self.assertEqual(self.run_cli("compare", self.L, os.path.join(self.tmp, "nope"))[0], 2)
        code, out = self.run_cli("compare", self.L, self.R, "--json", "--filter", "all")
        self.assertEqual(json.loads(out)["counts"]["right_only"], 1)

    def test_cli02_report_and_diff(self):
        write(self.L, "a.c", "int a;\n")
        write(self.R, "a.c", "int b;\n")
        rep = os.path.join(self.tmp, "r.html")
        self.run_cli("compare", self.L, self.R, "--report", rep)
        with open(rep, encoding="utf-8") as f:
            page = f.read()
        self.assertIn("Show the changes in a.c", page)
        self.assertIn("prefers-color-scheme:dark", page)
        code, out = self.run_cli("diff", os.path.join(self.L, "a.c"), os.path.join(self.R, "a.c"))
        self.assertEqual(code, 1)
        self.assertIn("-int a;\n+int b;", out)

    def test_cli03_module_runs(self):
        r = subprocess.run([sys.executable, "-m", "twinspect", "--version"], cwd=os.path.join(REPO, "mcp-servers", "twinspect"),
                           capture_output=True, text=True)
        self.assertIn("Twinspect", r.stdout)

    def test_rpt01_report_text(self):
        write(self.L, "a.txt", "1\n", age=10)
        write(self.R, "a.txt", "2\n", age=1000)
        res = F.compare(self.L, self.R)
        self.assertIn("Different   a.txt (left newer)", report.text(res))
