# Developer changelog (why)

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
