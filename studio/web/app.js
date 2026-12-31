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
    sessions: [], sid: null,          // UI-14: each session has its own paths, folder state and tabs; S.tabs = the shown one's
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
        if (opts.collect && out === false) { done = false; return; }        // collect refused: stay open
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
  const live = (v) => { if (v != null) store.set("live", !!v); return store.get("live", true) !== false; };     // UI-25
  /** Unsaved files before they are closed: save them, drop the changes, or stay. True = go on and close. */
  async function askSave(tabs, title) {
    const dirty = tabs.filter((t) => t.dirty); if (!dirty.length) return true;
    if (dirty.some((t) => t.kind !== "file")) return confirmBox("Close without saving?", `<p>${dirty.map((t) => esc(t.title)).join(", ")} ${dirty.length > 1 ? "have" : "has"} changes that are not saved.</p>`, "Close without saving", "warn");
    const v = await modal(title || "Save before closing?", `<p>${dirty.map((t) => `<b>${esc(t.title)}</b> (${[t.dirtyL && "left", t.dirtyR && "right"].filter(Boolean).join(" and ")})`).join(", ")} ${dirty.length > 1 ? "have" : "has"} changes that are not saved.</p>`,
      [{ label: "Cancel", value: null }, { label: "Don't save", value: "drop", cls: "warn" }, { label: "Save", value: "save", cls: "primary" }]);
    if (v !== "save") return v === "drop";
    for (const t of dirty) if (!(await FileDiff.saveAll(t))) return false;                 // not written: nothing is closed
    return true;
  }
  async function closeTab(id) {
    const t = S.tabs.find((x) => x.id === id);
    if (!t || t.kind === "folders") return;
    if (!(await askSave([t]))) return;
    const i = S.tabs.indexOf(t);
    S.tabs.splice(i, 1);
    if (!S.tabs.length) return closeSession(S.sid, true);           // a file session's only tab
    if (S.active === id) { S.active = null; activate((S.tabs[i - 1] || S.tabs[0]).id); } else drawTabs();
  }

  // UI-21: right-click a tab - close it, the others, those to its right, the saved ones, all (as in VS Code)
  async function closeTabs(ids) {
    const go = S.tabs.filter((t) => ids.includes(t.id) && t.kind !== "folders" && !t.sheet);
    if (!go.length) return;
    if (!(await askSave(go))) return;
    const keep = S.tabs.filter((t) => !go.includes(t));
    if (!keep.length) return closeSession(S.sid, true);
    const at = S.tabs.findIndex((t) => t.id === S.active);
    const wasActive = !keep.some((t) => t.id === S.active);
    const before = S.tabs.slice(0, Math.max(0, at)).filter((t) => keep.includes(t));
    S.tabs.splice(0, S.tabs.length, ...keep);
    if (wasActive) { S.active = null; activate((before[before.length - 1] || keep[0]).id); } else drawTabs();
  }
  function tabMenu(id, x, y) {
    const i = S.tabs.findIndex((t) => t.id === id), t = S.tabs[i];
    const can = (t2) => t2.kind !== "folders" && !t2.sheet;
    const ids = (list) => list.filter(can).map((t2) => t2.id);
    const others = ids(S.tabs.filter((t2) => t2.id !== id)), right = ids(S.tabs.slice(i + 1));
    const saved = ids(S.tabs.filter((t2) => !t2.dirty)), all = ids(S.tabs);
    menu(x, y, [
      { label: "Close", key: "Ctrl+W", disabled: !t || !can(t), run: () => closeTabs([id]) },
      { label: "Close others", disabled: !others.length, run: () => closeTabs(others) },
      { label: "Close to the right", disabled: !right.length, run: () => closeTabs(right) },
      { label: "Close saved", disabled: !saved.length, run: () => closeTabs(saved) },
      { label: "Close all", disabled: !all.length, run: () => closeTabs(all) }]);
  }
  function sessionMenu(id, x, y) {
    const i = S.sessions.findIndex((s) => s.id === id);
    const others = S.sessions.filter((s) => s.id !== id).map((s) => s.id), right = S.sessions.slice(i + 1).map((s) => s.id);
    const many = async (list) => { for (const sid of list) await closeSession(sid); };
    menu(x, y, [
      { label: "Close the session", run: () => closeSession(id) },
      { label: "Close other sessions", disabled: !others.length, run: () => many(others) },
      { label: "Close sessions to the right", disabled: !right.length, run: () => many(right) },
      { label: "Close all sessions", run: () => many(S.sessions.map((s) => s.id)) }]);
  }

  // ---------------------------------------------------------------------------------------- sessions
  let sessN = 0;
  const curSession = () => S.sessions.find((s) => s.id === S.sid);
  const allTabs = () => S.sessions.flatMap((s) => s.tabs);
  const isShown = (t) => S.tabs.includes(t) && S.active === t.id;
  const baseName = (p) => String(p || "").split(/[\\/]/).filter(Boolean).pop() || "";
  function stash() {
    const s = curSession(); if (!s) return;
    const t = activeTab(); if (t && VIEWS[t.kind].unmount) VIEWS[t.kind].unmount(t);
    Object.assign(s, { tabs: S.tabs, active: S.active, left: P.left, right: P.right, filter: S.filter, structure: S.structure,
      search: S.search, alwaysFolders: S.alwaysFolders, F: Folders.state() });
  }
  function showSession(id) {
    if (S.sid === id) return;
    stash();
    const s = S.sessions.find((x) => x.id === id); if (!s) return;
    S.sid = id; S.tabs = s.tabs; S.active = null;
    $("#p-left").value = s.left; $("#p-right").value = s.right;
    S.filter = s.filter; S.structure = s.structure; S.search = s.search; S.alwaysFolders = s.alwaysFolders;
    Folders.use(s.F);
    const what = s.excel ? "Excel or CSV file" : s.kind === "file" ? "File" : "Folder or file";
    $("#p-left").placeholder = what + " on the left"; $("#p-right").placeholder = what + " on the right";
    activate(s.active || (s.tabs[0] && s.tabs[0].id));
    drawSessions();
  }
  function newSession(kind, left, right) {
    stash();
    const excel = kind === "excel";                       // a file session that starts with Excel files (UI-24)
    if (excel) kind = "file";
    const s = { id: "s" + (++sessN), kind: kind || "", excel, title: excel ? "New Excel compare" : kind === "file" ? "New file compare" : "New folder compare",
      tabs: [], active: null, left: left || "", right: right || "", filter: store.get("filter", "all"),
      structure: S.structure || "tree", search: "", alwaysFolders: !!S.alwaysFolders, F: Folders.fresh() };
    s.tabs.push(kind === "file" ? { id: "pick", kind: "pick", title: "Choose two files" } : { id: "folders", kind: "folders", title: "Folders" });
    s.active = s.tabs[0].id;
    S.sessions.push(s); S.sid = null; showSession(s.id);
    if (left && right) compare(); else $("#p-left").focus();
    return s;
  }
  async function closeSession(id, force) {
    const s = S.sessions.find((x) => x.id === id); if (!s) return;
    const tabs = s.id === S.sid ? S.tabs : s.tabs;
    if (!force && !(await askSave(tabs))) return;
    const i = S.sessions.indexOf(s);
    S.sessions.splice(i, 1);
    if (S.sid === id) {
      S.sid = null; S.tabs = []; S.active = null;
      if (!S.sessions.length) { newSession(); return; }
      showSession((S.sessions[i - 1] || S.sessions[0]).id);
    } else drawSessions();
  }
  const SESS_IC = {
    folder: '<svg width="14" height="12" viewBox="0 0 16 13"><path d="M1 2.2C1 1.5 1.5 1 2.2 1h3.6l1.6 1.6h6.4c.7 0 1.2.5 1.2 1.2v7.4c0 .7-.5 1.2-1.2 1.2H2.2C1.5 12.4 1 11.9 1 11.2z" fill="#e9b949" stroke="#8a6200" stroke-width=".8"/></svg>',
    book: '<svg width="13" height="13" viewBox="0 0 13 13"><rect x=".5" y=".5" width="12" height="12" rx="1.5" fill="#fff" stroke="#1f7a45"/><path d="M.5 4.5h12M.5 8.5h12M4.5 .5v12" stroke="#1f7a45"/></svg>',
    file: '<svg width="12" height="14" viewBox="0 0 12 14"><path d="M1.5.5h6l3 3v9.5H1.5z" fill="#fff" stroke="#4a5a74"/><path d="M3.5 7h5M3.5 9.5h5" stroke="#d23b2e"/></svg>' };
  function drawSessions() {
    const n = $("#sessions");
    n.innerHTML = S.sessions.map((s) => `<div class="tab sess${s.id === S.sid ? " on" : ""}" data-id="${esc(s.id)}" title="${esc(s.left && s.right ? s.left + "\n" + s.right : s.title)}" role="tab">` +
      `${SESS_IC[s.book || s.excel ? "book" : s.kind === "file" ? "file" : "folder"]}<span class="${(s.id === S.sid ? S.tabs : s.tabs).some((t) => t.dirty) ? "dirty" : ""}">${esc(s.title)}</span><button class="x" title="Close the session">✕</button></div>`).join("");
    $$(".tab", n).forEach((el) => {
      el.addEventListener("mousedown", (e) => { if (e.button === 1) { e.preventDefault(); closeSession(el.dataset.id); } });
      el.addEventListener("click", (e) => { if (e.target.closest(".x")) closeSession(el.dataset.id); else showSession(el.dataset.id); });
      el.addEventListener("contextmenu", (e) => { e.preventDefault(); sessionMenu(el.dataset.id, e.clientX, e.clientY); });
    });
    const s = curSession();
    $("#tabs").hidden = !s || (s.kind === "file" && !s.book);
  }
  function newSessionMenu(x, y) {
    menu(x, y, [{ label: "New folder compare", run: () => newSession("folder") }, { label: "New Excel compare", run: () => newSession("excel") }, { label: "New file compare", run: () => newSession("file") },
      { label: "Three-way merge…", run: () => MergeView.dialog() }]);
  }
  function drawTabs() {
    if (S.sid) drawSessions();
    const n = $("#tabs");
    n.innerHTML = S.tabs.map((t) => `<div class="tab${t.id === S.active ? " on" : ""}" data-id="${esc(t.id)}" title="${esc(t.tip || t.title)}" role="tab">` +
      `${t.sheet ? `<i class="sh-dot sh-${t.sheetSt}"></i>` : ""}<span class="${t.dirty ? "dirty" : ""}">${esc(t.title)}</span>${t.sheet && t.sheetN ? `<em class="sh-n">${t.sheetN}</em>` : ""}${t.kind === "folders" || t.sheet ? "" : '<button class="x" title="Close (Ctrl+W)">✕</button>'}</div>`).join("");
    $$(".tab", n).forEach((el) => {
      el.addEventListener("mousedown", (e) => { if (e.button === 1) { e.preventDefault(); closeTab(el.dataset.id); } });
      el.addEventListener("click", (e) => { if (e.target.classList.contains("x")) closeTab(el.dataset.id); else if (el.dataset.id !== S.active) activate(el.dataset.id); });
      el.addEventListener("contextmenu", (e) => { e.preventDefault(); tabMenu(el.dataset.id, e.clientX, e.clientY); });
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
    if (a.kind !== b.kind) return fail(new Error("One side is a folder and the other a file. Choose two folders or two files."));
    const s = curSession();
    if (a.kind === "file" && b.kind === "file") {
      api("remember", { left: l, right: r }, { quiet: true }).catch(() => {});             // Recent (UI-24)
      if (s && !Folders.hasResult() && s.kind !== "folder") {            // a new session given two files is a file session
        s.kind = "file"; s.title = fileTitle(l, r);
        const keep = S.tabs.filter((t) => t.kind === "file" && !t.sheet); s.book = false;
        S.tabs.length = 0; S.tabs.push(...keep);
      }
      if (BOOK_RE.test(l) && BOOK_RE.test(r) && s && s.kind === "file") return openBook(s, l, r);
      return openFiles(l, r);
    }
    if (s && s.kind === "file") { newSession("folder", l, r); return; }  // folders typed into a file session: a session of their own
    if (s) s.kind = "folder";
    activate("folders");
    await Folders.compare(l, r);
  }
  const BOOK_RE = /\.(xlsx|xlsm)$/i;
  // two Excel workbooks: the session is the workbook, each sheet a tab, like a folder of files (TBL-02)
  async function openBook(s, l, r) {
    let res;
    try { res = await api("workbook", { left: l, right: r, opts: { auto_key: true, ...store.get("tableOpts", {}) } }, { label: "Reading the sheets…" }); } catch (e) { return fail(e); }
    if (res.error) { toast(res.error, true); return openFiles(l, r); }
    s.book = true; s.title = fileTitle(l, r);
    const was = S.active;
    S.tabs.length = 0;
    for (const sh of res.sheets) {
      const c = sh.counts, n = c.diff + c.left_only + c.right_only;
      const what = sh.status === "same" ? "identical" : sh.status === "left_only" ? "only in the left workbook" : sh.status === "right_only" ? "only in the right workbook" : n + " row(s) differ";
      S.tabs.push({ id: "f:" + l + "|" + r + "#" + sh.name, kind: "file", title: sh.name, sheet: sh.name, sheetSt: sh.status, sheetN: n,
        tip: sh.name + ": " + what, left: l, right: r });
    }
    const first = S.tabs.find((t) => t.id === was) || S.tabs.find((t) => t.sheetSt !== "same") || S.tabs[0];
    S.active = null; activate(first.id);
  }
  const fileTitle = (l, r) => baseName(l) === baseName(r) || !baseName(r) ? baseName(l) : baseName(l) + " ↔ " + baseName(r);
  function openFiles(l, r, title, extra) {
    const name = (p) => (p || "").split(/[\\/]/).pop();
    const id = "f:" + l + "|" + r;
    const have = S.tabs.find((t) => t.id === id);
    if (have && extra && extra.goto) { have.goto = extra.goto; have.find = extra.find; if (have.loaded) { activate(id); return FileDiff.goto(have); } }
    addTab(Object.assign({ id, kind: "file", title: title || (name(l) === name(r) || !name(r) ? name(l) : name(l) + " ↔ " + name(r)) || name(r), tip: l + "\n" + r, left: l, right: r }, extra || {}));
  }

  /** A recent pair: in this session while it is still empty; files of a session in use get a session of their own. */
  function openRecent(l, r, kind) {
    const s = curSession(), fresh = s && (s.kind === "file" ? S.tabs.length === 1 && S.tabs[0].kind === "pick" : !Folders.hasResult());
    if (!fresh && kind && kind !== "folder") return newSession(kind === "table" ? "excel" : "file", l, r);
    P.set(l, r); compare();
  }
  /** Start page: the empty session becomes the chosen kind of compare. */
  function startAs(kind) {
    const old = curSession(), empty = old && !P.left && !P.right && old.kind !== "file" && !Folders.hasResult();
    newSession(kind);
    if (empty) closeSession(old.id, true);
  }

  async function browse(side) {
    const inp = side === "left" ? $("#p-left") : $("#p-right");
    const cs = curSession() || {}, kind = cs.excel ? "table" : cs.kind === "file" ? "file" : "folder", word = kind === "table" ? "Excel file" : kind;
    try {
      const r = await api("pick", { kind, start: inp.value || (side === "left" ? P.right : P.left), title: "Choose the " + side + " " + word }, { label: "Waiting for the " + word + " dialog…" });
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
      <label class="full">Ignore text matching <span class="muted">(regular expressions, one per line - dates, "generated on" headers, version stamps)</span></label>
      <textarea class="full" data-k="ignore_text" id="r-itext" style="min-height:40px;font-family:var(--code)">${esc((R.ignore_text || []).join("\n"))}</textarea>
      <div class="full rx-presets">Add: ${Object.entries((S.info && S.info.text_presets) || {}).map(([k, v]) => `<button type="button" class="ghost" data-rx="${esc(v[0])}" title="${esc(v[0])}">${esc(v[1])}</button>`).join(" ")}</div>
      <div class="full muted" style="margin-top:6px">XML and ARXML:</div>
      ${ck("xml_smart", "Compare XML by structure", "elements matched by SHORT-NAME, name or id; order and layout ignored")}
      <label class="full">XML attributes to ignore <span class="muted">(one per line, e.g. UUID)</span></label>
      <textarea class="full" data-k="xml_ignore_attrs" style="min-height:36px">${esc((R.xml_ignore_attrs || []).join("\n"))}</textarea>
      ${ck("minor_is_same", "Minor differences count as identical", "they are hidden under Differences")}
      ${ck("open_archives", "Open zip files as folders", ".zip .jar .whl …: what is inside is compared, read only")}
      <label class="full" style="margin-top:6px">Leave out these names <span class="muted">(one per line; * and ? allowed; a/b for a path)</span></label>
      <textarea class="full" data-k="excludes">${esc((R.excludes || []).join("\n"))}</textarea>
      <label class="full">Only these files <span class="muted">(empty = all; e.g. *.c, *.h, *.py; -name or !name leaves out; also the Filter box in the toolbar)</span></label>
      <textarea class="full" data-k="includes" style="min-height:44px">${esc((R.includes || []).join("\n"))}</textarea>
    </div>`;
  }
  function readRules(d) {
    const R = Object.assign({}, S.rules);
    $$("[data-k]", d).forEach((e) => {
      const k = e.dataset.k;
      if (e.type === "checkbox") R[k] = e.checked;
      else if (k === "excludes" || k === "includes" || k === "xml_ignore_attrs") R[k] = e.value.split(/[\n;,]/).map((x) => x.trim()).filter(Boolean);
      else if (k === "ignore_text") R[k] = e.value.split("\n").filter((x) => x.trim());
      else if (k === "time_tolerance") R[k] = Math.max(0, +e.value || 0);
      else R[k] = e.value;
    });
    return R;
  }
  // ------------------------------------------------------------------- files out: downloads, editor, folder
  function download(name, text, type = "text/plain") {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([text], { type }));
    a.download = name; document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
  }
  /** Open a file in the editor chosen under Tools > Editor (at a line when it takes one), else its own program. */
  async function editFile(path, line) {
    if (!path) return;
    try {
      const r = await api("edit", { path, line: line || null, editor: store.get("editor", "") }, { quiet: true });
      if (r.error) toast(r.error, true);
    } catch (e) { fail(e); }
  }
  async function revealFile(path) { if (path) try { await api("reveal", { path }, { quiet: true }); } catch (e) { fail(e); } }
  async function editorDialog() {
    const cur = store.get("editor", "");
    const ex = (v, l) => `<button type="button" class="ghost" data-ed="${esc(v)}">${esc(l)}</button>`;
    setTimeout(() => $$("#modal [data-ed]").forEach((b) => { b.onclick = () => { $("#ed-cmd").value = b.dataset.ed; }; }), 0);
    const nt = S.info.os === "nt";
    const v = await modal("Editor", `<div class="form">
      <label class="full">Program that opens files <span class="muted">(empty = each file's own program)</span></label>
      <input class="full" id="ed-cmd" spellcheck="false" style="font-family:var(--code)" value="${esc(cur)}" placeholder="e.g. code   or   C:\\Program Files\\Notepad++\\notepad++.exe">
      <div class="full rx-presets">Ready: ${ex("code", "VS Code")} ${ex(nt ? "C:\\Program Files\\Notepad++\\notepad++.exe" : "notepad++", "Notepad++")} ${ex("subl", "Sublime Text")} ${ex(nt ? "notepad" : "gedit", nt ? "Notepad" : "gedit")} ${ex("", "Own program")}</div>
      <p class="full muted">VS Code, Notepad++, Sublime, Vim, Emacs and JetBrains IDEs open at the line. Any other program: write the command with <code>{path}</code> and <code>{line}</code>, e.g. <code>myedit --line {line} "{path}"</code>.</p></div>`,
      [{ label: "Cancel", value: null }, { label: "Save", value: "save", cls: "primary" }], { wide: true, collect: (d, v) => v ? $("#ed-cmd", d).value.trim() : null });
    if (v == null) return;
    store.set("editor", v);
    toast(v ? "Files open in: " + v : "Files open in their own program.");
  }

  async function rulesDialog() {
    setTimeout(() => $$(".rx-presets button[data-rx]").forEach((b) => { b.onclick = () => {
      const ta = $("#r-itext"); const have = ta.value.split("\n").filter((x) => x.trim());
      if (!have.includes(b.dataset.rx)) ta.value = have.concat(b.dataset.rx).join("\n"); }; }), 0);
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
  const RECENT_KINDS = [["folder", "Recent folders"], ["table", "Recent Excel and tables"], ["file", "Recent files"]];
  async function sessionsMenu(ev) {
    const r = ev.currentTarget.getBoundingClientRect();          // before the await: currentTarget is gone after it
    let d;
    try { d = await loadSessions(); } catch (e) { return fail(e); }
    const items = [{ label: "Save this comparison as a session…", key: "Ctrl+S", run: saveSession, disabled: !(P.left && P.right) }, "-"];
    if (d.saved.length) items.push({ head: "Saved sessions" }, ...d.saved.slice(0, 15).map((s) => ({ label: s.name, run: () => openSession(s) })));
    for (const [k, head] of RECENT_KINDS) {
      const of = d.recent.filter((s) => (s.kind || "folder") === k).slice(0, 6);
      if (of.length) items.push({ head }, ...of.map((s) => ({ label: short(s.left) + "  ↔  " + short(s.right), run: () => openRecent(s.left, s.right, k) })));
    }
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
    const k = [["Enter (in a path)", "Compare"], ["F5", "Compare again / read the open file tab again"], ["Ctrl+F5", "Refresh everything: the folders and every file tab"], ["Ctrl+S", "Save the file (file tab) / save the session (folders)"],
      ["Double-click / Enter", "Open a file pair, or open / close a folder"], ["→ / ←", "Open / close a folder"],
      ["Ctrl+A", "Select all shown"], ["Ctrl+Shift+→ / ←", "Copy the selection to the right / left"], ["Delete", "Delete the selection (asks which side)"],
      ["Ctrl+Z", "Undo the last copy, delete or save"], ["Alt+↓ / Alt+↑ or F8 / Shift+F8", "Next / previous difference; at the last one, press again for the next file that differs"],
      ["PageUp / PageDown / Home / End", "File tab: scroll a page, to the top, to the end"],
      ["Click / Shift+click a line", "Select lines in a file tab (Shift+↑/↓ extends, Esc clears)"],
      ["Alt+→ / Alt+←", "File tab: copy the selected lines, the current difference or the selected XML change"],
      ["Alt+Z", "File tab: wrap long lines on / off"],
      ["Ctrl+W", "Close the file tab"], ["Ctrl+PgUp / Ctrl+PgDn", "Previous / next tab (in two Excel workbooks: the sheets)"], ["Ctrl+F", "Find a name (folders) / find in the files (file tab)"], ["F3 / Shift+F3", "File tab: next / previous match"], ["Ctrl+G", "File tab: go to a line"], ["Ctrl+E", "Open the file in your editor (Tools > Editor)"], ["Ctrl+Shift+L", "Folders: the file filter (e.g. *.c;*.h, -*.bak leaves out)"], ["Esc", "Close a dialog or menu"]];
    modal("Keyboard shortcuts", `<div class="keys">${k.map(([a, b]) => `<span><kbd>${esc(a)}</kbd></span><span>${esc(b)}</span>`).join("")}</div>
      <p class="muted" style="margin-top:14px">Twinspect ${esc(S.info.version)} · settings and backups in ${esc(S.info.home)}</p>`);
  }

  // ---------------------------------------------------------------------------------------- menu bar
  /* UI-15: Session, Actions, Edit, Search, View, Tools, Help. Each entry runs what a button or key already does;
     an entry that does not apply to the shown tab is greyed. */
  function menuItems(m) {
    const t = activeTab(), inFolders = !!(t && t.kind === "folders" && Folders.hasResult()), inFile = !!(t && t.kind === "file");
    const tick = (b) => (b ? "✓ " : "   ");
    const flt = (k, label) => ({ label: tick(S.filter === k) + label, disabled: !inFolders, run: () => Folders.setFilter(k) });
    const fileKey = (key, opts = {}) => () => VIEWS.file.key(t, new KeyboardEvent("keydown", Object.assign({ key, bubbles: true }, opts)));
    switch (m) {
      case "session": return [
        { label: "New folder compare", run: () => newSession("folder") },
        { label: "New Excel compare", run: () => newSession("excel") },
        { label: "New file compare", run: () => newSession("file") },
        { label: "Three-way merge…", run: () => MergeView.dialog() }, "-",
        { label: "Save this session…", key: "Ctrl+S", disabled: !(P.left && P.right), run: saveSession },
        { label: "Saved and recent sessions…", run: manageSessions }, "-",
        { label: "Close the tab", key: "Ctrl+W", disabled: !t || t.kind === "folders" || t.kind === "pick", run: () => closeTab(t.id) },
        { label: "Close the session", run: () => closeSession(S.sid) }];
      case "actions": return [
        { label: "Compare", key: "Enter", run: compare },
        { label: "Refresh", key: "F5", run: () => (inFile ? FileDiff.refresh(t) : compare()) },
        { label: "Refresh everything", key: "Ctrl+F5", run: () => FileDiff.refreshAll() }, "-",
        { label: "Copy to the right", key: inFolders ? "Ctrl+Shift+→" : "Alt+→", disabled: !inFolders && !inFile, run: inFolders ? () => Folders.copySel("lr") : fileKey("ArrowRight", { altKey: true }) },
        { label: "Copy to the left", key: inFolders ? "Ctrl+Shift+←" : "Alt+←", disabled: !inFolders && !inFile, run: inFolders ? () => Folders.copySel("rl") : fileKey("ArrowLeft", { altKey: true }) },
        { label: "Delete…", key: "Delete", disabled: !inFolders, run: () => Folders.deleteSel() },
        { label: "Sync the folders…", disabled: !inFolders, run: () => Folders.syncDialog() },
        { label: "Compare the selected files", key: "Enter", disabled: !inFolders, run: () => Folders.openSelected() }, "-",
        { label: "Swap the sides", run: () => $("#b-swap").click() }];
      case "edit": return [
        { label: "Undo the last copy, delete or save", key: "Ctrl+Z", run: () => undo() },
        { label: "History…", run: historyDialog }, "-",
        { label: "Select all shown", key: "Ctrl+A", disabled: !inFolders, run: () => Folders.selectWhere(() => true) },
        { label: "Select the differences", disabled: !inFolders, run: () => Folders.selectDiffs((n) => n.kind === "file" && Folders.fileMatch(n, "diffs_no_orphans"), "diffs_no_orphans") },
        { label: "Select the orphans", disabled: !inFolders, run: () => Folders.selectDiffs((n) => n.status === "left_only" || n.status === "right_only", "orphans") },
        { label: "Compare all selected", disabled: !inFolders, run: () => Folders.compareSelected() },
        { label: "Clear the selection", disabled: !inFolders, run: () => Folders.selectWhere(() => false) }];
      case "search": return [
        { label: "Find a name", key: "Ctrl+F", disabled: !inFolders, run: () => Folders.find() },
        { label: "Find text inside the files…", key: "Ctrl+Shift+F", disabled: !inFolders, run: () => Folders.findText() },
        { label: "File filter (which files are compared)…", key: "Ctrl+Shift+L", disabled: !inFolders, run: () => Folders.focusFilter() },
        { label: "Find in the files", key: "Ctrl+F", disabled: !inFile, run: fileKey("f", { ctrlKey: true }) },
        { label: "Find next", key: "F3", disabled: !inFile, run: fileKey("F3") },
        { label: "Find previous", key: "Shift+F3", disabled: !inFile, run: fileKey("F3", { shiftKey: true }) },
        { label: "Go to line…", key: "Ctrl+G", disabled: !inFile, run: fileKey("g", { ctrlKey: true }) },
        { label: "Next difference", key: "F8", disabled: !inFile, run: fileKey("F8") },
        { label: "Previous difference", key: "Shift+F8", disabled: !inFile, run: fileKey("F8", { shiftKey: true }) }];
      case "view": return [
        flt("all", "All"), flt("diffs", "Differences"), flt("same", "Identical"), flt("orphans", "One side only"),
        { label: "More filters…", disabled: !inFolders, run: () => { const b = $("#tb-diffs-dd"); if (b) b.click(); } }, "-",
        { label: tick(S.structure === "tree") + "Compare files and folder structure", disabled: !inFolders, run: () => Folders.setStructure("tree") },
        { label: tick(S.structure === "files") + "Only compare files", disabled: !inFolders, run: () => Folders.setStructure("files") },
        { label: tick(S.structure === "flat") + "Ignore folder structure", disabled: !inFolders, run: () => Folders.setStructure("flat") },
        { label: tick(S.alwaysFolders) + "Always show folders", disabled: !inFolders, run: () => Folders.toggleAlways() },
        { label: tick(S.showOut) + "Show left-out items (teal, not compared)", disabled: !inFolders, run: () => Folders.toggleShowOut() },
        { label: tick(S.rules && S.rules.minor_is_same) + "Minor differences count as identical", run: () => Folders.toggleMinor() }, "-",
        { label: "Expand all", disabled: !inFolders, run: () => Folders.expandAll(true) },
        { label: "Collapse all", disabled: !inFolders, run: () => Folders.expandAll(false) }, "-",
        { label: tick(live()) + "Keep live (read files again when they change on disk)", run: () => FileDiff.setLive(!live()) },
        { label: "Light / dark", run: toggleTheme }];
      case "tools": return [
        { label: "Rules…", run: async () => { if (await rulesDialog()) (inFile ? FileDiff.newRules(t) : Folders.hasResult() && Folders.refresh()); } },
        { label: "Report…", disabled: !inFolders, run: () => Folders.reportDialog() },
        { label: "Save as patch (unified diff)…", disabled: !inFolders && !inFile, run: () => (inFile ? FileDiff.savePatch(t) : Folders.savePatch()) },
        { label: "Editor (open files in)…", run: editorDialog },
        { label: "History (undo)…", run: historyDialog }];
      case "help": return [
        { label: "Keyboard shortcuts", key: "F1", run: helpDialog },
        { label: "About Twinspect", run: () => modal("About Twinspect", aboutHtml(S.info.version, S.info.home), null, { wide: true }) }];
      default: return [];
    }
  }
  let openMenu = null;
  on("compared", (d) => {
    const s = S.sessions.find((x) => x.F === d.state); if (!s) return;
    s.kind = "folder"; s.title = (baseName(d.left) || d.left) + " ↔ " + (baseName(d.right) || d.right);
    s.left = d.left; s.right = d.right; drawSessions();
  });
  function initMenubar() {
    $$("#menubar button").forEach((b) => {
      const show = () => { const r = b.getBoundingClientRect(); openMenu = b.dataset.m; $$("#menubar button").forEach((x) => x.classList.toggle("on", x === b));
        menu(r.left, r.bottom + 2, menuItems(b.dataset.m)); };
      b.addEventListener("click", (e) => { e.stopPropagation(); if (openMenu === b.dataset.m && !$("#menu").hidden) { $("#menu").hidden = true; openMenu = null; b.classList.remove("on"); } else show(); });
      b.addEventListener("mouseenter", () => { if (openMenu && !$("#menu").hidden && openMenu !== b.dataset.m) show(); });
    });
    new MutationObserver(() => { if ($("#menu").hidden) { openMenu = null; $$("#menubar button").forEach((x) => x.classList.remove("on")); } })
      .observe($("#menu"), { attributes: true, attributeFilter: ["hidden"] });
  }
  VIEWS.pick = { async mount(t, el) {
    const excel = (curSession() || {}).excel, what = excel ? "an Excel or CSV file" : "a file";
    const note = `<div class="empty-note">Choose ${what} on each side above and press <b>Compare</b> - or drop two files on the window. ${excel ? "Every sheet opens as a tab." : "The comparison opens in this session."}</div>`;
    el.innerHTML = note;
    let d; try { d = await loadSessions(); } catch (e) { return; }
    if (!isShown(t)) return;
    const of = d.recent.filter((s) => (excel ? s.kind === "table" : s.kind === "table" || s.kind === "file"));
    if (!of.length) return;
    el.innerHTML = `<div class="start"><div class="inner">${note}<h3>Recent</h3><div class="cards">${of.slice(0, 12).map(recentCard).join("")}</div></div></div>`;
    wireRecent(el);
  } };
  const recentCard = (s) => `<div class="card" data-l="${esc(s.left)}" data-r="${esc(s.right)}" data-k="${esc(s.kind || "folder")}" tabindex="0">
      <b>${SESS_IC[s.kind === "table" ? "book" : s.kind === "file" ? "file" : "folder"]} ${esc((baseName(s.left) || s.left) + "  ↔  " + (baseName(s.right) || s.right))}</b><div class="p l">${esc(s.left)}</div><div class="p r">${esc(s.right)}</div></div>`;
  function wireRecent(el) {
    $$(".card[data-k]", el).forEach((c) => { c.onclick = () => openRecent(c.dataset.l, c.dataset.r, c.dataset.k); c.onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); c.click(); } }; });
  }

  // --------------------------------------------------------------------------------------------- start
  /* ---- drop a folder or file from the file manager (UI-10). The page gets the name and the contents, never the
     path: the server finds the place by name and keeps it only if its contents match. Two at once = both sides. */
  const readAll = (dir) => new Promise((res) => { const r = dir.createReader(), all = [];
    const step = () => r.readEntries((b) => { if (!b.length || all.length > 5000) return res(all); all.push(...b); step(); }, () => res(all)); step(); });
  const fileOf = (en) => new Promise((res) => en.file(res, () => res(null)));
  async function fingerprint(en) {
    if (en.isFile) { const f = await fileOf(en); return { kind: "file", fp: f ? { size: f.size, mtime: f.lastModified } : {} }; }
    const kids = await readAll(en), children = [];
    for (const k of kids.slice(0, 30)) {
      if (k.isDirectory) children.push({ name: k.name, dir: true });
      else { const f = await fileOf(k); children.push({ name: k.name, dir: false, size: f ? f.size : null }); }
    }
    return { kind: "dir", fp: { children, count: kids.length > 5000 ? null : kids.length } };
  }
  async function whereIs(en) {
    const { kind, fp } = await fingerprint(en);
    const r = await api("locate", { name: en.name, kind, fp, near: [P.left, P.right] }, { label: "Looking for “" + en.name + "”…" });
    return r.found || [];
  }
  function choose(name, paths, x, y) {
    return new Promise((res) => { if (paths.length === 1) return res(paths[0]);
      menu(x, y, [{ head: "Several places hold “" + name + "” - which one?" }, ...paths.slice(0, 12).map((p) => ({ label: p, run: () => res(p) }))]); });
  }
  function dropZones(on) {
    let z = $("#dropzones");
    if (!on) { if (z) z.remove(); return; }
    if (z) return;
    z = document.createElement("div"); z.id = "dropzones";
    z.innerHTML = '<div class="dz" data-side="left">Drop for the <b>left</b> side</div><div class="dz" data-side="right">Drop for the <b>right</b> side</div>';
    document.body.appendChild(z);
  }
  function initDrop() {
    const isFiles = (e) => e.dataTransfer && [...e.dataTransfer.types].includes("Files");
    let depth = 0;
    window.addEventListener("dragenter", (e) => { if (!isFiles(e)) return; e.preventDefault(); depth++; dropZones(true); });
    window.addEventListener("dragleave", (e) => { if (!isFiles(e)) return; if (--depth <= 0) { depth = 0; dropZones(false); } });
    window.addEventListener("dragover", (e) => { if (!isFiles(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = "copy";
      const side = e.clientX < innerWidth / 2 ? "left" : "right";
      document.querySelectorAll("#dropzones .dz").forEach((d) => d.classList.toggle("on", d.dataset.side === side)); });
    window.addEventListener("drop", async (e) => {
      if (!isFiles(e)) return;
      e.preventDefault(); depth = 0; dropZones(false);
      const ents = [...e.dataTransfer.items].map((i) => i.webkitGetAsEntry && i.webkitGetAsEntry()).filter(Boolean).slice(0, 2);
      if (!ents.length) return;
      const x = e.clientX, y = e.clientY, side = x < innerWidth / 2 ? "left" : "right";
      try {
        const got = [];
        for (const en of ents) {
          const found = await whereIs(en);
          if (!found.length) return toast("Could not find where “" + en.name + "” is: a window is told a dropped item's name, never its path, and no folder near your recent comparisons holds the same contents. Paste the path, use Browse…, or drop the folders on Twinspect itself (its icon).", true);
          got.push(await choose(en.name, found, x, y));
        }
        if (got.length === 2) P.set(got[0], got[1]);
        else if (side === "left") P.set(got[0], null); else P.set(null, got[0]);
        $("#p-left").classList.remove("bad"); $("#p-right").classList.remove("bad");
        if (P.left && P.right) compare(); else toast("Now drop or choose the " + (P.left ? "right" : "left") + " side.");
      } catch (err) { fail(err); }
    });
  }
  async function start() {
    setTheme(store.get("theme", ""));
    try { S.info = await api("version", {}, { quiet: true }); } catch (e) { return fail(e); }
    S.rules = Object.assign({}, S.info.rules, store.get("rules", {}));
    // CMP-03 v2: a saved list that is the former default list becomes the new default list
    if (Array.isArray(S.rules.excludes) && S.rules.excludes.join("|") === S.info.old_default_excludes.join("|")) S.rules.excludes = S.info.rules.excludes.slice();
    S.filter = store.get("filter", "all"); S.structure = store.get("structure", "tree"); S.alwaysFolders = store.get("alwaysFolders", false);
    if (!["tree", "files", "flat"].includes(S.structure)) S.structure = "tree";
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
    initDrop();
    window.addEventListener("beforeunload", (e) => { if (allTabs().some((t) => t.dirty)) { e.preventDefault(); e.returnValue = ""; } });
    const PAGE = Math.random().toString(36).slice(2);
    const ping = () => api("ping", { page: PAGE }, { quiet: true }).catch(() => {});
    // closing the window ends the server in a few seconds, like a desktop program (UI-20)
    window.addEventListener("pagehide", () => { try { navigator.sendBeacon("/api/bye", new Blob([JSON.stringify({ page: PAGE, token: TOKEN })], { type: "text/plain" })); } catch (e) { /* closing */ } });
    ping(); setInterval(ping, 15000);
    initMenubar();
    $("#b-newsess").addEventListener("click", (e) => { const r = e.currentTarget.getBoundingClientRect(); newSessionMenu(r.left, r.bottom + 4); });
    if (!(S.info.start || {}).merge) newSession();          // a merge opens its own session
    loadSessions().catch(() => {});
    const st = S.info.start || {};
    if (st.merge) return st.merge.dirs ? Folders3.open(st.merge) : MergeView.open(st.merge);          // twinspect merge / git mergetool (MRG-03)
    if (st.left || st.right) { P.set(st.left, st.right); if (st.left && st.right) compare(); }
  }
  function globalKey(e) {
    if (!$("#modal").hidden || !$("#menu").hidden) return;
    const t = activeTab();
    if (e.key === "F1") { e.preventDefault(); return helpDialog(); }
    if (e.key === "F5" && (e.ctrlKey || e.shiftKey)) { e.preventDefault(); return FileDiff.refreshAll(); }
    if (e.key === "F5") { e.preventDefault(); return t && t.kind === "file" ? FileDiff.refresh(t) : compare(); }
    if (e.ctrlKey && (e.key === "PageUp" || e.key === "PageDown") && S.tabs.length > 1) {          // next / previous tab (sheet)
      e.preventDefault(); const i = S.tabs.findIndex((x) => x.id === S.active), k = (i + (e.key === "PageDown" ? 1 : -1) + S.tabs.length) % S.tabs.length;
      return activate(S.tabs[k].id);
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "w") { e.preventDefault(); if (t) closeTab(t.id); return; }
    if (t && VIEWS[t.kind].key) VIEWS[t.kind].key(t, e);
    if (e.defaultPrevented) return;
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && !/INPUT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); return undo(); }
  }

  return { $, $$, esc, api, toast, fail, status, modal, confirmBox, menu, store, S, P, VIEWS, addTab, activate, closeTab, drawTabs, activeTab,
    allTabs, isShown, newSession, showSession, closeSession,
    live, compare, startAs, recentCard, wireRecent, RECENT_KINDS, SESS_IC, openFiles, rulesDialog, saveSession, undo, on, emit, start, busy, download, editFile, revealFile, editorDialog };
})();
