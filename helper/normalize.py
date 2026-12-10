"""Puts every result into one shape, whatever site it came from.

Every row has exactly the keys in FIELDS (None when the site doesn't give one);
whatever else a site offers goes under "extra". Conversions:
  seeders, leechers, downloads - int
  size_bytes  - parsed from "size" (sites write GB for GiB, so all units are powers of 1024)
  published   - ISO 8601 UTC time parsed from "date"; relative dates ("3 days ago") are approximate
  hash        - upper-case hex info hash, taken from the magnet when the site gives none
  languages   - languages tagged in the release name (e.g. "ITA", "Hindi", "MULTi")
"""
import base64
import re
from datetime import datetime, timedelta, timezone

_SIZE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*([KMGTP]?)i?B\b", re.I)
_POWERS = {"": 0, "K": 1, "M": 2, "G": 3, "T": 4, "P": 5}
_BTIH = re.compile(r"btih:([A-Za-z0-9]{40}|[A-Za-z2-7]{32})\b")
_RELATIVE = re.compile(
    r"^(\d+)\s*(s|sec|second|min|minute|m|h|hr|hour|d|day|w|week|mo|month|y|yr|year)s?\+?(\s+ago)?$", re.I
)
_UNIT_SECONDS = {
    "s": 1, "sec": 1, "second": 1,
    "m": 60, "min": 60, "minute": 60,
    "h": 3600, "hr": 3600, "hour": 3600,
    "d": 86400, "day": 86400,
    "w": 604800, "week": 604800,
    "mo": 2592000, "month": 2592000,
    "y": 31536000, "yr": 31536000, "year": 31536000,
}
# 1337x: "Mar. 7th '17", "5pm Dec. 9th", "1:49am"
_X1337 = re.compile(
    r"^(?:(\d{1,2})(?::(\d\d))?([ap]m)\s*)?(?:([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th))?(?:\s+'(\d\d))?$", re.I
)
_FORMATS = ("%d %B %Y", "%m/%d/%Y", "%Y-%m-%d %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%a, %d %b %Y %H:%M:%S %z")


def size_bytes(text):
    m = _SIZE.search(text or "")
    if not m:
        return None
    return int(float(m.group(1).replace(",", "")) * 1024 ** _POWERS[m.group(2).upper()])


def info_hash(magnet):
    m = _BTIH.search(magnet or "")
    if not m:
        return None
    h = m.group(1)
    return (base64.b32decode(h.upper()).hex() if len(h) == 32 else h).upper()


def _x1337(text, now):
    m = _X1337.match(text)
    if not m or not any(m.groups()):
        return None
    hour, minute, ampm, month, day, year = m.groups()
    d = now
    if month:
        try:
            d = datetime.strptime(f"{month[:3].title()} {day} {now.year}", "%b %d %Y").replace(tzinfo=timezone.utc)
        except ValueError:
            return None
        if year:
            d = d.replace(year=2000 + int(year))
        elif d > now:  # "Dec. 9th" seen in January is last year's
            d = d.replace(year=now.year - 1)
    h = int(hour) % 12 + (12 if (ampm or "").lower() == "pm" else 0) if hour else 0
    return d.replace(hour=h, minute=int(minute or 0), second=0, microsecond=0)


def published(text, now=None):
    now = now or datetime.now(timezone.utc)
    text = " ".join(str(text or "").split())
    if not text:
        return None
    low = text.lower()
    if low in ("today", "just now", "now"):
        d = now
    elif low == "yesterday":
        d = now - timedelta(days=1)
    elif m := _RELATIVE.match(text):
        d = now - timedelta(seconds=int(m.group(1)) * _UNIT_SECONDS[m.group(2).lower()])
    else:
        d = None
        for fmt in _FORMATS:
            try:
                d = datetime.strptime(text, fmt)
                break
            except ValueError:
                pass
        if d is None:
            d = _x1337(text, now)
        if d is None:
            return None
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc).replace(microsecond=0).isoformat()


