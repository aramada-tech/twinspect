/* Twinspect - three folders against their common ancestor (MRG-04): base, left and right, file by file. Each file
   says what the left and the right did since the base (added +, changed ~, deleted -) and its status: changed on one
   side, the same change on both, or a conflict (a text conflict says whether it merges cleanly). Double-click: a
   conflict opens the three-way merge (the result goes to the left file), any other change the file compare.
   "Bring the right's changes into the left" copies / deletes the right's one-sided changes and writes the clean
   merges; conflicts that need a person stay listed. Undo through History. */
"use strict";
const Folders3 = (() => {
  const { $, $$, esc, api, toast, fail, status, confirmBox, store } = Twin;
  const ST = { left: "left only", right: "right only", both: "same on both", conflict: "conflict", same: "unchanged" };
  const DID = { added: ["+", "added"], changed: ["~", "changed"], deleted: ["−", "deleted"], "": ["", ""] };
  const FILTERS = [["changes", "All changes"], ["conflict", "Conflicts"], ["left", "Left only"], ["right", "Right only"], ["both", "Same on both"], ["all", "Everything"]];
  const name = (p) => (p || "").replace(/[\\/]+$/, "").split(/[\\/]/).pop();
  const join = (root, rel) => root.replace(/[\\/]+$/, "") + (root.includes("\\") ? "\\" : "/") + (root.includes("\\") ? rel.replace(/\//g, "\\") : rel);

  async function load(t) {
    t.res = await api("compare3", { base: t.base, left: t.left, right: t.right, rules: Twin.S.rules }, { label: "Comparing three folders…" });
    t.loaded = true;
  }

  async function mount(t, el) {
    t.el = el;
    if (!t.loaded) {
      el.innerHTML = '<div class="empty-note"><span class="spin"></span>Comparing three folders…</div>';
      try { await load(t); } catch (e) { el.innerHTML = `<div class="empty-note">${esc(e.message)}</div>`; return fail(e); }
      if (!Twin.isShown(t)) return;
    }
    draw(t);
  }

  function shown(t) {
    const f = t.filter || "changes";
    return t.res.rows.filter((x) => f === "all" || (f === "changes" ? x.status !== "same" : x.status === f));
  }

  function draw(t) {
    const el = t.el, c = t.res.counts, f = t.filter || "changes";
    const bring = c.right + c.clean;
    const rows = shown(t);
    const did = (d) => d ? `<span class="f3-did d-${d}" title="${DID[d][1]}">${DID[d][0]}</span> ${DID[d][1]}` : '<span class="muted">-</span>';
    el.innerHTML = `<div class="toolbar">
        <div class="seg">${FILTERS.map(([k, l]) => `<button data-f="${k}" class="${f === k ? "on" : ""}">${l}${k !== "all" && k !== "changes" ? ` <em>${c[k]}</em>` : ""}</button>`).join("")}</div>
        <button id="f3-ref" class="icon" title="Compare again (F5)">⟳</button>
        <div class="grow"></div>
        <button id="f3-bring" class="${bring ? "primary" : ""}" ${bring ? "" : "disabled"} title="Copy or delete what only the right changed, and write the conflicts that merge cleanly, into the left folder">Bring the right's changes into the left (${bring})</button>
      </div>
      <div class="f3-heads"><span>Base · ${esc(t.base || "(none)")}</span><span>Left · ${esc(t.left)}</span><span>Right · ${esc(t.right)}</span></div>
      <div class="f3-list" tabindex="0"><table class="f3"><thead><tr><th>File</th><th>Status</th><th>Left</th><th>Right</th><th></th></tr></thead><tbody>
      ${rows.map((x, i) => `<tr class="f3-${x.status}" data-i="${i}"><td class="f3-rel" title="${esc(x.rel)}">${esc(x.rel)}</td><td><span class="f3-st">${ST[x.status]}</span></td><td>${did(x.left_did)}</td><td>${did(x.right_did)}</td>
        <td class="muted small">${x.status === "conflict" ? (x.text ? (x.clean ? "merges cleanly" : `${x.conflicts} conflict(s) inside - double-click to merge`) : "not text: choose a side") : ""}</td></tr>`).join("") ||
        `<tr><td colspan="5" class="empty-note">${f === "changes" ? "Nobody changed anything since the base." : "Nothing here."}</td></tr>`}
      </tbody></table></div>`;
    $$(".toolbar [data-f]", el).forEach((b) => b.onclick = () => { t.filter = b.dataset.f; draw(t); });
    $("#f3-ref", el).onclick = () => refresh(t);
    $("#f3-bring", el).onclick = () => bringRight(t);
    $$(".f3 tbody tr[data-i]", el).forEach((tr) => {
      tr.onclick = () => { $$(".f3 tr.sel", el).forEach((r) => r.classList.remove("sel")); tr.classList.add("sel"); };
      tr.ondblclick = () => openRow(t, rows[+tr.dataset.i]);
    });
    status(`${c.left} changed only left · ${c.right} only right · ${c.both} the same on both · <b${c.conflict ? ' style="color:var(--diff)"' : ""}>${c.conflict} conflict(s)</b> (${c.clean} merge cleanly) · ${c.same} unchanged`);
  }

  function openRow(t, x) {
    const L = join(t.left, x.rel), R = join(t.right, x.rel), B = t.base && x.base ? join(t.base, x.rel) : "";
    if (x.status === "conflict" && x.text) {
      return Twin.addTab({ id: "m:" + L, kind: "merge", title: "Merge " + name(x.rel), tip: `base ${B || "(none)"}\nleft ${L}\nright ${R}\nresult ${L}`, base: B, left: L, right: R, out: L });
    }
    if (x.left && x.right) return Twin.openFiles(L, R);
    if (x.status === "left" && x.left && B) return Twin.openFiles(B, L, name(x.rel) + " (base ↔ left)");
    if (x.status === "right" && x.right && B) return Twin.openFiles(B, R, name(x.rel) + " (base ↔ right)");
    toast("Only one side has this file: nothing to compare it with.");
  }

  async function refresh(t) {
    try { await load(t); draw(t); } catch (e) { fail(e); }
  }

  async function bringRight(t) {
    const c = t.res.counts, left = c.conflict - c.clean;
    const ok = await confirmBox("Bring the right's changes into the left?", `<p>Into <b>${esc(t.left)}</b>:</p><ul>
        <li>${c.right} file(s) only the right changed: copied (or deleted, when the right deleted them)</li>
        <li>${c.clean} conflict(s) that merge cleanly: written merged</li></ul>
      <p>${left ? `${left} conflict(s) need you and stay as they are: double-click each to merge.` : "No conflict needs you."} History > Undo puts everything back.</p>`, "Bring them in", "primary");
    if (!ok) return;
    try {
      const r = await api("bringright", { base: t.base, left: t.left, right: t.right, rules: Twin.S.rules }, { label: "Bringing the right's changes in…" });
      toast(`${r.copied} copied, ${r.deleted} deleted, ${r.merged} merged into the left` + (r.left_for_you.length ? ` · ${r.left_for_you.length} conflict(s) for you` : "."));
      await refresh(t);
    } catch (e) { fail(e); }
  }

  function key(t, e) {
    if (e.key === "F5") { e.preventDefault(); refresh(t); }
  }

  function open(m) {
    const s = Twin.newSession("folder");
    s.title = "Merge: " + name(m.left);
    Twin.P.set(m.left, m.right);
    Twin.addTab({ id: "m3:" + m.left, kind: "merge3dir", title: "Three folders", tip: `base ${m.base || "(none)"}\nleft ${m.left}\nright ${m.right}`, base: m.base || "", left: m.left, right: m.right });
  }

  Twin.VIEWS.merge3dir = { mount, unmount(t) { t.el = null; }, key };
  return { open };
})();
