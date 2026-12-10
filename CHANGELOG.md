# Changelog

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
