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

// Markers sit at country and sea-area centres ([longitude, latitude]), not at exact event locations.
const COUNTRY_XY = {
  "Morocco": [-6.5, 32], "Algeria": [2.6, 28], "Tunisia": [9.5, 34], "Libya": [17.2, 27], "Egypt": [30.5, 26.8],
  "Sudan": [30, 15.5], "Western Sahara": [-13.2, 24.5], "Mauritania": [-10.9, 20.3], "Palestine": [35.3, 32.1],
  "Israel": [34.8, 30.9], "Lebanon": [35.8, 33.9], "Syria": [38.5, 35], "Jordan": [36.8, 31.2], "Iraq": [43.7, 33],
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


// Simplified coastlines for the small locator maps ([longitude, latitude]); not for navigation.
const LAND = {
  eurasia: [[-1.2,46],[108,46],[108,20],[106,11],[105,9],[104,2],[103.8,1.3],[101,3],[100,6],[98.5,8],[98,14],[97,17],[94,16],[94,19.5],[92,21],[90.5,22],[88.5,21.7],[86.5,20],[83,17.5],[80.2,15.5],[80.3,13],[79.8,10.5],[78,8.3],[77.5,8.1],[76.3,9.9],[74.8,12.5],[73.5,16],[72.8,19],[72.8,21],[70.5,21],[69,22.4],[68.2,23.6],[66.5,25.3],[62,25.2],[58,25.6],[57,27],[55,26.7],[52.5,27.5],[50,29.8],[48.5,30],[47.7,29],[48.5,28],[50,26.5],[51,24.6],[51.6,24.2],[54,24.1],[55.5,25],[56.3,26.2],[56.4,24.5],[58.5,23.5],[59.8,22.4],[58.3,20.3],[57.7,18.8],[55.5,17.5],[52.5,16],[49,14.5],[45,12.9],[43.4,12.7],[42.7,15],[41.5,17.5],[39.5,21.5],[37,25.5],[35.2,28],[34.9,29.5],[34.2,31.3],[34.9,32.5],[35.5,34],[36.1,36],[34,36.2],[32,36.1],[30,36.3],[28,36.6],[27,37.7],[26.3,39],[26.2,40.2],[24,40.7],[23,40],[23.7,38],[22.5,36.5],[21.2,37.5],[21,39],[19.8,40.4],[19.3,41.8],[18.5,42.4],[15.5,44],[13.7,45.2],[13.5,43.5],[14.2,42],[16.2,41.5],[18.5,40.1],[17,39],[16.6,38.4],[15.7,37.9],[16,39],[15.6,40.1],[14.3,40.8],[12.3,41.8],[10.5,43],[9,44.3],[7.5,43.8],[6,43.1],[3.2,43.2],[3,42],[0.5,40.5],[-0.3,39.5],[-0.7,37.6],[-2.2,36.7],[-5.4,36],[-6.3,36.6],[-7.5,37.2],[-8.9,37],[-9.4,38.7],[-8.8,41],[-9,43],[-8,43.8],[-1.8,43.4]],
  africa: [[-5.4,35.9],[-1,35.3],[2,36.8],[10,37.3],[11,35],[10.3,33.5],[13.2,32.9],[19,30.3],[20,32.2],[23,32.7],[25.2,31.6],[29,30.9],[31.3,31.5],[32.3,31.2],[32.6,29.9],[34,27],[35.6,24],[37.3,21],[38.8,18],[39.8,15.5],[41.5,13.5],[43.1,12.7],[44.5,10.7],[47,11.2],[51.2,11.8],[50.5,9],[49,6],[47.5,4],[45.5,2],[42,-1],[40.5,-5],[39.5,-12],[13.5,-12],[12,-5],[9,-1],[9.5,4],[6,4.4],[2,6],[-3,5],[-8,4.5],[-12,7.5],[-15,11],[-17.2,14.6],[-16.5,19],[-17,21],[-13,27.7],[-10,29.5],[-9.8,31],[-8,33.5],[-6,35.7]],
  blacksea: [[27.8,42.5],[28.5,44],[30,45.3],[33,46],[35.5,45.3],[37.8,44.6],[41.5,42],[41.2,41],[36,41.4],[32,41.9],[29.2,41.2],[28.2,41.5]],
  caspian: [[47.5,46],[50,46],[53,45.5],[53,42],[54,40],[53.5,37],[51,36.7],[49,37.5],[48.7,40],[49.5,41.2],[48,42.5],[47.5,44.5]],
  redsea: [[32.6,29.9],[34,27],[35.6,24],[37.3,21],[38.8,18],[39.8,15.5],[41.5,13.5],[43.1,12.7],[42.7,15],[41.5,17.5],[39.5,21.5],[37,25.5],[35.2,28],[34.9,29.5]],
};
