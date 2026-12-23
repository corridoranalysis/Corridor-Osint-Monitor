// Corridor Analysis: shared site script (header, footer, live-data helpers, corridor diagram).
// Needs scoring.js, regions.js and notes.js loaded first. Edit the SITE block to switch features on.
const SITE = {
  name: "Corridor Analysis",
  subscribeUrl: "",      // your Buttondown page, e.g. "https://buttondown.com/yourname" (switches email alerts on)
  briefingFormUrl: "",   // a Formspree or Web3Forms endpoint (switches the "Ask the desk" form on)
  contactEmail: "",      // optional public address, used for "Email us" when there is no form endpoint
  social: { instagram: "", linkedin: "", x: "" },    // full profile URLs; an empty one is not shown
};
const NAV = [["Home", "index.html"], ["Atlas", "atlas.html"], ["Method", "methodology.html"], ["Ask the desk", "index.html#desk"]];
const LOGO = '<svg class="logo" viewBox="0 0 32 32" aria-hidden="true"><path d="M9 28 L14 4 M19 28 L24 4" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"/><path d="M11 18 H22" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" opacity=".6"/></svg>';
const SVGNS = "http://www.w3.org/2000/svg";

function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
function sv(tag, attrs, text) { const e = document.createElementNS(SVGNS, tag); Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v)); if (text !== undefined) e.textContent = text; return e; }
function ago(iso) {
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (isNaN(m) || m < 0) return "";
  if (m < 60) return Math.max(m, 1) + " min ago";
  if (m < 1440) return Math.round(m / 60) + " h ago";
  return Math.round(m / 1440) + " d ago";
}
function pill(score) { const p = el("span", "pill", threatLevel(score)); p.style.setProperty("--c", levelColor(score)); return p; }
function levelColorByName(l) { return levelColor({ Low: 10, Guarded: 30, Elevated: 50, High: 70, Severe: 90 }[l] || 0); }
function atlasHref(params) { return "atlas.html#" + Object.entries(params || {}).map(([k, v]) => k + "=" + encodeURIComponent(v)).join("&"); }
function subscribeHref() { return /^https:\/\//.test(SITE.subscribeUrl) ? SITE.subscribeUrl : "atlas.html#subscribe=1"; }

// ---------- live data (pure functions, easy to test) ----------
async function loadData() {
  try { const r = await fetch("items.json?t=" + Date.now(), { cache: "no-store" }); return r.ok ? await r.json() : null; }
  catch (e) { return null; }
}
async function loadNoteList(data) {
  try {
    const r = await fetch("notes.md?t=" + Date.now(), { cache: "no-store" });
    if (!r.ok) return [];
    const known = new Set(Object.keys(COUNTRY_XY).concat(Object.keys(SEA_XY)));
    ((data && data.items) || []).forEach(i => (i.countries || []).concat(i.seas || []).forEach(c => known.add(c)));
    return cleanNotes(parseNotes(await r.text()), known, Date.now());
  } catch (e) { return []; }
}
function topEntries(by, n) { return Object.entries(by).sort((a, b) => b[1].score - a[1].score).slice(0, n); }

function focusSnapshot(data, now) {
  const meta = data.meta || {}, home = meta.source_home || {}, fc = new Set((meta.focus || {}).countries || []);
  const items = (data.items || []).filter(i => i.focus);
  const cs = computeThreat(items, now, home, "countries", c => fc.has(c));
  const ss = computeThreat(items, now, home, "seas");
  const st = meta.feed_status || {}, names = Object.keys(st);
  return { cs, ss, items,
    high24: items.filter(i => i.high && now - new Date(i.ts || i.fetched_at) <= 864e5).length,
    ok: names.filter(n => st[n].ok).length, total: names.length, updated: meta.updated };
}

// the hottest place of one plate (a sub-region, "" = the whole focus area, "seas" = all sea areas)
function plateStats(data, key, now) {
  const meta = data.meta || {}, home = meta.source_home || {}, fc = new Set((meta.focus || {}).countries || []);
  const sub = SUBREGIONS[key];
  let items = (data.items || []).filter(i => i.focus);
  if (key === "seas") items = items.filter(i => (i.seas || []).length);
  else if (sub) items = items.filter(i => inSubOf(i, sub));
  const keepC = key === "seas" ? (() => false) : sub ? (c => sub.countries.includes(c)) : (c => fc.has(c));
  const keepS = sub ? (s => sub.seas.includes(s)) : null;
  const cs = computeThreat(items, now, home, "countries", keepC), ss = computeThreat(items, now, home, "seas", keepS);
  const all = Object.entries(cs.by).map(([n, o]) => [n, o.score]).concat(Object.entries(ss.by).map(([n, o]) => [n, o.score])).sort((a, b) => b[1] - a[1]);
  const recent = h => items.filter(i => now - new Date(i.ts || i.fetched_at) <= h * 36e5);
  return { place: all.length ? all[0][0] : null, score: all.length ? all[0][1] : 0,
           high24: recent(24).filter(i => i.high).length, stories72: recent(72).length };
}

// ---------- the corridor diagram: the sea route from the Mediterranean to Malacca ----------
const STATIONS = [       // main route, west to east; "lp" = label above or below the node
  { n: "Mediterranean Sea", s: "Mediterranean", x: 50, y: 165, lp: "below" },
  { n: "Suez Canal", s: "Suez Canal", x: 140, y: 115, lp: "above" },
  { n: "Red Sea", s: "Red Sea", x: 230, y: 165, lp: "below" },
  { n: "Bab el-Mandeb", s: "Bab el-Mandeb", x: 320, y: 115, lp: "above" },
  { n: "Gulf of Aden", s: "Gulf of Aden", x: 410, y: 165, lp: "below" },
  { n: "Arabian Sea", s: "Arabian Sea", x: 500, y: 115, lp: "above" },
  { n: "Strait of Hormuz", s: "Hormuz", x: 590, y: 165, lp: "below" },
  { n: "Indian Ocean", s: "Indian Ocean", x: 680, y: 115, lp: "above" },
  { n: "Palk Strait", s: "Palk Strait", x: 770, y: 165, lp: "below" },
  { n: "Bay of Bengal", s: "Bay of Bengal", x: 860, y: 115, lp: "above" },
  { n: "Strait of Malacca", s: "Malacca", x: 950, y: 165, lp: "below" },
];
const SPURS = [          // side branches
  { n: "Bosphorus Strait", s: "Bosphorus", x: 50, y: 52, from: 0 },
  { n: "Persian Gulf", s: "Persian Gulf", x: 590, y: 52, from: 6 },
];

function smoothPath(pts) {          // Catmull-Rom spline through the points, as an SVG path
  let d = "M" + pts[0][0] + " " + pts[0][1];
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
    d += " C" + (p1[0] + (p2[0] - p0[0]) / 6).toFixed(1) + " " + (p1[1] + (p2[1] - p0[1]) / 6).toFixed(1) + ","
       + (p2[0] - (p3[0] - p1[0]) / 6).toFixed(1) + " " + (p2[1] - (p3[1] - p1[1]) / 6).toFixed(1) + "," + p2[0] + " " + p2[1];
  }
  return d;
}

