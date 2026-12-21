// Corridor OSINT Monitor: interactive map.
// The map library is downloaded only when the Map tab is first opened. Uses globals from index.html
// ($, DATA, scope, subregion, SUBREGIONS, scopeItems, countryKeep, seaKeep, computeThreat, threatLevel, levelColor,
//  analystLevel, mk, ago, render, updateCountries, updateSeas, PAGE, shown).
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
const CHOKEPOINTS = ["Suez Canal", "Bosphorus Strait", "Bab el-Mandeb", "Strait of Hormuz", "Strait of Malacca", "Palk Strait"];
const DEFAULT_BOUNDS = [[-18, -10], [106, 46]];

let MAP = null, MAPLIB = null, MAP_BASE = "dark", MAP_SEAMARKS = false, MAP_MARKERS = [], MAP_BY = {}, MAP_LOADING = false;
const MAP_LAYERS = { countries: true, seas: true, chokepoints: true, high: false };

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
  return "https://tiles.openfreemap.org/styles/positron";     // "dark": the clean light style, darkened below
}

function applyMapLook() {          // dark = the light map inverted; markers are page elements, so they keep their colours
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

// What is on the map: the current scope and region, the chosen time window, optionally HIGH-priority stories only.
function mapItems() {
  const hours = +($("mapwindow").value || 72), now = Date.now();
  return scopeItems().filter(i => (!MAP_LAYERS.high || i.high) && now - new Date(i.ts || i.fetched_at) <= hours * 36e5);
}

function popupNode(name, o, items, isSea) {
  const d = mk("div", "pop");
  d.appendChild(mk("b", "", name));
  const an = analystLevel(name);
  const lv = mk("div", "pmeta", o ? o.score + " " + threatLevel(o.score) + " · " + o.n + " stories" + (o.hi ? ", " + o.hi + " HIGH" : "") + (an ? " · analyst: " + an.level : "")
                                  : "no stories in this view" + (an ? " · analyst: " + an.level : ""));
  if (o) lv.style.color = levelColor(o.score);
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

function addMarker(name, o, xy, isSea, items) {
  const size = o ? 16 + Math.round(o.score * 0.3) : 12;
  const el = mk("div", "mk" + (isSea ? " sea" : "") + (o ? "" : " ref") + (o && o.hi ? " pulse" : ""));
  el.style.width = size + "px"; el.style.height = size + "px";
  if (o) {
    const col = levelColor(o.score);
    el.style.borderColor = col; el.style.color = col;
    if (!isSea) el.style.background = "color-mix(in srgb, " + col + " 35%, transparent)";
  }
  el.title = name + (o ? ": " + o.score + " " + threatLevel(o.score) : "");
  if (!o || o.score >= 30) el.appendChild(mk("span", "mklab", name));
  const popup = new MAPLIB.Popup({ offset: size / 2 + 6, maxWidth: "320px" }).setDOMContent(popupNode(name, o, items, isSea));
  const m = new MAPLIB.Marker({ element: el }).setLngLat(xy).setPopup(popup).addTo(MAP);
  MAP_MARKERS.push(m); MAP_BY[name] = m;
}

function focusPlace(name) {         // fly to a place and open its popup
  const xy = COUNTRY_XY[name] || SEA_XY[name];
  if (!MAP || !xy) return;
  MAP.flyTo({ center: xy, zoom: Math.max(MAP.getZoom(), 4.5), duration: 800 });
  const m = MAP_BY[name];
  if (m) setTimeout(() => { const p = m.getPopup(); if (p && !p.isOpen()) m.togglePopup(); }, 850);
}

function flyToSub() {               // zoom to the chosen sub-region (or back to the whole focus area)
  if (!MAP) return;
  const sub = SUBREGIONS[subregion];
  MAP.fitBounds(sub ? sub.bounds : DEFAULT_BOUNDS, { padding: 24, duration: 900 });
}

function mapSearch() {
  const q = $("mapsearch").value.trim().toLowerCase();
  if (!q) return;
  const names = Object.keys(COUNTRY_XY).concat(Object.keys(SEA_XY));
  const name = names.find(n => n.toLowerCase() === q) || names.find(n => n.toLowerCase().startsWith(q));
  if (name) focusPlace(name);
}

function renderSide(items) {        // list of HIGH-priority stories in view; click one to fly to it
  const box = $("mapside"); box.innerHTML = "";
  box.appendChild(mk("b", "sidehead", "HIGH-priority stories in this view"));
  const rows = [];
  items.filter(i => i.high).sort((a, b) => (b.ts || "").localeCompare(a.ts || "")).forEach(i => {
    const place = (i.countries || []).find(c => MAP_BY[c]) || (i.seas || []).find(s => MAP_BY[s]);
    if (place) rows.push([i, place]);
  });
  if (!rows.length) box.appendChild(mk("div", "pmeta", "none in this view"));
  rows.slice(0, 12).forEach(([i, place]) => {
    const row = mk("div", "sideitem");
    const a = mk("a", "plink", i.title);
    if (/^https?:\/\//i.test(i.link)) { a.href = i.link; a.target = "_blank"; a.rel = "noopener noreferrer"; }
    row.appendChild(a);
    row.appendChild(mk("div", "pmeta", place + " · " + i.source + " · " + ago(i.ts || i.fetched_at)));
    const go = mk("button", "linkbtn", "show on map ↗");
    go.onclick = () => focusPlace(place);
    row.appendChild(go);
    box.appendChild(row);
  });
}

function renderMapData() {
  if (!MAP || !MAPLIB) return;
  MAP_MARKERS.forEach(m => m.remove()); MAP_MARKERS = []; MAP_BY = {};
  const now = Date.now(), home = (DATA.meta || {}).source_home || {}, items = mapItems();
  const cs = computeThreat(items, now, home, "countries", countryKeep()), ss = computeThreat(items, now, home, "seas", seaKeep());
  const rows = [];
  if (MAP_LAYERS.countries) Object.entries(cs.by).forEach(([n, o]) => { if (COUNTRY_XY[n]) rows.push([n, o, COUNTRY_XY[n], false]); });
  if (MAP_LAYERS.seas) Object.entries(ss.by).forEach(([n, o]) => { if (SEA_XY[n]) rows.push([n, o, SEA_XY[n], true]); });
  rows.sort((a, b) => a[1].score - b[1].score);               // strongest markers end up on top
  rows.forEach(([n, o, xy, isSea]) => addMarker(n, o, xy, isSea, items));
  if (MAP_LAYERS.chokepoints) {                               // reference markers for quiet chokepoints
    const sk = seaKeep();
    CHOKEPOINTS.forEach(n => { if (!MAP_BY[n] && (!sk || sk(n))) addMarker(n, null, SEA_XY[n], true, items); });
  }
  renderSide(items);
  $("map-status").textContent = rows.filter(r => !r[3]).length + " countries and " + rows.filter(r => r[3]).length + " sea areas with activity in the selected window";
}

function applyLayerParam() {       // e.g. monitor.html#map&layers=seas,chokepoints
  const l = hashInfo().params.layers;
  if (!l) return;
  const want = l.split(",");
  Object.keys(MAP_LAYERS).forEach(k => { MAP_LAYERS[k] = want.includes(k); });
  document.querySelectorAll("[data-layer]").forEach(b => b.classList.toggle("on", MAP_LAYERS[b.dataset.layer]));
}

async function openMap() {
  if (MAP) { MAP.resize(); renderMapData(); return; }
  if (MAP_LOADING) return;
  MAP_LOADING = true;
  try {
    $("map-status").textContent = "loading the map…";
    const css = document.createElement("link"); css.rel = "stylesheet"; css.href = MAPLIBRE_BASE + "maplibre-gl.css"; document.head.appendChild(css);
    MAPLIB = await import(MAPLIBRE_BASE + "maplibre-gl.mjs");
    applyLayerParam();
    MAP = new MAPLIB.Map({ container: "map", style: mapStyle(MAP_BASE), bounds: DEFAULT_BOUNDS,
                           fitBoundsOptions: { padding: 10 }, attributionControl: { compact: true }, dragRotate: false });
    MAP.addControl(new MAPLIB.NavigationControl({ showCompass: false }), "top-right");
    MAP.addControl(new MAPLIB.ScaleControl(), "bottom-left");
    MAP.on("style.load", () => { applyMapLook(); if (MAP_SEAMARKS) addSeamarks(); });
    MAP.once("load", () => { renderMapData(); if (subregion) flyToSub(); });
    document.querySelectorAll("[data-base]").forEach(b => b.addEventListener("click", () => setBase(b.dataset.base)));
    document.querySelectorAll("[data-layer]").forEach(b => b.addEventListener("click", () => {
      MAP_LAYERS[b.dataset.layer] = !MAP_LAYERS[b.dataset.layer];
      b.classList.toggle("on", MAP_LAYERS[b.dataset.layer]);
      renderMapData();
    }));
    $("seamarks").addEventListener("click", toggleSeamarks);
    $("mapwindow").addEventListener("change", renderMapData);
    $("mapsearch").addEventListener("change", mapSearch);
    Object.keys(COUNTRY_XY).concat(Object.keys(SEA_XY)).forEach(n => { const o = document.createElement("option"); o.value = n; $("maplist").appendChild(o); });
  } catch (e) {
    $("map-status").textContent = "The map could not be loaded. Check your connection and reload the page.";
    MAP = null; MAP_LOADING = false;
  }
}

if (hashInfo().tab === "map") openMap();    // direct link to the Map tab
