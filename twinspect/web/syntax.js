/* Twinspect - light syntax colouring for C / C++, Python, JavaScript / JSON, CSS and HTML / XML.
   A line is coloured from the state the previous line ended in (block comments, triple-quoted strings). */
"use strict";
const Syntax = (() => {
  const words = (s) => new Set(s.split(/\s+/).filter(Boolean));
  const KW = {
    c: words(`auto break case char const continue default do double else enum extern float for goto if inline int long register restrict
      return short signed sizeof static struct switch typedef union unsigned void volatile while bool true false NULL nullptr class namespace
      template typename public private protected virtual override new delete this using operator try catch throw constexpr uint8 uint16 uint32
      uint64 sint8 sint16 sint32 sint64 boolean TRUE FALSE float32 float64 size_t uint8_t uint16_t uint32_t uint64_t int8_t int16_t int32_t int64_t`),
    py: words(`False None True and as assert async await break class continue def del elif else except finally for from global if import in is
      lambda nonlocal not or pass raise return try while with yield self print len range str int float list dict set tuple bool`),
    js: words(`break case catch class const continue debugger default delete do else export extends finally for function if import in instanceof
      let new return super switch this throw try typeof var void while with yield async await of null undefined true false NaN`),
    css: words(`important inherit initial unset none auto`),
  };
  const EXT = { c: "c", h: "c", cpp: "c", hpp: "c", cc: "c", cxx: "c", hxx: "c", ino: "c", cs: "c", java: "c",
    py: "py", pyw: "py", pyi: "py", js: "js", mjs: "js", cjs: "js", ts: "js", tsx: "js", jsx: "js", json: "js",
    css: "css", scss: "css", less: "css", html: "html", htm: "html", xml: "html", arxml: "html", xsd: "html", svg: "html", vue: "html", xhtml: "html" };
  function lang(path) { const m = /\.([A-Za-z0-9]+)$/.exec(path || ""); return m ? EXT[m[1].toLowerCase()] || "" : ""; }

  // state: 0 normal, 1 /* */ comment, 2 """ string, 3 ''' string, 4 <!-- --> comment
  function scan(s, lg, state) {
    const cls = new Array(s.length).fill("");
    const put = (a, b, c) => { for (let k = a; k < b && k < s.length; k++) cls[k] = c; };
    let i = 0;
    const endOf = (tok, from) => { const j = s.indexOf(tok, from); return j < 0 ? -1 : j + tok.length; };
    // carry-over states
    if (state === 1 || state === 4) {
      const j = endOf(state === 1 ? "*/" : "-->", 0);
      if (j < 0) { put(0, s.length, "sx-com"); return { cls, end: state }; }
      put(0, j, "sx-com"); i = j; state = 0;
    } else if (state === 2 || state === 3) {
      const j = endOf(state === 2 ? '"""' : "'''", 0);
      if (j < 0) { put(0, s.length, "sx-str"); return { cls, end: state }; }
      put(0, j, "sx-str"); i = j; state = 0;
    }
    if (!lg) return { cls, end: 0 };
    if (lg === "html") return scanHtml(s, cls, put, i);
    if (lg === "c" && /^\s*#\s*\w+/.test(s) && i === 0) {
      const m = /^\s*#\s*\w+/.exec(s); put(0, m[0].length, "sx-pp"); i = m[0].length;
    }
    const kw = KW[lg] || KW.c;
    while (i < s.length) {
      const ch = s[i], rest = s.slice(i, i + 3);
      if ((lg === "c" || lg === "js" || lg === "css") && s.startsWith("/*", i)) {
        const j = endOf("*/", i + 2);
        if (j < 0) { put(i, s.length, "sx-com"); return { cls, end: 1 }; }
        put(i, j, "sx-com"); i = j; continue;
      }
      if ((lg === "c" || lg === "js") && s.startsWith("//", i)) { put(i, s.length, "sx-com"); break; }
      if (lg === "py" && ch === "#") { put(i, s.length, "sx-com"); break; }
      if (lg === "py" && (rest === '"""' || rest === "'''")) {
        const j = endOf(rest, i + 3);
        if (j < 0) { put(i, s.length, "sx-str"); return { cls, end: rest === '"""' ? 2 : 3 }; }
        put(i, j, "sx-str"); i = j; continue;
      }
      if (ch === '"' || ch === "'" || (ch === "`" && lg === "js")) {
        let j = i + 1;
        while (j < s.length && s[j] !== ch) { if (s[j] === "\\") j++; j++; }
        put(i, j + 1, "sx-str"); i = j + 1; continue;
      }
      if (/[0-9]/.test(ch) && (i === 0 || !/[\w$]/.test(s[i - 1]))) {
        const m = /^(0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)[uUlLfF]*/.exec(s.slice(i));
        if (m) { put(i, i + m[0].length, "sx-num"); i += m[0].length; continue; }
      }
      if (/[A-Za-z_$@]/.test(ch)) {
        const m = /^[@A-Za-z_$][\w$]*/.exec(s.slice(i));
        if (lg === "py" && ch === "@") { put(i, i + m[0].length, "sx-pp"); }
        else if (kw.has(m[0])) put(i, i + m[0].length, "sx-kw");
        i += m[0].length; continue;
      }
      i++;
    }
    return { cls, end: 0 };
  }
  function scanHtml(s, cls, put, i) {
    while (i < s.length) {
      if (s.startsWith("<!--", i)) {
        const j = s.indexOf("-->", i + 4);
        if (j < 0) { put(i, s.length, "sx-com"); return { cls, end: 4 }; }
        put(i, j + 3, "sx-com"); i = j + 3; continue;
      }
      if (s[i] === "<") {
        const m = /^<\/?[\w:.-]+|^<[!?][\w-]*/.exec(s.slice(i));
        if (m) {
          put(i, i + m[0].length, "sx-tag"); i += m[0].length;
          while (i < s.length && s[i] !== ">") {
            if (s[i] === '"' || s[i] === "'") { const q = s[i]; let j = s.indexOf(q, i + 1); j = j < 0 ? s.length : j + 1; put(i, j, "sx-str"); i = j; continue; }
            const a = /^[\w:.-]+/.exec(s.slice(i));
            if (a) { put(i, i + a[0].length, "sx-attr"); i += a[0].length; continue; }
            i++;
          }
          if (i < s.length) { put(i, i + 1, "sx-tag"); i++; }
          continue;
        }
      }
      if (s[i] === "&") { const m = /^&[#\w]+;/.exec(s.slice(i)); if (m) { put(i, i + m[0].length, "sx-num"); i += m[0].length; continue; } }
      i++;
    }
    return { cls, end: 0 };
  }

  /** start state of each line */
  function states(lines, lg) {
    const out = new Array(lines.length);
    let st = 0;
    for (let k = 0; k < lines.length; k++) { out[k] = st; st = lg || st ? scan(lines[k], lg, st).end : 0; }
    return out;
  }

  const ESC = { "&": "&amp;", "<": "&lt;", ">": "&gt;" };
  const MAXCOL = 4000;
  /** html for one line: colours + changed words (spans = [[a,b],...], marked red) and inside them the exact
     letters that differ (strong, bold); ws = show the indentation (· a space, → a tab). A mark that holds only
     spaces (a changed indent) gets the class w. */
  function render(s, lg, state, spans, ws, strong) {
    let line = s.length > MAXCOL ? s.slice(0, MAXCOL) : s;
    const { cls } = scan(line, lg, state);
    const mark = new Array(line.length).fill(false);
    (spans || []).forEach(([a, b]) => { for (let k = a; k < b && k < line.length; k++) mark[k] = true; });
    const bold = new Array(line.length).fill(false);
    (strong || []).forEach(([a, b]) => { for (let k = a; k < b && k < line.length; k++) bold[k] = mark[k]; });
    const lead = line.trim() ? line.length - line.replace(/^[ \t]+/, "").length : 0;
    let out = "", k = 0;
    while (k < line.length) {
      const c = cls[k], m = mark[k], bd = bold[k];
      let j = k;
      let txt = "";
      let blank = true;
      while (j < line.length && cls[j] === c && mark[j] === m && bold[j] === bd) {
        const x = line[j];
        if (x !== " " && x !== "\t") blank = false;
        txt += ws && j < lead ? (x === "\t" ? '<span class="ws-t">\t</span>' : '<span class="ws-s"> </span>') : ESC[x] || x;
        j++;
      }
      let h = c ? `<span class="${c}">${txt}</span>` : txt;
      if (bd) h = `<b>${h}</b>`;
      if (m) h = blank ? `<mark class="w">${h}</mark>` : `<mark>${h}</mark>`;
      out += h; k = j;
    }
    if (s.length > MAXCOL) out += `<span class="sx-com"> … (${s.length - MAXCOL} more characters)</span>`;
    return out;
  }
  return { lang, states, render };
})();
