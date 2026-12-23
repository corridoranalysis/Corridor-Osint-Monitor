// Corridor Analysis: analyst notes (notes.md) parsing helpers.
// NOTES-START
const NOTE_LEVELS = ["Low", "Guarded", "Elevated", "High", "Severe"];
const COUNTRY_ALIASES = { us: "United States", usa: "United States", america: "United States", uk: "United Kingdom",
  britain: "United Kingdom", uae: "United Arab Emirates", drc: "DR Congo", burma: "Myanmar", turkiye: "Turkey", "türkiye": "Turkey" };
const yes = v => /^(yes|true|1)$/i.test((v || "").trim());

// Split notes.md into raw notes: "## Title", then "key: value" lines, a blank line, then the body.
function parseNotes(txt) {
  const notes = []; let cur = null;
  txt.replace(/\r/g, "").split("\n").forEach(line => {
    const h = line.match(/^##\s+(.+)$/);
    if (h) { cur = { title: h[1].trim(), meta: {}, body: [], inMeta: true }; notes.push(cur); return; }
    if (!cur) return;
    if (cur.inMeta) {
      const m = line.match(/^([A-Za-z_]+):\s*(.*)$/);
      if (m) { cur.meta[m[1].toLowerCase()] = m[2].trim(); return; }
      if (line.trim() === "") { if (Object.keys(cur.meta).length) cur.inMeta = false; return; }
      cur.inMeta = false;
    }
    cur.body.push(line);
  });
  return notes;
}

// Validate and tidy. Drops drafts and expired notes. 'known' = country labels the site already uses.
function cleanNotes(raw, known, now) {
  const lc = {}; known.forEach(k => { lc[k.toLowerCase()] = k; });
  const isDate = s => /^\d{4}-\d{2}-\d{2}$/.test(s || "");
  const out = [];
  raw.forEach(n => {
    const m = n.meta;
    if (yes(m.draft)) return;
    const ex = isDate(m.expires) ? new Date(m.expires + "T23:59:59Z") : null;
    if (ex && ex < now) return;
    const countries = (m.countries || "").split(",").map(s => s.trim()).filter(Boolean)
      .map(s => COUNTRY_ALIASES[s.toLowerCase()] || lc[s.toLowerCase()] || s);
    out.push({
      title: n.title,
      date: isDate(m.date) ? new Date(m.date + "T00:00:00Z") : null,
      countries,
      level: NOTE_LEVELS.find(l => l.toLowerCase() === (m.level || "").toLowerCase()) || "",
      conf: ["Low", "Medium", "High"].find(c => c.toLowerCase() === (m.confidence || "").toLowerCase()) || "",
      links: (m.links || "").split(/[\s,]+/).filter(u => /^https?:\/\/\S+$/i.test(u)),
      paras: n.body.join("\n").split(/\n\s*\n/).map(p => p.replace(/\n/g, " ").trim()).filter(Boolean),
      pinned: yes(m.pinned),
    });
  });
  out.sort((a, b) => (b.pinned - a.pinned) || ((b.date || 0) - (a.date || 0)));
  return out;
}

// Your latest level for a country, ignored once it is more than 30 days old.
function latestLevelFor(notes, country, now) {
  const fresh = notes.filter(n => n.level && n.countries.includes(country) && (!n.date || now - n.date < 30 * 864e5));
  fresh.sort((a, b) => (b.date || 0) - (a.date || 0));
  return fresh.length ? { level: fresh[0].level, date: fresh[0].date } : null;
}
// NOTES-END
