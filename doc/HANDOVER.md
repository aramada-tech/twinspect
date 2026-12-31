# Twinspect handover

**Last updated:** 2026-12-31 (0.1.0.023: frozen rows and columns TBL-04, Excel in the start page, menus and Recent UI-24, Keep live and Save on closing UI-25, UI-11 v2) · 2026-12-27 (0.1.0.022: rows matched by the first column TBL-03) · 2026-12-15 (0.1.0.021: CMP-03 v2 system files only, UI-12 v3 purple folders, UI-22 attribute letters, UI-23 show left-out items) · 2026-12-15 (0.1.0.020: tab right-click menu UI-21, folder colour with orphans hidden UI-12 v2) · 2026-12-12 (0.1.0.019: three-way merge of files and folders, git difftool / mergetool, Send to, pictures, documents, PDF, moved lines - MRG-01..04, INT-01/02, IMG-01/02, DOC-01, PDF-01, DIF-16) · 2026-12-12 (all requirements confirmed by the maintainer, 0.1.0.018) · 2026-12-11 (0.1.0.017, TBL-01 v2, TBL-02, UI-18 v2, UI-19, UI-20, MCP-05 confirmed) · 2026-12-11 (0.1.0.016, laid out as a Gemini CLI extension MCP-05; 0.1.0.015, closing the window ends the server in seconds UI-20; 0.1.0.014, About lists the features UI-19; 0.1.0.013, each Select item shows exactly its files UI-18 v2; 0.1.0.012, tables side by side in two half-window panes TBL-01 v2; 0.1.0.011, Compare all selected + Select differences hides the same UI-18; 0.1.0.010, Excel workbooks as a session with a tab per sheet TBL-02; 0.1.0.009, file filter box *.c;*.h with -name to leave out CMP-14, zip as folders CMP-15, find + go to line DIF-13, patch DIF-14, bytes DIF-15, sync OPS-08, editor + show in folder UI-17, tables TBL-01) · 2026-12-10 (0.1.0.008, map in the middle DIF-11, next file at the end DIF-12, wheel and keys scroll everywhere UI-16) · 2026-12-10 (0.1.0.007, faster on big files DIF-04 v2, orange changed rows, changed words in red + exact letters bold DIF-02 v2, Python/YAML indentation DIF-08, its screen DIF-09, Wrap DIF-10) · 2026-12-10 (0.1.0.006, MCP server MCP-01..04, ignore text matching CMP-13) · 2026-12-10 (0.1.0.004, XML side by side as a table XML-07, its screen XML-08, on the command line XML-09, text inside the files SRCH-01, drop taken from Explorer UI-10 v2) · 2026-12-10 (0.1.0.003, folders start closed UI-09, drop a folder on the window UI-10, watch open files + refresh all UI-11, folder icon in its status colour UI-12, picture toolbar with dropdowns UI-13, sessions UI-14, menu bar UI-15, no-orphans filter CMP-06 v2, only compare files CMP-12) · 2026-12-10 (0.1.0.002, rule "Comments in C-style code" CMP-11, XML by structure XML-01..04, copy line by line DIF-07, copy container by container XML-05/06, drag to copy UI-08).

## 1. What it is
A folder and file compare tool, laid out as a Gemini CLI extension (MCP-05): `gemini-extension.json` + `GEMINI.md`
at the top; the code in `mcp-servers/twinspect/twinspect/` - Python standard library server (`server.py`), command
line (`cli.py`), MCP server (`mcp.py`, started by `mcp-servers/twinspect/twinspect_mcp.py`) over one engine; the
window's page in `studio/web/`; launchers and the exe build in `studio/`. See README.

## 2. State
- Gate: `python scripts/gate.py` - 76 requirements (58 by tests; DIF-13, DIF-09, DIF-10, DIF-11, DIF-12, UI-16, UI-06, UI-07, UI-08, UI-09, UI-12, UI-13, UI-14, UI-15, XML-04, XML-08, SRCH-01, DIF-07, XML-06 by the browser run).
- Browser run on the made-up demo: 22 checks, light and dark screenshots.
- Not yet tried on Windows (studio\Twinspect.bat, the extension in a Gemini-like host, the Tk folder dialog, Edge --app, build_exe.bat).

## 3. Next (ideas, not asked)
- Three-way merge; folder sync preview ("make right like left"); compare archives (.zip); image compare;
  file-type plugins (hex view for binaries); watch folders and refresh; per-session column widths; licence key check
  for selling; installer (MSI) and code signing.

## 4. Rules
- Commit and push only when the maintainer asks; each commit bumps BUILD in `twinspect/version.py` and the subject
  starts with `[0.1.0.NNN]`.
- Requirement rows stay "Proposed; awaiting confirmation" until the maintainer confirms.
- Definition of Done: requirement row + test, CHANGELOG (short) + doc/DEV_CHANGELOG.md (why), this file's Last
  updated, gate green.
- Public repo: no private material. Demos and screenshots use `demo/make_demo.py` (made up).
