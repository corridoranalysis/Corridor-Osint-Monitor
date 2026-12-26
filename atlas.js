// Corridor Analysis: the Atlas, a map-first monitor.
// Needs scoring.js, regions.js, notes.js and site.js (loaded before this file).
// The map library (MapLibre GL JS 5.24.2, single-file build) is hosted in the vendor/ folder of this site.
const TABS = ["overview", "feed", "notes"];
const $ = id => document.getElementById(id);

const S = { data: null, notes: [], scope: "focus", sub: "", tab: "overview", sel: null, win: 72,
  layers: { countries: true, seas: true, choke: true, high: false, seamarks: false }, base: "light",
  q: "", fCountry: "", fSea: "", fTheme: "", fSource: "", fHigh: false, feedN: 30 };
let SC = null, MAP = null, MAPLIB = null, MARKERS = {}, MAP_LOADING = false, BASEMAP_READY = false;

// ---------- state in the address bar ----------
function parseHash() {      // "#sub=Levant&tab=feed" (the older "#map&sub=..." form still works)
  const out = {};
  location.hash.replace(/^#/, "").split("&").forEach((p, i) => {
    if (!p) return;
    const k = p.indexOf("=");
    if (k > 0) out[p.slice(0, k)] = decodeURIComponent(p.slice(k + 1));
    else if (i === 0) { if (p === "map") out.tab = "overview"; else if (p === "monitor") out.tab = "feed"; else if (p === "subscribe") out.subscribe = "1"; }
  });
  return out;
}
function writeHash() {
  const p = [];
  if (S.tab !== "overview") p.push("tab=" + S.tab);
  if (S.scope !== "focus") p.push("scope=" + S.scope);
  if (S.sub) p.push("sub=" + encodeURIComponent(S.sub));
  if (S.sel) p.push((S.sel.type === "sea" ? "sea=" : "country=") + encodeURIComponent(S.sel.name));
  const h = p.length ? "#" + p.join("&") : "";
  if (h !== location.hash) history.replaceState(null, "", location.pathname + location.search + h);
}
function applyHash() {
  const p = parseHash();
  if (["focus", "context", "all"].includes(p.scope)) S.scope = p.scope;
  if (p.sub && SUBREGIONS[p.sub]) { S.sub = p.sub; S.scope = "focus"; }
  if (TABS.includes(p.tab)) S.tab = p.tab;
  if (p.layers) {
    const w = p.layers.split(",");
    S.layers.countries = w.includes("countries"); S.layers.seas = w.includes("seas");
    S.layers.choke = w.includes("choke") || w.includes("chokepoints"); S.layers.high = w.includes("high"); S.layers.seamarks = w.includes("seamarks");
  }
  if (p.country) S.sel = { type: "country", name: p.country };
  else if (p.sea) S.sel = { type: "sea", name: p.sea };
  return p;
}

// ---------- data for the current view ----------
function scoped() {
  return S.data.items.filter(i => {
    if (S.scope === "focus") { if (!i.focus) return false; const s = SUBREGIONS[S.sub]; return !s || inSubOf(i, s); }
    return S.scope === "all" || !i.focus;
  });
}
function ageH(i) { return (Date.now() - new Date(i.ts || i.fetched_at)) / 36e5; }

function compute() {
  const now = Date.now(), meta = S.data.meta || {}, home = meta.source_home || {};
  const all = scoped(), items = all.filter(i => ageH(i) <= S.win);
  const fc = new Set((meta.focus || {}).countries || []), sub = SUBREGIONS[S.sub];
  const kc = S.scope === "focus" && fc.size ? (sub ? (c => sub.countries.includes(c)) : (c => fc.has(c))) : null;
  const ks = S.scope === "focus" && sub ? (x => sub.seas.includes(x)) : null;
  SC = { now, all, items, kc, ks,
    c: computeThreat(items, now, home, "countries", kc), s: computeThreat(items, now, home, "seas", ks),
    pc: computeThreatPrev(all, now, home, "countries", kc), ps: computeThreatPrev(all, now, home, "seas", ks) };
}

