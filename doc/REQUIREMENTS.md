# Twinspect requirements

Each row has an ID, a version (`Ver`) and a status. Wording is **proposed** until the maintainer confirms it.
A test proves a row when its name starts with `test_<id>_`, with the ID in lower case and without the dash
(for example `test_cmp01_statuses` proves CMP-01). `python scripts/gate.py` runs every test and lists the rows
that no test proves.

Rows marked *browser* are proved by the browser run on the made-up demo (`demo/make_demo.py`), not by the gate.

**Total: 36 requirements.**

| Area | Count |
|---|---|
| Folder compare (CMP) | 10 |
| File compare (DIF) | 6 |
| File operations (OPS) | 7 |
| Window (UI) | 7 |
| Security (SEC) | 2 |
| Command line (CLI) | 3 |
| Report (RPT) | 1 |
| **Total** | **36** |

## Folder compare

| ID | Ver | Requirement | Status |
|---|---|---|---|
| CMP-01 | v1 | Two folders SHALL be compared entry by entry by relative path. Each file SHALL get a status: identical, minor, different, left only, right only or error. A folder SHALL be left only / right only when it is on one side only, else different when anything below it differs, else identical. | Proposed; awaiting confirmation. |
| CMP-02 | v1 | A file that differs SHALL name its newer side by modified time, within the rules' time tolerance (default 2 s). An identical file has no newer side. | Proposed; awaiting confirmation. |
| CMP-03 | v1 | Names matching the exclude patterns SHALL be left out (default: .git, .svn, .hg, \_\_pycache\_\_, \*.pyc, .venv, node_modules and system files). When include patterns are given, only matching files SHALL be compared. | Proposed; awaiting confirmation. |
| CMP-04 | v1 | Text files that differ only in what the text rules ignore (line endings by default; optionally trailing spaces, space changes, all spaces, case, blank lines) SHALL be "minor", with the reason. Minor counts as identical unless the user turns that off. | Proposed; awaiting confirmation. |
| CMP-05 | v1 | Two compare methods SHALL be offered: content (byte by byte, the default) and quick (size and modified time only). | Proposed; awaiting confirmation. |
| CMP-06 | v1 | The view SHALL filter by: all, differences, differences on both sides only, identical, one side only, left newer, right newer, left newer and left only, right newer and right only, left only, right only. A folder SHALL show while something below it shows. | Proposed; awaiting confirmation. |
| CMP-07 | v1 | "Ignore folder structure" SHALL pair files by name wherever they are (several files of one name pair in path order). | Proposed; awaiting confirmation. |
| CMP-08 | v1 | A file on one side and a folder of the same name on the other SHALL be shown as two one-sided entries. | Proposed; awaiting confirmation. |
| CMP-09 | v1 | A missing folder SHALL be refused with its path; an unreadable folder SHALL be listed as an error, never stop the compare. | Proposed; awaiting confirmation. |
| CMP-10 | v1 | Binary files SHALL be compared byte by byte and marked binary. | Proposed; awaiting confirmation. |

## File compare

| ID | Ver | Requirement | Status |
|---|---|---|---|
| DIF-01 | v1 | Two text files SHALL be shown side by side with matching lines aligned and filler rows where a side has no line. Each block of changes is one difference, with next / previous. | Proposed; awaiting confirmation. |
| DIF-02 | v1 | Inside a changed line, the changed characters SHALL be marked. | Proposed; awaiting confirmation. |
| DIF-03 | v1 | The text rules (CMP-04) SHALL apply to the file compare; lines that differ only by them are shown as minor, not as differences. | Proposed; awaiting confirmation. |
| DIF-04 | v1 | Files of 20,000 lines SHALL compare in about a second (common head and tail first). | Proposed; awaiting confirmation. |
| DIF-05 | v1 | Reading SHALL keep each file's encoding (UTF-8, UTF-8 with BOM, UTF-16, Windows-1252), line ending and final newline, and saving SHALL write them back unchanged. | Proposed; awaiting confirmation. |
| DIF-06 | v1 | A unified diff SHALL be available (command line, report); hunks whose context touches are printed as one. | Proposed; awaiting confirmation. |

## File operations

