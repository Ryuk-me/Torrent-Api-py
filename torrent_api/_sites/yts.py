import json
import math
import time
from datetime import datetime, timezone
from urllib.parse import quote, quote_plus, urlencode
from torrent_api._core.http import Scraper, http_session
from torrent_api._sites.urls import YTS

# the trackers YTS's API documentation lists for building magnet links
_TRACKERS = "".join(
    "&tr=" + quote(t, safe="")
    for t in [
        "udp://open.demonii.com:1337/announce",
        "udp://tracker.openbittorrent.com:80",
        "udp://tracker.coppersurfer.tk:6969",
        "udp://glotorrents.pw:6969/announce",
        "udp://tracker.opentrackr.org:1337/announce",
        "udp://torrent.gresille.org:80/announce",
        "udp://p4p.arenabg.com:1337",
        "udp://tracker.leechers-paradise.org:6969",
    ]
)
_TYPES = {"web": "WEB", "bluray": "BluRay"}


def _runtime(minutes):
    if not minutes:
        return ""
    hours, mins = divmod(int(minutes), 60)
    return f"{hours} hr {mins} min" if hours else f"{mins} min"


def _iso(ts):
    return datetime.fromtimestamp(int(ts), timezone.utc).isoformat() if ts else None


class Yts:
    _name = "YTS"

    def __init__(self):
        self.BASE_URL = YTS
        self.LIMIT = None

    def _movie(self, m):
        """One row per file (quality), so every row carries its own magnet like other sites' rows."""
        rows = []
        for t in m.get("torrents") or []:
            kind = _TYPES.get(t.get("type", ""), t.get("type", "").title())
            name = f"{m['title_long']} [{t['quality']}] [{kind}] [YTS]"
            rows.append(
                {
                    "name": name,
                    "url": m["url"],
                    "size": t["size"],
                    "torrent": t["url"],
                    "magnet": f"magnet:?xt=urn:btih:{t['hash']}&dn={quote_plus(name)}{_TRACKERS}",
                    "hash": t["hash"],
                    "seeders": t.get("seeds"),
                    "leechers": t.get("peers"),
                    "date": t.get("date_uploaded") or str(m["year"]),
                    "published": _iso(t.get("date_uploaded_unix") or m.get("date_uploaded_unix")),
                    "category": "Movies",
                    "imdb": m.get("imdb_code") or None,
                    "poster": m.get("large_cover_image"),
                    "quality": t["quality"],
                    "type": kind,
                    "year": m.get("year"),
                    "genre": m.get("genres") or [],
                    "rating": m.get("rating"),
                    "runtime": _runtime(m.get("runtime")),
                    "description": (m.get("description_full") or "").strip(),
                }
            )
        return rows

    async def _list(self, page, limit, **params):
        start_time = time.time()
        self.LIMIT = limit
        query = urlencode({"page": page, "limit": limit, **params})
        url = f"{self.BASE_URL}/api/v2/list_movies.json?{query}"
        async with http_session() as session:
            texts = await Scraper().get_all_results(session, url)
        try:
            data = json.loads(texts[0])["data"]
        except Exception:
            return None
        movies = data.get("movies") or []
        return {
            # one row per file (quality), capped at limit like every other site
            "data": [row for m in movies for row in self._movie(m)][:limit],
            "current_page": data.get("page_number", page),
            "total_pages": math.ceil(data.get("movie_count", 0) / (data.get("limit") or limit or 1)),
            "time": time.time() - start_time,
        }

    async def search(self, query, page, limit):
        return await self._list(page, limit, query_term=query, sort_by="date_added")

    # the API has no trending list; most downloaded is the closest it offers
    async def trending(self, category, page, limit):
        return await self._list(page, limit, sort_by="download_count")

    async def recent(self, category, page, limit):
        return await self._list(page, limit, sort_by="date_added")
