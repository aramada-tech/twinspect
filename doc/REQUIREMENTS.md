# Twinspect requirements

Each row has an ID, a version (`Ver`) and a status. Wording is **proposed** until the maintainer confirms it.
A test proves a row when its name starts with `test_<id>_`, with the ID in lower case and without the dash
(for example `test_cmp01_statuses` proves CMP-01). `python scripts/gate.py` runs every test and lists the rows
that no test proves.

Rows marked *browser* are proved by the browser run on the made-up demo (`demo/make_demo.py`), not by the gate.

**Total: 77 requirements.**

| Area | Count |
|---|---|
| Folder compare (CMP) | 15 |
| File compare (DIF) | 15 |
| XML compare (XML) | 9 |
| Search (SRCH) | 1 |
| File operations (OPS) | 8 |
| Window (UI) | 17 |
| Security (SEC) | 2 |
| Command line (CLI) | 3 |
| Tables (TBL) | 1 |
| Report (RPT) | 1 |
| MCP server (MCP) | 4 |
| **Total** | **76** |

## Folder compare

| ID | Ver | Requirement | Status |
|---|---|---|---|
| CMP-01 | v1 | Two folders SHALL be compared entry by entry by relative path. Each file SHALL get a status: identical, minor, different, left only, right only or error. A folder SHALL be left only / right only when it is on one side only, else different when anything below it differs, else identical. | Proposed; awaiting confirmation. |
| CMP-02 | v1 | A file that differs SHALL name its newer side by modified time, within the rules' time tolerance (default 2 s). An identical file has no newer side. | Proposed; awaiting confirmation. |
| CMP-03 | v1 | Names matching the exclude patterns SHALL be left out (default: .git, .svn, .hg, \_\_pycache\_\_, \*.pyc, .venv, node_modules and system files). When include patterns are given, only matching files SHALL be compared. | Proposed; awaiting confirmation. |
| CMP-04 | v1 | Text files that differ only in what the text rules ignore (line endings by default; optionally trailing spaces, space changes, all spaces, case, blank lines) SHALL be "minor", with the reason. Minor counts as identical unless the user turns that off. | Proposed; awaiting confirmation. |
| CMP-05 | v1 | Two compare methods SHALL be offered: content (byte by byte, the default) and quick (size and modified time only). | Proposed; awaiting confirmation. |
| CMP-06 | v2 | The view SHALL filter by: all, differences, both sides only (no orphans), differences on both sides only, identical, one side only, left newer, right newer, left newer and left only, right newer and right only, left only, right only. A folder SHALL show while something below it shows. | Proposed; awaiting confirmation. |
| CMP-07 | v1 | "Ignore folder structure" SHALL pair files by name wherever they are (several files of one name pair in path order). | Proposed; awaiting confirmation. |
| CMP-08 | v1 | A file on one side and a folder of the same name on the other SHALL be shown as two one-sided entries. | Proposed; awaiting confirmation. |
| CMP-09 | v1 | A missing folder SHALL be refused with its path; an unreadable folder SHALL be listed as an error, never stop the compare. | Proposed; awaiting confirmation. |
| CMP-10 | v1 | Binary files SHALL be compared byte by byte and marked binary. | Proposed; awaiting confirmation. |
| CMP-11 | v1 | Rule "Comments in C-style code" (off by default): in C-style source files, found by extension (.c, .h, .cpp, .java, .js, ...), /\* \*/ and // comments SHALL be left out of the compare, strings and character literals kept. A file that differs only in comments SHALL be minor with the reason "comments"; in the file view, a changed comment and a line that holds only a comment SHALL be minor rows. Other files SHALL compare as before. | Proposed; awaiting confirmation. |
| CMP-12 | v1 | Structure `files` ("Only compare files") SHALL compare as the folder tree but leave out every folder that holds no file below it, on either side, so a folder differs only by its files; the command line takes `--files-only`. | Proposed; awaiting confirmation. |
| CMP-13 | v1 | Rule "Ignore text matching": regular expressions (one per line) whose matches SHALL be left out of every line before text files are compared, in folders, the file view and the command line (`--ignore-text`, `--ignore-preset`); a file that differs only there SHALL be minor with the reason "ignored text (patterns)". Ready-made patterns SHALL be offered: dates (with an optional time), times, whole "generated / created ... on / by" lines, version-control stamps. A pattern that is not valid SHALL be skipped. | Proposed; awaiting confirmation. |
| CMP-14 | v1 | File filter: a Filter box in the folder toolbar, right after Report, SHALL take name patterns split by `;` (e.g. `*.c;*.h`); only files matching one SHALL be compared, `-name` or `!name` SHALL leave matching files and folders out (`-build/` folders only), `*` / `*.*` / empty = every file. While it keeps only some files, a folder left with no file SHALL be hidden. Enter applies, Esc undoes the typing, ✕ clears; the box is marked while a filter is on, the status bar names it, ready-made and recent filters are offered (▾), Ctrl+Shift+L goes to it, its tooltip names the leave-out forms, and the filter is kept with the rules (sessions, next start). The same patterns SHALL work in the rules dialog, `--include` and the MCP rules. | Proposed; awaiting confirmation. |
| CMP-15 | v1 | Zip files (.zip, .jar, .war, .ear, .whl, .nupkg, .vsix, .apk) SHALL be compared as folders (rule "Open zip files as folders", on by default): their contents paired by path, a file inside identical when its size and CRC agree, else the text rules decide minor or different; a zip on one side only lists its contents as one-sided. Excludes and the file filter apply inside. A zip that cannot be read SHALL be compared as a file. A file inside a zip SHALL open in the file view, marked "in a zip, read only"; editing, saving, copying and deleting inside a zip SHALL be refused. | Proposed; awaiting confirmation. |

