import json
import math
import re
import time
from datetime import datetime, timezone
from urllib.parse import quote, quote_plus
from torrent_api._core.http import Scraper, http_session
from torrent_api._sites.urls import THERARBG

_CATEGORIES = {
    "movies": "Movies", "tv": "TV", "games": "Games", "music": "Music", "apps": "Apps",
    "anime": "Anime", "books": "Books", "documentaries": "Documentaries", "other": "Other", "xxx": "XXX",
}
_TRACKERS = "".join(
    "&tr=" + quote(t, safe="")
    for t in [
        "udp://tracker.opentrackr.org:1337/announce",
        "udp://open.stealth.si:80/announce",
        "udp://tracker.torrent.eu.org:451/announce",
        "udp://exodus.desync.com:6969/announce",
        "udp://explodie.org:6969/announce",
    ]
)
_PAGE_SIZE = 50


def _size(n):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB":
            return f"{n:.2f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


class TheRarbg:
    """therarbg.to serves its listings as JSON when ":format:json" is added to the path."""

    _name = "TheRARBG"

    def __init__(self):
        self.BASE_URL = THERARBG

    def _row(self, r):
        slug = re.sub(r"[^A-Za-z0-9]+", "-", r["n"]).strip("-") or "torrent"
        added = datetime.fromtimestamp(r["a"], timezone.utc) if r.get("a") else None
        return {
            "name": r["n"],
            "url": f"{self.BASE_URL}/post-detail/{r['pk']}/{slug}/",
            "magnet": f"magnet:?xt=urn:btih:{r['h']}&dn={quote_plus(r['n'])}{_TRACKERS}",
            "hash": r["h"],
            "size": _size(int(r.get("s") or 0)),
            "seeders": r.get("se"),
            "leechers": r.get("le"),
            "date": added.strftime("%Y-%m-%d %H:%M") if added else None,
            "published": added.isoformat() if added else None,
            "category": r.get("c"),
            "uploader": r.get("u"),
            "imdb": r.get("i"),
            "tags": r.get("tg") or [],
        }

    async def _posts(self, path, page, limit):
        start_time = time.time()
        # results come 50 to a page; fetch as many pages as the limit needs
        first = (page - 1) * limit // _PAGE_SIZE + 1
        skip = (page - 1) * limit % _PAGE_SIZE
        rows, total = [], 0
        async with http_session() as session:
            for site_page in range(first, first + math.ceil((skip + limit) / _PAGE_SIZE)):
                url = f"{self.BASE_URL}/get-posts/{path}:format:json/?page={site_page}"
                text = (await Scraper().get_all_results(session, url))[0]
                try:
                    body = json.loads(text)
                except (TypeError, ValueError):
                    if not rows:
                        return None
                    break
                total = body.get("total") or 0
                rows += body.get("results") or []
                if not body.get("links", {}).get("next"):
                    break
        data = [self._row(r) for r in rows[skip: skip + limit]]
        return {
            "data": data,
            "current_page": page,
            "total_pages": math.ceil(total / limit) if limit else None,
            "time": time.time() - start_time,
            "total": len(data),
        }

    @staticmethod
    def _keywords(query):
        # ":" and "/" separate path parameters, so they can't appear in the keywords
        return quote(re.sub(r"[:/]+", " ", query).strip(), safe="")

    async def search(self, query, page, limit):
        return await self._posts(f"keywords:{self._keywords(query)}", page, limit)

    async def search_by_category(self, query, category, page, limit):
        path = f"keywords:{self._keywords(query)}:category:{_CATEGORIES[category]}"
        return await self._posts(path, page, limit)

    async def recent(self, category, page, limit):
        cat = f":category:{_CATEGORIES[category]}" if category else ""
        return await self._posts(f"order:-a{cat}", page, limit)

    # most seeded among uploads from the last 10 days
    async def trending(self, category, page, limit):
        cat = f":category:{_CATEGORIES[category]}" if category else ""
        return await self._posts(f"order:-se{cat}:time:10D", page, limit)
