// Corridor Analysis: shared scoring helpers (used by the monitor, the homepage and the trackers page).
// Scores measure the volume and severity of recent reporting. They are not forecasts.
// SCORE-START
const THEME_W = { "Security & conflict": 3, "Weapons & nuclear": 3, "Political": 2, "Maritime & chokepoints": 2,
  "Humanitarian & social": 2, "Cyber & information": 1.5, "Economic": 1.5, "Diplomatic & legal": 1.5,
  "Trade, energy & supply chain": 1, "Imagery & OSINT methods": 0.5 };
const WINDOW_H = 72, HALF_LIFE_H = 24, K_COUNTRY = 60, HOME_DISCOUNT = 0.5, TREND_MIN = 5;   // K_COUNTRY: raise it if too many countries read 'Severe'

function itemWeight(i, now) {
  const ws = (i.themes || []).map(t => THEME_W[t] || 1).sort((a, b) => b - a);
  if (!ws.length) return 0;
  let w = ws[0] + 0.3 * ws.slice(1).reduce((a, b) => a + b, 0);
  if (i.high) w *= 2;
  const age = Math.max(0, (now - new Date(i.ts || i.fetched_at)) / 36e5);
  if (isNaN(age) || age > WINDOW_H) return 0;
  return w * Math.pow(0.5, age / HALF_LIFE_H);
}

function computeThreat(items, now, home, field, keep) {
  now = now || Date.now(); home = home || {}; field = field || "countries";
  const by = {};
  items.forEach(i => {
    const w = itemWeight(i, now); if (!w) return;
    (i[field] || []).forEach(c => {
      if (keep && !keep(c)) return;
      const o = by[c] || (by[c] = { raw: 0, n: 0, hi: 0, foreign: new Set(), local: new Set() });
      const local = home[i.source] === c;          // outlet reporting on its own country
      o.raw += local ? w * HOME_DISCOUNT : w;
      o.n++; if (i.high) o.hi++;
      (local ? o.local : o.foreign).add(i.source);
    });
  });
  Object.values(by).forEach(o => {
    o.raw *= 1 + 0.15 * Math.min(Math.max(o.foreign.size - 1, 0), 5);   // only outside outlets confirm
    o.score = Math.round(100 * (1 - Math.exp(-o.raw / K_COUNTRY)));
  });
  const top = Object.values(by).map(o => o.score).sort((a, b) => b - a).slice(0, 10);
  return { by, global: Math.round(top.reduce((a, b) => a + b, 0) / 10) };
}

// the same scores as they stood 24 hours ago, for the trend arrows
function computeThreatPrev(items, now, home, field, keep) {
  const then = (now || Date.now()) - 864e5;
  return computeThreat(items.filter(i => new Date(i.ts || i.fetched_at) <= then), then, home, field, keep);
}

function threatLevel(s) { return s < 20 ? "Low" : s < 40 ? "Guarded" : s < 60 ? "Elevated" : s < 80 ? "High" : "Severe"; }
function levelColor(s) {
  return s < 20 ? "var(--lvl-low)" : s < 40 ? "var(--lvl-guarded)" : s < 60 ? "var(--lvl-elevated)" : s < 80 ? "var(--lvl-high)" : "var(--lvl-severe)";
}
// SCORE-END
