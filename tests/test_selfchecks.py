import base64
from datetime import datetime, timezone

from torrent_api._core.cache import backoff
from torrent_api._core.runtime import Runtime, using
from torrent_api._core.normalize import (
    FIELDS,
    RESULT_FIELDS,
    info_hash,
    languages,
    normalize,
    published,
    size_bytes,
)
from torrent_api._core.torznab import human_size, parse
from torrent_api.settings import Settings


def test_normalize_selfcheck():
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


def test_cache_backoff_selfcheck():
    with using(Runtime(Settings(cache=None))) as rt:
        down_ttl, down_ttl_max = rt.settings.down_ttl, rt.settings.down_ttl_max
        assert backoff(1) == down_ttl and backoff(2) == 2 * down_ttl
        assert backoff(30) == down_ttl_max and backoff(3, retry_after=42) == 42
        assert backoff(1, retry_after=10**9) == down_ttl_max


def test_torznab_selfcheck():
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
