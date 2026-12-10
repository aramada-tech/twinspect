/* Twinspect - a file tab: two texts side by side, changes marked to the character, copy a change across,
   edit a line, save (encoding and line endings kept; the old file goes to History for Undo). */
"use strict";
const FileDiff = (() => {
  const { $, $$, esc, api, toast, fail, status, modal, menu, store, S } = Twin;
  const LH = 20;
  let charW = 0;
  function measure() {
    if (charW) return charW;
    const c = document.createElement("canvas").getContext("2d");
    c.font = '12.5px ui-monospace, "Cascadia Mono", Consolas, "SF Mono", Menlo, monospace';
    charW = c.measureText("MMMMMMMMMM").width / 10 || 7.6;
    return charW;
  }

  async function load(t) {
    const r = await api("filediff", { left: t.left, right: t.right, rules: S.rules }, { label: "Reading the files…" });
    t.L = r.left; t.R = r.right; t.binary = r.binary || null;
    t.lang = Syntax.lang(t.left || t.right) || Syntax.lang(t.right);
    t.undo = []; t.dirtyL = false; t.dirtyR = false; t.curHunk = -1;
    setDiff(t, r.diff);
    t.loaded = true;
  }
  function setDiff(t, d) {
    t.rows = d.rows; t.hunks = d.hunks; t.stats = d.stats;
    t.stL = Syntax.states(t.L.lines, t.lang); t.stR = Syntax.states(t.R.lines, t.lang);
    buildDisp(t);
    if (t.curHunk >= t.hunks.length) t.curHunk = t.hunks.length - 1;
  }
  function buildDisp(t) {
    if (!t.onlyChanges || !t.hunks.length) { t.disp = t.rows.map((_, i) => i); return; }
    const keep = new Array(t.rows.length).fill(false);
    t.hunks.forEach((h) => { for (let i = Math.max(0, h.first - 3); i <= Math.min(t.rows.length - 1, h.last + 3); i++) keep[i] = true; });
    const out = [];
    let gap = 0;
    keep.forEach((k, i) => { if (k) { if (gap) out.push(-gap); gap = 0; out.push(i); } else gap++; });
    if (gap) out.push(-gap);
    t.disp = out;                                     // negative = a "n identical lines" row
  }

  // ------------------------------------------------------------------------------------------- view
  async function mount(t, el) {
    t.el = el;
    if (!t.loaded) {
      el.innerHTML = '<div class="empty-note"><span class="spin"></span>Reading…</div>';
      try { await load(t); } catch (e) { el.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return fail(e); }
      if (Twin.S.active !== t.id) return;
    }
    const meta = (s, dirty) => s.exists ? `${s.binary ? "binary" : esc(s.encoding)} · ${s.binary ? "" : esc(s.eol_name) + " · "}${s.binary ? fmtSize(s.size) : s.lines.length + " lines"}${dirty ? ' · <span class="dirty">changed</span>' : ""}`
      : '<span style="color:var(--diff)">not there - Save creates it</span>';
    el.innerHTML = `<div class="toolbar">
      <button id="fd-prev" title="Previous difference (Alt+↑ / Shift+F8)">▲ Prev</button>
      <button id="fd-next" title="Next difference (Alt+↓ / F8)">Next ▼</button>
      <span id="fd-pos" class="muted"></span>
      <div class="sep"></div>
      <button id="fd-cr" title="Copy this change to the right (Alt+→)">Copy change →</button>
      <button id="fd-cl" title="Copy this change to the left (Alt+←)">← Copy change</button>
      <button id="fd-more" title="More">More ▾</button>
      <div class="sep"></div>
      <button id="fd-only" class="${t.onlyChanges ? "on" : ""}" title="Show only the changes with 3 lines around them">Only changes</button>
      <button id="fd-rules" title="Ignore spaces, case, line endings…">Rules…</button>
      <div class="grow"></div>
      <button id="fd-undo" title="Undo the last edit in this tab (Ctrl+Z)" ${t.undo.length ? "" : "disabled"}>Undo edit</button>
      <button id="fd-sl" title="Save the left file (Ctrl+S saves the changed side)" class="${t.dirtyL ? "primary" : ""}" ${t.dirtyL ? "" : "disabled"}>Save left</button>
      <button id="fd-sr" title="Save the right file" class="${t.dirtyR ? "primary" : ""}" ${t.dirtyR ? "" : "disabled"}>Save right</button>
    </div>
    <div class="fd">
      <div class="fd-heads"><div class="fd-head l"><span class="pth" title="${esc(t.L.path)}">&lrm;${esc(t.L.path || "(none)")}</span><span class="meta">${meta(t.L, t.dirtyL)}</span></div><div></div>
        <div class="fd-head r"><span class="pth" title="${esc(t.R.path)}">&lrm;${esc(t.R.path || "(none)")}</span><span class="meta">${meta(t.R, t.dirtyR)}</span></div><div></div></div>
      ${t.binary ? `<div class="binary-note">${t.binary.too_big ? "Too big to show as text." : "Binary files."} ${t.binary.same ? "<b>They are identical.</b>" : "<b>They differ.</b>"}<br><span class="muted">${fmtSize(t.L.size)} / ${fmtSize(t.R.size)}</span></div>` :
      `<div class="fd-body"><div class="pane" id="pa-l" tabindex="0"><div class="spacer"></div></div><div class="gut"><div class="gin"></div></div>
        <div class="pane" id="pa-r" tabindex="0"><div class="spacer"></div></div><div class="ruler" title="Click to jump"><canvas></canvas></div></div>`}
    </div>`;
    $("#fd-prev", el).onclick = () => go(t, -1);
    $("#fd-next", el).onclick = () => go(t, 1);
    $("#fd-cr", el).onclick = () => copyHunk(t, "lr");
    $("#fd-cl", el).onclick = () => copyHunk(t, "rl");
    $("#fd-more", el).onclick = (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      menu(r.left, r.bottom + 4, [
        { label: "Copy all changes to the right (take the left file)", run: () => copyAll(t, "lr") },
        { label: "Copy all changes to the left (take the right file)", run: () => copyAll(t, "rl") },
        "-",
        { label: "Reload both files from disk", run: () => reload(t) },
        { label: "Open the left file in its program", run: () => api("open", { path: t.L.path }, { quiet: true }).catch(fail), disabled: !t.L.exists },
        { label: "Open the right file in its program", run: () => api("open", { path: t.R.path }, { quiet: true }).catch(fail), disabled: !t.R.exists },
      ]);
    };
    $("#fd-only", el).onclick = () => { t.onlyChanges = !t.onlyChanges; buildDisp(t); mount(t, el); };
    $("#fd-rules", el).onclick = async () => { if (await Twin.rulesDialog()) rediff(t); };
    $("#fd-undo", el).onclick = () => undoEdit(t);
    $("#fd-sl", el).onclick = () => save(t, "l");
    $("#fd-sr", el).onclick = () => save(t, "r");
    if (t.binary) { info(t); return; }
    const pl = $("#pa-l", el), pr = $("#pa-r", el);
    let lock = false;
    const sync = (from, to) => () => {
      if (lock) return; lock = true;
      to.scrollTop = from.scrollTop; to.scrollLeft = from.scrollLeft; t.scroll = from.scrollTop;
      draw(t); lock = false;
    };
    pl.addEventListener("scroll", sync(pl, pr)); pr.addEventListener("scroll", sync(pr, pl));
    [pl, pr].forEach((p) => {
      p.addEventListener("dblclick", (e) => editAt(t, e));
      p.addEventListener("contextmenu", (e) => lineMenu(t, e));
      p.addEventListener("wheel", () => {}, { passive: true });
    });
    $(".ruler", el).addEventListener("mousedown", (e) => {
      const c = e.currentTarget.getBoundingClientRect();
      const f = (e.clientY - c.top) / c.height;
      pl.scrollTop = f * t.disp.length * LH - pl.clientHeight / 2;
    });
    new ResizeObserver(() => { draw(t); ruler(t); }).observe(pl);
    size(t);
    pl.scrollTop = t.scroll || 0;
    draw(t); ruler(t); info(t);
    if (t.curHunk < 0 && t.hunks.length && !t.scroll) { t.curHunk = 0; scrollToHunk(t); }
    pl.focus();
  }
  function unmount(t) { const p = t.el && $("#pa-l", t.el); if (p) t.scroll = p.scrollTop; }
  const fmtSize = (n) => n == null ? "" : n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1) + " KB" : (n / 1048576).toFixed(1) + " MB";

  function size(t) {
    let max = 0;
    for (const s of t.L.lines) if (s.length > max) max = s.length;
    for (const s of t.R.lines) if (s.length > max) max = s.length;
    const w = Math.min(max, 4000) * measure() + 120;
    $$(".pane .spacer", t.el).forEach((sp) => { sp.style.height = Math.max(1, t.disp.length * LH) + "px"; sp.style.width = w + "px"; });
  }
  function draw(t) {
    const pl = $("#pa-l", t.el), pr = $("#pa-r", t.el);
    if (!pl) return;
    const top = pl.scrollTop, a = Math.max(0, Math.floor(top / LH) - 20), b = Math.min(t.disp.length, Math.ceil((top + pl.clientHeight) / LH) + 20);
    const ch = t.curHunk >= 0 ? t.hunks[t.curHunk] : null;
    let hl = "", hr = "", hg = "";
    for (let k = a; k < b; k++) {
      const di = t.disp[k];
      if (di < 0) {
        const s = `<div class="ln k-gap" style="top:${k * LH}px"><span class="no"></span><span class="tx muted">⋯ ${-di} identical line(s)</span></div>`;
        hl += s; hr += s; continue;
      }
      const row = t.rows[di];
      const cur = ch && di >= ch.first && di <= ch.last ? " cur" : "";
      hl += line(t, row, "l", k, cur); hr += line(t, row, "r", k, cur);
    }
    // gutter buttons at the first row of each change on screen
    t.hunks.forEach((h, i) => {
      const k = t.disp.indexOf(h.first);
      if (k < a || k > b) return;
      hg += `<div class="h" style="top:${k * LH + 1}px"><button class="to-r" data-h="${i}" data-d="lr" title="Copy this change to the right">→</button><button class="to-l" data-h="${i}" data-d="rl" title="Copy this change to the left">←</button></div>`;
    });
    $(".spacer", pl).innerHTML = hl; $(".spacer", pr).innerHTML = hr;
    const g = $(".gin", t.el);
    g.innerHTML = hg; g.style.transform = `translateY(${-top}px)`; g.style.position = "relative";
    $$("button", g).forEach((bt) => bt.addEventListener("click", () => { t.curHunk = +bt.dataset.h; copyHunk(t, bt.dataset.d); }));
  }
  function line(t, row, s, k, cur) {
    const idx = row[s], lines = s === "l" ? t.L.lines : t.R.lines, st = s === "l" ? t.stL : t.stR;
    if (idx == null) return `<div class="ln k-fill${cur}" style="top:${k * LH}px"><span class="no"></span><span class="tx"></span></div>`;
    const spans = row.kind === "change" ? (s === "l" ? row.ls : row.rs) : null;
    const whole = row.kind === "change" && !spans.length;
    const html = Syntax.render(lines[idx], t.lang, st[idx], whole ? [] : spans);
    return `<div class="ln k-${row.kind}${cur}" data-k="${k}" style="top:${k * LH}px" ${row.kind === "minor" ? 'title="Differs only in ignored text"' : ""}><span class="no">${idx + 1}</span><span class="tx">${html || " "}</span></div>`;
  }
  function ruler(t) {
    const c = $(".ruler canvas", t.el); if (!c) return;
    const r = c.getBoundingClientRect();
    c.width = Math.max(1, r.width * devicePixelRatio); c.height = Math.max(1, r.height * devicePixelRatio);
    const g = c.getContext("2d"), n = Math.max(1, t.disp.length), H = c.height;
    const css = getComputedStyle(document.documentElement);
    const col = { change: css.getPropertyValue("--mark-chg"), del: css.getPropertyValue("--mark-del"), ins: css.getPropertyValue("--mark-ins") };
    t.disp.forEach((di, k) => {
      if (di < 0) return;
      const kind = t.rows[di].kind; if (!col[kind]) return;
      g.fillStyle = col[kind].trim() || "#f5c26b";
      g.fillRect(0, Math.floor(k / n * H), c.width, Math.max(2 * devicePixelRatio, Math.ceil(H / n)));
    });
  }
  function info(t) {
    const s = t.stats || {};
    if (t.binary) return status(`${t.binary.same ? "Identical" : "Different"} binary files`, "");
    status(t.hunks.length ? `<b>${t.hunks.length}</b> difference(s) · ${s.changed} changed, ${s.deleted} only left, ${s.inserted} only right${s.minor ? ` · ${s.minor} minor` : ""}`
      : `<b>No differences</b>${s.minor ? ` · ${s.minor} line(s) differ only in ignored text` : ""}`,
    `${t.L.lines.length} / ${t.R.lines.length} lines${t.lang ? " · " + t.lang.toUpperCase() : ""}`);
    const p = $("#fd-pos", t.el);
    if (p) p.textContent = t.hunks.length ? `${t.curHunk >= 0 ? t.curHunk + 1 : "–"} of ${t.hunks.length}` : "no differences";
    ["#fd-prev", "#fd-next", "#fd-cr", "#fd-cl"].forEach((q) => { const b = $(q, t.el); if (b) b.disabled = !t.hunks.length; });
  }

  // ---------------------------------------------------------------------------------------- moving
  function go(t, d) {
    if (!t.hunks.length) return;
    if (t.curHunk < 0) t.curHunk = d > 0 ? 0 : t.hunks.length - 1;
    else t.curHunk = Math.max(0, Math.min(t.hunks.length - 1, t.curHunk + d));
    scrollToHunk(t);
  }
  function scrollToHunk(t) {
    const pl = $("#pa-l", t.el); if (!pl) return;
    const h = t.hunks[t.curHunk]; if (!h) return;
    const k = t.disp.indexOf(h.first);
    pl.scrollTop = Math.max(0, k * LH - pl.clientHeight / 3);
    draw(t); info(t);
  }

  // ---------------------------------------------------------------------------------------- editing
  function snapshot(t) { t.undo.push({ l: t.L.lines.slice(), r: t.R.lines.slice(), dl: t.dirtyL, dr: t.dirtyR }); if (t.undo.length > 200) t.undo.shift(); }
  function markDirty(t) { t.dirty = t.dirtyL || t.dirtyR; Twin.drawTabs(); }
  async function rediff(t, keepHunk) {
    try {
      const d = await api("rediff", { a: t.L.lines, b: t.R.lines, rules: S.rules }, { quiet: true });
      const keep = t.curHunk;
      setDiff(t, d);
      if (keepHunk) t.curHunk = Math.min(keep, t.hunks.length - 1);
      const scroll = t.el && $("#pa-l", t.el) ? $("#pa-l", t.el).scrollTop : 0;
      t.scroll = scroll;
      if (Twin.S.active === t.id) mount(t, t.el);
    } catch (e) { fail(e); }
  }
  function hunkRange(t, h, s) {
    let lo = null, hi = null;
    for (let i = h.first; i <= h.last; i++) { const v = t.rows[i][s]; if (v != null) { if (lo == null) lo = v; hi = v; } }
    if (lo != null) return [lo, hi - lo + 1];
    for (let i = h.first - 1; i >= 0; i--) { const v = t.rows[i][s]; if (v != null) return [v + 1, 0]; }
    return [0, 0];
  }
  function copyHunk(t, dir) {
    if (!t.hunks.length) return;
    if (t.curHunk < 0) t.curHunk = 0;
    const h = t.hunks[t.curHunk];
    const [ss, ds] = dir === "lr" ? ["l", "r"] : ["r", "l"];
    const [sa, sn] = hunkRange(t, h, ss), [da, dn] = hunkRange(t, h, ds);
    snapshot(t);
    const src = ss === "l" ? t.L.lines : t.R.lines, dst = ds === "l" ? t.L.lines : t.R.lines;
    dst.splice(da, dn, ...src.slice(sa, sa + sn));
    if (ds === "l") t.dirtyL = true; else t.dirtyR = true;
    markDirty(t);
    rediff(t, true);
  }
  function copyAll(t, dir) {
    snapshot(t);
    if (dir === "lr") { t.R.lines = t.L.lines.slice(); t.dirtyR = true; } else { t.L.lines = t.R.lines.slice(); t.dirtyL = true; }
    markDirty(t); rediff(t);
  }
  function undoEdit(t) {
    const u = t.undo.pop(); if (!u) return toast("Nothing to undo in this tab.");
    t.L.lines = u.l; t.R.lines = u.r; t.dirtyL = u.dl; t.dirtyR = u.dr; markDirty(t); rediff(t, true);
  }
  function rowAtEvent(t, e) {
    const ln = e.target.closest(".ln"); if (!ln || ln.dataset.k == null) return null;
    const k = +ln.dataset.k, di = t.disp[k];
    if (di == null || di < 0) return null;
    return { ln, k, row: t.rows[di], side: e.currentTarget.id === "pa-l" ? "l" : "r" };
  }
  function editAt(t, e) {
    const hit = rowAtEvent(t, e); if (!hit) return;
    const idx = hit.row[hit.side]; if (idx == null) return;
    const lines = hit.side === "l" ? t.L.lines : t.R.lines;
    const tx = $(".tx", hit.ln);
    const inp = document.createElement("input");
    inp.className = "ed"; inp.value = lines[idx]; inp.spellcheck = false;
    tx.replaceWith(inp); inp.focus();
    let done = false;
    const finish = (ok) => {
      if (done) return; done = true;
      if (ok && inp.value !== lines[idx]) {
        snapshot(t); lines[idx] = inp.value;
        if (hit.side === "l") t.dirtyL = true; else t.dirtyR = true;
        markDirty(t); rediff(t, true);
      } else draw(t);
    };
    inp.addEventListener("keydown", (ev) => { ev.stopPropagation(); if (ev.key === "Enter") finish(true); if (ev.key === "Escape") finish(false); });
    inp.addEventListener("blur", () => finish(true));
  }
  function lineMenu(t, e) {
    e.preventDefault();
    const pane = e.currentTarget;                                  // gone once the event is over
    const hit = rowAtEvent(t, e);
    const s = hit ? hit.side : (pane.id === "pa-l" ? "l" : "r");
    const lines = s === "l" ? t.L.lines : t.R.lines;
    const idx = hit ? hit.row[s] : null;
    const ch = hit ? t.hunks.findIndex((h) => t.disp[hit.k] >= h.first && t.disp[hit.k] <= h.last) : -1;
    const edit = (fn) => { snapshot(t); fn(); if (s === "l") t.dirtyL = true; else t.dirtyR = true; markDirty(t); rediff(t, true); };
    menu(e.clientX, e.clientY, [
      { label: "Edit this line", key: "double-click", disabled: idx == null, run: () => editAt(t, { target: hit.ln, currentTarget: pane }) },
      { label: "Insert a line below", disabled: idx == null && lines.length > 0, run: () => edit(() => lines.splice(idx == null ? 0 : idx + 1, 0, "")) },
      { label: "Delete this line", disabled: idx == null, run: () => edit(() => lines.splice(idx, 1)) },
      "-",
      { label: "Copy this change to the right", disabled: ch < 0, run: () => { t.curHunk = ch; copyHunk(t, "lr"); } },
      { label: "Copy this change to the left", disabled: ch < 0, run: () => { t.curHunk = ch; copyHunk(t, "rl"); } },
      "-",
      { label: "Copy the line text", disabled: idx == null, run: () => navigator.clipboard.writeText(lines[idx]).then(() => toast("Copied."), () => toast(lines[idx])) },
    ]);
  }
  async function reload(t) {
    if ((t.dirtyL || t.dirtyR) && !(await Twin.confirmBox("Reload from disk?", "<p>Your changes in this tab are dropped.</p>", "Reload", "warn"))) return;
    t.loaded = false; t.scroll = 0; t.dirty = false; Twin.drawTabs(); mount(t, t.el);
  }
  async function save(t, s) {
    const side = s === "l" ? t.L : t.R;
    try {
      const r = await api("save", { path: side.path, lines: side.lines, eol: side.eol_name || "LF", encoding: side.encoding || "utf-8",
        final_newline: side.final_newline !== false, expect_mtime: side.exists ? side.mtime : null }, { label: "Saving…" });
      side.mtime = r.mtime; side.exists = true;
      if (s === "l") t.dirtyL = false; else t.dirtyR = false;
      markDirty(t);
      toast(`Saved ${side.path.split(/[\\/]/).pop()} - the old file is in History.`);
      Twin.emit("changed");
      mount(t, t.el);
    } catch (e) { fail(e); }
  }

  function keyDown(t, e) {
    if (!t.loaded) return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && e.key.toLowerCase() === "s") {
      e.preventDefault();
      if (t.dirtyL) save(t, "l");
      if (t.dirtyR) save(t, "r");
      if (!t.dirtyL && !t.dirtyR) toast("Nothing to save.");
      return;
    }
    if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "z" && t.undo.length) { e.preventDefault(); return undoEdit(t); }
    if ((e.altKey && e.key === "ArrowDown") || (e.key === "F8" && !e.shiftKey)) { e.preventDefault(); return go(t, 1); }
    if ((e.altKey && e.key === "ArrowUp") || (e.key === "F8" && e.shiftKey)) { e.preventDefault(); return go(t, -1); }
    if (e.altKey && e.key === "ArrowRight") { e.preventDefault(); return copyHunk(t, "lr"); }
    if (e.altKey && e.key === "ArrowLeft") { e.preventDefault(); return copyHunk(t, "rl"); }
  }

  Twin.on("theme", () => { const t = Twin.activeTab(); if (t && t.kind === "file") ruler(t); });
  Twin.VIEWS.file = { mount, unmount, key: keyDown };
  return {};
})();
