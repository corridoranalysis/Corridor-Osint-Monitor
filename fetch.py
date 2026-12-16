"""
Collects public RSS/Atom feeds, keeps items that match KEYWORDS,
and writes items.json for the static site. Standard library only.

Run locally:  python fetch.py
"""
import hashlib
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

# ---- EDIT THESE ---------------------------------------------------------
FEEDS = {
    "BBC World":  "http://feeds.bbci.co.uk/news/world/rss.xml",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "The Guardian": "https://www.theguardian.com/world/rss",
    "DW":         "https://rss.dw.com/xml/rss-en-all",
    "France 24":  "https://www.france24.com/en/rss",
    "UN News":    "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    "NPR World":  "https://feeds.npr.org/1004/rss.xml",
}
KEYWORDS = [
    "border", "ceasefire", "sanctions", "missile", "troops", "military",
    "war", "conflict", "airstrike", "attack", "nuclear", "drone",
    "hostage", "refugee", "humanitarian", "coup", "protest", "election",
    "treaty", "summit",
]
MIN_ITEMS = 10     # if fewer matches exist, pad with the latest headlines
MAX_ITEMS = 500    # keep the newest N items so the file stays small
# -------------------------------------------------------------------------

OUT = Path("items.json")
USER_AGENT = "osint-monitor/0.2 (personal research)"
ATOM = "{http://www.w3.org/2005/Atom}"


def fetch_xml(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=20) as resp:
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
        link = en.find(ATOM + "link")
        yield {
            "title": (en.findtext(ATOM + "title") or "").strip(),
            "link": link.get("href", "") if link is not None else "",
            "summary": en.findtext(ATOM + "summary") or "",
            "published": (en.findtext(ATOM + "updated") or "").strip(),
        }


def matches(title, summary):
    """Whole-word match (plurals allowed) so 'war' does not hit 'warm'."""
    text = (title + " " + re.sub(r"<[^>]+>", " ", summary)).lower()
    return [k for k in KEYWORDS if re.search(r"\b" + re.escape(k) + r"(s|es)?\b", text)]


def make_item(source, it, hits, now):
    uid = hashlib.sha256(it["link"].encode()).hexdigest()[:16]
    return uid, {
        "id": uid, "source": source, "title": it["title"],
        "link": it["link"], "published": it["published"],
        "matched": hits, "fetched_at": now,
    }


def main():
    existing = {}
    if OUT.exists():
        try:
            for i in json.loads(OUT.read_text(encoding="utf-8")).get("items", []):
                existing[i["id"]] = i
        except (json.JSONDecodeError, KeyError):
            print("[!] items.json unreadable, starting fresh")

    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    new_count, failed, fallback = 0, 0, []

    for source, url in FEEDS.items():
        try:
            root = fetch_xml(url)
        except Exception as e:
            failed += 1
            print(f"[!] {source}: {e}")
            continue
        spare = 0
        for it in parse(root):
            if not it["link"] or not it["title"]:
                continue
            hits = matches(it["title"], it["summary"])
            if not hits:
                if spare < 3:          # remember a few headlines as padding
                    spare += 1
                    fallback.append((source, it))
                continue
            uid, item = make_item(source, it, hits, now)
            if uid not in existing:
                existing[uid] = item
                new_count += 1

    if failed == len(FEEDS):
        print("[!] every feed failed, keeping old data")
        sys.exit(1)

    for source, it in fallback:        # guarantee at least MIN_ITEMS on the page
        if len(existing) >= MIN_ITEMS:
            break
        uid, item = make_item(source, it, ["latest"], now)
        if uid not in existing:
            existing[uid] = item
            new_count += 1

    if new_count or not OUT.exists():
        items = sorted(existing.values(), key=lambda i: i["fetched_at"], reverse=True)[:MAX_ITEMS]
        data = {
            "meta": {"updated": now, "keywords": KEYWORDS, "sources": list(FEEDS)},
            "items": items,
        }
        OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Done. {new_count} new item(s), {failed} feed(s) failed, {len(existing)} total.")


if __name__ == "__main__":
    main()
