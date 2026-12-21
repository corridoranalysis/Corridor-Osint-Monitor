"""
Global OSINT news collector. Reads public RSS/Atom feeds in parallel, keeps
items that match the THEMES phrases, and writes items.json for the static site.
Standard library only.   Run locally:  python fetch.py
"""
import gzip
import hashlib
import html
import json
import os
import re
import smtplib
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import parsedate_to_datetime
from pathlib import Path

# ---- EDIT THESE ---------------------------------------------------------
# (region, source name, feed URL). One line per source; add your own freely.
FEEDS = [
    # ===== Global wires and broadcasters =====
    ("Global", "BBC World", "http://feeds.bbci.co.uk/news/world/rss.xml"),
    ("Global", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Global", "The Guardian", "https://www.theguardian.com/world/rss"),
    ("Global", "DW", "https://rss.dw.com/xml/rss-en-all"),
    ("Global", "France 24", "https://www.france24.com/en/rss"),
    ("Global", "UN News", "https://news.un.org/feed/subscribe/en/news/all/rss.xml"),
    ("Global", "NPR World", "https://feeds.npr.org/1004/rss.xml"),
    # ===== FOCUS: maritime and shipping =====
    ("Maritime", "Splash247", "https://splash247.com/feed/"),
    ("Maritime", "The Maritime Executive", "https://www.maritime-executive.com/articles.rss"),
    ("Maritime", "gCaptain", "https://feeds.feedburner.com/gcaptain"),
    ("Maritime", "MarineLink", "https://www.marinelink.com/news/rss"),
    # ===== FOCUS: analysis =====
    ("Analysis", "International Crisis Group", "https://www.crisisgroup.org/rss"),
    ("Asia-Pacific", "The Diplomat", "https://thediplomat.com/feed/"),
    # ===== FOCUS: Middle East and North Africa (including Turkey) =====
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
    ("MENA", "Syrian Observer", "https://syrianobserver.com/feed"),
    ("MENA", "Hurriyet Daily News", "https://www.hurriyetdailynews.com/rss"),
    # ===== FOCUS: Horn of Africa =====
    ("Horn of Africa", "Sudan Tribune", "https://sudantribune.com/feed/"),
    ("Horn of Africa", "Addis Standard", "https://addisstandard.com/feed/"),
    # ===== FOCUS: South Asia =====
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
    # ===== Rest of the world (context) =====
    ("Southeast Asia", "Straits Times", "https://www.straitstimes.com/news/asia/rss.xml"),
    ("Southeast Asia", "CNA", "https://www.channelnewsasia.com/rssfeeds/8395986"),
    ("Southeast Asia", "Antara", "https://en.antaranews.com/rss/news.xml"),
    ("Southeast Asia", "Bangkok Post", "https://www.bangkokpost.com/rss/data/topstories.xml"),
    ("Southeast Asia", "Rappler", "https://www.rappler.com/feed/"),
    ("Southeast Asia", "VnExpress International", "https://e.vnexpress.net/rss/news.rss"),
    ("Southeast Asia", "The Irrawaddy", "https://www.irrawaddy.com/feed"),
    ("Southeast Asia", "Mizzima", "https://eng.mizzima.com/feed"),
    ("Southeast Asia", "Khmer Times", "https://www.khmertimeskh.com/feed/"),
    ("East Asia", "SCMP Asia", "https://www.scmp.com/rss/91/feed"),
    ("East Asia", "Japan Times", "https://www.japantimes.co.jp/feed/"),
    ("East Asia", "Yonhap", "https://en.yna.co.kr/RSS/news.xml"),
    ("East Asia", "Korea Herald", "https://www.koreaherald.com/common/rss_xml.php?ct=102"),
    ("East Asia", "Taipei Times", "https://www.taipeitimes.com/xml/index.rss"),
    ("East Asia", "Focus Taiwan", "https://focustaiwan.tw/rss"),
    ("East Asia", "Hong Kong Free Press", "https://hongkongfp.com/feed/"),
    ("East Asia", "Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar"),
    ("East Asia", "NHK World", "https://www3.nhk.or.jp/nhkworld/en/news/feeds/"),
    ("Central Asia", "Eurasianet", "https://eurasianet.org/rss.xml"),
    ("Central Asia", "The Astana Times", "https://astanatimes.com/feed/"),
    ("Central Asia", "Times of Central Asia", "https://timesca.com/feed/"),
    ("North Asia", "The Moscow Times", "https://www.themoscowtimes.com/rss/news"),
    ("North Asia", "Meduza", "https://meduza.io/rss/en/all"),
    ("Eurasia", "Civil.ge", "https://civil.ge/feed"),
    ("Eurasia", "OC Media", "https://oc-media.org/feed/"),
    ("Europe", "Euronews", "https://www.euronews.com/rss"),
    ("Europe", "Politico Europe", "https://www.politico.eu/feed/"),
    ("Europe", "Kyiv Independent", "https://kyivindependent.com/news-archive/rss/"),
    ("Europe", "Balkan Insight", "https://balkaninsight.com/feed/"),
    ("Europe", "Notes from Poland", "https://notesfrompoland.com/feed/"),
    ("Europe", "Brussels Times", "https://www.brusselstimes.com/feed"),
    ("Europe", "TheJournal.ie", "https://www.thejournal.ie/feed/"),
    ("Africa", "Africanews", "https://www.africanews.com/feed/rss"),
    ("Africa", "The Africa Report", "https://www.theafricareport.com/feed/"),
    ("Sub-Saharan Africa", "Premium Times", "https://www.premiumtimesng.com/feed"),
    ("Sub-Saharan Africa", "Guardian Nigeria", "https://guardian.ng/feed"),
    ("Sub-Saharan Africa", "TheCable", "https://www.thecable.ng/feed"),
    ("Sub-Saharan Africa", "Capital FM Kenya", "https://www.capitalfm.co.ke/news/feed/"),
    ("Sub-Saharan Africa", "MyJoyOnline", "https://www.myjoyonline.com/feed/"),
    ("Sub-Saharan Africa", "Nile Post", "https://nilepost.co.ug/feed/"),
    ("Southern Africa", "Mail & Guardian", "https://mg.co.za/feed/"),
    ("Southern Africa", "Daily Maverick", "https://www.dailymaverick.co.za/dmrss/"),
    ("Southern Africa", "News24", "https://feeds.news24.com/articles/news24/TopStories/rss"),
    ("Southern Africa", "NewZimbabwe", "https://www.newzimbabwe.com/feed/"),
    ("Southern Africa", "Club of Mozambique", "https://clubofmozambique.com/feed/"),
    ("Southern Africa", "The Namibian", "https://www.namibian.com.na/feed/"),
    ("Southern Africa", "Lusaka Times", "https://www.lusakatimes.com/feed/"),
    ("North America", "CBC World", "https://www.cbc.ca/webfeed/rss/rss-world"),
    ("North America", "PBS NewsHour", "https://www.pbs.org/newshour/feeds/rss/world"),
    ("North America", "Mexico News Daily", "https://mexiconewsdaily.com/feed/"),
    ("North America", "Global News Canada", "https://globalnews.ca/world/feed/"),
    ("Central America", "Tico Times", "https://ticotimes.net/feed"),
    ("Central America", "Breaking Belize News", "https://www.breakingbelizenews.com/feed/"),
    ("Central America", "Newsroom Panama", "https://www.newsroompanama.com/feed"),
    ("Caribbean", "Jamaica Gleaner", "https://jamaica-gleaner.com/feed"),
    ("Caribbean", "Jamaica Observer", "https://www.jamaicaobserver.com/feed/"),
    ("Caribbean", "Stabroek News", "https://www.stabroeknews.com/feed/"),
    ("Caribbean", "Barbados Today", "https://barbadostoday.bb/feed/"),
    ("Caribbean", "Haitian Times", "https://haitiantimes.com/feed/"),
    ("Caribbean", "Havana Times", "https://havanatimes.org/feed/"),
    ("South America", "MercoPress", "https://en.mercopress.com/rss"),
    ("South America", "Rio Times", "https://www.riotimesonline.com/feed/"),
    ("South America", "Buenos Aires Times", "https://www.batimes.com.ar/feed"),
    ("South America", "Colombia Reports", "https://colombiareports.com/feed/"),
    ("Latin America", "InSight Crime", "https://insightcrime.org/feed/"),
    ("Latin America", "Americas Quarterly", "https://www.americasquarterly.org/feed/"),
    ("Latin America", "Latin America Reports", "https://latinamericareports.com/feed/"),
    ("Pacific", "RNZ Pacific", "https://www.rnz.co.nz/rss/pacific.xml"),
    ("Pacific", "Fiji Times", "https://www.fijitimes.com.fj/feed/"),
    ("Pacific", "PNG Post-Courier", "https://postcourier.com.pg/feed/"),
    ("Pacific", "Islands Business", "https://islandsbusiness.com/feed/"),
    ("Australia & NZ", "ABC News Australia", "https://www.abc.net.au/news/feed/51120/rss.xml"),
    ("Australia & NZ", "SBS News", "https://www.sbs.com.au/news/feed"),
    ("Australia & NZ", "Guardian Australia", "https://www.theguardian.com/australia-news/rss"),
    ("Australia & NZ", "RNZ National", "https://www.rnz.co.nz/rss/national.xml"),
]

# Home country of each outlet. A country's own media count half when scoring it, and only
# outside outlets count as independent confirmation. Outlets that cover a whole region
# (UN News, Euronews, Middle East Eye, ...) are left out on purpose.
SOURCE_HOME = {
    "BBC World": "United Kingdom", "Al Jazeera": "Qatar", "The Guardian": "United Kingdom",
    "DW": "Germany", "France 24": "France", "NPR World": "United States",
    "CBC World": "Canada", "PBS NewsHour": "United States", "Mexico News Daily": "Mexico",
    "Global News Canada": "Canada", "Tico Times": "Costa Rica", "Newsroom Panama": "Panama",
    "Jamaica Gleaner": "Jamaica", "Jamaica Observer": "Jamaica", "Stabroek News": "Guyana",
    "Haitian Times": "Haiti", "Havana Times": "Cuba", "MercoPress": "Uruguay",
    "Rio Times": "Brazil", "Buenos Aires Times": "Argentina", "Colombia Reports": "Colombia",
    "Kyiv Independent": "Ukraine", "Notes from Poland": "Poland", "Brussels Times": "Belgium",
    "TheJournal.ie": "Ireland", "Premium Times": "Nigeria", "Guardian Nigeria": "Nigeria",
    "TheCable": "Nigeria", "Capital FM Kenya": "Kenya", "MyJoyOnline": "Ghana",
    "Addis Standard": "Ethiopia", "Nile Post": "Uganda", "Sudan Tribune": "Sudan",
    "Mail & Guardian": "South Africa", "Daily Maverick": "South Africa", "News24": "South Africa",
    "NewZimbabwe": "Zimbabwe", "Club of Mozambique": "Mozambique", "The Namibian": "Namibia",
    "Lusaka Times": "Zambia", "Times of Israel": "Israel", "Jerusalem Post": "Israel",
    "Arab News": "Saudi Arabia", "Asharq Al-Awsat": "Saudi Arabia", "Egypt Independent": "Egypt",
    "Morocco World News": "Morocco", "The National (UAE)": "United Arab Emirates",
    "L'Orient Today": "Lebanon", "Dawn": "Pakistan", "Express Tribune": "Pakistan",
    "The Hindu": "India", "Hindustan Times": "India", "Indian Express": "India",
    "Daily Star Bangladesh": "Bangladesh", "Kathmandu Post": "Nepal",
    "Pajhwok Afghan News": "Afghanistan", "Ariana News": "Afghanistan", "TOLOnews": "Afghanistan",
    "EconomyNext (Sri Lanka)": "Sri Lanka", "Straits Times": "Singapore", "CNA": "Singapore",
    "Antara": "Indonesia", "Bangkok Post": "Thailand", "Rappler": "Philippines",
    "VnExpress International": "Vietnam", "The Irrawaddy": "Myanmar", "Mizzima": "Myanmar",
    "Khmer Times": "Cambodia", "SCMP Asia": "Hong Kong", "Japan Times": "Japan",
    "Yonhap": "South Korea", "Korea Herald": "South Korea", "Taipei Times": "Taiwan",
    "Focus Taiwan": "Taiwan", "Hong Kong Free Press": "Hong Kong", "Nikkei Asia": "Japan",
    "NHK World": "Japan", "The Astana Times": "Kazakhstan", "The Moscow Times": "Russia",
    "Meduza": "Russia", "Civil.ge": "Georgia", "Hurriyet Daily News": "Turkey",
    "PNG Post-Courier": "Papua New Guinea", "ABC News Australia": "Australia",
    "SBS News": "Australia", "Guardian Australia": "Australia", "RNZ National": "New Zealand",
}
SOURCE_HOME["Syrian Observer"] = "Syria"
SOURCE_HOME = {k: v for k, v in SOURCE_HOME.items() if k in {n for _, n, _ in FEEDS}}   # only sources that are still listed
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
        ("piracy attack", "pirate attack", "pirates hijack", "pirates attack", "piracy incident"),
        ("vessel hijacked", "ship hijacked", "hijacked vessel", "hijacked ship"),
        ("anti-ship missile", "anti-ship ballistic missile"),
        ("naval escort", "escorting ships", "escort mission"),
        ("naval exercise", "joint naval exercise", "naval drills", "maritime exercise"),
        ("carrier strike group", "aircraft carrier deployed", "carrier group"),
        ("naval mine", "sea mine", "limpet mine", "mine clearance"),
        "UKMTO",
        ("maritime security", "maritime advisory"),
        ("tanker attacked", "oil tanker attack", "container ship attacked", "cargo ship attacked", "bulk carrier attacked"),
        ("unmanned surface vessel", "naval drone", "drone boat", "explosive-laden boat"),
        ("shipping lanes", "sea lanes", "sea lines of communication"),
        ("fishermen arrested", "fishermen detained", "fishermen apprehended", "arrests fishermen", "detains fishermen",
         "arrests Indian fishermen", "arrests Sri Lankan fishermen", "arrests Pakistani fishermen",
         "detains Indian fishermen", "detains Sri Lankan fishermen", "detains Pakistani fishermen"),
        ("Aegean dispute", "Aegean tensions", "Aegean airspace", "Greece Turkey tensions", "Greek Turkish tensions"),
        ("Bosphorus closure", "Bosphorus transit", "Montreux Convention"),
        ("Eastern Mediterranean tensions", "gas exploration dispute", "drilling dispute", "EEZ dispute", "exclusive economic zone dispute"),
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
    "vessel hijacked", "anti-ship missile", "shipping attack", "tanker attacked", "naval mine",
}

