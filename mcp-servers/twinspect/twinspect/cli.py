"""Command line.

  twinspect                         open the window
  twinspect LEFT RIGHT              open the window on two folders (or two files)
  twinspect compare LEFT RIGHT      compare without a window; exit 0 = identical, 1 = differences, 2 = error
        [--filter diffs] [--method content|quick] [--flat] [--exclude PAT ...] [--report out.html] [--json]
  twinspect diff FILE_A FILE_B      unified diff of two text files; same exit codes
  twinspect difftool A B            open the window on A and B and wait until it is closed (git difftool)
  twinspect merge BASE LOCAL REMOTE -o OUT   three-way merge in the window (git mergetool); --auto: no window
  twinspect setup git|explorer      make Twinspect git's tool / put it in Explorer's Send to menu (--remove)
  twinspect pick PATH [PATH2]       the Send to step: two items compared, or the first remembered, the second compared
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

from . import folders as F
from . import report, textdiff, textio, xmlcompare
from .rules import TEXT_PRESETS, Rules
from .version import FULL, PRODUCT


def _rules(a) -> Rules:
    d = {"method": a.method}
    if a.exclude:
        d["excludes"] = Rules().excludes + a.exclude
    if a.include:
        d["includes"] = [x.strip() for v in a.include for x in v.split(";") if x.strip()]
    if getattr(a, "no_zip", False):
        d["open_archives"] = False
    for k in ("ignore_space_change", "ignore_all_space", "ignore_case", "ignore_blank_lines", "ignore_trailing",
              "ignore_comments"):
        if getattr(a, k, False):
            d[k] = True
    pats = list(getattr(a, "ignore_text", None) or [])
    for k in getattr(a, "ignore_preset", None) or []:
        pats.append(TEXT_PRESETS[k][0])
    if pats:
        d["ignore_text"] = pats
    if getattr(a, "xml_as_text", False):
        d["xml_smart"] = False
    if getattr(a, "xml_ignore_attr", None):
        d["xml_ignore_attrs"] = a.xml_ignore_attr
    return Rules.from_dict(d)


def _rule_args(p):
    p.add_argument("--ignore-text", dest="ignore_text", action="append", default=None, metavar="REGEX",
                   help="leave out the text this regular expression matches, in every line (repeatable)")
    p.add_argument("--ignore-preset", dest="ignore_preset", action="append", choices=sorted(TEXT_PRESETS),
                   help="a ready-made --ignore-text: " + "; ".join(f"{k} = {v[1]}" for k, v in TEXT_PRESETS.items()))
    p.add_argument("--method", choices=["content", "quick"], default="content",
                   help="content = byte by byte (default); quick = size and time")
    p.add_argument("--exclude", action="append", default=[], help="name pattern to leave out (repeatable)")
    p.add_argument("--include", action="append", default=[], help="file filter: only files matching; -PAT leaves PAT out (write --include=-PAT); ; splits several (repeatable)")
    p.add_argument("--ignore-space-change", dest="ignore_space_change", action="store_true")
    p.add_argument("--ignore-all-space", dest="ignore_all_space", action="store_true")
    p.add_argument("--ignore-trailing", dest="ignore_trailing", action="store_true")
    p.add_argument("--ignore-case", dest="ignore_case", action="store_true")
    p.add_argument("--ignore-blank-lines", dest="ignore_blank_lines", action="store_true")
    p.add_argument("--ignore-comments", dest="ignore_comments", action="store_true",
                   help="leave out /* */ and // comments in C-style source files")
    p.add_argument("--xml-as-text", dest="xml_as_text", action="store_true",
                   help="compare XML / ARXML as plain text (default: by structure, elements matched by name)")
    p.add_argument("--xml-ignore-attr", dest="xml_ignore_attr", action="append", default=None,
                   help="XML attribute to leave out (repeatable; default UUID)")


def cmd_compare(a) -> int:
    rules = _rules(a)
    try:
        res = F.compare(a.left, a.right, rules, "flat" if a.flat else "files" if a.files_only else "tree")
    except (OSError, ValueError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(report.page(res, a.filter))
    if a.json:
        out = {"left": res["left"], "right": res["right"], "counts": res["counts"],
               "entries": [{"status": n["status"], "newer": n.get("newer"), "left": (n.get("l") or {}).get("rel"),
                            "right": (n.get("r") or {}).get("rel")} for n in F.flat_list(res["root"], a.filter, rules)]}
        print(json.dumps(out, indent=1))
    else:
        sys.stdout.write(report.text(res, a.filter))
        if a.report:
            print(f"Report: {os.path.abspath(a.report)}")
    c = res["counts"]
    return 0 if (c["different"] + c["left_only"] + c["right_only"]) == 0 else 1


def cmd_diff(a) -> int:
    rules = _rules(a)
    if (a.table or a.csv) and xmlcompare.is_xml(a.a) and xmlcompare.is_xml(a.b):
        try:
            res = xmlcompare.table_files(a.a, a.b, rules.xml_ignore_attrs)
        except (xmlcompare.XmlError, OSError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        if a.csv:
            with open(a.csv, "w", encoding="utf-8-sig", newline="") as f:
                f.write(xmlcompare.table_as_csv(res, a.only_diffs))
            print(f"CSV: {os.path.abspath(a.csv)}")
        if a.table or not a.csv:
            sys.stdout.write(xmlcompare.table_as_text(res, a.width or shutil.get_terminal_size((160, 40)).columns,
                                                      a.only_diffs))
        return 0 if res["same_content"] else 1
    if (a.table or a.csv) and not (xmlcompare.is_xml(a.a) and xmlcompare.is_xml(a.b)):
        print("--table / --csv are for two XML or ARXML files; comparing as text.", file=sys.stderr)
    if rules.xml_smart and xmlcompare.is_xml(a.a) and xmlcompare.is_xml(a.b):
        try:
            res = xmlcompare.compare_files(a.a, a.b, rules.xml_ignore_attrs)
            sys.stdout.write(xmlcompare.as_text(res))
            return 1 if res["changes"] else 0
        except xmlcompare.XmlError as e:
            print(f"Not compared as XML ({e}); comparing as text.", file=sys.stderr)
        except OSError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
    try:
        x, y = textio.read_text(a.a), textio.read_text(a.b)
    except OSError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2
    if x["binary"] or y["binary"]:
        same = F.Comparer._bytes_equal(a.a, a.b)
        print("Binary files are identical." if same else "Binary files differ.")
        return 0 if same else 1
    d = textdiff.diff(x["lines"], y["lines"], rules, a.a)
    if not d["hunks"]:
        return 0
    sys.stdout.write(textdiff.unified(x["lines"], y["lines"], a.a, a.b, a.context, rules))
    return 1


def main(argv=None) -> int:
    for name in ("stdout", "stderr"):                    # pythonw / the windowed .exe have none
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["-c"] and len(argv) >= 2:            # the packed .exe runs the folder dialog this way
        sys.argv = ["-c"] + argv[2:]
        exec(compile(argv[1], "<dialog>", "exec"), {"__name__": "__main__"})  # noqa: S102 - our own dialog code
        return 0
    if argv[:1] == ["mcp"]:                              # an MCP server on stdin / stdout (MCP-01)
        from . import mcp
        return mcp.serve()
    if argv[:1] == ["difftool"]:                         # git difftool: the window, and wait until it is closed
        ap = argparse.ArgumentParser(prog="twinspect difftool")
        ap.add_argument("a")
        ap.add_argument("b")
        ap.add_argument("--port", type=int, default=8840)
        a = ap.parse_args(argv[1:])
        for x in (a.a, a.b):
            if not os.path.exists(x):
                print(f"Error: not found: {x}", file=sys.stderr)
                return 2
        from .server import run
        return run(a.a, a.b, a.port, True)
    if argv[:1] == ["merge"]:                            # three-way merge (MRG-01..03): git mergetool, or by hand
        ap = argparse.ArgumentParser(prog="twinspect merge")
        ap.add_argument("base", help="the common ancestor (may be missing or empty: both sides added the file)")
        ap.add_argument("local", help="left: your version")
        ap.add_argument("remote", help="right: the other version")
        ap.add_argument("-o", "--output", default="", help="where the result goes (default: LOCAL in the window, the screen with --auto)")
        ap.add_argument("--auto", action="store_true", help="no window: take every one-sided change, write conflicts with markers")
        ap.add_argument("--port", type=int, default=8840)
        a = ap.parse_args(argv[1:])
        if os.path.isdir(a.local) and os.path.isdir(a.remote):      # three folders (MRG-04)
            from . import folders3
            if a.auto:
                try:
                    res = folders3.compare(a.base, a.local, a.remote)
                except ValueError as e:
                    print(f"Error: {e}", file=sys.stderr)
                    return 2
                did = {"added": "+", "changed": "~", "deleted": "-", "": " "}
                for x in res["rows"]:
                    if x["status"] != "same":
                        extra = " (merges cleanly)" if x.get("clean") else ""
                        print(f"{x['status']:<9} L{did[x['left_did']]} R{did[x['right_did']]}  {x['rel']}{extra}")
                c = res["counts"]
                print(f"{c['left']} left only, {c['right']} right only, {c['both']} the same on both, "
                      f"{c['conflict']} conflict(s) ({c['clean']} merge cleanly)", file=sys.stderr)
                return 1 if c["conflict"] - c["clean"] else 0
            from .server import run
            return run(a.local, a.remote, a.port, True,
                       merge={"dirs": True, "base": a.base, "left": a.local, "right": a.remote, "out": a.local})
        for x in (a.local, a.remote):
            if not os.path.isfile(x):
                print(f"Error: not found: {x}", file=sys.stderr)
                return 2
        from . import merge3
        if a.auto:
            from . import textio
            got = merge3.load(a.base, a.local, a.remote)
            lines, open_ = merge3.result(got["chunks"])
            if a.output:
                with open(a.output, "wb") as f:
                    f.write(textio.encode_lines(lines, got["eol"], got["encoding"], got["final_newline"]))
            else:
                sys.stdout.write("".join(x + "\n" for x in lines))
            s = merge3.summary(got["chunks"])
            print(f"merged: {s['left']} change(s) from local, {s['right']} from remote, {s['both']} on both, "
                  f"{open_} conflict(s) left", file=sys.stderr)
            return 1 if open_ else 0
        from .server import run
        return run(a.local, a.remote, a.port, True,
                   merge={"base": a.base, "left": a.local, "right": a.remote, "out": a.output or a.local})
    if argv[:1] == ["setup"]:
        from . import integrate as I
        ap = argparse.ArgumentParser(prog="twinspect setup")
        ap.add_argument("what", choices=["git", "explorer"])
        ap.add_argument("--remove", action="store_true")
        ap.add_argument("--registry", action="store_true", help="explorer: own right-click entries in the registry instead of Send to")
        ap.add_argument("--default", action="store_true", help="git: also git's default diff.tool and merge.tool")
        g = ap.add_mutually_exclusive_group()
        g.add_argument("--global", dest="scope", action="store_const", const="--global", default="--global")
        g.add_argument("--local", dest="scope", action="store_const", const="--local")
        a = ap.parse_args(argv[1:])
        try:
            if a.what == "git":
                print(I.setup_git(a.scope, a.default, a.remove))
            elif a.registry:
                print(I.setup_explorer(a.remove))
            else:
                print(I.setup_sendto(a.remove))
                if a.remove and os.name == "nt":
                    print(I.setup_explorer(True))           # and the registry entries, if an older setup made them
        except OSError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        return 0
    if argv[:1] == ["pick"]:
        from . import integrate as I
        ap = argparse.ArgumentParser(prog="twinspect pick")
        ap.add_argument("path")
        ap.add_argument("path2", nargs="?", default="", help="a second item: compared with the first at once")
        ap.add_argument("--left", action="store_true", help="remember this one as the left side")
        a = ap.parse_args(argv[1:])
        try:
            got = ("compare",) + I.pair(a.path, a.path2) if a.path2 else I.pick(a.path, a.left)
        except OSError as e:
            print(f"Error: {e}", file=sys.stderr)
            return 2
        if got[0] == "wait":
            print(f"Left side: {got[1]} - now choose the right side.")
            return 0
        from .server import run
        return run(got[1], got[2], 8840, True)
    if argv[:1] in (["compare"], ["diff"]):
        ap = argparse.ArgumentParser(prog="twinspect " + argv[0])
        if argv[0] == "compare":
            ap.add_argument("left")
            ap.add_argument("right")
            ap.add_argument("--filter", default="diffs", choices=list(F.FILTERS))
            ap.add_argument("--flat", action="store_true", help="ignore folder structure (pair files by name)")
            ap.add_argument("--no-zip", dest="no_zip", action="store_true",
                            help="compare zip files as files, not as folders")
            ap.add_argument("--files-only", dest="files_only", action="store_true",
                            help="only compare files: folders without files are left out")
            ap.add_argument("--report", help="write an HTML report here")
            ap.add_argument("--json", action="store_true")
            _rule_args(ap)
            return cmd_compare(ap.parse_args(argv[1:]))
        ap.add_argument("a")
        ap.add_argument("b")
        ap.add_argument("-U", "--context", type=int, default=3)
        ap.add_argument("--table", action="store_true",
                        help="XML / ARXML: both files side by side, every element on a row (= same, ~ inside differs, "
                             "! changed, < only left, > only right)")
        ap.add_argument("--only-diffs", dest="only_diffs", action="store_true",
                        help="with --table / --csv: only the rows that differ")
        ap.add_argument("--csv", help="XML / ARXML: write the side-by-side table to this CSV file")
        ap.add_argument("--width", type=int, default=0, help="with --table: line width (default: the terminal's)")
        _rule_args(ap)
        return cmd_diff(ap.parse_args(argv[1:]))
    ap = argparse.ArgumentParser(prog="twinspect", description=f"{PRODUCT} {FULL} - compare folders and files. "
                                 "Also: 'twinspect compare L R' and 'twinspect diff A B' without a window.")
    ap.add_argument("left", nargs="?", default="")
    ap.add_argument("right", nargs="?", default="")
    ap.add_argument("--port", type=int, default=8840)
    ap.add_argument("--no-window", action="store_true", help="serve only (open the printed address yourself)")
    ap.add_argument("--version", action="version", version=f"{PRODUCT} {FULL}")
    a = ap.parse_args(argv)
    from .server import run
    return run(a.left, a.right, a.port, not a.no_window)
