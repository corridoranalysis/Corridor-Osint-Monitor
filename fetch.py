"""
Global OSINT news collector. Reads public RSS/Atom feeds in parallel, keeps
items that match the THEMES phrases, and writes items.json for the static site.
Standard library only.   Run locally:  python fetch.py
"""
import hashlib
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# ---- EDIT THESE ---------------------------------------------------------
# (region, source name, feed URL). One line per source; add your own freely.
FEEDS = [
    # Global
    ("Global", "BBC World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Global", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Global", "The Guardian", "https://www.theguardian.com/world/rss"),
    ("Global", "DW", "https://rss.dw.com/xml/rss-en-all"),
    ("Global", "France 24", "https://www.france24.com/en/rss"),
    ("Global", "UN News", "https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    ("Global", "NPR World", "https://feeds.npr.org/1004/rss.xml"),
    # North America
    ("North America", "CBC World", "https://www.cbc.ca/webfeed/rss/rss-world"),
    ("North America", "PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/world"),
    ("North America", "Mexico News Daily", "https://mexiconewsdaily.com/feed/"),
    ("North America", "Global News Canada", "https://globalnews.ca/world/feed/"),
    # Central America
    ("Central America", "Tico Times", "https://ticotimes.net/feed"),
    ("Central America", "Breaking Belize News", "https://www.breakingbelizenews.com/feed/"),
    ("Central America", "Newsroom Panama", "https://www.newsroompanama.com/feed"),
    # Caribbean
    ("Caribbean", "Jamaica Gleaner", "https://jamaica-gleaner.com/feed"),
    ("Caribbean", "Jamaica Observer", "https://www.jamaicaobserver.com/feed/"),
    ("Caribbean", "Stabroek News", "https://www.stabroeknews.com/feed/"),
    ("Caribbean", "Barbados Today", "https://barbadostoday.bb/feed/"),
    ("Caribbean", "Haitian Times", "https://haitiantimes.com/feed/"),
    ("Caribbean", "Havana Times", "https://havanatimes.org/feed/"),
    # South America
    ("South America", "MercoPress", "https://en.mercopress.com/rss"),
    ("South America", "Rio Times", "https://www.riotimesonline.com/feed/"),
    ("South America", "Buenos Aires Times", "https://www.batimes.com.ar/feed"),
    ("South America", "Colombia Reports", "https://colombiareports.com/feed/"),
    # Latin America (pan-regional)
    ("Latin America", "InSight Crime", "https://insightcrime.org/feed/"),
    ("Latin America", "Americas Quarterly", "https://www.americasquarterly.org/feed/"),
    ("Latin America", "Latin America Reports", "https://latinamericareports.com/feed/"),
    # Europe
    ("Europe", "Euronews", "https://www.euronews.com/rss"),
    ("Europe", "Politico Europe", "https://www.politico.eu/feed/"),
    ("Europe", "Kyiv Independent", "https://kyivindependent.com/news-archive/rss/"),
    ("Europe", "Balkan Insight", "https://balkaninsight.com/feed/"),
    ("Europe", "Notes from Poland", "https://notesfrompoland.com/feed/"),
    ("Europe", "Brussels Times", "https://www.brusselstimes.com/feed"),
    ("Europe", "TheJournal.ie", "https://www.thejournal.ie/feed/"),
    # Africa (pan-African)
    ("Africa", "Africanews", "https://www.africanews.com/feed/rss"),
    ("Africa", "The Africa Report", "https://www.theafricareport.com/feed/"),
    # Sub-Saharan Africa
    ("Sub-Saharan Africa", "Premium Times", "https://www.premiumtimesng.com/feed"),
    ("Sub-Saharan Africa", "Guardian Nigeria", "https://guardian.ng/feed"),
    ("Sub-Saharan Africa", "TheCable", "https://www.thecable.ng/feed"),
    ("Sub-Saharan Africa", "Capital FM Kenya", "https://www.capitalfm.co.ke/news/feed/"),
    ("Sub-Saharan Africa", "MyJoyOnline", "https://www.myjoyonline.com/feed/"),
    ("Sub-Saharan Africa", "Addis Standard", "https://addisstandard.com/feed/"),
    ("Sub-Saharan Africa", "Nile Post", "https://nilepost.co.ug/feed/"),
    ("Sub-Saharan Africa", "Sudan Tribune", "https://sudantribune.com/feed/"),
    # Southern Africa
    ("Southern Africa", "Mail & Guardian", "https://mg.co.za/feed/"),
    ("Southern Africa", "Daily Maverick", "https://www.dailymaverick.co.za/dmrss/"),
    ("Southern Africa", "News24", "https://feeds.news24.com/articles/news24/TopStories/rss"),
    ("Southern Africa", "NewZimbabwe", "https://www.newzimbabwe.com/feed/"),
    ("Southern Africa", "Club of Mozambique", "https://clubofmozambique.com/feed/"),
    ("Southern Africa", "The Namibian", "https://www.namibian.com.na/feed/"),
    ("Southern Africa", "Lusaka Times", "https://www.lusakatimes.com/feed/"),
    # Middle East & North Africa
    ("MENA", "Middle East Eye", "https://www.middleeasteye.net/rss"),
    ("MENA", "Times of Israel", "https://www.timesofisrael.com/feed/"),
    ("MENA", "Jerusalem Post", "https://www.jpost.com/rss/rssfeedsfrontpage.aspx"),
    ("MENA", "Arab News", "https://www.arabnews.com/rss.xml"),
    ("MENA", "The New Arab", "https://www.newarab.com/rss"),
    ("MENA", "Al-Monitor", "https://www.al-monitor.com/rss"),
    ("MENA", "Asharq Al-Awsat", "https://english.aawsat.com/feed"),
    ("MENA", "Egypt Independent", "https://egyptindependent.com/feed/"),
    ("MENA", "Morocco World News", "https://www.moroccoworldnews.com/feed"),
    ("MENA", "The National (UAE)", "https://www.thenationalnews.com/rss"),
    ("MENA", "L'Orient Today", "https://today.lorientlejour.com/rss"),
    # South Asia
    ("South Asia", "Dawn", "https://www.dawn.com/feeds/home/"),
    ("South Asia", "Express Tribune", "https://tribune.com.pk/feed/home"),
    ("South Asia", "The Hindu", "https://www.thehindu.com/news/feeder/default.rss"),
    ("South Asia", "Hindustan Times", "https://www.hindustantimes.com/feeds/rss/world-news/rssfeed.xml"),
    ("South Asia", "Indian Express", "https://indianexpress.com/section/world/feed/"),
    ("South Asia", "Daily Star Bangladesh", "https://www.thedailystar.net/frontpage/rss.xml"),
    ("South Asia", "Kathmandu Post", "https://kathmandupost.com/rss"),
    ("South Asia", "Pajhwok Afghan News", "https://pajhwok.com/feed"),
    ("South Asia", "Ariana News", "https://ariananews.af/feed"),
    # TOLOnews has no official feed we could confirm; this is an UNOFFICIAL Google News search feed.
    ("South Asia", "TOLOnews", "https://news.google.com/rss/search?q=site:tolonews.com&hl=en-US&gl=US&ceid=US:en"),
    ("South Asia", "Kuensel (Bhutan)", "https://kuenselonline.com/feed/"),
    ("South Asia", "EconomyNext (Sri Lanka)", "https://economynext.com/feed/"),
    # Southeast Asia
    ("Southeast Asia", "Straits Times", "https://www.straitstimes.com/news/asia/rss.xml"),
    ("Southeast Asia", "CNA", "https://www.channelnewsasia.com/rssfeeds/8395986"),
    ("Southeast Asia", "Antara", "https://en.antaranews.com/rss/news.xml"),
    ("Southeast Asia", "Bangkok Post", "https://www.bangkokpost.com/rss/data/topstories.xml"),
    ("Southeast Asia", "Rappler", "https://www.rappler.com/feed/"),
    ("Southeast Asia", "VnExpress International", "https://e.vnexpress.net/rss/news.rss"),
    ("Southeast Asia", "The Irrawaddy", "https://www.irrawaddy.com/feed"),
    ("Southeast Asia", "Mizzima", "https://eng.mizzima.com/feed"),
    ("Southeast Asia", "Khmer Times", "https://www.khmertimeskh.com/feed/"),
    # East Asia
    ("East Asia", "SCMP Asia", "https://www.scmp.com/rss/91/feed"),
    ("East Asia", "Japan Times", "https://www.japantimes.co.jp/feed/"),
    ("East Asia", "Yonhap", "https://en.yna.co.kr/RSS/news.xml"),
    ("East Asia", "Korea Herald", "https://www.koreaherald.com/common/rss_xml.php?ct=102"),
    ("East Asia", "Taipei Times", "https://www.taipeitimes.com/xml/index.rss"),
    ("East Asia", "Focus Taiwan", "https://focustaiwan.tw/rss"),
    ("East Asia", "Hong Kong Free Press", "https://hongkongfp.com/feed/"),
    ("East Asia", "Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar"),
    ("East Asia", "NHK World", "https://www3.nhk.or.jp/nhkworld/en/news/feeds/"),
    # Asia-Pacific (pan-regional)
    ("Asia-Pacific", "The Diplomat", "https://thediplomat.com/feed/"),
    # Central Asia
    ("Central Asia", "Eurasianet", "https://eurasianet.org/rss.xml"),
    ("Central Asia", "The Astana Times", "https://astanatimes.com/feed/"),
    ("Central Asia", "Times of Central Asia", "https://timesca.com/feed/"),
    # North Asia (Russia, Mongolia)
    ("North Asia", "The Moscow Times", "https://www.themoscowtimes.com/rss/news"),
    ("North Asia", "Meduza", "https://meduza.io/rss/en/all"),
    # Eurasia (Caucasus, Turkey)
    ("Eurasia", "Civil.ge", "https://civil.ge/feed"),
    ("Eurasia", "OC Media", "https://oc-media.org/feed/"),
    ("Eurasia", "Hurriyet Daily News", "https://www.hurriyetdailynews.com/rss"),
    # Pacific
    ("Pacific", "RNZ Pacific", "https://www.rnz.co.nz/rss/pacific.xml"),
    ("Pacific", "Fiji Times", "https://www.fijitimes.com.fj/feed/"),
    ("Pacific", "PNG Post-Courier", "https://postcourier.com.pg/feed/"),
    ("Pacific", "Islands Business", "https://islandsbusiness.com/feed/"),
    # Australia & New Zealand
    ("Australia & NZ", "ABC News Australia", "https://www.abc.net.au/news/feed/51120/rss.xml"),
    ("Australia & NZ", "SBS News", "https://www.sbs.com.au/news/feed"),
    ("Australia & NZ", "Guardian Australia", "https://www.theguardian.com/australia-news/rss"),
    ("Australia & NZ", "RNZ National", "https://www.rnz.co.nz/rss/national.xml"),
]
# Each theme holds phrases. A phrase is either a string or a tuple of wording
# variants (the first one is the label shown on the site).
# Matching ignores case, hyphens and punctuation, and allows simple plurals.
# One-word phrases are matched in the headline only, to avoid noise.
THEMES = {
    "Political": [
        ("coup attempt", "attempted coup", "coup plot", "coup d'etat"),
        "coup",
        "regime change",
        "snap election",
        ("no-confidence vote", "vote of no confidence", "no confidence motion"),
        "constitutional crisis",
        "martial law",
        ("state of emergency", "emergency rule"),
        ("mass protests", "mass protest", "nationwide protests", "anti-government protests"),
        "civil unrest",
        "general strike",
        ("political assassination", "assassination attempt", "assassinated"),
        "power struggle",
        ("election rigging", "election fraud", "disputed election", "electoral fraud"),
        ("opposition crackdown", "crackdown on opposition", "opposition leader arrested"),
        "junta",
        "impeachment",
        ("government collapse", "government collapses"),
        ("curfew imposed", "imposes curfew", "curfew declared"),
        ("protesters killed", "protesters shot"),
        "mass arrests",
        "political prisoners",
    ],
    "Security & conflict": [
        ("troop buildup", "troop build-up", "troops massed", "troop deployment"),
        ("military mobilization", "military mobilisation", "mobilises troops", "mobilizes troops"),
        "border clash",
        ("ceasefire violation", "violated the ceasefire", "breach of ceasefire", "ceasefire breach"),
        "ceasefire",
        "truce",
        ("peace talks", "peace negotiations"),
        ("cross-border firing", "cross-border shelling", "cross-border fire"),
        "airspace violation",
        ("naval deployment", "deploys warships", "warships deployed"),
        "military exercise",
        ("insurgent attack", "insurgents attacked"),
        ("terror attack", "terrorist attack"),
        ("militant infiltration", "infiltration bid"),
        ("arms transfer", "arms shipment"),
        "proxy war",
        "buffer zone",
        "Line of Actual Control",
        ("Line of Control", "LoC"),
        "troop withdrawal",
        ("drone strike", "drone attack"),
        ("airstrike", "air strike"),
        "shelling",
        "hostage",
        ("suicide bombing", "suicide bomber"),
        "car bomb",
        "gunmen",
        "militants",
        "civil war",
        "war crimes",
        "invasion",
        "siege",
        ("mass casualty", "mass casualties"),
    ],
    "Weapons & nuclear": [
        ("missile test", "missile launch", "test-fires missile", "test-fired missile"),
        "ballistic missile",
        ("hypersonic missile", "hypersonic weapon"),
        ("nuclear test", "nuclear detonation"),
        ("uranium enrichment", "enriched uranium"),
        ("nuclear warhead", "nuclear weapons"),
        "nuclear threat",
        "nuclear facility",
        ("chemical weapons", "chemical attack"),
        ("arms deal", "weapons deal"),
        ("defence pact", "defense pact"),
        ("missile defence", "missile defense"),
        "cluster munitions",
    ],
    "Economic": [
        "sovereign default",
        ("debt restructuring", "restructure its debt"),
        ("currency devaluation", "devalues currency", "devalued currency"),
        "capital controls",
        ("foreign exchange reserves", "forex reserves", "foreign currency reserves"),
        ("IMF bailout", "IMF rescue", "IMF programme", "IMF program"),
        ("credit rating downgrade", "downgrades credit rating", "credit downgrade"),
        ("fuel shortage", "fuel shortages"),
        ("food price spike", "food price surge", "food prices soar"),
        ("subsidy removal", "scraps subsidies", "removes subsidies"),
        "capital flight",
        "banking crisis",
        "hyperinflation",
        "bank run",
        ("debt default", "defaults on debt"),
        "currency crisis",
    ],
    "Trade, energy & supply chain": [
        ("economic sanctions", "new sanctions", "sanctions imposed"),
        "sanctions",
        ("export controls", "export restrictions"),
        ("asset freeze", "freezes assets", "assets frozen"),
        ("trade embargo", "embargo"),
        "arms embargo",
        ("tariff hike", "raises tariffs", "imposes tariffs", "tariffs raised"),
        "supply chain disruption",
        ("port closure", "port closed", "ports closed"),
        ("shipping route diversion", "diverts ships", "ships diverted", "rerouting ships"),
        "chokepoint blockade",
        "naval blockade",
        "blockade",
        ("pipeline sabotage", "pipeline explosion", "pipeline attack"),
        "oil price cap",
        ("OPEC+ cut", "OPEC cut", "OPEC+ output cut", "OPEC+ production cut", "OPEC+ to cut",
         "OPEC+ agrees to cut", "OPEC+ announces cut", "OPEC+ extends cuts", "OPEC+ deepens cuts"),
        "critical minerals",
        ("rare earths", "rare earth"),
        "energy security",
        ("export ban", "bans exports"),
        ("gas cutoff", "gas supplies cut", "cuts gas supplies"),
    ],
    "Maritime & chokepoints": [
        "Strait of Hormuz",
        "Taiwan Strait",
        "South China Sea",
        ("Red Sea shipping", "Red Sea attacks", "Red Sea crisis", "Red Sea route", "Red Sea transit"),
        ("Black Sea shipping", "Black Sea fleet", "Black Sea grain", "Black Sea attack"),
        "Houthi",
        ("Bab el-Mandeb", "Bab al-Mandab"),
        ("Malacca Strait", "Strait of Malacca"),
        "Suez Canal",
        "Panama Canal",
        ("tanker seized", "seizes tanker", "vessel seized", "ship seized"),
        ("shipping attack", "ship attacked", "vessel attacked", "attack on shipping"),
        "freedom of navigation",
    ],
    "Diplomatic & legal": [
        "diplomatic row",
        ("ambassador recalled", "recalls ambassador", "ambassador summoned", "summons ambassador", "envoy recalled"),
        ("diplomats expelled", "expels diplomats", "expelled diplomats", "expels ambassador"),
        ("treaty withdrawal", "withdraws from treaty", "withdrawal from treaty", "pulls out of treaty"),
        "security pact",
        ("summit talks", "summit meeting"),
        ("UN Security Council resolution", "Security Council vote", "Security Council emergency meeting"),
        "territorial dispute",
        "maritime boundary",
        ("water-sharing dispute", "water dispute", "Indus Waters Treaty"),
        "peace deal",
        "extradition",
        ("severs diplomatic ties", "cuts diplomatic ties", "diplomatic ties severed"),
        ("embassy attacked", "embassy stormed", "embassy closed"),
        "genocide",
        ("ICC arrest warrant", "International Criminal Court"),
        "International Court of Justice",
    ],
    "Humanitarian & social": [
        ("refugee influx", "influx of refugees"),
        ("mass displacement", "mass displaced"),
        "humanitarian corridor",
        ("famine warning", "famine declared"),
        "famine",
        ("sectarian violence", "sectarian clashes"),
        ("ethnic clashes", "ethnic violence"),
        ("disease outbreak", "outbreak declared"),
        ("climate migration", "climate displacement"),
        "refugee crisis",
        "humanitarian crisis",
        ("aid blockade", "aid convoy blocked", "aid access blocked"),
        ("civilian casualties", "civilians killed"),
        "mass grave",
        "ethnic cleansing",
        ("evacuation ordered", "mass evacuation", "evacuated thousands"),
    ],
    "Cyber & information": [
        ("cyberattack on infrastructure", "cyber attack on infrastructure", "attack on critical infrastructure"),
        ("cyberattack", "cyber attack"),
        ("ransomware attack", "ransomware"),
        ("state-sponsored hackers", "state-backed hackers", "nation-state hackers"),
        ("internet shutdown", "internet blackout", "internet cut off", "internet restricted"),
        ("disinformation campaign", "disinformation"),
        ("influence operation", "influence campaign"),
        ("deepfake propaganda", "deepfake"),
        ("data breach", "data leak"),
        ("GPS jamming", "GPS spoofing", "GNSS interference"),
        ("media censorship", "press freedom", "journalist arrested", "journalists detained"),
        "spyware",
        "hacktivist",
        "election interference",
    ],
    "Imagery & OSINT methods": [
        ("satellite imagery", "satellite images", "satellite photos"),
        ("AIS spoofing", "AIS transponder off"),
        ("dark fleet", "shadow fleet"),
        ("flight tracking", "flight tracker", "flight radar"),
        ("base expansion", "new military base", "military base construction"),
        ("airstrip construction", "new airstrip", "building airstrip"),
        ("geolocated footage", "geolocated video", "verified footage", "verified video"),
        ("thermal anomaly", "fires detected by satellite"),
        ("open source intelligence", "OSINT"),
        "Bellingcat",
        ("missile site", "missile base"),
        ("radar installation", "radar site"),
    ],
}

# Phrases that get a HIGH tag (candidates for alerts later).
HIGH = {
    "coup attempt", "coup", "martial law", "state of emergency", "political assassination",
    "terror attack", "drone strike", "airstrike", "hostage", "suicide bombing", "car bomb",
    "mass casualty", "protesters killed", "border clash", "ceasefire violation", "troop buildup",
    "missile test", "ballistic missile", "nuclear test", "nuclear warhead", "nuclear threat",
    "nuclear facility", "chemical weapons", "sovereign default", "bank run", "hyperinflation",
    "naval blockade", "chokepoint blockade", "pipeline sabotage", "internet shutdown",
    "cyberattack on infrastructure", "ethnic cleansing", "mass grave", "genocide",
    "diplomats expelled", "ambassador recalled", "severs diplomatic ties", "embassy attacked",
}

# Multi-word phrases that are still too noisy to match inside article summaries.
TITLE_ONLY = {
    "military exercise", "data breach", "disease outbreak",
    "tariff hike", "energy security", "critical minerals", "satellite imagery",
    "flight tracking", "media censorship", "Panama Canal", "Suez Canal",
}

# Headlines containing these are skipped (sport and entertainment noise).
EXCLUDE = [
    "football", "soccer", "cricket", "tennis", "rugby", "golf", "basketball", "baseball",
    "olympics", "premier league", "champions league", "world cup", "box office",
    "film festival", "movie review", "celebrity", "fashion week", "recipe", "horoscope",
    "transfer window", "ipl", "nfl", "nba",
]

SCHEMA = 2          # bump when the item format changes; old data is then rebuilt
KEYWORD_COUNT = sum(len(v) for v in THEMES.values())


def norm(text):
    """Lowercase; turn hyphens, punctuation and symbols into single spaces."""
    return re.sub(r"[\W_]+", " ", text.lower()).strip()


def _compile(variants):
    return [re.compile(r"\b" + " ".join(re.escape(w) for w in norm(v).split()) + r"(?:s|es)?\b")
            for v in variants]


RULES = []   # (theme, label, patterns, title_only, is_high)
for _theme, _entries in THEMES.items():
    for _e in _entries:
        _variants = (_e,) if isinstance(_e, str) else _e
        _label = _variants[0]
        RULES.append((_theme, _label, _compile(_variants),
                      len(norm(_label).split()) == 1 or _label in TITLE_ONLY,
                      _label in HIGH))
EXCL_PATS = _compile(EXCLUDE)
MIN_ITEMS = 10        # if fewer matches exist, pad with the latest headlines
MAX_ITEMS = 1000      # keep the newest N items so the file stays small
MAX_PER_FEED = 40     # only look at the newest N entries of each feed
WORKERS = 12          # feeds fetched in parallel
TIMEOUT = 12          # seconds per feed
# -------------------------------------------------------------------------

OUT = Path("items.json")
USER_AGENT = "Mozilla/5.0 (compatible; osint-monitor/0.3; personal research)"
ATOM = "{http://www.w3.org/2005/Atom}"
REGION_OF = {name: region for region, name, _ in FEEDS}


def fetch_xml(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
        return ET.fromstring(resp.read())


def parse(root):
    """Yield dicts from RSS <item> or Atom <entry> elements."""
    for it in root.iter("item"):
        yield {
            "title": (it.findtext("title") or "").strip(),
            "link": (it.findtext("link") or "").strip(),
            "summary": it.findtext("description") or "",
            "published": (it.findtext("pubDate") or "").strip(),
        }
    for en in root.iter(ATOM + "entry"):
        href = ""
        for ln in en.findall(ATOM + "link"):
            if ln.get("rel", "alternate") == "alternate":
                href = ln.get("href", "")
                break
        yield {
            "title": (en.findtext(ATOM + "title") or "").strip(),
            "link": href,
            "summary": en.findtext(ATOM + "summary") or "",
            "published": (en.findtext(ATOM + "updated") or en.findtext(ATOM + "published") or "").strip(),
        }


def parse_ts(s):
    """Best-effort publication time as UTC ISO string, or None."""
    if not s:
        return None
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).isoformat(timespec="seconds")


def is_excluded(title):
    t = norm(title)
    return any(p.search(t) for p in EXCL_PATS)


def matches(title, summary):
    """Return (labels, themes, high). Empty labels means no match or excluded."""
    if is_excluded(title):
        return [], [], False
    t = norm(title)
    both = t + " " + norm(html.unescape(re.sub(r"<[^>]+>", " ", summary)))
    labels, themes, high = [], [], False
    for theme, label, pats, title_only, is_high in RULES:
        if any(p.search(t if title_only else both) for p in pats):
            labels.append(label)
            if theme not in themes:
                themes.append(theme)
            high = high or is_high
    # drop a label when a longer matched label contains it ("ceasefire" inside "ceasefire violation")
    labels = [l for l in labels if not any(l != o and norm(l) in norm(o) for o in labels)]
    return labels, themes, high


def make_item(region, source, it, hits, now, themes=(), high=False):
    uid = hashlib.sha256(it["link"].encode()).hexdigest()[:16]
    return uid, {
        "id": uid, "region": region, "source": source, "title": it["title"],
        "link": it["link"], "published": it["published"],
        "ts": parse_ts(it["published"]) or now,
        "matched": hits, "themes": list(themes), "high": high, "fetched_at": now,
    }


def fetch_one(feed):
    region, name, url = feed
    try:
        return feed, list(parse(fetch_xml(url))), None
    except Exception as e:
        return feed, None, str(e)[:100]


def load_existing():
    items, meta = {}, {}
    if OUT.exists():
        try:
            data = json.loads(OUT.read_text(encoding="utf-8"))
            if data.get("meta", {}).get("schema") != SCHEMA:
                print("[i] old data format: starting fresh with the new keyword rules")
                return {}, {}
            for i in data.get("items", []):
                i.setdefault("region", REGION_OF.get(i.get("source"), "Other"))
                i.setdefault("ts", i.get("fetched_at"))
                items[i["id"]] = i
            meta = data.get("meta", {})
        except (json.JSONDecodeError, KeyError, TypeError):
            print("[!] items.json unreadable, starting fresh")
    return items, meta


def main():
    existing, old_meta = load_existing()
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_count, fallback, status, failed = 0, [], {}, []

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(fetch_one, FEEDS))

    for (region, source, _url), entries, err in results:
        status[source] = {"region": region, "ok": err is None}
        if err:
            failed.append(source)
            print(f"[!] {source}: {err}")
            continue
        spare = 0
        for it in entries[:MAX_PER_FEED]:
            if not it["link"] or not it["title"]:
                continue
            hits, themes, high = matches(it["title"], it["summary"])
            if not hits:
                if spare < 3 and not is_excluded(it["title"]):
                    spare += 1
                    fallback.append((region, source, it))
                continue
            uid, item = make_item(region, source, it, hits, now, themes, high)
            if uid not in existing:
                existing[uid] = item
                new_count += 1

    if len(failed) == len(FEEDS):
        print("[!] every feed failed, keeping old data")
        sys.exit(1)

    for region, source, it in fallback:      # guarantee at least MIN_ITEMS
        if len(existing) >= MIN_ITEMS:
            break
        uid, item = make_item(region, source, it, ["latest"], now)
        if uid not in existing:
            existing[uid] = item
            new_count += 1

    status_changed = status != old_meta.get("feed_status")
    if new_count or status_changed or not OUT.exists():
        items = sorted(existing.values(), key=lambda i: i.get("ts") or "", reverse=True)[:MAX_ITEMS]
        regions = list(dict.fromkeys(r for r, _, _ in FEEDS))
        data = {
            "meta": {
                "updated": now, "schema": SCHEMA, "themes": list(THEMES),
                "keyword_count": KEYWORD_COUNT, "regions": regions,
                "sources": [n for _, n, _ in FEEDS], "feed_status": status,
            },
            "items": items,
        }
        OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Done. {new_count} new item(s). Feeds: {len(FEEDS) - len(failed)} ok, {len(failed)} failed.")
    if failed:
        print("Failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
