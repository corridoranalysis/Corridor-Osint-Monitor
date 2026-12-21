// Corridor Analysis: shared site script (header, footer, live-data helpers).
// Needs scoring.js and regions.js loaded first. Edit the SITE block to switch features on.
const SITE = {
  name: "Corridor Analysis",
  briefingFormUrl: "",   // paste a Formspree or Web3Forms endpoint to switch the briefing form on
  contactEmail: "",      // optional public address, used for "Email us" when there is no form endpoint
  social: { instagram: "", linkedin: "", x: "" },    // full profile URLs; an empty one is not shown
};
const NAV = [["Home", "index.html"], ["Trackers", "trackers.html"], ["Live monitor", "monitor.html"], ["Methodology", "methodology.html"], ["Subscribe", "monitor.html#subscribe"]];
const LOGO = '<svg class="logo" viewBox="0 0 32 32" aria-hidden="true"><path d="M5 28 L13 4 M19 28 L27 4" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/><path d="M9 17 H23" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" opacity=".55"/></svg>';
const CHOKE_INFO = {
  "Suez Canal": "Links the Mediterranean and the Red Sea.",
  "Bab el-Mandeb": "The southern gate of the Red Sea, between Yemen and the Horn of Africa.",
  "Strait of Hormuz": "The sea gateway between the Persian Gulf and the Gulf of Oman.",
  "Bosphorus Strait": "Connects the Black Sea with the Sea of Marmara, on the way to the Mediterranean.",
  "Palk Strait": "Narrow waters between India and Sri Lanka.",
  "Strait of Malacca": "Links the Andaman Sea and the Indian Ocean with the South China Sea.",
};

function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; }
function ago(iso) {
  const m = Math.round((Date.now() - new Date(iso)) / 60000);
  if (isNaN(m) || m < 0) return "";
  if (m < 60) return Math.max(m, 1) + " min ago";
  if (m < 1440) return Math.round(m / 60) + " h ago";
  return Math.round(m / 1440) + " d ago";
}
function pill(score) { const p = el("span", "pill", threatLevel(score)); p.style.setProperty("--c", levelColor(score)); return p; }
function hrefMonitor(tab, params) {        // monitor.html#map&sub=Levant ...
  return "monitor.html#" + tab + Object.entries(params || {}).map(([k, v]) => "&" + k + "=" + encodeURIComponent(v)).join("");
}

// ---------- live data (pure functions, easy to test) ----------
async function loadData() {
  try { const r = await fetch("items.json?t=" + Date.now(), { cache: "no-store" }); return r.ok ? await r.json() : null; }
  catch (e) { return null; }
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

// the hottest place of a tracker (a sub-region, "" = the whole focus area, or "seas" = all sea areas)
function trackerStats(data, key, now) {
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

// ---------- header and footer ----------
function buildHeader() {
  const page = document.body.dataset.page || "";
  const hdr = el("header", "hdr"), wrap = el("div", "wrap hdrin");
  const brand = el("a", "brand"); brand.href = "index.html"; brand.setAttribute("aria-label", SITE.name + " home");
  brand.innerHTML = LOGO + '<span class="bname">CORRIDOR <i>ANALYSIS</i></span>';
  const nav = el("nav", "nav"); nav.id = "nav"; nav.setAttribute("aria-label", "Main");
  NAV.forEach(([label, href]) => { const a = el("a", "navlink" + (href.replace(".html", "") === page ? " on" : ""), label); a.href = href; nav.appendChild(a); });
  const cta = el("a", "btn ghost small", "Get briefing"); cta.href = "index.html#briefing";
  const burger = el("button", "burger", "Menu"); burger.setAttribute("aria-expanded", "false"); burger.setAttribute("aria-controls", "nav");
  burger.onclick = () => { const o = nav.classList.toggle("open"); burger.setAttribute("aria-expanded", String(o)); };
  wrap.append(brand, nav, cta, burger); hdr.appendChild(wrap);
  document.getElementById("site-header").replaceWith(hdr);
}

function buildFooter() {
  const f = el("footer", "ftr"), wrap = el("div", "wrap"), grid = el("div", "ftrgrid");
  const about = el("div"); const b = el("div", "brand"); b.innerHTML = LOGO + '<span class="bname">CORRIDOR <i>ANALYSIS</i></span>'; about.appendChild(b);
  const p = el("p", "", "Open-source geopolitical monitoring of MENA, South Asia and the seas between them."); p.style.maxWidth = "340px"; about.appendChild(p);
  const mk = (title, links) => { const c = el("div"); c.appendChild(el("h4", "", title)); links.forEach(([t, h]) => { const a = el("a", "", t); a.href = h; c.appendChild(a); }); return c; };
  const social = [["Instagram", SITE.social.instagram], ["LinkedIn", SITE.social.linkedin], ["X", SITE.social.x]].filter(s => /^https:\/\//.test(s[1]));
  grid.append(about,
    mk("Explore", [["Trackers", "trackers.html"], ["Live monitor", "monitor.html"], ["Methodology", "methodology.html"], ["Subscribe", "monitor.html#subscribe"]]),
    mk("Contact", [["Request a briefing", "index.html#briefing"]].concat(social)));
  const legal = el("div", "legal", "Automated items are keyword matches from public sources and are not verified. Activity scores measure the volume and severity of recent reporting; they are not forecasts. " +
    "Nothing here is investment, legal or security advice. Headlines and links remain the property of their publishers. © " + new Date().getFullYear() + " " + SITE.name + ".");
  wrap.append(grid, legal); f.appendChild(wrap);
  document.getElementById("site-footer").replaceWith(f);
}

function initSite() {
  buildHeader(); buildFooter();
  if (typeof initPage === "function") initPage();
}
if (typeof document !== "undefined" && document.addEventListener) document.addEventListener("DOMContentLoaded", initSite);
