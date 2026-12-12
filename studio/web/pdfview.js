/* Twinspect - two PDFs compared (PDF-01). pdf.js (studio/web/vendor/pdfjs, Apache-2.0, stored with the page: nothing
   is loaded from the internet) reads each PDF in the browser. Text: every page's text as lines ("--- Page N ---"
   first), compared by the same line diff as any text file, read only. Pages: each page drawn on both sides, pixel
   compared, the pages that differ marked. A PDF pdf.js cannot read (damaged, password) stays a byte compare. */
"use strict";
const PdfView = (() => {
  const { $, $$, esc, api, toast } = Twin;
  const MAX_PAGES = 60;
  let lib = null;

  async function pdfjs() {
    if (!lib) {
      lib = await import("./vendor/pdfjs/pdf.min.mjs");
      lib.GlobalWorkerOptions.workerSrc = "vendor/pdfjs/pdf.worker.min.mjs";
    }
    return lib;
  }
  const bytesOf = (url) => { const b = atob(url.split(",", 2)[1]); const a = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) a[i] = b.charCodeAt(i); return a; };

  /** The text of a page as lines: a new line where pdf.js marks an end of line or the baseline moves. */
  function pageLines(items) {
    const out = []; let cur = "", y = null;
    for (const it of items) {
      if (it.str === undefined) continue;
      const iy = it.transform ? Math.round(it.transform[5]) : y;
      if (y !== null && iy !== null && Math.abs(iy - y) > 2 && cur.trim()) { out.push(cur.trimEnd()); cur = ""; }
      cur += it.str; y = iy;
      if (it.hasEOL) { if (cur.trim()) out.push(cur.trimEnd()); cur = ""; }
    }
    if (cur.trim()) out.push(cur.trimEnd());
    return out.map((l) => l.replace(/\s+/g, " "));
  }

  async function open(side) {
    if (!side.url) return null;
    const L = await pdfjs();
    return L.getDocument({ data: bytesOf(side.url), isEvalSupported: false }).promise;
  }

  async function textOf(doc) {
    if (!doc) return [];
    const lines = [];
    for (let p = 1; p <= doc.numPages; p++) {
      const pg = await doc.getPage(p);
      lines.push(`--- Page ${p} ---`, ...pageLines((await pg.getTextContent()).items));
    }
    return lines;
  }

  /** Called by the file view when both files are PDFs: turns the tab into a read-only text compare.
      Returns the line diff, or null when a PDF cannot be read (the tab stays a byte compare). */
  async function asText(t, rules) {
    try {
      const d = await api("image", { left: t.L.exists ? t.L.path : "", right: t.R.exists ? t.R.path : "" }, { label: "Reading the PDFs…" });
      if ((d.left && d.left.too_big) || (d.right && d.right.too_big)) return null;
      const [a, b] = await Promise.all([open(d.left), open(d.right)]);
      const [la, lb] = await Promise.all([textOf(a), textOf(b)]);
      t.pdf = { a, b, pages: [a ? a.numPages : 0, b ? b.numPages : 0] };
      for (const [s, lines] of [["L", la], ["R", lb]]) {
        t[s] = Object.assign({}, t[s], { lines, binary: false, document: "PDF", readonly: true, eol_name: "LF", encoding: "" });
      }
      t.binary = null;
      return await api("rediff", { a: la, b: lb, rules, name: t.left || t.right }, { quiet: true });
    } catch (e) {
      toast(`This PDF cannot be read as text (${e.message || e}): compared as bytes.`, true);
      return null;
    }
  }

  async function render(doc, n, scale) {
    const c = document.createElement("canvas");
    if (!doc || n > doc.numPages) return null;
    const pg = await doc.getPage(n), vp = pg.getViewport({ scale });
    c.width = Math.ceil(vp.width); c.height = Math.ceil(vp.height);
    await pg.render({ canvasContext: c.getContext("2d"), viewport: vp, canvas: c }).promise;
    return c;
  }

  /** Pages: both PDFs drawn page by page, each pair pixel compared (ImageView.compare). */
  async function pages(t, el) {
    const box = $("#pv", el), { a, b } = t.pdf, n = Math.min(MAX_PAGES, Math.max(t.pdf.pages[0], t.pdf.pages[1]));
    box.innerHTML = `<div class="iv-bar"><span class="muted" id="pv-info">Drawing ${n} page(s)…</span></div><div class="iv-stage" id="pv-list"></div>`;
    const list = $("#pv-list", box); let differ = 0;
    for (let p = 1; p <= n; p++) {
      const [ca, cb] = await Promise.all([render(a, p, 1.2), render(b, p, 1.2)]);
      if (!document.body.contains(list)) return;                  // the tab moved on
      let note = "only " + (ca ? "left" : "right"), bad = true;
      if (ca && cb) { const c = ImageView.compare(ca, cb, 8); bad = c.n > 0; note = bad ? `${c.n.toLocaleString()} pixel(s) differ` : "same"; }
      if (bad) differ++;
      const row = document.createElement("div");
      row.className = "pv-page" + (bad ? " bad" : "");
      row.innerHTML = `<div class="pv-head">Page ${p} · <b>${esc(note)}</b></div><div class="iv-side"><div class="iv-cell l"></div><div class="iv-cell r"></div></div>`;
      if (ca) $(".l", row).appendChild(ca); if (cb) $(".r", row).appendChild(cb);
      list.appendChild(row);
    }
    const more = Math.max(t.pdf.pages[0], t.pdf.pages[1]) > n ? ` (the first ${n} drawn)` : "";
    $("#pv-info", box).innerHTML = `${t.pdf.pages[0]} / ${t.pdf.pages[1]} page(s)${more} · ${differ ? `<b style="color:var(--diff)">${differ} page(s) look different</b>` : "<b>every page looks the same</b>"}`;
  }

  return { asText, pages, pageLines };
})();
