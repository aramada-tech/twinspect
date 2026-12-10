# Developer changelog (why)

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