// ---------- small building blocks ----------
function spark(name, field, w, h, color) {         // stories per 6 h over the last 72 h
  const B = 12, span = 72 * 36e5 / B, counts = new Array(B).fill(0), now = Date.now();
  SC.all.forEach(i => {
    if (!(i[field] || []).includes(name)) return;
    const age = now - new Date(i.ts || i.fetched_at);
    if (age >= 0 && age < 72 * 36e5) counts[B - 1 - Math.floor(age / span)]++;
  });
  const max = Math.max(1, ...counts);
  const pts = counts.map((c, k) => (k * (w / (B - 1))).toFixed(1) + "," + (h - 2 - (c / max) * (h - 4)).toFixed(1)).join(" ");
  const svg = sv("svg", { viewBox: "0 0 " + w + " " + h, width: w, height: h, class: "spark", "aria-hidden": "true" });
  svg.appendChild(sv("polyline", { points: pts, fill: "none", stroke: color, "stroke-width": "1.7", "stroke-linejoin": "round", "stroke-linecap": "round" }));
  return svg;
}
function trendText(name, by, prevBy) {
  if (S.win !== 72 || !Object.keys(prevBy).length) return "";
  const o = by[name], p = prevBy[name], d = (o ? o.score : 0) - (p ? p.score : 0);
  return !p ? "▲ new" : d >= TREND_MIN ? "▲ +" + d : d <= -TREND_MIN ? "▼ " + d : "► steady";
}
function selectPlaceFromTag(type, name) { return ev => { ev.preventDefault(); ev.stopPropagation(); selectPlace(type, name, true); }; }

