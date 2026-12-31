// About Twinspect: what it can do, by group (UI-19). One group per section of doc/REQUIREMENTS.md.
const ABOUT_FEATURES = [
  ["Folder compare", [
    "Two folders compared file by file: identical, minor, different, left only, right only or error; the newer side marked",
    "By content (byte by byte, the default) or quick (size and time only); binary files included",
    "Text rules make a file \"minor\": line endings (on by default), spaces, case, blank lines, C-style comments, text matching your own patterns",
    "File filter after Report (e.g. *.c;*.h, -*.bak leaves out), ready-made and recent filters; leave-out names (only system files by default); View > Show left-out items lists them in teal",
    "View: All, Differences, Both sides only, Differences on both sides only, Identical, One side only, Left / right newer, Left / right only",
    "Compare files and folder structure, Only compare files, Ignore folder structure (pair by name), Always show folders",
    "Zip files (.zip, .jar, .whl ...) open as folders, read only",
    "One aligned grid with sizes, times, status colours and coloured folder icons; folders start closed",
    "A folder is red when something inside differs, purple when only items on one side are inside; Windows (r) (h) (s) after a name",
  ]],
  ["File compare", [
    "Side by side, lines aligned, next / previous difference (F8); at the last one, F8 again opens the next file that differs",
    "Changed words in red, the exact letters in bold, changed rows in orange",
    "Copy a change, a line or a selection across; edit, insert and delete lines with undo; save keeps the encoding and line endings",
    "Find in both files (Ctrl+F, F3), go to a line (Ctrl+G), wrap long lines (Alt+Z), a map of every difference in the middle",
    "Colours for C / C++, Python, JavaScript / JSON, CSS, HTML / XML; in Python and YAML the indentation counts",
    "Binary files side by side as bytes (hex and text)",
    "Big files fast: 100,000 lines with 1,000 changes in about half a second",
    "Save as patch (unified diff, as git reads it) for one file pair or the whole folder compare",
    "Moved blocks of lines marked on both sides (⇄), with where each line went",
  ]],
  ["XML compare", [
    "XML and ARXML compared by structure: elements matched by SHORT-NAME or DEFINITION-REF, not by line",
    "Changes listed with their path, or side by side as a table that folds and unfolds",
    "Copy one structure change across; files that differ only in layout are minor (same XML content)",
  ]],
  ["Tables", [
    "Excel (.xlsx .xlsm), CSV and TSV as two tables side by side, half the window each, scrolling together",
    "Rows matched by the first column, another key column or by order, changed cells marked; header row, ignore case, trim spaces, numbers by value",
    "Two Excel workbooks open as one session with a tab per sheet, each tab marked same, differs or one side only",
    "Freeze rows and columns: they stay in place on both sides while the rest scrolls",
    "Filter rows, only changes, save as CSV",
  ]],
  ["Search", [
    "Search by name, or by text inside the files of both sides (Ctrl+Shift+F)",
  ]],
  ["File operations", [
    "Copy left / right by button, by drag and drop or Ctrl+Shift+→ / ←; delete on either or both sides (kept as backup)",
    "Sync the folders: mirror, update one way or both; everything listed first, one Undo reverts it",
    "History and Undo (Ctrl+Z) for every copy, delete and save, the last 50 kept",
    "Compare all: several selected files open each in its own tab; every Select item shows exactly the files it selects",
    "Named sessions and the recent pairs kept",
  ]],
  ["Window", [
    "Several sessions as tabs, each a folder or file compare with its own file tabs",
    "Right-click a tab: close it, the others, those to the right, the saved ones or all; the same for sessions",
    "Menu bar and a toolbar with pictures; light and dark theme",
    "Drop a folder or file from the file manager onto either side",
    "Open files are watched and read again when they change on disk (Keep live), or held as they are like in an editor",
    "Open a file in your editor at the line (Tools > Editor), or show it in its folder",
  ]],
  ["Security", [
    "Listens on this computer only, every call carries the page's token: other web pages cannot drive it",
    "Loads nothing from the internet: works offline",
  ]],
  ["Command line", [
    "twinspect compare L R: exit code 0 identical, 1 differences, 2 error, for scripts and CI; --json, --report",
    "twinspect diff A B: a unified diff, or --table for XML side by side",
    "Plain Python 3.9 or newer, nothing to install",
  ]],
  ["MCP server", [
    "python -m twinspect mcp: compare folders, diff files and XML from an AI assistant; read only; open the window for a person",
  ]],
  ["Pictures", [
    "PNG, JPEG, GIF, BMP, WebP and ICO: side by side, slider, blink, difference in red",
    "How many pixels differ and where, with a colour tolerance; different sizes named",
  ]],
  ["Documents", [
    "Word, PowerPoint and OpenDocument compared as their text: headings, lists, tables, slides, notes",
    "Documents that differ only in layout or properties are minor",
    "PDF as text page by page, or the pages drawn side by side with the pages that look different marked",
  ]],
  ["Three-way merge", [
    "Base, left and right: one-sided changes taken, conflicts decided by a click (left, right, both, base or your own text)",
    "The same results as git's own merge; works as git mergetool, or Session > Three-way merge",
    "Three folders against their ancestor: what each side did, conflicts, the right's changes brought into the left",
  ]],
  ["Integration", [
    "git difftool and mergetool: twinspect setup git",
    "Windows Explorer: Send to > Twinspect compares two selected files or folders (no registry change)",
  ]],
  ["Report", [
    "One self-contained HTML page (light and dark): both paths, counts, the files under the filter, optionally the changed lines",
  ]],
];
function aboutHtml(version, home) {
  const e = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  return `<p><b>Twinspect</b> ${e(version)} · compare folders and files side by side.</p>
    <div class="about">${ABOUT_FEATURES.map(([g, items]) => `<section><h4>${e(g)}</h4><ul>${items.map((i) => `<li>${e(i)}</li>`).join("")}</ul></section>`).join("")}</div>
    <p class="muted" style="margin-top:12px">Settings and backups in ${e(home)} · Help > Keyboard shortcuts lists every key.</p>`;
}
