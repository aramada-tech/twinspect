# Twinspect

**See what changed. Copy what matters. Undo anything.**

Twinspect compares two folders, or two files, side by side. It shows what differs, what exists on one side only and
which side is newer, then lets you copy changes across in either direction. Every copy, delete and save keeps what it
replaced, so it can be undone.

It runs as a desktop window (Edge or Chrome in app mode) on top of a small local Python server. Nothing needs
installing besides Python 3.9+, and nothing leaves the machine.

![Folder compare](doc/images/folders.png)

## Why Twinspect

| | |
|---|---|
| **Fast on big trees** | Only the rows on screen are drawn; content is compared byte by byte, or by size and time. |
| **Understands XML and ARXML** | Containers are matched by name, not by line: moving or re-indenting is no change. |
| **Safe** | Every copy, delete and save goes to a backup first; History ▸ Undo puts it back. |
| **Several comparisons at once** | Sessions as tabs, each folders or files, each with its own open files. |
| **Scriptable** | The same engine on the command line, with exit codes, HTML reports, JSON and CSV. |
| **For AI assistants** | An MCP server with read-only tools: exact answers in a few lines instead of whole files. |
| **Private** | Runs on your PC only (127.0.0.1); no account, no network, no telemetry. |

![A comparison in five steps](doc/images/workflow.svg)

![Reading the screen](doc/images/legend.svg)

## Features

### Folder compare

- Both trees in one aligned grid with size, modified time and the newer side marked.
- Folders with a difference inside are red; items on one side only are purple; minor differences (only in what the
  rules ignore) are grey. Folders open closed; Expand / Collapse all.
- **Toolbar:** All, Diffs ▾, Same, the view ▾, Minor, Rules, Copy, Delete, Expand, Collapse, Select ▾, Files,
  Refresh, Swap, Report. **Menu bar:** Session, Actions, Edit, Search, View, Tools, Help.
- **Filters (Diffs ▾):** Differences, Both sides only (no orphans), Differences on both sides only, Identical, One
  side only, Left / right newer, Left / right newer and only, Left only, Right only.
- **Views:** compare files and folder structure; only compare files (folders without files are left out); ignore
  folder structure (pair files by name wherever they sit); always show folders.
- **Copy and delete with a safety net.** Copy across with a button, Ctrl+Shift+→ / ←, or by dragging onto the other
  side, after one confirmation. Deleted items go to a backup. **History ▸ Undo** (Ctrl+Z) puts things back.
- **Sync the folders** (Actions menu): mirror left → right, update right, update both (newer wins), update left or
  mirror right → left. Every copy and delete is listed first with a box to untick; the sync is one step that one
  Undo puts back.
- **Zip files as folders:** .zip, .jar, .whl … are opened and their contents compared like a folder (read only).
- **Open in your editor** (Ctrl+E, right-click) at the line - VS Code, Notepad++, Sublime, Vim … set under
  Tools ▸ Editor - or **show the file in its folder**.
- **Save as patch:** every difference as one unified diff that `git apply` takes.

### Search

![Text inside the files](doc/images/search.png)

- **Names** - filter the tree by file or folder name as you type (Ctrl+F).
- **Text inside** - find a text in every file on both sides (Ctrl+Shift+F). Only the files that hold it stay, with
  the number of matching lines on each side; double-click opens the pair at the first hit. Binary files and files
  over 32 MB are left out.

### File compare

![File compare](doc/images/file.png)

- Lines side by side; inside a changed line the **changed words show in red** and the exact letters that differ
  in bold. Colours for C / C++, Python, JavaScript / JSON, CSS and HTML / XML.
- **↩ Wrap** (Alt+Z): long lines fold in both files, so nothing scrolls left and right.
- **Python and YAML:** the indentation counts even when spaces are ignored - a line moved in or out of a block is a
  difference, marked "Indentation changed: 4 spaces → 8 spaces". The status bar shows each side's indent style and
  warns about tabs and spaces mixed; "· Indent" shows them.
- **Map in the middle:** every difference marked between the two files - click one to go there; next / previous
  change (F8), and at the last one F8 again opens the next file that differs; "only the changes" view.
- **Merge and edit:** copy the selected lines, one change or all changes across; edit, insert or delete lines; undo
  inside the tab. Save keeps each file's encoding, line endings and final newline, and refuses a file that changed
  on disk in the meantime.
- **Watches the files:** a file changed by another program is noticed while its tab is open and read again; an unsaved
  edit is kept. Untick **Keep live** to hold both sides as they were opened, like in an editor. F5 reloads a tab, Ctrl+F5 refreshes everything.
- **Find** (Ctrl+F) in both files at once, every match marked, F3 / Shift+F3 to move; **Go to line** (Ctrl+G).
- **Binary files byte by byte:** offset, hex and text of both files, differing bytes marked, Next / Prev from one
  run of differing bytes to the next - quick on files of any size.
- **Save as patch** (More ▾): the pair as a unified diff.
- **Moved lines:** a block deleted in one place and inserted unchanged in another is striped and marked ⇄, each line
  saying where it went.

