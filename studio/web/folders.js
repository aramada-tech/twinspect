/* Twinspect - the Folders tab: start page, the two folder trees side by side, filters, copy / delete, report. */
"use strict";
const Folders = (() => {
  const { $, $$, esc, api, toast, fail, status, modal, menu, store, S, P } = Twin;
  const RH = 24;
  /* toolbar pictures (UI-13): small drawings in their own colours, a label under each */
  const sv = (body, w = 22) => `<svg width="${w}" height="22" viewBox="0 0 22 22" aria-hidden="true">${body}</svg>`;
  const IC = {
    all: sv('<g stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M11 3v16M4 7l14 8M18 7L4 15"/></g>'),
    diffs: sv('<g stroke="#d23b2e" stroke-width="2.6" stroke-linecap="round"><path d="M4 8h14M4 14h14M14 3L8 19"/></g>'),
    same: sv('<g stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M4 8h14M4 14h14"/></g>'),
    view: sv('<path d="M2 11c3-5 6-7 9-7s6 2 9 7c-3 5-6 7-9 7s-6-2-9-7z" fill="#eef3fb" stroke="#4a5a74" stroke-width="1.5"/><circle cx="11" cy="11" r="3.6" fill="#2f6fdf"/><circle cx="11" cy="11" r="1.4" fill="#0b1830"/>'),
    minor: sv('<g fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M4 9c2-2 4-2 7 0s5 2 7 0M4 15c2-2 4-2 7 0s5 2 7 0"/></g>'),
    rules: sv('<g stroke="#4a5a74" stroke-width="2" stroke-linecap="round"><path d="M4 6h14M4 11h14M4 16h14"/></g><circle cx="8" cy="6" r="2.4" fill="#f2b632" stroke="#8a5a00"/><circle cx="14" cy="11" r="2.4" fill="#4caf6a" stroke="#1d6b38"/><circle cx="9" cy="16" r="2.4" fill="#2f6fdf" stroke="#173f8a"/>'),
    copyR: sv('<path d="M3 8h9V4l7 7-7 7v-4H3z" fill="#f4b524" stroke="#9a6a00" stroke-width="1.2" stroke-linejoin="round"/>'),
    copyL: sv('<path d="M19 8h-9V4l-7 7 7 7v-4h9z" fill="#f4b524" stroke="#9a6a00" stroke-width="1.2" stroke-linejoin="round"/>'),
    del: sv('<path d="M6 6h10l-1 13H7z" fill="#f3d4d1" stroke="#b42318" stroke-width="1.5"/><path d="M4 6h14M9 3h4" stroke="#b42318" stroke-width="1.8" stroke-linecap="round"/><path d="M9.5 9v7M12.5 9v7" stroke="#b42318" stroke-width="1.3"/>'),
    expand: sv('<g stroke="#4a5a74" stroke-width="1.5" fill="none"><path d="M6 6v12M6 10h5M6 16h5"/></g><rect x="2.5" y="2" width="7" height="5" rx="1" fill="#e9b949" stroke="#8a6200"/><rect x="11" y="8" width="7" height="4.5" rx="1" fill="#e9b949" stroke="#8a6200"/><rect x="11" y="14" width="7" height="4.5" rx="1" fill="#e9b949" stroke="#8a6200"/><path d="M17 4h4M19 2v4" stroke="#1d8a45" stroke-width="1.8"/>'),
    collapse: sv('<g stroke="#4a5a74" stroke-width="1.5" fill="none"><path d="M6 6v10M6 10h5M6 15h5"/></g><rect x="2.5" y="2" width="7" height="5" rx="1" fill="#e9b949" stroke="#8a6200"/><path d="M12 10h6M12 15h6" stroke="#8a93a6" stroke-width="2" stroke-linecap="round"/><path d="M16 4h5" stroke="#b42318" stroke-width="1.8"/>'),
    select: sv('<path d="M4 12l5 5L19 5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/><path d="M3 7l3 3 5-6" fill="none" stroke="#8a93a6" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>'),
    files: sv('<path d="M3 3h7l3 3v12H3z" fill="#fff" stroke="#4a5a74" stroke-width="1.3"/><path d="M9 6h7l3 3v11H9z" fill="#eef3fb" stroke="#2f6fdf" stroke-width="1.3"/><path d="M11 12h6M11 15h6" stroke="#d23b2e" stroke-width="1.4"/>'),
    refresh: sv('<path d="M17.5 8A7 7 0 0 0 4.5 9" fill="none" stroke="#1d8a45" stroke-width="2.3" stroke-linecap="round"/><path d="M18.5 3.5v5h-5" fill="none" stroke="#1d8a45" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/><path d="M4.5 14a7 7 0 0 0 13 -1" fill="none" stroke="#e08a00" stroke-width="2.3" stroke-linecap="round"/><path d="M3.5 18.5v-5h5" fill="none" stroke="#e08a00" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>'),
    swap: sv('<path d="M3 8h13M12 4l4 4-4 4" fill="none" stroke="#2f6fdf" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M19 15H6M10 11l-4 4 4 4" fill="none" stroke="#c7731a" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'),
    report: sv('<path d="M5 2h9l4 4v14H5z" fill="#fff" stroke="#4a5a74" stroke-width="1.4"/><path d="M8 9h7M8 12h7M8 15h5" stroke="#8a93a6" stroke-width="1.4"/><circle cx="16" cy="17" r="3.2" fill="#2f6fdf"/>'),
  };
  const QUICK = [["all", "All"], ["diffs", "Differences"], ["same", "Identical"], ["orphans", "One side only"]];
  const MID = { same: "=", minor: "≈", diff: "≠", left_only: "◀", right_only: "▶", error: "!" };
  const TIP = { same: "Identical", minor: "Differs only in ignored text (see Rules)", diff: "Different", left_only: "Only on the left",
    right_only: "Only on the right", error: "Could not be read",
    oin: "Only items on one side inside", out: "Left out by the rules - shown, not compared" };
  MID.oin = "≠"; MID.out = "";
  const ICON_DIR = '<svg width="15" height="13" viewBox="0 0 16 13"><path d="M1 2.2C1 1.5 1.5 1 2.2 1h3.6l1.6 1.6h6.4c.7 0 1.2.5 1.2 1.2v7.4c0 .7-.5 1.2-1.2 1.2H2.2C1.5 12.4 1 11.9 1 11.2z" fill="currentColor" opacity=".55"/></svg>';
  const ICON_FILE = '<svg width="12" height="14" viewBox="0 0 12 14"><path d="M1.5.5h6l3 3v9.5c0 .3-.2.5-.5.5h-8.5c-.3 0-.5-.2-.5-.5V1c0-.3.2-.5.5-.5z" fill="none" stroke="currentColor" opacity=".6"/></svg>';

  // each session keeps its own folder state (UI-14); F is the shown session's
  const fresh = () => ({ res: null, pair: "", open: new Set(), sel: new Set(), cur: -1, anchor: -1, rows: [], vis: new Map(), el: null, scroll: 0 });
  let F = fresh();
  const key = (n) => (n.l ? n.l.rel : "") + "|" + (n.r ? n.r.rel : "");

  // ------------------------------------------------------------------------------------- filtering
  function fileMatch(n, flt) {
    const st = n.status, nw = n.newer, R = S.rules;
    const differs = st === "diff" || st === "error" || (st === "minor" && !R.minor_is_same);
    switch (flt) {
      case "diffs": return differs || st === "left_only" || st === "right_only";
      case "no_orphans": return st !== "left_only" && st !== "right_only";
      case "diffs_no_orphans": return differs;
      case "same": return st === "same" || (st === "minor" && R.minor_is_same);
      case "orphans": return st === "left_only" || st === "right_only";
      case "left_newer": return differs && nw === "left";
      case "right_newer": return differs && nw === "right";
      case "left_newer_left_only": return (differs && nw === "left") || st === "left_only";
      case "right_newer_right_only": return (differs && nw === "right") || st === "right_only";
      case "left_only": return st === "left_only";
      case "right_only": return st === "right_only";
      default: return true;
    }
  }
  /** Text inside the files (SRCH-01): every file pair of the result is searched on the server. */
  async function grep(text) {
    text = String(text || "");
    if (!text.trim()) { F.grep = { text: "" }; return rebuild(); }
    const files = [];
    const walk = (n) => { for (const c of n.children || []) { if (c.kind === "file") files.push(c); else walk(c); } };
    walk(F.res.root);
    const st = F;
    let r;
    try { r = await api("grep", { left: F.res.left, right: F.res.right, text, case: false, pairs: files.map((n) => [n.l ? n.l.rel : null, n.r ? n.r.rel : null]) }, { label: "Searching " + files.length + " file(s) for “" + text + "”…" }); }
    catch (e) { return fail(e); }
    if (st !== F) return;
    if (r.error) return toast(r.error, true);
    const hits = new Map();
    Object.entries(r.hits).forEach(([i, h]) => hits.set(files[+i].id, h));
    F.grep = { text, done: text, hits, res: r, count: hits.size };
    F.cur = -1;
    if (F.el) mount(null, F.el);
    toast(hits.size ? `“${text}” is in ${hits.size} file(s) (${r.files} read in ${r.took}s${r.skipped ? ", " + r.skipped + " binary or too big" : ""}). Double-click one to open it at the first hit.` : `“${text}” is in none of the ${r.files} file(s).`);
  }
  /* the name filter (CMP-14): patterns kept in S.rules.includes; "-x" / "!x" leaves x out */
  const FILTER_PRESETS = [["*.c;*.h", "C sources and headers"], ["*.c;*.h;*.cpp;*.hpp;*.cc;*.hh", "C and C++"],
    ["*.py", "Python"], ["*.xml;*.arxml", "XML and ARXML"], ["*.json;*.yaml;*.yml", "JSON and YAML"],
    ["*.txt;*.md", "Text and Markdown"], ["-*.bak;-*.tmp;-*.log", "All but backups, temp files and logs"]];
  const filterText = () => (S.rules.includes || []).join(";");
  const parseFilter = (t) => String(t || "").split(/[;,\s]+/).map((x) => x.trim()).filter(Boolean);
  function nameFiltered() { return (S.rules.includes || []).some((x) => !/^[-!]/.test(x) && x !== "*" && x !== "*.*"); }
  function setNameFilter(t) {
    const v = parseFilter(t);
    if (v.join(";") === filterText()) return;
    S.rules = Object.assign({}, S.rules, { includes: v });
    store.set("rules", S.rules);
    if (v.length) {
      const rec = [v.join(";")].concat((store.get("recentFilters") || []).filter((x) => x !== v.join(";"))).slice(0, 8);
      store.set("recentFilters", rec);
    }
    toast(v.length ? "Filter: " + v.join(";") : "Filter cleared - every file is compared.");
    refresh(true);
  }
  function filterMenu(x, y) {
    const cur = filterText(), tick = (b) => (b ? "✓ " : "   ");
    const rec = (store.get("recentFilters") || []).filter((r) => !FILTER_PRESETS.some((p) => p[0] === r));
    menu(x, y, [
      { label: tick(!cur) + "All files", run: () => setNameFilter("") },
      { head: "Ready-made" }, ...FILTER_PRESETS.map(([v, l]) => ({ label: tick(cur === v) + l + "   " + v, run: () => setNameFilter(v) })),
      ...(rec.length ? [{ head: "Recent" }, ...rec.map((v) => ({ label: tick(cur === v) + v, run: () => setNameFilter(v) }))] : []),
      "-", { label: "Edit the filter", key: "Ctrl+Shift+L", run: () => api_.focusFilter() },
      { label: "Leave-out names and other rules…", run: async () => { if (await Twin.rulesDialog()) refresh(); } }]);
  }

  function computeVis() {
    F.vis = new Map();
    const q = F.grep ? "" : S.search.toLowerCase();
    const gh = F.grep && F.grep.hits;
    const walk = (n) => {
      let v;
      if (n.kind === "file") v = (gh ? gh.has(n.id) : (S.showOut || fileMatch(n, S.filter))) && (!q || n.name.toLowerCase().includes(q));
      else {
        v = false;
        for (const c of n.children || []) if (walk(c)) v = true;
        if (!v && S.alwaysFolders && !q && !gh && n.l && n.r) v = true;              // Always show folders (UI-13)
        if (!v && S.showOut && !gh && !q && !(n.children || []).length) v = true;   // UI-23: everything shown
        if (!v && !gh && !nameFiltered() && !(n.children || []).length && (n.status === "left_only" || n.status === "right_only"))
          v = fileMatch(n, S.filter) && (!q || n.name.toLowerCase().includes(q));
      }
      F.vis.set(n.id, v); return v;
    };
    if (F.res) walk(F.res.root);
    // UI-21: with the orphans hidden, a folder on both sides is coloured by what is still shown - one whose only
    // differences are files on one side is no longer red (the server's status counts them).
    F.st = null;
    if (F.res && (S.filter === "no_orphans" || S.filter === "diffs_no_orphans")) {
      F.st = new Map();
      const R = S.rules;
      const dirSt = (n) => {
        let st = "same";
        for (const c of n.children || []) {
          if (c.left_out) continue;
          const s = c.kind === "dir" && c.l && c.r ? dirSt(c) : c.status;
          if (s === "left_only" || s === "right_only") continue;
          if (s === "diff" || s === "error" || (s === "minor" && !R.minor_is_same)) st = "diff";
          else if (s === "minor" && st === "same") st = "minor";
        }
        if (n.status === "diff" && !(n.children || []).length) st = "diff";      // a folder that differs by itself
        F.st.set(n.id, st); return st;
      };
      dirSt(F.res.root);
    }
  }
  // UI-23 teal for left-out items; UI-12 v3 purple for a folder whose only differences inside are on one side
  const stOf = (n) => n.left_out ? "out" : (n.kind === "dir" && F.st && F.st.get(n.id)) || (n.only_orphans ? "oin" : n.status);
  function flatten() {
    const out = [];
    const walk = (n, depth) => {
      for (const c of n.children || []) {
        if (!F.vis.get(c.id)) continue;
        out.push({ n: c, d: depth });
        if (c.kind === "dir" && (F.open.has(key(c)) || S.search || (F.grep && F.grep.hits))) walk(c, depth + 1);
      }
    };
    if (F.res) walk(F.res.root, 0);
    F.rows = out;
  }

  // ------------------------------------------------------------------------------------------ views
  function mount(tab, el) {
    F.el = el;
    if (!F.res) return startPage(el);
    const on = (b) => b ? " on" : "";
    const diffKeys = ["diffs", "no_orphans", "diffs_no_orphans", "orphans", "left_newer", "right_newer", "left_newer_left_only", "right_newer_right_only", "left_only", "right_only"];
    const diffOn = diffKeys.includes(S.filter);
    el.innerHTML = `<div class="toolbar tbar">
      <button class="tb${on(S.filter === "all")}" id="tb-all" title="Show everything">${IC.all}<span>All</span></button>
      <div class="tb-split${on(diffOn)}"><button class="tb${on(diffOn)}" id="tb-diffs" title="${diffOn ? esc(S.info.filters[S.filter]) : "Show the differences"}">${IC.diffs}<span>Diffs</span></button><button class="tb-dd" id="tb-diffs-dd" title="More filters">▾</button></div>
      <button class="tb${on(S.filter === "same")}" id="tb-same" title="Show only identical files">${IC.same}<span>Same</span></button>
      <div class="tsep"></div>
      <div class="tb-split"><button class="tb" id="tb-view" title="${esc(VIEWS_LBL[S.structure] || "")}">${IC.view}<span>${VIEW_SHORT[S.structure] || "View"}</span></button><button class="tb-dd" id="tb-view-dd" title="How folders are compared">▾</button></div>
      <button class="tb${on(S.rules.minor_is_same)}" id="tb-minor" title="Minor differences (only in what the rules ignore) count as identical">${IC.minor}<span>Minor</span></button>
      <button class="tb" id="tb-rules" title="How files are compared; names to leave out">${IC.rules}<span>Rules</span></button>
      <div class="tsep"></div>
      <button class="tb" id="tb-cr" title="Copy the selection to the right (Ctrl+Shift+→)">${IC.copyR}<span>Copy →</span></button>
      <button class="tb" id="tb-cl" title="Copy the selection to the left (Ctrl+Shift+←)">${IC.copyL}<span>← Copy</span></button>
      <button class="tb" id="tb-del" title="Delete the selection (Delete)">${IC.del}<span>Delete</span></button>
      <div class="tsep"></div>
      <button class="tb" id="tb-exp" title="Open every folder">${IC.expand}<span>Expand</span></button>
      <button class="tb" id="tb-col" title="Close every folder">${IC.collapse}<span>Collapse</span></button>
      <div class="tb-split"><button class="tb" id="tb-sel" title="Select every row shown (Ctrl+A)">${IC.select}<span>Select</span></button><button class="tb-dd" id="tb-sel-dd" title="Select by status">▾</button></div>
      <button class="tb" id="tb-files" title="Compare the selected files (Enter)">${IC.files}<span>Files</span></button>
      <div class="tsep"></div>
      <button class="tb" id="tb-ref" title="Compare again (F5); Ctrl+F5 refreshes every tab">${IC.refresh}<span>Refresh</span></button>
      <button class="tb" id="tb-swap" title="Swap left and right">${IC.swap}<span>Swap</span></button>
      <button class="tb" id="tb-rep" title="Save an HTML report of this comparison">${IC.report}<span>Report</span></button>
      <div class="fbar${filterText() ? " on" : ""}" title="Which files are compared. Patterns split by ; (e.g. *.c;*.h). -name or !name leaves files out (-*.bak); a name ending in / is a folder (-build/). Empty = every file. Enter to apply; Ctrl+Shift+L to get here.">
        <label for="fl-filter">Filter</label>
        <div class="fbar-box"><input id="fl-filter" spellcheck="false" placeholder="*.*  e.g. *.c;*.h - Enter" value="${esc(filterText())}">${filterText() ? '<button class="ghost icon" id="fl-filter-x" title="Clear the filter: compare every file">✕</button>' : ""}<button class="fbar-dd" id="fl-filter-dd" title="Ready-made and recent filters">▾</button></div>
      </div>
      <div class="grow"></div>
      <div class="seg fl-mode"><button id="fl-names" class="${F.grep ? "" : "on"}" title="Find by file or folder name, as you type">Names</button><button id="fl-text" class="${F.grep ? "on" : ""}" title="Find a text inside the files, on both sides (Enter to search)">Text inside</button></div>
      <input id="fl-find" class="search" placeholder="${F.grep ? "Text inside the files - Enter" : "Find a name (Ctrl+F)"}" value="${esc(F.grep ? F.grep.text : S.search)}">
      ${F.grep && F.grep.hits ? `<span class="fl-hits" title="Files that hold the text">${F.grep.count} file(s)${F.grep.res.truncated ? "+" : ""}</span><button class="ghost icon" id="fl-gx" title="Clear the text search (Esc)">✕</button>` : ""}
    </div>
    <div class="fgrid">
      <div class="fhead"><div class="l">${esc(short(F.res.left))}</div><div class="num">Size</div><div>Modified</div><div></div>
        <div class="r">${esc(short(F.res.right))}</div><div class="num">Size</div><div>Modified</div></div>
      <div class="fscroll" tabindex="0"><div class="fspacer"></div></div>
    </div>`;
    const dd = (id, items) => $(id, el).addEventListener("click", (e) => { const r = e.currentTarget.parentElement.getBoundingClientRect(); menu(r.left, r.bottom + 4, items()); });
    $("#tb-all", el).addEventListener("click", () => setFilter("all"));
    $("#tb-diffs", el).addEventListener("click", () => setFilter("diffs"));
    $("#tb-same", el).addEventListener("click", () => setFilter("same"));
    dd("#tb-diffs-dd", () => diffKeys.map((k) => ({ label: (k === S.filter ? "✓ " : "   ") + S.info.filters[k], run: () => setFilter(k) })));
    const views = () => [
      { label: (S.alwaysFolders ? "✓ " : "   ") + "Always show folders", run: () => Folders.toggleAlways() }, "-",
      ...Object.entries(VIEWS_LBL).map(([k, l]) => ({ label: (k === S.structure ? "● " : "   ") + l, run: () => setStructure(k) }))];
    $("#tb-view", el).addEventListener("click", (e) => { const r = e.currentTarget.getBoundingClientRect(); menu(r.left, r.bottom + 4, views()); });
    dd("#tb-view-dd", views);
    $("#tb-minor", el).addEventListener("click", () => Folders.toggleMinor());
    $("#tb-rules", el).addEventListener("click", async () => { if (await Twin.rulesDialog()) refresh(); });
    const fin = $("#fl-filter", el);
    fin.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); setNameFilter(fin.value); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); fin.value = filterText(); fin.blur(); }
    });
    fin.addEventListener("change", () => setNameFilter(fin.value));
    if ($("#fl-filter-x", el)) $("#fl-filter-x", el).addEventListener("click", () => setNameFilter(""));
    $("#fl-filter-dd", el).addEventListener("click", (e) => { const r = e.currentTarget.parentElement.getBoundingClientRect(); filterMenu(r.left, r.bottom + 2); });
    $("#tb-cr", el).addEventListener("click", () => copySel("lr"));
    $("#tb-cl", el).addEventListener("click", () => copySel("rl"));
    $("#tb-del", el).addEventListener("click", deleteSel);
    $("#tb-exp", el).addEventListener("click", () => expandAll(true));
    $("#tb-col", el).addEventListener("click", () => expandAll(false));
    $("#tb-sel", el).addEventListener("click", () => selectWhere(() => true));
    dd("#tb-sel-dd", () => [
      { label: "Select all shown", key: "Ctrl+A", run: () => selectWhere(() => true) },
      { label: "Select the differences", run: () => selectDiffs((n) => n.kind === "file" && fileMatch(n, "diffs_no_orphans"), "diffs_no_orphans") },
      { label: "Select the orphans (one side only)", run: () => selectDiffs((n) => n.status === "left_only" || n.status === "right_only", "orphans") },
      { label: "Select left only", run: () => selectDiffs((n) => n.status === "left_only", "left_only") },
      { label: "Select right only", run: () => selectDiffs((n) => n.status === "right_only", "right_only") },
      { label: "Select newer on the left", run: () => selectDiffs((n) => n.kind === "file" && n.newer === "left", "left_newer") },
      { label: "Select newer on the right", run: () => selectDiffs((n) => n.kind === "file" && n.newer === "right", "right_newer") },
      "-", { label: "Clear the selection", key: "Esc", run: () => selectWhere(() => false) }]);
    $("#tb-files", el).addEventListener("click", () => Folders.openSelected());
    $("#tb-ref", el).addEventListener("click", () => refresh());
    $("#tb-swap", el).addEventListener("click", () => $("#b-swap").click());
    $("#tb-rep", el).addEventListener("click", reportDialog);
    const find = $("#fl-find", el);
    let ft = 0;
    $("#fl-names", el).addEventListener("click", () => { if (F.grep) { F.grep = null; mount(tab, el); $("#fl-find", el).focus(); } });
    $("#fl-text", el).addEventListener("click", () => { if (!F.grep) { F.grep = { text: "" }; S.search = ""; mount(tab, el); $("#fl-find", el).focus(); } });
    if ($("#fl-gx", el)) $("#fl-gx", el).addEventListener("click", () => { F.grep = { text: "" }; mount(tab, el); });
    find.addEventListener("input", () => { if (F.grep) { F.grep.text = find.value; return; } clearTimeout(ft); ft = setTimeout(() => { S.search = find.value.trim(); rebuild(); }, 150); });
    find.addEventListener("keydown", (e) => {
      if (F.grep) {
        if (e.key === "Enter") { e.preventDefault(); grep(find.value); }
        if (e.key === "Escape") { F.grep = { text: "" }; mount(tab, el); }
        return;
      }
      if (e.key === "Escape") { find.value = ""; S.search = ""; rebuild(); $(".fscroll", el).focus(); } if (e.key === "Enter" || e.key === "ArrowDown") { e.preventDefault(); if (F.cur < 0 && F.rows.length) F.cur = 0; $(".fscroll", el).focus(); draw(); } });
    const sc = $(".fscroll", el);
    sc.addEventListener("scroll", () => { F.scroll = sc.scrollTop; draw(); });
    sc.addEventListener("mousedown", onMouse);
    sc.addEventListener("contextmenu", onCtx);
    new ResizeObserver(() => draw()).observe(sc);
    rebuild(true);
    sc.scrollTop = F.scroll;
    sc.focus();
  }
  function unmount() { const sc = F.el && $(".fscroll", F.el); if (sc) F.scroll = sc.scrollTop; }
  const short = (p) => String(p || "");

  async function startPage(el) {
    let d = { saved: [], recent: [] };
    try { d = await api("sessions", {}, { quiet: true }); } catch (e) { /* first start */ }
    const card = (s, title) => `<div class="card" data-l="${esc(s.left)}" data-r="${esc(s.right)}" data-name="${esc(s.name || "")}">
      <b>${esc(title)}</b><div class="p l">${esc(s.left)}</div><div class="p r">${esc(s.right)}</div></div>`;
    el.innerHTML = `<div class="start"><div class="inner">
      <div class="kinds"><button data-new="folder">${Twin.SESS_IC.folder}<b>Folders</b></button><button data-new="excel" title="Two Excel or CSV files: a tab per sheet, rows and columns can be frozen">${Twin.SESS_IC.book}<b>Excel</b></button><button data-new="file">${Twin.SESS_IC.file}<b>Files</b></button></div>
      <h2>Compare two folders</h2>
      <p class="lead">Choose a left and a right folder (or two files) above and press <b>Compare</b>. Differences, files on one side only and the newer side are marked; copy across in either direction, every change can be undone.</p>
      ${d.saved.length ? `<h3>Saved sessions</h3><div class="cards">${d.saved.map((s) => card(s, s.name)).join("")}</div>` : ""}
      ${Twin.RECENT_KINDS.map(([k, head]) => { const of = d.recent.filter((s) => (s.kind || "folder") === k).slice(0, 6); return of.length ? `<h3>${head}</h3><div class="cards">${of.map(Twin.recentCard).join("")}</div>` : ""; }).join("")}
      <h3>Good to know</h3>
      <div class="tips"><div>Double-click a file to see its lines side by side.</div><div>Rules… leaves out .git, __pycache__ and the like.</div>
        <div>Line-ending-only changes show as minor (≈).</div><div>History lists every copy, delete and save - with Undo.</div>
        <div>Sessions ▾ keeps folder pairs you use often.</div><div>F1 lists the keyboard shortcuts.</div></div>
    </div></div>`;
    Twin.wireRecent(el);
    $$("[data-new]", el).forEach((b) => { b.onclick = () => (b.dataset.new === "folder" ? $("#p-left").focus() : Twin.startAs(b.dataset.new)); });
    $$(".card[data-name]", el).forEach((c) => c.addEventListener("click", () => {
      const s = d.saved.find((x) => x.name && x.name === c.dataset.name);
      if (s) { if (s.view) { S.filter = s.view.filter || S.filter; S.structure = s.view.structure || S.structure; } if (s.rules && Object.keys(s.rules).length) S.rules = Object.assign({}, S.info.rules, s.rules); }
      P.set(c.dataset.l, c.dataset.r); Twin.compare();
    }));
  }

  function rebuild(keepCur) {
    const curKey = keepCur && F.rows[F.cur] ? key(F.rows[F.cur].n) : null;
    computeVis(); flatten();
    if (curKey) F.cur = F.rows.findIndex((r) => key(r.n) === curKey);
    if (F.cur >= F.rows.length) F.cur = F.rows.length - 1;
    const sp = F.el && $(".fspacer", F.el);
    if (sp) sp.style.height = Math.max(F.rows.length * RH, 1) + "px";
    draw(); summary();
  }
  function draw() {
    const sc = F.el && $(".fscroll", F.el);
    if (!sc) return;
    const sp = $(".fspacer", sc);
    if (!F.rows.length) {
      sp.innerHTML = `<div class="empty-note">${F.res.root.children.length ? "Nothing to show under “" + esc(S.info.filters[S.filter]) + "”" + (S.search ? " for “" + esc(S.search) + "”" : "") + "." : "Both folders are empty (or everything is left out by the rules)."}</div>`;
      return;
    }
    const a = Math.max(0, Math.floor(sc.scrollTop / RH) - 10), b = Math.min(F.rows.length, Math.ceil((sc.scrollTop + sc.clientHeight) / RH) + 10);
    let h = "";
    for (let i = a; i < b; i++) h += rowHtml(i);
    sp.innerHTML = h;
  }
  const fmtSize = (n) => n == null ? "" : n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1) + " KB" : n < 1073741824 ? (n / 1048576).toFixed(1) + " MB" : (n / 1073741824).toFixed(2) + " GB";
  const pad = (x) => String(x).padStart(2, "0");
  const fmtTime = (t) => { if (!t) return ""; const d = new Date(t * 1000); return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`; };
  function side(n, s, d) {
    const x = n[s];
    if (!x) return `<div class="absent"></div><div class="absent"></div><div class="absent"></div>`;
    const dir = n.kind === "dir";
    const tw = dir ? `<span class="tw" data-tw="1">${F.open.has(key(n)) || S.search || (F.grep && F.grep.hits) ? "▾" : "▸"}</span>` : '<span class="tw"></span>';
    const name = S.structure === "flat" ? x.rel : n.name;
    const newer = n.newer === (s === "l" ? "left" : "right");
    const gh = !dir && F.grep && F.grep.hits && F.grep.hits.get(n.id);
    const hit = gh ? (gh[s] ? `<span class="hit" title="${gh[s]} line(s) hold “${esc(F.grep.done)}” - first at line ${gh[s + "l"]}${gh.line ? ": " + esc(gh.line) : ""}">${gh[s]}</span>` : '<span class="hit none" title="Not on this side">0</span>') : "";
    return `<div class="nm" style="padding-left:${8 + d * 16}px" title="${esc(x.rel)}">${tw}<span class="ic${dir ? " dir" : ""}">${dir ? ICON_DIR : ICON_FILE}</span><span class="tx">${esc(name)}</span>${x.attrs ? `<span class="attr" title="Windows attributes: ${esc(x.attrs.split("").map((c) => ({ r: "read-only", h: "hidden", s: "system" })[c]).join(", "))}">(${esc(x.attrs)})</span>` : ""}${n.arc ? '<span class="zipb" title="A zip file, shown as a folder: what is inside is compared, read only">zip</span>' : ""}${hit}</div>` +
      `<div class="num">${dir ? "" : fmtSize(x.size)}</div><div class="tm${newer ? " newer" : ""}" ${newer ? 'title="Newer"' : ""}>${fmtTime(x.mtime)}</div>`;
  }
  function rowHtml(i) {
    const { n, d } = F.rows[i];
    const k = key(n);
    const st = stOf(n);
    return `<div class="frow st-${st}${F.sel.has(k) ? " sel" : ""}${i === F.cur ? " cur" : ""}" data-i="${i}" style="top:${i * RH}px">` +
      side(n, "l", d) + `<div class="mid" title="${esc(TIP[st] + (n.note ? " - " + n.note : ""))}">${MID[st] || ""}</div>` + side(n, "r", d) + "</div>";
  }
  function summary() {
    if (!F.res) return;
    const c = F.res.counts;
    status(`<b>${c.files}</b> files · <span style="color:var(--diff)">${c.different} different</span> · <span style="color:var(--orph)">${c.left_only} left only</span> · ` +
      `<span style="color:var(--orph)">${c.right_only} right only</span> · ${c.identical} identical${c.minor ? ` (${c.minor} minor)` : ""}` +
      (filterText() ? ` · <span style="color:var(--acc)" title="Only files that pass the filter are compared">filter ${esc(filterText())}</span>` : ""),
    `${F.sel.size ? F.sel.size + " selected · " : ""}${F.rows.length} shown · compared in ${F.res.took}s${F.res.errors.length ? ` · <span style="color:var(--diff)">${F.res.errors.length} unreadable</span>` : ""}`);
  }

  // ------------------------------------------------------------------------------------------ actions
  const VIEWS_LBL = { tree: "Compare files and folder structure", files: "Only compare files", flat: "Ignore folder structure" };
  const VIEW_SHORT = { tree: "Folders", files: "Files only", flat: "Flat" };
  function setStructure(k) { S.structure = k; store.set("structure", k); refresh(); }
  function selectWhere(pred) {
    F.sel = new Set(F.rows.filter((r) => pred(r.n)).map((r) => key(r.n)));
    if (F.sel.size && F.cur < 0) F.cur = F.rows.findIndex((r) => F.sel.has(key(r.n)));
    draw(); summary();
    if (F.sel.size) status(`${F.sel.size} selected`);
  }
  // a "Select ..." item that picks differences: the view first shows exactly those files (UI-18 v2)
  function selectDiffs(pred, flt) {
    if (flt && S.filter !== flt) setFilter(flt);
    selectWhere(pred);
  }
  // every selected file pair, and the differing files inside selected folders, opened as tabs (UI-18)
  async function compareSelected() {
    const out = [], seen = new Set();
    const add = (n) => { const k = key(n); if (!seen.has(k)) { seen.add(k); out.push(n); } };
    const walk = (n) => { for (const c of n.children || []) { if (c.kind === "file") { if (fileMatch(c, "diffs")) add(c); } else walk(c); } };
    for (const r of F.rows) if (F.sel.has(key(r.n))) { if (r.n.kind === "file") add(r.n); else walk(r.n); }
    if (!out.length) return toast("No file in the selection.", true);
    if (out.length > 30 && !(await Twin.confirmBox("Compare all", `<p>${out.length} files will open, each in its own tab.</p>`, "Open them all"))) return;
    for (const n of out) Twin.openFiles(join(F.res.left, (n.l || n.r).rel), join(F.res.right, (n.r || n.l).rel), n.name);
    status(`${out.length} file(s) opened`);
  }
  function setFilter(f) { S.filter = f; store.set("filter", f); if (F.el) mount(null, F.el); }
  function expandAll(on) {
    if (!F.res) return;
    const walk = (n) => { for (const c of n.children || []) if (c.kind === "dir") { if (on) F.open.add(key(c)); else F.open.delete(key(c)); walk(c); } };
    walk(F.res.root); rebuild(true);
  }
  function toggle(i, force) {
    const r = F.rows[i]; if (!r || r.n.kind !== "dir") return;
    const k = key(r.n), on = force == null ? !F.open.has(k) : force;
    if (on) F.open.add(k); else F.open.delete(k);
    rebuild(true);
  }
  function rowAt(e) { const r = e.target.closest(".frow"); return r ? +r.dataset.i : -1; }
  function onMouse(e) {
    const i = rowAt(e);
    if (i < 0) return;
    if (e.target.dataset.tw) { toggle(i); return; }
    if (e.button === 0 && e.detail === 2 && !e.shiftKey && !e.ctrlKey && !e.metaKey) { openRow(i); return; }   // rows are redrawn on click, so no dblclick event
    if (e.button === 2 && F.sel.has(key(F.rows[i].n))) { F.cur = i; draw(); return; }
    const plain = e.button === 0 && !e.shiftKey && !e.ctrlKey && !e.metaKey;
    if (plain && F.sel.has(key(F.rows[i].n)) && F.sel.size > 1) {   // keep the selection: it may be dragged
      F.cur = i; draw(); startDrag(e, i, true); return;
    }
    select(i, e.shiftKey, e.ctrlKey || e.metaKey);
    if (plain) startDrag(e, i, false);
  }

  // ------------------------------------------------------------- drag to the other side = copy across
  let drag = null;
  function midRect() { const m = F.el && $(".fhead > div:nth-child(4)", F.el); return m ? m.getBoundingClientRect() : null; }
  function startDrag(e, i, pending) {
    const m = midRect(); if (!m) return;
    const s = e.clientX < m.left + m.width / 2 ? "l" : "r";
    if (!F.rows[i].n[s]) { if (pending) select(i, false, false); return; }
    drag = { x: e.clientX, y: e.clientY, s, i, pending, on: false, over: false };
    document.addEventListener("mousemove", dragMove);
    document.addEventListener("mouseup", dragEnd);
    document.addEventListener("keydown", dragKey, true);
  }
  function dragMove(e) {
    if (!drag) return;
    if (!drag.on) {
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
      const n = selectedItems().filter((x) => x[drag.s]).length;
      if (!n) return dragStop();
      drag.on = true; drag.n = n;
      const g = document.createElement("div");
      g.className = "drag-ghost"; document.body.appendChild(g); drag.g = g;
      const z = document.createElement("div");
      z.className = "drop-zone " + (drag.s === "l" ? "to-r" : "to-l"); $(".fgrid", F.el).appendChild(z); drag.z = z;
      const m = midRect(), gr = $(".fgrid", F.el).getBoundingClientRect(), sc = $(".fscroll", F.el).getBoundingClientRect();
      z.style.top = (sc.top - gr.top) + "px"; z.style.height = sc.height + "px";
      if (drag.s === "l") { z.style.left = (m.right - gr.left) + "px"; z.style.right = "0"; }
      else { z.style.left = "0"; z.style.width = (m.left - gr.left) + "px"; }
    }
    const m = midRect(), sc = $(".fscroll", F.el).getBoundingClientRect();
    const inside = e.clientY >= sc.top && e.clientY <= sc.bottom && e.clientX >= sc.left && e.clientX <= sc.right;
    drag.over = inside && (drag.s === "l" ? e.clientX > m.right : e.clientX < m.left);
    const to = drag.s === "l" ? "right" : "left", first = F.rows[drag.i].n[drag.s].rel.split("/").pop();
    drag.g.innerHTML = `<b>${esc(first)}</b>${drag.n > 1 ? ` <span class="muted">+ ${drag.n - 1} more</span>` : ""}<br>` +
      (drag.over ? `<span class="go">Drop to copy to the ${to}</span>` : `<span class="muted">Drag onto the ${to} side to copy</span>`);
    drag.g.style.left = (e.clientX + 14) + "px"; drag.g.style.top = (e.clientY + 12) + "px";
    drag.z.classList.toggle("over", drag.over);
    document.body.style.cursor = drag.over ? "copy" : "grabbing";
  }
  function dragStop() {
    document.removeEventListener("mousemove", dragMove);
    document.removeEventListener("mouseup", dragEnd);
    document.removeEventListener("keydown", dragKey, true);
    if (drag && drag.g) drag.g.remove();
    if (drag && drag.z) drag.z.remove();
    document.body.style.cursor = "";
    const d = drag; drag = null;
    return d;
  }
  function dragEnd() {
    const d = dragStop(); if (!d) return;
    if (d.on && d.over) return copySel(d.s === "l" ? "lr" : "rl");
    if (!d.on && d.pending) select(d.i, false, false);              // a plain click on a selected row
  }
  function dragKey(e) { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); dragStop(); } }
  function select(i, range, add) {
    if (i < 0 || i >= F.rows.length) return;
    if (range && F.anchor >= 0) {
      if (!add) F.sel.clear();
      const [a, b] = F.anchor < i ? [F.anchor, i] : [i, F.anchor];
      for (let k = a; k <= b; k++) F.sel.add(key(F.rows[k].n));
    } else if (add) {
      const k = key(F.rows[i].n);
      if (F.sel.has(k)) F.sel.delete(k); else F.sel.add(k);
      F.anchor = i;
    } else { F.sel.clear(); F.sel.add(key(F.rows[i].n)); F.anchor = i; }
    F.cur = i; draw(); summary(); ensureVisible(i);
  }
  function ensureVisible(i) {
    const sc = $(".fscroll", F.el); if (!sc) return;
    if (i * RH < sc.scrollTop) sc.scrollTop = i * RH;
    else if ((i + 1) * RH > sc.scrollTop + sc.clientHeight) sc.scrollTop = (i + 1) * RH - sc.clientHeight;
  }
  function openRow(i) {
    const r = F.rows[i]; if (!r) return;
    if (r.n.kind === "dir") return toggle(i);
    const n = r.n;
    const lp = join(F.res.left, (n.l || n.r).rel), rp = join(F.res.right, (n.r || n.l).rel);   // a missing side: where Save puts it
    const gh = F.grep && F.grep.hits && F.grep.hits.get(n.id);
    Twin.openFiles(lp, rp, n.name, gh ? { goto: gh.ll ? { side: "l", line: gh.ll } : { side: "r", line: gh.rl }, find: F.grep.done } : null);
  }
  const join = (root, rel) => root + (/\\/.test(root) && !/\//.test(root) ? "\\" + rel.replace(/\//g, "\\") : "/" + rel);
  function onCtx(e) {
    e.preventDefault();
    const i = rowAt(e);
    if (i >= 0 && !F.sel.has(key(F.rows[i].n))) select(i, false, false);
    const n = i >= 0 ? F.rows[i].n : null;
    const items = [
      { label: n && n.kind === "file" ? "Compare the two files" : "Open / close the folder", key: "Enter", run: () => openRow(i), disabled: !n },
      ...(F.sel.size > 1 || (n && n.kind === "dir") ? [{ label: `Compare all (${F.sel.size} selected)`, run: compareSelected }] : []),
      "-",
      { label: "Copy to the right", key: "Ctrl+Shift+→", run: () => copySel("lr"), disabled: !F.sel.size },
      { label: "Copy to the left", key: "Ctrl+Shift+←", run: () => copySel("rl"), disabled: !F.sel.size },
      { label: "Delete…", key: "Del", run: deleteSel, disabled: !F.sel.size },
      "-",
      { label: "Open the left file in the editor", key: "Ctrl+E", run: () => Twin.editFile(join(F.res.left, n.l.rel)), disabled: !(n && n.l && n.kind === "file") },
      { label: "Open the right file in the editor", run: () => Twin.editFile(join(F.res.right, n.r.rel)), disabled: !(n && n.r && n.kind === "file") },
      { label: "Open the left file in its program", run: () => openExt(n, "l"), disabled: !(n && n.l) },
      { label: "Open the right file in its program", run: () => openExt(n, "r"), disabled: !(n && n.r) },
      { label: "Show the left one in its folder", run: () => Twin.revealFile(join(F.res.left, n.l.rel)), disabled: !(n && n.l) },
      { label: "Show the right one in its folder", run: () => Twin.revealFile(join(F.res.right, n.r.rel)), disabled: !(n && n.r) },
      { label: "Copy the left path", run: () => clip(n && n.l && join(F.res.left, n.l.rel)), disabled: !(n && n.l) },
      { label: "Copy the right path", run: () => clip(n && n.r && join(F.res.right, n.r.rel)), disabled: !(n && n.r) },
      "-",
      { label: "Expand all", run: () => expandAll(true) }, { label: "Collapse all", run: () => expandAll(false) },
      "-", { label: "Sync the folders…", run: () => syncDialog() }, { label: "Save as patch…", run: () => savePatch() },
    ];
    menu(e.clientX, e.clientY, items);
  }
  async function openExt(n, s) {
    try { await api("open", { path: join(s === "l" ? F.res.left : F.res.right, n[s].rel) }, { quiet: true }); } catch (e) { fail(e); }
  }
  async function clip(t) { try { await navigator.clipboard.writeText(t); toast("Path copied."); } catch (e) { toast(t); } }

  /** The selected nodes as copy items: a folder on both sides gives the files shown inside it (the filter
      applies); a folder on one side only is copied whole; nothing twice. */
  function selectedItems() {
    const picked = F.rows.filter((r) => F.sel.has(key(r.n))).map((r) => r.n);
    const items = new Map();
    const add = (n) => {
      if (n.kind === "dir" && n.l && n.r) { for (const c of n.children || []) if (F.vis.get(c.id)) add(c); return; }
      items.set(key(n), n);
    };
    picked.forEach(add);
    return [...items.values()];
  }
  async function copySel(dir) {
    if (!F.res) return;
    const all = selectedItems();
    const sk = dir === "lr" ? "l" : "r", dk = dir === "lr" ? "r" : "l";
    const items = all.filter((n) => n[sk]);
    const skipped = all.length - items.length;
    if (!items.length) return toast(F.sel.size ? `Nothing to copy: the selection is not on the ${dir === "lr" ? "left" : "right"}.` : "Select files or folders first.", true);
    const replace = items.filter((n) => n[dk] && n.kind === "file").length;
    const same = items.filter((n) => n.kind === "file" && (n.status === "same")).length;
    const from = dir === "lr" ? "left" : "right", to = dir === "lr" ? "right" : "left";
    const list = items.slice(0, 12).map((n) => `<div class="p">${n.kind === "dir" ? "📁 " : ""}${esc(n[sk].rel)}</div>`).join("") + (items.length > 12 ? `<div class="muted">… and ${items.length - 12} more</div>` : "");
    const ok = await modal(`Copy ${from} → ${to}`, `<p>Copy <b>${items.length}</b> item(s) from the ${from} to the ${to}.</p>
      ${replace ? `<p>${replace} file(s) on the ${to} will be replaced${same ? ` (${same} of them identical)` : ""}. The old ones are kept: <b>History ▸ Undo</b> puts them back.</p>` : ""}
      ${skipped ? `<p class="muted">${skipped} selected item(s) are not on the ${from} and are skipped.</p>` : ""}
      <div class="list" style="padding:6px 10px">${list}</div>`, [{ label: "Cancel", value: false }, { label: `Copy to the ${to}`, value: true, cls: "primary" }], { wide: true });
    if (!ok) return;
    try {
      const r = await api("copy", { left: F.res.left, right: F.res.right, direction: dir, rules: S.rules, items: items.map((n) => ({ l: n.l ? n.l.rel : null, r: n.r ? n.r.rel : null })) }, { label: "Copying…" });
      toast(`Copied ${r.files} file(s) to the ${to}.` + (r.skipped.length ? ` ${r.skipped.length} skipped.` : ""));
      await refresh(true);
    } catch (e) { fail(e); refresh(true); }
  }
  async function deleteSel() {
    if (!F.res) return;
    const items = F.rows.filter((r) => F.sel.has(key(r.n))).map((r) => r.n);
    if (!items.length) return toast("Select files or folders first.", true);
    const L = items.filter((n) => n.l), R = items.filter((n) => n.r);
    const v = await modal("Delete", `<p><b>${items.length}</b> item(s) selected - ${L.length} on the left, ${R.length} on the right.</p>
      <p>Deleted items are moved to Twinspect's backup: <b>History ▸ Undo</b> puts them back.</p>`,
    [{ label: "Cancel", value: null }, { label: `Delete on the left (${L.length})`, value: "l", cls: "warn", nokey: true },
      { label: `Delete on the right (${R.length})`, value: "r", cls: "warn", nokey: true }, { label: "Delete on both sides", value: "both", cls: "warn", nokey: true }]);
    if (!v) return;
    try {
      let n = 0;
      if (v === "l" || v === "both") n += (await api("delete", { root: F.res.left, rels: L.map((x) => x.l.rel), side: "left" }, { label: "Deleting…" })).deleted;
      if (v === "r" || v === "both") n += (await api("delete", { root: F.res.right, rels: R.map((x) => x.r.rel), side: "right" }, { label: "Deleting…" })).deleted;
      toast(`Deleted ${n} item(s). History ▸ Undo puts them back.`);
      F.sel.clear(); await refresh(true);
    } catch (e) { fail(e); refresh(true); }
  }
  /** Every file that differs as one unified diff (DIF-14). */
  async function savePatch() {
    if (!F.res) return;
    try {
      const r = await api("patch", { kind: "folder", left: F.res.left, right: F.res.right, rules: S.rules, structure: S.structure }, { label: "Writing the patch…" });
      if (!r.files) return toast("No differences - nothing to put in a patch.");
      const nm = (p) => p.split(/[\\/]/).filter(Boolean).pop() || "folder";
      Twin.download(`${nm(F.res.left)}_vs_${nm(F.res.right)}.patch`, r.text, "text/x-diff");
      toast(`Patch saved to your downloads: ${r.files} file(s)${r.binary ? `, ${r.binary} binary (named only)` : ""}.`);
    } catch (e) { fail(e); }
  }

  /** Sync (OPS-08): pick a direction, see every copy and delete first, untick what should stay, run as one undo. */
  const SYNC = [["mirror_lr", "Mirror left → right", "the right becomes like the left: differing and left-only items copied, right-only items deleted"],
    ["update_lr", "Update right →", "copy to the right what is newer or only on the left; nothing deleted"],
    ["update_both", "Update both ↔", "the newer file wins on each side; one-side items copied across; nothing deleted"],
    ["update_rl", "← Update left", "copy to the left what is newer or only on the right; nothing deleted"],
    ["mirror_rl", "← Mirror right → left", "the left becomes like the right: differing and right-only items copied, left-only items deleted"]];
  async function syncDialog(mode) {
    if (!F.res) return;
    mode = mode || store.get("syncMode", "update_lr");
    let plan = null;
    const body = `<div class="sync-modes">${SYNC.map(([k, l, d]) => `<label class="chk" title="${esc(d)}"><input type="radio" name="sm" value="${k}" ${k === mode ? "checked" : ""}> <span>${esc(l)}</span></label>`).join("")}</div>
      <div id="sy-desc" class="muted"></div><div id="sy-sum" class="sy-sum"></div><div id="sy-list" class="sy-list"><div class="empty-note"><span class="spin"></span>Working out what to do…</div></div>
      <p class="muted">Files that would be overwritten or deleted go to the backup first: Edit ▸ Undo puts the whole sync back.</p>`;
    const load = async (d) => {
      const m = $("input[name=sm]:checked", d).value; store.set("syncMode", m);
      $("#sy-desc", d).textContent = SYNC.find((x) => x[0] === m)[2] + ".";
      $("#sy-list", d).innerHTML = '<div class="empty-note"><span class="spin"></span>Working out what to do…</div>';
      try {
        plan = await api("syncplan", { left: F.res.left, right: F.res.right, rules: S.rules, structure: S.structure, mode: m }, { quiet: true });
      } catch (e) { $("#sy-list", d).innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
      const A = plan.actions, cp = A.filter((a) => a.act === "copy"), dl = A.filter((a) => a.act === "delete");
      $("#sy-sum", d).innerHTML = A.length ? `<b>${cp.filter((a) => a.dir === "lr").length}</b> to copy →, <b>${cp.filter((a) => a.dir === "rl").length}</b> to copy ←, <b style="color:var(--diff)">${dl.length}</b> to delete${plan.skipped.length ? ` · ${plan.skipped.length} left alone (see the end of the list)` : ""}` : "Nothing to do: the folders already agree for this direction.";
      const row = (a, i) => {
        const p = a.act === "delete" ? a.rel : (a.dir === "lr" ? a.l : a.r);
        const what = a.act === "delete" ? `<span class="sy-del">delete ${a.side === "l" ? "left" : "right"}</span>` : `<span class="sy-cp">${a.dir === "lr" ? "copy →" : "← copy"}</span>`;
        return `<label class="sy-row"><input type="checkbox" data-i="${i}" checked><span class="sy-what">${what}</span><span class="sy-p" title="${esc(p)}">${esc(p)}${a.kind === "dir" ? "/" : ""}</span><span class="muted">${esc(a.why)}</span></label>`;
      };
      $("#sy-list", d).innerHTML = A.map(row).join("") + plan.skipped.map((x) => `<div class="sy-row sy-skip"><span></span><span class="sy-what muted">left alone</span><span class="sy-p">${esc(x.l || x.r)}</span><span class="muted">${esc(x.why)}</span></div>`).join("");
    };
    const v = await modal("Sync the folders", body, [{ label: "Cancel", value: null }, { label: "Run the sync", value: "go", cls: "primary" }], {
      wide: true,
      onOpen: (d) => { $$("input[name=sm]", d).forEach((r) => r.addEventListener("change", () => load(d))); load(d); },
      collect: (d, v) => v ? $$("#sy-list input[type=checkbox]", d).filter((c) => c.checked).map((c) => +c.dataset.i) : null,
    });
    if (!v || !plan) return;
    const acts = v.map((i) => plan.actions[i]);
    if (!acts.length) return toast("Nothing ticked - nothing done.");
    const del = acts.filter((a) => a.act === "delete").length;
    if (del && !(await Twin.confirmBox("Sync", `<p>${acts.length - del} item(s) will be copied and <b>${del} deleted</b>. Deleted items go to the backup (Undo puts them back).</p>`, "Run the sync", "warn"))) return;
    try {
      const r = await api("sync", { left: F.res.left, right: F.res.right, rules: S.rules, actions: acts, title: SYNC.find((x) => x[0] === plan.mode)[1] }, { label: "Syncing…" });
      toast(`Sync done: ${r.copied} file(s) copied, ${r.deleted} item(s) deleted.${r.missing.length ? ` ${r.missing.length} were gone.` : ""} Edit ▸ Undo puts it back.`);
      Twin.emit("changed");
    } catch (e) { fail(e); refresh(true); }
  }

  async function reportDialog() {
    if (!F.res) return;
    const v = await modal("Report", `<div class="form"><label>Entries</label><select id="rp-f">${Object.entries(S.info.filters).map(([k, l]) =>
      `<option value="${k}" ${k === (S.filter === "all" ? "diffs" : S.filter) ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>
      <label class="chk"><input type="checkbox" id="rp-d" checked> <span>Include the changed lines of each different text file</span></label></div>
      <p class="muted">One HTML page - open it in any browser, attach it to a mail or a review.</p>`,
    [{ label: "Cancel", value: null }, { label: "Save report", value: "go", cls: "primary" }], { collect: (d) => ({ f: $("#rp-f", d).value, d: $("#rp-d", d).checked }) });
    if (!v) return;
    try {
      const r = await api("report", { left: F.res.left, right: F.res.right, rules: S.rules, structure: S.structure, filter: v.f, with_diffs: v.d }, { label: "Writing the report…" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([r.html], { type: "text/html" }));
      const nm = (p) => p.split(/[\\/]/).filter(Boolean).pop() || "folder";
      a.download = `twinspect_${nm(F.res.left)}_vs_${nm(F.res.right)}.html`;
      document.body.appendChild(a); a.click(); a.remove();
      toast("Report saved to your downloads.");
      summary();
    } catch (e) { fail(e); }
  }

  async function compare(l, r) {
    const pair = l + "|" + r, st = F;            // the session that asked, even if another is shown when it ends
    try {
      const res = await api("compare", { left: l, right: r, rules: Object.assign({}, S.rules, { show_left_out: !!S.showOut }), structure: S.structure }, { label: "Comparing…" });
      const isNew = pair !== st.pair;
      st.res = res; st.pair = pair;
      if (isNew) {
        st.sel.clear(); st.cur = -1; st.anchor = -1; st.scroll = 0; st.open = new Set();   // folders start closed (UI-09)
      }
      Twin.emit("compared", { left: res.left, right: res.right, state: st });
      if (st === F && Twin.S.active === "folders") mount(null, $("#view"));
      if (res.errors.length) toast(res.errors.length + " folder(s) could not be read - see the status bar.", true);
    } catch (e) { fail(e); }
  }
  async function refresh(quietKeep) {
    if (!F.res) return Twin.compare();
    const keepSel = new Set(F.sel);
    await compare(F.res.left, F.res.right);
    if (quietKeep) { F.sel = keepSel; draw(); summary(); }
  }
  Twin.on("changed", () => { if (F.res) refresh(true); });

  function keyDown(tab, e) {
    if (!F.res) return;
    const inInput = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && e.shiftKey && e.key.toLowerCase() === "f") { e.preventDefault(); return api_.findText(); }
    if (ctrl && e.key.toLowerCase() === "f") { e.preventDefault(); const f = $("#fl-find", F.el); if (f) { f.focus(); f.select(); } return; }
    if (ctrl && e.key.toLowerCase() === "s") { e.preventDefault(); return Twin.saveSession(); }
    if (ctrl && e.shiftKey && e.key.toLowerCase() === "l") { e.preventDefault(); return api_.focusFilter(); }
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "e" && !inInput) {
      e.preventDefault();
      const r = F.rows[F.cur]; if (!r || r.n.kind !== "file") return toast("Select a file first.", true);
      return Twin.editFile(r.n.l ? join(F.res.left, r.n.l.rel) : join(F.res.right, r.n.r.rel));
    }
    if (inInput) return;
    if (ctrl && e.shiftKey && e.key === "ArrowRight") { e.preventDefault(); return copySel("lr"); }
    if (ctrl && e.shiftKey && e.key === "ArrowLeft") { e.preventDefault(); return copySel("rl"); }
    if (ctrl && e.key.toLowerCase() === "a") { e.preventDefault(); F.rows.forEach((r) => F.sel.add(key(r.n))); draw(); summary(); return; }
    const n = F.rows.length; if (!n) return;
    const page = Math.max(1, Math.floor(($(".fscroll", F.el).clientHeight || 400) / RH) - 1);
    const mv = { ArrowDown: 1, ArrowUp: -1, PageDown: page, PageUp: -page }[e.key];
    if (mv) { e.preventDefault(); select(Math.max(0, Math.min(n - 1, (F.cur < 0 ? -1 : F.cur) + mv)), e.shiftKey, false); return; }
    if (e.key === "Home") { e.preventDefault(); return select(0, e.shiftKey, false); }
    if (e.key === "End") { e.preventDefault(); return select(n - 1, e.shiftKey, false); }
    if (e.key === "ArrowRight" && F.cur >= 0) { e.preventDefault(); return toggle(F.cur, true); }
    if (e.key === "ArrowLeft" && F.cur >= 0) {
      e.preventDefault();
      const r = F.rows[F.cur];
      if (r.n.kind === "dir" && F.open.has(key(r.n))) return toggle(F.cur, false);
      for (let k = F.cur - 1; k >= 0; k--) if (F.rows[k].d < r.d) return select(k, false, false);
      return;
    }
    if (e.key === "Enter" && F.cur >= 0) { e.preventDefault(); return openRow(F.cur); }
    if (e.key === "Delete") { e.preventDefault(); return deleteSel(); }
  }

  Twin.VIEWS.folders = { mount, unmount, key: keyDown };
  const api_ = { compare, refresh, fileMatch, fresh, use(st) { F = st; }, state: () => F,
    setFilter, setStructure, expandAll, selectWhere, selectDiffs, copySel, deleteSel, reportDialog, savePatch, syncDialog,
    toggleShowOut() { S.showOut = !S.showOut; if (F.res) refresh(); else if (F.el) mount(null, F.el); },
    toggleAlways() { S.alwaysFolders = !S.alwaysFolders; store.set("alwaysFolders", S.alwaysFolders); if (F.res) { rebuild(); if (F.el) mount(null, F.el); } },
    toggleMinor() { S.rules.minor_is_same = !S.rules.minor_is_same; store.set("rules", S.rules); if (F.res) refresh(true); },
    grep,
    findText() { const b = F.el && $("#fl-text", F.el); if (b && !F.grep) b.click(); const f = F.el && $("#fl-find", F.el); if (f) { f.focus(); f.select(); } },
    find() { const f = F.el && $("#fl-find", F.el); if (f) { f.focus(); f.select(); } },
    focusFilter() { const f = F.el && $("#fl-filter", F.el); if (f) { f.focus(); f.select(); } },
    setNameFilter, filterMenu, compareSelected,
    openSelected() { const i = F.cur >= 0 ? F.cur : F.rows.findIndex((r) => F.sel.has(key(r.n)) && r.n.kind === "file");
      if (i < 0 || F.rows[i].n.kind !== "file") return toast("Select a file first.", true); openRow(i); },
    hasResult: () => !!F.res,
    /** The file after (d = 1) or before (d = -1) the pair l / r, in the tree's order, among the files on both
        sides that differ: opened in a tab; its name, or null when there is none. */
    nextFile(l, r, d) {
      if (!F.res) return null;
      const files = [];
      const walk = (n) => { for (const c of n.children || []) { if (c.kind === "file") { if (c.l && c.r && fileMatch(c, "diffs_no_orphans")) files.push(c); } else walk(c); } };
      walk(F.res.root);
      const pair = (n) => [join(F.res.left, n.l.rel), join(F.res.right, n.r.rel)];
      const i = files.findIndex((n) => { const [a, b] = pair(n); return a === l && b === r; });
      const n = files[i < 0 ? (d > 0 ? 0 : files.length - 1) : i + d];
      if (!n) return null;
      const [a, b] = pair(n);
      Twin.openFiles(a, b, n.name);
      return n.name;
    } };
  return api_;
})();