def dated(when):
    """The date and published fields for a unix timestamp or an aware datetime."""
    if not when:
        return {"date": None, "published": None}
    d = when if isinstance(when, datetime) else datetime.fromtimestamp(int(when), timezone.utc)
    d = d.astimezone(timezone.utc).replace(microsecond=0)
    return {"date": d.strftime("%Y-%m-%d %H:%M"), "published": d.isoformat()}


FIELDS = (
    "name", "site", "url", "magnet", "torrent", "hash", "size", "size_bytes",
    "seeders", "leechers", "downloads", "date", "published", "category", "uploader",
    "imdb", "languages", "files", "poster", "screenshot", "found_on", "extra",
)
# every response has exactly these top-level keys
RESULT_FIELDS = ("data", "total", "current_page", "total_pages", "dropped_without_link", "time")

# release-name tags per language; matched as whole tokens, case-insensitively
_LANGUAGE_TAGS = {
    "english": ("eng", "english"),
    "hindi": ("hin", "hindi"),
    "tamil": ("tam", "tamil"),
    "telugu": ("tel", "telugu"),
    "malayalam": ("mal", "malayalam"),
    "kannada": ("kan", "kannada"),
    "bengali": ("ben", "bengali"),
    "french": ("fre", "fra", "french", "truefrench", "vff", "vostfr"),
    "german": ("ger", "deu", "german", "deutsch"),
    "italian": ("ita", "italian"),
    "spanish": ("spa", "esp", "spanish", "castellano", "latino"),
    "portuguese": ("por", "portuguese", "dublado"),
    "russian": ("rus", "russian"),
    "japanese": ("jpn", "japanese"),
    "korean": ("kor", "korean"),
    "chinese": ("chi", "chs", "cht", "chinese", "mandarin", "cantonese"),
    "arabic": ("ara", "arabic"),
    "turkish": ("tur", "turkish"),
    "polish": ("polish",),
    "dutch": ("dutch",),
    "multi": ("multi", "dual"),
}
_TAG_TO_LANGUAGE = {tag: lang for lang, tags in _LANGUAGE_TAGS.items() for tag in tags}
_IMDB = re.compile(r"^tt\d{5,}$")


def languages(name):
    tokens = re.split(r"[^a-z]+", (name or "").lower())
    return sorted({_TAG_TO_LANGUAGE[t] for t in tokens if t in _TAG_TO_LANGUAGE})


