#!/usr/bin/env python3
"""Generate an RSS 2.0 feed from the Nikkei press-release listing page.

Source: https://www.nikkei.com/pressrelease/
Output: feed.xml next to this script (latest 50 items).
"""
import html as htmlmod
import re
import sys
import urllib.request
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path
from xml.sax.saxutils import escape

SOURCE_URL = "https://www.nikkei.com/pressrelease/"
OUT = Path(__file__).resolve().parent / "feed.xml"
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
      "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36")
MAX_ITEMS = 50


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse(page: str):
    # Each card carries <time dateTime="...Z"> before its title link.
    events = []
    for m in re.finditer(r'dateTime="([0-9T:\.\-]+Z)"', page):
        events.append((m.start(), "time", m.group(1)))
    for m in re.finditer(
            r'<a href="(/article/[A-Z0-9_]+/)" class="titleLink_[^"]*">(.*?)</a>',
            page, re.S):
        events.append((m.start(), "title", (m.group(1), m.group(2))))
    for m in re.finditer(
            r'<a href="/pressrelease/\?au=1" class="topic_[^"]*">(.*?)</a>',
            page, re.S):
        events.append((m.start(), "topic", m.group(1)))
    events.sort(key=lambda e: e[0])

    items = []
    cur_time = None
    cur = None
    for _, kind, val in events:
        if kind == "time":
            cur_time = val
        elif kind == "title":
            path, raw_title = val
            title = htmlmod.unescape(re.sub(r"<[^>]+>", "", raw_title)).strip()
            cur = {"path": path, "title": title, "time": cur_time,
                   "category": None}
            items.append(cur)
        elif kind == "topic" and cur is not None and cur["category"] is None:
            cur["category"] = htmlmod.unescape(
                re.sub(r"<[^>]+>", "", val)).strip()

    seen = set()
    unique = []
    for it in items:
        if it["path"] in seen or not it["title"]:
            continue
        seen.add(it["path"])
        unique.append(it)
    return unique[:MAX_ITEMS]


def rfc822(iso_z: str) -> str:
    try:
        dt = datetime.strptime(iso_z, "%Y-%m-%dT%H:%M:%S.%fZ")
    except ValueError:
        dt = datetime.strptime(iso_z, "%Y-%m-%dT%H:%M:%SZ")
    return format_datetime(dt.replace(tzinfo=timezone.utc))


def build_rss(items) -> str:
    now = format_datetime(datetime.now(timezone.utc))
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        "<title>日経プレスリリース</title>",
        f"<link>{SOURCE_URL}</link>",
        "<description>日本経済新聞 プレスリリース一覧から生成したRSSフィード</description>",
        "<language>ja</language>",
        f"<lastBuildDate>{now}</lastBuildDate>",
    ]
    for it in items:
        link = "https://www.nikkei.com" + it["path"]
        parts.append("<item>")
        parts.append(f"<title>{escape(it['title'])}</title>")
        parts.append(f"<link>{link}</link>")
        parts.append(f'<guid isPermaLink="true">{link}</guid>')
        if it["time"]:
            parts.append(f"<pubDate>{rfc822(it['time'])}</pubDate>")
        if it["category"]:
            parts.append(f"<category>{escape(it['category'])}</category>")
        parts.append("</item>")
    parts.append("</channel>")
    parts.append("</rss>")
    return "\n".join(parts) + "\n"


def main() -> int:
    page = fetch(SOURCE_URL)
    items = parse(page)
    if not items:
        print("no items parsed; leaving existing feed untouched", file=sys.stderr)
        return 1
    OUT.write_text(build_rss(items), encoding="utf-8")
    print(f"wrote {OUT} with {len(items)} items")
    return 0


if __name__ == "__main__":
    sys.exit(main())