function storyRow(i) {
  const a = el("a", "srow" + (i.high ? " hi" : ""));
  if (/^https?:\/\//i.test(i.link)) { a.href = i.link; a.target = "_blank"; a.rel = "noopener noreferrer"; }
  a.appendChild(el("b", "", i.title));
  const m = el("div", "meta");
  if (i.high) m.appendChild(el("span", "tag hot", "HIGH"));
  m.appendChild(el("span", "", i.source + " · " + ago(i.ts || i.fetched_at)));
  (i.countries || []).slice(0, 2).forEach(c => { const t = el("span", "tag", c); t.onclick = selectPlaceFromTag("country", c); m.appendChild(t); });
  (i.seas || []).slice(0, 1).forEach(c => { const t = el("span", "tag sea", "≈ " + c); t.onclick = selectPlaceFromTag("sea", c); m.appendChild(t); });
  a.appendChild(m);
  return a;
}

// ---------- panels ----------
function renderChips() {
  const box = $("subchips"); box.innerHTML = ""; box.hidden = S.scope !== "focus";
  const add = (label, name) => {
    const b = el("button", S.sub === name ? "on" : "", label); b.setAttribute("aria-pressed", String(S.sub === name));
    b.onclick = () => { S.sub = S.sub === name ? "" : name; if (name === "") S.sub = ""; S.sel = null; renderAll(); flyToSub(); };
    box.appendChild(b);
  };
  add("Whole focus area", "");
  Object.keys(SUBREGIONS).forEach(n => add(n, n));
}

function renderKpis() {
  const box = $("kpis"); box.innerHTML = "";
  const hi24 = SC.all.filter(i => i.high && ageH(i) <= 24).length;
  const cell = (big, label, extra) => { const c = el("div", "kpi"); c.appendChild(el("b", "", String(big))); c.appendChild(el("span", "", label)); if (extra) c.appendChild(extra); box.appendChild(c); };
  cell(SC.c.global, (S.scope === "focus" ? "regional" : "global") + " level", pill(SC.c.global));
  cell(hi24, "HIGH stories, 24 h");
  cell(Object.keys(SC.c.by).length, "countries active");
  cell(Object.keys(SC.s.by).length, "sea areas active");
}

function renderSel() {
  const box = $("sel");
  if (!S.sel) { box.hidden = true; box.innerHTML = ""; return; }
  const { type, name } = S.sel, field = type === "sea" ? "seas" : "countries";
  const by = type === "sea" ? SC.s.by : SC.c.by, prev = type === "sea" ? SC.ps.by : SC.pc.by, o = by[name];
  box.hidden = false; box.innerHTML = "";
  const head = el("div", "selhead"), left = el("div");
  left.appendChild(el("div", "seltype", type === "sea" ? "Sea area" : "Country")); left.appendChild(el("h3", "", name));
  const x = el("button", "x", "×"); x.setAttribute("aria-label", "Clear selection"); x.onclick = clearSel;
  head.append(left, x); box.appendChild(head);
  const st = el("div", "selstats");
  if (o) {
    st.appendChild(pill(o.score)); st.appendChild(el("span", "", "score ")); st.lastChild.appendChild(el("b", "", String(o.score)));
    const sp = el("span", "", "stories "); sp.appendChild(el("b", "", String(o.n))); st.appendChild(sp);
    const hp = el("span", "", "HIGH "); hp.appendChild(el("b", "", String(o.hi))); st.appendChild(hp);
    const tt = trendText(name, by, prev); if (tt) st.appendChild(el("span", "", tt));
  } else st.appendChild(el("span", "", "No stories in this window."));
  const an = analystLevel(name);
  if (an) { const p = el("span", "pill", "our view: " + an.level); p.style.setProperty("--c", levelColorByName(an.level)); st.appendChild(p); }
  box.appendChild(st);
  box.appendChild(spark(name, field, 360, 34, o ? levelColor(o.score) : "var(--mute)"));
  const list = el("div", "sellist");
  SC.items.filter(i => (i[field] || []).includes(name)).sort((a, b) => (b.ts || "").localeCompare(a.ts || "")).slice(0, 5).forEach(i => list.appendChild(storyRow(i)));
  box.appendChild(list);
  const act = el("div", "selact");
  const all = el("button", "btn small", "All stories in Feed"); all.onclick = () => { S.fCountry = type === "country" ? name : ""; S.fSea = type === "sea" ? name : ""; S.tab = "feed"; renderFeedFilters(); renderFeed(); showTab(); writeHash(); };
  act.appendChild(all); box.appendChild(act);
}

function renderBrief() {
  const rows = SC.items.filter(i => i.high).sort((a, b) => (b.ts || "").localeCompare(a.ts || "")).slice(0, 8);
  $("brief-n").textContent = "last " + S.win + " h · " + rows.length;
  const box = $("brief"); box.innerHTML = "";
  if (!rows.length) { box.appendChild(el("p", "empty", "No HIGH-priority stories in this window.")); return; }
  rows.forEach(i => box.appendChild(storyRow(i)));
}

function rankRows(box, by, prev, field, type, n) {
  box.innerHTML = "";
  const rows = topEntries(by, n);
  if (!rows.length) { box.appendChild(el("p", "empty", "Nothing scored in this window.")); return; }
  rows.forEach(([name, o]) => {
    const b = el("button", "rrow" + (S.sel && S.sel.type === type && S.sel.name === name ? " on" : ""));
    b.appendChild(el("span", "rname", name));
    b.appendChild(spark(name, field, 60, 18, levelColor(o.score)));
    b.appendChild(pill(o.score));
    b.appendChild(el("span", "trend", trendText(name, by, prev)));
    b.onclick = () => selectPlace(type, name, true);
    box.appendChild(b);
  });
}
function renderRanks() { rankRows($("rank-c"), SC.c.by, SC.pc.by, "countries", "country", 8); rankRows($("rank-s"), SC.s.by, SC.ps.by, "seas", "sea", 8); }

function fillSelect(sel, label, counts, current) {
  sel.innerHTML = "";
  const o0 = el("option", "", label); o0.value = ""; sel.appendChild(o0);
  Object.keys(counts).sort((a, b) => counts[b] - counts[a] || a.localeCompare(b)).forEach(k => { const o = el("option", "", k + " (" + counts[k] + ")"); o.value = k; sel.appendChild(o); });
  sel.value = counts[current] ? current : "";
  return sel.value;
}
function renderFeedFilters() {
  const items = scoped(), cnt = f => { const c = {}; items.forEach(i => (Array.isArray(i[f]) ? i[f] : [i[f]]).forEach(v => { if (v) c[v] = (c[v] || 0) + 1; })); return c; };
  S.fCountry = fillSelect($("fcountry"), "All countries", cnt("countries"), S.fCountry);
  S.fSea = fillSelect($("fsea"), "All sea areas", cnt("seas"), S.fSea);
  S.fTheme = fillSelect($("ftheme"), "All themes", cnt("themes"), S.fTheme);
  S.fSource = fillSelect($("fsource"), "All sources", cnt("source"), S.fSource);
}
function renderFeed() {
  const q = S.q.trim().toLowerCase();
  const rows = scoped().filter(i => (!S.fHigh || i.high) && (!S.fCountry || (i.countries || []).includes(S.fCountry)) && (!S.fSea || (i.seas || []).includes(S.fSea))
    && (!S.fTheme || (i.themes || []).includes(S.fTheme)) && (!S.fSource || i.source === S.fSource) && (!q || i.title.toLowerCase().includes(q)))
    .sort((a, b) => (b.ts || "").localeCompare(a.ts || ""));
  $("fcount").textContent = rows.length + " stor" + (rows.length === 1 ? "y" : "ies");
  const box = $("feed"); box.innerHTML = "";
  if (!rows.length) box.appendChild(el("p", "empty", "No stories match."));
  rows.slice(0, S.feedN).forEach(i => box.appendChild(storyRow(i)));
  $("fmore").hidden = rows.length <= S.feedN;
}

function analystLevel(name) { return latestLevelFor(S.notes, name, Date.now()); }
function renderNotes() {
  const box = $("notes"); box.innerHTML = "";
  if (!S.notes.length) { box.appendChild(el("p", "empty", "No field notes published yet.")); return; }
  const rel = n => S.sel && n.countries.includes(S.sel.name) ? 0 : 1;
  S.notes.slice().sort((a, b) => rel(a) - rel(b)).forEach(n => {
    const c = el("div", "ncard");
    c.appendChild(el("h4", "", (n.pinned ? "★ " : "") + n.title));
    const m = el("div", "meta");
    if (n.date) m.appendChild(el("span", "", n.date.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" })));
    if (n.level) { const p = el("span", "pill", "our view: " + n.level); p.style.setProperty("--c", levelColorByName(n.level)); m.appendChild(p); }
    if (n.conf) m.appendChild(el("span", "", "confidence " + n.conf));
    n.countries.forEach(pl => {
      const type = SEA_XY[pl] ? "sea" : "country", t = el("span", "tag" + (type === "sea" ? " sea" : ""), (type === "sea" ? "≈ " : "") + pl);
      if (COUNTRY_XY[pl] || SEA_XY[pl]) t.onclick = () => selectPlace(type, pl, true); m.appendChild(t);
    });
    c.appendChild(m);
    n.paras.forEach(p => c.appendChild(el("p", "", p)));
    if (n.links.length) {
      const l = el("div", "links", "Sources: ");
      n.links.forEach(u => { const a = el("a"); a.href = u; a.target = "_blank"; a.rel = "noopener noreferrer"; try { a.textContent = new URL(u).hostname.replace(/^www\./, ""); } catch (e) { a.textContent = u; } l.appendChild(a); });
      c.appendChild(l);
    }
    box.appendChild(c);
  });
}

function renderHealth() {
  const st = (S.data.meta || {}).feed_status || {}, names = Object.keys(st), bad = names.filter(n => !st[n].ok);
  const d = $("health"); d.hidden = !names.length;
  $("hsum").textContent = names.length ? (names.length - bad.length) + " of " + names.length + " sources reachable in the last run" : "";
  const box = $("hlist"); box.innerHTML = "";
  bad.forEach(n => box.appendChild(el("div", "", n + " (" + st[n].region + ")" + (st[n].err ? ": " + st[n].err : ""))));
}
async function loadLastCheck() {      // when did the scheduled job last finish? (GitHub's public API; hidden if unavailable)
  const host = location.hostname.match(/^([^.]+)\.github\.io$/), repo = location.pathname.split("/")[1];
  if (!host || !repo) return;
  try {
    const r = await fetch("https://api.github.com/repos/" + host[1] + "/" + repo + "/actions/workflows/update.yml/runs?per_page=1&status=success");
    if (!r.ok) return;
    const run = ((await r.json()).workflow_runs || [])[0]; if (!run) return;
    const mins = Math.round((Date.now() - new Date(run.updated_at)) / 60000), box = $("checked");
    box.textContent = "Last checked " + ago(run.updated_at) + (mins > 120 ? " (the schedule is running late)" : ""); box.hidden = false;
  } catch (e) { /* offline or rate-limited */ }
}

// ---------- selection and tabs ----------
function showTab() {
  TABS.forEach(t => { $("p-" + t).hidden = t !== S.tab; });
  document.querySelectorAll(".tabs button").forEach(b => { const on = b.dataset.tab === S.tab; b.classList.toggle("on", on); b.setAttribute("aria-selected", String(on)); });
}
function selectPlace(type, name, fly) {
  S.sel = { type, name }; S.tab = "overview"; showTab();
  renderSel(); renderRanks(); renderNotes(); markSelected(); writeHash();
  if (fly) flyToPlace(type, name);
  $("sel").scrollIntoView({ behavior: "smooth", block: "start" });         // bring the detail card into view
}
function clearSel() { S.sel = null; renderSel(); renderRanks(); renderNotes(); markSelected(); writeHash(); }
function markSelected() { Object.entries(MARKERS).forEach(([k, m]) => m.getElement().classList.toggle("sel", !!S.sel && k === S.sel.type + ":" + S.sel.name)); }

function renderAll() {
  compute(); renderChips(); renderKpis(); renderSel(); renderBrief(); renderRanks();
  renderFeedFilters(); renderFeed(); renderNotes(); renderHealth(); showTab(); renderMarkers(); writeHash();
  document.querySelectorAll("#scope button").forEach(b => b.classList.toggle("on", b.dataset.v === S.scope));
}

// ---------- map ----------
function mapStyle(base) {
  if (base === "streets") return "https://tiles.openfreemap.org/styles/liberty";
  if (base === "sat") {
    const day = new Date(Date.now() - 36 * 36e5).toISOString().slice(0, 10), gibs = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/";
    return { version: 8, sources: {
      bm: { type: "raster", tileSize: 256, maxzoom: 8, attribution: "NASA Blue Marble / GIBS", tiles: [gibs + "BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg"] },
      daily: { type: "raster", tileSize: 256, maxzoom: 9, attribution: "NASA EOSDIS GIBS, MODIS Terra " + day, tiles: [gibs + "MODIS_Terra_CorrectedReflectance_TrueColor/default/" + day + "/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg"] } },
      layers: [{ id: "bm", type: "raster", source: "bm" }, { id: "daily", type: "raster", source: "daily" }] };
  }
  return "https://tiles.openfreemap.org/styles/positron";     // light, and "dark" (darkened below)
}
function applyLook() {
  if (MAP) MAP.getCanvas().style.filter = (S.base === "dark" && !S.layers.seamarks) ? "invert(1) hue-rotate(180deg) brightness(.85) contrast(.9)" : "";
}
function syncSeamarks() {
  if (!MAP) return;
  try {
    if (S.layers.seamarks && !MAP.getLayer("seamark")) {
      MAP.addSource("seamark", { type: "raster", tileSize: 256, maxzoom: 17, attribution: "Seamarks © OpenSeaMap contributors", tiles: ["https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png"] });
      MAP.addLayer({ id: "seamark", type: "raster", source: "seamark" });
    } else if (!S.layers.seamarks && MAP.getLayer("seamark")) { MAP.removeLayer("seamark"); MAP.removeSource("seamark"); }
  } catch (e) { /* the style is still loading: this runs again on style.load */ }
  applyLook();
}

function addMarker(type, name, o, xy) {
  const size = o ? 16 + Math.round(o.score * 0.3) : 11;
  const e = el("div", "mk" + (type === "sea" ? " sea" : "") + (o ? "" : " ref") + (o && o.hi ? " pulse" : "") + (S.sel && S.sel.type === type && S.sel.name === name ? " sel" : ""));
  if (o) { const col = levelColor(o.score); e.style.width = size + "px"; e.style.height = size + "px"; e.style.borderColor = col; e.style.color = col; if (type !== "sea") e.style.background = "color-mix(in srgb, " + col + " 38%, transparent)"; }
  e.title = name + (o ? ": " + o.score + " " + threatLevel(o.score) : " (quiet)");
  e.setAttribute("role", "button"); e.setAttribute("tabindex", "0"); e.setAttribute("aria-label", e.title);
  if (!o || o.score >= 30) e.appendChild(el("span", "mklab", name));
  e.addEventListener("click", ev => { ev.stopPropagation(); selectPlace(type, name, false); });
  e.addEventListener("keydown", ev => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); selectPlace(type, name, false); } });
  MARKERS[type + ":" + name] = new MAPLIB.Marker({ element: e }).setLngLat(xy).addTo(MAP);
}
function renderMarkers() {
  if (!MAP || !MAPLIB || !SC) return;
  Object.values(MARKERS).forEach(m => m.remove()); MARKERS = {};
  const home = (S.data.meta || {}).source_home || {}, items = S.layers.high ? SC.items.filter(i => i.high) : SC.items;
  const cs = computeThreat(items, SC.now, home, "countries", SC.kc), ss = computeThreat(items, SC.now, home, "seas", SC.ks), rows = [];
  if (S.layers.countries) Object.entries(cs.by).forEach(([n, o]) => { if (COUNTRY_XY[n]) rows.push(["country", n, o, COUNTRY_XY[n]]); });
  if (S.layers.seas) Object.entries(ss.by).forEach(([n, o]) => { if (SEA_XY[n]) rows.push(["sea", n, o, SEA_XY[n]]); });
  rows.sort((a, b) => a[2].score - b[2].score);                         // strongest markers end up on top
  rows.forEach(r => addMarker(r[0], r[1], r[2], r[3]));
  if (S.layers.choke) CHOKEPOINTS.forEach(n => { if (!MARKERS["sea:" + n] && (!SC.ks || SC.ks(n))) addMarker("sea", n, null, SEA_XY[n]); });
}
function flyToPlace(type, name) {
  const xy = type === "sea" ? SEA_XY[name] : COUNTRY_XY[name];
  if (MAP && xy) MAP.flyTo({ center: xy, zoom: Math.max(MAP.getZoom(), 4.6), duration: 800 });
}
function flyToSub() { if (MAP) MAP.fitBounds((SUBREGIONS[S.sub] || {}).bounds || DEFAULT_BOUNDS, { padding: 24, duration: 900 }); }

