# Developer changelog (why)

## 0.1.0.023 - 2026-12-31

- The maintainer: "freeze rows and columns and show the excel in quick access like folder". TBL-04: tableview.js draws the frozen
  rows at the scroll position (like the header) and the frozen columns in a block of their own (.fz) that is not moved
  sideways. Frozen rows count in the row list, so Next / Prev reach them; reveal() keeps a found row below them. shown() always leaves room to scroll.
- UI-24: only folder compares were kept in Recent (r_compare). r_remember keeps files the user compares by hand; a
  file opened from a folder compare is not kept. The limit of 15 counts per kind, so files never push folders out.
- UI-25, the maintainer: "check box keep live, if not it will keep left and right as editor keep a file open and ask to save". watch()
  holds the side (t.held = its lines as read) and marks it unsaved; edited() tells a held side from one the user changed, so F5
  asks only for real edits. Table rows are kept in t.tres while off. Limits: bytes, pictures and PDF pages are drawn from the file on disk,
  and another table option needs the file, so both read it again (the table says so).
- Found on the way: watch() reloaded both sides when only one had changed (reread() takes the changed side only); Tools > Rules called
  refresh(force); modal() took the value false for "stay open", meant for opts.collect only.
- Filter while scrolled: rows drawn at the old position kept the grid scrolled past its end; build() clears and clamps.
- Browser checks (scratch): tw_freeze_check 31/31, tw_live_check 31/31.

## 0.1.0.022 - 2026-12-27

- The maintainer: "make the 1st column the key in order to compare, use them as anchor". A key column could be picked
  before, but each file opened by order. TBL-03: opts.auto_key (page and workbook send it; the plain call is unchanged),
  _no_key refuses a first column that would pair wrongly - a running row number shifts every row after an insert.
- _pair_keys replaces first come, first served for repeated keys. Right-only rows are placed in one pass (the old loop
  rebuilt its index for each one).

## 0.1.0.021 - 2026-12-15

- The maintainer, two photos of the same folders: in Twinspect `core` showed identical although the right side holds
  a `__pycache__`; asked to show it like their usual folder view. Cause: CMP-03's default leave-out list. Changes:
  CMP-03 v2 (system files only; rules.OLD_DEFAULT_EXCLUDES migrated in Rules.from_dict and on page start, server
  sends old_default_excludes), UI-12 v3 (folders._finish marks only_orphans, shown purple; status kept "diff" so
  filters, counts, report and MCP answers are unchanged), UI-22 (folders._attrs from st_file_attributes; the letters
  r/h/s only - the archive bit is on almost every file), UI-23 (rules.show_left_out: _list keeps excluded entries
  marked, _finish marks their subtrees and recomputes both-sided folders' status without them; counts and
  flat_list skip them; the page sends show_left_out only with `compare`, never with copy / sync / report).
- Tests: the demo tree no longer writes .git / __pycache__ (now compared); test_ops01 uses Thumbs.db as the
  left-out name. UI-22 tested with a fake stat (no Windows here) - the real letters not seen yet.
- Browser checks (scratch): tw_show_check 10/10; tw_tabmenu_check 12/12 after its folder expectation moved from red
  to purple; tw_all_check 8/8, tw_filter_check 17/17, tw_more_check 27/27.

## 0.1.0.020 - 2026-12-15