### Pictures, documents and PDF

- **Pictures** (PNG, JPEG, GIF, BMP, WebP, ICO): side by side, a slider that wipes one over the other, blink, and the
  difference - changed pixels in red. How many pixels differ and where; a colour tolerance; Picture / Bytes switch.
- **Word, PowerPoint, OpenDocument** (.docx .pptx .odt ...): compared as their text - headings, lists, tables, slides
  and notes - read only. In the folder compare, documents that differ only in layout or properties are minor.
- **PDF:** the text page by page, or **Pages**: both PDFs drawn side by side with the pages that look different
  marked. PDFs are read in the window by pdf.js, stored with Twinspect - nothing is downloaded.

### Three-way merge

- **Two versions made from one common ancestor** (base): the changes made on one side only are taken, the same
  change on both sides once, and where both changed the same lines you choose: ← Left, Right →, both in either order,
  the base, or your own text. Three columns - Left | Result | Right - with the open conflicts in red, Next / Prev
  between them (F8), undo, Show base. Save writes the result; a conflict still open is written with git's markers.
- The merge gives the same result as git's own (`git merge-file`) and finds a conflict where git does.
- **Three folders:** base, left and right compared file by file - what each side added, changed or deleted, the
  conflicts and whether they merge cleanly. Double-click a conflict to merge it; "Bring the right's changes into the
  left" copies the right's one-sided changes and writes the clean merges (History > Undo puts it back).
