# Twinspect handover

**Last updated:** 2026-12-10 (0.1.0.002, rule "Comments in C-style code" CMP-11, XML by structure XML-01..04, copy line by line DIF-07, copy container by container XML-05/06, drag to copy UI-08).

## 1. What it is
A folder and file compare tool: Python standard library server (`twinspect/server.py`) + HTML window
(`twinspect/web/`) + command line (`twinspect/cli.py`) over one engine (`twinspect/*.py`). See README.

## 2. State
- Gate: `python scripts/gate.py` - 45 requirements (39 by tests; UI-06, UI-07, UI-08, XML-04, DIF-07, XML-06 by the browser run).
- Browser run on the made-up demo: 22 checks, light and dark screenshots.
- Not yet tried on Windows (Twinspect.bat, the Tk folder dialog, Edge --app, build_exe.bat).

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
- Public repo: no private material. Demos and screenshots use `demo/make_demo.py` (made up). CLAUDE.md is local only.
