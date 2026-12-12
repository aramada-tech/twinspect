/* Twinspect - three-way merge (MRG-02). A common ancestor (base) and two versions made from it: left (local, yours)
   and right (remote, theirs). Three columns, Left | Result | Right, a row per stretch of the file. A change made on
   one side only is taken (blue / green), the same change on both sides once (grey), different changes to one place
   are a conflict (red) until you choose: ← Left, Right →, both in either order, the base, or your own text (✎).
   Every choice can be changed again. Save writes the result; a conflict still open is written with git's markers.
   Opened by `twinspect merge` (git mergetool) or Session > Three-way merge. */
"use strict";
const MergeView = (() => {
  const { $, $$, esc, api, toast, fail, status, confirmBox, modal, store } = Twin;
  const FOLD = 8;                                         // longer stretches the three share are folded
  const LABEL = { left: "from left", right: "from right", both: "same change on both", conflict: "conflict" };
  const CH = [["left", "← Left", "Take the left (local) lines (Alt+←)"], ["right", "Right →", "Take the right (remote) lines (Alt+→)"],
    ["left+right", "Both: left first", "Left lines, then the right ones"], ["right+left", "Both: right first", "Right lines, then the left ones"],
    ["base", "Base", "Keep the lines as they were in the common ancestor"]];
  const name = (p) => (p || "").split(/[\\/]/).pop();

  async function load(t) {
    const r = await api("merge3", { base: t.base, left: t.left, right: t.right }, { label: "Merging the three files…" });
    Object.assign(t, { ch: r.chunks, eol: r.eol_name, encoding: r.encoding, finalNl: r.final_newline, baseExists: r.base_exists,
      choice: {}, open: new Set(), cur: -1, loaded: true, dirty: false, undo: [] });
    t.ch.forEach((c, i) => { if (c.kind === "conflict") t.open.add(i); });
    t.cur = next(t, -1, 1);
  }

  const isChange = (c) => c.kind !== "same";
  function linesOf(c, choice) {
    if (Array.isArray(choice)) return choice;
    if (choice == null) return c.kind === "conflict" ? null : c.kind === "right" ? c.right : c.kind === "same" ? c.base : c.left;
    if (choice === "left+right") return c.left.concat(c.right);
    if (choice === "right+left") return c.right.concat(c.left);
    return c[choice];
  }
  function result(t) {                                    // the merged lines, open conflicts with git's markers
    const out = []; let open = 0;
    t.ch.forEach((c, i) => {
      const got = linesOf(c, t.choice[i]);
      if (got) { out.push(...got); return; }
      open++;
      out.push("<<<<<<< " + name(t.left), ...c.left, "||||||| base", ...c.base, "=======", ...c.right, ">>>>>>> " + name(t.right));
    });
    return { lines: out, open };
  }
  function next(t, from, d) {                             // the next change, conflicts first when any is open
    const want = t.open.size ? (i) => t.open.has(i) : (i) => isChange(t.ch[i]);
    for (let i = from + d; i >= 0 && i < t.ch.length; i += d) if (want(i)) return i;
    return -1;
  }

  async function mount(t, el) {
    if (!t.loaded) {
      el.innerHTML = '<div class="empty-note"><span class="spin"></span>Merging…</div>';
      try { await load(t); } catch (e) { el.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return fail(e); }
      if (!Twin.isShown(t)) return;
    }
    t.el = el;
    draw(t);
  }

  function counts(t) {
    const k = { left: 0, right: 0, both: 0, conflict: 0 };
    t.ch.forEach((c) => { if (c.kind in k) k[c.kind]++; });
    return k;
  }

  function draw(t) {
    const el = t.el, k = counts(t), showBase = !!store.get("mergeBase", false);
    const nums = { l: 1, r: 1, m: 1 };
    const rows = t.ch.map((c, i) => row(t, c, i, nums, showBase)).join("");
    el.innerHTML = `<div class="toolbar">
        <button id="mg-prev" title="Previous ${t.open.size ? "open conflict" : "change"} (Alt+↑ / Shift+F8)">▲ Prev</button>
        <button id="mg-next" title="Next ${t.open.size ? "open conflict" : "change"} (Alt+↓ / F8)">Next ▼</button>
        <div class="sep"></div>
        <button id="mg-all-l" ${t.open.size ? "" : "disabled"} title="Every open conflict: take the left lines">All open ← Left</button>
        <button id="mg-all-r" ${t.open.size ? "" : "disabled"} title="Every open conflict: take the right lines">All open Right →</button>
        <button id="mg-base" class="${showBase ? "on" : ""}" title="Show the common ancestor's lines in each change">Show base</button>
        <button id="mg-undo" ${t.undo.length ? "" : "disabled"} title="Undo the last choice (Ctrl+Z)">Undo</button>
        <div class="grow"></div>
        <span class="mg-state ${t.open.size ? "bad" : "ok"}">${t.open.size ? `${t.open.size} conflict(s) open` : "No conflict open"}</span>
        <button id="mg-save" class="${t.dirty || !t.saved ? "primary" : ""}" title="Write the result to ${esc(t.out)} (Ctrl+S)">Save result</button>
      </div>
      <div class="mg-heads"><div class="l" title="${esc(t.left)}">Left (local) · ${esc(name(t.left))}</div><div class="m" title="${esc(t.out)}">Result → ${esc(t.out)}</div><div class="r" title="${esc(t.right)}">Right (remote) · ${esc(name(t.right))}</div></div>
      <div class="mg-body" id="mg-body" tabindex="0">${rows}</div>`;
    $("#mg-prev", el).onclick = () => go(t, -1);
    $("#mg-next", el).onclick = () => go(t, 1);
    $("#mg-all-l", el).onclick = () => takeAll(t, "left");
    $("#mg-all-r", el).onclick = () => takeAll(t, "right");
    $("#mg-base", el).onclick = () => { store.set("mergeBase", !showBase); keepScroll(t, () => draw(t)); };
    $("#mg-undo", el).onclick = () => undo(t);
    $("#mg-save", el).onclick = () => save(t);
    $$(".mg-bar button[data-c]", el).forEach((b) => b.onclick = () => choose(t, +b.closest(".mg-row").dataset.i, b.dataset.c));
    $$(".mg-bar button[data-edit]", el).forEach((b) => b.onclick = () => editChunk(t, +b.closest(".mg-row").dataset.i));
    $$(".mg-fold", el).forEach((b) => b.onclick = () => { t.unfold = t.unfold || new Set(); t.unfold.add(+b.dataset.i); keepScroll(t, () => draw(t)); });
    $$(".mg-row.chg", el).forEach((r) => r.addEventListener("click", (e) => { if (!e.target.closest("button")) { t.cur = +r.dataset.i; mark(t); } }));
    status(`<b>${k.left + k.right + k.both + k.conflict}</b> change(s) · ${k.left} from left, ${k.right} from right, ${k.both} the same on both, ${k.conflict} conflict(s)${t.baseExists ? "" : " · no base: both sides added the file"}`);
    mark(t);
  }

  function cell(lines, start, cls) {
    if (!lines || !lines.length) return `<div class="mg-c ${cls} none"></div>`;
    return `<div class="mg-c ${cls}">${lines.map((x, n) => `<div class="mg-ln"><span class="no">${start + n}</span><span class="tx">${esc(x) || " "}</span></div>`).join("")}</div>`;
  }

  function row(t, c, i, nums, showBase) {
    const got = linesOf(c, t.choice[i]);
    const L = c.kind === "same" ? c.base : c.left, R = c.kind === "same" ? c.base : c.right;
    let html;
    if (c.kind === "same" && c.base.length > FOLD && !(t.unfold && t.unfold.has(i))) {
      const head = 3, tail = 3, hid = c.base.length - head - tail;
      const part = (s, e, off) => [cell(c.base.slice(s, e), nums.l + off, "l"), cell(c.base.slice(s, e), nums.m + off, "m"), cell(c.base.slice(s, e), nums.r + off, "r")].join("");
      html = `<div class="mg-row same" data-i="${i}">${part(0, head, 0)}</div>
        <div class="mg-row same"><button class="mg-fold" data-i="${i}" title="Show them">… ${hid} line(s) the same in all three …</button></div>
        <div class="mg-row same" data-i="${i}">${part(c.base.length - tail, c.base.length, c.base.length - tail)}</div>`;
    } else if (c.kind === "same") {
      html = `<div class="mg-row same" data-i="${i}">${cell(L, nums.l, "l")}${cell(got, nums.m, "m")}${cell(R, nums.r, "r")}</div>`;
    } else {
      const open = t.open.has(i), ch = t.choice[i];
      const now = Array.isArray(ch) ? "your text" : ch ? CH.find((x) => x[0] === ch)[1].replace(/[←→]/g, "").trim() : open ? "not chosen yet" : "taken";
      const btns = CH.filter(([v]) => !(c.kind !== "conflict" && v.includes("+")) && !(v === "base" && !c.base.length && c.kind !== "conflict"))
        .map(([v, l, tip]) => `<button data-c="${v}" class="${ch === v ? "on" : ""}" title="${tip}">${l}</button>`).join("");
      const base = showBase ? `<div class="mg-basebox"><div class="muted small">Base (common ancestor)${c.base.length ? "" : ": nothing here"}</div>${c.base.map((x) => `<div class="mg-ln"><span class="tx">${esc(x) || " "}</span></div>`).join("")}</div>` : "";
      const mid = got ? cell(got, nums.m, "m") : `<div class="mg-c m open"><div class="mg-open">Conflict: choose a side, both, the base or ✎ your own text.</div></div>`;
      html = `<div class="mg-row chg k-${c.kind}${open ? " open" : " done"}" data-i="${i}">
        <div class="mg-bar"><span class="mg-what">${esc(LABEL[c.kind])} · <b>${esc(now)}</b></span>${btns}<button data-edit="1" title="Write the result yourself">✎ Edit</button></div>
        ${cell(L, nums.l, "l" + (c.kind === "right" ? " kept" : ""))}<div class="mg-mid">${base}${mid}</div>${cell(R, nums.r, "r" + (c.kind === "left" ? " kept" : ""))}</div>`;
    }
    nums.l += L.length; nums.r += R.length; nums.m += got ? got.length : 0;
    return html;
  }

  function keepScroll(t, fn) { const b = $("#mg-body", t.el), y = b ? b.scrollTop : 0; fn(); const b2 = $("#mg-body", t.el); if (b2) b2.scrollTop = y; }
  function mark(t) {
    $$(".mg-row.cur", t.el).forEach((r) => r.classList.remove("cur"));
    const r = t.cur >= 0 && $(`.mg-row.chg[data-i="${t.cur}"]`, t.el);
    if (r) r.classList.add("cur");
    return r;
  }
  function go(t, d) {
    const n = next(t, t.cur, d);
    if (n < 0) return toast(d > 0 ? (t.open.size ? "No open conflict below - Prev goes back up." : "That was the last change.") : "That was the first one.");
    t.cur = n;
    const r = mark(t); if (r) r.scrollIntoView({ block: "center" });
  }
  function remember(t, i) { t.undo.push([i, t.choice[i], t.open.has(i)]); if (t.undo.length > 200) t.undo.shift(); }
  function choose(t, i, v) {
    remember(t, i);
    t.choice[i] = v; t.open.delete(i); t.dirty = true; t.cur = i;
    Twin.drawTabs();
    keepScroll(t, () => draw(t));
  }
  function takeAll(t, v) {
    for (const i of [...t.open]) { remember(t, i); t.choice[i] = v; t.open.delete(i); }
    t.dirty = true; Twin.drawTabs(); keepScroll(t, () => draw(t));
  }
  function undo(t) {
    const u = t.undo.pop(); if (!u) return toast("Nothing to undo.");
    const [i, ch, wasOpen] = u;
    if (ch === undefined) delete t.choice[i]; else t.choice[i] = ch;
    if (wasOpen) t.open.add(i);
    t.cur = i; t.dirty = true; keepScroll(t, () => draw(t));
  }
  async function editChunk(t, i) {
    const c = t.ch[i], got = linesOf(c, t.choice[i]) || c.left.concat(c.right);
    const v = await modal("Your text for this change", `<p class="muted">The lines that go into the result here. Left, right and base are shown above it in the window.</p>
      <textarea id="mg-ed" rows="${Math.min(24, Math.max(6, got.length + 2))}" style="width:100%;font-family:var(--mono)" spellcheck="false">${esc(got.join("\n"))}</textarea>`,
    [{ label: "Cancel", value: null }, { label: "Use this text", value: "ok", cls: "primary" }], { wide: true, collect: (d) => $("#mg-ed", d).value });
    if (v == null) return;
    choose(t, i, v === "" ? [] : v.split("\n"));
  }

  async function save(t) {
    const r = result(t);
    if (r.open && !(await confirmBox("Save with conflicts open?", `<p>${r.open} conflict(s) are not decided yet. They will be written with conflict markers (&lt;&lt;&lt;&lt;&lt;&lt;&lt; ======= &gt;&gt;&gt;&gt;&gt;&gt;&gt;), and git will see the file as not merged.</p>`, "Save with markers", "warn"))) return false;
    try {
      await api("mergesave", { path: t.out, lines: r.lines, eol: t.eol, encoding: t.encoding, final_newline: t.finalNl, open: r.open }, { label: "Saving…" });
    } catch (e) { fail(e); return false; }
    t.dirty = false; t.saved = true; Twin.drawTabs(); keepScroll(t, () => draw(t));
    toast(r.open ? `Saved with ${r.open} conflict(s) open.` : "Saved. No conflict open" + (Twin.S.info.start && Twin.S.info.start.merge ? " - close the window to finish the merge." : "."));
    return true;
  }

  function key(t, e) {
    if ((e.ctrlKey || e.metaKey) && (e.key === "s" || e.key === "S")) { e.preventDefault(); return save(t); }
    if ((e.ctrlKey || e.metaKey) && (e.key === "z" || e.key === "Z")) { e.preventDefault(); return undo(t); }
    if (e.key === "F8" || (e.altKey && (e.key === "ArrowDown" || e.key === "ArrowUp"))) { e.preventDefault(); return go(t, e.shiftKey || e.key === "ArrowUp" ? -1 : 1); }
    if (e.altKey && (e.key === "ArrowLeft" || e.key === "ArrowRight") && t.cur >= 0 && isChange(t.ch[t.cur])) { e.preventDefault(); return choose(t, t.cur, e.key === "ArrowLeft" ? "left" : "right"); }
  }

  /** A merge tab in a new session (the command line's merge, or Session > Three-way merge). */
  function open(m) {
    const s = Twin.newSession("file");
    s.title = "Merge: " + name(m.out || m.left);
    Twin.P.set(m.left, m.right);
    Twin.addTab({ id: "m:" + (m.out || m.left), kind: "merge", title: "Merge " + name(m.out || m.left), tip: `base ${m.base || "(none)"}\nleft ${m.left}\nright ${m.right}\nresult ${m.out || m.left}`,
      base: m.base || "", left: m.left, right: m.right, out: m.out || m.left });
  }

  async function dialog() {
    const last = store.get("mergeLast", {});
    const field = (k, label, tip) => `<label class="mg-f"><span>${label}</span><input id="mgd-${k}" value="${esc(last[k] || "")}" placeholder="${tip}" spellcheck="false"><button data-pick="${k}" type="button">Browse…</button></label>`;
    const body = document.createElement("div");
    body.innerHTML = `<p class="muted">Two versions made from one common ancestor: the changes each side made are put together, and where both changed the same lines you choose. Three files, or three folders (type or paste the folder paths; the result then goes into the left folder).</p>
      ${field("base", "Base", "the common ancestor (empty: none)")}${field("left", "Left", "your version (local)")}${field("right", "Right", "the other version (remote)")}${field("out", "Result", "where the result goes (empty: the left file)")}`;
    $$("[data-pick]", body).forEach((b) => b.onclick = async () => {
      const inp = $("#mgd-" + b.dataset.pick, body);
      try { const r = await api("pick", { kind: "file", start: inp.value, title: "Choose the " + b.dataset.pick + " file" }, { quiet: true }); if (r.path) inp.value = r.path; } catch (e) { fail(e); }
    });
    const v = await modal("Three-way merge", body, [{ label: "Cancel", value: null }, { label: "Merge", value: "ok", cls: "primary" }], {
      collect: (d) => {
        const o = {}; ["base", "left", "right", "out"].forEach((k) => { o[k] = $("#mgd-" + k, d).value.trim().replace(/^"|"$/g, ""); });
        if (!o.left || !o.right) { toast("Give the left and the right file.", true); return false; }
        return o;
      } });
    if (!v) return;
    store.set("mergeLast", v);
    let kind = "file";
    try { kind = (await api("exists", { path: v.left }, { quiet: true })).kind; } catch (e) { /* the merge says what is wrong */ }
    if (kind === "dir") return Folders3.open(v);              // three folders (MRG-04)
    open(v);
  }

  Twin.VIEWS.merge = { mount, unmount(t) { t.el = null; }, key };
  return { open, dialog, result, linesOf };
})();