- The maintainer, from a Windows screenshot (several file tabs, right-click gave the browser's own menu): "I need to
  right click to close them all, like VS Code close to the right". UI-21: app.js tabMenu / sessionMenu / closeTabs
  (one question for all unsaved tabs; Folders and sheet tabs kept).
- Same message: "when there are no differences when orphans are hidden, do not show the folder as red". The
  server's folder status counts items on one side only (folders._dir_status). UI-12 v2: folders.js computeVis works
  out a shown status for folders on both sides while the filter is no_orphans or diffs_no_orphans (F.st, stOf); the
  server status is unchanged (the report, MCP and the other filters keep it).
- Browser check (scratch tw_tabmenu_check.py) 12/12.

## 0.1.0.019 - 2026-12-12

- The maintainer asked for the missing features in order from easiest to hardest, "I want the 3way merge" most;
  FTP left out for now. New: integrate.py (INT-01/02), docs.py (DOC-01), picture route + imageview.js (IMG-01/02),
  textdiff._moves (DIF-16), pdfview.js + vendored pdf.js 6.5.438 minified build (PDF-01), merge3.py + mergeview.js
  (MRG-01..03), folders3.py + folders3.js (MRG-04).
- MRG-01: diff3 by anchors (lines all three keep, via textdiff._line_ops); shared head / tail of a conflict taken
  out. Checked against `git merge-file` on 600 random edits: 353 clean merges identical, conflicts in exactly the
  same cases (test runs 150 of them when git is there).
- MRG-03: git mergetool end to end in a scratch repo: mergetool exited 0 after the result was saved with nothing
  open, git staged the file. Exit 1 when the window closes unsaved or with conflicts open (trustExitCode).
- INT-02: the maintainer worried a registry write by a script could raise an alert on a company machine (script
  hosts writing under HKCU\Software\Classes look like known attack steps). Default is now a Send to entry: one
  .cmd file in the user's SendTo folder; the registry entries only with --registry; --remove deletes both.
- PDF is chosen by the .pdf name, not by "binary": a PDF can be plain ASCII. The folder compare still compares PDFs
  by bytes (the text needs the browser).
- A merge window started by `twinspect merge` opens no empty folder session beside it.

## 0.1.0.018 - 2026-12-12

- At the maintainer's request: every requirement row still proposed marked confirmed by the maintainer 2026-12-12 (75 rows); wording unchanged.

## 0.1.0.017 - 2026-12-11

- The maintainer confirmed TBL-01 v2, TBL-02, UI-18 v2, UI-19, UI-20 and MCP-05. The area counts at the top of
  doc/REQUIREMENTS.md brought up to date.

## 0.1.0.016 - 2026-12-11

- Asked: make the folder a Gemini extension, the code in mcp-servers/twinspect, the launchers in studio. MCP-05:
  git mv (history kept): twinspect/ -> mcp-servers/twinspect/twinspect/, its web/ -> studio/web/, Twinspect.bat,
  twinspect.sh, build_exe.bat, scripts/exe_main.py -> studio/. New: gemini-extension.json (uv run --project, the
  entry mcp-servers/twinspect/twinspect_mcp.py), GEMINI.md, pyproject package-dir + [tool.uv] package = false (no build
  step, no download). server.web_dir(): <repo>/studio/web, in the exe <_MEIPASS>/studio/web (build_exe --add-data
  studio\\web, --paths mcp-servers\\twinspect). Launchers cd to mcp-servers/twinspect before -m twinspect;
  open_in_window's cwd is the package's parent, unchanged. The test starts twinspect_mcp.py and lists the tools.

## 0.1.0.015 - 2026-12-11

- Asked: "make it close faster like a GUI tool". The server ended 180 s after the last ping. UI-20: each page has
  an id, pings carry it; on pagehide the page sends navigator.sendBeacon("/api/bye") with the token in the body
  (a beacon carries no header; only route bye reads it there); App.should_stop: no live page 3 s after a bye and no
  ping since, else 90 s without a ping (Chrome may slow a hidden window's timers to once a minute, so not lower);
  watch every 1 s. A keepalive fetch did not arrive from a closing page; the beacon did. Measured: visible Chromium
  window closed -> server ended in 4.2 s; a reload kept it running.

## 0.1.0.014 - 2026-12-11

- Asked: put the feature list in the About. UI-19: web/about.js (ABOUT_FEATURES, one group per section of
  REQUIREMENTS.md, the test keeps them in step; aboutHtml), wide dialog, two-column grid scrolling inside.

## 0.1.0.013 - 2026-12-11

- Reported: "when I select differences, no orphans, I expect only the different files to appear, not everything; the
  same for all items in the drop menu". 0.1.0.011 switched the view to Differences (which lists orphans) and only from
  All / Both sides / Identical. UI-18 v2: selectDiffs(pred, flt) sets the item's own filter.

## 0.1.0.012 - 2026-12-11

- Reported: "in Excel the two sides are not side by side; I want to see it as a compare". A row was one strip, left
  columns then right columns, in a grid that scrolled sideways as a whole: with a real sheet (15+ columns) the right
  table sat off screen. TBL-01 v2: each half is flex 1 with its cells in an inner strip moved by the CSS variable --hx;
  two scroll bars (#tv-hl, #tv-hr) set it together; the grid scrolls only up and down; row numbers stay put.

## 0.1.0.011 - 2026-12-11

- Asked: "when I right-click multiple files I want the option to compare all, and if I use any of the diffs menu
  it will hide the same". UI-18: folders.js compareSelected (selected file rows + differing files under selected
  folders, de-duplicated by key, confirm above 30) and selectDiffs (switches an All / Both sides / Identical view to
  Differences, then selects among the rows shown). Read "diffs menu" as the Select menu's difference items; the
  Differences view filters already hid the same.

## 0.1.0.010 - 2026-12-11

- Asked: "the session is the Excel file and it loads all the sheets as tabs, as if the workbook were a folder".
  TBL-02: tablediff.sheet_names (workbook.xml only) + tablediff.workbook (each common sheet compared once for its
  status and counts), route `workbook`; app.js openBook makes the session's tabs the sheets (a file tab each with
  `sheet`, the table view fixes lsheet = rsheet = it and hides the sheet pickers). _read_xlsx now gives an empty
  table for a sheet the workbook lacks (it used to fall back to the first sheet, which would compare the wrong one).
  Only a new / file session becomes a workbook session; two workbooks inside a folder compare still open as one tab.

## 0.1.0.009 - 2026-12-11

- Asked: what the compare tool the user knows has that Twinspect lacks; then items 1, 3, 5, 7, 8, 9, 10 of that list.
  - Find / go to line (DIF-13): the hits are computed over the rows in the page (a 100k-line file is one pass), the
    marks use the CSS highlight API so the rendered text and the syntax colours are untouched; a row hidden by Only
    changes switches it off. Browser only.
  - Sync (OPS-08): ops.sync_plan reads the compare tree (no second scan rules of its own), ops.sync runs the
    ticked actions in one journal operation so one Undo restores all; a one-sided folder is one action, a zip one
    file. "Update" never copies a differing file whose source is not newer: listed as left alone.
  - Patch (DIF-14): patch.py on difflib with the files as on disk (rules would make a patch that does not apply);
    no "diff --git" header because git then wants mode lines for /dev/null; checked with `git apply` in the test.
  - Bytes (DIF-15): hexdiff.py; the page asks for 4 KB pieces as it scrolls; next/previous difference found by the
    server by halving 1 MB blocks; the scroll bar is scaled past 12 M px so any size scrolls.
  - Tables (TBL-01): tablediff.py, stdlib only (csv; xlsx = zip + ElementTree: shared strings, inline strings,
    booleans, sparse cells by reference). Order mode pairs a changed block by likeness, not position.
  - Zip as folders (CMP-15): archive.py, path form `<zip>!/<inside>`; members compared by size + CRC without
    unpacking, text rules only when that differs; textio / grep / hexdiff / patch read through it; ops.inside()
    refuses any path into a zip, so copy, delete, save and sync cannot write there.
  - Editor (UI-17): server.editor_cmd knows the line option of the common editors, else a {path} {line} command;
    a file inside a zip is copied out read only to open it. Show in folder: explorer /select, open -R, xdg-open.
- Asked: a filter to choose which files are compared (`*.c;*.h`). The engine had `includes` since 0.1.0.001 but
  only inside the Rules dialog. Now a box on the folder toolbar edits the same `rules.includes` (so sessions,
  the command line and MCP share it) and compares again on Enter / change. Leaving out was only possible through
  the exclude list, which carries the defaults; instead an include entry `-x` / `!x` leaves x out
  (Rules._name_filter, cached per list), `-x/` folders only, so one line in the box says it all. With only
  positive patterns a one-sided folder that held nothing matching showed as an empty orphan: hidden now while
  the filter keeps only some files (filter_tree and computeVis). First a box in the toolbar (it made the
  toolbar wrap at 1366 px; from 1200 px the toolbar now keeps one line, the find box shrinks), then, asked, a full-width
  bar under the toolbar, then, asked, back in the toolbar right after Report, wider (grows up to 520 px), tinted
  while a filter is on. CMP-14.

## 0.1.0.008 - 2026-12-10

- Reported: scrolling up / down not working. Reproduced: the wheel did nothing over the middle strip, the old
  overview bar on the far right and the headers (overflow hidden, no handler), and PageDown / Home / End did
  nothing unless a pane had the focus (after any toolbar click the body has it). Now a wheel handler on the strip
  and headers moves the panes, and keyDown scrolls the pane itself (UI-16). In the XML table PageDown was dead too.
- Asked: in the middle, show which rows differ and click to go there. The far-right ruler moved into the middle
  strip as a map (mapPaint / mapHit / mapWire, shared by the text and the XML table): one mark per hunk (not
  per row) painted once to an offscreen canvas per layout, the view box and the current hunk on each draw, so a
  scroll costs a drawImage. Row marks (.band) beside it, the copy arrows on top but their row lets clicks through.
  The strip is 76 px. DIF-11.
- Asked: go to the next difference. Next / Prev existed; at the last difference they now say so and, pressed
  again, open the next file that differs from the folder session (Folders.nextFile, tree order, both sides,
  differs = the diffs-without-orphans filter), closing the tab left when it is not dirty. DIF-12.
- The XML toolbar wrapped onto two lines since Wrap / Indent were added: those two are only in the text view now.

## 0.1.0.007 - 2026-12-10

- Asked: the exact word that differs marked in red over the row colour, and Python handled with its indentation.
  Marks moved from characters to words (DIF-02 v2): `_TOK` splits a line into words, space runs and signs, and the
  SequenceMatcher runs on those, so 3000u -> 3500u marks 3000u, not one digit. The old "ratio < 0.25 = no marks"
  became "no word in common = mark from the first word to the end", so a rewritten line is red too.
- Indentation (DIF-08): Rules.norm(keep_indent) keeps the leading whitespace exactly for .py/.pyi/.pyw/.yaml/.yml,
  in both the file view and the folder compare (norm_lines takes the name). YAML added because its indent is
  meaning too. Tab against spaces is a difference, not normalised to a width: Python refuses inconsistent mixes.
- Then asked: the exact letters in bold red even inside one word (rows carry lc / rc: a second SequenceMatcher
  on the characters of each replaced word run, clipped to the kept word marks), and a wrap option for both
  files. Wrap keeps the virtual scroll: t.Y holds each row's top, a row as high as its longer side needs at the
  pane's width (columns from a probe row; tabs at stop 4), both panes from the same table so they stay level;
  rows the browser draws taller than counted are measured after drawing and given their real height (hfix).
  The choice is kept in the browser (twinspect.wrap). DIF-10 proposed.
- Then asked: changed rows orange, and "everything fast" with large files. Colours cost nothing. Measured
  (the engine alone, this PC): 100k lines / 1% changed 886 ms at 0.1.0.006 -> 523 ms; 100k / 20% 3492 -> 1753;
  20k all changed 2339 -> 1325; 20k / 1% 125 -> 95. How: lines found once in each file are anchors (longest
  increasing run, O(n log n)) and SequenceMatcher runs only between them (`_line_ops`, SMALL 400); two stretches
  with no line in common are one replace; inside a line the same head and tail tokens are taken off before the
  matcher, a single changed token skips it, and the bold letters are the word minus its common start and end;
  token offsets by accumulate; the indent guard only when a space rule is on; same / minor / del / ins rows no
  longer carry empty ls / rs (smaller answer). A random test (300 edits, scratch) gave no wrong alignment; 3/300
  matched slightly fewer lines than the full matcher, all with swapped lines. In the window (100k lines, 1,000
  changes): open and draw 1.75 s, next difference 18 ms, a scroll jump 18 ms, Wrap on 0.25 s. DIF-04 v2.
- Not done: Python `#` comments for the ignore-comments rule (it is C-style only).

## 0.1.0.006 - 2026-12-10

- Asked: make it an MCP server, after asking whether there is a standard. Text answers use the unified diff of
  git; folders, the XML table and text search have no standard, so they are short lines with marks and a limit.
  twinspect/mcp.py speaks JSON-RPC over stdio itself (no SDK), so "install only Python" holds; checked with the
  official MCP Python SDK client (initialize, list, call). Read only by design: no copy / save tool (MCP-01..04).
- Ignore text matching (CMP-13), the first of the enhancements for big code drops: regenerated files that differ
  only in stamps become minor. Patterns are split by line only (they hold commas); bad ones are skipped.
- 0.1.0.005: history rewritten without assistant attribution lines; the notes file is ignored locally.

## 0.1.0.004 - 2026-12-10

- Asked to see all the containers of two XML files as text, left and right, like a table / CSV, with only
  the differences or all. xmlcompare.table walks both trees with the same matching as compare() (`_match`), puts a
  right-only element after the row of its nearest matched sibling, and keeps a ref per row; copy_row reuses the
  element copy (_replace / _insert / _remove). The page draws only the rows in view (22 px each), so a big ARXML
  stays quick. XML-07, XML-08 proposed.
- Asked: the table on the command line too (XML-09: --table, --csv, --only-diffs; marks in plain ASCII for CMD).
- Asked: search while in folders. A name search was there; added Text inside (SRCH-01, twinspect/grep.py, route
  grep): the page sends the file pairs it has, the server reads each once (binary / >32 MB left out, 30 s, 50000
  files), only paths inside the two roots (an attack test caught `../` before the check was added).
- Reported: drag and drop gave an error on Windows (the "could not find" message: the dropped folder was not near
  the folders in use). UI-10 v2: the open Explorer windows are asked through Shell.Application (PowerShell,
  -EncodedCommand, no window, 8 s) for their folders and selected items - the dragged item is the selected one -
  then a deeper look (4 levels, 6000 folders, 4 s). Not tried on Windows yet: the PowerShell answer is parsed by
  tests with made-up output only.

## 0.1.0.003 - 2026-12-10

- Asked: folders start collapsed. A fresh compare no longer opens every folder (it opened up to 400); recompare of the
  same pair keeps what the user opened; search still shows matches inside closed folders. UI-09 proposed.
- Asked: drag a folder onto the window and it compares. A browser window gets only the name and contents of a
  dropped item, never its path, so `twinspect/locate.py` finds it by name near the folders on screen, recent / saved
  comparisons and home, and keeps a place only when its contents match the page's fingerprint (never by name alone;
  at most 400 folders listed). `/api/locate`; the page shows left / right drop halves. UI-10 proposed.
