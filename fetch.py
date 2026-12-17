"""
Global OSINT news collector. Reads public RSS/Atom feeds in parallel, keeps
items that match KEYWORDS, and writes items.json for the static site.
Standard library only.   Run locally:  python fetch.py
"""
import hashlib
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
KEYWORDS = [
    "border", "ceasefire", "sanctions", "missile", "troops", "military",
    "war", "conflict", "airstrike", "attack", "nuclear", "drone",
    "hostage", "refugee", "humanitarian", "coup", "protest", "election",
    "treaty", "summit",
]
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


def matches(title, summary):
    """Whole-word match (plurals allowed) so 'war' does not hit 'warm'."""
    text = (title + " " + re.sub(r"<[^>]+>", " ", summary)).lower()
    return [k for k in KEYWORDS if re.search(r"\b" + re.escape(k) + r"(s|es)?\b", text)]


def make_item(region, source, it, hits, now):
    uid = hashlib.sha256(it["link"].encode()).hexdigest()[:16]
    return uid, {
        "id": uid, "region": region, "source": source, "title": it["title"],
        "link": it["link"], "published": it["published"],
        "ts": parse_ts(it["published"]) or now,
        "matched": hits, "fetched_at": now,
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
            hits = matches(it["title"], it["summary"])
            if not hits:
                if spare < 3:
                    spare += 1
                    fallback.append((region, source, it))
                continue
            uid, item = make_item(region, source, it, hits, now)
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
                "updated": now, "keywords": KEYWORDS, "regions": regions,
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
