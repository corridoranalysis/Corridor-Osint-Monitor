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
- Sources and keywords: top of `fetch.py` (`FEEDS`, `KEYWORDS`).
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
