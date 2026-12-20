// Corridor OSINT Monitor: map view.
// The map library is downloaded only when the Map tab is opened. Uses globals from index.html
// ($, DATA, scope, scopeItems, computeThreat, threatLevel, levelColor, analystLevel, mk, ago, render ...).
const MAPLIBRE_VERSION = "6.22.0";
const MAPLIBRE_BASE = "https://unpkg.com/maplibre-gl@" + MAPLIBRE_VERSION + "/dist/";

// Markers sit at country and sea-area centres ([longitude, latitude]), not at exact event locations.
const COUNTRY_XY = {
  "Morocco": [-6.5, 32], "Algeria": [2.6, 28], "Tunisia": [9.5, 34], "Libya": [17.2, 27], "Egypt": [30.5, 26.8],
  "Sudan": [30, 15.5], "Western Sahara": [-13.2, 24.5], "Mauritania": [-10.9, 20.3], "Palestine": [35.2, 31.9],
  "Israel": [34.9, 31.4], "Lebanon": [35.8, 33.9], "Syria": [38.5, 35], "Jordan": [36.8, 31.2], "Iraq": [43.7, 33],
  "Iran": [53.7, 32.4], "Turkey": [35.2, 39], "Cyprus": [33.2, 35], "Greece": [22.9, 39], "Saudi Arabia": [45, 24],
  "Yemen": [47.6, 15.9], "Oman": [56.1, 20.6], "United Arab Emirates": [54.3, 24.3], "Qatar": [51.2, 25.3],
  "Bahrain": [50.55, 26], "Kuwait": [47.6, 29.3], "Somalia": [46, 5.2], "Somaliland": [46, 9.6], "Djibouti": [42.6, 11.8],
  "Eritrea": [38.9, 15.3], "Ethiopia": [39.6, 8.6], "Pakistan": [69.3, 30.4], "India": [78.9, 22.5],
  "Afghanistan": [66, 33.9], "Bangladesh": [90.3, 23.7], "Nepal": [84.1, 28.4], "Sri Lanka": [80.7, 7.9],
  "Bhutan": [90.4, 27.5], "Maldives": [73.5, 3.2],
  // context countries (shown in Global context / Everything)
  "United States": [-98, 39], "Russia": [95, 58], "China": [104, 35], "Ukraine": [31.2, 49],
  "United Kingdom": [-2, 54], "France": [2.2, 46.6], "Germany": [10.4, 51.1], "Italy": [12.5, 42.5],
};
const SEA_XY = {
  "Mediterranean Sea": [30, 34], "Aegean Sea": [25, 38.5], "Bosphorus Strait": [29.05, 41.1], "Suez Canal": [32.55, 30.5],
  "Red Sea": [38.5, 20], "Bab el-Mandeb": [43.3, 12.6], "Gulf of Aden": [48, 12.5], "Horn of Africa": [49.5, 9],
  "Persian Gulf": [51.5, 27], "Strait of Hormuz": [56.4, 26.6], "Gulf of Oman": [58.5, 24.5], "Arabian Sea": [65, 15],
  "Indian Ocean": [75, 3], "Bay of Bengal": [88, 14], "Palk Strait": [79.6, 9.6], "Andaman Sea": [96, 11],
  "Strait of Malacca": [100.5, 3.5],
};

let MAP = null, MAPLIB = null, MAP_BASE = "dark", MAP_SEAMARKS = false, MAP_MARKERS = [], MAP_LOADING = false;

// Basemaps: OpenFreeMap vector styles (free, no key) and NASA GIBS satellite imagery (free).
function mapStyle(base) {
  if (base === "streets") return "https://tiles.openfreemap.org/styles/liberty";
  if (base === "sat") {
    const day = new Date(Date.now() - 36 * 36e5).toISOString().slice(0, 10);   // yesterday (UTC): imagery is published with a delay
    const gibs = "https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/";
    return { version: 8,
      sources: {
        bm: { type: "raster", tileSize: 256, maxzoom: 8, attribution: "NASA Blue Marble / GIBS",
              tiles: [gibs + "BlueMarble_ShadedRelief_Bathymetry/default/GoogleMapsCompatible_Level8/{z}/{y}/{x}.jpeg"] },
        daily: { type: "raster", tileSize: 256, maxzoom: 9, attribution: "NASA EOSDIS GIBS, MODIS Terra " + day,
                 tiles: [gibs + "MODIS_Terra_CorrectedReflectance_TrueColor/default/" + day + "/GoogleMapsCompatible_Level9/{z}/{y}/{x}.jpg"] } },
      layers: [{ id: "bm", type: "raster", source: "bm" }, { id: "daily", type: "raster", source: "daily" }] };
  }
  return "https://tiles.openfreemap.org/styles/positron";     // "dark": the light style, darkened below
}

function applyMapLook() {          // dark = the clean light map, inverted; markers are separate page elements, so they keep their colours
  if (!MAP) return;
  MAP.getCanvas().style.filter = (MAP_BASE === "dark" && !MAP_SEAMARKS) ? "invert(1) hue-rotate(180deg) brightness(.85) contrast(.9)" : "";
}

function addSeamarks() {
  try {
    if (MAP.getLayer("seamark")) return;
    MAP.addSource("seamark", { type: "raster", tileSize: 256, maxzoom: 17, attribution: "Seamarks © OpenSeaMap contributors",
                               tiles: ["https://tiles.openseamap.org/seamark/{z}/{x}/{y}.png"] });
    MAP.addLayer({ id: "seamark", type: "raster", source: "seamark" });
  } catch (e) { /* style still loading: it is added again on style.load */ }
}

