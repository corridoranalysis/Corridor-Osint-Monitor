# OSINT Monitor (static site)

A free news monitor: GitHub Actions fetches public RSS feeds every ~30 minutes,
saves matches to `items.json`, and GitHub Pages serves `index.html`.

## Files
- `fetch.py` : collects feeds, matches keywords, writes `items.json`
- `index.html` : the Terminal-style page (search, source filter, keyword chips)
- `.github/workflows/update.yml` : the schedule

## Set up from scratch
1. Create a free account at github.com.
2. Click **New repository**. Name it (e.g. `osint-monitor`), set it **Public**, tick "Add a README", create.
3. Add the files. Either:
   - **Add file → Upload files**: drag in `index.html`, `fetch.py`, and the `.github` folder, then commit; or
   - If the hidden `.github` folder won't upload: **Add file → Create new file**, type
     `.github/workflows/update.yml` as the name (the slashes create folders), paste the YAML, commit.
4. **Settings → Pages**: Source = "Deploy from a branch", Branch = `main`, folder = `/ (root)`, Save.
5. **Settings → Actions → General → Workflow permissions**: choose "Read and write permissions", Save.
6. **Actions** tab → "Update feed" → **Run workflow**. Wait for the green check (about a minute).
7. Open `https://<username>.github.io/<repo>/` (the first Pages deploy can take a few minutes).

## Customize
- Keywords: the `THEMES` block in `fetch.py` (see `KEYWORDS.md` for the full list). Add phrases as `"my phrase"` or `("my phrase", "other wording")`. Add exclusions in `EXCLUDE`.
- Sources: the `FEEDS` list in `fetch.py`. Each source is one line: `("Region", "Name", "feed URL")`. `SOURCES.md` lists them all.
- After a run, the site shows how many sources responded and lists any that failed. Fix or delete those lines.
- Colors: the `:root { ... }` block at the top of the CSS in `index.html`.
- Schedule: the `cron` line in `update.yml` (`*/30 * * * *` = every 30 min; keep it 15 min or more).

## Test on your computer
    python fetch.py                # creates items.json
    python -m http.server 8000     # then open http://localhost:8000

## Troubleshooting
- Page says it could not load items.json: run the workflow once (step 6).
- Workflow fails when pushing: do step 5.
- One feed fails: it is skipped and retried next run; check the Actions log for its error.
- Updates stop after ~60 days of repo inactivity: re-enable the workflow in the Actions tab.

## Country filter, threat score, alerts
- Each story is tagged with the countries it mentions. The site has a country filter and a country threat panel (scored in your browser from the last 72 hours of stories).
- Email (and optional Telegram) alerts for HIGH stories: see `ALERTS.md`.

## Reading the threat panel
- Bars are coloured by level (green Low, yellow Guarded, orange Elevated, red High, pink-red Severe). Arrows compare with 24 hours ago.
- A country's own media count half and do not count as independent confirmation (`SOURCE_HOME` in `fetch.py`).
- Sources that failed in the last run are listed on the site with the reason (HTTP 403, timeout, not a valid feed...).

## Your own analyst notes
Edit `notes.md` in the repo (pencil icon on GitHub). Each note has a title, a few fields (date, countries, your level, confidence, links) and your text. Notes appear on the site within a couple of minutes, filter by country, and show your own level next to the automated score. See the instructions at the top of `notes.md`.

## Subscribe tab
The site has a Monitor tab and a Subscribe tab. Email signups go through Buttondown (see `ALERTS.md`).

## Regional focus
The site opens in Focus mode: MENA, South Asia and the adjacent seas (Mediterranean, Aegean, Bosphorus, Red Sea, Gulf of Aden, Horn of Africa, Persian Gulf, Hormuz, Arabian Sea, Indian Ocean, Bay of Bengal, Malacca and more). Switch to Global context or Everything with the buttons at the top. Edit `FOCUS_COUNTRIES` and `SEA_DATA` in `fetch.py` to change the scope, and `TAGLINE` in `monitor.html` for the line under the name.

## Map tab
`map.js` powers the Map tab (upload it together with `monitor.html`). Basemaps: OpenFreeMap vector styles (free, no key) and NASA GIBS satellite imagery; optional OpenSeaMap seamarks. Markers sit at country and sea-area centres, not exact event locations. Coordinates are in `COUNTRY_XY` and `SEA_XY` at the top of `map.js`.

## Regions and sub-regions
The monitor covers every region. It opens in Focus mode (MENA, South Asia, the Horn of Africa and the adjacent seas); Global context shows the rest of the world, and Everything shows both. In Focus mode, chips narrow the view to a sub-region (Levant; Gulf, Iraq & Iran; North Africa; Turkey & East Med; Red Sea & Horn; South Asia; Indian Ocean & Malacca). Sub-regions are defined in `SUBREGIONS` in `regions.js`.

## Subscribe button
The header has a Subscribe button that opens the Subscribe tab. The tab's email button turns on when `SUBSCRIBE_URL` in `monitor.html` is set to your Buttondown page (see `ALERTS.md`).

## Site structure
| File | What it is |
|---|---|
| `index.html` | Homepage: live snapshot, chokepoints, what we do, method, briefing request |
| `trackers.html` | Live theatre trackers: each card opens the map and feed already filtered |
| `methodology.html` | How stories are collected, tagged and scored, and the limits |
| `monitor.html` | The live monitor: feed, map, analyst notes, subscribe tab |
| `site.css`, `site.js` | Shared design, header, footer and live-data helpers |
| `scoring.js`, `regions.js` | Scoring and sub-region definitions shared by every page |
| `map.js` | The interactive map |
| `fetch.py`, `items.json`, `notes.md` | Data job, its output, and your analyst notes |

## Switching site features on (top of `site.js`)
- `briefingFormUrl`: paste a free Formspree or Web3Forms endpoint to switch the briefing form on.
- `contactEmail`: optional public address; if there is no form endpoint the homepage shows an "Email us" button.
- `social`: full profile URLs for Instagram, LinkedIn or X; empty ones are not shown.

## Deep links into the monitor
`monitor.html#map&sub=Levant`, `monitor.html#map&layers=seas,chokepoints`, `monitor.html#monitor&country=Yemen`, `monitor.html#monitor&sea=Red%20Sea`.
