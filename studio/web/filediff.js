/* Twinspect - a file tab: two texts side by side, changes marked to the character, copy a change across,
   edit a line, save (encoding and line endings kept; the old file goes to History for Undo). */
"use strict";
const FileDiff = (() => {
  const { $, $$, esc, api, toast, fail, status, modal, menu, store, S } = Twin;
  const LH = 20;
  const XML_RE = /\.(xml|arxml|xsd|xsl|xslt|xaml|xlf|resx|csproj|vcxproj|props|targets|config|manifest|plist|pom|wsdl|svg|kml|gpx|dita|fxml|xhtml|rss|atom)$/i;
  const TABLE_RE = /\.(csv|tsv|tab|xlsx|xlsm)$/i;
  const PDF_RE = /\.pdf$/i;
  const IMG_RE = /\.(png|jpe?g|gif|bmp|webp|ico)$/i;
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
    t.isPdf = false;
    if (PDF_RE.test(t.left || t.right || "") && PDF_RE.test(t.right || t.left || "") && (t.L.exists || t.R.exists)) {   // PDF-01
      const d = await PdfView.asText(t, S.rules);
      if (d) { r.diff = d; t.isPdf = true; if (t.pdfMode === undefined) t.pdfMode = "text"; }
    }
    t.lang = Syntax.lang(t.left || t.right) || Syntax.lang(t.right);
    t.isXml = !t.binary && XML_RE.test(t.left || "") && XML_RE.test(t.right || "") && t.L.exists && t.R.exists;
    t.isTable = TABLE_RE.test(t.left || t.right || "") && TABLE_RE.test(t.right || t.left || "");
    if (t.tableMode === undefined || (!t.isTable)) t.tableMode = t.isTable;
    if (t.isTable && t.binary && !t.binary.too_big) t.tableMode = true;          // Excel: only as a table
    t.isImage = !!t.binary && IMG_RE.test(t.left || t.right || "") && IMG_RE.test(t.right || t.left || "");   // IMG-01
    if (t.imageMode === undefined) t.imageMode = true;
    if (t.structure === undefined) t.structure = t.isXml && S.rules.xml_smart !== false && !t.goto;
    t.xml = null;
    t.undo = []; t.dirtyL = false; t.dirtyR = false; t.curHunk = -1; t.ack = null; t.stale = null; t.held = {}; t.tres = null;
    setDiff(t, r.diff);
    t.loaded = true;
  }
  function setDiff(t, d) {
    t.rows = d.rows; t.hunks = d.hunks; t.stats = d.stats; t.indent = d.indent || null;
    if (t.showWs === undefined) t.showWs = !!t.indent;
    if (t.wrap === undefined) t.wrap = !!store.get("wrap", false);   // indentation matters (Python, YAML): show it
    t.stL = Syntax.states(t.L.lines, t.lang); t.stR = Syntax.states(t.R.lines, t.lang);
    buildDisp(t);
    if (t.curHunk >= t.hunks.length) t.curHunk = t.hunks.length - 1;
  }
  function buildDisp(t) {
    buildDisp2(t);
    t.kOf = new Int32Array(t.rows.length).fill(-1);
    t.disp.forEach((di, k) => { if (di >= 0) t.kOf[di] = k; });
    t.hunkOf = new Int32Array(t.rows.length).fill(-1);
    t.hunks.forEach((h, i) => { for (let r = h.first; r <= h.last; r++) t.hunkOf[r] = i; });
    t.marks = null;
  }
  function buildDisp2(t) {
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
      if (!Twin.isShown(t)) return;
    }
    const pages = t.isPdf && t.pdfMode === "pages";
    const tbl = t.isTable && t.tableMode, pic = !tbl && t.isImage && t.imageMode, hex = !tbl && !pic && !!t.binary, plain = !tbl && !hex && !pic && !pages && !(t.structure && t.isXml);
    const meta = (s, dirty) => s.exists ? `${s.binary ? "binary" : s.document ? "document" : esc(s.encoding)} · ${s.binary ? "" : esc(s.eol_name) + " · "}${s.binary ? fmtSize(s.size) : s.lines.length + " lines"}${s.document ? ` · <span class="ro" title="A document shown as its text: one paragraph or line of text per line. Read only - saving would lose its layout.">${esc(s.document)} text, read only</span>` : s.readonly ? ' · <span class="ro" title="A file inside a zip: read only">in a zip, read only</span>' : ""}${dirty ? ' · <span class="dirty">changed</span>' : ""}`
      : '<span style="color:var(--diff)">not there - Save creates it</span>';
    el.innerHTML = `<div class="toolbar">
      <button id="fd-prev" title="Previous difference (Alt+↑ / Shift+F8)">▲ Prev</button>
      <button id="fd-next" title="Next difference (Alt+↓ / F8)">Next ▼</button>
      <span id="fd-pos" class="muted"></span>
      <div class="sep"></div>
      <button id="fd-cr" title="Copy to right: the selected lines, else the current difference (Alt+→)">Copy to right →</button>
      <button id="fd-cl" title="Copy to left: the selected lines, else the current difference (Alt+←)">← Copy to left</button>
      <button id="fd-ref" class="icon" title="Reload both files from disk (F5) - Ctrl+F5 refreshes every tab">⟳</button>
      <label class="chk live" title="On: a file changed on disk is read again by itself. Off: both sides stay as they were opened, like in an editor; Save writes them, closing asks"><input type="checkbox" id="fd-live" ${Twin.live() ? "checked" : ""}> <span>Keep live</span></label>
      <button id="fd-more" title="More">More ▾</button>
      <div class="sep"></div>
      <button id="fd-only" class="${t.onlyChanges ? "on" : ""}" title="Show only the changes with 3 lines around them">Only changes</button>
      ${!plain ? "" : `<button id="fd-wrap" class="${t.wrap ? "on" : ""}" title="Wrap long lines in both files: no scrolling left and right (Alt+Z)">↩ Wrap</button>
      <button id="fd-ws" class="${t.showWs ? "on" : ""}" title="Show the indentation: · a space, → a tab">· Indent</button>`}
      <button id="fd-rules" title="Ignore spaces, case, line endings…">Rules…</button>
      ${plain || tbl ? `<button id="fd-find" title="Find in both files (Ctrl+F) · go to a line (Ctrl+G)">⌕ Find</button>` : ""}
      ${t.isTable ? `<div class="sep"></div><div class="seg"><button id="fd-tt" class="${tbl ? "on" : ""}" title="Compare as a table: rows by key or order, cells by column">Table</button><button id="fd-tx" class="${tbl ? "" : "on"}" ${t.binary ? "disabled" : ""} title="${t.binary ? "An Excel file has no text view" : "Compare the lines of text"}">Text</button></div>` : ""}
      ${t.isPdf ? `<div class="sep"></div><div class="seg"><button id="fd-pt" class="${pages ? "" : "on"}" title="Compare the text of the PDFs, page by page">Text</button><button id="fd-pp" class="${pages ? "on" : ""}" title="Draw the pages side by side and mark the pages that look different">Pages</button></div>` : ""}
      ${t.isImage ? `<div class="sep"></div><div class="seg"><button id="fd-ip" class="${pic ? "on" : ""}" title="Compare the pictures: side by side, slider, blink, difference">Picture</button><button id="fd-ib" class="${pic ? "" : "on"}" title="Compare the bytes">Bytes</button></div>` : ""}
      ${t.isXml ? `<div class="sep"></div><div class="seg"><button id="fd-xs" class="${t.structure ? "on" : ""}" title="Compare the XML by structure: elements matched by SHORT-NAME, name or id; order and layout ignored">Structure</button><button id="fd-xt" class="${t.structure ? "" : "on"}" title="Compare the lines of text">Text</button></div>` : ""}
      <div class="grow"></div>
      <button id="fd-undo" title="Undo the last edit in this tab (Ctrl+Z)" ${t.undo.length ? "" : "disabled"}>Undo edit</button>
      <button id="fd-sl" title="Save the left file (Ctrl+S saves the changed side)" class="${t.dirtyL ? "primary" : ""}" ${t.dirtyL ? "" : "disabled"}>Save left</button>
      <button id="fd-sr" title="Save the right file" class="${t.dirtyR ? "primary" : ""}" ${t.dirtyR ? "" : "disabled"}>Save right</button>
    </div>
    ${staleBar(t)}
    ${t.findOn && plain ? findBarHtml(t) : ""}
    <div class="fd">
      <div class="fd-heads"><div class="fd-head l"><span class="pth" title="${esc(t.L.path)}">&lrm;${esc(t.L.path || "(none)")}</span><span class="meta">${meta(t.L, t.dirtyL)}</span></div><div class="mid"></div>
        <div class="fd-head r"><span class="pth" title="${esc(t.R.path)}">&lrm;${esc(t.R.path || "(none)")}</span><span class="meta">${meta(t.R, t.dirtyR)}</span></div></div>
      ${t.structure && t.isXml ? `<div class="xs" id="xs"><div class="empty-note"><span class="spin"></span>Comparing the XML structure…</div></div>` :
      tbl ? `<div class="tv" id="tv"><div class="empty-note"><span class="spin"></span>Comparing the tables…</div></div>` :
      pages ? `<div class="iv" id="pv"><div class="empty-note"><span class="spin"></span>Drawing the pages…</div></div>` :
      pic ? `<div class="iv" id="iv"><div class="empty-note"><span class="spin"></span>Drawing the pictures…</div></div>` :
      hex ? `<div class="hx" id="hx"><div class="empty-note"><span class="spin"></span>Reading the bytes…</div></div>` :
      `<div class="fd-body${t.wrap ? " wrap" : ""}"><div class="pane" id="pa-l" tabindex="0"><div class="spacer"></div></div><div class="gut"><canvas class="map" title="Click a mark to go to that difference; click elsewhere or drag to scroll"></canvas><div class="gin"></div></div>
        <div class="pane" id="pa-r" tabindex="0"><div class="spacer"></div></div></div>`}
    </div>`;
    $("#fd-prev", el).onclick = () => go(t, -1);
    $("#fd-next", el).onclick = () => go(t, 1);
    $("#fd-cr", el).onclick = () => copyAny(t, "lr");
    $("#fd-cl", el).onclick = () => copyAny(t, "rl");
    $("#fd-more", el).onclick = (e) => {
      const r = e.currentTarget.getBoundingClientRect();
      menu(r.left, r.bottom + 4, [
        { label: "Copy all changes to the right (take the left file)", run: () => copyAll(t, "lr") },
        { label: "Copy all changes to the left (take the right file)", run: () => copyAll(t, "rl") },
        "-",
        { label: "Reload both files from disk", key: "F5", run: () => refresh(t) },
        { label: "Save as patch (unified diff)…", run: () => savePatch(t) },
        "-",
        { label: "Open the left file in the editor (at this line)", key: "Ctrl+E", run: () => editHere(t, "l"), disabled: !t.L.exists },
        { label: "Open the right file in the editor (at this line)", run: () => editHere(t, "r"), disabled: !t.R.exists },
        { label: "Open the left file in its program", run: () => api("open", { path: t.L.path }, { quiet: true }).catch(fail), disabled: !t.L.exists },
        { label: "Open the right file in its program", run: () => api("open", { path: t.R.path }, { quiet: true }).catch(fail), disabled: !t.R.exists },
        { label: "Show the left file in its folder", run: () => Twin.revealFile(t.L.path), disabled: !t.L.exists },
        { label: "Show the right file in its folder", run: () => Twin.revealFile(t.R.path), disabled: !t.R.exists },
        { label: "Editor (open files in)…", run: () => Twin.editorDialog() },
      ]);
    };
    $("#fd-only", el).onclick = () => { t.onlyChanges = !t.onlyChanges; buildDisp(t); mount(t, el); };
    if ($("#fd-wrap", el)) $("#fd-wrap", el).onclick = () => setWrap(t, !t.wrap);
    if ($("#fd-ws", el)) $("#fd-ws", el).onclick = (e) => { t.showWs = !t.showWs; e.currentTarget.classList.toggle("on", t.showWs); draw(t); };
    $("#fd-rules", el).onclick = async () => { if (await Twin.rulesDialog()) newRules(t); };
    $("#fd-undo", el).onclick = () => undoEdit(t);
    $("#fd-ref", el).onclick = () => refresh(t);
    $("#fd-live", el).onchange = (e) => setLive(e.target.checked);
    if ($("#st-reload", el)) { $("#st-reload", el).onclick = () => refresh(t, { force: true }); $("#st-keep", el).onclick = () => keepMine(t); }
    $("#fd-sl", el).onclick = () => save(t, "l");
    $("#fd-sr", el).onclick = () => save(t, "r");
    if ($("#fd-find", el)) $("#fd-find", el).onclick = () => (tbl ? TableView.find(t) : findOpen(t));
    if (t.isTable) {
      $("#fd-tt", el).onclick = () => { if (!t.tableMode) { t.tableMode = true; mount(t, el); } };
      $("#fd-tx", el).onclick = () => { if (t.tableMode && !t.binary) { t.tableMode = false; mount(t, el); } };
    }
    if (t.findOn && plain) findWire(t, el);
    if (t.isPdf) {
      $("#fd-pt", el).onclick = () => { if (t.pdfMode !== "text") { t.pdfMode = "text"; mount(t, el); } };
      $("#fd-pp", el).onclick = () => { if (t.pdfMode !== "pages") { t.pdfMode = "pages"; mount(t, el); } };
    }
    if (pages) {
      ["#fd-cr", "#fd-cl", "#fd-prev", "#fd-next", "#fd-only", "#fd-rules"].forEach((q) => { const b = $(q, el); if (b) b.disabled = true; });
      return PdfView.pages(t, el);
    }
    if (t.isImage) {
      $("#fd-ip", el).onclick = () => { if (!t.imageMode) { t.imageMode = true; mount(t, el); } };
      $("#fd-ib", el).onclick = () => { if (t.imageMode) { t.imageMode = false; mount(t, el); } };
    }
    if (pic) {
      ["#fd-cr", "#fd-cl", "#fd-prev", "#fd-next", "#fd-only"].forEach((q) => { const b = $(q, el); if (b) { b.disabled = true; b.title = "Not for pictures"; } });
      return ImageView.mount(t, el);
    }
    if (tbl || hex) {
      ["#fd-cr", "#fd-cl"].forEach((q) => { const b = $(q, el); if (b) { b.disabled = true; b.title = "Copying is for text lines"; } });
    }
    if (tbl) { $("#fd-only", el).onclick = () => { t.onlyChanges = !t.onlyChanges; mount(t, el); }; return TableView.mount(t, el); }
    if (hex) { $("#fd-only", el).disabled = true; return HexView.mount(t, el); }
    if (t.isXml) {
      $("#fd-xs", el).onclick = () => { if (!t.structure) { t.structure = true; mount(t, el); } };
      $("#fd-xt", el).onclick = () => { if (t.structure) { t.structure = false; mount(t, el); } };
    }
    if (t.structure && t.isXml) { structure(t, el); return; }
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
      p.addEventListener("mousedown", (e) => {
        if (e.button !== 0 || e.target.closest("input")) return;
        const hit = rowAtEvent(t, e); if (!hit) return;
        if (e.detail === 2) { e.preventDefault(); return editAt(t, e); }   // rows are redrawn: no dblclick event
        const di = t.disp[hit.k];
        if (e.shiftKey && t.selA != null) t.selB = di; else { t.selA = di; t.selB = di; }
        const h = t.hunks.findIndex((hh) => hh.first <= di && di <= hh.last);
        if (h >= 0) t.curHunk = h;
        draw(t); info(t);
      });
      p.addEventListener("contextmenu", (e) => lineMenu(t, e));
      p.addEventListener("wheel", () => {}, { passive: true });
    });
    // the mouse wheel anywhere on the compare scrolls both files (the middle strip and the headers too)
    const wheel = (e) => { e.preventDefault(); pl.scrollTop += e.deltaMode === 1 ? e.deltaY * LH : e.deltaMode === 2 ? e.deltaY * pl.clientHeight : e.deltaY; };
    $(".gut", el).addEventListener("wheel", wheel, { passive: false });
    $(".fd-heads", el).addEventListener("wheel", wheel, { passive: false });
    mapWire($(".gut .map", el), {
      total: () => totalH(t),
      scrollTo: (y) => { pl.scrollTop = Math.max(0, y - pl.clientHeight / 2); },
      hit: (y, tol) => {
        const m = mapHit(t.marks, y, tol); if (!m) return null;
        const h = t.hunks[m[3]], rl = hunkRange(t, h, "l"), rr = hunkRange(t, h, "r");
        const lines = (x) => x[1] ? (x[1] > 1 ? `${x[0] + 1}-${x[0] + x[1]}` : `${x[0] + 1}`) : "none";
        return { title: `Difference ${m[3] + 1} of ${t.hunks.length} · left line ${lines(rl)} · right line ${lines(rr)}`, go: () => { t.endHint = 0; t.curHunk = m[3]; scrollToHunk(t); } };
      },
    });
    $(".gin", el).addEventListener("click", (e) => {                   // a row mark in the middle: that difference
      const b = e.target.closest(".band"); if (!b || e.target.closest("button")) return;
      t.endHint = 0; t.curHunk = +b.dataset.h; draw(t); info(t);
    });
    let lastW = pl.clientWidth;
    new ResizeObserver(() => {
      if (t.wrap && pl.clientWidth !== lastW) { lastW = pl.clientWidth; size(t); }
      draw(t); ruler(t);
    }).observe(pl);
    size(t);
    pl.scrollTop = t.scroll || 0;
    draw(t); ruler(t); info(t);
    if (t.goto) return goto(t);
    if (t.curHunk < 0 && t.hunks.length && !t.scroll) { t.curHunk = 0; scrollToHunk(t); }
    pl.focus();
  }
  /** Open at a line (a text search hit): the text view, that line in the middle, the searched text marked. */
  async function goto(t) {
    const g = t.goto; t.goto = null;
    if (!g) return;
    if (t.structure) { t.structure = false; t.onlyChanges = false; buildDisp(t); t.goto = g; return mount(t, t.el); }
    toLine(t, g.side, g.line - 1);
    draw(t);
    const pl = $("#pa-l", t.el); if (pl) pl.focus();
    if (t.find) toast(`First line with “${t.find}”: ${g.side === "l" ? "left" : "right"} line ${g.line}.`);
  }
  function unmount(t) { const p = t.el && $("#pa-l", t.el); if (p) t.scroll = p.scrollTop; }
  const fmtSize = (n) => n == null ? "" : n < 1024 ? n + " B" : n < 1048576 ? (n / 1024).toFixed(1) + " KB" : (n / 1048576).toFixed(1) + " MB";

  function size(t) {
    let max = 0;
    for (const s of t.L.lines) if (s.length > max) max = s.length;
    for (const s of t.R.lines) if (s.length > max) max = s.length;
    const w = Math.min(max, 4000) * measure() + 120;
    t.hfix = {};
    layout(t);
    t.marks = null;
    $$(".pane .spacer", t.el).forEach((sp) => { sp.style.height = Math.max(1, totalH(t)) + "px"; sp.style.width = t.Y ? "100%" : w + "px"; });
  }
  // ------------------------------------------------------------------ rows' places (Wrap: rows grow)
  /** Without Wrap every row is LH high. With Wrap a row is as high as its longer side needs at the pane's width,
      so the two sides stay level; t.Y[k] = the top of display row k. A row drawn taller than counted (tabs,
      font) is put right after drawing (t.hfix). */
  function layout(t) {
    t.Y = null;
    const pl = t.wrap && t.el && $("#pa-l", t.el), pr = pl && $("#pa-r", t.el);
    if (!pl) return;
    const cols = Math.min(wrapCols(pl), wrapCols(pr));
    t.cols = cols;
    const Y = new Array(t.disp.length + 1); Y[0] = 0;
    for (let k = 0; k < t.disp.length; k++) Y[k + 1] = Y[k] + rowLines(t, k, cols) * LH;
    t.Y = Y;
  }
  function wrapCols(pane) {
    const sp = $(".spacer", pane), probe = document.createElement("div");
    probe.className = "ln"; probe.style.visibility = "hidden"; probe.innerHTML = '<span class="no"></span><span class="tx"></span>';
    sp.appendChild(probe);
    const tx = $(".tx", probe), cs = getComputedStyle(tx);
    const w = tx.getBoundingClientRect().width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
    sp.removeChild(probe);
    return Math.max(8, Math.floor(w / measure()));
  }
  function textCols(s) {
    if (s == null) return 0;
    if (s.indexOf("\t") < 0) return Math.min(s.length, 4000);   // no tab: one column per character
    let c = 0;
    for (const ch of s.length > 4000 ? s.slice(0, 4000) : s) c = ch === "\t" ? (Math.floor(c / 4) + 1) * 4 : c + 1;
    return c;
  }
  function rowLines(t, k, cols) {
    const di = t.disp[k];
    if (di < 0) return 1;
    const r = t.rows[di];
    const n = Math.max(1, Math.ceil(textCols(r.l == null ? null : t.L.lines[r.l]) / cols), Math.ceil(textCols(r.r == null ? null : t.R.lines[r.r]) / cols));
    return Math.max(n, t.hfix[k] || 0);
  }
  const yOf = (t, k) => t.Y ? t.Y[Math.min(k, t.Y.length - 1)] : k * LH;
  const hOf = (t, k) => t.Y ? t.Y[k + 1] - t.Y[k] : LH;
  const totalH = (t) => yOf(t, t.disp.length);
  const pos = (t, k) => `top:${yOf(t, k)}px${t.Y ? `;height:${hOf(t, k)}px` : ""}`;
  function kAt(t, y) {                                    // the display row at height y
    if (!t.Y) return Math.floor(y / LH);
    let lo = 0, hi = t.disp.length;
    while (lo < hi) { const m = (lo + hi + 1) >> 1; if (t.Y[m] <= y) lo = m; else hi = m - 1; }
    return lo;
  }
  /** With Wrap: rows drawn taller than counted get their real height, and the view is drawn again (once). */
  function fixHeights(t, pl, pr) {
    if (!t.Y) return false;
    const need = {};
    [pl, pr].forEach((p) => $$(".ln[data-k]", p).forEach((ln) => {
      const tx = $(".tx", ln); if (!tx) return;
      const n = Math.ceil((tx.scrollHeight - 1) / LH), k = +ln.dataset.k;
      if (n * LH > hOf(t, k)) need[k] = Math.max(need[k] || 0, n);
    }));
    const ks = Object.keys(need);
    if (!ks.length) return false;
    ks.forEach((k) => { t.hfix[k] = need[k]; });
    layout(t);
    $$(".pane .spacer", t.el).forEach((sp) => { sp.style.height = Math.max(1, totalH(t)) + "px"; });
    return true;
  }
  function draw(t, again) {
    const pl = $("#pa-l", t.el), pr = $("#pa-r", t.el);
    if (!pl) return;
    const top = pl.scrollTop, a = Math.max(0, kAt(t, top) - 20), b = Math.min(t.disp.length, kAt(t, top + pl.clientHeight) + 21);
    const ch = t.curHunk >= 0 ? t.hunks[t.curHunk] : null;
    let hl = "", hr = "", hg = "";
    for (let k = a; k < b; k++) {
      const di = t.disp[k];
      if (di < 0) {
        const s = `<div class="ln k-gap" style="${pos(t, k)}"><span class="no"></span><span class="tx muted">⋯ ${-di} identical line(s)</span></div>`;
        hl += s; hr += s; continue;
      }
      const row = t.rows[di];
      const cur = (ch && di >= ch.first && di <= ch.last ? " cur" : "") + (inSel(t, di) ? " sel" : "");
      hl += line(t, row, "l", k, cur); hr += line(t, row, "r", k, cur);
      if (row.kind === "change" || row.kind === "del" || row.kind === "ins")
        hg += `<div class="band k-${row.kind}${cur}" data-h="${t.hunkOf[di]}" style="top:${yOf(t, k)}px;height:${hOf(t, k)}px" title="Difference ${t.hunkOf[di] + 1} of ${t.hunks.length}"></div>`;
    }
    // gutter buttons at the first row of each change on screen
    t.hunks.forEach((h, i) => {
      const k = t.disp.indexOf(h.first);
      if (k < a || k > b) return;
      hg += `<div class="h" style="top:${yOf(t, k) + 1}px"><button class="to-r" data-h="${i}" data-d="lr" title="Copy this change to the right">→</button><button class="to-l" data-h="${i}" data-d="rl" title="Copy this change to the left">←</button></div>`;
    });
    $(".spacer", pl).innerHTML = hl; $(".spacer", pr).innerHTML = hr;
    const g = $(".gin", t.el);
    g.innerHTML = hg; g.style.transform = `translateY(${-top}px)`;
    $$("button", g).forEach((bt) => bt.addEventListener("click", () => { t.curHunk = +bt.dataset.h; copyHunk(t, bt.dataset.d); }));
    if (!again && fixHeights(t, pl, pr)) { t.marks = null; return draw(t, true); }
    mapView(t);
    paintFind(t);
  }
  /** The middle map: marks once per layout (one per difference), the view box and the current one on every draw. */
  function mapView(t) {
    const cv = t.el && $(".gut .map", t.el), pl = t.el && $("#pa-l", t.el);
    if (!cv || !pl) return;
    if (!t.marks) t.marks = textMarks(t);
    const h = t.curHunk >= 0 ? t.marks.find((m) => m[3] === t.curHunk) : null;
    mapPaint(cv, totalH(t), t.marks, h ? [h[0], h[1]] : null, [pl.scrollTop, pl.clientHeight]);
  }
  function textMarks(t) {
    const out = [];
    t.hunks.forEach((h, i) => {
      const k1 = t.kOf[h.first], k2 = t.kOf[h.last];
      if (k1 < 0 || k2 < 0) return;
      let kind = null;
      for (let r = h.first; r <= h.last; r++) { const kd = t.rows[r].kind; kind = kind == null || kind === kd ? kd : "change"; }
      out.push([yOf(t, k1), yOf(t, k2 + 1), kind === "del" || kind === "ins" ? kind : "change", i]);
    });
    return out;
  }
  function inSel(t, di) {
    if (t.selA == null) return false;
    return di >= Math.min(t.selA, t.selB) && di <= Math.max(t.selA, t.selB);
  }
  function line(t, row, s, k, cur) {
    const idx = row[s], lines = s === "l" ? t.L.lines : t.R.lines, st = s === "l" ? t.stL : t.stR;
    if (idx == null) return `<div class="ln k-fill${cur}" data-k="${k}" style="${pos(t, k)}"><span class="no"></span><span class="tx"></span></div>`;
    const ch = row.kind === "change";
    const html = Syntax.render(lines[idx], t.lang, st[idx], ch ? row[s + "s"] : null, t.showWs, ch ? row[s + "c"] : null);
    const mv = row.moved;                                // DIF-16: a block moved unchanged
    const tip = mv ? (mv.to != null ? `Moved: this line is at line ${mv.to + 1} on the right (block ${mv.id})` : `Moved here from line ${mv.from + 1} on the left (block ${mv.id})`)
      : row.kind === "minor" ? "Differs only in ignored text" : row.ind ? `Indentation changed: ${row.ind[0]} → ${row.ind[1]}` : "";
    return `<div class="ln k-${row.kind}${row.ind ? " ind" : ""}${mv ? " moved" : ""}${cur}" data-k="${k}" style="${pos(t, k)}" ${tip ? `title="${esc(tip)}"` : ""}><span class="no">${idx + 1}</span><span class="tx">${html || " "}</span></div>`;
  }
  function ruler(t) {                                    // colours or size changed: draw the map again
    const cv = t.el && $(".map", t.el); if (cv) cv._img = null;
    if (t.structure && t.isXml) { if (t.xmap) t.xmap(); } else mapView(t);
  }

  // ----------------------------------------------------------------------- the map in the middle strip
  /** A picture of the whole compare: a mark per difference (orange changed, red only left, green only right),
      the current one framed, the part in view as a grey box. marks = [[y0, y1, kind, id], ...] in content
      pixels, sorted by y0; total = the content height; view = [top, height]. */
  const MAPC = { change: "--mark-chg", del: "--mark-del", ins: "--mark-ins" };
  function mapPaint(cv, total, marks, cur, view) {
    const r = cv.getBoundingClientRect(); if (!r.height || !r.width) return;
    const dpr = devicePixelRatio || 1, W = Math.round(r.width * dpr), H = Math.round(r.height * dpr), T = Math.max(1, total);
    if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; cv._img = null; }
    if (!cv._img || cv._marks !== marks) {
      const off = document.createElement("canvas"); off.width = W; off.height = H;
      const o = off.getContext("2d"), css = getComputedStyle(document.documentElement), col = {};
      for (const k in MAPC) col[k] = css.getPropertyValue(MAPC[k]).trim() || "#f5a442";
      for (const [a, b, kind] of marks) { o.fillStyle = col[kind] || col.change; o.fillRect(0, Math.floor(a / T * H), W, Math.max(3 * dpr, Math.ceil((b - a) / T * H))); }
      cv._img = off; cv._marks = marks;
    }
    const g = cv.getContext("2d");
    g.clearRect(0, 0, W, H); g.drawImage(cv._img, 0, 0);
    const vy = Math.floor(view[0] / T * H), vh = Math.max(8 * dpr, Math.ceil(view[1] / T * H));
    g.fillStyle = "rgba(128,128,128,.22)"; g.fillRect(0, vy, W, vh);
    g.strokeStyle = "rgba(128,128,128,.75)"; g.lineWidth = dpr; g.strokeRect(dpr / 2, vy + dpr / 2, W - dpr, vh - dpr);
    if (cur) {
      const css = getComputedStyle(document.documentElement);
      g.strokeStyle = css.getPropertyValue("--acc").trim() || "#2f6fdf"; g.lineWidth = 2 * dpr;
      const y = Math.floor(cur[0] / T * H);
      g.strokeRect(dpr, y - dpr, W - 2 * dpr, Math.max(4 * dpr, Math.ceil((cur[1] - cur[0]) / T * H)) + 2 * dpr);
    }
  }
  /** The mark nearest to y within tol (content pixels), or null. */
  function mapHit(marks, y, tol) {
    if (!marks || !marks.length) return null;
    let lo = 0, hi = marks.length - 1;
    while (lo < hi) { const m = (lo + hi + 1) >> 1; if (marks[m][0] <= y) lo = m; else hi = m - 1; }
    let best = null, bd = Infinity;
    for (let i = Math.max(0, lo - 1); i <= Math.min(marks.length - 1, lo + 1); i++) {
      const [a, b] = marks[i], d = y < a ? a - y : y > b ? y - b : 0;
      if (d <= tol && d < bd) { best = marks[i]; bd = d; }
    }
    return best;
  }
  /** Mouse on the map: a mark goes to that difference; elsewhere scrolls there, dragging scrolls along. */
  function mapWire(cv, o) {
    if (!cv) return;
    const yAt = (e) => { const r = cv.getBoundingClientRect(); return Math.max(0, (e.clientY - r.top) / r.height) * o.total(); };
    const tol = () => o.total() / Math.max(1, cv.getBoundingClientRect().height) * 4;
    cv.onmousedown = (e) => {
      if (e.button) return;
      e.preventDefault();
      const h = o.hit(yAt(e), tol());
      if (h) return h.go();
      o.scrollTo(yAt(e));
      const mv = (ev) => o.scrollTo(yAt(ev));
      const up = () => { window.removeEventListener("mousemove", mv); window.removeEventListener("mouseup", up); };
      window.addEventListener("mousemove", mv); window.addEventListener("mouseup", up);
    };
    cv.onmousemove = (e) => {
      const h = o.hit(yAt(e), tol());
      cv.title = h ? h.title + " - click to go there" : "Click or drag to scroll there";
      cv.style.cursor = h ? "pointer" : "default";
    };
  }
  /** Next at the last difference (or Prev at the first): say so; pressed again, the next file that differs. */
  function atEnd(t, d) {
    const more = typeof Folders !== "undefined" && Folders.hasResult && Folders.hasResult();
    if (more && t.endHint === d) {
      t.endHint = 0;
      const name = Folders.nextFile(t.left, t.right, d);
      if (!name) return toast(d > 0 ? "No file that differs after this one." : "No file that differs before this one.");
      toast(`${d > 0 ? "Next" : "Previous"} file that differs: ${name}`);
      if (!t.dirty) Twin.closeTab(t.id);
      return;
    }
    t.endHint = d;
    toast((d > 0 ? "This was the last difference in this file." : "This was the first difference in this file.")
      + (more ? ` Press ${d > 0 ? "Next (F8)" : "Prev (Shift+F8)"} again for the ${d > 0 ? "next" : "previous"} file that differs.` : ""));
  }
  function info(t) {
    const s = t.stats || {};
    if (t.binary || (t.isTable && t.tableMode)) return;
    status(t.hunks.length ? `<b>${t.hunks.length}</b> difference(s) · ${s.changed} changed, ${s.deleted} only left, ${s.inserted} only right${s.indent ? ` · <span class="ind-note">${s.indent} indent change(s)</span>` : ""}${s.minor ? ` · ${s.minor} minor` : ""}${s.moved ? ` · <span title="Blocks deleted in one place and inserted unchanged in another: striped, ⇄ by the line number">${s.moved} moved block(s)</span>` : ""}`
      : `<b>No differences</b>${s.minor ? ` · ${s.minor} line(s) differ only in ignored text` : ""}`,
    `${t.L.lines.length} / ${t.R.lines.length} lines${t.lang ? " · " + t.lang.toUpperCase() : ""}${indentInfo(t)}`);
    const p = $("#fd-pos", t.el);
    if (p) p.textContent = t.hunks.length ? `${t.curHunk >= 0 ? t.curHunk + 1 : "–"} of ${t.hunks.length}` : "no differences";
    ["#fd-prev", "#fd-next"].forEach((q) => { const b = $(q, t.el); if (b) b.disabled = !t.hunks.length; });
    ["#fd-cr", "#fd-cl"].forEach((q) => { const b = $(q, t.el); if (b) b.disabled = !t.hunks.length && t.selA == null; });
  }

  /** Wrap on / off for this tab; the choice is kept for the next files opened. */
  function setWrap(t, on) {
    const pl = t.el && $("#pa-l", t.el);
    const k = pl ? kAt(t, pl.scrollTop) : 0;          // keep the top row in view
    t.wrap = on; store.set("wrap", on);
    if (!pl) return;
    $("#fd-wrap", t.el).classList.toggle("on", on);
    $(".fd-body", t.el).classList.toggle("wrap", on);
    pl.scrollLeft = 0; $("#pa-r", t.el).scrollLeft = 0;
    size(t); pl.scrollTop = yOf(t, k); draw(t); ruler(t);
  }
  /** How each side indents, when indentation matters: "indent 4 spaces | tabs", mixed sides in red. */
  function indentInfo(t) {
    if (!t.indent) return "";
    const w = (x) => x.kind === "spaces" ? `${x.step || "?"} spaces` : x.kind === "tabs" ? "tabs"
      : x.kind === "mixed" ? `<span class="ind-note" title="${x.tabs + x.both} line(s) indented with tabs, ${x.spaces + x.both} with spaces">tabs + spaces mixed</span>` : "none";
    const l = w(t.indent.left), r = w(t.indent.right);
    return ` · indent ${l === r ? l : `${l} | ${r}`}`;
  }

  // ---------------------------------------------------------------------------------------- moving
  function go(t, d) {
    if (t.isTable && t.tableMode) return TableView.go(t, d);
    if (t.binary && t.isImage && t.imageMode) return;
    if (t.binary) return HexView.go(t, d);
    if (t.structure && t.isXml && (t.xlay || "table") === "table") return xtMove(t, d, true);
    if (t.structure && t.isXml) return xmove(t, d);
    if (!t.hunks.length || (t.curHunk >= 0 && (t.curHunk + d < 0 || t.curHunk + d >= t.hunks.length))) return atEnd(t, d);
    t.endHint = 0;
    t.curHunk = t.curHunk < 0 ? (d > 0 ? 0 : t.hunks.length - 1) : t.curHunk + d;
    scrollToHunk(t);
  }
  // ------------------------------------------------------------------------------- XML by structure
  const XKIND = { changed: ["≠", "Changed", "diff"], removed: ["◀", "Only left", "lo"], added: ["▶", "Only right", "ro"] };
  /** What → and ← do for one change, in words (buttons, menu, toast). */
  function xverbs(ch) {
    if (ch.kind === "removed") return { lr: "Copy to right (insert it in the right file)", rl: "Remove from left" };
    if (ch.kind === "added") return { lr: "Remove from right", rl: "Copy to left (insert it in the left file)" };
    return { lr: "Copy to right (the right takes the left value)", rl: "Copy to left (the left takes the right value)" };
  }
  async function structure(t, el) {
    if ((t.xlay || "table") === "table") return xtable(t, el);
    const box = $("#xs", el);
    if (!t.xml) {
      try { t.xml = await api("xmldiff", { a: t.L.lines, b: t.R.lines, rules: S.rules }, { quiet: true }); }
      catch (e) { t.xml = { error: e.message }; }
      if (!box.isConnected) return;
    }
    const x = t.xml;
    if (x.error) {
      box.innerHTML = `<div class="empty-note">Not compared by structure: ${esc(x.error)}<br><br><button id="xs-text">Show the text compare</button></div>`;
      $("#xs-text", box).onclick = () => { t.structure = false; mount(t, el); };
      status("Not compared by structure", "");
      return;
    }
    const c = x.counts || {};
    const n = x.changes.length;
    if (t.xsel != null && t.xsel >= n) t.xsel = n ? n - 1 : null;
    if (t.xsel == null && n) t.xsel = 0;                // like the cursor on the first difference
    $$("#fd-only", el).forEach((b) => { b.disabled = true; });
    const syncBar = () => {
      ["#fd-cr", "#fd-cl"].forEach((q) => { const b = $(q, el); if (b) b.disabled = t.xsel == null; });
      ["#fd-prev", "#fd-next"].forEach((q) => { const b = $(q, el); if (b) b.disabled = !n; });
      const pos = $("#fd-pos", el); if (pos) pos.textContent = n ? `${t.xsel != null ? t.xsel + 1 : "–"} of ${n}` : "no differences";
      const cr = $("#fd-cr", el), cl = $("#fd-cl", el);
      if (t.xsel != null && cr) { const v = xverbs(x.changes[t.xsel]); cr.title = v.lr + " (Alt+→)"; cl.title = v.rl + " (Alt+←)"; }
    };
    syncBar();
    status(n ? `<b>${n}${x.truncated ? "+" : ""}</b> XML change(s) · ${c.changed || 0} changed, ${c.removed || 0} only left, ${c.added || 0} only right`
      : "<b>Same XML content</b> · order or layout may differ", "XML by structure");
    if (!n) {
      const ign = S.rules.xml_ignore_attrs || [];
      box.innerHTML = `<div class="empty-note"><b>Same XML content.</b><br><span class="muted">Elements are matched by SHORT-NAME, name or id; order and indentation${ign.length ? " and the attributes " + esc(ign.join(", ")) : ""} are ignored.</span></div>`;
      return;
    }
    box.innerHTML = `<div class="xs-bar">${xlaySeg(t)}<input id="xs-q" placeholder="Filter by name, path or value" value="${esc(t.xq || "")}">
        <div class="seg" id="xs-k">${[["", "All"], ["changed", "Changed"], ["removed", "Only left"], ["added", "Only right"]].map(([k, l]) => `<button data-k="${k}" class="${(t.xk || "") === k ? "on" : ""}">${l}${k ? ` <span class="muted">${c[k] || 0}</span>` : ""}</button>`).join("")}</div>
        <span class="muted">→ / ← copy a value or a whole container (Alt+→ / Alt+←) · double-click shows it in the text</span></div>
      <div class="xs-list" id="xs-list" tabindex="0"></div>`;
    const list = $("#xs-list", box);
    const paint = () => {
      const q = (t.xq || "").toLowerCase(), k = t.xk || "";
      let html = "", last = null, shown = 0;
      t.xvis = [];
      x.changes.forEach((ch, i) => {
        if (k && ch.kind !== k) return;
        if (q && ![ch.where, ch.what, ch.left, ch.right].some((v) => v && String(v).toLowerCase().includes(q))) return;
        if (++shown > 3000) return;
        t.xvis.push(i);
        if (ch.where !== last) { html += `<div class="xs-where">${esc(ch.where)}</div>`; last = ch.where; }
        const [ic, lab, cls] = XKIND[ch.kind];
        const v = xverbs(ch);
        const val = ch.kind === "changed" ? `<span class="xs-l">${esc(ch.left ?? "")}</span> <span class="muted">→</span> <span class="xs-r">${esc(ch.right ?? "")}</span>`
          : ch.kind === "removed" ? `<span class="xs-l">${esc(ch.left ?? "")}</span>` : `<span class="xs-r">${esc(ch.right ?? "")}</span>`;
        html += `<div class="xs-row${t.xsel === i ? " sel" : ""}" data-i="${i}" title="${lab} - left line ${ch.ll}, right line ${ch.rl}"><span class="xs-ic ${cls}">${ic}</span><span class="xs-what">${esc(ch.what || "(element)")}</span><span class="xs-val">${val}</span>`
          + `<span class="xs-act"><button class="to-r" data-d="lr" title="${esc(v.lr)}">→</button><button class="to-l" data-d="rl" title="${esc(v.rl)}">←</button></span></div>`;
      });
      if (shown > 3000) html += `<div class="empty-note">${shown - 3000} more - narrow the filter.</div>`;
      list.innerHTML = html || '<div class="empty-note">Nothing matches the filter.</div>';
      const s = t.xsel != null && $(`.xs-row[data-i="${t.xsel}"]`, list);
      if (s) s.scrollIntoView({ block: "nearest" });
    };
    t.xpaint = () => { $$(".xs-row", list).forEach((r) => r.classList.toggle("sel", +r.dataset.i === t.xsel)); syncBar();
      const s = t.xsel != null && $(`.xs-row[data-i="${t.xsel}"]`, list); if (s) s.scrollIntoView({ block: "nearest" }); };
    paint();
    xlayWire(t, el, box);
    $("#xs-q", box).oninput = (e) => { t.xq = e.target.value; paint(); };
    $$("#xs-k button", box).forEach((b) => { b.onclick = () => { t.xk = b.dataset.k; $$("#xs-k button", box).forEach((o) => o.classList.toggle("on", o === b)); paint(); }; });
    list.onclick = (e) => {
      const r = e.target.closest(".xs-row"); if (!r) return;
      const i = +r.dataset.i;
      const bt = e.target.closest(".xs-act button");
      t.xsel = i; t.xpaint();
      if (bt) return xcopy(t, i, bt.dataset.d);
      list.focus();
    };
    list.ondblclick = (e) => { const r = e.target.closest(".xs-row"); if (r && !e.target.closest(".xs-act")) xshow(t, +r.dataset.i); };
    list.oncontextmenu = (e) => {
      const r = e.target.closest(".xs-row"); if (!r) return;
      e.preventDefault();
      const i = +r.dataset.i, v = xverbs(x.changes[i]);
      t.xsel = i; t.xpaint();
      menu(e.clientX, e.clientY, [
        { label: v.lr, key: "Alt+→", run: () => xcopy(t, i, "lr") },
        { label: v.rl, key: "Alt+←", run: () => xcopy(t, i, "rl") },
        "-",
        { label: "Show it in the text", key: "double-click", run: () => xshow(t, i) },
      ]);
    };
    if (t.xfocus) { list.focus(); t.xfocus = false; }
  }
  // ------------------------------------------------------------- XML side by side (XML-07)
  const XRH = 22;
  const XST = { same: "Same", changed: "Changed", inner: "Something inside differs", lo: "Only left", ro: "Only right" };
  function xlaySeg(t) {
    const lay = t.xlay || "table";
    return `<div class="seg" id="xs-lay"><button data-l="table" class="${lay === "table" ? "on" : ""}" title="Both files side by side, every element on its own row, matched by name">Side by side</button><button data-l="list" class="${lay === "list" ? "on" : ""}" title="Only the changes, as a list">Changes</button></div>`;
  }
  function xlayWire(t, el, box) {
    $$("#xs-lay button", box).forEach((b) => { b.onclick = () => { if ((t.xlay || "table") !== b.dataset.l) { t.xlay = b.dataset.l; structure(t, el); } }; });
  }
  const xdiff = (r) => r.st !== "same";
  /** The rows to draw: folded branches, the "only changes" switch and the filter applied. */
  function xtRows(t) {
    const x = t.xtab, rows = x.rows, out = [];
    const q = (t.xq || "").toLowerCase();
    let keep = null;
    if (q) {                                               // rows that match, and the rows above them
      keep = new Uint8Array(rows.length);
      rows.forEach((r, i) => {
        if (![r.l, r.r].some((v) => v && v.toLowerCase().includes(q))) return;
        for (let k = i; k >= 0 && !keep[k]; k = x.par[k]) keep[k] = 1;
        for (let k = i + 1; k < rows.length && rows[k].d > r.d; k++) keep[k] = 1;   // and what is inside them
      });
    }
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i];
      if ((t.xonly && !xdiff(r)) || (keep && !keep[i])) { i = x.end[i] - 1; continue; }
      out.push(i);
      if (t.xfold.has(i)) i = x.end[i] - 1;
    }
    return out;
  }
  async function xtable(t, el) {
    const box = $("#xs", el);
    if (!t.xtab) {
      try { t.xtab = await api("xmltable", { a: t.L.lines, b: t.R.lines, rules: S.rules }, { quiet: true }); }
      catch (e) { t.xtab = { error: e.message }; }
      if (!box.isConnected) return;
      const x = t.xtab;
      if (!x.error) {                                      // parent and end of each row's branch
        const n = x.rows.length, st = [];
        x.par = new Int32Array(n); x.end = new Int32Array(n);
        x.rows.forEach((r, i) => {
          while (st.length && x.rows[st[st.length - 1]].d >= r.d) x.end[st.pop()] = i;
          x.par[i] = st.length ? st[st.length - 1] : -1; st.push(i);
        });
        while (st.length) x.end[st.pop()] = n;
      }
    }
    const x = t.xtab;
    if (x.error) {
      box.innerHTML = `<div class="empty-note">Not compared by structure: ${esc(x.error)}<br><br><button id="xs-text">Show the text compare</button></div>`;
      $("#xs-text", box).onclick = () => { t.structure = false; mount(t, el); };
      status("Not compared by structure", "");
      return;
    }
    if (!t.xfold) t.xfold = new Set();
    const c = x.counts, nd = c.changed + c.lo + c.ro;
    const only = $("#fd-only", el);
    if (only) { only.disabled = false; only.classList.toggle("on", !!t.xonly); only.title = "Show only the rows that differ (and the rows above them)";
      only.onclick = () => { t.xonly = !t.xonly; only.classList.toggle("on", t.xonly); paint(true); }; }
    status(nd ? `<b>${nd}${x.truncated ? "+" : ""}</b> element(s) differ · ${c.changed} changed, ${c.lo} only left, ${c.ro} only right · ${c.same} same`
      : "<b>Same XML content</b> · order or layout may differ", `${x.rows.length} elements · XML side by side`);
    box.innerHTML = `<div class="xs-bar">${xlaySeg(t)}<input id="xs-q" placeholder="Filter by name or value" value="${esc(t.xq || "")}">
        <button id="xt-exp" title="Open every element">Expand all</button><button id="xt-col" title="Close every element with something inside">Collapse all</button>
        <button id="xt-csv" title="Save the table as a CSV file (opens in a spreadsheet)">Save as CSV</button>
        <span class="muted"><span title="→ / ← (Alt+→ / Alt+←) copy the element with all inside it · F8 next difference · double-click shows it in the text">→ ← copies a whole element · F8 next · double-click: text</span></span></div>
      <div class="xt-wrap"><div class="xt-list" id="xt-list" tabindex="0"><div class="xt-sp"></div></div><canvas class="map xt-map"></canvas></div>`;
    xlayWire(t, el, box);
    const list = $("#xt-list", box), sp = $(".xt-sp", list);
    const cell = (i, r, side) => {
      const s = side === "l" ? r.l : r.r, no = side === "l" ? r.ll : r.rl;
      if (s == null) return `<div class="xt-c ${side} none"><span class="no"></span></div>`;
      const tw = r.kids ? `<span class="tw" data-f="${i}">${t.xfold.has(i) ? "▸" : "▾"}</span>` : '<span class="tw"></span>';
      const m = s.match(/^(\S+)(  (\S.*?))?((?: [\w:.-]+="[^"]*")*)(?: = (.*))?$/s) || [s, s];
      const body = `<span class="tg">${esc(m[1] || "")}</span>${m[3] ? ` <b>${esc(m[3])}</b>` : ""}${m[4] ? `<span class="at">${esc(m[4])}</span>` : ""}${m[5] != null ? ` <span class="eq">=</span> <span class="vl">${esc(m[5])}</span>` : ""}`;
      return `<div class="xt-c ${side}"><span class="no">${no || ""}</span><span class="tx" style="padding-left:${6 + r.d * 16}px">${tw}${body}</span></div>`;
    };
    const draw = () => {
      const vis = t.xtv, top = list.scrollTop, h = list.clientHeight || 600;
      const a = Math.max(0, Math.floor(top / XRH) - 10), b = Math.min(vis.length, Math.ceil((top + h) / XRH) + 10);
      let html = "";
      for (let k = a; k < b; k++) {
        const i = vis[k], r = x.rows[i];
        html += `<div class="xt-row st-${r.st}${t.xrsel === i ? " sel" : ""}" data-i="${i}" style="top:${k * XRH}px" title="${XST[r.st]}">${cell(i, r, "l")}`
          + `<div class="xt-m">${xdiff(r) ? `<button class="to-r" data-d="lr" title="Copy to right">→</button><button class="to-l" data-d="rl" title="Copy to left">←</button>` : ""}</div>${cell(i, r, "r")}</div>`;
      }
      $$(".xt-row", list).forEach((n) => n.remove());
      sp.insertAdjacentHTML("afterend", html);
      xmapView();
    };
    const cv = $(".xt-map", box);
    let xmarks = null;
    const xmapView = () => {
      if (!cv.isConnected) return;
      cv.style.left = Math.round((list.clientWidth - 66) / 2) + "px"; cv.style.height = list.clientHeight + "px";
      if (!xmarks) {
        xmarks = []; const K = { changed: "change", lo: "del", ro: "ins" };
        t.xtv.forEach((i, k) => {
          const kd = K[x.rows[i].st]; if (!kd) return;
          const last = xmarks[xmarks.length - 1];
          if (last && last[2] === kd && last[1] === k * XRH) last[1] = (k + 1) * XRH; else xmarks.push([k * XRH, (k + 1) * XRH, kd, i]);
        });
      }
      const k = t.xtv.indexOf(t.xrsel);
      mapPaint(cv, t.xtv.length * XRH, xmarks, k >= 0 ? [k * XRH, (k + 1) * XRH] : null, [list.scrollTop, list.clientHeight]);
    };
    t.xmap = () => { xmarks = null; xmapView(); };
    mapWire(cv, {
      total: () => t.xtv.length * XRH,
      scrollTo: (y) => { list.scrollTop = Math.max(0, y - list.clientHeight / 2); },
      hit: (y, tol) => {
        const m = mapHit(xmarks, y, tol); if (!m) return null;
        const r = x.rows[m[3]], label = String(r.l || r.r || "").replace(/\s+/g, " ");
        return { title: `${XST[r.st]}: ${label.length > 70 ? label.slice(0, 70) + "…" : label}`, go: () => { t.endHint = 0; t.xrsel = m[3]; xtShow(t); } };
      },
    });
    cv.addEventListener("wheel", (e) => { e.preventDefault(); list.scrollTop += e.deltaMode === 1 ? e.deltaY * XRH : e.deltaY; }, { passive: false });
    new ResizeObserver(() => xmapView()).observe(list);
    const paint = (keepTop) => {
      t.xtv = xtRows(t);
      t.xvis = t.xtv;
      sp.style.height = t.xtv.length * XRH + "px";
      if (!t.xtv.length) { $$(".xt-row", list).forEach((n) => n.remove()); }
      xmarks = null;
      draw();
      if (!keepTop) xtShow(t);
    };
    t.xtdraw = draw;
    t.xpaint = () => { draw(); xtShow(t); };
    list.onscroll = draw;
    paint(true);
    if (t.xtop) list.scrollTop = t.xtop;
    if (t.xrsel == null) { const first = t.xtv.find((i) => x.rows[i].st !== "same" && x.rows[i].st !== "inner"); if (first != null) { t.xrsel = first; xtShow(t); } }
    else xtShow(t);
    draw();
    $("#xs-q", box).oninput = (e) => { t.xq = e.target.value; paint(true); };
    $("#xt-exp", box).onclick = () => { t.xfold.clear(); paint(true); };
    $("#xt-col", box).onclick = () => { x.rows.forEach((r, i) => { if (r.kids && r.d > 0) t.xfold.add(i); }); paint(true); };
    $("#xt-csv", box).onclick = () => xtCsv(t);
    list.onclick = (e) => {
      const f = e.target.closest(".tw[data-f]");
      if (f) { const i = +f.dataset.f; if (t.xfold.has(i)) t.xfold.delete(i); else t.xfold.add(i); return paint(true); }
      const r = e.target.closest(".xt-row"); if (!r) return;
      t.xrsel = +r.dataset.i; t.xtop = list.scrollTop;
      const bt = e.target.closest(".xt-m button");
      $$(".xt-row.sel", list).forEach((n) => n.classList.remove("sel")); r.classList.add("sel");
      ["#fd-cr", "#fd-cl"].forEach((q) => { const b = $(q, el); if (b) b.disabled = x.rows[t.xrsel].st === "same"; });
      if (bt) return xcopyrow(t, t.xrsel, bt.dataset.d);
      list.focus();
    };
    list.ondblclick = (e) => { const r = e.target.closest(".xt-row"); if (r && !e.target.closest(".xt-m, .tw")) xtShowText(t, +r.dataset.i); };
    list.oncontextmenu = (e) => {
      const r = e.target.closest(".xt-row"); if (!r) return;
      e.preventDefault();
      const i = +r.dataset.i, row = x.rows[i];
      t.xrsel = i; draw();
      menu(e.clientX, e.clientY, [
        { label: row.st === "ro" ? "Remove from right" : "Copy to right", key: "Alt+→", disabled: row.st === "same", run: () => xcopyrow(t, i, "lr") },
        { label: row.st === "lo" ? "Remove from left" : "Copy to left", key: "Alt+←", disabled: row.st === "same", run: () => xcopyrow(t, i, "rl") },
        "-",
        { label: "Show it in the text", key: "double-click", run: () => xtShowText(t, i) },
        { label: t.xfold.has(i) ? "Open" : "Close", disabled: !row.kids, run: () => { if (t.xfold.has(i)) t.xfold.delete(i); else t.xfold.add(i); paint(true); } },
      ]);
    };
    if (t.xfocus) { list.focus(); t.xfocus = false; }
  }
  /** Scroll the selected row into view (opening the branches above it). */
  function xtShow(t) {
    const list = t.el && $("#xt-list", t.el); if (!list || t.xrsel == null) return;
    const x = t.xtab;
    let opened = false;
    for (let k = x.par[t.xrsel]; k >= 0; k = x.par[k]) if (t.xfold.delete(k)) opened = true;
    if (opened) { t.xtv = t.xvis = xtRows(t); $(".xt-sp", list).style.height = t.xtv.length * XRH + "px"; }
    const k = t.xtv.indexOf(t.xrsel);
    if (k >= 0 && (k * XRH < list.scrollTop || (k + 1) * XRH > list.scrollTop + list.clientHeight)) list.scrollTop = Math.max(0, k * XRH - list.clientHeight / 3);
    t.xtop = list.scrollTop;
    if (t.xtdraw) t.xtdraw();
    const p = $("#fd-pos", t.el), x2 = t.xtab, dl = xdiffs(t);
    let at = 0;
    for (let n = 0; n < dl.length && dl[n] <= t.xrsel; n++) at = n + 1;
    if (p) p.textContent = dl.length ? `${at || "–"} of ${dl.length}` : "no differences";
    ["#fd-cr", "#fd-cl"].forEach((q) => { const b = $(q, t.el); if (b) b.disabled = x2.rows[t.xrsel].st === "same"; });
  }
  /** The rows that count as one difference each: changed, only left, only right (a one-side branch once). */
  function xdiffs(t) {
    const x = t.xtab;
    if (x.dl) return x.dl;
    x.dl = [];
    x.rows.forEach((r, i) => {
      if (r.st !== "changed" && r.st !== "lo" && r.st !== "ro") return;
      if ((r.st === "lo" || r.st === "ro") && x.par[i] >= 0 && x.rows[x.par[i]].st === r.st) return;
      x.dl.push(i);
    });
    return x.dl;
  }
  /** Arrow keys: one row; F8 / Next: the next row that itself differs (changed, only left, only right). */
  function xtMove(t, d, diffOnly) {
    const x = t.xtab; if (!x || x.error) return;
    if (diffOnly) {
      const dl = xdiffs(t), cur = t.xrsel == null ? (d > 0 ? -1 : x.rows.length) : t.xrsel;
      const i = d > 0 ? dl.find((j) => j > cur) : [...dl].reverse().find((j) => j < cur);
      if (i == null) return atEnd(t, d);
      t.endHint = 0; t.xrsel = i; return xtShow(t);
    }
    const vis = t.xtv || [];
    let k = vis.indexOf(t.xrsel);
    k = k < 0 ? 0 : Math.max(0, Math.min(vis.length - 1, k + d));
    t.xrsel = vis[k]; xtShow(t);
  }
  async function xtShowText(t, i) {
    const r = t.xtab && t.xtab.rows[i]; if (!r) return;
    t.structure = false; t.onlyChanges = false; buildDisp(t);
    await mount(t, t.el);
    toLine(t, r.ll != null ? "l" : "r", (r.ll != null ? r.ll : r.rl) - 1);
  }
  async function xcopyrow(t, i, dir) {
    const x = t.xtab;
    if (i == null || !x || !x.rows[i]) return toast("Select a row first.");
    const row = x.rows[i];
    if (row.st === "same") return toast("This row is the same on both sides.");
    let r;
    try {
      r = await api("xmlcopyrow", { a: t.L.lines, b: t.R.lines, index: i, dir, rules: S.rules, expect: { l: row.l, r: row.r } }, { label: "Copying…" });
    } catch (e) { return fail(e); }
    if (r.error) { toast(r.error); t.xtab = null; return mount(t, t.el); }
    snapshot(t);
    if (r.side === "l") { t.L.lines = r.lines; t.dirtyL = true; } else { t.R.lines = r.lines; t.dirtyR = true; }
    markDirty(t);
    t.xfocus = true;
    const what = (row.l || row.r).split(" = ")[0];
    toast(`${(dir === "lr" ? (row.st === "ro" ? "Removed from right" : "Copied to right") : (row.st === "lo" ? "Removed from left" : "Copied to left"))}: ${what} - Save ${r.side === "l" ? "left" : "right"} to keep it.`);
    rediff(t, true);
  }
  function xtCsv(t) {
    const x = t.xtab, path = [];
    const q = (v) => (v == null ? "" : /[",\n;]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : String(v));
    const name = (s) => { if (s == null) return ""; const m = s.match(/^(\S+)(?:  (\S+))?/); return m ? (m[2] || m[1]) : s; };
    const val = (s) => (s == null ? "" : s.includes(" = ") ? s.slice(s.indexOf(" = ") + 3) : "");
    const lines = ["Status,Path,Element,Left value,Right value,Left line,Right line"];
    x.rows.forEach((r, i) => {
      path.length = r.d; path.push(name(r.l != null ? r.l : r.r));
      if (t.xonly && !xdiff(r)) return;
      lines.push([XST[r.st], "/" + path.join("/"), (r.l || r.r).split(" ")[0], val(r.l), val(r.r), r.ll, r.rl].map(q).join(","));
    });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob(["﻿" + lines.join("\r\n")], { type: "text/csv" }));
    const nm = (p) => String(p || "").split(/[\\/]/).pop().replace(/\.[^.]*$/, "");
    a.download = `twinspect_${nm(t.L.path)}_vs_${nm(t.R.path)}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    toast(`Saved ${lines.length - 1} rows as CSV to your downloads.`);
  }
  function xmove(t, d) {
    const vis = t.xvis || [];
    if (!vis.length) return;
    let k = vis.indexOf(t.xsel);
    k = k < 0 ? (d > 0 ? 0 : vis.length - 1) : Math.max(0, Math.min(vis.length - 1, k + d));
    t.xsel = vis[k];
    if (t.xpaint) t.xpaint();
  }
  async function xshow(t, i) {
    const ch = t.xml && t.xml.changes[i]; if (!ch) return;
    t.structure = false; t.onlyChanges = false; buildDisp(t);
    await mount(t, t.el);
    toLine(t, ch.kind === "added" ? "r" : "l", (ch.kind === "added" ? ch.rl : ch.ll) - 1);
  }
  async function xcopy(t, i, dir) {
    const x = t.xml;
    if (i == null || !x || !x.changes[i]) return toast("Select a change first.");
    const ch = x.changes[i];
    let r;
    try {
      r = await api("xmlcopy", { a: t.L.lines, b: t.R.lines, index: i, dir, rules: S.rules,
        expect: { kind: ch.kind, where: ch.where, what: ch.what } }, { label: "Copying…" });
    } catch (e) { return fail(e); }
    if (r.error) { toast(r.error); t.xml = null; return mount(t, t.el); }
    snapshot(t);
    if (r.side === "l") { t.L.lines = r.lines; t.dirtyL = true; } else { t.R.lines = r.lines; t.dirtyR = true; }
    markDirty(t);
    t.xsel = i;                                     // the next change moves up into this place
    t.xfocus = true;
    toast(`${xverbs(ch)[dir].split(" (")[0]}: ${ch.where} ${ch.what || ""} - Save ${r.side === "l" ? "left" : "right"} to keep it.`);
    rediff(t, true);
  }
  function toLine(t, side, line, select) {
    const pl = $("#pa-l", t.el); if (!pl) return;
    const i = t.rows.findIndex((r) => (side === "l" ? r.l : r.r) === line);
    if (i < 0) return;
    showRow(t, i);
    if (select) { t.selA = t.selB = i; }
    const k = t.kOf[i];
    pl.scrollTop = Math.max(0, yOf(t, k) - pl.clientHeight / 3);
    const h = t.hunks.findIndex((hh) => hh.first <= i && i <= hh.last);
    if (h >= 0) t.curHunk = h;
    draw(t); info(t);
  }
  function scrollToHunk(t) {
    const pl = $("#pa-l", t.el); if (!pl) return;
    const h = t.hunks[t.curHunk]; if (!h) return;
    const k = t.disp.indexOf(h.first);
    pl.scrollTop = Math.max(0, yOf(t, k) - pl.clientHeight / 3);
    draw(t); info(t);
  }

  // ---------------------------------------------------------------------------------------- editing
  function snapshot(t) { t.undo.push({ l: t.L.lines.slice(), r: t.R.lines.slice(), dl: t.dirtyL, dr: t.dirtyR }); if (t.undo.length > 200) t.undo.shift(); }
  /** Other rules: the texts in the tab compared again (never read again, which would drop unsaved edits). */
  function newRules(t) { t.xml = null; return t.structure && t.isXml ? mount(t, t.el) : rediff(t); }
  function markDirty(t) { const h = t.held || {}; if (h.l) t.dirtyL = true; if (h.r) t.dirtyR = true; t.dirty = t.dirtyL || t.dirtyR; Twin.drawTabs(); }
  async function rediff(t, keepHunk) {
    try {
      const d = await api("rediff", { a: t.L.lines, b: t.R.lines, rules: S.rules, name: t.left || t.right }, { quiet: true });
      t.xml = null; t.xtab = null;                     // the structure list and table are made again from the texts
      const keep = t.curHunk;
      setDiff(t, d);
      if (keepHunk) t.curHunk = Math.min(keep, t.hunks.length - 1);
      const scroll = t.el && $("#pa-l", t.el) ? $("#pa-l", t.el).scrollTop : 0;
      t.scroll = scroll;
      if (Twin.isShown(t)) mount(t, t.el);
    } catch (e) { fail(e); }
  }
  function hunkRange(t, h, s) {
    let lo = null, hi = null;
    for (let i = h.first; i <= h.last; i++) { const v = t.rows[i][s]; if (v != null) { if (lo == null) lo = v; hi = v; } }
    if (lo != null) return [lo, hi - lo + 1];
    for (let i = h.first - 1; i >= 0; i--) { const v = t.rows[i][s]; if (v != null) return [v + 1, 0]; }
    return [0, 0];
  }
  /** Copy the rows first..last (aligned rows) from one side to the other: the target's lines in those rows are
      replaced by the source's; where the target has none, the source's lines are inserted at that place. */
  function readOnly(t, s) {
    const side = s === "l" ? t.L : t.R;
    if (side && side.readonly) { toast(`The ${s === "l" ? "left" : "right"} file is ${side.document ? `a ${side.document === "PDF" ? "PDF" : "document"} shown as its text` : "inside a zip"}: read only.`, true); return true; }
    return false;
  }
  function copyRows(t, first, last, dir) {
    const [ss, ds] = dir === "lr" ? ["l", "r"] : ["r", "l"];
    if (readOnly(t, ds)) return;
    const [sa, sn] = hunkRange(t, { first, last }, ss), [da, dn] = hunkRange(t, { first, last }, ds);
    const src = ss === "l" ? t.L.lines : t.R.lines, dst = ds === "l" ? t.L.lines : t.R.lines;
    const take = src.slice(sa, sa + sn);
    if (!sn && !dn) return toast("Nothing to copy on these lines.");
    if (sn === dn && take.every((x, i) => x === dst[da + i])) return toast("These lines are the same on both sides.");
    snapshot(t);
    dst.splice(da, dn, ...take);
    if (ds === "l") t.dirtyL = true; else t.dirtyR = true;
    markDirty(t);
    t.selA = t.selB = null;
    rediff(t, true);
  }
  function copyAny(t, dir) {
    if (t.structure && t.isXml && (t.xlay || "table") === "table") return xcopyrow(t, t.xrsel, dir);
    if (t.structure && t.isXml) return xcopy(t, t.xsel, dir);
    if (t.selA != null) return copyRows(t, Math.min(t.selA, t.selB), Math.max(t.selA, t.selB), dir);
    return copyHunk(t, dir);
  }
  function copyHunk(t, dir) {
    if (!t.hunks.length) return;
    if (t.curHunk < 0) t.curHunk = 0;
    const h = t.hunks[t.curHunk];
    const [ss, ds] = dir === "lr" ? ["l", "r"] : ["r", "l"];
    if (readOnly(t, ds)) return;
    const [sa, sn] = hunkRange(t, h, ss), [da, dn] = hunkRange(t, h, ds);
    snapshot(t);
    const src = ss === "l" ? t.L.lines : t.R.lines, dst = ds === "l" ? t.L.lines : t.R.lines;
    dst.splice(da, dn, ...src.slice(sa, sa + sn));
    if (ds === "l") t.dirtyL = true; else t.dirtyR = true;
    markDirty(t);
    rediff(t, true);
  }
  function copyAll(t, dir) {
    if (readOnly(t, dir === "lr" ? "r" : "l")) return;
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
    if (readOnly(t, hit.side)) return;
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
    const edit = (fn) => { if (readOnly(t, s)) return; snapshot(t); fn(); if (s === "l") t.dirtyL = true; else t.dirtyR = true; markDirty(t); rediff(t, true); };
    menu(e.clientX, e.clientY, [
      { label: "Edit this line", key: "double-click", disabled: idx == null, run: () => editAt(t, { target: hit.ln, currentTarget: pane }) },
      { label: "Insert a line below", disabled: idx == null && lines.length > 0, run: () => edit(() => lines.splice(idx == null ? 0 : idx + 1, 0, "")) },
      { label: "Delete this line", disabled: idx == null, run: () => edit(() => lines.splice(idx, 1)) },
      "-",
      ...(() => {
        const di = hit ? t.disp[hit.k] : null;
        const many = di != null && inSel(t, di) && t.selA !== t.selB;
        const lo = many ? Math.min(t.selA, t.selB) : di, hi = many ? Math.max(t.selA, t.selB) : di;
        const what = many ? `the ${hi - lo + 1} selected lines` : "this line";
        return [
          { label: `Copy ${what} to the right`, key: many ? "Alt+→" : "", disabled: di == null, run: () => copyRows(t, lo, hi, "lr") },
          { label: `Copy ${what} to the left`, key: many ? "Alt+←" : "", disabled: di == null, run: () => copyRows(t, lo, hi, "rl") },
        ];
      })(),
      { label: "Copy this whole difference to the right", disabled: ch < 0, run: () => { t.curHunk = ch; copyHunk(t, "lr"); } },
      { label: "Copy this whole difference to the left", disabled: ch < 0, run: () => { t.curHunk = ch; copyHunk(t, "rl"); } },
      "-",
      { label: "Copy the line text", disabled: idx == null, run: () => navigator.clipboard.writeText(lines[idx]).then(() => toast("Copied."), () => toast(lines[idx])) },
      { label: "Open in the editor at this line", key: "Ctrl+E", disabled: !(s === "l" ? t.L : t.R).exists, run: () => Twin.editFile((s === "l" ? t.L : t.R).path, idx == null ? null : idx + 1) },
    ]);
  }
  /* ---- refresh and watch (UI-11). Each open file's time and size are checked every 2 s and when the window gets the
     focus. A side changed elsewhere is read again when it holds no edit of yours (the place in the file kept); when it
     does, a bar asks: reload from disk, or keep your edit (saving it then writes over the other change). */
  const sideName = (s) => (s.path || "").split(/[\\/]/).pop();
  function staleBar(t) {
    if (!t.stale || !t.stale.length) return "";
    const what = t.stale.map((x) => `The ${x.s === "l" ? "left" : "right"} file <b>${esc(sideName(x.s === "l" ? t.L : t.R))}</b> ${x.gone ? "was deleted" : "changed"}`).join(", ");
    const mine = t.stale.some((x) => edited(t, x.s));
    return `<div class="stale-bar">${what} on disk${mine ? " while you edited it" : ". This tab shows it as it was read"}. <button id="st-reload" class="primary">Reload from disk</button> <button id="st-keep">${mine ? "Keep my edit" : "Keep this one"}</button></div>`;
  }
  /* ---- Keep live (UI-25). Off = like an editor: a side changed on disk is not read again. The text in the tab is held
     (t.held[s] = the lines as they were read) and counts as unsaved, so Save can write it and closing asks. */
  const sideOf = (t, s) => (s === "l" ? t.L : t.R);
  const isDirty = (t, s) => (s === "l" ? t.dirtyL : t.dirtyR);
  const setSide = (t, s, v) => { if (s === "l") t.dirtyL = v; else t.dirtyR = v; };
  /** Did the user change this side (not only: held while the file changed on disk)? */
  function edited(t, s) {
    if (!isDirty(t, s)) return false;
    const h = t.held && t.held[s]; if (!h) return true;
    const now = sideOf(t, s).lines;
    return h.length !== now.length || h.some((x, i) => x !== now[i]);
  }
  const canSave = (side) => !side.binary && !side.readonly && Array.isArray(side.lines);
  const isHeld = (t) => !!((t.stale && t.stale.length) || (t.held && (t.held.l || t.held.r)) || (t.ack && (t.ack.l || t.ack.r)));
  function hold(t, x) {
    const side = sideOf(t, x.s);
    if (!canSave(side) || isDirty(t, x.s)) return;
    t.held[x.s] = side.lines.slice(); setSide(t, x.s, true);
  }
  async function setLive(on) {
    Twin.live(on);
    if (on) {
      for (const t of Twin.allTabs().filter((x) => x.kind === "file" && x.loaded && isHeld(x))) {
        const back = ["l", "r"].filter((s) => !edited(t, s)), mine = back.length < 2;
        if (!mine) { await refresh(t, { force: true }); continue; }
        t.held = {}; for (const s of back) setSide(t, s, false);
        if (back.length) await reread(t, back);
      }
      watch();
    }
    const t = Twin.activeTab(), b = t && t.el && $("#fd-live", t.el); if (b) b.checked = on;
    toast(on ? "Keep live is on: files changed on disk are read again by themselves." : "Keep live is off: both sides stay as they are; Save writes them, F5 reads them again.");
  }
  /** Only these sides read again from disk; the other one keeps its unsaved edit. */
  async function reread(t, sides) {
    const r = await api("filediff", { left: t.left, right: t.right, rules: S.rules }, { quiet: true });
    for (const s of sides) {
      if (s === "l") t.L = r.left; else t.R = r.right;
      if (t.ack) delete t.ack[s];
      if (t.held) delete t.held[s];
    }
    t.stale = (t.stale || []).filter((x) => !sides.includes(x.s)); if (!t.stale.length) t.stale = null;
    t.undo = [];                                       // its steps hold the old text of the side just read
    markDirty(t); await rediff(t, true);
  }
  function known(side) { return side && side.path ? { exists: !!side.exists, mtime: side.exists ? side.mtime : null, size: side.exists ? side.size : null } : null; }
  async function refresh(t, opts = {}) {
    if (t.loaded && (edited(t, "l") || edited(t, "r")) && !opts.force) {
      if (opts.skipDirty) return false;
      if (!(await Twin.confirmBox("Reload from disk?", "<p>Your changes in this tab are dropped.</p>", "Reload", "warn"))) return false;
    }
    const p = t.el && $("#pa-l", t.el); if (p && Twin.isShown(t)) t.scroll = p.scrollTop;
    const keep = { structure: t.structure, onlyChanges: t.onlyChanges };
    t.loaded = false; t.dirty = false; t.stale = null; Object.assign(t, keep);
    if (Twin.isShown(t)) await mount(t, t.el); else Twin.drawTabs();
    return true;
  }
  let watching = false;
  async function watch() {
    if (watching) return;
    const tabs = Twin.allTabs().filter((t) => t.kind === "file" && t.loaded && !t.binaryBig);
    const paths = [...new Set(tabs.flatMap((t) => [t.L.path, t.R.path]).filter(Boolean))];
    if (!paths.length) return;
    watching = true;
    let st;
    try { st = await api("stat", { paths }, { quiet: true }); } catch (e) { watching = false; return; }
    watching = false;
    for (const t of tabs) {
      if (!t.loaded) continue;
      const changed = [];
      for (const s of ["l", "r"]) {
        const side = s === "l" ? t.L : t.R, now = st[side.path], was = known(side);
        if (!now || !was) continue;
        const ack = t.ack && t.ack[s];
        if (ack && ack.mtime === now.mtime && ack.size === now.size && ack.exists === now.exists) continue;
        if (now.exists !== was.exists || (now.exists && (now.mtime !== was.mtime || now.size !== was.size))) changed.push({ s, gone: !now.exists, now });
      }
      if (!changed.length) continue;
      if (Twin.isShown(t) && t.el && $("input.ed", t.el)) continue;             // a line is being typed: looked at again in 2 s
      const said = (list) => list.map((x) => (x.s === "l" ? "The left " : "The right ") + sideName(sideOf(t, x.s))).join(" and ");
      const again = t.stale && t.stale.length === changed.length;               // the same sides changed once more
      if (!Twin.live()) {
        if (again) { t.stale = changed; continue; }
        changed.forEach((x) => hold(t, x)); t.stale = changed; markDirty(t);
        toast(said(changed) + " changed on disk - this tab keeps what it shows.");
        if (Twin.isShown(t)) { const p = $("#pa-l", t.el); if (p) t.scroll = p.scrollTop; mount(t, t.el); }
        continue;
      }
      const mine = changed.filter((x) => isDirty(t, x.s));
      if (!mine.length && (t.dirtyL || t.dirtyR)) {                              // the other side holds an unsaved edit: kept
        await reread(t, changed.map((x) => x.s));
        toast(said(changed) + " changed on disk - read again; your edit on the other side is kept.");
      } else if (!mine.length) {
        const names = changed.map((x) => (x.s === "l" ? "The left " : "The right ") + sideName(x.s === "l" ? t.L : t.R)).join(" and ");
        await refresh(t, { force: true });
        toast(names + " changed on disk - " + (Twin.isShown(t) ? "read again." : "the tab is read again when you open it."));
      } else if (t.stale && t.stale.length === mine.length) {
        t.stale = mine;
      } else {
        t.stale = mine; toast(mine.map((x) => (x.s === "l" ? "The left " : "The right ") + sideName(x.s === "l" ? t.L : t.R)).join(" and ") + " changed on disk while you edited it.", true);
        if (Twin.isShown(t)) mount(t, t.el);
      }
    }
  }
  function keepMine(t) {
    t.ack = t.ack || {};
    for (const x of t.stale || []) { t.ack[x.s] = x.now; const side = x.s === "l" ? t.L : t.R; side.exists = x.now.exists; if (x.now.exists) side.mtime = x.now.mtime; }
    t.stale = null; mount(t, t.el);
  }
  async function refreshAll() {
    let kept = 0;
    for (const t of Twin.allTabs().filter((x) => x.kind === "file")) if (!(await refresh(t, { skipDirty: true }))) kept++;
    if (Twin.P.left && Twin.P.right) await Twin.compare();
    toast("Everything read again" + (kept ? ` - ${kept} tab(s) with unsaved edits kept as they are.` : "."));
  }
  setInterval(watch, 2000);
  window.addEventListener("focus", () => setTimeout(watch, 50));

  async function save(t, s) {
    const side = s === "l" ? t.L : t.R;
    const other = (t.stale || []).find((x) => x.s === s);
    if (other) {
      if (!(await Twin.confirmBox("Write over the file on disk?", `<p><b>${esc(sideName(side))}</b> ${other.now.exists ? "changed" : "was deleted"} on disk after this tab read it. Saving puts the text of this tab there${other.now.exists ? "; the version on disk now is kept in History" : ""}.</p>`, "Save over it", "warn"))) return;
      side.exists = other.now.exists; side.mtime = other.now.mtime;
    }
    try {
      const r = await api("save", { path: side.path, lines: side.lines, eol: side.eol_name || "LF", encoding: side.encoding || "utf-8",
        final_newline: side.final_newline !== false, expect_mtime: side.exists ? side.mtime : null }, { label: "Saving…" });
      side.mtime = r.mtime; side.exists = true; if (r.bytes != null) side.size = r.bytes;
      if (t.ack) delete t.ack[s];
      if (t.held) delete t.held[s];
      if (t.stale) { t.stale = t.stale.filter((x) => x.s !== s); if (!t.stale.length) t.stale = null; }
      setSide(t, s, false); t.tasked = null;
      markDirty(t);
      toast(`Saved ${side.path.split(/[\\/]/).pop()} - the old file is in History.`);
      Twin.emit("changed");
      if (Twin.isShown(t)) mount(t, t.el);
    } catch (e) { fail(e); }
  }
  /** Save each side with changes; true when nothing is left unsaved. */
  async function saveAll(t) {
    if (t.dirtyL) await save(t, "l");
    if (t.dirtyR) await save(t, "r");
    return !t.dirty;
  }

  function keyDown(t, e) {
    if (!t.loaded) return;
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && e.key.toLowerCase() === "s") {
      e.preventDefault();
      if (!t.dirtyL && !t.dirtyR) toast("Nothing to save."); else saveAll(t);
      return;
    }
    const tblOn = t.isTable && t.tableMode, txt = !tblOn && !t.binary && !(t.structure && t.isXml);
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "f") {
      e.preventDefault();
      if (tblOn) return TableView.find(t);
      if (txt) return findOpen(t);
      return toast(t.binary ? "Binary files: use Next / Prev to go from difference to difference." : "Switch to Text to search the lines (the XML table has its own filter box).");
    }
    if (e.key === "F3" && txt) { e.preventDefault(); return findGo(t, e.shiftKey ? -1 : 1); }
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "g") {
      e.preventDefault();
      if (t.binary && t.isImage && t.imageMode) return;
      if (t.binary && !tblOn) return HexView.gotoDialog(t);
      if (txt) return gotoDialog(t);
      return;
    }
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "e") { e.preventDefault(); return editHere(t, null); }
    if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)) return;
    if (ctrl && !e.shiftKey && e.key.toLowerCase() === "z" && t.undo.length) { e.preventDefault(); return undoEdit(t); }
    if (e.altKey && (e.key === "z" || e.key === "Z") && !(t.structure && t.isXml) && !t.binary) { e.preventDefault(); return setWrap(t, !t.wrap); }
    if ((e.altKey && e.key === "ArrowDown") || (e.key === "F8" && !e.shiftKey)) { e.preventDefault(); return go(t, 1); }
    if ((e.altKey && e.key === "ArrowUp") || (e.key === "F8" && e.shiftKey)) { e.preventDefault(); return go(t, -1); }
    if (tblOn) return TableView.key(t, e);
    if (t.binary && t.isImage && t.imageMode) return;
    if (t.binary) return HexView.key(t, e);
    const copyKey = e.altKey || (ctrl && e.shiftKey);                // Alt+→ or Ctrl+Shift+→ as in the folder view
    if (copyKey && e.key === "ArrowRight") { e.preventDefault(); return copyAny(t, "lr"); }
    if (copyKey && e.key === "ArrowLeft") { e.preventDefault(); return copyAny(t, "rl"); }
    if (t.structure && t.isXml && (t.xlay || "table") === "table") {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); return xtMove(t, e.key === "ArrowDown" ? 1 : -1, false); }
      const list = $("#xt-list", t.el), page = list ? Math.max(1, Math.floor(list.clientHeight / XRH) - 1) : 20;
      const by = { PageDown: page, PageUp: -page, Home: -1e9, End: 1e9 }[e.key];
      if (by != null && !e.altKey) { e.preventDefault(); return xtMove(t, by, false); }
      if ((e.key === "ArrowRight" || e.key === "ArrowLeft") && t.xrsel != null && t.xtab.rows[t.xrsel].kids) {
        e.preventDefault(); if (e.key === "ArrowRight") t.xfold.delete(t.xrsel); else t.xfold.add(t.xrsel);
        const list = $("#xt-list", t.el); t.xtop = list ? list.scrollTop : 0; return structure(t, t.el);
      }
      if (e.key === "Enter" && t.xrsel != null) { e.preventDefault(); return xtShowText(t, t.xrsel); }
      return;
    }
    if (t.structure && t.isXml) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); return xmove(t, e.key === "ArrowDown" ? 1 : -1); }
      if (e.key === "Enter" && t.xsel != null) { e.preventDefault(); return xshow(t, t.xsel); }
      return;
    }
    const pane = $("#pa-l", t.el);
    if (pane && !e.altKey && !e.shiftKey) {                          // scroll keys work wherever the focus is
      const page = pane.clientHeight - LH;
      const by = { PageDown: page, PageUp: -page, Home: -1e9, End: 1e9 }[e.key];
      if (by != null) { e.preventDefault(); pane.scrollTop += by; return; }
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && t.selA == null) { e.preventDefault(); pane.scrollTop += e.key === "ArrowDown" ? LH : -LH; return; }
    }
    if ((e.key === "ArrowDown" || e.key === "ArrowUp") && t.selA != null) {
      e.preventDefault();
      const d = e.key === "ArrowDown" ? 1 : -1;
      let k = t.disp.indexOf(t.selB) + d;
      while (k >= 0 && k < t.disp.length && t.disp[k] < 0) k += d;
      if (k < 0 || k >= t.disp.length) return;
      if (e.shiftKey) t.selB = t.disp[k]; else { t.selA = t.selB = t.disp[k]; }
      const pl = $("#pa-l", t.el);
      if (pl && (yOf(t, k) < pl.scrollTop || yOf(t, k + 1) > pl.scrollTop + pl.clientHeight)) pl.scrollTop = Math.max(0, yOf(t, k) - pl.clientHeight / 2);
      return draw(t);
    }
    if (e.key === "Escape" && t.findOn) { e.preventDefault(); return findClose(t); }
    if (e.key === "Escape" && t.selA != null) { t.selA = t.selB = null; return draw(t); }
  }

  // ------------------------------------------------------------------ find, go to line, editor, patch (DIF-13)
  /** Make a row visible even when Only changes hides it. */
  function showRow(t, di) {
    if (t.kOf[di] >= 0) return;
    t.onlyChanges = false; buildDisp(t); size(t);
    const b = t.el && $("#fd-only", t.el); if (b) b.classList.remove("on");
  }
  function findBarHtml(t) {
    return `<div class="fd-findbar" id="fd-fb">
      <input id="fd-fq" spellcheck="false" placeholder="Find in both files - Enter next, Shift+Enter previous" value="${esc(t.fq || "")}">
      <label class="chk" title="Match upper / lower case"><input type="checkbox" id="fd-fcase" ${t.fcase ? "checked" : ""}> <span>Aa</span></label>
      <label class="chk" title="Whole words only"><input type="checkbox" id="fd-fword" ${t.fword ? "checked" : ""}> <span>Word</span></label>
      <button id="fd-fp" title="Previous match (Shift+F3)">▲</button><button id="fd-fn" title="Next match (F3)">▼</button>
      <span id="fd-fc" class="muted"></span>
      <div class="grow"></div>
      <button id="fd-goto" class="ghost" title="Go to a line (Ctrl+G)">Go to line…</button>
      <button class="ghost icon" id="fd-fx" title="Close (Esc)">✕</button></div>`;
  }
  function findOpen(t) {
    if (!t.findOn) {
      t.findOn = true;
      const tb = $(".toolbar", t.el); if (!tb) return;
      tb.insertAdjacentHTML("afterend", findBarHtml(t));
      findWire(t, t.el);
    }
    const q = $("#fd-fq", t.el);
    const sel = String(window.getSelection ? window.getSelection() : "").trim();
    if (sel && sel.length < 200 && !sel.includes("\n")) { q.value = sel; findRun(t, true); }
    q.focus(); q.select();
  }
  function findClose(t) {
    t.findOn = false; t.fq = ""; t.fhits = null;
    const b = $("#fd-fb", t.el); if (b) b.parentNode.removeChild(b);
    if (window.CSS && CSS.highlights) { CSS.highlights.delete("tw-find"); CSS.highlights.delete("tw-find-cur"); }
    const pl = $("#pa-l", t.el); if (pl) pl.focus();
  }
  function findWire(t, el) {
    const q = $("#fd-fq", el); let timer = null;
    q.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => findRun(t, true), 140); });
    q.addEventListener("keydown", (e) => {
      if (e.key === "Enter") { e.preventDefault(); e.stopPropagation(); if (t.fq !== q.value) findRun(t, false); findGo(t, e.shiftKey ? -1 : 1); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); findClose(t); }
      else if (e.key === "F3") { e.preventDefault(); e.stopPropagation(); findGo(t, e.shiftKey ? -1 : 1); }
    });
    $("#fd-fcase", el).onchange = (e) => { t.fcase = e.target.checked; findRun(t, true); };
    $("#fd-fword", el).onchange = (e) => { t.fword = e.target.checked; findRun(t, true); };
    $("#fd-fn", el).onclick = () => findGo(t, 1);
    $("#fd-fp", el).onclick = () => findGo(t, -1);
    $("#fd-fx", el).onclick = () => findClose(t);
    $("#fd-goto", el).onclick = () => gotoDialog(t);
    if (t.fq) findCount(t);
  }
  function findRx(t) {
    const q = t.fq; if (!q) return null;
    const e = q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp(t.fword ? `(?<![\\w])${e}(?![\\w])` : e, t.fcase ? "g" : "gi");
  }
  /** Every line that holds the text, on either side, in row order: [row, side]. */
  function findRun(t, jump) {
    const q = $("#fd-fq", t.el);
    t.fq = q ? q.value : t.fq;
    t.fhits = []; t.fi = -1;
    const rx = findRx(t);
    if (rx) {
      t.rows.forEach((r, i) => {
        if (r.l != null) { rx.lastIndex = 0; if (rx.test(t.L.lines[r.l])) t.fhits.push([i, "l"]); }
        if (r.r != null) { rx.lastIndex = 0; if (rx.test(t.R.lines[r.r])) t.fhits.push([i, "r"]); }
      });
    }
    findCount(t);
    if (jump && t.fhits.length) findGo(t, 1, true); else draw(t);
  }
  function findCount(t) {
    const c = $("#fd-fc", t.el), q = $("#fd-fq", t.el); if (!c) return;
    const n = t.fhits ? t.fhits.length : 0;
    c.textContent = !t.fq ? "" : n ? `${t.fi >= 0 ? t.fi + 1 : "–"} of ${n} line(s)` : "not found";
    if (q) q.classList.toggle("bad", !!t.fq && !n);
  }
  function findGo(t, d, fromView) {
    if (!t.fhits) { if (t.findOn) findRun(t, false); else return findOpen(t); }
    const H = t.fhits; if (!H || !H.length) { findCount(t); return t.fq ? toast(`“${t.fq}” is not in either file.`) : findOpen(t); }
    const pl = $("#pa-l", t.el);
    let i;
    if (fromView || t.fi < 0) {
      const top = pl ? t.disp[Math.max(0, kAt(t, pl.scrollTop))] : 0;
      const from = top < 0 ? 0 : top;
      i = d > 0 ? H.findIndex((h) => h[0] >= from) : (() => { for (let j = H.length - 1; j >= 0; j--) if (H[j][0] < from) return j; return -1; })();
      if (i < 0) i = d > 0 ? 0 : H.length - 1;
    } else {
      i = t.fi + d;
      if (i >= H.length) { i = 0; toast("Back at the first match."); }
      if (i < 0) { i = H.length - 1; toast("At the last match."); }
    }
    t.fi = i;
    const [di] = H[i];
    showRow(t, di);
    const k = t.kOf[di];
    if (pl && (yOf(t, k) < pl.scrollTop || yOf(t, k + 1) > pl.scrollTop + pl.clientHeight)) pl.scrollTop = Math.max(0, yOf(t, k) - pl.clientHeight / 3);
    const h = t.hunkOf[di]; if (h >= 0) t.curHunk = h;
    findCount(t); draw(t); info(t);
  }
  /** The matches on screen marked with the CSS highlight API (the text is not touched). */
  function paintFind(t) {
    if (!(window.CSS && CSS.highlights && window.Highlight)) return;
    const rx = t.findOn ? findRx(t) : null;
    if (!rx) { CSS.highlights.delete("tw-find"); CSS.highlights.delete("tw-find-cur"); return; }
    const all = [], cur = [];
    const hit = t.fhits && t.fi >= 0 ? t.fhits[t.fi] : null;
    ["l", "r"].forEach((s) => {
      const pane = $("#pa-" + s, t.el); if (!pane) return;
      $$(".ln[data-k] .tx", pane).forEach((tx) => {
        const di = t.disp[+tx.parentNode.dataset.k];
        const nodes = [], w = document.createTreeWalker(tx, NodeFilter.SHOW_TEXT);
        let text = "";
        for (let n = w.nextNode(); n; n = w.nextNode()) { nodes.push([n, text.length]); text += n.nodeValue; }
        if (!text) return;
        rx.lastIndex = 0;
        let m, first = true;
        const at = (pos) => { let j = nodes.length - 1; while (j > 0 && nodes[j][1] > pos) j--; return [nodes[j][0], pos - nodes[j][1]]; };
        while ((m = rx.exec(text)) && m[0].length) {
          const r = new Range(), a = at(m.index), b = at(m.index + m[0].length - 1);
          r.setStart(a[0], a[1]); r.setEnd(b[0], b[1] + 1);
          (hit && first && hit[0] === di && hit[1] === s ? cur : all).push(r);
          first = false;
        }
      });
    });
    CSS.highlights.set("tw-find", new Highlight(...all));
    CSS.highlights.set("tw-find-cur", new Highlight(...cur));
  }
  async function gotoDialog(t) {
    const pl = $("#pa-l", t.el); if (!pl) return;
    const v = await modal("Go to line", `<div class="form"><label>Line</label><input id="gl-n" type="number" min="1" style="width:120px" placeholder="1 - ${Math.max(t.L.lines.length, t.R.lines.length)}">
      <label>In</label><div class="seg"><label class="chk"><input type="radio" name="gl-s" value="l" ${t.gside !== "r" ? "checked" : ""}> <span>Left (${t.L.lines.length} lines)</span></label> <label class="chk"><input type="radio" name="gl-s" value="r" ${t.gside === "r" ? "checked" : ""}> <span>Right (${t.R.lines.length} lines)</span></label></div></div>`,
    [{ label: "Cancel", value: null }, { label: "Go", value: "go", cls: "primary" }], { collect: (d, v) => v ? { n: +$("#gl-n", d).value, s: $("input[name=gl-s]:checked", d).value } : null });
    if (!v || !v.n) return;
    t.gside = v.s;
    const lines = v.s === "l" ? t.L.lines : t.R.lines;
    if (!lines.length) return toast("That side has no lines.", true);
    const n = Math.max(1, Math.min(v.n, lines.length));
    if (n !== v.n) toast(`The ${v.s === "l" ? "left" : "right"} file has ${lines.length} lines: went to the last one.`);
    toLine(t, v.s, n - 1, true);
    pl.focus();
  }
  /** The line to open the editor at: the selected row, else the current difference, else the top of the view. */
  function editHere(t, side) {
    let di = t.selA != null ? t.selB : null;
    if (di == null && t.curHunk >= 0 && t.hunks[t.curHunk]) di = t.hunks[t.curHunk].first;
    const pl = $("#pa-l", t.el);
    if (di == null && pl && t.disp && t.disp.length) di = t.disp[kAt(t, pl.scrollTop)];
    const row = di != null && di >= 0 && t.rows ? t.rows[di] : null;
    const s = side || (row && row.l == null ? "r" : (t.L.exists ? "l" : "r"));
    const f = s === "l" ? t.L : t.R;
    if (!f.exists) return toast("That file is not there.", true);
    const idx = row ? row[s] : null;
    Twin.editFile(f.path, idx == null ? null : idx + 1);
  }
  async function savePatch(t) {
    const nm = (p) => String(p || "").split(/[\\/]/).pop();
    try {
      if (t.dirty) toast("The patch is made from the files on disk; your unsaved edits are not in it.");
      const r = await api("patch", { kind: "file", left: t.L.path, right: t.R.path, lname: nm(t.L.path), rname: nm(t.R.path) }, { label: "Writing the patch…" });
      if (!r.text) return toast("The files are identical - nothing to put in a patch.");
      Twin.download(`${nm(t.L.path) || nm(t.R.path)}.patch`, r.text, "text/x-diff");
      toast("Patch saved to your downloads.");
    } catch (e) { fail(e); }
  }

  Twin.on("theme", () => { const t = Twin.activeTab(); if (t && t.kind === "file") ruler(t); });
  Twin.VIEWS.file = { mount, unmount, key: keyDown };
  return { refresh, refreshAll, watch, newRules, saveAll, setLive, isHeld, goto, savePatch, fmtSize: (n) => fmtSize(n), atEnd };
})();