- Asked: a full refresh and watching files open in tabs. `/api/stat` gives time and size; the page checks every 2 s
  and on focus. Clean sides read again (scroll, Structure / Only changes kept), edited sides get a bar (keep = the
  disk time noted so the save writes over it). F5 per tab, Ctrl+F5 everything. UI-11 proposed.
- Asked: a folder with differences red, icon included. The status was already summed (diff when anything below
  differs); only the icon stayed grey. The icon now takes the status colour. UI-12 proposed.
- Asked (with screenshots of the tool the maintainer replaces): pictures on the toolbar like it, and its dropdowns.
  Own drawings (inline SVG), the labels and the menu entries are plain words; the old tool is not named. Its filter
  list was already ours except "no orphans" (added, CMP-06 v2); its view menu = ours + Always show folders and
  Only compare files (structure `files`, CMP-12: folders without files pruned, statuses summed again). One-side items
  purple (`--orph`), as there. UI-13 proposed; UI-12 reworded before its first commit.
- Asked: several sessions, each folder or file, files opened inside their session, and a menu bar as in the
  maintainer's screenshot. A session holds its own tabs, paths, filter, view and folder state; S.tabs points at
  the shown session's array, so the tab code is unchanged; folders.js keeps one state per session (`fresh`/`use`)
  and a compare writes into the session that asked even if another is shown when it ends. The menu entries call
  the same functions as the buttons and keys. UI-14, UI-15 proposed.
