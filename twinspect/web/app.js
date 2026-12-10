/* Twinspect - the page core: API calls, tabs, dialogs, menus, sessions, history, theme, keys. */
"use strict";
const Twin = (() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const TOKEN = $('meta[name="twinspect-token"]').content;
  const store = {
    get(k, d) { try { const v = localStorage.getItem("twinspect." + k); return v == null ? d : JSON.parse(v); } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("twinspect." + k, JSON.stringify(v)); } catch (e) { /* private window */ } },
  };

  const S = {
    info: null, rules: null, structure: "tree", filter: "all", search: "",
    tabs: [], active: "folders", busy: 0,
  };

  // ------------------------------------------------------------------------------------------- API
  async function api(route, body, opts = {}) {
    let busyEl = null;
    if (!opts.quiet) busyEl = busy(true, opts.label);
    try {
      const r = await fetch("/api/" + route, { method: "POST", headers: { "Content-Type": "application/json", "X-Twinspect-Token": TOKEN }, body: JSON.stringify(body || {}) });
      let j = null;
      try { j = await r.json(); } catch (e) { throw new Error("The server did not answer (" + r.status + ")."); }
      if (!r.ok) throw new Error(j && j.error ? j.error : "Error " + r.status);
      return j;
    } catch (e) {
      if (e instanceof TypeError) throw new Error("Twinspect is not running any more. Start it again.");
      throw e;
    } finally { if (busyEl) busy(false); }
  }
  function busy(on, label) {
    if (on) {
      S.busy++;
      let b = $("#busy");
      if (!b) { b = document.createElement("div"); b.id = "busy"; b.className = "busy"; document.body.appendChild(b); }
      if (label) status('<span class="spin"></span>' + esc(label));
      return b;
    }
    S.busy = Math.max(0, S.busy - 1);
    if (!S.busy) { const b = $("#busy"); if (b) b.remove(); }
    return null;
  }

  // ---------------------------------------------------------------------------------------- feedback
  let toastT = 0;
  function toast(msg, err) {
    const t = $("#toast");
    t.textContent = msg; t.className = "toast" + (err ? " err" : ""); t.hidden = false;
    clearTimeout(toastT); toastT = setTimeout(() => { t.hidden = true; }, err ? 6000 : 2800);
  }
  function fail(e) { toast(e && e.message ? e.message : String(e), true); status(esc(e && e.message ? e.message : e)); }
  function status(left, right) {
    if (left != null) $("#st-left").innerHTML = left;
    if (right != null) $("#st-right").innerHTML = right;
  }

  // ------------------------------------------------------------------------------------------- modal
  // buttons: [{label, value, cls, nokey}] ; Enter = last primary button, Esc = the button with a falsy value.
  function modal(title, body, buttons, opts = {}) {
    return new Promise((resolve) => {
      const m = $("#modal"), d = $(".dialog", m);
      d.className = "dialog" + (opts.wide ? " wide" : "");
      $("header", d).textContent = title;
      const b = $(".body", d);
      if (typeof body === "string") b.innerHTML = body; else { b.innerHTML = ""; b.appendChild(body); }
      const f = $("footer", d); f.innerHTML = "";
      const btns = buttons || [{ label: "Close", value: null }];
      let done = false;
      const close = (v) => {
        if (done) return; done = true;
        let out = v;
        if (opts.collect && v) out = opts.collect(d, v);
        if (out === false) { done = false; return; }        // collect refused: stay open
        m.hidden = true; document.removeEventListener("keydown", onKey, true); resolve(out);
      };
      btns.forEach((x) => {
        const e = document.createElement("button");
        e.textContent = x.label; e.className = x.cls || ""; e.dataset.v = JSON.stringify(x.value === undefined ? null : x.value);
        e.addEventListener("click", () => close(x.value));
        f.appendChild(e);
      });
      const main = [...btns].reverse().find((x) => /primary/.test(x.cls || "") && !x.nokey) || (btns.length === 1 ? btns[0] : null);
      const cancel = btns.find((x) => !x.value) || (btns.length === 1 ? btns[0] : null);
      function onKey(e) {
        if (e.key === "Escape" && cancel) { e.preventDefault(); e.stopPropagation(); close(cancel.value); }
        else if (e.key === "Enter" && main) {
          const t = e.target, tag = t && t.tagName;
          if (tag === "TEXTAREA" || tag === "SELECT" || (tag === "BUTTON" && d.contains(t))) return;
          e.preventDefault(); e.stopPropagation(); close(main.value);
        }
      }
      if (document.activeElement) document.activeElement.blur();
      m.hidden = false;
      document.addEventListener("keydown", onKey, true);
      m.onclick = (e) => { if (e.target === m && cancel) close(cancel.value); };
      const first = $("input:not([type=checkbox]), textarea", b);   // not a list: Enter there would not press the main button
      if (first) setTimeout(() => first.focus(), 0);
      if (opts.onOpen) opts.onOpen(d, close);
    });
  }
  const confirmBox = (title, html, okLabel = "OK", cls = "primary") => modal(title, html, [{ label: "Cancel", value: false }, { label: okLabel, value: true, cls }]);

  // -------------------------------------------------------------------------------------------- menu
  function menu(x, y, items) {
    const m = $("#menu");
    m.innerHTML = items.map((it, i) => it === "-" ? '<div class="msep"></div>' : it.head ? `<div class="mh">${esc(it.head)}</div>` :
      `<div class="mi${it.disabled ? " dis" : ""}" data-i="${i}"><span>${esc(it.label)}</span>${it.key ? `<kbd>${esc(it.key)}</kbd>` : ""}</div>`).join("");
    m.hidden = false;
    const r = m.getBoundingClientRect();
    m.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 4)) + "px";
    m.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 4)) + "px";
    const off = (e) => { if (!m.contains(e.target)) hide(); };
    const key = (e) => { if (e.key === "Escape") { e.stopPropagation(); hide(); } };
    function hide() { m.hidden = true; document.removeEventListener("mousedown", off, true); document.removeEventListener("keydown", key, true); }
    setTimeout(() => { document.addEventListener("mousedown", off, true); document.addEventListener("keydown", key, true); }, 0);
    $$(".mi", m).forEach((el) => el.addEventListener("click", () => { hide(); const it = items[+el.dataset.i]; if (it && it.run) it.run(); }));
  }

  // -------------------------------------------------------------------------------------------- tabs
  const VIEWS = {};                 // kind -> {mount(tab, el), unmount(tab), key(tab, e), title(tab)}
  function addTab(tab) {
    const have = S.tabs.find((t) => t.id === tab.id);
    if (have) { activate(have.id); return have; }
    S.tabs.push(tab); activate(tab.id); return tab;
  }
  function activate(id) {
    const cur = S.tabs.find((t) => t.id === S.active);
    if (cur && VIEWS[cur.kind].unmount) VIEWS[cur.kind].unmount(cur);
    S.active = id;
    const t = S.tabs.find((x) => x.id === id);
    const v = $("#view"); v.innerHTML = "";
    if (t) VIEWS[t.kind].mount(t, v);
    drawTabs();
  }
  async function closeTab(id) {
    const t = S.tabs.find((x) => x.id === id);
    if (!t || t.kind === "folders") return;
    if (t.dirty && !(await confirmBox("Close without saving?", `<p>${esc(t.title)} has changes that are not saved.</p>`, "Close without saving", "warn"))) return;
    const i = S.tabs.indexOf(t);
    S.tabs.splice(i, 1);
    if (S.active === id) { S.active = null; activate((S.tabs[i - 1] || S.tabs[0]).id); } else drawTabs();
  }
  function drawTabs() {
    const n = $("#tabs");
    n.innerHTML = S.tabs.map((t) => `<div class="tab${t.id === S.active ? " on" : ""}" data-id="${esc(t.id)}" title="${esc(t.tip || t.title)}" role="tab">` +
      `<span class="${t.dirty ? "dirty" : ""}">${esc(t.title)}</span>${t.kind === "folders" ? "" : '<button class="x" title="Close (Ctrl+W)">✕</button>'}</div>`).join("");
    $$(".tab", n).forEach((el) => {
      el.addEventListener("mousedown", (e) => { if (e.button === 1) { e.preventDefault(); closeTab(el.dataset.id); } });
      el.addEventListener("click", (e) => { if (e.target.classList.contains("x")) closeTab(el.dataset.id); else if (el.dataset.id !== S.active) activate(el.dataset.id); });
    });
  }
  const activeTab = () => S.tabs.find((t) => t.id === S.active);

  // ------------------------------------------------------------------------------------------- paths
  const P = { get left() { return $("#p-left").value.trim().replace(/^"|"$/g, ""); }, get right() { return $("#p-right").value.trim().replace(/^"|"$/g, ""); },
    set(l, r) { if (l != null) $("#p-left").value = l; if (r != null) $("#p-right").value = r; } };

  async function compare() {
    const l = P.left, r = P.right;
    $("#p-left").classList.toggle("bad", !l); $("#p-right").classList.toggle("bad", !r);
    if (!l || !r) { toast("Give a folder or file on both sides.", true); (l ? $("#p-right") : $("#p-left")).focus(); return; }
    let a, b;
    try { [a, b] = await Promise.all([api("exists", { path: l }, { quiet: true }), api("exists", { path: r }, { quiet: true })]); } catch (e) { return fail(e); }
    $("#p-left").classList.toggle("bad", a.kind === "none"); $("#p-right").classList.toggle("bad", b.kind === "none");
    if (a.kind === "none" || b.kind === "none") return fail(new Error((a.kind === "none" ? "Left" : "Right") + " not found: " + (a.kind === "none" ? l : r)));
    if (a.kind === "file" && b.kind === "file") return openFiles(l, r);
    if (a.kind !== b.kind) return fail(new Error("One side is a folder and the other a file. Choose two folders or two files."));
    activate("folders");
    await Folders.compare(l, r);
  }
  function openFiles(l, r, title) {
    const name = (p) => (p || "").split(/[\\/]/).pop();
    const id = "f:" + l + "|" + r;
    addTab({ id, kind: "file", title: title || (name(l) === name(r) || !name(r) ? name(l) : name(l) + " ↔ " + name(r)) || name(r), tip: l + "\n" + r, left: l, right: r });
  }

  async function browse(side) {
    const inp = side === "left" ? $("#p-left") : $("#p-right");
    try {
      const r = await api("pick", { kind: "folder", start: inp.value || (side === "left" ? P.right : P.left), title: "Choose the " + side + " folder" }, { label: "Waiting for the folder dialog…" });
      if (r.error) toast(r.error, true);
      if (r.path) { inp.value = r.path; inp.classList.remove("bad"); if (P.left && P.right) compare(); }
      status("Ready.");
    } catch (e) { fail(e); }
  }

  // ------------------------------------------------------------------------------------------- rules
  function rulesForm(R) {
    const ck = (k, label, hint) => `<label class="chk"><input type="checkbox" data-k="${k}" ${R[k] ? "checked" : ""}> <span>${label}${hint ? ` <span class="muted">- ${hint}</span>` : ""}</span></label>`;
    return `<div class="form">
      <label>Compare files by</label>
      <select data-k="method"><option value="content" ${R.method === "content" ? "selected" : ""}>Content (byte by byte, then text rules)</option>
        <option value="quick" ${R.method === "quick" ? "selected" : ""}>Size and modified time (fast)</option></select>
      <label>Time tolerance (s)</label><input type="number" min="0" step="1" data-k="time_tolerance" value="${esc(R.time_tolerance)}">
      <div class="full muted" style="margin-top:6px">Text rules - text files that differ only in these are shown as <b>minor</b>:</div>
      ${ck("ignore_eol", "Line endings (CRLF / LF)")}${ck("ignore_trailing", "Spaces at line ends")}
      ${ck("ignore_space_change", "Changes in the amount of spaces")}${ck("ignore_all_space", "All spaces and tabs")}
      ${ck("ignore_case", "Upper / lower case")}${ck("ignore_blank_lines", "Blank lines")}
      ${ck("ignore_comments", "Comments in C-style code", ".c .h .cpp .java .js …: /* */ and //")}
      <div class="full muted" style="margin-top:6px">XML and ARXML:</div>
      ${ck("xml_smart", "Compare XML by structure", "elements matched by SHORT-NAME, name or id; order and layout ignored")}
      <label class="full">XML attributes to ignore <span class="muted">(one per line, e.g. UUID)</span></label>
      <textarea class="full" data-k="xml_ignore_attrs" style="min-height:36px">${esc((R.xml_ignore_attrs || []).join("\n"))}</textarea>
      ${ck("minor_is_same", "Minor differences count as identical", "they are hidden under Differences")}
      <label class="full" style="margin-top:6px">Leave out these names <span class="muted">(one per line; * and ? allowed; a/b for a path)</span></label>
      <textarea class="full" data-k="excludes">${esc((R.excludes || []).join("\n"))}</textarea>
      <label class="full">Only these files <span class="muted">(empty = all; e.g. *.c, *.h, *.py)</span></label>
      <textarea class="full" data-k="includes" style="min-height:44px">${esc((R.includes || []).join("\n"))}</textarea>
    </div>`;
  }
  function readRules(d) {
    const R = Object.assign({}, S.rules);
    $$("[data-k]", d).forEach((e) => {
      const k = e.dataset.k;
      if (e.type === "checkbox") R[k] = e.checked;
      else if (k === "excludes" || k === "includes" || k === "xml_ignore_attrs") R[k] = e.value.split(/[\n;,]/).map((x) => x.trim()).filter(Boolean);
      else if (k === "time_tolerance") R[k] = Math.max(0, +e.value || 0);
      else R[k] = e.value;
    });
    return R;
  }
  async function rulesDialog() {
    const v = await modal("Comparison rules", rulesForm(S.rules), [
      { label: "Defaults", value: "defaults", nokey: true }, { label: "Cancel", value: null }, { label: "Apply", value: "apply", cls: "primary" }],
      { wide: true, collect: (d, v) => v === "apply" ? readRules(d) : v });
    if (!v) return false;
    S.rules = v === "defaults" ? Object.assign({}, S.info.rules) : v;
    store.set("rules", S.rules);
    toast(v === "defaults" ? "Rules back to the defaults." : "Rules applied.");
    return true;
  }

  // ---------------------------------------------------------------------------------------- sessions
  async function loadSessions() {
    const d = await api("sessions", {}, { quiet: true });
    $("#dl-paths").innerHTML = [...new Set(d.recent.flatMap((x) => [x.left, x.right]).concat(d.saved.flatMap((x) => [x.left, x.right])))].map((p) => `<option value="${esc(p)}">`).join("");
    return d;
  }
  async function sessionsMenu(ev) {
    const r = ev.currentTarget.getBoundingClientRect();          // before the await: currentTarget is gone after it
    let d;
    try { d = await loadSessions(); } catch (e) { return fail(e); }
    const items = [{ label: "Save this comparison as a session…", key: "Ctrl+S", run: saveSession, disabled: !(P.left && P.right) }, "-"];
    if (d.saved.length) items.push({ head: "Saved sessions" }, ...d.saved.slice(0, 15).map((s) => ({ label: s.name, run: () => openSession(s) })));
    if (d.recent.length) items.push({ head: "Recent" }, ...d.recent.slice(0, 8).map((s) => ({ label: short(s.left) + "  ↔  " + short(s.right), run: () => { P.set(s.left, s.right); compare(); } })));
    items.push("-", { label: "Manage sessions…", run: manageSessions });
    menu(r.left, r.bottom + 4, items);
  }
  const short = (p) => { const parts = String(p).split(/[\\/]/).filter(Boolean); return parts.length > 2 ? "…/" + parts.slice(-2).join("/") : p; };
  async function saveSession() {
    if (!(P.left && P.right)) return toast("Choose both sides first.", true);
    const sug = (P.left.split(/[\\/]/).filter(Boolean).pop() || "left") + " vs " + (P.right.split(/[\\/]/).filter(Boolean).pop() || "right");
    const name = await modal("Save session", `<div class="form"><label>Name</label><input id="ss-name" value="${esc(sug)}"></div>
      <p class="muted">Keeps both paths, the rules, the filter and the folder layout.</p>`,
      [{ label: "Cancel", value: null }, { label: "Save", value: "save", cls: "primary" }], { collect: (d) => $("#ss-name", d).value.trim() || false });
    if (!name) return;
    try {
      await api("session_save", { name, left: P.left, right: P.right, rules: S.rules, view: { filter: S.filter, structure: S.structure } }, { quiet: true });
      toast("Session saved: " + name); loadSessions();
    } catch (e) { fail(e); }
  }
  function openSession(s) {
    if (s.rules && Object.keys(s.rules).length) S.rules = Object.assign({}, S.info.rules, s.rules);
    if (s.view) { S.filter = s.view.filter || S.filter; S.structure = s.view.structure || S.structure; }
    P.set(s.left, s.right); compare();
  }
  async function manageSessions() {
    const d = await loadSessions();
    const body = document.createElement("div");
    const draw = (dd) => {
      body.innerHTML = dd.saved.length ? `<div class="list">${dd.saved.map((s) => `<div class="it"><div class="grow"><b>${esc(s.name)}</b>
        <div class="p">L ${esc(s.left)}</div><div class="p">R ${esc(s.right)}</div></div><span class="muted">${esc(s.updated || "")}</span>
        <button data-open="${esc(s.name)}">Open</button><button class="warn" data-del="${esc(s.name)}">Delete</button></div>`).join("")}</div>`
        : '<p class="muted">No saved sessions yet. Compare two folders, then Sessions ▸ Save.</p>';
      $$("[data-open]", body).forEach((b) => b.addEventListener("click", () => { $("#modal footer button").click(); openSession(dd.saved.find((x) => x.name === b.dataset.open)); }));
      $$("[data-del]", body).forEach((b) => b.addEventListener("click", async () => {
        try { await api("session_delete", { name: b.dataset.del }, { quiet: true }); draw(await loadSessions()); } catch (e) { fail(e); }
      }));
    };
    draw(d);
    await modal("Sessions", body, [{ label: "Close", value: null }], { wide: true });
  }

  // ----------------------------------------------------------------------------------------- history
  async function historyDialog() {
    let h;
    try { h = await api("history", {}, { quiet: true }); } catch (e) { return fail(e); }
    const body = h.ops.length ? `<p class="muted">Every copy, delete and save keeps what it replaced. Undo puts it back (newest first).</p><div class="list">${h.ops.map((o) =>
      `<div class="it"><div class="grow"><b>${esc(o.title)}</b><div class="p">${esc(o.time)} · ${o.count} change(s)</div></div>${o.undone ? '<span class="muted">undone</span>' : `<button data-undo="${esc(o.id)}">Undo</button>`}</div>`).join("")}</div>`
      : '<p class="muted">Nothing done yet. Copies, deletes and saves are listed here and can be undone.</p>';
    const v = await modal("History", body, [{ label: "Close", value: null }], { wide: true, onOpen: (d, close) => {
      $$("[data-undo]", d).forEach((b) => b.addEventListener("click", () => close("undo:" + b.dataset.undo)));
    } });
    if (v && String(v).startsWith("undo:")) undo(v.slice(5));
  }
  async function undo(id) {
    try {
      const r = await api("undo", id ? { id } : {}, { label: "Undoing…" });
      const msg = `Undone: ${r.title} - ${r.restored.length} restored, ${r.removed.length} removed` + (r.skipped.length ? `, ${r.skipped.length} skipped (changed since)` : "");
      toast(msg); status(esc(msg));
      Twin.emit("changed");
    } catch (e) { fail(e); }
  }

  // ---------------------------------------------------------------------------------------- events
  const handlers = {};
  function on(ev, fn) { (handlers[ev] = handlers[ev] || []).push(fn); }
  function emit(ev, data) { (handlers[ev] || []).forEach((fn) => { try { fn(data); } catch (e) { console.error(e); } }); }

  // ------------------------------------------------------------------------------------------- theme
  function setTheme(t) {
    if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme;
    store.set("theme", t || "");
  }
  function toggleTheme() {
    const cur = document.documentElement.dataset.theme || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    setTheme(cur === "dark" ? "light" : "dark");
    emit("theme");
  }

  function helpDialog() {
    const k = [["Enter (in a path)", "Compare"], ["F5", "Compare again"], ["Ctrl+S", "Save the file (file tab) / save the session (folders)"],
      ["Double-click / Enter", "Open a file pair, or open / close a folder"], ["→ / ←", "Open / close a folder"],
      ["Ctrl+A", "Select all shown"], ["Ctrl+Shift+→ / ←", "Copy the selection to the right / left"], ["Delete", "Delete the selection (asks which side)"],
      ["Ctrl+Z", "Undo the last copy, delete or save"], ["Alt+↓ / Alt+↑ or F8 / Shift+F8", "Next / previous difference"],
      ["Click / Shift+click a line", "Select lines in a file tab (Shift+↑/↓ extends, Esc clears)"],
      ["Alt+→ / Alt+←", "File tab: copy the selected lines, the current difference or the selected XML change"],
      ["Ctrl+W", "Close the file tab"], ["Ctrl+F", "Find a name"], ["Esc", "Close a dialog or menu"]];
    modal("Keyboard shortcuts", `<div class="keys">${k.map(([a, b]) => `<span><kbd>${esc(a)}</kbd></span><span>${esc(b)}</span>`).join("")}</div>
      <p class="muted" style="margin-top:14px">Twinspect ${esc(S.info.version)} · settings and backups in ${esc(S.info.home)}</p>`);
  }

  // --------------------------------------------------------------------------------------------- start
  async function start() {
    setTheme(store.get("theme", ""));
    try { S.info = await api("version", {}, { quiet: true }); } catch (e) { return fail(e); }
    S.rules = Object.assign({}, S.info.rules, store.get("rules", {}));
    S.filter = store.get("filter", "all"); S.structure = store.get("structure", "tree");
    $("#b-compare").addEventListener("click", compare);
    ["#p-left", "#p-right"].forEach((s) => $(s).addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); compare(); } }));
    $("#b-pick-left").addEventListener("click", () => browse("left"));
    $("#b-pick-right").addEventListener("click", () => browse("right"));
    $("#b-swap").addEventListener("click", () => { const l = P.left, r = P.right; P.set(r, l); if (l && r) compare(); });
    $("#b-sessions").addEventListener("click", sessionsMenu);
    $("#b-history").addEventListener("click", historyDialog);
    $("#b-theme").addEventListener("click", toggleTheme);
    $("#b-help").addEventListener("click", helpDialog);
    document.addEventListener("keydown", globalKey);
    window.addEventListener("beforeunload", (e) => { if (S.tabs.some((t) => t.dirty)) { e.preventDefault(); e.returnValue = ""; } });
    const ping = () => api("ping", {}, { quiet: true }).catch(() => {});
    ping(); setInterval(ping, 15000);
    addTab({ id: "folders", kind: "folders", title: "Folders" });
    loadSessions().catch(() => {});
    const st = S.info.start || {};
    if (st.left || st.right) { P.set(st.left, st.right); if (st.left && st.right) compare(); }
  }
  function globalKey(e) {
    if (!$("#modal").hidden || !$("#menu").hidden) return;
    const t = activeTab();
    if (e.key === "F1") { e.preventDefault(); return helpDialog(); }
    if (e.key === "F5") { e.preventDefault(); return compare(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "w") { e.preventDefault(); if (t) closeTab(t.id); return; }
    if (t && VIEWS[t.kind].key) VIEWS[t.kind].key(t, e);
    if (e.defaultPrevented) return;
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); return undo(); }
  }

  return { $, $$, esc, api, toast, fail, status, modal, confirmBox, menu, store, S, P, VIEWS, addTab, activate, closeTab, drawTabs, activeTab,
    compare, openFiles, rulesDialog, saveSession, undo, on, emit, start, busy };
})();
