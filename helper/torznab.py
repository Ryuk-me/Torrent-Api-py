"""Reads Torznab feeds, a standard XML search API some torrent sites offer."""
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

_NS = {"torznab": "http://torznab.com/schemas/2015/feed"}

# Newznab category ids, as used by every Torznab feed
CATEGORY_NAMES = {
    2000: "Movies", 3000: "Music", 3030: "Audiobooks", 4000: "Software", 4050: "Games",
    5000: "TV", 5070: "Anime", 6000: "Adult", 7000: "Books", 7020: "eBooks", 8000: "Other",
}


def parse(xml_text):
    """Returns one dict per item: name, url, date, size (bytes), category, seeders, leechers, hash, magnet."""
    items = []
    for item in ET.fromstring(xml_text).iter("item"):
        attrs = {a.get("name"): a.get("value") for a in item.findall("torznab:attr", _NS)}
        pub = item.findtext("pubDate")
        category = int(attrs.get("category") or item.findtext("category") or 8000)
        items.append(
            {
                "name": item.findtext("title"),
                "url": item.findtext("comments") or item.findtext("guid"),
                "date": parsedate_to_datetime(pub).strftime("%Y-%m-%d %H:%M") if pub else None,
                "size": int(item.findtext("size") or attrs.get("size") or 0),
                "category": CATEGORY_NAMES.get(category, CATEGORY_NAMES.get(category // 1000 * 1000, "Other")),
                "seeders": attrs.get("seeders"),
                "leechers": attrs.get("leechers"),
                "hash": (attrs.get("infohash") or "").upper() or None,
                "magnet": attrs.get("magneturl") or item.findtext("link"),
            }
        )
    return items


def human_size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n} B" if unit == "B" else f"{n:.2f} {unit}"
        n /= 1024


if __name__ == "__main__":
    sample = """<?xml version="1.0"?><rss xmlns:torznab="http://torznab.com/schemas/2015/feed"><channel>
    <item><title>A &amp; B</title><comments>https://x/t/1</comments><pubDate>Sat, 14 Nov 2026 10:18:25 +0000</pubDate>
    <size>1141536878</size><link>magnet:?xt=urn:btih:ab</link><category>8000</category>
    <torznab:attr name="category" value="5070"/><torznab:attr name="seeders" value="34"/>
    <torznab:attr name="leechers" value="1"/><torznab:attr name="infohash" value="ab12"/></item></channel></rss>"""
    [row] = parse(sample)
    assert row == {
        "name": "A & B", "url": "https://x/t/1", "date": "2026-11-14 10:18", "size": 1141536878,
        "category": "Anime", "seeders": "34", "leechers": "1", "hash": "AB12", "magnet": "magnet:?xt=urn:btih:ab",
    }, row
    assert human_size(1141536878) == "1.06 GB" and human_size(512) == "512 B"
    print("torznab self-check passed")
