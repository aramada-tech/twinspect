/* Twinspect - two tables side by side (TBL-01): CSV / TSV / Excel compared row by row and cell by cell. Rows are
   paired by a key column or by order, columns by header name; changed cells are marked, rows only on one side
   coloured. The grid draws only the rows on screen. */
"use strict";
const TableView = (() => {
  const { $, $$, esc, api, toast, fail, status, store } = Twin;
  const RH = 22, AUTO = "::first-column::";   // AUTO: the first column names the rows, when it can (TBL-03)
  const ask = (o) => ({ keys: o.key && o.key !== AUTO ? [o.key] : null, header: o.header,
    opts: { ignore_case: o.ignore_case, trim: o.trim, numbers: o.numbers, auto_key: o.key === AUTO }, lsheet: o.lsheet, rsheet: o.rsheet });

  function opts(t) {
    if (!t.tv) t.tv = Object.assign({ key: AUTO, ignore_case: false, trim: true, numbers: true, header: true, q: "", lsheet: null, rsheet: null, cur: -1 }, store.get("tableOpts", {}), { cur: -1, q: "", key: store.get("tableOpts", {}).by_order ? "" : AUTO });
    if (t.sheet) { t.tv.lsheet = t.sheet; t.tv.rsheet = t.sheet; }     // a sheet tab of a workbook session (TBL-02)
    return t.tv;
  }
  async function mount(t, el) {
    const o = opts(t), box = $("#tv", el);
    let res;
    try {
      res = await api("table", { left: t.L.path, right: t.R.path, ...ask(o) }, { label: "Comparing the tables…" });
    } catch (e) { box.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return fail(e); }
    if (!Twin.isShown(t)) return;
    if (res.error) {
      if (o.key && o.key !== AUTO) { toast(res.error + " - rows paired by order instead.", true); o.key = ""; return mount(t, el); }
      box.innerHTML = `<div class="empty-note">${esc(res.error)}</div>`; return;
    }
    t.tres = res;
    const both = res.columns.filter((c) => c[1] != null && c[2] != null).map((c) => c[0]);
    const sheets = (side) => { const s = res[side]; return !t.sheet && s.sheets && s.sheets.length > 1 ? `<label>${side === "left" ? "Left" : "Right"} sheet</label><select id="tv-${side[0]}s">${s.sheets.map((n) => `<option ${n === s.sheet ? "selected" : ""}>${esc(n)}</option>`).join("")}</select>` : ""; };
    box.innerHTML = `<div class="tv-bar">
        <label>Match rows by</label><select id="tv-key" title="A key names the row: rows with the same key are compared, wherever they are"><option value="${AUTO}" ${o.key === AUTO ? "selected" : ""}>First column${res.auto && res.auto.column ? ": " + esc(res.auto.column) : res.columns.length ? ": " + esc(res.columns[0][0]) : ""}${res.auto && !res.auto.used ? " (not usable)" : ""}</option><option value="" ${o.key === "" ? "selected" : ""}>Order (row by row)</option>${both.map((c) => `<option value="${esc(c)}" ${c === o.key ? "selected" : ""}>Key: ${esc(c)}</option>`).join("")}</select>
        ${sheets("left")}${sheets("right")}
        <label class="chk" title="The first row holds the column names"><input type="checkbox" id="tv-h" ${o.header ? "checked" : ""}> <span>Header row</span></label>
        <label class="chk"><input type="checkbox" id="tv-ic" ${o.ignore_case ? "checked" : ""}> <span>Ignore case</span></label>
        <label class="chk" title="Spaces at the ends and runs of spaces do not count"><input type="checkbox" id="tv-tr" ${o.trim ? "checked" : ""}> <span>Trim spaces</span></label>
        <label class="chk" title="1.0 = 1, 1,5 = 1.5"><input type="checkbox" id="tv-nu" ${o.numbers ? "checked" : ""}> <span>Numbers by value</span></label>
        <div class="grow"></div>
        <input id="tv-q" class="search" placeholder="Filter rows (Ctrl+F)" value="${esc(o.q)}">
        <button id="tv-csv" title="The compare as one CSV file, left and right value of each column">Save as CSV</button></div>
      <div class="tv-grid" id="tv-grid" tabindex="0"><div class="tv-sp"></div></div>
      <div class="tv-hs"><div class="hs" id="tv-hl"><div></div></div><span class="m"></span><div class="hs" id="tv-hr"><div></div></div></div>`;
    const re = () => { store.set("tableOpts", { ignore_case: o.ignore_case, trim: o.trim, numbers: o.numbers, header: o.header, auto_key: o.key !== "", by_order: o.key === "" }); mount(t, el); };
    $("#tv-key", box).onchange = (e) => { o.key = e.target.value; o.cur = -1; re(); };
    $("#tv-h", box).onchange = (e) => { o.header = e.target.checked; if (o.key) o.key = AUTO; re(); };
    $("#tv-ic", box).onchange = (e) => { o.ignore_case = e.target.checked; re(); };
    $("#tv-tr", box).onchange = (e) => { o.trim = e.target.checked; re(); };
    $("#tv-nu", box).onchange = (e) => { o.numbers = e.target.checked; re(); };
    if ($("#tv-ls", box)) $("#tv-ls", box).onchange = (e) => { o.lsheet = e.target.value; re(); };
    if ($("#tv-rs", box)) $("#tv-rs", box).onchange = (e) => { o.rsheet = e.target.value; re(); };
    let timer = null;
    $("#tv-q", box).addEventListener("input", (e) => { clearTimeout(timer); timer = setTimeout(() => { o.q = e.target.value; build(t); draw(t); }, 150); });
    $("#tv-q", box).addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); e.target.value = ""; o.q = ""; build(t); draw(t); $("#tv-grid", box).focus(); } });
    $("#tv-csv", box).onclick = async () => {
      try {
        const r = await api("tablecsv", { left: t.L.path, right: t.R.path, ...ask(o) }, { label: "Writing the CSV…" });
        const nm = (p) => String(p || "").split(/[\\/]/).pop().replace(/\.[^.]*$/, "");
        Twin.download(`${nm(t.L.path)}_vs_${nm(t.R.path)}.csv`, "﻿" + r.csv, "text/csv");
        toast("CSV saved to your downloads.");
      } catch (e) { fail(e); }
    };
    widths(t);
    build(t);
    const grid = $("#tv-grid", box);
    grid.addEventListener("scroll", () => draw(t));
    // two panes side by side, each half of the window, scrolled sideways together (TBL-01 v2)
    const hl = $("#tv-hl", box), hr = $("#tv-hr", box);
    const side = (x) => { t.hx = Math.max(0, x); grid.style.setProperty("--hx", -t.hx + "px"); if (hl.scrollLeft !== t.hx) hl.scrollLeft = t.hx; if (hr.scrollLeft !== t.hx) hr.scrollLeft = t.hx; };
    hl.addEventListener("scroll", () => side(hl.scrollLeft)); hr.addEventListener("scroll", () => side(hr.scrollLeft));
    grid.addEventListener("wheel", (e) => { const dx = e.shiftKey ? e.deltaY : e.deltaX; if (dx) { e.preventDefault(); side(Math.min(hl.scrollWidth - hl.clientWidth, (t.hx || 0) + dx)); } }, { passive: false });
    const wide = t.tw.reduce((a, b) => a + b, 0) + 52 + "px";
    hl.firstChild.style.width = wide; hr.firstChild.style.width = wide;
    side(t.hx || 0);
    new ResizeObserver(() => draw(t)).observe(grid);
    grid.addEventListener("click", (e) => { const r = e.target.closest(".tv-row"); if (!r) return; o.cur = +r.dataset.i; draw(t); info(t); });
    draw(t); info(t);
    if (o.cur < 0 && res.counts.diff + res.counts.left_only + res.counts.right_only) go(t, 1, true);
    grid.focus();
  }
  /** Column widths from the header and the first rows. */
  function widths(t) {
    const res = t.tres, L = res.left.rows, R = res.right.rows;
    t.tw = res.columns.map(([n, i, j]) => {
      let m = n.length;
      for (let k = 0; k < Math.min(200, Math.max(L.length, R.length)); k++) {
        if (i != null && L[k] && L[k][i] != null) m = Math.max(m, String(L[k][i]).length);
        if (j != null && R[k] && R[k][j] != null) m = Math.max(m, String(R[k][j]).length);
      }
      return Math.max(54, Math.min(240, m * 7.4 + 16));
    });
  }
  /** The rows shown: Only changes and the filter applied. */
  function build(t) {
    const res = t.tres, q = (opts(t).q || "").toLowerCase();
    const cell = (row, i) => (row && i != null && row[i] != null ? String(row[i]) : "");
    t.tvis = [];
    res.rows.forEach((r, n) => {
      if (t.onlyChanges && r.st === "same") return;
      if (q) {
        const lr = r.l != null ? res.left.rows[r.l] : null, rr = r.r != null ? res.right.rows[r.r] : null;
        if (!res.columns.some((c) => cell(lr, c[1]).toLowerCase().includes(q) || cell(rr, c[2]).toLowerCase().includes(q))) return;
      }
      t.tvis.push(n);
    });
    const sp = $(".tv-sp", t.el);
    const half = t.tw.reduce((a, b) => a + b, 0) + 56;
    if (sp) sp.style.height = (t.tvis.length * RH + RH) + "px";
    void half;
  }
  const MID = { same: "=", diff: "≠", left_only: "◀", right_only: "▶" };
  function draw(t) {
    const grid = t.el && $("#tv-grid", t.el); if (!grid || !t.tres) return;
    const res = t.tres, o = opts(t), W = t.tw;
    const top = grid.scrollTop, a = Math.max(0, Math.floor(top / RH) - 5), b = Math.min(t.tvis.length, Math.ceil((top + grid.clientHeight) / RH) + 5);
    const pane = (rn, cells) => `<div class="half"><span class="rn">${rn}</span><div class="in-w"><div class="in">${cells}</div></div></div>`;
    const head = (side) => res.columns.map((c, k) => `<span class="c${(side === "l" ? c[1] : c[2]) == null ? " none" : ""}${res.keys.includes(c[0]) ? " key" : ""}" style="width:${W[k]}px" title="${esc(c[0])}${(side === "l" ? c[1] : c[2]) == null ? " - not in this file" : ""}">${esc(c[0])}</span>`).join("");
    let html = `<div class="tv-row tv-head" style="top:${top}px">${pane("#", head("l"))}<span class="m"></span>${pane("#", head("r"))}</div>`;
    for (let x = a; x < b; x++) {
      const n = t.tvis[x], r = res.rows[n];
      const lr = r.l != null ? res.left.rows[r.l] : null, rr = r.r != null ? res.right.rows[r.r] : null;
      const d = new Set(r.d);
      const cells = (row, side, idx) => {
        if (!row) return pane("", W.map((w) => `<span class="c empty" style="width:${w}px"></span>`).join(""));
        return pane(idx + (o.header ? 2 : 1), res.columns.map((c, k) => {
          const i = side === "l" ? c[1] : c[2];
          const v = i != null && row[i] != null ? String(row[i]) : "";
          return `<span class="c${d.has(k) ? " d" : ""}${i == null ? " none" : ""}" style="width:${W[k]}px" title="${esc(v)}">${esc(v)}</span>`;
        }).join(""));
      };
      html += `<div class="tv-row st-${r.st}${o.cur === n ? " cur" : ""}" data-i="${n}" style="top:${(x + 1) * RH}px">${cells(lr, "l", r.l)}<span class="m" title="${{ same: "Same", diff: r.d.length + " cell(s) differ", left_only: "Only on the left", right_only: "Only on the right" }[r.st]}">${MID[r.st]}</span>${cells(rr, "r", r.r)}</div>`;
    }
    $(".tv-sp", grid).innerHTML = html;
  }
  function info(t) {
    const c = t.tres.counts, o = opts(t);
    status(c.diff + c.left_only + c.right_only ? `<b>${c.diff}</b> row(s) differ (${c.cells} cell(s)) · <span style="color:var(--orph)">${c.left_only} only left · ${c.right_only} only right</span> · ${c.same} same`
      : `<b>The tables hold the same data</b>${t.tres.reordered ? " · some rows are in another order" : ""}`,
    `${t.tres.left.rows.length} / ${t.tres.right.rows.length} rows · ${t.tres.columns.length} column(s) · rows by ${t.tres.keys.length ? "key " + esc(t.tres.keys.join(", ")) : "order" + (t.tres.auto && t.tres.auto.why ? " (first column not used: " + esc(t.tres.auto.why) + ")" : "")}${t.tres.left.truncated || t.tres.right.truncated ? " · only the first 300,000 rows" : ""}`);
    const p = $("#fd-pos", t.el);
    const diffs = t.tres.rows.map((r, i) => (r.st !== "same" ? i : -1)).filter((i) => i >= 0);
    const at = diffs.indexOf(o.cur);
    if (p) p.textContent = diffs.length ? `${at >= 0 ? at + 1 : "–"} of ${diffs.length}` : "no differences";
    ["#fd-prev", "#fd-next"].forEach((q) => { const b = $(q, t.el); if (b) b.disabled = !diffs.length; });
  }
  function go(t, d, quiet) {
    if (!t.tres) return;
    const o = opts(t), rows = t.tres.rows;
    const pos = t.tvis.indexOf(o.cur);
    let x = pos < 0 ? (d > 0 ? -1 : t.tvis.length) : pos;
    for (x += d; x >= 0 && x < t.tvis.length; x += d) if (rows[t.tvis[x]].st !== "same") break;
    if (x < 0 || x >= t.tvis.length) { if (!quiet) FileDiff.atEnd(t, d); return; }
    t.endHint = 0;
    o.cur = t.tvis[x];
    const grid = $("#tv-grid", t.el);
    if (grid && ((x + 1) * RH < grid.scrollTop + RH || (x + 2) * RH > grid.scrollTop + grid.clientHeight)) grid.scrollTop = Math.max(0, x * RH - grid.clientHeight / 3);
    draw(t); info(t);
  }
  function find(t) { const q = t.el && $("#tv-q", t.el); if (q) { q.focus(); q.select(); } }
  function key(t, e) {
    const grid = $("#tv-grid", t.el); if (!grid) return;
    const page = grid.clientHeight - 2 * RH;
    const by = { PageDown: page, PageUp: -page, Home: -1e9, End: 1e9 }[e.key];
    if (by != null && !e.altKey) { e.preventDefault(); grid.scrollTop += by; return; }
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      const o = opts(t), pos = t.tvis.indexOf(o.cur), x = Math.max(0, Math.min(t.tvis.length - 1, (pos < 0 ? 0 : pos) + (e.key === "ArrowDown" ? 1 : -1)));
      o.cur = t.tvis[x];
      if ((x + 1) * RH < grid.scrollTop + RH || (x + 2) * RH > grid.scrollTop + grid.clientHeight) grid.scrollTop = Math.max(0, x * RH - grid.clientHeight / 3);
      draw(t); info(t);
    }
  }
  return { mount, go, key, find };
})();