# Multi-word phrases that are still too noisy to match inside article summaries.
TITLE_ONLY = {
    "military exercise", "data breach", "disease outbreak",
    "tariff hike", "energy security", "critical minerals", "satellite imagery",
    "flight tracking", "media censorship", "Panama Canal", "Suez Canal", "naval exercise", "maritime security",
}

# Headlines containing these are skipped (sport and entertainment noise).
EXCLUDE = [
    "football", "soccer", "cricket", "tennis", "rugby", "golf", "basketball", "baseball",
    "olympics", "premier league", "champions league", "world cup", "box office",
    "film festival", "movie review", "celebrity", "fashion week", "recipe", "horoscope",
    "transfer window", "ipl", "nfl", "nba",
]

SCHEMA = 5          # bump when the item format changes; old data is then rebuilt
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


CTRL_CHARS = re.compile(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def fetch_xml(url):
    """Download and parse a feed. Retries once on transient errors (not on 401/403/404/410)."""
    last = None
    for _ in range(2):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.8, */*;q=0.5",
                "Accept-Language": "en",
            })
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            return ET.fromstring(CTRL_CHARS.sub(b"", raw).lstrip())
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (401, 403, 404, 410):
                break
        except Exception as e:
            last = e
    raise last


def describe_error(e):
    """Short human-readable reason a feed failed (shown on the site)."""
    if isinstance(e, urllib.error.HTTPError):
        return f"HTTP {e.code}"
    if isinstance(e, ET.ParseError):
        return "not a valid feed (blocked or moved?)"
    if isinstance(e, urllib.error.URLError):
        return "timeout" if "timed out" in str(getattr(e, "reason", "")) else "connection or DNS error"
    if isinstance(e, TimeoutError) or "timed out" in str(e):
        return "timeout"
    return type(e).__name__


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


# ---- Country detection (case-sensitive on purpose: "Chad" yes, "chad" no) ----
# Format: Label|alias|alias...   The label itself is also an alias.
COUNTRY_DATA = """
Afghanistan|Afghan|Taliban|Kabul
Albania|Albanian|Tirana
Algeria|Algerian|Algiers
Angola|Angolan|Luanda
Argentina|Argentine|Argentinian|Buenos Aires
Armenia|Armenian|Yerevan
Australia|Australian|Canberra
Austria|Austrian
Azerbaijan|Azerbaijani|Baku
Bahrain|Bahraini
Bangladesh|Bangladeshi|Dhaka
Belarus|Belarusian|Minsk
Belgium|Belgian
Bolivia|Bolivian
Bhutan|Bhutanese|Thimphu
Bosnia and Herzegovina|Bosnia|Bosnian
Botswana
Brazil|Brazilian|Brasilia
Bulgaria|Bulgarian
Burkina Faso
Burundi
Cambodia|Cambodian|Phnom Penh
Cameroon|Cameroonian
Canada|Canadian|Ottawa
Central African Republic
Chad|Chadian
Chile|Chilean
China|Chinese|Beijing|Xinjiang|Tibet
Colombia|Colombian|Bogota
Costa Rica|Costa Rican
Croatia|Croatian
Cuba|Cuban|Havana
Cyprus|Cypriot
Czech Republic|Czechia|Czech
Denmark|Danish|Copenhagen
Djibouti
Dominican Republic|Dominican
DR Congo|Democratic Republic of Congo|Democratic Republic of the Congo|DRC|Congolese|Kinshasa|Congo
Ecuador|Ecuadorian|Quito
Egypt|Egyptian|Cairo
El Salvador|Salvadoran
Equatorial Guinea
Eritrea|Eritrean
Estonia|Estonian
Eswatini|Swaziland
Ethiopia|Ethiopian|Addis Ababa|Tigray
Finland|Finnish|Helsinki
France|French|Paris
Gabon
Gambia
Georgia|Tbilisi|Georgian Dream|Republic of Georgia
Germany|German|Berlin
Ghana|Ghanaian|Accra
Greece|Greek|Athens
Greenland
Guatemala|Guatemalan
Guinea|Guinean|Conakry
Guinea-Bissau
Guyana|Guyanese
Haiti|Haitian|Port-au-Prince
Honduras|Honduran
Hong Kong
Hungary|Hungarian|Budapest
Iceland|Icelandic
India|Indian|New Delhi
Indonesia|Indonesian|Jakarta
Iran|Iranian|Tehran
Iraq|Iraqi|Baghdad
Ireland|Irish|Dublin
Israel|Israeli|Tel Aviv
Italy|Italian|Rome
Ivory Coast|Cote d'Ivoire|Côte d'Ivoire
Jamaica|Jamaican
Japan|Japanese|Tokyo
Jordan|Jordanian|Amman
Kazakhstan|Kazakh|Astana
Kenya|Kenyan|Nairobi
Kosovo|Kosovar|Pristina
Kuwait|Kuwaiti
Kyrgyzstan|Kyrgyz|Bishkek
Laos|Laotian
Latvia|Latvian|Riga
Lebanon|Lebanese|Beirut|Hezbollah
Liberia|Liberian
Libya|Libyan|Tripoli
Lithuania|Lithuanian|Vilnius
Madagascar|Malagasy
Malawi|Malawian
Malaysia|Malaysian|Kuala Lumpur
Maldives|Maldivian
Mali|Malian|Bamako
Malta|Maltese
Mauritania|Mauritanian
Mexico|Mexican
Moldova|Moldovan|Chisinau|Transnistria
Mongolia|Mongolian|Ulaanbaatar
Montenegro|Montenegrin
Morocco|Moroccan|Rabat
Mozambique|Mozambican
Myanmar|Burma|Burmese|Naypyidaw
Namibia|Namibian
Nepal|Nepali|Nepalese|Kathmandu
Netherlands|Dutch
New Zealand
Nicaragua|Nicaraguan
Niger|Nigerien|Niamey
Nigeria|Nigerian|Abuja|Lagos|Boko Haram
North Korea|North Korean|Pyongyang|DPRK
North Macedonia|Macedonian|Skopje
Norway|Norwegian|Oslo
Oman|Omani|Muscat
Pakistan|Pakistani|Islamabad
Palestine|Palestinian|Gaza|West Bank|Hamas
Panama|Panamanian
Papua New Guinea|PNG|Port Moresby
Paraguay|Paraguayan
Peru|Peruvian|Lima
Philippines|Philippine|Filipino|Manila
Poland|Polish|Warsaw
Portugal|Portuguese|Lisbon
Qatar|Qatari|Doha
Republic of the Congo|Congo-Brazzaville|Brazzaville
Romania|Romanian|Bucharest
Russia|Russian|Moscow|Kremlin
Rwanda|Rwandan|Kigali
Saudi Arabia|Saudi|Riyadh
Senegal|Senegalese|Dakar
Serbia|Serbian|Belgrade
Sierra Leone
Singapore|Singaporean
Slovakia|Slovak|Bratislava
Slovenia|Slovenian|Ljubljana
Somalia|Somali|Mogadishu|al-Shabaab|Al-Shabaab
Somaliland
South Africa|South African|Pretoria|Johannesburg
South Korea|South Korean|Seoul
South Sudan|South Sudanese|Juba
Spain|Spanish|Madrid
Sri Lanka|Sri Lankan|Colombo
Sudan|Sudanese|Khartoum
Sweden|Swedish|Stockholm
Switzerland|Swiss
Syria|Syrian|Damascus
Taiwan|Taiwanese|Taipei
Tajikistan|Tajik|Dushanbe
Tanzania|Tanzanian|Dodoma
Thailand|Thai|Bangkok
Timor-Leste|East Timor
Togo|Togolese
Trinidad and Tobago
Tunisia|Tunisian|Tunis
Turkey|Türkiye|Turkiye|Turkish|Ankara
Turkmenistan|Turkmen
Uganda|Ugandan|Kampala
Ukraine|Ukrainian|Kyiv|Kiev|Crimea|Donbas
United Arab Emirates|UAE|Emirati|Abu Dhabi|Dubai
United Kingdom|UK|Britain|British|England|London
United States|USA|America|American|Pentagon|White House
Uruguay|Uruguayan
Uzbekistan|Uzbek|Tashkent
Venezuela|Venezuelan|Caracas
Vietnam|Vietnamese|Hanoi
Western Sahara
Yemen|Yemeni|Houthi|Sanaa
Zambia|Zambian|Lusaka
Zimbabwe|Zimbabwean|Harare
"""
NO_BARE_NAME = {"Georgia"}   # also a US state, so only its other aliases count
IGNORE_PHRASES = ["Indian Ocean", "Indian Premier League", "Guinea pig", "New Mexico", "New Guinea pig"]


def _word(alias):
    return re.compile(r"\b" + re.escape(alias) + r"(?:s)?\b")


COUNTRY_PATS = [(99, re.compile(r"\bU\.S\.|\bUS\b"), "United States")]   # "US" only in capitals
for _line in COUNTRY_DATA.strip().splitlines():
    _parts = _line.split("|")
    _label = _parts[0]
    _aliases = ([] if _label in NO_BARE_NAME else [_label]) + _parts[1:]
    for _a in _aliases:
        COUNTRY_PATS.append((len(_a), _word(_a), _label))
COUNTRY_PATS.sort(key=lambda x: -x[0])      # longest first: "South Sudan" before "Sudan"
IGNORE_PATS = [_word(p) for p in IGNORE_PHRASES]


def _scan(text):
    found = []
    for rx in IGNORE_PATS:
        text = rx.sub(lambda m: " " * len(m.group()), text)
    for _, rx, label in COUNTRY_PATS:
        if rx.search(text):
            if label not in found:
                found.append(label)
            text = rx.sub(lambda m: " " * len(m.group()), text)
    return found


def find_countries(title, summary=""):
    """Countries named in the headline; if none, up to 2 from the start of the summary."""
    found = _scan(title)
    if not found and summary:
        found = _scan(html.unescape(re.sub(r"<[^>]+>", " ", summary))[:300])[:2]
    return found[:4]


# ---- Sea areas and regional focus (MENA, South Asia and the adjacent seas) ----
# Format: Label|alias|alias...  Matching ignores case and hyphens. Ports and coastal names map to their sea.
SEA_DATA = """
Mediterranean Sea|Mediterranean|Eastern Mediterranean|Levant Basin
Aegean Sea|Aegean
Bosphorus Strait|Bosphorus|Bosporus|Turkish Straits|Dardanelles
Suez Canal|Suez
Red Sea|Hodeidah|Hodeida|Port Sudan
Bab el-Mandeb|Bab al-Mandab
Gulf of Aden|Aden Gulf|Djibouti|Berbera
Horn of Africa|Somali coast|Somali waters|off Somalia|Puntland
Persian Gulf|Arabian Gulf
Strait of Hormuz|Hormuz|Bandar Abbas
Gulf of Oman|Sea of Oman|Fujairah|Chabahar|Jask
Arabian Sea|Gwadar
Indian Ocean|Hambantota
Bay of Bengal|Chittagong|Chattogram|Visakhapatnam|Kyaukphyu|Sittwe
Palk Strait|Palk Bay|Gulf of Mannar
Andaman Sea|Andaman Islands|Nicobar Islands
Strait of Malacca|Malacca Strait|Straits of Malacca
"""

FOCUS_COUNTRIES = {
    # MENA and the eastern Mediterranean
    "Morocco", "Algeria", "Tunisia", "Libya", "Egypt", "Sudan", "Western Sahara", "Mauritania",
    "Palestine", "Israel", "Lebanon", "Syria", "Jordan", "Iraq", "Iran", "Turkey", "Cyprus", "Greece",
    "Saudi Arabia", "Yemen", "Oman", "United Arab Emirates", "Qatar", "Bahrain", "Kuwait",
    # Horn of Africa
    "Somalia", "Somaliland", "Djibouti", "Eritrea", "Ethiopia",
    # South Asia
    "Pakistan", "India", "Afghanistan", "Bangladesh", "Nepal", "Sri Lanka", "Bhutan", "Maldives",
}
FOCUS_REGIONS = {"MENA", "South Asia", "Horn of Africa"}   # an untagged story from a regional outlet still counts as in focus


def _sea_pat(alias):
    return re.compile(r"\b" + r"\s+".join(re.escape(w) for w in norm(alias).split()) + r"\b")


SEA_PATS = []
SEA_LABELS = []
for _line in SEA_DATA.strip().splitlines():
    _parts = _line.split("|")
    SEA_LABELS.append(_parts[0])
    _aliases = [_parts[0]] + _parts[1:]
    for _a in _aliases:
        SEA_PATS.append((len(norm(_a)), _sea_pat(_a), _parts[0]))
SEA_PATS.sort(key=lambda x: -x[0])          # longest first: "Gulf of Aden" before "Aden"
FOCUS_META = {"countries": sorted(FOCUS_COUNTRIES), "seas": SEA_LABELS}


def _scan_seas(text):
    found, text = [], norm(text)
    for _, rx, label in SEA_PATS:
        if rx.search(text):
            if label not in found:
                found.append(label)
            text = rx.sub(lambda m: " " * len(m.group()), text)
    return found


def find_seas(title, summary=""):
    """Sea areas named in the headline; if none, up to 2 from the start of the summary."""
    found = _scan_seas(title)
    if not found and summary:
        found = _scan_seas(html.unescape(re.sub(r"<[^>]+>", " ", summary))[:300])[:2]
    return found[:3]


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


def make_item(region, source, it, hits, now, themes=(), high=False, countries=(), seas=(), focus=False):
    uid = hashlib.sha256(it["link"].encode()).hexdigest()[:16]
    return uid, {
        "id": uid, "region": region, "source": source, "title": it["title"],
        "link": it["link"], "published": it["published"],
        "ts": parse_ts(it["published"]) or now,
        "matched": hits, "themes": list(themes), "high": high, "countries": list(countries), "seas": list(seas), "focus": focus, "fetched_at": now,
    }


# ---- Alerts: email (recommended) and/or Telegram. Both optional. ----
# Email needs GitHub secrets SMTP_USER and SMTP_PASSWORD (and ALERT_EMAIL_TO to send somewhere else).
# Without any secrets, alerts are skipped and the site still works.
ALERT_COUNTRIES = []     # e.g. ["Pakistan", "India"]; empty = alert on every HIGH story
ALERT_MAX_AGE_H = 6      # ignore stories published longer ago than this
ALERT_MAX_PER_RUN = 15   # stories listed in one email
TELEGRAM_MAX = 8         # separate Telegram messages per run
DASHBOARD_URL = "https://corridoranalysis.github.io/Corridor-Osint-Monitor/monitor.html"


def email_configured():
    return bool(os.environ.get("SMTP_USER") and os.environ.get("SMTP_PASSWORD"))


def telegram_configured():
    return bool(os.environ.get("TELEGRAM_BOT_TOKEN") and os.environ.get("TELEGRAM_CHAT_ID"))


def send_email(subject, body):
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    if not (user and password):
        return False
    to = [a.strip() for a in (os.environ.get("ALERT_EMAIL_TO") or user).split(",") if a.strip()]
    host = os.environ.get("SMTP_HOST") or "smtp.gmail.com"
    port = int(os.environ.get("SMTP_PORT") or 465)
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = user, ", ".join(to), subject
    msg.set_content(body)
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, timeout=20) as s:
                s.login(user, password)
                s.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=20) as s:
                s.starttls()
                s.login(user, password)
                s.send_message(msg)
        return True
    except Exception as e:
        print(f"[!] Email send failed: {type(e).__name__}")   # type only, never the credentials
        return False


def send_telegram(text):
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return False
    data = urllib.parse.urlencode(
        {"chat_id": chat, "text": text, "disable_web_page_preview": "true"}).encode()
    try:
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data)
        urllib.request.urlopen(req, timeout=15).read()
        return True
    except Exception as e:
        print(f"[!] Telegram send failed: {type(e).__name__}")   # the URL holds the token: never print it
        return False


# ---- Subscriber email list (Buttondown, optional) ----
# Needs the GitHub secret BUTTONDOWN_API_KEY. People subscribe on your Buttondown page (linked from the Subscribe tab).
SUBSCRIBER_MIN_INTERVAL_H = 6   # at most one subscriber email per this many hours (new HIGH stories are queued until then)
SUBSCRIBER_MAX_AGE_H = 24       # queued stories older than this are dropped
BUTTONDOWN_URL = "https://api.buttondown.com/v1/emails"


def buttondown_configured():
    return bool(os.environ.get("BUTTONDOWN_API_KEY"))


def send_buttondown(subject, body, status="about_to_send"):
    """Create (status='draft') or send (status='about_to_send') an email to the whole Buttondown list."""
    key = os.environ.get("BUTTONDOWN_API_KEY")
    if not key:
        return False
    req = urllib.request.Request(
        BUTTONDOWN_URL, method="POST",
        data=json.dumps({"subject": subject, "body": body, "status": status}).encode(),
        headers={"Authorization": f"Token {key}", "Content-Type": "application/json",
                 "User-Agent": "osint-monitor/0.5", "X-API-Version": "2026-04-01",
                 "X-Buttondown-Live-Dangerously": "true"})   # one-time send confirmation Buttondown asks for
    try:
        urllib.request.urlopen(req, timeout=20).read()
        return True
    except urllib.error.HTTPError as e:
        print(f"[!] Buttondown send failed: HTTP {e.code}")
        return False
    except Exception as e:
        print(f"[!] Buttondown send failed: {type(e).__name__}")     # never print the key
        return False


def _md(text):
    return re.sub(r"([\\`*_{}\[\]()#+!|<>])", r"\\\1", text)


def update_subscriber_queue(existing, old_meta, new_high, first_run):
    """Queue new HIGH stories; email subscribers one digest at most every SUBSCRIBER_MIN_INTERVAL_H hours.
    Returns the small state dict that is stored in items.json (so nothing is lost between runs)."""
    last = old_meta.get("last_subscriber_send")
    if not buttondown_configured():
        return {"pending_ids": [], "last_subscriber_send": last}
    pending = list(old_meta.get("pending_ids", []))
    if not first_run:
        pending += [i["id"] for i in new_high if i["id"] not in pending]
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=SUBSCRIBER_MAX_AGE_H)

    def fresh(it):
        try:
            return datetime.fromisoformat(it["ts"]) >= cutoff
        except (KeyError, ValueError):
            return False

    items = [existing[i] for i in pending if i in existing and fresh(existing[i])]
    items.sort(key=lambda i: i["ts"], reverse=True)
    pending = [i["id"] for i in items]
    try:
        due = last is None or now - datetime.fromisoformat(last) >= timedelta(hours=SUBSCRIBER_MIN_INTERVAL_H)
    except ValueError:
        due = True
    if items and due:
        shown = items[:ALERT_MAX_PER_RUN]
        lines = []
        for it in shown:
            where = ", ".join(it["countries"]) if it.get("countries") else it["region"]
            lines.append(f"- **{_md(where)}**: [{_md(it['title'])}]({it['link']})  \n  _{_md(it['source'])} | {_md(', '.join(it['matched'][:3]))}_")
        body = "New HIGH-priority stories from public news feeds:\n\n" + "\n".join(lines)
        if len(items) > len(shown):
            body += f"\n\n+{len(items) - len(shown)} more on the dashboard."
        body += f"\n\n[Open the dashboard]({DASHBOARD_URL})\n\n_Automatic keyword matches from public sources. Not verified, not advice._"
        places = list(dict.fromkeys(c for it in shown for c in it.get("countries", [])))[:3]
        subject = f"Corridor OSINT alert: {len(items)} new" + (f" ({', '.join(places)})" if places else "")
        if send_buttondown(subject, body):
            print(f"Subscribers: sent 1 email with {len(items)} stories")
            return {"pending_ids": [], "last_subscriber_send": now.isoformat(timespec="seconds")}
    elif items:
        print(f"Subscribers: {len(items)} HIGH stories queued; next email allowed after the {SUBSCRIBER_MIN_INTERVAL_H}-hour gap")
    return {"pending_ids": pending, "last_subscriber_send": last}


def _format_item(it):
    where = ", ".join(it["countries"]) if it.get("countries") else it["region"]
    return f"HIGH | {where}\n{it['title']}\n[{it['source']}] {', '.join(it['matched'][:3])}\n{it['link']}"


def send_alerts(new_high):
    if not new_high:
        return
    if not (email_configured() or telegram_configured()):
        print(f"[i] {len(new_high)} new HIGH item(s); no personal email/Telegram alert configured, nothing sent")
        return
    cutoff = datetime.now(timezone.utc) - timedelta(hours=ALERT_MAX_AGE_H)
    todo = []
    for it in sorted(new_high, key=lambda i: i["ts"], reverse=True):
        try:
            fresh = datetime.fromisoformat(it["ts"]) >= cutoff
        except ValueError:
            fresh = False
        if not fresh:
            continue
        if ALERT_COUNTRIES and not set(ALERT_COUNTRIES) & set(it.get("countries", [])):
            continue
        todo.append(it)
    if not todo:
        print("Alerts: no eligible HIGH stories this run")
        return
    sent = []
    if email_configured():
        places = list(dict.fromkeys(c for it in todo for c in it.get("countries", [])))[:4]
        subject = f"OSINT HIGH alert: {len(todo)} new" + (f" ({', '.join(places)})" if places else "")
        body = "\n\n".join(_format_item(it) for it in todo[:ALERT_MAX_PER_RUN])
        if len(todo) > ALERT_MAX_PER_RUN:
            body += f"\n\n+{len(todo) - ALERT_MAX_PER_RUN} more HIGH stories on the dashboard."
        body += f"\n\nDashboard: {DASHBOARD_URL}\nAutomatic keyword matches from public feeds, not verified."
        if send_email(subject, body):
            sent.append("email")
    if telegram_configured():
        ok = sum(send_telegram("\U0001F534 " + _format_item(it)) for it in todo[:TELEGRAM_MAX])
        if ok:
            sent.append(f"telegram x{ok}")
    print(f"Alerts: {len(todo)} eligible, sent via: {', '.join(sent) or 'nothing (see errors above)'}")


def test_alerts():
    if not (email_configured() or telegram_configured() or buttondown_configured()):
        print("Alert test: no channel configured. Add SMTP_USER and SMTP_PASSWORD (email), the Telegram secrets, or BUTTONDOWN_API_KEY.")
        sys.exit(1)
    failed = False
    if email_configured():
        ok = send_email("OSINT monitor: test alert",
                        f"Email alerts are working.\n\nDashboard: {DASHBOARD_URL}")
        print("Email test:", "sent" if ok else "FAILED (check SMTP_USER, SMTP_PASSWORD, ALERT_EMAIL_TO)")
        failed = failed or not ok
    if telegram_configured():
        ok = send_telegram("\u2705 OSINT monitor: Telegram alerts are working.")
        print("Telegram test:", "sent" if ok else "FAILED (check the two Telegram secrets)")
        failed = failed or not ok
    if buttondown_configured():
        ok = send_buttondown("OSINT monitor: connection test (safe to delete)",
                             "Created by the connection test. This draft was NOT sent to anyone.", status="draft")
        print("Buttondown test:", "draft created (see Emails > Drafts in Buttondown, then delete it)" if ok else "FAILED (check BUTTONDOWN_API_KEY)")
        failed = failed or not ok
    if failed:
        sys.exit(1)


def fetch_one(feed):
    region, name, url = feed
    try:
        return feed, list(parse(fetch_xml(url))), None
    except Exception as e:
        return feed, None, describe_error(e)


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
    if "--test-alert" in sys.argv:
        test_alerts()
        return
    existing, old_meta = load_existing()
    first_run = not existing
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_count, fallback, status, failed, new_high = 0, [], {}, [], []

    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        results = list(pool.map(fetch_one, FEEDS))

    for (region, source, _url), entries, err in results:
        status[source] = {"region": region, "ok": err is None, **({"err": err} if err else {})}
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
            countries = find_countries(it["title"], it["summary"])
            seas = find_seas(it["title"], it["summary"])
            focus = bool(set(countries) & FOCUS_COUNTRIES) or bool(seas) or (region in FOCUS_REGIONS and not countries)
            uid, item = make_item(region, source, it, hits, now, themes, high, countries, seas, focus)
            if uid not in existing:
                existing[uid] = item
                new_count += 1
                if high:
                    new_high.append(item)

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

    if not first_run:        # the very first run would flood you with old stories
        send_alerts(new_high)
    sub_state = update_subscriber_queue(existing, old_meta, new_high, first_run)
    status_changed = (status != old_meta.get("feed_status") or SOURCE_HOME != old_meta.get("source_home") or FOCUS_META != old_meta.get("focus")
                      or sub_state != {k: old_meta.get(k) for k in sub_state})
    if new_count or status_changed or not OUT.exists():
        items = sorted(existing.values(), key=lambda i: i.get("ts") or "", reverse=True)[:MAX_ITEMS]
        regions = list(dict.fromkeys(r for r, _, _ in FEEDS))
        data = {
            "meta": {
                "updated": now, "schema": SCHEMA, "themes": list(THEMES),
                "keyword_count": KEYWORD_COUNT, "regions": regions,
                "sources": [n for _, n, _ in FEEDS], "feed_status": status,
                "source_home": SOURCE_HOME, "focus": FOCUS_META, **sub_state,
            },
            "items": items,
        }
        OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Done. {new_count} new item(s). Feeds: {len(FEEDS) - len(failed)} ok, {len(failed)} failed.")
    if failed:
        print("Failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