- The area count table in REQUIREMENTS.md had stayed at 36 after 0.1.0.002; now counted from the rows (46).

## 0.1.0.002 - 2026-12-10 - ignore comments

- Asked: hide comment-only changes when comparing C. Rule `ignore_comments` (off by default), CMP-11 v1.
- Language by file extension (C-style set in rules.C_STYLE), so `#` in C is never taken for a comment and
  plain text is untouched. The stripper keeps strings and character literals (`"// x"` is code) and follows
  block comments over lines; a block comment inside a line becomes one space so `a/*x*/b` stays two tokens.
- A line that holds only a comment counts as blank (dropped in the folder compare, a minor row in the file view);
  the file view still shows the real lines.
- Asked: XML / ARXML compared smartly, containers matched by their short names rather than by text lines.
  New twinspect/xmlcompare.py (XML-01..04 v1): expat (stdlib) builds a light tree with line numbers; entity
  declarations are refused and no DTD is read, so a hostile file cannot expand or reach out.
- Identity order: SHORT-NAME, DEFINITION-REF (parameter / reference values have no name of their own), id / name /
  key attribute, name / id child. Each node carries a hash of its content with children sorted, so equal subtrees
  are found at once (unchanged parts are skipped) and a list with one identity pairs equal items before pairing
  the rest in order - one added reference is one change, not a cascade.