- Session > Three-way merge, or `twinspect merge` (also as git's mergetool, below).

### git and Windows Explorer

```
python -m twinspect setup git [--global|--local] [--default]   # git difftool -t twinspect, git mergetool -t twinspect
python -m twinspect setup explorer                             # Windows: Explorer's Send to menu
```

- **git:** `git difftool -t twinspect` opens each file pair in the window, `git mergetool -t twinspect` the
  three-way merge; git waits until the window is closed, and a merge counts as resolved only when its result was
  saved with no conflict open. `--default` makes Twinspect git's default diff and merge tool; `--remove` takes it out.
- **Explorer:** select two files or two folders, right-click, **Send to > Twinspect** - they are compared. Or send one,
  then the other within 10 minutes. This puts one small file, `Twinspect.cmd`, in your Send to folder and writes
  nothing to the registry; `--remove` deletes it. (`--registry` adds two right-click entries of their own instead.)

### Tables: CSV and Excel

- CSV, TSV and Excel workbooks (.xlsx) as two tables side by side: rows paired by the first column, or another you pick (so a moved
  row is still the same row) or by order, columns by name, changed cells marked.
- Ignore case, trim spaces, numbers by value (1.0 = 1); a sheet per side; filter rows, only changes, Save as CSV.
- **Freeze** rows and columns: right-click a cell, and everything up to it stays in place on both sides.

### XML and ARXML side by side

![XML side by side](doc/images/xml_side_by_side.png)

- Every container, parameter and value on its own row, indented as in the file; the left and right element of one
  container on the **same row**, matched by SHORT-NAME, definition reference, name or id - whatever their order.
- **Only changes** switches between all rows and only the rows that differ (with the containers above them).
- Fold and unfold containers; filter by name or value; F8 jumps to the next difference.
- **→ / ←** copies a whole container (or a value) into the other file, or removes one that exists on one side only.
- **Save as CSV** - the table for Excel: status, path, element, left value, right value, lines.
- **Changes** - the same differences as a list grouped by path. **Text** - the plain line compare.
- UUID attributes are ignored by default.

### Sessions

![Sessions and menu bar](doc/images/sessions_menu.png)

- Several comparisons as tabs. Each is a folder or a file compare with its own paths, filters, view and open files;
  a file opened from a folder comparison opens inside it.
- **+** or Session ▸ New folder compare / New file compare. Save the pairs you use often; recent pairs are one click
  away.

### Drop to compare

- Drag a folder or file from Explorer onto the left or right half of the window (two at once fill both sides), or
  drop two folders on the Twinspect icon.
- A window is told only the name of what is dropped, never its path. Twinspect takes it from the Explorer window it
  was dragged from, or finds it near the folders you compare and checks its contents match.

### Rules

- Content compare (byte by byte) or a quick compare by size and time.
- Ignore line endings, trailing spaces, space changes, all spaces, case, blank lines, or comments in C-style code
  (`/* */` and `//` in .c, .h, .cpp, .java, .js …).
- **Ignore text matching:** regular expressions left out of every line, with ready-made patterns for dates, times,
  "Generated on …" lines and version stamps - a regenerated file that differs only there counts as the same.
- Exclude patterns (`.git`, `__pycache__`, `*.pyc` … by default).
- **Filter** box in the toolbar, next to Report: compare only some files, e.g. `*.c;*.h`; `-*.bak` leaves files out, `-build/` a
  folder. ▾ ready-made and recent filters, Ctrl+Shift+L.

### Use it from an AI assistant (MCP)

Twinspect is also an MCP server, so an AI assistant can compare without reading every file itself - fewer tokens,
and exact answers it cannot make up:

| Tool | Answers |
|---|---|
| `compare_folders` | counts, then one line per file (`≠` differs, `<` left only, `>` right only), newer side |
| `diff_files` | a unified diff, the format of `git diff` |
| `xml_compare` | XML / ARXML changes by path, or the side-by-side table |
| `search_text` | the files that hold a text, lines per side, first line |
| `open_in_window` | opens the pair in the Twinspect window for a person to review |

Every tool only reads; none copies, deletes or saves. Each takes the same rules as the window (for example
`"rules": {"ignore_preset": ["dates", "generated"], "ignore_comments": true}`) and cuts long answers with a note.

Twinspect is a Gemini CLI extension as it is: `gemini-extension.json` starts the server
(`mcp-servers/twinspect/twinspect_mcp.py`) and `GEMINI.md` tells the assistant when to use which tool. Install it
with `gemini extensions install <this folder>`, or add it to any MCP host's configuration:

```json
{
  "mcpServers": {
    "twinspect": { "command": "python", "args": ["C:\\tools\\twinspect\\mcp-servers\\twinspect\\twinspect_mcp.py"] }
  }
}
```

Typical uses: check what an assistant changed against a copy taken before; summarise a new code drop against
the previous one; find where a value is set in two variants.

### Report

One HTML page with the counts, the entries and, optionally, the changed lines - to mail or attach to a review.

### Light and dark

![Dark theme](doc/images/dark.png)

Keyboard first (F1 lists the keys) and it works offline.

## How it works

![How Twinspect works](doc/images/how_it_works.svg)

## Start

```
Windows:  double-click studio\Twinspect.bat     (or:  studio\Twinspect.bat  C:\work\old  C:\work\new)
Linux:    studio/twinspect.sh [LEFT RIGHT]
Any OS:   python -m twinspect [LEFT RIGHT]       (from mcp-servers/twinspect)
```

Without a Chromium browser, the window opens in the default browser.

## Command line

From `mcp-servers/twinspect` (or with it on `PYTHONPATH`):

```
python -m twinspect compare LEFT RIGHT [--filter diffs] [--method content|quick] [--flat] [--files-only] [--no-zip]
                                        [--exclude PAT ...] [--include PAT ...] [--ignore-space-change] [--ignore-comments]
                                        [--xml-as-text] [--xml-ignore-attr NAME ...]
                                        [--report out.html] [--json]
python -m twinspect diff FILE_A FILE_B [-U 3] [--ignore-all-space] ...
python -m twinspect diff A.arxml B.arxml --table [--only-diffs] [--width 160] [--csv out.csv]
python -m twinspect merge BASE LOCAL REMOTE [-o OUT]       three-way merge in the window (folders too)
python -m twinspect merge BASE LOCAL REMOTE --auto [-o OUT] no window: one-sided changes taken, conflicts marked
python -m twinspect difftool A B                            the window on A and B, waiting until it is closed
python -m twinspect mcp                                    an MCP server on stdin / stdout
```

Rules on the command line also take `--ignore-text REGEX` and `--ignore-preset dates|times|generated|stamps`.

Exit codes: 0 = identical, 1 = differences, 2 = error - so a script or a CI job can stop on a difference.

`--table` prints both XML files side by side:

```
   15                   VALUE = 10                                       !    24                   VALUE = 12
   17                 ECUC-TEXTUAL-PARAM-VALUE                           <
                                                                         >    28             ECUC-CONTAINER-VALUE  Delta
   23             ECUC-CONTAINER-VALUE  Beta                             =    10             ECUC-CONTAINER-VALUE  Beta
-- 1 changed, 4 only left, 1 only right, 6 same
```

(`=` same, `~` something inside differs, `!` changed, `<` only left, `>` only right.)

## One file for colleagues without Python

`studio\build_exe.bat` builds `dist\Twinspect.exe` with PyInstaller (fetched for that build only).

## Where things are kept

`%USERPROFILE%\.twinspect` (or `TWINSPECT_HOME`) holds:
- `sessions.json` (saved sessions and recent pairs);
- `backups/` (the last 50 operations, for Undo).

Twinspect never writes into the compared folders, except when you copy, delete or save.

## Develop

```
python scripts/gate.py          all tests + every requirement in doc/REQUIREMENTS.md has a test
python demo/make_demo.py        a made-up pair of projects (C, Python, HTML) to try it on
```

The engine is in `twinspect/`: `folders.py`, `textdiff.py`, `xmlcompare.py`, `grep.py`, `ops.py`, `rules.py`,
`textio.py`, `locate.py`, `report.py`, `sessions.py`, `archive.py` (zips), `patch.py`, `hexdiff.py`, `tablediff.py` and `mcp.py`. It returns plain dicts. The window (`server.py`, `web/`) and
the command line (`cli.py`) are thin layers over it. Standard library only; no build step for the page.

The screenshots are of the made-up demo.

## Licence

Proprietary - see `LICENSE.txt`.

Third-party: pdf.js (Apache License 2.0), in `studio/web/vendor/pdfjs/` with its licence.
