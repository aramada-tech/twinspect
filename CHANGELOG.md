# Changelog

## 0.1.0.023 - 2026-12-31

- Tables: freeze rows and columns. Right-click a cell, or click it and press Freeze: everything up to it stays in place on both sides while
  the rest scrolls. Remembered per pair of files and sheet.
- Excel beside folders: Excel button on the start page, New Excel compare under + and in the Session menu, a file dialog that shows Excel files.
- Recent lists Excel, CSV and other files you compared, not only folders.
- Keep live (checkbox in every file tab, View menu): on, files changed on disk are read again as before. Off, both sides stay as
  they were opened, like in an editor; a bar says what changed, Save asks before it writes over the newer file.
- Closing a file or session with unsaved changes offers Save, Don't save or Cancel.
- Fixed: a change on disk on one side dropped an unsaved edit on the other side.
- Fixed: Tools > Rules dropped unsaved edits of the open file.
- Fixed: Cancel in a yes / no question did not close it.
- Filtering a table while scrolled down no longer shows an empty grid.

## 0.1.0.022 - 2026-12-27

- Tables: rows are matched by the first column by default, so a moved, added or removed row no longer shifts the rest.
  Pick another column or the order under "Match rows by".
- Repeated keys pair the most alike rows; an empty key cell belongs to the key above it.
- Tables with the same data in another order say so.

## 0.1.0.021 - 2026-12-15

- .git, __pycache__, .venv and the like are compared now; only system files (Thumbs.db, desktop.ini, .DS_Store)
  are left out by default.
- A folder whose only differences inside are files or folders on one side is purple; red means a file inside differs.
- On Windows, (r) (h) (s) after a name for read-only, hidden and system.
- View > Show left-out items: names the rules leave out, listed in teal, not counted.

## 0.1.0.020 - 2026-12-15

- Right-click a tab: Close, Close others, Close to the right, Close saved, Close all; the same for sessions.
- With the orphans hidden, a folder whose only differences are files on one side is no longer red.

## 0.1.0.019 - 2026-12-12

- Three-way merge: base, left and right in three columns; one-sided changes taken, conflicts decided by a click
  (left, right, both, base or your own text); Session > Three-way merge and `twinspect merge` (git mergetool).
- Three folders against their ancestor: what each side did, conflicts, the right's changes brought into the left.
- git: `twinspect setup git` makes Twinspect git's difftool and mergetool.
- Windows Explorer: `twinspect setup explorer` puts Twinspect in the Send to menu (no registry change).
- Pictures compared: side by side, slider, blink, difference in red, pixel count, tolerance.
- Word, PowerPoint and OpenDocument compared as their text; PDF as text or page pictures.
- Moved lines marked on both sides.

## 0.1.0.016 - 2026-12-11

- Twinspect is a Gemini CLI extension as it is: `gemini-extension.json` and `GEMINI.md` at the top. The code moved to
  `mcp-servers/twinspect/`, the window's page to `studio/web/`, `Twinspect.bat`, `twinspect.sh` and `build_exe.bat`
  to `studio/`.

## 0.1.0.015 - 2026-12-11

- Closing the window ends Twinspect within a few seconds (was about 3 minutes); a reload keeps it running.

## 0.1.0.014 - 2026-12-11

- Help > About Twinspect lists everything Twinspect can do, by group.

## 0.1.0.013 - 2026-12-11

- Select the differences now shows only the files that differ on both sides (no orphans); every Select item shows
  exactly the files it selects (orphans, left only, right only, newer on either side).

## 0.1.0.012 - 2026-12-11

- Tables (Excel, CSV): the two sides stand side by side, half the window each, however many columns; both scroll
  sideways together (scroll bar under each side, Shift+wheel).

## 0.1.0.011 - 2026-12-11

- Right-click on several selected files: Compare all, each pair in its own tab (of a selected folder, the files that
  differ). Also Edit > Compare all selected.
- Select the differences / orphans / left only / right only / newer first hides the identical files.

## 0.1.0.010 - 2026-12-11

- Two Excel workbooks open as one session with a tab per sheet, like a folder of files: each tab shows whether the
  sheet is identical, differs (and how many rows), or is only on one side. Ctrl+PgUp / Ctrl+PgDn move between sheets.

## 0.1.0.009 - 2026-12-11

- File view: Find in both files (Ctrl+F, F3 / Shift+F3), every match marked; Go to line (Ctrl+G).
- Sync the folders: mirror or update in either direction, or update both; every copy and delete listed first, one
  Undo puts the whole sync back.
- Save as patch: a file pair or the whole folder compare as one unified diff.
- Binary files byte by byte: hex and text side by side, differing bytes marked, Next / Prev between differences.
- Tables: CSV, TSV and Excel (.xlsx) compared row by row (by a key column or by order) and cell by cell.
- Zip files (.zip, .jar, .whl …) open like folders; what is inside is compared, read only.
- Open a file in your editor at the line (Ctrl+E; Tools ▸ Editor: VS Code, Notepad++, …) or show it in its folder.
- Folder compare: a Filter box in the toolbar, next to Report, chooses which files are compared, e.g. `*.c;*.h`. `-*.bak` leaves
  files out, `-build/` a folder. Folders with no matching file are hidden. ▾ offers ready-made and recent filters;
  Enter applies; Ctrl+Shift+L goes to it. Kept with the session.

