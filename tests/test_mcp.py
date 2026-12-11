"""MCP: Twinspect as an MCP server on stdin / stdout - protocol, tools, read only, short answers."""
import hashlib
import io
import json
import os
import sys
from unittest import mock

from helpers import TmpCase, write
from twinspect import mcp

XA = "<R><P><SHORT-NAME>Pkg</SHORT-NAME><C><SHORT-NAME>A</SHORT-NAME><V>1</V></C><C><SHORT-NAME>B</SHORT-NAME><V>2</V></C></P></R>"
XB = "<R><P><SHORT-NAME>Pkg</SHORT-NAME><C><SHORT-NAME>B</SHORT-NAME><V>3</V></C><C><SHORT-NAME>A</SHORT-NAME><V>1</V></C></P></R>"


class McpTests(TmpCase):
    def setUp(self):
        super().setUp()
        self.L, self.R = self.tmp + "/L", self.tmp + "/R"
        write(self.L, "src/a.c", "/* Generated on 2026-12-01 by gen */\nint speed = 1;\n")
        write(self.R, "src/a.c", "/* Generated on 2026-12-09 by gen */\nint speed = 2;\n")
        write(self.L, "src/same.h", "int x;\n")
        write(self.R, "src/same.h", "int x;\n")
        write(self.L, "old.txt", "gone\n")
        write(self.R, "new.txt", "speed\n")
        write(self.L, "cfg/x.arxml", XA)
        write(self.R, "cfg/x.arxml", XB)

    def call(self, name, **args):
        r = mcp.handle({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": name, "arguments": args}})
        return r["result"]["content"][0]["text"], r["result"]["isError"]

    def run_lines(self, *msgs):
        out = io.BytesIO()
        mcp.serve(io.BytesIO(b"".join((m if isinstance(m, bytes) else json.dumps(m).encode()) + b"\n" for m in msgs)), out)
        return [json.loads(x) for x in out.getvalue().decode().splitlines()]

    def test_mcp01_protocol_on_stdio(self):
        got = self.run_lines(
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-03-26"}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "ping"},
            b"{not json", {"jsonrpc": "2.0", "id": 4, "method": "nope"},
            {"jsonrpc": "2.0", "id": 5, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertEqual([m.get("id") for m in got], [1, 2, 3, None, 4, 5])        # no reply to a notification
        self.assertEqual(got[0]["result"]["protocolVersion"], "2025-03-26")
        self.assertEqual(got[0]["result"]["serverInfo"]["name"], "twinspect")
        self.assertEqual(got[5]["result"]["protocolVersion"], mcp.PROTOCOLS[0])     # unknown: our newest
        names = [t["name"] for t in got[1]["result"]["tools"]]
        self.assertEqual(names, ["compare_folders", "diff_files", "xml_compare", "search_text", "open_in_window"])
        self.assertTrue(all(t["inputSchema"]["type"] == "object" for t in got[1]["result"]["tools"]))
        self.assertEqual(got[3]["error"]["code"], -32700)
        self.assertEqual(got[4]["error"]["code"], -32601)

    def test_mcp02_tools_give_short_answers(self):
        t, bad = self.call("compare_folders", left=self.L, right=self.R)
        self.assertFalse(bad)
        self.assertIn("≠ src/a.c", t)
        self.assertIn("< old.txt", t)
        self.assertIn("> new.txt", t)
        self.assertNotIn("same.h", t)                                               # filter diffs
        t, _ = self.call("compare_folders", left=self.L, right=self.R, rules={"ignore_preset": ["dates"]}, filter="all")
        self.assertIn("= src/same.h", t)
        t, _ = self.call("diff_files", left=self.L + "/src/a.c", right=self.R + "/src/a.c")
        self.assertIn("--- ", t)
        self.assertIn("-int speed = 1;", t)
        self.assertIn("+int speed = 2;", t)                                         # unified diff, as git
        t, _ = self.call("diff_files", left=self.L + "/src/a.c", right=self.R + "/src/a.c",
                         rules={"ignore_preset": ["generated"]})
        self.assertFalse([l for l in t.splitlines() if l.startswith(("-/*", "+/*"))])    # context only
        t, _ = self.call("xml_compare", left=self.L + "/cfg/x.arxml", right=self.R + "/cfg/x.arxml")
        self.assertIn("1 change(s)", t)                                             # the move is no change
        self.assertIn("'2' -> '3'", t)
        t, _ = self.call("xml_compare", left=self.L + "/cfg/x.arxml", right=self.R + "/cfg/x.arxml", view="table")
        self.assertTrue(any(" ! " in l and "V = 2" in l and "V = 3" in l for l in t.splitlines()))
        self.assertNotIn("C  A", t)                                                 # only the differences
        t, _ = self.call("search_text", left=self.L, right=self.R, text="SPEED")
        self.assertIn("2 file(s)", t)
        self.assertIn("src/a.c: left 1 line(s) first 2, right 1 line(s) first 2", t)
        for i in range(30):
            write(self.R, f"many/f{i}.txt", "x\n")
        t, _ = self.call("compare_folders", left=self.L, right=self.R, limit=5)
        self.assertIn("more files not shown", t)

    def test_mcp03_read_only_and_errors_are_answers(self):
        def digest():
            h = hashlib.sha256()
            for root in (self.L, self.R):
                for d, _, fs in sorted(os.walk(root)):
                    for f in sorted(fs):
                        p = os.path.join(d, f)
                        h.update(p.encode() + open(p, "rb").read() + str(os.path.getmtime(p)).encode())
            return h.hexdigest()
        before = digest()
        for name, args in (("compare_folders", {"left": self.L, "right": self.R, "filter": "all"}),
                           ("diff_files", {"left": self.L + "/src/a.c", "right": self.R + "/src/a.c"}),
                           ("xml_compare", {"left": self.L + "/cfg/x.arxml", "right": self.R + "/cfg/x.arxml", "view": "table"}),
                           ("search_text", {"left": self.L, "right": self.R, "text": "x"})):
            self.assertFalse(self.call(name, **args)[1], name)
        self.assertEqual(digest(), before)
        self.assertFalse([t for t in mcp.TOOLS if any(w in t["name"] for w in ("copy", "save", "delete", "write"))])
        for name, args in (("compare_folders", {"left": self.L + "/nope", "right": self.R}),
                           ("diff_files", {"left": self.L, "right": self.R}),
                           ("search_text", {"left": self.L, "right": self.R, "text": "(", "regex": True}),
                           ("compare_folders", {"left": self.L, "right": self.R, "filter": "bogus"}),
                           ("compare_folders", {"left": self.L, "right": self.R, "rules": {"ignore_preset": ["x"]}}),
                           ("xml_compare", {"left": self.L + "/src/a.c", "right": self.R + "/src/a.c"})):
            t, bad = self.call(name, **args)
            self.assertTrue(bad and t.startswith("Error:"), (name, t))
        r = mcp.handle({"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "rm_rf"}})
        self.assertEqual(r["error"]["code"], -32602)

    def test_mcp05_gemini_extension_starts_the_server(self):
        import json
        import subprocess
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        ext = json.load(open(os.path.join(repo, "gemini-extension.json"), encoding="utf-8"))
        self.assertEqual(ext["contextFileName"], "GEMINI.md")
        srv = ext["mcpServers"]["twinspect"]
        self.assertEqual(srv["command"], "uv")
        entry = srv["args"][-1].replace("${extensionPath}", repo).replace("${/}", os.sep)
        self.assertTrue(os.path.isfile(entry), entry)
        self.assertIn("package = false", open(os.path.join(repo, "pyproject.toml"), encoding="utf-8").read())
        guide = open(os.path.join(repo, "GEMINI.md"), encoding="utf-8").read()
        for t in mcp.TOOLS:
            self.assertIn(f"`{t['name']}`", guide)                                 # every tool explained
        for d in ("studio/web/index.html", "studio/Twinspect.bat", "studio/twinspect.sh", "studio/build_exe.bat", "studio/exe_main.py"):
            self.assertTrue(os.path.isfile(os.path.join(repo, d)), d)
        msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                 "clientInfo": {"name": "test", "version": "1"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
        r = subprocess.run([sys.executable, entry], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                           capture_output=True, text=True, timeout=60, cwd=repo)            # started from any folder
        answers = [json.loads(x) for x in r.stdout.splitlines() if x.strip()]
        self.assertEqual(answers[0]["result"]["serverInfo"]["name"], "twinspect")
        self.assertEqual(sorted(t["name"] for t in answers[1]["result"]["tools"]), sorted(t["name"] for t in mcp.TOOLS))

    def test_mcp04_open_in_window_starts_the_window_only(self):
        with mock.patch("subprocess.Popen") as po:
            t, bad = self.call("open_in_window", left=self.L, right=self.R)
        self.assertFalse(bad)
        cmd = po.call_args[0][0]
        self.assertEqual(cmd[-2:], [os.path.abspath(self.L), os.path.abspath(self.R)])
        with mock.patch("subprocess.Popen") as po:
            t, bad = self.call("open_in_window", left=self.L, right=self.R + "/new.txt")
        self.assertTrue(bad)
        po.assert_not_called()