function loadScript(src) {
  return new Promise((res, rej) => { const s = document.createElement("script"); s.src = src; s.onload = res; s.onerror = () => rej(new Error("could not load " + src)); document.head.appendChild(s); });
}
function mapNote(text) { const m = $("mapmsg"); m.hidden = !text; m.textContent = text || ""; }

async function initMap() {
  if (MAP || MAP_LOADING) return;
  MAP_LOADING = true;
  try {
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = "vendor/maplibre-gl.css"; document.head.appendChild(css);
    if (!window.maplibregl) await loadScript("vendor/maplibre-gl.js");
    MAPLIB = window.maplibregl;
    MAP = new MAPLIB.Map({ container: "map", style: mapStyle(S.base), bounds: (SUBREGIONS[S.sub] || {}).bounds || DEFAULT_BOUNDS, fitBoundsOptions: { padding: 24 },
      attributionControl: { compact: true }, dragRotate: false });
    MAP.addControl(new MAPLIB.NavigationControl({ showCompass: false }), "bottom-right");
    MAP.addControl(new MAPLIB.ScaleControl(), "bottom-left");
    MAP.on("style.load", () => { applyLook(); syncSeamarks(); });
    MAP.once("load", () => { BASEMAP_READY = true; mapNote(""); });
    renderMarkers();                                    // markers are page elements: show them without waiting for the basemap
    if (S.sel) flyToPlace(S.sel.type, S.sel.name);
    setTimeout(() => { if (!BASEMAP_READY) mapNote("The basemap is slow to load or blocked on this network. Markers still work."); }, 9000);
  } catch (e) {
    MAP = null; MAP_LOADING = false;
    mapNote("The map could not be loaded. The panel still works; check your connection and reload to try again.");
  }
}

