# Twinspect

**See what changed. Copy what matters. Undo anything.**

Twinspect compares two folders, or two files, side by side. It shows what differs, what exists on one side only and
which side is newer, then lets you copy changes across in either direction. Every copy, delete and save keeps what it
replaced, so it can be undone.

It runs as a desktop window (Edge or Chrome in app mode) on top of a small local Python server. Nothing needs
installing besides Python 3.9+, and nothing leaves the machine.

## Features

- **Folder compare.** Both trees appear in one aligned grid with size, modified time and a marked newer side.
  - Colours show **different**, **left only**, **right only** and **minor** files. Minor means the files differ only by
    line endings or whitespace.
  - Big trees stay fast because only the rows on screen are drawn.
- **Sessions.** Several comparisons side by side, each folders or files; a file opened from a folder comparison
  opens inside it. A menu bar (Session, Actions, Edit, Search, View, Tools, Help) besides the toolbar.
- **Toolbar with pictures.** All, Diffs ▾, Same, the view ▾, Minor, Rules, Copy, Delete, Expand, Collapse, Select ▾,
  Files, Refresh, Swap, Report. Folders with differences are red; items on one side only are purple.
- **Filters (Diffs ▾).** All, Differences, Both sides only (no orphans), Differences on both sides only, Identical,
  One side only, Left newer, Right newer, Left newer and left only, Right newer and right only, Left only, Right
  only. A name search is also available.
- **Views.** Compare files and folder structure; Only compare files (folders without files are left out); Ignore
  folder structure (pairs files by name wherever they sit); Always show folders.
- **Rules.**
  - Content compare (byte by byte) or a quick compare by size and time.
  - Ignore line endings, trailing spaces, space changes, all spaces, case, blank lines or comments in C-style
    code (`/* */` and `//` in .c, .h, .cpp, .java, .js …).
  - Exclude patterns (`.git`, `__pycache__`, `*.pyc` … by default) and include patterns (`*.c`, `*.h`, `*.py`).
- **XML and ARXML by structure.** Elements are matched by SHORT-NAME, definition reference, name or id, so moved
  containers, reordered lists and re-indented files are no change. The file view lists changed values and added or
  removed elements by path (`/Package/Module/Container`), with a filter; a click shows the line in the text.
  UUID attributes are ignored by default. **→ / ←** on each change copies a value, inserts or removes a whole
  container, or sets an attribute in the other file (also Alt+→ / Alt+←).
- **File compare.**
  - Shows lines side by side with the changed characters marked.
  - Colours C / C++, Python, JavaScript / JSON, CSS and HTML / XML.
  - Has an overview ruler of all changes, next / previous change, and an "only the changes" view.
- **Merge and edit.**
  - Copy the selected lines (click, Shift+click), one change or all changes across; edit, insert or delete lines.
  - Undo inside the tab.
  - Save keeps each file's encoding, line endings and final newline, and refuses a file that changed on disk in the
    meantime.
- **Copy and delete with a safety net.** Copy across (button, Ctrl+Shift+→ / ←, or drag onto the other side) after one confirmation. Deleted items go to a backup.
  **History ▸ Undo** (or Ctrl+Z) puts things back.
- **Drop folders to compare.** Drag a folder or file from the file manager onto the left or right half of the window (two at once fill both sides), or drop two folders on the Twinspect icon. A window is told only the name and contents of what is dropped, so Twinspect finds it near the folders you compare and checks its contents match.
- **Saved sessions.** Save the folder pairs you use often; recent pairs are one click away.
- **Report.** One HTML page with the counts, the entries and, optionally, the changed lines. You can mail it or
  attach it to a review.
- **Command line for scripts and CI.** `twinspect compare` and `twinspect diff` return exit codes:
  0 = identical, 1 = differences, 2 = error.
- Light and dark themes, keyboard first (F1 lists the keys), and it works offline.

## Start

```
Windows:  double-click Twinspect.bat            (or:  Twinspect.bat  C:\work\old  C:\work\new)
Any OS:   python -m twinspect [LEFT RIGHT]
```

Without a Chromium browser, the window opens in the default browser.

## Command line

```
python -m twinspect compare LEFT RIGHT [--filter diffs] [--method content|quick] [--flat]
                                        [--exclude PAT ...] [--include PAT ...] [--ignore-space-change] [--ignore-comments]
                                        [--xml-as-text] [--xml-ignore-attr NAME ...]
                                        [--report out.html] [--json]
python -m twinspect diff FILE_A FILE_B [-U 3] [--ignore-all-space] ...
```

## One file for colleagues without Python

`build_exe.bat` builds `dist\Twinspect.exe` with PyInstaller (fetched for that build only).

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

The engine is in `twinspect/`: `folders.py`, `textdiff.py`, `ops.py`, `rules.py`, `textio.py`, `report.py` and
`sessions.py`. It returns plain dicts. The window (`server.py`, `web/`) and the command line (`cli.py`) are thin
layers over it. Standard library only; no build step for the page.

## Licence

Proprietary - see `LICENSE.txt`.
