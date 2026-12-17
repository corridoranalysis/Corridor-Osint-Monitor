# Telegram alerts (optional, free)

You get a Telegram message when a new HIGH-priority story appears (coup, martial law, missile test, internet shutdown, and so on).
Only stories published in the last 6 hours are sent, at most 8 per run. The first run never sends alerts, so you are not flooded with old news.

## Setup (about 5 minutes)
1. In Telegram, open **@BotFather**, send `/newbot`, choose a name and a username ending in `bot`. BotFather replies with a **token**. Treat it like a password.
2. Open your new bot and press **Start**. A bot cannot message you until you do this.
3. Find your **chat ID**: message **@userinfobot**, which replies with your numeric ID.
4. In your GitHub repo: **Settings -> Secrets and variables -> Actions -> New repository secret**. Create two secrets:
   - `TELEGRAM_BOT_TOKEN` = the token from step 1
   - `TELEGRAM_CHAT_ID` = the number from step 3
5. Upload the new `update.yml` (it passes the secrets to the script) and `fetch.py`.
6. **Actions -> Update feed -> Run workflow**, tick **"Also send a Telegram test message"**, run. You should get a test message within a minute.

## Choosing what you get
In `fetch.py`, near `ALERT_COUNTRIES`:
- `ALERT_COUNTRIES = []` alerts on every HIGH story.
- `ALERT_COUNTRIES = ["Pakistan", "India", "Afghanistan"]` alerts only for HIGH stories that mention those countries.
- `ALERT_MAX_AGE_H` and `ALERT_MAX_PER_RUN` control freshness and volume.
Which phrases count as HIGH is set in the `HIGH` list in `fetch.py`.

## Good to know
- Alerts arrive after the next scheduled run, usually 15 to 45 minutes after the story is published.
- Never put the token in a file in the repo. If it leaks, send `/revoke` to BotFather to get a new one, and update the GitHub secret.
- No secrets set means alerts are skipped silently; the site still works.
