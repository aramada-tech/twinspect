# Twinspect

Twinspect compares two folders or two files and answers exactly what differs. Use its tools instead of reading
both sides yourself: the answers are short, exact and cost far fewer tokens.

| Tool | Use it to |
|---|---|
| `compare_folders` | see which files differ, exist on one side only, or are newer (`≠` differs, `<` left only, `>` right only) |
| `diff_files` | get a unified diff of two text files (the format of `git diff`) |
| `xml_compare` | compare two XML / ARXML files by structure: changes by path, or the side-by-side table |
| `search_text` | find the files of both sides that hold a text, with the lines |
| `open_in_window` | open the pair in the Twinspect window so the person can review it |

Rules:

- Every tool only reads. None copies, deletes or saves. To change files, the person uses the window.
- Start with `compare_folders` on folders, then `diff_files` / `xml_compare` on the files that differ.
- Rules are the same as the window's, e.g. `"rules": {"ignore_preset": ["dates", "generated"], "ignore_comments": true}`
  to leave out regenerated stamps or comments.
- Long answers are cut with a note; narrow with a filter (`*.c;*.h`) or a sub-folder rather than asking again.
- When the person should look themselves, offer `open_in_window`.
