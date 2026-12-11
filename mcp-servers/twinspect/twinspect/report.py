"""A folder compare as one self-contained HTML page (to send or archive) or as plain text."""
from __future__ import annotations

import html
import os
import time

from . import folders as F
from . import textdiff, textio
from .rules import Rules
from .version import FULL, PRODUCT

LABEL = {"same": "Identical", "minor": "Minor", "diff": "Different", "left_only": "Left only",
         "right_only": "Right only", "error": "Error"}


def _size(n) -> str:
    if n is None:
        return ""
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return f"{n:.0f} {u}" if u == "B" else f"{n:.1f} {u}"
        n /= 1024
    return ""


def _time(t) -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t)) if t else ""


def text(result: dict, flt: str = "diffs") -> str:
    rules = Rules.from_dict(result.get("rules"))
    c = result["counts"]
    out = [f"{PRODUCT} {FULL}", f"Left : {result['left']}", f"Right: {result['right']}",
           f"Files: {c['files']}  identical {c['identical']}  different {c['different']}  "
           f"left only {c['left_only']}  right only {c['right_only']}", ""]
    for n in F.flat_list(result["root"], flt, rules):
        rel = (n["l"] or n["r"])["rel"]
        if n.get("l") and n.get("r") and n["l"]["rel"] != n["r"]["rel"]:
            rel = f"{n['l']['rel']}  <->  {n['r']['rel']}"
        newer = f" ({n['newer']} newer)" if n.get("newer") else ""
        out.append(f"{LABEL.get(n['status'], n['status']):<11} {rel}{newer}")
    return "\n".join(out) + "\n"


_CSS = """
:root{--bg:#fff;--fg:#1d2330;--mut:#667085;--line:#e4e7ec;--diff:#c0362c;--l:#7a3fd1;--r:#1f6fd1;--same:#1d2330;
--minor:#8a8f98;--card:#f7f8fa;--del:#fde8e6;--ins:#e5f3ea;--chg:#fff4d6;--mark:#f5c26b}
@media (prefers-color-scheme:dark){:root{--bg:#14171c;--fg:#e6e8eb;--mut:#98a2b3;--line:#2a2f38;--card:#1b1f26;
--diff:#ff7b6e;--l:#b48cff;--r:#6aa8ff;--same:#e6e8eb;--minor:#7d8590;--del:#3b1f1d;--ins:#173023;--chg:#352c14;--mark:#7a5a1c}}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,Segoe UI,Roboto,sans-serif}
main{max-width:1200px;margin:0 auto;padding:24px 16px}
h1{font-size:22px;margin:0 0 4px}.sub{color:var(--mut);margin:0 0 18px}
.paths{display:grid;grid-template-columns:auto 1fr;gap:4px 12px;margin-bottom:18px;word-break:break-all}
.paths b{color:var(--mut);font-weight:600}
.kpis{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:20px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 14px;min-width:110px}
.kpi b{display:block;font-size:20px}.kpi span{color:var(--mut);font-size:12px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:5px 8px;border-bottom:1px solid var(--line);
text-align:left;vertical-align:top}th{color:var(--mut);font-weight:600}td.n{text-align:right;white-space:nowrap}
.s-diff,.s-error{color:var(--diff)}.s-left_only{color:var(--l)}.s-right_only{color:var(--r)}.s-minor{color:var(--minor)}
details{margin:2px 0 10px}summary{cursor:pointer;color:var(--mut)}
pre{margin:6px 0;overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:6px;padding:8px;
font:12px/1.4 ui-monospace,Consolas,monospace}
.d-del{background:var(--del)}.d-ins{background:var(--ins)}.d-hdr{color:var(--mut)}
footer{color:var(--mut);font-size:12px;margin-top:24px}
"""


def page(result: dict, flt: str = "diffs", with_diffs: bool = True, max_diff_files: int = 200) -> str:
    rules = Rules.from_dict(result.get("rules"))
    c = result["counts"]
    esc = html.escape
    rows = []
    shown = F.flat_list(result["root"], flt, rules)
    diffs_done = 0
    for n in shown:
        l, r = n.get("l"), n.get("r")
        rel = (l or r)["rel"]
        st = n["status"]
        newer = f" · {n['newer']} newer" if n.get("newer") else ""
        note = f" · {esc(n['note'])}" if n.get("note") else ""
        rows.append(f"<tr><td class='s-{st}'>{LABEL.get(st, st)}{newer}{note}</td><td>{esc(l['rel']) if l else ''}</td>"
                    f"<td class=n>{_size(l['size']) if l else ''}</td><td class=n>{_time(l['mtime']) if l else ''}</td>"
                    f"<td>{esc(r['rel']) if r else ''}</td><td class=n>{_size(r['size']) if r else ''}</td>"
                    f"<td class=n>{_time(r['mtime']) if r else ''}</td></tr>")
        if with_diffs and st == "diff" and l and r and diffs_done < max_diff_files:
            lp = os.path.join(result["left"], *l["rel"].split("/"))
            rp = os.path.join(result["right"], *r["rel"].split("/"))
            try:
                a, b = textio.read_text(lp), textio.read_text(rp)
            except OSError:
                continue
            if a["binary"] or b["binary"]:
                continue
            u = textdiff.unified(a["lines"], b["lines"], "left/" + l["rel"], "right/" + r["rel"], rules=rules)
            body = []
            for line in u.splitlines()[:4000]:
                cls = "d-del" if line.startswith("-") else "d-ins" if line.startswith("+") else \
                    "d-hdr" if line.startswith("@@") else ""
                body.append(f"<span class='{cls}'>{esc(line)}</span>" if cls else esc(line))
            rows.append(f"<tr><td colspan=7><details><summary>Show the changes in {esc(rel)}</summary><pre>"
                        + "\n".join(body) + "</pre></details></td></tr>")
            diffs_done += 1
    kpi = "".join(f"<div class=kpi><b>{v}</b><span>{k}</span></div>" for k, v in (
        ("files", c["files"]), ("identical", c["identical"]), ("different", c["different"]),
        ("left only", c["left_only"]), ("right only", c["right_only"]),
        ("left newer", c["left_newer"]), ("right newer", c["right_newer"])))
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8><meta name=viewport content='width=device-width,"
            f"initial-scale=1'><title>{PRODUCT} report</title><style>{_CSS}</style></head><body><main>"
            f"<h1>Folder comparison</h1><p class=sub>{esc(F.FILTERS.get(flt, flt))} · made "
            f"{time.strftime('%Y-%m-%d %H:%M')} with {PRODUCT} {FULL}</p>"
            f"<div class=paths><b>Left</b><span>{esc(result['left'])}</span><b>Right</b><span>{esc(result['right'])}"
            f"</span></div><div class=kpis>{kpi}</div>"
            f"<table><thead><tr><th>Status</th><th>Left</th><th>Size</th><th>Modified</th><th>Right</th><th>Size</th>"
            f"<th>Modified</th></tr></thead><tbody>{''.join(rows) or '<tr><td colspan=7>Nothing to show.</td></tr>'}"
            f"</tbody></table><footer>Method: {esc(rules.method)} · {len(shown)} entries shown</footer></main></body></html>")
