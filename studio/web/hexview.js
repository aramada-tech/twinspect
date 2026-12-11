/* Twinspect - binary files side by side as bytes (DIF-15): offset | left bytes | left text | right bytes | right
   text, 16 bytes a row, differing bytes marked. Bytes are read from the server in 4 KB pieces as the view needs
   them; Next / Prev ask the server where the next difference is, so files of any size stay quick. */
"use strict";
const HexView = (() => {
  const { $, $$, esc, api, toast, fail, status, modal } = Twin;
  const RH = 20, W = 16, CH = 4096, MAXH = 12e6;

  const hex2 = (n) => n.toString(16).padStart(2, "0").toUpperCase();
  const offs = (n) => n.toString(16).padStart(8, "0").toUpperCase();
  const asc = (b) => (b >= 32 && b < 127 ? String.fromCharCode(b) : "·");
  const bytesOf = (h) => { const a = new Uint8Array(h.length / 2); for (let i = 0; i < a.length; i++) a[i] = parseInt(h.substr(i * 2, 2), 16); return a; };

  async function mount(t, el) {
    const box = $("#hx", el);
    t.hx = t.hx || { chunks: new Map(), loading: new Set(), sel: null, top: 0 };
    const size = Math.max(t.L.size || 0, t.R.size || 0);
    t.hx.rows = Math.max(1, Math.ceil(size / W));
    box.innerHTML = `<div class="hx-head"><span>Offset</span><span class="l">${esc(name(t.L.path))}</span><span></span><span class="m"></span><span class="r">${esc(name(t.R.path))}</span><span></span></div>
      <div class="hx-list" id="hx-list" tabindex="0"><div class="hx-sp"></div></div>`;
    const list = $("#hx-list", box);
    $(".hx-sp", list).style.height = Math.min(MAXH, t.hx.rows * RH) + "px";
    list.addEventListener("scroll", () => draw(t));
    new ResizeObserver(() => draw(t)).observe(list);
    list.addEventListener("click", (e) => {
      const r = e.target.closest(".hx-row"); if (!r) return;
      t.hx.sel = null; t.hx.cur = +r.dataset.o; draw(t);
    });
    if (t.hx.top) scrollToRow(t, t.hx.top); else draw(t);
    list.focus();
    try {
      const s = await api("hexsummary", { left: t.L.path, right: t.R.path }, { quiet: true });
      t.hx.sum = s;
      info(t);
      if (s.first != null && t.hx.sel == null && !t.hx.top) go(t, 1);
    } catch (e) { fail(e); }
  }
  const name = (p) => String(p || "").split(/[\\/]/).pop();
  function info(t) {
    const s = t.hx.sum;
    const fmt = (n) => (typeof FileDiff !== "undefined" ? FileDiff.fmtSize(n) : n + " B");
    if (!s) return status("Binary files - reading…", "");
    status(s.differing_bytes ? `<b>${s.differing_bytes.toLocaleString()}</b> byte(s) differ${s.complete ? "" : " (in the first 256 MB)"} · first at 0x${offs(s.first)}` : "<b>The bytes are identical</b>",
      `${fmt(s.lsize)} / ${fmt(s.rsize)}${s.lsize !== s.rsize ? ` · sizes differ by ${Math.abs(s.lsize - s.rsize).toLocaleString()} byte(s)` : ""}`);
    const p = $("#fd-pos", t.el);
    if (p) p.textContent = t.hx.sel ? `0x${offs(t.hx.sel.at)}` : s.differing_bytes ? "" : "no differences";
    ["#fd-prev", "#fd-next"].forEach((q) => { const b = $(q, t.el); if (b) b.disabled = !s.differing_bytes; });
  }
  /** Rows on screen; with a huge file the scroll bar is scaled (one pixel = several rows). */
  function rowAtTop(t, list) {
    const H = t.hx.rows * RH;
    if (H <= MAXH) return Math.floor(list.scrollTop / RH);
    const vis = Math.floor(list.clientHeight / RH);
    const f = list.scrollTop / Math.max(1, MAXH - list.clientHeight);
    return Math.round(f * Math.max(0, t.hx.rows - vis));
  }
  function scrollToRow(t, row) {
    const list = $("#hx-list", t.el); if (!list) return;
    const vis = Math.floor(list.clientHeight / RH);
    row = Math.max(0, Math.min(row, t.hx.rows - 1));
    if (t.hx.rows * RH <= MAXH) list.scrollTop = Math.max(0, row * RH - list.clientHeight / 3);
    else list.scrollTop = (Math.max(0, row - Math.floor(vis / 3)) / Math.max(1, t.hx.rows - vis)) * (MAXH - list.clientHeight);
    draw(t);
  }
  function need(t, off) {
    const c = Math.floor(off / CH);
    if (t.hx.chunks.has(c) || t.hx.loading.has(c)) return;
    t.hx.loading.add(c);
    api("hex", { left: t.L.path, right: t.R.path, offset: c * CH, length: CH }, { quiet: true }).then((r) => {
      t.hx.chunks.set(c, { l: bytesOf(r.l), r: bytesOf(r.r) });
      t.hx.loading.delete(c);
      if (t.hx.chunks.size > 400) t.hx.chunks.delete(t.hx.chunks.keys().next().value);
      draw(t);
    }).catch((e) => { t.hx.loading.delete(c); fail(e); });
  }
  function draw(t) {
    const list = t.el && $("#hx-list", t.el); if (!list) return;
    const sp = $(".hx-sp", list);
    const top = rowAtTop(t, list), n = Math.ceil(list.clientHeight / RH) + 2;
    t.hx.top = top;
    const base = t.hx.rows * RH <= MAXH ? 0 : list.scrollTop - top * RH;   // scaled: rows placed from the view's top
    const ls = t.L.size || 0, rs = t.R.size || 0, sel = t.hx.sel;
    let html = "";
    for (let k = top; k < Math.min(t.hx.rows, top + n); k++) {
      const o = k * W, ch = t.hx.chunks.get(Math.floor(o / CH));
      if (!ch) { need(t, o); html += `<div class="hx-row" data-o="${o}" style="top:${base + k * RH}px"><span class="o">${offs(o)}</span><span class="muted">…</span></div>`; continue; }
      const i0 = o % CH;
      let lh = "", la = "", rh = "", ra = "", any = false;
      for (let j = 0; j < W; j++) {
        const at = o + j, hasL = at < ls, hasR = at < rs;
        const a = hasL ? ch.l[i0 + j] : null, b = hasR ? ch.r[i0 + j] : null;
        const d = hasL !== hasR || a !== b;
        if (d && (hasL || hasR)) any = true;
        const cur = sel && at >= sel.at && at < sel.end ? " cur" : "";
        const cls = (d ? "d" : "") + cur;
        const gap = j === 8 ? " g" : "";
        lh += hasL ? `<i class="${cls}${gap}">${hex2(a)}</i>` : `<i class="e${gap}">  </i>`;
        rh += hasR ? `<i class="${cls}${gap}">${hex2(b)}</i>` : `<i class="e${gap}">  </i>`;
        la += hasL ? `<i class="${cls}">${esc(asc(a))}</i>` : "<i> </i>";
        ra += hasR ? `<i class="${cls}">${esc(asc(b))}</i>` : "<i> </i>";
      }
      html += `<div class="hx-row${any ? " diff" : ""}${t.hx.cur === o ? " sel" : ""}" data-o="${o}" style="top:${base + k * RH}px"><span class="o">${offs(o)}</span><span class="h">${lh}</span><span class="a">${la}</span><span class="m">${any ? "≠" : ""}</span><span class="h">${rh}</span><span class="a">${ra}</span></div>`;
    }
    sp.innerHTML = html;
  }
  async function go(t, d) {
    if (!t.hx) return;
    const from = t.hx.sel ? (d > 0 ? t.hx.sel.end : t.hx.sel.at) : (d > 0 ? t.hx.top * W : (t.hx.top + 1) * W);
    try {
      const r = await api("hexnext", { left: t.L.path, right: t.R.path, offset: from, dir: d }, { quiet: true });
      if (r.at == null) {
        if (t.hx.sum && !t.hx.sum.differing_bytes) return toast("The files are identical byte for byte.");
        return FileDiff.atEnd(t, d);
      }
      t.endHint = 0;
      t.hx.sel = { at: r.at, end: Math.max(r.end, r.at + 1) };
      t.hx.cur = Math.floor(r.at / W) * W;
      scrollToRow(t, Math.floor(r.at / W));
      info(t);
      const p = $("#fd-pos", t.el);
      if (p) p.textContent = `0x${offs(r.at)} - ${r.end - r.at} byte(s)`;
    } catch (e) { fail(e); }
  }
  async function gotoDialog(t) {
    const v = await modal("Go to offset", `<div class="form"><label>Offset</label><input id="hx-go" spellcheck="false" placeholder="0x1F40 or 8000" style="font-family:var(--code)"></div>`,
      [{ label: "Cancel", value: null }, { label: "Go", value: "go", cls: "primary" }], { collect: (d, v) => (v ? $("#hx-go", d).value.trim() : null) });
    if (!v) return;
    const n = /^0x/i.test(v) || /[a-f]/i.test(v) ? parseInt(v.replace(/^0x/i, ""), 16) : parseInt(v, 10);
    if (!Number.isFinite(n) || n < 0) return toast("Not an offset: " + v, true);
    t.hx.cur = Math.floor(n / W) * W; t.hx.sel = null;
    scrollToRow(t, Math.floor(n / W));
  }
  function key(t, e) {
    const list = $("#hx-list", t.el); if (!list) return;
    const page = list.clientHeight - RH;
    const huge = t.hx.rows * RH > MAXH;
    const by = { PageDown: page, PageUp: -page, ArrowDown: RH, ArrowUp: -RH, Home: -1e12, End: 1e12 }[e.key];
    if (by != null && !e.altKey) {
      e.preventDefault();
      if (huge && Math.abs(by) < 1e9) return scrollToRow(t, t.hx.top + Math.round(by / RH) + Math.floor(list.clientHeight / RH / 3));
      list.scrollTop += by;
    }
  }
  return { mount, go, key, gotoDialog };
})();