| ID | Ver | Requirement | Status |
|---|---|---|---|
| OPS-01 | v1 | Selected files and folders SHALL be copyable left to right and right to left, after one confirmation that names what is replaced. A folder on both sides copies the files shown inside it; a one-sided folder is copied whole, minus excluded names. | Proposed; awaiting confirmation. |
| OPS-02 | v1 | Every copy, delete and save SHALL keep what it replaced. Undo (History, Ctrl+Z) SHALL put it back, newest first, and SHALL skip, and report, a file changed since. | Proposed; awaiting confirmation. |
| OPS-03 | v1 | Delete SHALL move items to the backup, on the left, on the right or on both sides, after a confirmation. The compared folder itself SHALL never be deleted. | Proposed; awaiting confirmation. |
| OPS-04 | v1 | Every path SHALL stay inside the compared folder; ".." and absolute paths SHALL be refused. | Proposed; awaiting confirmation. |
| OPS-05 | v1 | An edited file SHALL save in its own format. A file changed on disk since it was opened SHALL be refused. A file missing on one side SHALL be created by Save. | Proposed; awaiting confirmation. |
| OPS-06 | v1 | The last 50 operations SHALL be kept; older backups are removed. | Proposed; awaiting confirmation. |
| OPS-07 | v1 | Named sessions (both paths, the rules, the filter, the layout) and the 15 most recent pairs SHALL be kept in the user's Twinspect folder (`~/.twinspect`, or `TWINSPECT_HOME`). | Proposed; awaiting confirmation. |

## Window

| ID | Ver | Requirement | Status |
|---|---|---|---|
| UI-01 | v1 | The window SHALL offer compare, file compare, recompare after rule changes, copy, delete, save, undo, history, sessions and report through its local server. | Proposed; awaiting confirmation. |
| UI-02 | v1 | Errors SHALL come back as messages the user can read (a 400 answer), never as a crash. | Proposed; awaiting confirmation. |
| UI-03 | v1 | Several requests at once SHALL be answered correctly (8 in parallel). | Proposed; awaiting confirmation. |
| UI-04 | v1 | The page SHALL load nothing from the internet. It works offline. | Proposed; awaiting confirmation. |
| UI-05 | v1 | The page's filters SHALL be the engine's filters (CMP-06). | Proposed; awaiting confirmation. |
| UI-06 | v1 | *browser* The folder view SHALL show both trees in one aligned grid: size, modified time, the newer time marked, status colours (different, left only, right only, minor), and a hatched cell where a side is missing. Big trees SHALL draw only the rows on screen. Double-click SHALL open a file pair; the keyboard SHALL move, open and close folders, select, copy and delete. | Proposed; awaiting confirmation. |
| UI-07 | v1 | *browser* The file view SHALL colour C / C++, Python, JavaScript / JSON, CSS and HTML / XML, show an overview ruler of the changes, copy one change or all changes across, edit, insert and delete lines with undo, show only the changes with 3 lines around them, and save each side. Light and dark themes; Enter / Esc in every dialog. | Proposed; awaiting confirmation. |

## Security

| ID | Ver | Requirement | Status |
|---|---|---|---|
| SEC-01 | v1 | The server SHALL listen on 127.0.0.1 only. Every API call SHALL carry the token written into the page at start, with a local Host header; anything else SHALL be refused (403). This stops other web pages from driving file operations. | Proposed; awaiting confirmation. |
| SEC-02 | v1 | Only files under the page folder SHALL be served. | Proposed; awaiting confirmation. |

## Command line

| ID | Ver | Requirement | Status |
|---|---|---|---|
| CLI-01 | v1 | `twinspect compare L R` SHALL print the entries under a filter (default: differences), or JSON with `--json`. Exit code: 0 identical, 1 differences, 2 error, so it can be used in scripts and CI. | Proposed; awaiting confirmation. |
| CLI-02 | v1 | `--report out.html` SHALL write the HTML report; `twinspect diff A B` SHALL print a unified diff, with the same exit codes. | Proposed; awaiting confirmation. |
| CLI-03 | v1 | `python -m twinspect` SHALL run with no package installed beyond Python 3.9+. | Proposed; awaiting confirmation. |

## Report

| ID | Ver | Requirement | Status |
|---|---|---|---|
| RPT-01 | v1 | The report SHALL be one self-contained HTML page (light and dark): both paths, counts, the entries under the chosen filter with sizes and times, and, optionally, the changed lines of each different text file. | Proposed; awaiting confirmation. |