def _int(value):
    try:
        return int(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return None


def _has_link(row):
    # libgen books carry a direct download link instead of a magnet
    return bool(row["magnet"] or row["torrent"] or row["extra"].get("download"))


def normalize_item(item, site, now):
    extra = dict(item)
    row = {k: extra.pop(k, None) for k in FIELDS}
    row["extra"] = {**(row["extra"] or {}), **extra}
    if row["files"] is not None and not isinstance(row["files"], list):
        row["extra"]["file_count"] = _int(row["files"])  # some sites give a count, not names
        row["files"] = None
    if row["screenshot"] is not None and not isinstance(row["screenshot"], list):
        row["screenshot"] = [row["screenshot"]]
    row["site"] = site
    row["found_on"] = [site]
    for k in ("seeders", "leechers", "downloads"):
        row[k] = _int(row[k])
    row["size_bytes"] = size_bytes(row["size"])
    row["published"] = row["published"] or published(row["date"], now)
    row["hash"] = (row["hash"] or info_hash(row["magnet"]) or "").upper() or None
    row["imdb"] = row["imdb"] if _IMDB.match(str(row["imdb"] or "")) else None
    tagged = row["extra"].pop("language", None)  # libgen gives the book's language
    row["languages"] = sorted(set(languages(row["name"])) | ({tagged.lower()} if tagged else set()))
    return row


def normalize(result, site):
    """Puts a scraper result into the shared shape and drops rows that have no link."""
    if result is None:
        return None
    now = datetime.now(timezone.utc)
    rows = [normalize_item(i, site, now) for i in result.get("data", [])]
    data = [r for r in rows if _has_link(r)]
    return {
        "data": data,
        "total": len(data),
        "current_page": result.get("current_page"),
        "total_pages": result.get("total_pages"),
        # the site listed these, but their detail pages failed, so there was no link to return
        "dropped_without_link": len(rows) - len(data),
        "time": result.get("time"),
    }


if __name__ == "__main__":
    now = datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc)
    assert size_bytes("1.5 GB") == size_bytes("1.5 GiB") == int(1.5 * 1024**3)
    assert size_bytes("739 kB") == 739 * 1024 and size_bytes("0 B") == 0 and size_bytes(None) is None
    assert size_bytes("1,234.5 MB") == int(1234.5 * 1024**2)
    assert size_bytes(". MB") is None and size_bytes("74.33MB") == int(74.33 * 1024**2)
    assert info_hash("magnet:?xt=urn:btih:a6baddd076ee717935156c385ce9da3e7f48a1f7&dn=x") == "A6BADDD076EE717935156C385CE9DA3E7F48A1F7"
    assert info_hash("magnet:?xt=urn:btih:UW5N3UDW5ZYXSNIVNQ4FZ2O2HZ7URIPX") == base64.b32decode("UW5N3UDW5ZYXSNIVNQ4FZ2O2HZ7URIPX").hex().upper()
    cases = {
        "Mar. 7th '17": "2017-03-07T00:00:00+00:00",
        "5pm Dec. 9th": "2026-12-09T17:00:00+00:00",
        "1:49am": "2026-12-10T01:49:00+00:00",
        "Dec. 25th": "2025-12-25T00:00:00+00:00",
        "May 1st '24": "2024-05-01T00:00:00+00:00",
        "2026-11-14 10:18": "2026-11-14T10:18:00+00:00",
        "14 November 2026": "2026-11-14T00:00:00+00:00",
        "12/17/2018": "2018-12-17T00:00:00+00:00",
        "4d ago": "2026-12-06T12:00:00+00:00",
        "25days": "2026-11-15T12:00:00+00:00",
        "1hour": "2026-12-10T11:00:00+00:00",
        "1 Year+": "2025-12-10T12:00:00+00:00",
        "6 minutes ago": "2026-12-10T11:54:00+00:00",
        "Yesterday": "2026-12-09T12:00:00+00:00",
        "Sat, 14 Nov 2026 10:18:00 +0100": "2026-11-14T09:18:00+00:00",
        "2024": None,
        "": None,
        "garbage": None,
    }
    for text, want in cases.items():
        got = published(text, now)
        assert got == want, (text, got, want)
    r = normalize({"data": [{"name": "a.ITA.ENG", "seeders": "1,204", "magnet": "magnet:?xt=urn:btih:" + "ab" * 20, "files": "3"}, {"name": "b"}]}, "x")
    assert r["total"] == 1 and r["dropped_without_link"] == 1 and set(r) == set(RESULT_FIELDS)
    row = r["data"][0]
    assert tuple(row) == FIELDS and row["seeders"] == 1204 and row["hash"] == "AB" * 20 and row["site"] == "x"
    assert row["languages"] == ["english", "italian"] and row["extra"] == {"file_count": 3} and row["files"] is None
    b = normalize({"data": [{"name": "Book", "download": "https://x/y", "language": "English", "md5": "z"}]}, "libgen")["data"][0]
    assert b["languages"] == ["english"] and b["extra"] == {"download": "https://x/y", "md5": "z"}
    assert languages("Movie.2024.1080p.Tam+Tel+Hin.MULTi") == ["hindi", "multi", "tamil", "telugu"]
    assert languages("Ubuntu 24.04 Desktop") == []
    print("normalize self-check passed")