function buildCorridor(svgHost, listHost, snap, now) {
  const svg = sv("svg", { viewBox: "0 0 1000 250", class: "csvg", role: "img", "aria-label": "The sea route from the Mediterranean to the Strait of Malacca, with the current activity level at each stage" });
  svg.appendChild(sv("path", { d: smoothPath(STATIONS.map(s => [s.x, s.y])), class: "route" }));
  const info = (name) => {
    const o = snap ? snap.ss.by[name] : null;
    const n24 = snap ? snap.items.filter(i => (i.seas || []).includes(name) && now - new Date(i.ts || i.fetched_at) <= 72 * 36e5).length : 0;
    return { o, n24 };
  };
  const node = (st, spur) => {
    const { o, n24 } = info(st.n), r = o ? 7 + o.score * 0.11 : 6;
    const a = sv("a", { href: atlasHref({ sea: st.n }) });
    a.appendChild(sv("title", {}, st.n + (o ? ": " + threatLevel(o.score) + ", " + n24 + " stories in 72 h" : ": quiet")));
    const c = sv("circle", { cx: st.x, cy: st.y, r: r, class: "node" });
    c.setAttribute("fill", o ? levelColor(o.score) : "var(--paper2)");
    if (!o) { c.setAttribute("stroke", "var(--ink)"); c.setAttribute("stroke-width", "1.5"); }
    a.appendChild(c);
    const above = st.lp === "above", right = !!spur;
    const tx = right ? st.x + r + 10 : st.x, anchor = right ? "start" : "middle";
    const ty = right ? st.y - 2 : (above ? st.y - r - 20 : st.y + r + 20);
    a.appendChild(sv("text", { x: tx, y: ty, "text-anchor": anchor, "font-weight": "600" }, st.s));
    a.appendChild(sv("text", { x: tx, y: ty + 14, "text-anchor": anchor, class: "sub" }, o ? threatLevel(o.score) + " · " + n24 + " in 72 h" : "quiet"));
    return a;
  };
  SPURS.forEach(sp => { const f = STATIONS[sp.from]; svg.appendChild(sv("path", { d: "M" + f.x + " " + f.y + " L" + sp.x + " " + sp.y, class: "route spur" })); });
  SPURS.forEach(sp => svg.appendChild(node(sp, true)));
  STATIONS.forEach(st => svg.appendChild(node(st, false)));
  svgHost.innerHTML = ""; svgHost.appendChild(svg);
  listHost.innerHTML = "";
  STATIONS.concat(SPURS).forEach(st => {
    const { o } = info(st.n), li = el("li"), a = el("a"); a.href = atlasHref({ sea: st.n });
    a.appendChild(el("span", "", st.n));
    if (o) a.appendChild(pill(o.score)); else a.appendChild(el("span", "muted", "quiet"));
    li.appendChild(a); listHost.appendChild(li);
  });
}