## 0.1.0.008 - 2026-12-10

- A map of the whole compare in the middle strip, in the file view and the XML table: a mark per difference, click
  it to go there; click elsewhere or drag to scroll. Changed rows on screen are marked beside it, click to select.
- Next (F8) at the last difference says so; press it again for the next file that differs.
- The mouse wheel scrolls everywhere on the compare (also over the middle strip and the headers); PageUp / PageDown /
  Home / End work right after a toolbar click. XML table shows "3 of 11"; Wrap and Indent only in the text view.

## 0.1.0.007 - 2026-12-10

- File compare: the changed words in a changed line show in red, and inside them the exact letters that differ in
  bold; spaces, case and ignored text are not marked.
- "↩ Wrap" (Alt+Z): long lines fold in both files, no scrolling left and right; the rows stay level.
- Changed lines have an orange background.
- Faster on big files: 100,000 lines with 1,000 changes compare in about half a second (was about one second).
- Python and YAML: the indentation counts even when spaces are ignored. A changed indent is marked, with
  "Indentation changed: 4 spaces → 8 spaces" on the line; the status bar gives each side's indent style and warns
  when tabs and spaces are mixed. "· Indent" shows the spaces and tabs.

## 0.1.0.006 - 2026-12-10

- MCP server: `python -m twinspect mcp` - an AI assistant compares folders, files, XML and searches text without
  reading every file. Five read-only tools; standard library only.
- Rule "Ignore text matching": regular expressions left out of every line, with ready-made patterns for dates,
  times, "generated on" lines and version stamps (`--ignore-text`, `--ignore-preset`).

## 0.1.0.004 - 2026-12-10

- XML / ARXML side by side: every element on its own row, left and right of one container on the same row, folding,
  Only changes, copy a whole container either way, Save as CSV. The change list stays as Changes.
- Command line: `twinspect diff A.arxml B.arxml --table` (side by side), `--csv FILE`, `--only-diffs`.
- Folder compare: Text inside - find a text in the files on both sides (Ctrl+Shift+F); hits per side; double-click
  opens the file at the first hit.
- Drop a folder or file on the window: on Windows it is taken from the Explorer window it was dragged from; a
  deeper look when it is not near the folders in use.
- README: screenshots and drawings (how it works, five steps, reading the screen).

## 0.1.0.003 - 2026-12-10

- Several sessions side by side, each a folder or a file compare; a file opened from a folder session opens inside
  it. New session with + or the Session menu.
- A menu bar: Session, Actions, Edit, Search, View, Tools, Help.
- Folder compare: folders start closed; open one with a click, Enter or Expand all.
- A folder's icon is red when something inside differs, purple when it is on one side only; items on one side only
  are purple.
- Folder toolbar as picture buttons: All, Diffs ▾ (every filter), Same, view ▾ (Always show folders, Compare files
  and folder structure, Only compare files, Ignore folder structure), Minor, Rules, Copy, Delete, Expand, Collapse,
  Select ▾, Files, Refresh, Swap, Report. New filter "Both sides only (no orphans)"; command line `--files-only`.
- Drag a folder or file from the file manager onto the left or right half of the window (or two at once) to compare.
  Dropping two folders on the Twinspect icon also opens them compared.
- Open file tabs are watched: a file changed elsewhere is read again (your place kept); if you have unsaved edits, a
  bar offers Reload from disk or Keep my edit. F5 / ⟳ reads the file tab again, Ctrl+F5 refreshes everything.

## 0.1.0.002 - 2026-12-10

- New rule "Comments in C-style code": /* */ and // comments in .c, .h, .cpp, .java, .js ... files are left out
  of the compare (files differing only in comments are minor). Command line: `--ignore-comments`.
- XML and ARXML compared by structure: elements matched by SHORT-NAME, definition, name or id, so order and layout
  are no change; the file view opens on a Structure list of changed values, added and removed elements (click =
  the line in the text). Ignored attributes (default UUID) in Rules. Command line: `diff` lists the XML changes,
  `--xml-as-text` compares lines.
- Copy line by line: click a line (Shift for a range) and Copy to right / left (Alt+→ / Alt+←, right-click).
- Copy container by container in Structure: → / ← on each change (also Alt+→ / Alt+← and right-click) copies a
  value, inserts or removes a whole container, or sets an attribute in the other file; undo and Save as usual.
- Drag files and folders from one side onto the other to copy them (same confirmation and undo as Copy).

## 0.1.0.001 - 2026-12-06

- First version: folder compare (11 filters, ignore folder structure, rules, newer side), file compare (side by
  side, changed characters, syntax colours for C / Python / JS / CSS / HTML, overview ruler, only-changes view),
  copy across and delete with History and Undo, edit and save files in their own format, sessions and recent
  pairs, HTML report, command line `compare` / `diff` with exit codes, light and dark themes.