// ---------- subscribe ----------
function openSub() {
  const box = $("subaction"); box.innerHTML = "";
  if (/^https:\/\//.test(SITE.subscribeUrl)) { const a = el("a", "btn solid", "Subscribe by email →"); a.href = SITE.subscribeUrl; a.target = "_blank"; a.rel = "noopener noreferrer"; box.appendChild(a); }
  else box.appendChild(el("span", "fine", "Email alerts open soon."));
  const d = $("subdlg"); if (typeof d.showModal === "function") d.showModal(); else d.setAttribute("open", "");
}

// ---------- wiring ----------
function bind() {
  document.querySelectorAll("#scope button").forEach(b => b.onclick = () => { S.scope = b.dataset.v; S.sub = ""; S.sel = null; renderAll(); flyToSub(); });
  $("win").onchange = e => { S.win = +e.target.value; renderAll(); };
  document.querySelectorAll(".tabs button").forEach(b => b.onclick = () => { S.tab = b.dataset.tab; showTab(); writeHash(); });
  $("q").oninput = e => { S.q = e.target.value; S.feedN = 30; renderFeed(); };
  $("fhigh").onchange = e => { S.fHigh = e.target.checked; S.feedN = 30; renderFeed(); };
  [["fcountry", "fCountry"], ["fsea", "fSea"], ["ftheme", "fTheme"], ["fsource", "fSource"]].forEach(([id, k]) => $(id).onchange = e => { S[k] = e.target.value; S.feedN = 30; renderFeed(); });
  $("fmore").onclick = () => { S.feedN += 30; renderFeed(); };
  const styleKey = v => v === "dark" ? "light" : v;          // Light and Dark use the same map style; Dark just darkens the canvas
  document.querySelectorAll("#base button").forEach(b => b.onclick = () => {
    const prev = S.base; S.base = b.dataset.v;
    document.querySelectorAll("#base button").forEach(x => x.classList.toggle("on", x === b));
    if (MAP) { if (styleKey(prev) !== styleKey(S.base)) MAP.setStyle(mapStyle(S.base)); applyLook(); }
  });
  document.querySelectorAll("[data-l]").forEach(c => { c.checked = !!S.layers[c.dataset.l]; c.onchange = () => { S.layers[c.dataset.l] = c.checked; if (c.dataset.l === "seamarks") syncSeamarks(); else renderMarkers(); }; });
  $("msearch").onchange = e => {
    const q = e.target.value.trim().toLowerCase(); if (!q) return;
    const all = Object.keys(COUNTRY_XY).map(n => ["country", n]).concat(Object.keys(SEA_XY).map(n => ["sea", n]));
    const hit = all.find(x => x[1].toLowerCase() === q) || all.find(x => x[1].toLowerCase().startsWith(q));
    if (hit) selectPlace(hit[0], hit[1], true);
  };
  Object.keys(COUNTRY_XY).concat(Object.keys(SEA_XY)).forEach(n => { const o = el("option"); o.value = n; $("mlist").appendChild(o); });
  $("subbtn").onclick = openSub;
  window.addEventListener("hashchange", () => { const p = applyHash(); if (p.subscribe) openSub(); if (S.data) { renderAll(); flyToSub(); } });
}

async function refresh() { const d = await loadData(); if (d) { S.data = d; S.notes = await loadNoteList(d); renderAll(); } }
async function initPage() {
  const p = applyHash(); bind();
  document.querySelectorAll("#base button").forEach(x => x.classList.toggle("on", x.dataset.v === S.base));
  S.data = await loadData();
  if (!S.data) { const m = $("mapmsg"); m.hidden = false; m.textContent = "Live data could not be loaded right now. Please try again shortly."; return; }
  S.notes = await loadNoteList(S.data);
  renderAll(); initMap(); loadLastCheck();
  if (p.subscribe) openSub();
  setInterval(refresh, 5 * 60 * 1000);
}