// a small locator map: coastlines, the focus area as a frame, one plate's bounds highlighted, optional dots
function locatorSvg(bounds, dots) {
  const W = 252, H = 116, X = lon => (lon + 18) * 2, Y = lat => (46 - lat) * 2;
  const svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-hidden": "true", preserveAspectRatio: "xMidYMid slice" });
  const poly = (pts, fill, stroke) => sv("polygon", { points: pts.map(p => X(p[0]).toFixed(1) + "," + Y(p[1]).toFixed(1)).join(" "), fill, stroke: stroke || "none", "stroke-width": "0.8", "stroke-linejoin": "round" });
  svg.appendChild(sv("rect", { width: W, height: H, fill: "#d3e0dd" }));
  for (let lon = 0; lon <= 90; lon += 30) svg.appendChild(sv("line", { x1: X(lon), y1: 0, x2: X(lon), y2: H, stroke: "#b9c9c5", "stroke-width": "0.6" }));
  for (let lat = 0; lat <= 40; lat += 20) svg.appendChild(sv("line", { x1: 0, y1: Y(lat), x2: W, y2: Y(lat), stroke: "#b9c9c5", "stroke-width": "0.6" }));
  svg.appendChild(poly(LAND.eurasia, "#efe6d2", "#a99c80")); svg.appendChild(poly(LAND.africa, "#efe6d2", "#a99c80"));
  svg.appendChild(poly(LAND.redsea, "#d3e0dd")); svg.appendChild(poly(LAND.blacksea, "#d3e0dd", "#a99c80")); svg.appendChild(poly(LAND.caspian, "#d3e0dd", "#a99c80"));
  if (bounds) {
    const [[w, s], [e, n]] = bounds;
    svg.appendChild(sv("rect", { x: X(w), y: Y(n), width: (e - w) * 2, height: (n - s) * 2, fill: "rgba(212,69,43,.16)", stroke: "#d4452b", "stroke-width": "1.8" }));
  }
  (dots || []).forEach(d => { svg.appendChild(sv("circle", { cx: X(d[0]), cy: Y(d[1]), r: 4, fill: "#d4452b", stroke: "#fbf8f2", "stroke-width": "1.2" })); });
  return svg;
}

// ---------- header and footer ----------
function buildHeader() {
  const page = document.body.dataset.page || "";
  const hdr = el("header", "hdr"), wrap = el("div", "wrap hdrin");
  const brand = el("a", "brand"); brand.href = "index.html"; brand.setAttribute("aria-label", SITE.name + " home");
  brand.innerHTML = LOGO + '<span class="bname">Corridor <i>Analysis</i></span>';
  const nav = el("nav", "nav"); nav.id = "nav"; nav.setAttribute("aria-label", "Main");
  NAV.forEach(([label, href]) => { const a = el("a", "navlink" + (href.replace(".html", "") === page ? " on" : ""), label); a.href = href; nav.appendChild(a); });
  const cta = el("a", "btn solid small", "Subscribe"); cta.href = subscribeHref(); nav.appendChild(cta);
  const burger = el("button", "burger", "Menu"); burger.setAttribute("aria-expanded", "false"); burger.setAttribute("aria-controls", "nav");
  burger.onclick = () => { const o = nav.classList.toggle("open"); burger.setAttribute("aria-expanded", String(o)); };
  wrap.append(brand, nav, burger); hdr.appendChild(wrap);
  document.getElementById("site-header").replaceWith(hdr);
}

function buildFooter() {
  const f = el("footer", "ftr"), wrap = el("div", "wrap"), grid = el("div", "ftrgrid");
  const about = el("div"); const b = el("div", "brand"); b.innerHTML = LOGO + '<span class="bname">Corridor <i>Analysis</i></span>'; about.appendChild(b);
  const p = el("p", "", "Open-source monitoring of MENA, South Asia and the seas between them."); p.style.maxWidth = "340px"; about.appendChild(p);
  const mk = (title, links) => { const c = el("div"); c.appendChild(el("h4", "", title)); links.forEach(([t, h]) => { const a = el("a", "", t); a.href = h; c.appendChild(a); }); return c; };
  const social = [["Instagram", SITE.social.instagram], ["LinkedIn", SITE.social.linkedin], ["X", SITE.social.x]].filter(s => /^https:\/\//.test(s[1]));
  grid.append(about,
    mk("Explore", [["The Atlas", "atlas.html"], ["Method", "methodology.html"], ["Subscribe", subscribeHref()]]),
    mk("Contact", [["Ask the desk", "index.html#desk"]].concat(social)));
  const legal = el("div", "legal", "Automated items are keyword matches from public sources and are not verified. Activity scores measure the volume and severity of recent reporting; they are not forecasts. " +
    "Nothing here is investment, legal or security advice. Headlines and links remain the property of their publishers. © " + new Date().getFullYear() + " " + SITE.name + ".");
  wrap.append(grid, legal); f.appendChild(wrap);
  document.getElementById("site-footer").replaceWith(f);
}

function initSite() {
  if (document.getElementById("site-header")) buildHeader();
  if (document.getElementById("site-footer")) buildFooter();
  if (typeof initPage === "function") initPage();
}
if (typeof document !== "undefined" && document.addEventListener) document.addEventListener("DOMContentLoaded", initSite);