function setBase(b) {
  MAP_BASE = b;
  document.querySelectorAll("[data-base]").forEach(x => x.classList.toggle("on", x.dataset.base === b));
  MAP.setStyle(mapStyle(b));       // 'style.load' re-applies the look and the seamarks
}

function toggleSeamarks() {
  MAP_SEAMARKS = !MAP_SEAMARKS;
  $("seamarks").classList.toggle("on", MAP_SEAMARKS);
  try {
    if (MAP_SEAMARKS) addSeamarks();
    else { if (MAP.getLayer("seamark")) MAP.removeLayer("seamark"); if (MAP.getSource("seamark")) MAP.removeSource("seamark"); }
  } catch (e) { /* ignore */ }
  applyMapLook();
}

function showInMonitor(name, isSea) {
  updateCountries(); updateSeas();
  $("country").value = isSea ? "" : name; $("sea").value = isSea ? name : "";
  shown = PAGE; location.hash = "#monitor"; render();
}

function popupNode(name, o, items, isSea) {
  const d = mk("div", "pop");
  d.appendChild(mk("b", "", name));
  const an = analystLevel(name);
  const lv = mk("div", "pmeta", o.score + " " + threatLevel(o.score) + " · " + o.n + " stories" + (o.hi ? ", " + o.hi + " HIGH" : "") + (an ? " · analyst: " + an.level : ""));
  lv.style.color = levelColor(o.score);
  d.appendChild(lv);
  const field = isSea ? "seas" : "countries";
  items.filter(i => (i[field] || []).includes(name)).sort((a, b) => (b.ts || "").localeCompare(a.ts || "")).slice(0, 4).forEach(i => {
    const a = mk("a", "plink", i.title);
    if (/^https?:\/\//i.test(i.link)) { a.href = i.link; a.target = "_blank"; a.rel = "noopener noreferrer"; }
    d.appendChild(a);
    d.appendChild(mk("div", "pmeta", i.source + " · " + ago(i.ts || i.fetched_at)));
  });
  const b = mk("button", "linkbtn", "show all in the monitor →");
  b.onclick = () => showInMonitor(name, isSea);
  d.appendChild(b);
  return d;
}

function renderMapData() {
  if (!MAP || !MAPLIB) return;
  MAP_MARKERS.forEach(m => m.remove()); MAP_MARKERS = [];
  const now = Date.now(), meta = DATA.meta || {}, home = meta.source_home || {}, items = scopeItems();
  const fc = new Set((meta.focus || {}).countries || []);
  const keep = scope === "focus" && fc.size ? (c => fc.has(c)) : null;
  const cs = computeThreat(items, now, home, "countries", keep), ss = computeThreat(items, now, home, "seas");
  const rows = [];
  Object.entries(cs.by).forEach(([n, o]) => { if (COUNTRY_XY[n]) rows.push([n, o, COUNTRY_XY[n], false]); });
  Object.entries(ss.by).forEach(([n, o]) => { if (SEA_XY[n]) rows.push([n, o, SEA_XY[n], true]); });
  rows.sort((a, b) => a[1].score - b[1].score);               // strongest markers end up on top
  rows.forEach(([name, o, xy, isSea]) => {
    const size = 16 + Math.round(o.score * 0.3), col = levelColor(o.score);
    const el = mk("div", "mk" + (isSea ? " sea" : ""));
    el.style.width = size + "px"; el.style.height = size + "px"; el.style.borderColor = col;
    if (!isSea) el.style.background = "color-mix(in srgb, " + col + " 35%, transparent)";
    el.title = name + ": " + o.score + " " + threatLevel(o.score);
    if (o.score >= 30) el.appendChild(mk("span", "mklab", name));
    const popup = new MAPLIB.Popup({ offset: size / 2 + 6, maxWidth: "320px" }).setDOMContent(popupNode(name, o, items, isSea));
    MAP_MARKERS.push(new MAPLIB.Marker({ element: el }).setLngLat(xy).setPopup(popup).addTo(MAP));
  });
  $("map-status").textContent = rows.filter(r => !r[3]).length + " countries and " + rows.filter(r => r[3]).length + " sea areas with activity in the last 72 hours";
}

async function openMap() {
  if (MAP) { MAP.resize(); renderMapData(); return; }
  if (MAP_LOADING) return;
  MAP_LOADING = true;
  try {
    $("map-status").textContent = "loading the map…";
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = MAPLIBRE_BASE + "maplibre-gl.css"; document.head.appendChild(css);
    MAPLIB = await import(MAPLIBRE_BASE + "maplibre-gl.mjs");
    MAP = new MAPLIB.Map({ container: "map", style: mapStyle(MAP_BASE), bounds: [[-18, -10], [106, 46]],
                           fitBoundsOptions: { padding: 10 }, attributionControl: { compact: true }, dragRotate: false });
    MAP.addControl(new MAPLIB.NavigationControl({ showCompass: false }), "top-right");
    MAP.addControl(new MAPLIB.ScaleControl(), "bottom-left");
    MAP.on("style.load", () => { applyMapLook(); if (MAP_SEAMARKS) addSeamarks(); });
    MAP.once("load", renderMapData);
    document.querySelectorAll("[data-base]").forEach(b => b.addEventListener("click", () => setBase(b.dataset.base)));
    $("seamarks").addEventListener("click", toggleSeamarks);
  } catch (e) {
    $("map-status").textContent = "The map could not be loaded. Check your connection and reload the page.";
    MAP = null; MAP_LOADING = false;
  }
}

if (location.hash === "#map") openMap();    // direct link to the Map tab
