# Alerts (email recommended, Telegram optional)

When a new HIGH-priority story appears (coup attempt, martial law, missile test, internet shutdown, and so on),
the monitor sends ONE email per run listing all new HIGH stories, with country, headline, source and link.
Only stories published in the last 6 hours are included. The very first run never sends alerts.

## Email setup with Gmail (about 5 minutes)
Use a separate Gmail account just for sending (for example corridor.alerts@gmail.com), not your main one.
1. Sign in to that Gmail account and open https://myaccount.google.com/security
2. Turn on **2-Step Verification** (required for app passwords).
3. Open https://myaccount.google.com/apppasswords, name it "OSINT monitor", click Create.
   Google shows a 16-character password. Copy it WITHOUT the spaces.
4. In your GitHub repo: **Settings -> Secrets and variables -> Actions -> Repository secrets -> New repository secret**.
   Create these:
   - `SMTP_USER` = the sender Gmail address
   - `SMTP_PASSWORD` = the 16-character app password
   - `ALERT_EMAIL_TO` = where alerts go (your own address; several allowed, separated by commas). Optional: if missing, alerts go to SMTP_USER.
5. Make sure `fetch.py` and `.github/workflows/update.yml` are the latest versions.
6. **Actions -> Update feed -> Run workflow**, tick "Also send a test alert", run.
   The step "Test alert" should print `Email test: sent`. Check Inbox and Spam.

## Other email providers (optional secrets)
`SMTP_HOST` and `SMTP_PORT` default to Gmail (smtp.gmail.com, 465). For another provider set both secrets,
for example Brevo: host `smtp-relay.brevo.com`, port `587`, and use that service's SMTP login and key as SMTP_USER / SMTP_PASSWORD.
Port 465 uses SSL; any other port uses STARTTLS.

## Choosing what you get
In `fetch.py`, near `ALERT_COUNTRIES`:
- `ALERT_COUNTRIES = []` means every HIGH story.
- `ALERT_COUNTRIES = ["Pakistan", "India", "Afghanistan"]` means only HIGH stories mentioning those countries.
- `ALERT_MAX_AGE_H` (freshness) and `ALERT_MAX_PER_RUN` (stories per email) can be changed too.
Which phrases count as HIGH is set in the `HIGH` list in `fetch.py`.

## Telegram (optional extra)
Create a bot with @BotFather, press Start on it, get your numeric ID from @userinfobot, and save secrets
`TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID`. Works alongside email.

## Good to know
- Alerts arrive after the next scheduled run, usually 15 to 45 minutes after publication.
- Credentials live only in GitHub Secrets. Never put them in a file in the repo.
- With no secrets set, alerts are skipped and the site still works.
- Emails are automatic keyword matches from public feeds and are not verified.

## Subscriber email list (Buttondown)
Visitors subscribe from the **Subscribe** tab of the site (link: your-site/#subscribe). Their addresses stay with Buttondown, never in your repo.
1. Create a free account at buttondown.com (free for the first 100 subscribers) and pick your newsletter address.
2. In Buttondown's settings, find the API section and create an API key. Copy it.
3. GitHub: Settings -> Secrets and variables -> Actions -> New repository secret: `BUTTONDOWN_API_KEY` = the key.
4. Make sure `.github/workflows/update.yml` has the line `BUTTONDOWN_API_KEY: ${{ secrets.BUTTONDOWN_API_KEY }}` under `env:`.
5. In `monitor.html` set `const SUBSCRIBE_URL = "https://buttondown.com/yourname";` (your public signup page).
6. Test: Actions -> Update feed -> Run workflow with the test box ticked. The step prints `Buttondown test: draft created`.
   This only creates a DRAFT in Buttondown (Emails -> Drafts). Delete it. Nothing is sent to anyone.
How sending works: new HIGH stories are queued and sent as ONE email at most every 6 hours (`SUBSCRIBER_MIN_INTERVAL_H` in `fetch.py`).
Queued stories older than 24 hours are dropped. The first run after setup sends nothing. Your own email/Telegram alerts keep working separately.
