/* Chemsta: offline chemistry course. Plain JS, no build step; runs from file:// in an Android WebView. */
(function () {
  "use strict";
  const A = window.APP;
  const CAT = A.catalog;
  const $ = (s, r = document) => r.querySelector(s);
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const bi = (o, tag = "span", cls = "") => `<${tag} class="en ${cls}">${esc(o.en || "")}</${tag}><${tag} class="hi ${cls}" lang="hi">${esc(o.hi || o.en || "")}</${tag}>`;
  const T = (en) => esc(en);  /* interface text is English only; the language switch changes lesson content */

  /* ---------- icons: one stroke family, 24 grid, 1.75 stroke ---------- */
  const P = {
    home: '<path d="M4 10.5 12 4l8 6.5V20h-5.5v-6h-5v6H4z"/>',
    grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="1"/><rect x="13.5" y="3.5" width="7" height="7" rx="1"/><rect x="3.5" y="13.5" width="7" height="7" rx="1"/><path d="M13.5 17h7M17 13.5v7"/>',
    search: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
    bookmark: '<path d="M6.5 3.5h11v17l-5.5-4-5.5 4z"/>',
    bookmarkOn: '<path d="M6.5 3.5h11v17l-5.5-4-5.5 4z" fill="currentColor"/>',
    chart: '<path d="M4 20h16M7 16v-5M12 16V6M17 16v-8"/>',
    back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    chev: '<path d="m9 6 6 6-6 6"/>',
    zoom: '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5M8 10.5h5M10.5 8v5"/>',
    plus: '<path d="M12 5v14M5 12h14"/>', minus: '<path d="M5 12h14"/>', close: '<path d="M6 6l12 12M18 6 6 18"/>',
    check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>', cross: '<path d="M7 7l10 10M17 7 7 17"/>',
    book: '<path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23"/><path d="M8 7.5h8"/>',
    quiz: '<rect x="4" y="3.5" width="16" height="17" rx="2"/><path d="M8 9h8M8 13h5M8 17h3"/>',
    list: '<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r=".9" fill="currentColor"/><circle cx="4.5" cy="12" r=".9" fill="currentColor"/><circle cx="4.5" cy="18" r=".9" fill="currentColor"/>',
    flask: '<path d="M9.5 3.5h5M10.5 3.5v6L5.2 18.2A1.9 1.9 0 0 0 6.8 21h10.4a1.9 1.9 0 0 0 1.6-2.8L13.5 9.5v-6"/><path d="M7.8 15h8.4"/>',
    play: '<path d="M8 5.5v13l10.5-6.5z"/>',
    redo: '<path d="M20 11a8 8 0 1 0-2.3 5.7M20 4v7h-7"/>'
  };
  const ic = n => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n]}</svg>`;
  document.querySelectorAll("[data-ic]").forEach(e => e.innerHTML = ic(e.dataset.ic));

  /* ---------- store ---------- */
  const KEY = "rasayan.v1";
  let S;
  try { S = JSON.parse(localStorage.getItem(KEY)) || {}; } catch (e) { S = {}; }
  if (!S || typeof S !== "object" || Array.isArray(S)) S = {};
  S = Object.assign({ lang: "en", theme: "system", size: "m", read: {}, q: {}, bm: {}, last: null }, S);
  S.vw = S.vw || {}; S.vbr = S.vbr || "all";
  ["read", "q", "bm", "vw"].forEach(k => { if (!S[k] || typeof S[k] !== "object" || Array.isArray(S[k])) S[k] = {}; });
  if (!["en", "hi"].includes(S.lang)) S.lang = "en";
  if (!["system", "light", "dark"].includes(S.theme)) S.theme = "system";
  if (!["s", "m", "l"].includes(S.size)) S.size = "m";
  if (!S.last || typeof S.last !== "object" || typeof S.last.cid !== "string" || typeof S.last.tid !== "string") S.last = null;
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} };

  /* ---------- catalog lookups ---------- */
  const ORDER = ["ORG", "SPC", "OMC", "INO"];
  CAT.branches.sort((a, b) => ORDER.indexOf(a.code) - ORDER.indexOf(b.code));
  const BLURB = { ORG: "Structure, mechanism and synthesis", SPC: "MS, IR, NMR, UV and laser methods", OMC: "Metal–carbon bonds and catalysis", INO: "Atoms, bonding, solids and the elements" };
  const BY = {};
  CAT.branches.forEach(b => b.ch.forEach(c => { c.b = b; BY[c.id] = c; }));
  const chProgress = c => {
    const tr = c.tp.filter(t => S.read[t.id]).length;
    const qc = Object.keys(S.q).filter(k => k.startsWith(c.id + "-") && S.q[k] === 1).length;
    return { tr, qc, m: Math.min(1, (tr / c.tp.length + Math.min(qc, c.nq) / Math.max(1, c.nq)) / 2) };
  };

  /* ---------- theme, size, language ---------- */
  const mq = matchMedia("(prefers-color-scheme: dark)");
  function applyLook() {
    const dark = S.theme === "dark" || (S.theme === "system" && mq.matches);
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    document.documentElement.dataset.size = S.size;
    const m = document.querySelector('meta[name=theme-color]'); if (m) m.content = dark ? "#0E1317" : "#E9EDF1";
    try { if (window.Android && Android.setDark) Android.setDark(dark); } catch (e) {}
  }
  mq.addEventListener && mq.addEventListener("change", applyLook);
  let inChapter = false;
  function setLang(l) {
    S.lang = l; save(); paintLang();
  }
  function paintLang() {
    const l = inChapter ? S.lang : "en";
    document.body.classList.toggle("lang-en", l === "en"); document.body.classList.toggle("lang-hi", l === "hi");
    document.documentElement.lang = l;
    document.querySelector(".seg").hidden = !inChapter;
    document.querySelectorAll(".seg button").forEach(b => b.setAttribute("aria-pressed", String(b.dataset.l === l)));
  }
  document.querySelectorAll(".seg button").forEach(b => b.addEventListener("click", () => setLang(b.dataset.l)));
  applyLook(); setLang(S.lang);

  /* ---------- chapter data loader (script tags work from file://) ---------- */
  const CH = {}, waiting = {};
  A.put = d => { CH[d.id] = d; (waiting[d.id] || []).forEach(f => f(d)); delete waiting[d.id]; };
  function loadCh(id) {
    if (CH[id]) return Promise.resolve(CH[id]);
    if (!BY[id]) return Promise.reject(new Error("unknown chapter " + id));
    return new Promise((res, rej) => {
      (waiting[id] = waiting[id] || []).push(res);
      if (waiting[id].length > 1) return;
      const s = document.createElement("script"); s.src = "data/ch/" + id + ".js"; s.onerror = () => rej(new Error("missing " + id));
      document.head.appendChild(s);
    });
  }
  function loadIndex() {
    if (A.index) return Promise.resolve(A.index);
    return new Promise(res => { const s = document.createElement("script"); s.src = "data/search.js"; s.onload = () => res(A.index || []); s.onerror = () => res([]); document.head.appendChild(s); });
  }

  /* ---------- shell ---------- */
  const view = $("#view"), bar = $("#appbar"), backBtn = $("#backBtn");
  backBtn.innerHTML = ic("back");
  backBtn.addEventListener("click", () => history.length > 1 ? history.back() : go("#/"));
  const go = h => { location.hash = h; };
  function shell({ title, back = false, tab = null, reading = false, actions = "", chap = false }) {
    inChapter = chap; paintLang();
    $("#barTitle").innerHTML = title;
    backBtn.hidden = !back;
    $("#barActions").innerHTML = actions;
    document.body.classList.toggle("reading", reading);
    try { if (window.Android && Android.setTabs) Android.setTabs(!reading); } catch (e) {}
    document.querySelectorAll(".tabs a").forEach(a => { if (a.dataset.tab === tab) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
    const rp = $(".readprog"); if (rp) rp.remove();
  }
  const brand = `<span class="brand"><svg class="brand-mark" viewBox="0 0 100 100" aria-hidden="true"> <defs><radialGradient id="bm-bg" cx="18%" cy="105%" r="130%"><stop offset="0" stop-color="#E64980"/><stop offset="0.3" stop-color="#9C36B5"/><stop offset="0.6" stop-color="#3B3FB0"/><stop offset="0.82" stop-color="#1E2C78"/><stop offset="1" stop-color="#0B1440"/></radialGradient> <radialGradient id="bm-shine" cx="30%" cy="0%" r="70%"><stop offset="0" stop-color="#fff" stop-opacity=".10"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient> <radialGradient id="bm-core" cx="50%" cy="50%" r="50%"><stop offset="0" stop-color="#0B1030" stop-opacity=".42"/><stop offset="1" stop-color="#0B1030" stop-opacity="0"/></radialGradient> <linearGradient id="bm-ring" x1="0" y1="0" x2="0.35" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset=".55" stop-color="#FFFFFF" stop-opacity=".92"/><stop offset="1" stop-color="#DDF7FF" stop-opacity=".62"/></linearGradient> <linearGradient id="bm-arom" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".18"/><stop offset="1" stop-color="#fff" stop-opacity=".55"/></linearGradient></defs> <rect width="100" height="100" rx="23" fill="url(#bm-bg)"/><rect width="100" height="100" rx="23" fill="url(#bm-shine)"/> <circle cx="47.5" cy="50" r="28" fill="url(#bm-core)"/> <circle cx="47.5" cy="50" r="11.5" fill="none" stroke="url(#bm-arom)" stroke-width="3.2"/> <path d="M59.50,29.22 L35.50,29.22 L23.50,50.00 L35.50,70.78 L59.50,70.78" fill="none" stroke="url(#bm-ring)" stroke-width="9.5" stroke-linecap="round" stroke-linejoin="round"/> <circle cx="74.50" cy="50" r="5.6" fill="#FFFFFF"/></svg><span>chemsta</span></span>`;
  addEventListener("scroll", () => { bar.classList.toggle("scrolled", scrollY > 4); const rp = $(".readprog"); if (rp) { const h = document.documentElement; rp.style.width = (100 * scrollY / Math.max(1, h.scrollHeight - innerHeight)) + "%"; } }, { passive: true });
  let snackT;
  function snack(en, hi) { const s = $("#snack"); s.innerHTML = T(en, hi || en); s.classList.add("on"); clearTimeout(snackT); snackT = setTimeout(() => s.classList.remove("on"), 2200); }

  const cellHTML = c => {
    const p = chProgress(c);
    return `<a class="cell b-${c.b.block}${p.m >= .999 ? " done" : ""}" style="--m:${p.m.toFixed(3)}" href="#/c/${c.id}" aria-label="${esc(c.id + " " + c.t.en)}">
      <span class="z">${c.n}</span><span class="sym">${esc(c.sym)}</span><span class="nm">${bi(c.t)}</span><span class="strip"><i></i></span></a>`;
  };
  const miniHTML = c => `<span class="mini b-${c.b.block}">${esc(c.sym)}</span>`;

  /* ---------- screens ---------- */
  const POS = {
    s: i => [1 + (i % 2), 1 + Math.floor(i / 2)],
    d: i => [3 + (i % 6), 6 + Math.floor(i / 6)],
    p: i => [9 + (i % 5), 2 + Math.floor(i / 5)],
    f: i => [3 + (i % 9), 11 + Math.floor(i / 9)]
  };
  function overview() {
    let cells = "", tot = 0, done = 0;
    CAT.branches.forEach(b => b.ch.forEach((c, i) => {
      const [x, y] = POS[b.block](i), m = chProgress(c).m; tot++; if (m >= .999) done++;
      cells += `<a class="pc b-${b.block}${m >= .999 ? " full" : ""}" style="grid-column:${x};grid-row:${y};--m:${m.toFixed(3)}" href="#/c/${c.id}" aria-label="${esc(c.id + " " + c.t.en)}"><i></i><span>${esc(c.sym)}</span></a>`;
    }));
    const leg = CAT.branches.map(b => `<a class="lg" href="#/b/${b.code}"><b class="legend b-${b.block}">${b.block}</b>${esc(b.t.en.replace(" chemistry", ""))}</a>`).join("");
    return `<section class="ptable-wrap" aria-label="Course table"><div class="ptable">${cells}<div class="pt-note" style="grid-column:3/9;grid-row:1/5"><b>${done}</b><span> of ${tot} cells filled</span><small>Each chapter is a cell. Read its topics and answer its questions to fill it.</small></div></div><div class="pt-legend">${leg}</div></section>`;
  }
  function rowHTML(c) {
    const p = chProgress(c), pct = Math.round(p.m * 100);
    return `<a class="crow b-${c.b.block}${p.m >= .999 ? " done" : ""}" href="#/c/${c.id}">
      <span class="ccell" style="--m:${p.m.toFixed(3)}"><span class="z">${c.n}</span><span class="sym">${esc(c.sym)}</span><i></i></span>
      <span class="cbody"><span class="ct">${esc(c.t.en)}</span><span class="cm">${c.tp.length} topics · ${c.nq} questions${pct ? ` · <b>${pct}%</b>` : ""}</span>
      <span class="cbar"><i style="width:${pct}%"></i></span></span><span class="chev">${ic("chev")}</span></a>`;
  }
  function home() {
    shell({ title: brand, tab: "chart" });
    const all = Object.values(BY), filled = all.filter(c => chProgress(c).m >= .999).length;
    let h = '<div class="wrap home">';
    if (S.last && BY[S.last.cid]) {
      const c = BY[S.last.cid], t = c.tp.find(x => x.id === S.last.tid) || c.tp[0], p = chProgress(c);
      h += `<a class="hero b-${c.b.block}" href="#/t/${c.id}/${t.id}">
        <span class="hero-k">Continue where you stopped</span>
        <span class="hero-row"><span class="hcell"><span class="z">${c.n}</span><span class="sym">${esc(c.sym)}</span></span>
        <span class="hero-t"><span class="hero-c">${esc(c.b.t.en)} · ${esc(c.t.en)}</span><span class="hero-n">${esc(t.t.en)}</span></span></span>
        <span class="hero-bar"><i style="width:${Math.round(p.m * 100)}%"></i></span><span class="hero-go">Resume ${ic("chev")}</span></a>`;
    } else {
      h += `<div class="hello"><h1>Chemistry, one cell at a time</h1><p>100 chapters for B.Sc., M.Sc., CSIR-NET, GATE and JAM, with figures, worked examples and exam-style questions. Choose a branch to begin.</p></div>`;
    }
    h += `<h2 class="sec-t">Branches</h2><div class="doors">`;
    CAT.branches.forEach(b => {
      const m = b.ch.reduce((x, c) => x + chProgress(c).m, 0) / b.ch.length, done = b.ch.filter(c => chProgress(c).m >= .999).length;
      h += `<a class="door d-${b.block}" href="#/b/${b.code}"><span class="door-art">${(window.ART || {})[b.code] || ""}</span>
        <span class="door-b">${b.block}</span><span class="door-t">${esc(b.t.en)}</span><span class="door-s">${esc(BLURB[b.code])}</span>
        <span class="door-m">${b.ch.length} chapters${done ? ` · ${done} complete` : ""}</span><span class="door-bar"><i style="width:${(m * 100).toFixed(1)}%"></i></span></a>`;
    });
    h += `</div><p class="foot">${filled} of 100 chapters complete · works offline</p></div>`;
    view.innerHTML = h;
  }
  function branch(code) {
    const b = CAT.branches.find(x => x.code === code); if (!b) return notFound();
    shell({ title: `<span class="tt">${esc(b.t.en)}</span>`, back: true, tab: "chart" });
    S.branch = code; save();
    const m = b.ch.reduce((x, c) => x + chProgress(c).m, 0) / b.ch.length, done = b.ch.filter(c => chProgress(c).m >= .999).length;
    view.innerHTML = `<div class="wrap"><header class="bhead d-${b.block}"><span class="door-art">${(window.ART || {})[b.code] || ""}</span>
        <span class="door-b">${b.block}</span><h1>${esc(b.t.en)}</h1><p>${esc(BLURB[b.code])}</p>
        <span class="door-m">${b.ch.length} chapters · ${done} complete · ${Math.round(m * 100)}% overall</span><span class="door-bar"><i style="width:${(m * 100).toFixed(1)}%"></i></span></header>
      <div class="sbox inline"><label><span class="ic">${ic("search")}</span><input id="cf" type="search" autocomplete="off" placeholder="Find a chapter in ${esc(b.t.en)}" aria-label="Find a chapter"></label></div>
      <div class="list rows b-${b.block}" id="crows">${b.ch.map(rowHTML).join("")}</div><p class="empty small" id="cnone" hidden>No chapter title matches.</p></div>`;
    const f = $("#cf");
    f.addEventListener("input", () => {
      const q = f.value.trim().toLowerCase(); let n = 0;
      view.querySelectorAll(".crow").forEach((r, i) => { const c = b.ch[i]; const hit = !q || (c.t.en + " " + c.sym + " " + c.id + " " + c.tp.map(t => t.t.en).join(" ")).toLowerCase().includes(q); r.hidden = !hit; if (hit) n++; });
      $("#cnone").hidden = n > 0;
    });
  }

  function chapter(id) {
    const c = BY[id]; if (!c) return notFound();
    const p = chProgress(c);
    shell({ title: `<span class="tt">${c.id}</span>`, back: true, tab: "chart", chap: true });
    const next = c.tp.find(t => !S.read[t.id]) || c.tp[0];
    const answered = Object.keys(S.q).filter(k => k.startsWith(c.id + "-")).length;
    let h = `<div class="wrap b-${c.b.block}"><div class="chead"><div class="bigcell"><span class="z">${c.n}</span><span class="sym">${esc(c.sym)}</span><span class="br">${esc(c.b.t.en)}</span></div>
      <div><a class="crumb" href="#/b/${c.b.code}" data-b="${c.b.code}">${esc(c.b.t.en)} · Chapter ${c.n} of ${c.b.ch.length}</a><h1>${bi(c.t)}</h1><div class="stats"><span><b>${c.tp.length}</b> ${T("topics", "topics")}</span><span><b>${c.nf}</b> ${T("figures", "चित्र")}</span><span><b>${c.nq}</b> ${T("questions", "प्रश्न")}</span></div>
      <div class="meter" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.round(p.m * 100)}"><i style="width:${(p.m * 100).toFixed(1)}%"></i></div>
      <div class="small muted">${T(`${p.tr}/${c.tp.length} topics read · ${p.qc}/${c.nq} answered correctly`, `${p.tr}/${c.tp.length} topics पढ़े · ${p.qc}/${c.nq} सही उत्तर`)}</div></div></div>
      <div class="row"><a class="btn filled" href="#/t/${c.id}/${next.id}">${ic("book")}${p.tr ? T("Continue", "जारी रखें") : T("Start reading", "पढ़ना शुरू करें")}</a>
      <a class="btn tonal" href="#/quiz/${c.id}">${ic("quiz")}${T(answered ? "Chapter quiz" : `Quiz · ${c.nq}`, answered ? "Chapter quiz" : `Quiz · ${c.nq}`)}</a></div>
      <h2 class="sec-h">${T("Topics", "Topics")}</h2><div class="list">`;
    h += `<a class="li" href="#/t/${c.id}/intro"><span class="n">i</span><span class="lt">${T("Introduction", "परिचय")}</span><span class="chev">${ic("chev")}</span></a>`;
    c.tp.forEach((t, i) => {
      const r = S.read[t.id];
      h += `<a class="li${r ? " read" : ""}" href="#/t/${c.id}/${t.id}"><span class="n">${r ? ic("check") : i + 1}</span><span class="lt">${bi(t.t)}<small>${t.nq} ${T(t.nq === 1 ? "practice question" : "practice questions", "practice प्रश्न")}${vidOf(c.id, t.id) ? ` · ${ic("play")}${mmss((vidOf(c.id, t.id).d[S.lang] || vidOf(c.id, t.id).d.en))}` : ""}</small></span><span class="chev">${ic("chev")}</span></a>`;
    });
    h += `</div><h2 class="sec-h">${T("More in this chapter", "इस chapter में और")}</h2><div class="list">
      <a class="li" href="#/t/${c.id}/summary"><span class="n">${ic("list")}</span><span class="lt">${T("Chapter summary", "Chapter सारांश")}</span><span class="chev">${ic("chev")}</span></a>
      <a class="li" href="#/t/${c.id}/apps"><span class="n">${ic("flask")}</span><span class="lt">${T("Where this chemistry is used", "यह chemistry कहाँ use होती है")}</span><span class="chev">${ic("chev")}</span></a>
      ${VID.ch[c.id] ? `<a class="li" href="#/videos/${c.id}"><span class="n">${ic("play")}</span><span class="lt">${T("Lesson videos (EN + हिंदी)", "Lesson videos (EN + हिंदी)")}<small>${((n) => n + (n === 1 ? " video" : " videos"))(Object.keys(VID.ch[c.id].t).length)}</small></span><span class="chev">${ic("chev")}</span></a>` : ""}</div>${pager(c)}</div>`;
    view.innerHTML = h;
    const cr = view.querySelector(".crumb"); if (cr) cr.addEventListener("click", () => { S.branch = cr.dataset.b; save(); });
    loadCh(id).then(d => {
      if (location.hash !== "#/c/" + id || !d.hero) return;
      const f = document.createElement("figure"); f.className = "cover";
      f.innerHTML = `<div class="figbox">${d.hero}<span class="zoomhint">${ic("zoom")}</span></div>`;
      const row = view.querySelector(".row"); row.after(f);
      f.querySelector(".figbox").addEventListener("click", () => openViewer(f.querySelector("svg")));
    }).catch(() => {});
  }

  function pager(c) {
    const arr = c.b.ch, i = arr.indexOf(c), pv = arr[i - 1], nx = arr[i + 1];
    const cell = x => `<span class="mini b-${x.b.block}">${esc(x.sym)}</span>`;
    return `<nav class="pager" aria-label="Other chapters">${pv ? `<a href="#/c/${pv.id}" class="pg prev">${cell(pv)}<span><small>Previous chapter</small>${esc(pv.t.en)}</span></a>` : "<span></span>"}${nx ? `<a href="#/c/${nx.id}" class="pg next"><span><small>Next chapter</small>${esc(nx.t.en)}</span>${cell(nx)}</a>` : "<span></span>"}</nav>`;
  }
  function skeleton() { view.innerHTML = '<div class="reader">' + '<div class="skeleton" style="width:60%"></div><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton" style="width:80%"></div>'.repeat(2) + "</div>"; }

  /* ---------- lesson videos (streamed; everything else is offline) ---------- */
  const VID = APP.videos || { base: "", ch: {} };
  function vidOf(cid, tid) { const v = VID.ch[cid]; return v && v.t[tid] ? { tag: v.tag, d: v.t[tid] } : null; }
  function mmss(s) { s = Math.round(s || 0); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); }
  function vidCard(cid, tid, title) {
    const v = vidOf(cid, tid); if (!v) return "";
    const d = l => mmss(v.d[l] || v.d.en);
    return `<div class="vcard" data-cid="${cid}" data-tid="${tid}"><button class="vstart" type="button" aria-label="Play the lesson video">
      <span class="vplay">${ic("play")}</span><span class="vtx"><b>${title ? title : T("Watch this topic")}</b>
      <small><span class="vl-en">Animated lesson · ${d("en")} · English narration</span><span class="vl-hi">Animated lesson · ${d("hi")} · Hindi narration</span></small></span></button>
      <p class="vnote small muted">Streams over the internet. The EN / हि switch at the top picks the narration.</p></div>`;
  }
  function wireVids(root) {
    root.querySelectorAll(".vcard").forEach(card => {
      const b = card.querySelector(".vstart");
      b.addEventListener("click", () => {
        const v = vidOf(card.dataset.cid, card.dataset.tid); if (!v) return;
        const lang = v.d[S.lang] ? S.lang : "en";
        const el = document.createElement("video");
        el.controls = true; el.playsInline = true; el.preload = "auto";
        el.setAttribute("controlslist", "nodownload");
        el.src = `${VID.base}/${v.tag}/${card.dataset.tid}_${lang}.mp4`;
        el.addEventListener("error", () => {
          card.innerHTML = `<div class="verr">${ic("play")}<span>${T("The video could not load. Check your internet connection and try again.", "Video load नहीं हुआ। Internet connection देखकर फिर कोशिश करें।")}</span><button class="btn tonal" type="button">${T("Try again", "फिर कोशिश करें")}</button></div>`;
          card.querySelector("button").addEventListener("click", () => { card.outerHTML = vidCard(card.dataset.cid, card.dataset.tid); wireVids(view); });
        });
        card.classList.add("on"); b.replaceWith(el);
        S.vw[card.dataset.tid] = Date.now(); S.vlast = { cid: card.dataset.cid, tid: card.dataset.tid }; save();
        const wk = document.querySelector(`.vih .n[data-tid="${card.dataset.tid}"]`); if (wk) { wk.classList.add("on"); wk.innerHTML = ic("check"); }
        const pr = el.play(); if (pr && pr.catch) pr.catch(() => {});
      });
    });
  }

  async function topic(id, tid) {
    const c = BY[id]; if (!c) return notFound();
    const isT = c.tp.some(t => t.id === tid);
    const bmKey = "t:" + tid;
    const bmBtn = isT ? `<button class="iconbtn" id="bmBtn" type="button" aria-pressed="${!!S.bm[bmKey]}" aria-label="Bookmark topic">${ic(S.bm[bmKey] ? "bookmarkOn" : "bookmark")}</button>` : "";
    shell({ title: `${miniHTML(c)}<span class="tt">${c.id}</span>`, back: true, reading: true, actions: bmBtn, chap: true });
    skeleton();
    let d; try { d = await loadCh(id); } catch (e) { return notFound(); }
    if (location.hash !== `#/t/${id}/${tid}`) return;
    let head, body, tail = "";
    const idx = c.tp.findIndex(t => t.id === tid);
    if (isT) {
      const t = d.topics[idx];
      const words = (t.html.replace(/<svg[\s\S]*?<\/svg>/g, "").replace(/<span class="hi"[\s\S]*?<\/span>|<p class="hi[\s\S]*?<\/p>/g, "").replace(/<[^>]+>/g, " ").match(/\S+/g) || []).length;
      head = `<div class="reader-h"><span class="mini b-${c.b.block}">${t.n}</span><span class="tn">Topic ${t.n} of ${c.tp.length} · about ${Math.max(2, Math.round(words / 170))} min · ${t.nfig} ${t.nfig === 1 ? "figure" : "figures"}</span></div><h1>${bi(t.t)}</h1>`;
      const vEnd = vidOf(c.id, tid) ? `<section class="vend"><h2>${ic("play")}${T("Watch the video lesson", "Video lesson देखें")}</h2><p class="small muted">${T("Finished reading? Watch the animated lesson for this topic to see it explained step by step.", "पढ़ना पूरा हुआ? इस topic का animated lesson देखें, step by step समझने के लिए।")}</p>${vidCard(c.id, tid, bi(t.t))}</section>` : "";
      body = vidCard(c.id, tid) + t.html + (t.rec ? `<section class="recap"><h2>${T("Concepts in this topic", "इस topic के concepts")}</h2>${t.rec}</section>` : "") + vEnd;
      const nx = c.tp[idx + 1];
      tail = `<div class="endbar">${t.nq ? `<a class="btn tonal" href="#/quiz/${c.id}/${tid}">${ic("quiz")}${T(`Practice · ${t.nq}`, `Practice · ${t.nq}`)}</a>` : ""}
        <button class="btn filled" type="button" id="doneBtn">${ic("check")}${nx ? T("Done · next topic", "पूरा · अगला topic") : T("Done · back to chapter", "पूरा · chapter पर लौटें")}</button></div>`;
      S.last = { cid: c.id, tid }; save();
    } else {
      const M = { intro: ["Introduction", "परिचय", d.intro], summary: ["Chapter summary", "Chapter सारांश", `<ol class="summ">${d.summ}</ol>`],
        apps: ["Where this chemistry is used", "यह chemistry कहाँ use होती है", `<div class="apps">${d.apps}</div>`],
        video: ["Lesson videos", "Lesson videos", `<p class="small muted">${T("One animated video per topic, narrated in English and Hindi.", "हर topic का एक animated video, English और Hindi में।")}</p>${c.tp.map((t, i) => vidCard(c.id, t.id, `${i + 1}. ${bi(t.t)}`)).join("")}`] }[tid];
      if (!M || (tid === "video" && !VID.ch[c.id])) return notFound();
      head = `<h1>${T(M[0], M[1])}</h1>`; body = M[2];
      if (tid === "intro") tail = `<div class="endbar"><a class="btn filled" href="#/t/${c.id}/${c.tp[0].id}">${T("Start topic 1", "Topic 1 शुरू करें")}</a></div>`;
    }
    view.innerHTML = `<div class="reader b-${c.b.block}">${head}<div class="content">${body}</div>${tail}<p class="small muted">${T("Original explanations, figures and questions. Syllabus mapped from ", "Original explanations, figures और questions. Syllabus स्रोत: ")}${d.src.replace(/<\/?i>/g, "")}.</p></div>`;
    document.body.insertAdjacentHTML("beforeend", `<div class="readprog b-${c.b.block}" style="background:var(--c)"></div>`);
    scrollTo(0, 0);
    wireVids(view);
    view.querySelectorAll(".figbox").forEach(f => { const sv = f.querySelector("svg"), vb = sv && sv.viewBox && sv.viewBox.baseVal; const wide = vb && vb.width > 1.6 * f.clientWidth; if (wide) f.classList.add("wide"); f.insertAdjacentHTML("beforeend", `<span class="zoomhint">${ic("zoom")}${wide ? "Tap to enlarge" : ""}</span>`); f.addEventListener("click", () => openViewer(f.querySelector("svg"))); f.setAttribute("role", "button"); f.setAttribute("tabindex", "0"); f.setAttribute("aria-label", "Open figure full screen"); });
    const db = $("#doneBtn");
    if (db) db.addEventListener("click", () => { S.read[tid] = Date.now(); const nx = c.tp[idx + 1]; if (nx) S.last = { cid: c.id, tid: nx.id }; save(); go(nx ? `#/t/${c.id}/${nx.id}` : `#/c/${c.id}`); });
    const bb = $("#bmBtn");
    if (bb) bb.addEventListener("click", () => {
      if (S.bm[bmKey]) { delete S.bm[bmKey]; snack("Bookmark removed", "Bookmark हटाया"); } else { S.bm[bmKey] = { k: "t", cid: c.id, id: tid, ts: Date.now() }; snack("Topic saved", "Topic सहेजा"); }
      save(); bb.setAttribute("aria-pressed", String(!!S.bm[bmKey])); bb.innerHTML = ic(S.bm[bmKey] ? "bookmarkOn" : "bookmark");
    });
  }

  /* ---------- figure viewer ---------- */
  let zoom = 1, vSvg = null;
  const vw = $("#viewer"), vb = $("#viewerBody");
  vw.querySelector('[data-z="-1"]').innerHTML = ic("minus"); vw.querySelector('[data-z="1"]').innerHTML = ic("plus"); $("#viewerClose").innerHTML = ic("close");
  function sizeViewer() { if (!vSvg) return; const base = Math.max(vb.clientWidth - 24, 320); vSvg.style.width = (base * zoom) + "px"; $("#viewerZ").textContent = Math.round(zoom * 100) + "%"; }
  function openViewer(svg) { if (!svg) return; vb.innerHTML = ""; vSvg = svg.cloneNode(true); vSvg.removeAttribute("style"); vb.appendChild(vSvg); zoom = 1; vw.hidden = false; sizeViewer(); history.pushState({ viewer: 1 }, ""); }
  function closeViewer() { vw.hidden = true; vb.innerHTML = ""; vSvg = null; }
  vw.querySelectorAll("[data-z]").forEach(b => b.addEventListener("click", () => { zoom = Math.min(4, Math.max(1, zoom + (+b.dataset.z) * 0.5)); sizeViewer(); }));
  $("#viewerClose").addEventListener("click", () => history.back());
  addEventListener("popstate", () => { if (!vw.hidden) closeViewer(); });

  /* ---------- quiz ---------- */
  let Z = null;
  function numOk(input, ans) {
    const v = parseFloat(String(input).replace(/,/g, "").replace(/\s/g, "").replace(/[×x]10\^?/i, "e"));
    const a = parseFloat(String(ans).replace(/\^/, "e").replace(/^10e/, "1e"));
    if (!isFinite(v) || !isFinite(a)) return String(input).trim() === String(ans).trim();
    const dec = (String(ans).split(".")[1] || "").length;
    const tol = dec ? Math.pow(10, -dec) * 1.01 : Math.max(0.5, Math.abs(a) * 0.005);
    return Math.abs(v - a) <= tol;
  }
  async function quiz(id, tid, single) {
    const scope = id === "mistakes" ? null : BY[id];
    if (id !== "mistakes" && !scope) return notFound();
    shell({ chap: true, title: id === "mistakes" ? `<span class="tt">${T("Review mistakes", "गलतियाँ दोहराएँ")}</span>` : `${miniHTML(scope)}<span class="tt">${T("Quiz", "Quiz")} · ${scope.id}</span>`, back: true, reading: true, chap: true });
    skeleton();
    let list = [];
    if (id === "mistakes") {
      const ids = Object.keys(S.q).filter(k => S.q[k] === 0);
      const chs = [...new Set(ids.map(k => k.slice(0, 6)))].filter(x => BY[x]);
      for (const c of chs) { const d = await loadCh(c); list.push(...d.q.filter(q => ids.includes(q.id)).map(q => Object.assign({ cid: c }, q))); }
    } else {
      let d; try { d = await loadCh(id); } catch (e) { return notFound(); }
      list = d.q.filter(q => (!tid || q.tp === tid) && (!single || q.id === single)).map(q => Object.assign({ cid: id }, q));
    }
    if (!list.length) {
      view.innerHTML = `<div class="wrap empty"><div class="ecell">${ic("check")}</div><h2>${T("No mistakes to review", "दोहराने के लिए कोई गलती नहीं")}</h2><p>${T("Questions you answer wrongly collect here so you can try them again.", "जिन प्रश्नों के उत्तर गलत होंगे वे यहाँ जमा होंगे।")}</p></div>`;
      return;
    }
    Z = { list, i: 0, res: list.map(() => null), key: location.hash };
    drawQ();
  }
  function drawQ() {
    const q = Z.list[Z.i], n = Z.list.length, r = Z.res[Z.i];
    const kind = { mcq: ["Multiple choice", "बहुविकल्पीय"], assertion_reason: ["Assertion–reason", "Assertion–reason"], numerical: ["Numerical", "Numerical"], descriptive: ["Explain", "व्याख्या"], mechanism: ["Mechanism", "Mechanism"] }[q.ty] || ["Question", "प्रश्न"];
    const bmKey = "q:" + q.id;
    const cells = n > 1 ? `<div class="qtop"><div class="qcells" aria-hidden="true">${Z.res.map((x, i) => `<i class="${i === Z.i ? "cur " : ""}${x === 1 ? "ok" : x === 0 ? "no" : x === 2 ? "sk" : ""}"></i>`).join("")}</div><span class="qcount">${Z.i + 1} / ${n}</span></div>` : "";
    let ans = "";
    if (q.o.length) {
      ans = `<ol class="opts${r != null ? " locked" : ""}">${q.o.map(o => `<li><button class="opt" type="button" data-k="${esc(o.k)}"><span class="k">${esc(o.k)}</span><span class="ot">${o.h}</span></button></li>`).join("")}</ol>`;
    } else if (q.ty === "numerical") {
      ans = `<div class="numin"><input id="numIn" inputmode="decimal" autocomplete="off" aria-label="Your answer" placeholder="Type your answer"><button class="btn filled" type="button" id="numGo">${T("Check", "जाँचें")}</button></div>`;
    } else {
      ans = `<p class="small muted">${T("Work it out, then open the model answer and mark yourself.", "हल करें, फिर model answer खोलकर खुद को mark करें।")}</p><button class="btn tonal" type="button" id="reveal">${T("Show model answer", "Model answer देखें")}</button>`;
    }
    const sol = `<details class="sol" id="sol"><summary>${T("Detailed answer", "विस्तृत उत्तर")}</summary><p class="ans">${T("Answer:", "उत्तर:")} ${esc(q.a)}</p><ol class="steps">${q.steps}</ol>${q.why ? `<div class="why"><b>${T("Why the other options are wrong", "बाकी options गलत क्यों")}</b>${q.why}</div>` : ""}${q.mis ? `<div class="mis"><b>${T("Common mistake", "आम गलती")}</b>${q.mis}</div>` : ""}</details>`;
    const last = Z.i === n - 1;
    view.innerHTML = `<div class="reader b-${BY[q.cid].b.block}">${cells}<article class="qcard"><div class="qmeta"><span class="tag">${T(kind[0], kind[1])}</span><span class="tag">L${q.lv}</span>${q.tags.map(t => `<span class="tag">${esc(t)}</span>`).join("")}<button class="iconbtn" id="qbm" type="button" style="margin-left:auto;width:40px;height:40px" aria-pressed="${!!S.bm[bmKey]}" aria-label="Save question">${ic(S.bm[bmKey] ? "bookmarkOn" : "bookmark")}</button></div>
      ${q.stem}${q.st}${ans}<div id="verdict"></div>${sol}</article>
      <div class="qnav"><button class="btn tonal" type="button" id="qPrev" ${Z.i ? "" : "disabled"}>${T("Previous", "पिछला")}</button><button class="btn filled" type="button" id="qNext">${last ? T("Finish", "समाप्त") : T("Next", "अगला")}</button></div></div>`;
    scrollTo(0, 0);
    const sol$ = $("#sol"), ver = $("#verdict");
    const verdict = ok => { ver.innerHTML = `<p class="verdict ${ok ? "ok" : "no"}">${ic(ok ? "check" : "cross")}${ok ? T("Correct", "सही") : T("Not quite", "सही नहीं")}</p>`; };
    const record = ok => { Z.res[Z.i] = ok ? 1 : 0; S.q[q.id] = ok ? 1 : 0; save(); };
    if (q.o.length) {
      const btns = view.querySelectorAll(".opt");
      const show = k => { btns.forEach(b => { if (b.dataset.k === q.a) b.classList.add("right"); else if (b.dataset.k === k) b.classList.add("wrong"); }); view.querySelector(".opts").classList.add("locked"); };
      if (r != null) { show(Z.pick && Z.pick[Z.i]); verdict(r === 1); }
      btns.forEach(b => b.addEventListener("click", () => {
        if (Z.res[Z.i] != null) return;
        const ok = b.dataset.k === q.a; (Z.pick = Z.pick || {})[Z.i] = b.dataset.k; record(ok); show(b.dataset.k); verdict(ok); sol$.open = true;
        drawCells();
      }));
    } else if (q.ty === "numerical") {
      const inp = $("#numIn"), goB = $("#numGo");
      const check = () => { if (!inp.value.trim()) { inp.focus(); return; } const ok = numOk(inp.value, q.a); if (Z.res[Z.i] == null) record(ok); inp.classList.toggle("right", ok); inp.classList.toggle("wrong", !ok); verdict(ok); sol$.open = true; drawCells(); };
      goB.addEventListener("click", check); inp.addEventListener("keydown", e => { if (e.key === "Enter") check(); });
      if (r != null) { inp.value = (Z.num || {})[Z.i] || ""; verdict(r === 1); }
      inp.addEventListener("input", () => { (Z.num = Z.num || {})[Z.i] = inp.value; });
    } else {
      $("#reveal").addEventListener("click", () => {
        sol$.open = true; $("#reveal").remove();
        ver.innerHTML = `<div class="selfmark"><button class="btn tonal" type="button" data-s="0">${T("Not yet", "अभी नहीं")}</button><button class="btn filled" type="button" data-s="1">${T("I got it", "सही था")}</button></div>`;
        ver.querySelectorAll("button").forEach(b => b.addEventListener("click", () => { record(b.dataset.s === "1"); verdict(b.dataset.s === "1"); drawCells(); }));
      });
      if (r != null) { $("#reveal") && $("#reveal").remove(); verdict(r === 1); sol$.open = true; }
    }
    $("#qbm").addEventListener("click", e => {
      const b = e.currentTarget;
      if (S.bm[bmKey]) { delete S.bm[bmKey]; snack("Removed from saved", "सहेजे से हटाया"); } else { S.bm[bmKey] = { k: "q", cid: q.cid, id: q.id, ts: Date.now() }; snack("Question saved", "प्रश्न सहेजा"); }
      save(); b.setAttribute("aria-pressed", String(!!S.bm[bmKey])); b.innerHTML = ic(S.bm[bmKey] ? "bookmarkOn" : "bookmark");
    });
    $("#qPrev").addEventListener("click", () => { Z.i--; drawQ(); });
    $("#qNext").addEventListener("click", () => { if (Z.res[Z.i] == null) Z.res[Z.i] = 2; if (last) return results(); Z.i++; drawQ(); });
  }
  function drawCells() { const qc = view.querySelector(".qcells"); if (!qc) return; [...qc.children].forEach((e, i) => { const x = Z.res[i]; e.className = (i === Z.i ? "cur " : "") + (x === 1 ? "ok" : x === 0 ? "no" : x === 2 ? "sk" : ""); }); }
  function results() {
    const n = Z.list.length, ok = Z.res.filter(x => x === 1).length, no = Z.res.filter(x => x === 0).length, sk = n - ok - no;
    const c = BY[Z.list[0].cid];
    view.innerHTML = `<div class="wrap b-${c.b.block}"><div class="score"><div class="bigcell"><span class="z">${T("score", "अंक")}</span><span class="sym">${ok}</span><span class="br">${T(`out of ${n}`, `${n} में से`)}</span></div>
      <h1>${ok === n ? T("Every answer right", "सभी उत्तर सही") : ok >= n * .7 ? T("Strong result", "बढ़िया परिणाम") : T("Keep practising", "अभ्यास जारी रखें")}</h1>
      <p class="muted">${T(`${ok} correct · ${no} wrong · ${sk} skipped`, `${ok} सही · ${no} गलत · ${sk} छोड़े`)}</p></div>
      <div class="row" style="justify-content:center">${no ? `<a class="btn filled" href="#/quiz/mistakes">${ic("redo")}${T("Review mistakes", "गलतियाँ दोहराएँ")}</a>` : ""}<button class="btn tonal" type="button" id="again">${T("Try again", "फिर से करें")}</button></div></div>`;
    $("#again").addEventListener("click", () => { Z.i = 0; Z.res = Z.list.map(() => null); Z.pick = {}; Z.num = {}; drawQ(); });
  }

  /* ---------- search ---------- */
  let sQuery = "";
  /* ---------- video section: every chapter's lesson videos ---------- */
  function vidStats(c) {
    const v = VID.ch[c.id]; if (!v) return null;
    const ids = c.tp.map(t => t.id).filter(id => v.t[id]);
    const sec = ids.reduce((x, id) => x + (v.t[id][S.lang] || v.t[id].en || 0), 0);
    return { n: ids.length, min: Math.round(sec / 60), w: ids.filter(id => S.vw[id]).length };
  }
  function videos() {
    shell({ title: `<span class="tt">${T("Videos", "Videos")}</span>`, tab: "videos" });
    const brs = CAT.branches.filter(b => b.ch.some(c => VID.ch[c.id]));
    if (!brs.some(b => b.code === S.vbr)) S.vbr = "all";
    const all = brs.reduce((x, b) => x.concat(b.ch.filter(c => VID.ch[c.id])), []);
    const st = all.map(vidStats), nv = st.reduce((x, v) => x + v.n, 0), nw = st.reduce((x, v) => x + v.w, 0), hrs = Math.round(st.reduce((x, v) => x + v.min, 0) / 60);
    let cont = "";
    const L = S.vlast && BY[S.vlast.cid] && VID.ch[S.vlast.cid] ? BY[S.vlast.cid] : null;
    if (L) {
      const ids = L.tp.filter(t => vidOf(L.id, t.id)), k = ids.findIndex(t => t.id === S.vlast.tid), nxt = ids.slice(k).find(t => !S.vw[t.id]) || ids[k] || ids[0];
      cont = `<a class="vgo" href="#/videos/${L.id}#v-${nxt.id}">${ic("play")}<span><small>${T("Continue watching", "देखना जारी रखें")}</small>${bi(nxt.t)}</span></a>`;
    }
    const chips = [["all", T("All", "सभी"), ""]].concat(brs.map(b => [b.code, esc(b.t.en.replace(" chemistry", "")), b.block]))
      .map(([k, l, bl]) => `<button type="button" class="vchip${bl ? " b-" + bl : ""}" data-k="${k}" aria-pressed="${S.vbr === k}">${bl ? "<i></i>" : ""}${l}</button>`).join("");
    view.innerHTML = `<div class="wrap"><section class="vhero"><h1>${T("Watch and learn", "देखें और सीखें")}</h1>
      <p>${T(`${nv} animated lessons across ${all.length} chapters, each narrated in English and Hindi.`, `${all.length} chapters में ${nv} animated lessons, हर एक English और Hindi में।`)}</p>
      <div class="vfacts"><span><b>${nv}</b>${T("lessons", "lessons")}</span><span><b>~${hrs} h</b>${T("of video", "video")}</span><span><b>${nw}</b>${T("watched", "देखे")}</span></div>${cont}</section>
      <div class="vchips" role="group" aria-label="Branch">${chips}</div>
      <div class="sbox inline"><label><span class="ic">${ic("search")}</span><input id="vf" type="search" autocomplete="off" placeholder="${T("Find a chapter or topic", "Chapter या topic खोजें")}" aria-label="Find a chapter"></label></div>
      <div class="list rows" id="vrows">${all.map((c, i) => { const v = st[i];
        return `<a class="crow vrow b-${c.b.block}${v.w === v.n ? " done" : ""}" href="#/videos/${c.id}"><span class="ccell" style="--m:${(v.w / v.n).toFixed(3)}"><span class="z">${c.n}</span><span class="sym">${esc(c.sym)}</span><i></i></span>
        <span class="cbody"><span class="ct">${bi(c.t)}</span><span class="cm">${v.n} ${T("lessons", "lessons")} · ${v.min} min${v.w ? ` · <b>${v.w}/${v.n} ${T("watched", "देखे")}</b>` : ""}</span>
        <span class="cbar"><i style="width:${Math.round(100 * v.w / v.n)}%"></i></span></span><span class="chev">${ic("chev")}</span></a>`; }).join("")}</div>
      <p class="empty small" id="vnone" hidden>${T("No chapter matches.", "कोई chapter नहीं मिला।")}</p></div>`;
    const f = $("#vf");
    const apply = () => {
      const q = f.value.trim().toLowerCase(); let n = 0;
      view.querySelectorAll(".vrow").forEach((r, i) => { const c = all[i];
        const hit = (S.vbr === "all" || c.b.code === S.vbr) && (!q || (c.t.en + " " + (c.t.hi || "") + " " + c.sym + " " + c.id + " " + c.tp.map(t => t.t.en).join(" ")).toLowerCase().includes(q));
        r.hidden = !hit; if (hit) n++; });
      $("#vnone").hidden = n > 0;
    };
    view.querySelectorAll(".vchip").forEach(b => b.addEventListener("click", () => {
      S.vbr = b.dataset.k; save(); view.querySelectorAll(".vchip").forEach(x => x.setAttribute("aria-pressed", String(x === b))); apply(); }));
    f.addEventListener("input", apply); apply();
    const sel = view.querySelector('.vchip[aria-pressed="true"]'); if (sel && sel.scrollIntoView) sel.scrollIntoView({ block: "nearest", inline: "center" });
  }
  function videoChapter(id) {
    const c = BY[id]; if (!c || !VID.ch[id]) return notFound();
    shell({ title: `${miniHTML(c)}<span class="tt">${c.id}</span>`, back: true, tab: "videos" });
    const st = vidStats(c);
    const withV = Object.values(BY).filter(x => VID.ch[x.id]).sort((a, b) => CAT.branches.indexOf(a.b) - CAT.branches.indexOf(b.b) || a.n - b.n);
    const i = withV.indexOf(c), pv = withV[i - 1], nx = withV[i + 1];
    const cell = x => `<span class="mini b-${x.b.block}">${esc(x.sym)}</span>`;
    view.innerHTML = `<div class="wrap b-${c.b.block}"><header class="bhead vbh d-${c.b.block}"><span class="door-art">${(window.ART || {})[c.b.code] || ""}</span>
        <span class="door-b">${esc(c.sym)}</span><h1>${bi(c.t)}</h1><p>${T(`Chapter ${c.n} · ${esc(c.b.t.en)}`, `Chapter ${c.n} · ${esc(c.b.t.en)}`)}</p>
        <span class="door-m">${T(`${st.n} lessons · ${st.min} min · ${st.w} watched`, `${st.n} lessons · ${st.min} min · ${st.w} देखे`)}</span><span class="door-bar"><i style="width:${(100 * st.w / st.n).toFixed(1)}%"></i></span></header>
      <div class="row"><a class="btn tonal" href="#/c/${c.id}">${ic("book")}${T("Read chapter", "Chapter पढ़ें")}</a><a class="btn tonal" href="#/quiz/${c.id}">${ic("quiz")}${T("Chapter quiz", "Chapter quiz")}</a></div>
      <p class="small muted vtip">${T("Watch in order to learn the whole chapter. Videos stream over the internet; the EN / हि switch picks the narration.", "पूरा chapter सीखने के लिए क्रम से देखें। Videos internet से चलते हैं; EN / हि switch से narration चुनें।")}</p>
      ${c.tp.map((t, k) => vidOf(c.id, t.id) ? `<section class="vitem" id="v-${t.id}"><div class="vih"><span class="n${S.vw[t.id] ? " on" : ""}" data-tid="${t.id}">${S.vw[t.id] ? ic("check") : k + 1}</span><span class="vit">${bi(t.t)}</span><a class="vread" href="#/t/${c.id}/${t.id}" aria-label="Read this topic">${ic("book")}</a></div>${vidCard(c.id, t.id, T(`Lesson ${k + 1} of ${c.tp.length}`, `Lesson ${k + 1} / ${c.tp.length}`))}</section>` : "").join("")}
      <nav class="pager" aria-label="Other chapters">${pv ? `<a href="#/videos/${pv.id}" class="pg prev">${cell(pv)}<span><small>${T("Previous chapter", "पिछला chapter")}</small>${esc(pv.t.en)}</span></a>` : "<span></span>"}${nx ? `<a href="#/videos/${nx.id}" class="pg next"><span><small>${T("Next chapter", "अगला chapter")}</small>${esc(nx.t.en)}</span>${cell(nx)}</a>` : "<span></span>"}</nav></div>`;
    wireVids(view);
    const tgt = location.hash.split("#v-")[1]; if (tgt) { const e = document.getElementById("v-" + tgt); if (e) setTimeout(() => e.scrollIntoView({ block: "start" }), 50); }
  }

  function search() {
    shell({ title: `<span class="tt">${T("Search", "खोजें")}</span>`, tab: "search" });
    view.innerHTML = `<div class="wrap"><div class="sbox"><label><span class="ic">${ic("search")}</span><input id="sq" type="search" enterkeyhint="search" autocomplete="off" aria-label="Search the course" placeholder="Topics, concepts, questions…" value="${esc(sQuery)}"></label></div><div id="sres"></div></div>`;
    const inp = $("#sq"), out = $("#sres");
    const empty = () => out.innerHTML = `<div class="empty"><div class="ecell">?</div><h2>${T("Search all 100 chapters", "सभी 100 chapters में खोजें")}</h2><p>${T("Try “Wittig”, “crystal field”, “NOE” or a Hindi word.", "“Wittig”, “crystal field”, “NOE” या कोई हिंदी शब्द आज़माएँ।")}</p></div>`;
    let t;
    const run = async () => {
      sQuery = inp.value; const q = sQuery.trim().toLowerCase();
      if (q.length < 2) return empty();
      out.innerHTML = '<div class="skeleton"></div><div class="skeleton"></div>';
      const idx = await loadIndex();
      const terms = q.split(/\s+/);
      const hits = [];
      for (const e of idx) {
        const hay = (e[3] + " " + e[4] + " " + e[5] + " " + e[1]).toLowerCase();
        if (terms.every(w => hay.includes(w))) { hits.push(e); if (hits.length > 300) break; }
      }
      if (!hits.length) { out.innerHTML = `<div class="empty"><div class="ecell">${ic("search")}</div><h2>${T("Nothing found", "कुछ नहीं मिला")}</h2><p>${T("Check the spelling or search a shorter word.", "spelling जाँचें या छोटा शब्द खोजें।")}</p></div>`; return; }
      const order = { h: 0, t: 1, c: 2, f: 3, q: 4 };
      hits.sort((a, b) => order[a[0]] - order[b[0]]);
      const lab = { h: ["Chapter", "Chapter"], t: ["Topic", "Topic"], c: ["Concept", "Concept"], f: ["Figure", "चित्र"], q: ["Question", "प्रश्न"] };
      const rx = terms.filter(w => w.length > 1).map(w => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"));
      const re = rx.length ? new RegExp("(" + rx.join("|") + ")", "ig") : null;
      const mark = s => { s = String(s || ""); if (!re) return esc(s); return s.split(re).map((part, i) => i % 2 ? `<mark>${esc(part)}</mark>` : esc(part)).join(""); };
      out.innerHTML = `<p class="small muted">${T(`${hits.length > 300 ? "300+" : hits.length} results`, `${hits.length > 300 ? "300+" : hits.length} परिणाम`)}</p><div class="list">` + hits.slice(0, 120).map(e => {
        const c = BY[e[1]]; const href = e[0] === "h" ? `#/c/${e[1]}` : e[0] === "q" ? `#/q1/${e[1]}/${e[2]}` : `#/t/${e[1]}/${e[2]}`;
        const title = e[3];
        return `<a class="li" href="${href}">${miniHTML(c)}<span class="lt">${mark(title)}${e[5] ? `<small>${mark(e[5])}</small>` : ""}<small class="kind">${T(lab[e[0]][0], lab[e[0]][1])} · ${e[1]}</small></span></a>`;
      }).join("") + "</div>";
    };
    inp.addEventListener("input", () => { clearTimeout(t); t = setTimeout(run, 180); });
    if (sQuery) run(); else empty();
    setTimeout(() => inp.focus({ preventScroll: true }), 60);
  }

  /* ---------- saved ---------- */
  async function saved() {
    shell({ title: `<span class="tt">${T("Saved", "सहेजे")}</span>`, tab: "saved" });
    const items = Object.entries(S.bm).sort((a, b) => b[1].ts - a[1].ts);
    const wrong = Object.keys(S.q).filter(k => S.q[k] === 0).length;
    let h = `<div class="wrap" style="padding-top:6px">`;
    h += `<a class="resume" href="#/quiz/mistakes" style="--c:var(--bad)"><span class="mini" style="--c:var(--bad);--ct:color-mix(in srgb,var(--bad) 12%,var(--surface))">${wrong}</span><span class="rt"><span class="rn">${T("Review mistakes", "गलतियाँ दोहराएँ")}</span><span class="rl">${wrong ? T(`${wrong} ${wrong === 1 ? "question" : "questions"} answered wrongly`, `${wrong} प्रश्न गलत`) : T("Nothing to review yet", "अभी कुछ नहीं")}</span></span><span class="chev">${ic("chev")}</span></a>`;
    if (!items.length) {
      h += `<div class="empty"><div class="ecell">${ic("bookmark")}</div><h2>${T("No saved topics or questions", "कोई topic या प्रश्न सहेजा नहीं")}</h2><p>${T("Tap the bookmark in a topic or question to keep it here for revision.", "Revision के लिए topic या प्रश्न में bookmark दबाएँ।")}</p></div>`;
      view.innerHTML = h + "</div>"; return;
    }
    const tops = items.filter(x => x[1].k === "t"), qs = items.filter(x => x[1].k === "q");
    if (tops.length) {
      h += `<h2 class="sec-h">${T("Topics", "Topics")}</h2><div class="list">` + tops.map(([k, v]) => { const c = BY[v.cid]; const t = c && c.tp.find(x => x.id === v.id); return t ? `<a class="li" href="#/t/${v.cid}/${v.id}">${miniHTML(c)}<span class="lt">${bi(t.t)}<small>${v.cid}</small></span><span class="chev">${ic("chev")}</span></a>` : ""; }).join("") + "</div>";
    }
    if (qs.length) {
      const chs = [...new Set(qs.map(x => x[1].cid))];
      await Promise.all(chs.map(loadCh));
      h += `<h2 class="sec-h">${T("Questions", "प्रश्न")}</h2><div class="list">` + qs.map(([k, v]) => { const d = CH[v.cid], q = d && d.q.find(x => x.id === v.id); if (!q) return ""; const tmp = document.createElement("div"); tmp.innerHTML = q.stem; const en = tmp.querySelector(".en"), hi = tmp.querySelector(".hi"); return `<a class="li" href="#/q1/${v.cid}/${v.id}">${miniHTML(BY[v.cid])}<span class="lt"><span class="en">${esc((en ? en.textContent : "").slice(0, 120))}</span><span class="hi">${esc((hi ? hi.textContent : "").slice(0, 120))}</span><small>${v.cid}</small></span><span class="chev">${ic("chev")}</span></a>`; }).join("") + "</div>";
    }
    if (location.hash === "#/saved") view.innerHTML = h + "</div>";
  }

  /* ---------- progress and settings ---------- */
  function progress() {
    shell({ title: `<span class="tt">${T("Progress", "प्रगति")}</span>`, tab: "progress" });
    const all = Object.values(BY);
    const tRead = Object.keys(S.read).length, tAll = all.reduce((s, c) => s + c.tp.length, 0);
    const qOk = Object.values(S.q).filter(x => x === 1).length, qAll = all.reduce((s, c) => s + c.nq, 0);
    const chDone = all.filter(c => chProgress(c).m >= .999).length;
    let h = `<div class="wrap">
      ${overview()}<div class="pstat"><div><b>${tRead}</b><span>${T(`of ${tAll} topics read`, `${tAll} में से topics पढ़े`)}</span></div><div><b>${qOk}</b><span>${T(`of ${qAll} questions right`, `${qAll} में से सही`)}</span></div><div><b>${Object.keys(S.vw).length}</b><span>${T("videos watched", "videos देखे")}</span></div><div><b>${Object.keys(S.bm).length}</b><span>${T("saved items", "सहेजे")}</span></div></div><div class="list">`;
    CAT.branches.forEach(b => {
      const m = b.ch.reduce((s, c) => s + chProgress(c).m, 0) / b.ch.length;
      h += `<div class="brow b-${b.block}"><span class="legend b-${b.block}" aria-hidden="true">${b.block}</span><div><div>${esc(b.t.en)}</div><div class="meter"><i style="width:${(m * 100).toFixed(1)}%"></i></div></div><span class="small muted">${Math.round(m * 100)}%</span></div>`;
    });
    h += `</div><h2 class="sec-h">${T("Settings", "Settings")}</h2><div class="list">
      <div class="setting"><span>${T("Chapter language", "")}<br><span class="small muted">${T("Lessons and questions; the rest of the app stays in English.", "")}</span></span><div class="choice" data-set="lang"><button type="button" data-v="en">English</button><button type="button" data-v="hi">Hindi</button></div></div>
      <div class="setting"><span>${T("Theme", "Theme")}</span><div class="choice" data-set="theme"><button type="button" data-v="system">${T("Auto", "Auto")}</button><button type="button" data-v="light">${T("Light", "Light")}</button><button type="button" data-v="dark">${T("Dark", "Dark")}</button></div></div>
      <div class="setting"><span>${T("Text size", "अक्षर का आकार")}</span><div class="choice" data-set="size"><button type="button" data-v="s" aria-label="Small">A−</button><button type="button" data-v="m" aria-label="Medium">A</button><button type="button" data-v="l" aria-label="Large">A+</button></div></div>
      <div class="setting"><span>${T("Reset all progress", "सारी प्रगति मिटाएँ")}<br><span class="small muted">${T("Clears read topics, answers and bookmarks.", "पढ़े topics, उत्तर और bookmarks मिटेंगे।")}</span></span><button class="btn text" type="button" id="resetBtn" style="color:var(--bad)">${T("Reset", "मिटाएँ")}</button></div></div>
      <p class="small muted">${T("Works fully offline. Progress is stored only on this phone.", "पूरी तरह offline चलता है। प्रगति केवल इसी फ़ोन में रहती है।")}</p></div>`;
    view.innerHTML = h;
    const sync = () => view.querySelectorAll(".choice").forEach(g => g.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", String(S[g.dataset.set] === b.dataset.v))));
    view.querySelectorAll(".choice button").forEach(b => b.addEventListener("click", () => { const k = b.parentElement.dataset.set; if (k === "lang") setLang(b.dataset.v); else { S[k] = b.dataset.v; save(); applyLook(); } sync(); }));
    sync();
    $("#resetBtn").addEventListener("click", () => {
      const d = $("#confirm"); $("#confirmText").innerHTML = T("Reset all progress, answers and bookmarks? This cannot be undone.", "सारी प्रगति, उत्तर और bookmarks मिटाएँ? यह वापस नहीं होगा।");
      d.querySelectorAll("button").forEach(b => b.onclick = () => { d.close(); if (b.value === "yes") { S.read = {}; S.q = {}; S.bm = {}; S.last = null; save(); progress(); snack("Progress reset", "प्रगति मिटाई"); } });
      d.showModal();
    });
  }

  function notFound() {
    shell({ title: brand, back: true });
    view.innerHTML = `<div class="wrap empty"><div class="ecell">?</div><h2>${T("This page is not in the course", "यह पेज course में नहीं है")}</h2><p><a href="#/">${T("Back to the chart", "चार्ट पर लौटें")}</a></p></div>`;
  }

  /* ---------- router ---------- */
  function route() {
    if (!vw.hidden) closeViewer();
    const h = location.hash.replace(/^#/, "") || "/";
    const p = h.split("/").filter(Boolean);
    try {
      if (!p.length) home();
      else if (p[0] === "b") branch(p[1]);
      else if (p[0] === "c") chapter(p[1]);
      else if (p[0] === "t") topic(p[1], p[2]);
      else if (p[0] === "quiz") quiz(p[1], p[2]);
      else if (p[0] === "q1") quiz(p[1], null, p[2]);
      else if (p[0] === "videos") p[1] ? videoChapter(p[1].split("#")[0]) : videos();
      else if (p[0] === "search") search();
      else if (p[0] === "saved") saved();
      else if (p[0] === "progress") progress();
      else notFound();
    } catch (e) { console.error(e); notFound(); }
    if (p[0] !== "t" && p[0] !== "quiz" && p[0] !== "q1") scrollTo(0, 0);
  }
  addEventListener("hashchange", route);
  route();
  /* called by the Android shell on the system Back key */
  A.back = () => { if (!vw.hidden) { history.back(); return true; } if ((location.hash || "#/") !== "#/") { history.back(); return true; } return false; };
})();