- Path shown in two parts: the SHORT-NAME path (where) and the tags below the last named element (what).
- UUID ignored by default: tools rewrite it without any change in meaning.
- Limit 128 MB per file; 20,000 changes at most (marked "+").
- Asked: copy left to right and back, line by line or container by container, so it feels like a professional
  compare tool. Lines: selection on the aligned rows (copyRows = the hunk copy over any row range). Rows are
  redrawn on mousedown, so double-click is read from the click count there (the old dblclick listener went).
- Containers (XML-05/06): the parser keeps each element's byte span (start, end of start tag, end); the window
  sends its texts (unsaved edits included) and the server compares them again, so change number i is the same
  change; `expect` (kind/where/what) refuses a copy if the list is out of date. Copies work on whole lines when
  the element stands on its own lines and re-indent the block to the target (tabs or spaces), else on the exact
  bytes (one-line files). Insert place = after the partner of the nearest earlier matched sibling, else before
  the parent's first child, else inside the parent (an empty <X/> is opened).
- The first change is selected at start and after a copy the next one moves into its place, so Alt+→ repeated
  walks through the list.
- Asked: click and drag a file to the left or right. Folder rows are redrawn on mousedown, so HTML5 drag and drop
  would lose its source element: the drag is mouse events (6 px threshold, ghost label, dashed drop zone over the
  other half, Esc cancels) and the drop calls copySel, so the confirmation and History undo are the same as Copy.
  A plain press on a row of a multi-selection keeps the selection (it may be dragged) and selects only that row
  on release. Dropping files from the system file manager cannot give their paths to a browser page, so it is not
  offered.

## 0.1.0.001 - 2026-12-06 - first version

- Goal: a free-standing folder and file compare tool for everyday copying between project folders (C, Python,
  HTML): folder view, difference / one-side-only filters and copy across. Shape: Python standard library back end
  + HTML window, nothing to install.
- Names are the product's own: "left only / right only" (not another product's terms), own icon and colours.
- Safety first because it writes files: every copy / delete / save backs up what it replaces (Journal, undo newest
  first, skips files changed since); paths must stay inside the compared roots; the API needs a per-start token
  and a local Host header, so another web page in the browser cannot call it (CSRF / DNS rebinding).
- Rows are redrawn on each click (virtual list), so the browser's dblclick never fired on the folder grid: double
  click is read from the mousedown click count (found by the browser run).
- `currentTarget` is null after an `await` / after the event: read it first (Sessions menu, line menu).
- Dialogs focus the first text field, never a list: Enter in a <select> does not press the main button.
- The server stops ~3 minutes after the window stops pinging (closed); Chrome throttles hidden-tab timers to once
  a minute, so a shorter limit would stop it while minimised.
- Browser-checked on the made-up demo (scratch Playwright script, not in the repo): 22 checks, no page errors.
