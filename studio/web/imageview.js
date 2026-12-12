/* Twinspect - two pictures compared (IMG-01): side by side, a slider that wipes one over the other, blink, and the
   difference (the changed pixels in red over a faded copy of the left). The browser decodes the picture (PNG, JPEG,
   GIF, BMP, WebP, ICO), so nothing is installed; the pixels are compared in the page. A tolerance (0-255 per colour
   channel) lets small colour changes count as the same; the count of changed pixels and the box around them are
   shown. Pictures of different sizes are compared over the part they share, and the sizes are named. */
"use strict";
const ImageView = (() => {
  const { $, $$, esc, api, store } = Twin;
  const MODES = [["side", "Side by side"], ["slide", "Slider"], ["blink", "Blink"], ["diff", "Difference"]];

  const loadImg = (url) => new Promise((ok, bad) => { const i = new Image(); i.onload = () => ok(i); i.onerror = () => bad(new Error("The browser cannot draw this picture.")); i.src = url; });
  const pixels = (img, w, h) => { const c = document.createElement("canvas"); c.width = w; c.height = h; const x = c.getContext("2d"); x.drawImage(img, 0, 0); return x.getImageData(0, 0, w, h); };

  /* the compare: over the shared part, a pixel differs when a channel (r, g, b, a) differs by more than tol */
  function compare(a, b, tol) {
    const w = Math.min(a.width, b.width), h = Math.min(a.height, b.height);
    const A = pixels(a, w, h).data, B = pixels(b, w, h).data;
    const out = new ImageData(w, h), O = out.data;
    let n = 0, x0 = w, y0 = h, x1 = -1, y1 = -1;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const i = (y * w + x) * 4;
      const d = Math.max(Math.abs(A[i] - B[i]), Math.abs(A[i + 1] - B[i + 1]), Math.abs(A[i + 2] - B[i + 2]), Math.abs(A[i + 3] - B[i + 3]));
      if (d > tol) {
        n++; O[i] = 230; O[i + 1] = 30; O[i + 2] = 40; O[i + 3] = 255;
        if (x < x0) x0 = x; if (y < y0) y0 = y; if (x > x1) x1 = x; if (y > y1) y1 = y;
      } else {
        const g = (A[i] * 0.3 + A[i + 1] * 0.59 + A[i + 2] * 0.11) | 0;
        O[i] = O[i + 1] = O[i + 2] = 255 - ((255 - g) * 0.35) | 0; O[i + 3] = 255;
      }
    }
    return { w, h, n, total: w * h, box: x1 >= 0 ? [x0, y0, x1, y1] : null, img: out };
  }

  async function mount(t, el) {
    const box = $("#iv", el);
    if (!t.iv || t.iv.l !== t.L.path || t.iv.r !== t.R.path || t.iv.mtL !== t.L.mtime || t.iv.mtR !== t.R.mtime) {
      t.iv = { l: t.L.path, r: t.R.path, mtL: t.L.mtime, mtR: t.R.mtime, mode: store.get("imgMode", "side"), tol: +store.get("imgTol", 0), zoom: "fit" };
      try {
        const d = await api("image", { left: t.L.path, right: t.R.path }, { quiet: true });
        t.iv.d = d;
        t.iv.a = d.left.url ? await loadImg(d.left.url) : null;
        t.iv.b = d.right.url ? await loadImg(d.right.url) : null;
      } catch (e) { box.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return; }
    }
    draw(t, box);
  }

  function info(t) {
    const { a, b, d } = t.iv;
    const dim = (i, s) => !s.exists ? "not there" : s.too_big ? "too big to draw" : i ? `${i.naturalWidth} × ${i.naturalHeight}` : "?";
    if (!a || !b) return `<b>${dim(a, d.left)}</b> left · <b>${dim(b, d.right)}</b> right`;
    const c = t.iv.c;
    const sizes = a.naturalWidth === b.naturalWidth && a.naturalHeight === b.naturalHeight
      ? `${a.naturalWidth} × ${a.naturalHeight}` : `<span style="color:var(--diff)">sizes differ: ${dim(a, d.left)} / ${dim(b, d.right)} - compared over ${c.w} × ${c.h}</span>`;
    const what = c.n ? `<b style="color:var(--diff)">${c.n.toLocaleString()} pixel(s) differ</b> (${(100 * c.n / c.total).toFixed(c.n * 1000 < c.total ? 3 : 1)}%) in x ${c.box[0]}-${c.box[2]}, y ${c.box[1]}-${c.box[3]}`
      : `<b style="color:var(--ok, #2e9d5b)">Same picture</b>${t.iv.tol ? ` (within a tolerance of ${t.iv.tol})` : ""}`;
    return `${sizes} · ${what}`;
  }

  function draw(t, box) {
    const v = t.iv, both = v.a && v.b;
    if (both) v.c = compare(v.a, v.b, v.tol);
    const modes = MODES.map(([k, l]) => `<button data-m="${k}" class="${v.mode === k ? "on" : ""}" ${!both && k !== "side" ? "disabled" : ""}>${l}</button>`).join("");
    box.innerHTML = `<div class="iv-bar"><div class="seg">${modes}</div>
        <label title="How far a colour channel (0-255) may differ and still count as the same">Tolerance <input id="iv-tol" type="number" min="0" max="255" value="${v.tol}" style="width:4.5em"></label>
        <div class="seg"><button data-z="fit" class="${v.zoom === "fit" ? "on" : ""}">Fit</button><button data-z="1" class="${v.zoom === "1" ? "on" : ""}">100%</button></div>
        <span class="muted" id="iv-info">${info(t)}</span></div>
      <div class="iv-stage ${v.zoom === "fit" ? "fit" : ""}" id="iv-stage">${stage(t)}</div>`;
    $$(".iv-bar [data-m]", box).forEach((b) => b.onclick = () => { v.mode = b.dataset.m; store.set("imgMode", v.mode); draw(t, box); });
    $$(".iv-bar [data-z]", box).forEach((b) => b.onclick = () => { v.zoom = b.dataset.z; draw(t, box); });
    $("#iv-tol", box).onchange = (e) => { v.tol = Math.max(0, Math.min(255, +e.target.value || 0)); store.set("imgTol", v.tol); draw(t, box); };
    wire(t, box);
  }

  const pic = (img, cls = "") => img ? `<img class="${cls}" src="${img.src}" alt="">` : `<div class="empty-note">-</div>`;
  function stage(t) {
    const v = t.iv;
    if (v.mode === "side" || !(v.a && v.b)) return `<div class="iv-side"><div class="iv-cell">${pic(v.a)}</div><div class="iv-cell">${pic(v.b)}</div></div>`;
    if (v.mode === "slide") return `<div class="iv-one iv-slide" id="iv-sl">${pic(v.a, "iv-under")}<div class="iv-clip" id="iv-clip">${pic(v.b)}</div><div class="iv-handle" id="iv-h"></div></div>
      <p class="muted small">Left picture under, right picture over: drag across it (or use ← →).</p>`;
    if (v.mode === "blink") return `<div class="iv-one" id="iv-bl">${pic(v.a, "iv-under")}${pic(v.b, "iv-over")}</div><p class="muted small" id="iv-bln">Showing both in turn every 0.6 s - click to stop or go on.</p>`;
    return `<div class="iv-one"><canvas id="iv-cv" width="${v.c.w}" height="${v.c.h}"></canvas></div>
      <p class="muted small">The changed pixels in red over a faded copy of the left picture.</p>`;
  }

  function wire(t, box) {
    const v = t.iv;
    clearInterval(v.timer);
    if (v.mode === "diff" && $("#iv-cv", box)) $("#iv-cv", box).getContext("2d").putImageData(v.c.img, 0, 0);
    if (v.mode === "slide" && $("#iv-sl", box)) {
      const sl = $("#iv-sl", box), clip = $("#iv-clip", box), h = $("#iv-h", box);
      v.pos = v.pos ?? 50;
      const set = (p) => { v.pos = Math.max(0, Math.min(100, p)); clip.style.clipPath = `inset(0 0 0 ${v.pos}%)`; h.style.left = v.pos + "%"; };
      set(v.pos);
      const at = (e) => { const r = sl.getBoundingClientRect(); set(100 * (e.clientX - r.left) / r.width); };
      sl.onpointerdown = (e) => { sl.setPointerCapture(e.pointerId); at(e); sl.onpointermove = at; };
      sl.onpointerup = () => { sl.onpointermove = null; };
      sl.tabIndex = 0;
      sl.onkeydown = (e) => { if (e.key === "ArrowLeft") set(v.pos - 2); if (e.key === "ArrowRight") set(v.pos + 2); };
    }
    if (v.mode === "blink" && $("#iv-bl", box)) {
      const over = $(".iv-over", box), bl = $("#iv-bl", box);
      let on = true;
      v.timer = setInterval(() => { if (!document.body.contains(bl)) return clearInterval(v.timer); over.style.opacity = (on = !on) ? 1 : 0; }, 600);
      bl.onclick = () => { if (v.timer) { clearInterval(v.timer); v.timer = null; } else wire(t, box); };
    }
  }

  return { mount, compare };
})();
