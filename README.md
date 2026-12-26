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

## Corridor Analysis site

| File | What it is |
|---|---|
| `index.html` | Homepage: live corridor route, today's picture, the eight atlas plates, method, "Ask the desk" |
| `atlas.html`, `atlas.css`, `atlas.js` | The Atlas: map-first monitor with overview, feed, field notes and subscribe dialog |
| `methodology.html` | How stories are collected, tagged and scored, and the limits |
| `site.css`, `site.js` | Shared design, header, footer, corridor diagram and data helpers |
| `scoring.js`, `regions.js`, `notes.js` | Scoring, sub-regions and map coordinates, and field-note parsing |
| `fetch.py`, `items.json`, `notes.md` | The data job, its output, and your field notes |
| `vendor/` | The map library (MapLibre GL JS 5.24.2, single file, BSD licence), hosted on this site so the map never depends on a third-party CDN |
| `monitor.html`, `trackers.html` | Redirects, so old links still work |

## Switching features on (top of `site.js`)
- `subscribeUrl`: your Buttondown page. The header Subscribe button then goes straight to it, and the Atlas dialog shows the signup button.
- `briefingFormUrl`: a free Formspree or Web3Forms endpoint; switches the "Ask the desk" form on.
- `contactEmail`: optional public address; if there is no form endpoint the homepage shows an "Email the desk" button.
- `social`: full profile URLs for Instagram, LinkedIn or X; empty ones are not shown.

## Atlas deep links
`atlas.html#sub=Levant`, `#country=Yemen`, `#sea=Red%20Sea`, `#tab=feed`, `#tab=notes`, `#layers=seas,choke`, `#subscribe=1`, `#scope=context`. The older `#map&sub=...` form still works.

## Focus area and sub-regions
The Atlas opens in Focus mode (MENA, South Asia, the Horn of Africa and the adjacent seas). Context shows the rest of the world and All shows both. Chips narrow Focus to a sub-region (Levant; Gulf, Iraq & Iran; North Africa; Turkey & East Med; Red Sea & Horn; South Asia; Indian Ocean & Malacca). Edit `SUBREGIONS` in `regions.js`; the focus countries and seas live in `fetch.py` (`FOCUS_COUNTRIES`, `SEA_DATA`).

## Field notes
Edit `notes.md` (pencil icon on GitHub). Each note has a title, a few fields (date, countries or sea areas, your level, confidence, links) and your text. Notes appear in the Atlas and on the homepage within a couple of minutes. See the instructions at the top of `notes.md`.

## Reading the scores
Bars and pills are coloured by level (green Low, yellow Guarded, orange Elevated, red High, magenta Severe). Arrows compare with 24 hours ago. A country's own media count half and do not count as independent confirmation (`SOURCE_HOME` in `fetch.py`). Sources that failed in the last run are listed in the Atlas with the reason.
