// Corridor Analysis: sub-regions of the focus area (bounds = [[west, south], [east, north]]).
const SUBREGIONS = {
  "Levant": { countries: ["Israel", "Palestine", "Lebanon", "Syria", "Jordan"], seas: ["Mediterranean Sea"], bounds: [[33, 29], [42.5, 37.5]] },
  "Gulf, Iraq & Iran": { countries: ["Iran", "Iraq", "Saudi Arabia", "United Arab Emirates", "Qatar", "Bahrain", "Kuwait", "Oman"], seas: ["Persian Gulf", "Strait of Hormuz", "Gulf of Oman"], bounds: [[43, 21], [63, 34]] },
  "North Africa": { countries: ["Morocco", "Algeria", "Tunisia", "Libya", "Egypt", "Mauritania", "Western Sahara"], seas: ["Suez Canal", "Mediterranean Sea"], bounds: [[-18, 18], [37, 38]] },
  "Turkey & East Med": { countries: ["Turkey", "Cyprus", "Greece"], seas: ["Aegean Sea", "Bosphorus Strait", "Mediterranean Sea"], bounds: [[19, 33], [45, 43]] },
  "Red Sea & Horn": { countries: ["Yemen", "Sudan", "Eritrea", "Ethiopia", "Djibouti", "Somalia", "Somaliland"], seas: ["Red Sea", "Bab el-Mandeb", "Gulf of Aden", "Horn of Africa", "Suez Canal"], bounds: [[32, -2], [54, 24]] },
  "South Asia": { countries: ["Pakistan", "India", "Afghanistan", "Bangladesh", "Nepal", "Sri Lanka", "Bhutan", "Maldives"], seas: ["Arabian Sea", "Bay of Bengal", "Palk Strait"], bounds: [[60, 0], [95, 38]] },
  "Indian Ocean & Malacca": { countries: ["Maldives", "Sri Lanka"], seas: ["Indian Ocean", "Strait of Malacca", "Andaman Sea", "Arabian Sea", "Bay of Bengal"], bounds: [[45, -12], [108, 24]] },
};

function inSubOf(i, s) {          // does a story belong to a sub-region (by country or sea area)?
  return (i.countries || []).some(c => s.countries.includes(c)) || (i.seas || []).some(x => s.seas.includes(x));
}