## File compare

| ID | Ver | Requirement | Status |
|---|---|---|---|
| DIF-01 | v1 | Two text files SHALL be shown side by side with matching lines aligned and filler rows where a side has no line. Each block of changes is one difference, with next / previous. | Proposed; awaiting confirmation. |
| DIF-02 | v2 | Inside a changed line, the changed words SHALL be marked (a word with one changed letter is marked whole; a word is letters, digits and _, or one sign), the row keeping its colour, and inside a marked word the exact letters that differ SHALL be given too (a word on one side only: all its letters). Spaces, case and text that the rules ignore SHALL not be marked, and a mark SHALL hold no spaces at its ends. Two lines with no word in common SHALL be marked from the first word to the end. | Proposed; awaiting confirmation. |
| DIF-03 | v1 | The text rules (CMP-04) SHALL apply to the file compare; lines that differ only by them are shown as minor, not as differences. | Proposed; awaiting confirmation. |
| DIF-04 | v2 | Files of 100,000 lines with 1,000 changes spread over them SHALL compare in about a second, words and letters marked included (common head and tail first, then lines found once in each file as anchors, the matcher only between them; inside a line the same head and tail first), and the alignment SHALL stay correct: both files whole and in order, matched rows equal. | Proposed; awaiting confirmation. |
| DIF-05 | v1 | Reading SHALL keep each file's encoding (UTF-8, UTF-8 with BOM, UTF-16, Windows-1252), line ending and final newline, and saving SHALL write them back unchanged. | Proposed; awaiting confirmation. |
| DIF-06 | v1 | A unified diff SHALL be available (command line, report); hunks whose context touches are printed as one. | Proposed; awaiting confirmation. |
| DIF-08 | v1 | In Python and YAML files (.py, .pyw, .pyi, .yaml, .yml) the indentation SHALL be part of the compare: the space rules SHALL not touch a line's leading spaces and tabs (spaces inside the line still follow them), so a changed indent - 4 spaces against 8, or a tab against spaces - is a difference in the file view and the folder compare. Such a row SHALL carry both indents in words ("4 spaces", "1 tab"), the changed indent SHALL be marked, and each side's indent style SHALL be given: spaces with the usual step, tabs, mixed (tabs and spaces in one file) or none. | Proposed; awaiting confirmation. |
| DIF-09 | v1 | *browser* The changed words SHALL show in dark red on a light red ground inside the changed row's colour (light red on dark red in the dark theme), the exact letters that differ in bold bright red; a changed indent SHALL show hatched, with a red bar by the line number and the tooltip "Indentation changed: 4 spaces → 8 spaces". The button "· Indent" SHALL show the indentation (· a space, → a tab), on by default where indentation matters. The status bar SHALL give the number of indent changes and each side's indent style, "tabs + spaces mixed" in red. | Proposed; awaiting confirmation. |
| DIF-10 | v1 | *browser* The button "↩ Wrap" (Alt+Z) SHALL fold long lines inside both panes, so nothing scrolls left and right: each row SHALL be as high as its longer side needs, both sides staying level, and SHALL fold again when the window changes size. Selecting, editing, copying and next / previous SHALL work as without it. The choice SHALL be kept for the next files opened. | Proposed; awaiting confirmation. |
| DIF-11 | v1 | *browser* The strip between the two sides SHALL hold a map of the whole compare: a mark per difference (orange changed, red only left, green only right), the current one framed, the part in view as a grey box. A click on a mark SHALL go to that difference, a click elsewhere or a drag SHALL scroll there, and the tooltip SHALL name the difference ("Difference 3 of 12 · left line 150 · right line 150"; in the XML table the element). Beside the map, each changed row on screen SHALL be marked in its colour; a click on it SHALL make its difference the current one. The XML table SHALL show its place as "3 of 11". | Proposed; awaiting confirmation. |
| DIF-12 | v1 | *browser* Next (F8) at the last difference, or Prev at the first, SHALL say so and stay; pressed again, it SHALL open the next (previous) file on both sides that differs, in the folder session's order, closing the tab it leaves when that has nothing unsaved. Without a folder compare it SHALL only say so. | Proposed; awaiting confirmation. |
| DIF-13 | v1 | *browser* In the file view, Ctrl+F (or ⌕ Find) SHALL open a find bar over both files: the lines that hold the text counted ("3 of 12 line(s)"), every match on screen marked, Enter / F3 next, Shift+Enter / Shift+F3 previous, match case and whole word options, "not found" shown, Esc closes. Ctrl+G SHALL go to a line of the left or right file and select it. A line hidden by Only changes SHALL be shown when found or gone to. | Proposed; awaiting confirmation. |
| DIF-14 | v1 | Save as patch SHALL write a unified diff (as git and patch read it) of the file pair (file view: More ▾, Tools menu) or of every file that differs in the folder compare (deleted files against /dev/null, new files from /dev/null, binary files named only), with the files as they are on disk; the folder patch SHALL apply with `git apply`. | Proposed; awaiting confirmation. |
| DIF-15 | v1 | Binary files SHALL show side by side as bytes: offset, 16 bytes in hex and as text per side, differing bytes and rows marked, bytes past the shorter file's end counted as different. Bytes SHALL be read as the view needs them; Next / Prev SHALL go to the next / previous run of differing bytes (found by the server, so any size stays quick), the status bar SHALL give how many bytes differ and where the first is, Ctrl+G SHALL go to an offset (hex or decimal). | Proposed; awaiting confirmation. |
| DIF-07 | v1 | *browser* A click SHALL select a line, Shift+click or Shift+↑/↓ a range, Esc clears; double-click edits. Copy to right / Copy to left (toolbar, Alt+→ / Alt+←, right-click "Copy this line / the N selected lines") SHALL copy exactly the selected lines - replacing the other side's lines in those rows, inserting where it has none; with nothing selected, the current difference. The gutter arrows copy a whole difference. Every copy is undoable and saved only by Save. | Proposed; awaiting confirmation. |

## XML compare

| ID | Ver | Requirement | Status |
|---|---|---|---|
| XML-01 | v1 | XML and ARXML files (by extension) SHALL be compared by structure (rule on by default): each element is matched to the element of the same tag and identity on the other side - a SHORT-NAME child, else a DEFINITION-REF child, else an id / name / key attribute, else a short name / id child, else its place among unnamed siblings. Moving an element, the order of siblings and indentation SHALL be no change. | Proposed; awaiting confirmation. |
| XML-02 | v1 | Each change SHALL be listed as changed value, changed attribute, element only left or element only right, with the SHORT-NAME path above it ("/Pkg/Module/Container"), the elements below it (a value named by the last part of its definition, e.g. "ECUC-NUMERICAL-PARAM-VALUE[Limit] / VALUE") and the line on each side. Attributes in the ignore list (default UUID) SHALL be left out. Several elements with one identity (a list of references) SHALL pair equal ones first, then the rest in order. | Proposed; awaiting confirmation. |
| XML-03 | v1 | In the folder compare, XML files that differ in bytes but not in structure SHALL be minor ("same XML content"); others different with the number of XML changes. A file that is not well-formed SHALL be compared as text. Entities SHALL never be expanded and no DTD or external file loaded. The command line `diff` SHALL list the XML changes (exit 0 / 1), `--xml-as-text` compares the lines. | Proposed; awaiting confirmation. |
| XML-04 | v1 | *browser* The file view of two XML files SHALL open on Structure (switchable to Text): the changes grouped by path, filtered by kind and by text; a click SHALL show that line in the text compare. The rules dialog SHALL switch the structure compare and edit the ignored attributes. | Proposed; awaiting confirmation. |
| XML-05 | v1 | One structure change SHALL be copyable either way in the text, the rest of the file untouched: a changed value or element replaces the target element (indented like the target); an element on the source side only is inserted after the nearest matched sibling, else first in its parent (an empty `<X/>` parent is opened); an element on the target side only is removed; an attribute is set, added or removed in the target's start tag. A copy whose list is out of date, or between different root elements, SHALL be refused. | Proposed; awaiting confirmation. |
| XML-06 | v1 | *browser* In Structure, a click SHALL select a change (the first is selected at start), ↑/↓ and Prev / Next move, Enter or double-click shows it in the text. → / ← on the row, the toolbar, Alt+→ / Alt+← and right-click copy it, named by what they do ("Copy to right", "Remove from left" ...); the list refreshes with the next change in its place. Undo and Save as in the text view. | Proposed; awaiting confirmation. |
| XML-07 | v1 | Two XML files SHALL be shown side by side as a table: every element on its own row (its tag, SHORT-NAME, attributes and value, the SHORT-NAME on its element's row), indented as in the file, the left and right element of one match on the same row whatever their order in the files, and a row on one side only left empty on the other. Each row SHALL say same, changed (its own value or attributes), something inside differs, only left or only right. Copying a row SHALL copy the element with everything inside it (or remove it from the side where it is alone); a copy of a same row or of an out-of-date table SHALL be refused. | Proposed; awaiting confirmation. |
| XML-08 | v1 | *browser* Structure SHALL open side by side (XML-07), the change list kept as Changes. Only changes SHALL switch between all rows and only the rows that differ with the rows above them; elements SHALL fold and unfold (Expand all / Collapse all, ← / →); a filter SHALL keep matching rows with the rows above and inside them; F8 / Next SHALL go to the next difference; → / ← on a row, Alt+→ / Alt+← and right-click copy; double-click shows the element in the text; Save as CSV SHALL save status, path, element, left and right value and lines of the rows shown. | Proposed; awaiting confirmation. |
| XML-09 | v1 | `twinspect diff A B --table` SHALL print two XML / ARXML files side by side as in XML-07 (left, a mark - `=` same, `~` something inside differs, `!` changed, `<` only left, `>` only right - and right, indented, cut to the line width, `--width` to set it) and a count line; `--csv FILE` SHALL write the table as CSV (status, path, element, left and right value, lines; Excel opens it); `--only-diffs` SHALL keep only the rows that differ. Exit code 0 same, 1 different, 2 error. | Proposed; awaiting confirmation. |

## Search

| ID | Ver | Requirement | Status |
|---|---|---|---|
| SRCH-01 | v1 | In a folder comparison, Text inside (beside the name search, Search menu, Ctrl+Shift+F) SHALL look for a text in every file of the comparison on both sides and show only the files that hold it, with the folders above them and on each side the number of lines that hold it (0 on a side without it). Binary files and files over 32 MB SHALL be left out and counted; only files inside the two compared folders SHALL be read. Double-click SHALL open the pair at the first line that holds it. Esc or Names SHALL end the search. | Proposed; awaiting confirmation. |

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
| OPS-08 | v1 | Sync the folders (Actions menu, right-click): one of mirror left → right, update right, update both (newer wins), update left, mirror right → left SHALL first list every copy and delete it would do (folders on one side as one item, zips as one file, differing files that are not newer on the copying side left alone), each with a box to untick; Run SHALL do the ticked ones as one operation that one Undo puts back, asking first when something is deleted. | Proposed; awaiting confirmation. |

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
| UI-08 | v1 | *browser* In the folder view, dragging the selection (or the row under the mouse) from one side onto the other SHALL copy it there through the same confirmation as Copy, with the History undo. While dragging, the target side SHALL be marked and a label SHALL name the items and say where they go; a drop on the own side or Esc SHALL do nothing. | Proposed; awaiting confirmation. |
| UI-09 | v1 | *browser* After a compare of a new folder pair, every folder SHALL start closed: only the top level is shown; a folder opens on a click, Enter or Expand all. A search shows the matches inside closed folders. Recomparing the same pair SHALL keep the folders the user opened. | Proposed; awaiting confirmation. |
| UI-10 | v2 | A folder or file dragged from the file manager onto the window SHALL fill the side it is dropped on (left or right half; two at once fill both) and compare when both sides are set. As a window is told only the name and contents of what is dropped, the place SHALL be taken first from the items selected in an open Windows Explorer window (what is dragged from there is selected) when one has that name and kind, else found by name in the folders open in Explorer, near the folders on screen, the recent and saved comparisons and the home folder, and kept only when its contents match - and when none is found there, by a deeper look under the same places, bounded by number of folders and time, (folder: entry names, file sizes, number of entries; file: size and time); several matches SHALL be offered to choose from; none SHALL say so and point to paste, Browse… or dropping on Twinspect's icon (two folders dropped on Twinspect.bat / the exe open compared). | Proposed; awaiting confirmation. |
| UI-11 | v1 | Each file open in a tab SHALL be watched (every 2 s and when the window gets the focus): a side changed or deleted elsewhere SHALL be read again when it holds no unsaved edit, keeping the place in the file (a tab not shown is read when opened); a side with an unsaved edit SHALL get a bar to reload from disk or keep the edit. F5 / ⟳ SHALL read the open file tab again (folders: compare again); Ctrl+F5 SHALL refresh everything - the folders and every file tab, tabs with unsaved edits kept and counted. | Proposed; awaiting confirmation. |
| UI-12 | v1 | *browser* In the folder view a folder's icon SHALL be filled in its status colour, as its name: red when anything inside differs (a file different, or on one side only), purple when the folder is on one side only (an item on one side only - file or folder, name and icon - is purple), the minor colour when only minor changes are inside; an identical folder's icon stays grey. | Proposed; awaiting confirmation. |
| UI-13 | v1 | *browser* The folder view's toolbar SHALL be buttons with a picture over a label: All, Diffs (a dropdown with every filter), Same, the view (a dropdown: Always show folders; Compare files and folder structure; Only compare files; Ignore folder structure), Minor (minor differences count as identical, on / off), Rules, Copy → / ← Copy, Delete, Expand, Collapse, Select (a dropdown: all shown, the differences, the orphans, left only, right only, newer on either side, clear), Files (open the selected pair), Refresh, Swap, Report. The active filter and view SHALL show as pressed. Always show folders SHALL keep folders on both sides shown under any filter. | Proposed; awaiting confirmation. |
| UI-14 | v1 | *browser* The window SHALL hold several sessions side by side as tabs, each a folder compare or a file compare with its own paths, filter, view, folder state and open file tabs. A file opened from a folder session SHALL open inside that session (its own tab row: Folders and its files). A new session (+, or Session menu) SHALL be a folder or a file compare; a new session given two files becomes a file session, folders typed into a file session open a session of their own. A session SHALL be named after what it compares; switching SHALL bring back its paths and tabs; closing one with unsaved files SHALL ask first; files open in any session SHALL be watched (UI-11). | Proposed; awaiting confirmation. |
| UI-15 | v1 | *browser* A menu bar SHALL offer Session (new folder / file compare, save, saved and recent, close tab / session), Actions (compare, refresh, refresh everything, copy right / left, delete, compare the selected files, swap), Edit (undo, history, select all / differences / orphans, clear), Search (find a name, next / previous difference), View (filters, the three views, always show folders, minor, expand / collapse, light / dark), Tools (rules, report, history) and Help (shortcuts, about). Each entry SHALL do what its button or key does and SHALL be greyed where it does not apply to the shown tab. | Proposed; awaiting confirmation. |
| UI-16 | v1 | *browser* The mouse wheel SHALL scroll both files wherever the pointer is on the compare (either side, the strip between them, the file headers; in the XML table the map too). PageUp / PageDown, Home / End and ↑ / ↓ (nothing selected) SHALL scroll the file tab wherever the focus is, also right after a toolbar button; in the XML table they move the selected row by a page, to the first or the last. | Proposed; awaiting confirmation. |
| UI-17 | v1 | Tools ▸ Editor SHALL name the program files open in (empty = each file's own program; ready choices; any command with {path} and {line}). Open in the editor (Ctrl+E, right-click in the folder list and in the file view, More ▾) SHALL open the file at the current line for VS Code, Notepad++, Sublime, Vim, Emacs and JetBrains IDEs; Show in its folder SHALL open the file manager with the file selected. A file inside a zip SHALL be copied out read only first. | Proposed; awaiting confirmation. |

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

## MCP server

| ID | Ver | Requirement | Status |
|---|---|---|---|
| MCP-01 | v1 | `python -m twinspect mcp` SHALL be an MCP server on stdin / stdout (JSON-RPC 2.0, one message per line), standard library only: initialize (the client's protocol version when known, else the newest), tools/list, tools/call, ping; no reply to notifications; parse errors and unknown methods answered as JSON-RPC errors; nothing but protocol messages on stdout. | Proposed; awaiting confirmation. |
| MCP-02 | v1 | Tools SHALL answer briefly: compare_folders (counts, then one line per file under a filter with a mark and the newer side), diff_files (a unified diff, as git), xml_compare (changes with their path, or the side-by-side table of XML-07, only differences by default), search_text (files that hold a text, lines per side, first line). Every tool SHALL take the comparison rules (CMP-13 presets included) and a limit; longer answers SHALL be cut with a note of how many more. | Proposed; awaiting confirmation. |
| MCP-03 | v1 | No MCP tool SHALL copy, delete or save: the compared folders SHALL be unchanged after any call. A wrong path, filter, preset or pattern SHALL be an error answer (isError), never a stopped server; an unknown tool SHALL be a JSON-RPC error. | Proposed; awaiting confirmation. |
| MCP-04 | v1 | open_in_window SHALL start the Twinspect window on two folders or two files for a person to review, and refuse a folder against a file. | Proposed; awaiting confirmation. |

## Tables

| ID | Ver | Requirement | Status |
|---|---|---|---|
| TBL-01 | v1 | CSV, TSV and Excel files (.csv .tsv .tab .xlsx .xlsm; Excel read without any add-on) SHALL open as two tables side by side (Table / Text switch; Excel only as a table): columns paired by header name, rows paired by a chosen key column (the same key = the same row, wherever it is) or by order (equal rows matched, changed rows paired by likeness), changed cells marked, rows on one side only coloured; options header row, ignore case, trim spaces, numbers by value (1.0 = 1); a sheet to pick on each side (the same name by default); filter rows, Only changes, Next / Prev, Save as CSV (status and both values of each column). | Proposed; awaiting confirmation. |
| TBL-02 | v1 | Two Excel workbooks (.xlsx .xlsm) compared in a new compare SHALL open as one session, the workbook, with one tab per sheet like the files of a folder: every sheet name of either workbook (the left's order, then the right's new sheets), each tab marked identical, differs (with its number of changed rows), only left or only right; the first differing sheet opens; each tab is the table compare of that sheet on both sides (a sheet one side lacks shows as an empty table); Ctrl+PgUp / Ctrl+PgDn go to the previous / next sheet. | Proposed; awaiting confirmation. |

## Report

| ID | Ver | Requirement | Status |
|---|---|---|---|
| RPT-01 | v1 | The report SHALL be one self-contained HTML page (light and dark): both paths, counts, the entries under the chosen filter with sizes and times, and, optionally, the changed lines of each different text file. | Proposed; awaiting confirmation. |
