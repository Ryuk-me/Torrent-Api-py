import time
from urllib.parse import urlencode
from torrent_api._sites.urls import ANIMETOSHO
from torrent_api._core.http import get_json
from torrent_api._core.normalize import dated
from torrent_api._core.torznab import human_size


class AnimeTosho:
    """Anime Tosho mirrors anime releases from many trackers and serves them as a JSON feed."""

    _name = "AnimeTosho"

    def __init__(self):
        self.BASE_URL = ANIMETOSHO

    @staticmethod
    def _row(t):
        return {
            "name": t["title"],
            "url": t.get("link"),
            "magnet": t.get("magnet_uri"),
            "torrent": t.get("torrent_url"),
            "hash": t.get("info_hash"),
            "size": human_size(t["total_size"]) if t.get("total_size") else None,
            "seeders": t.get("seeders"),
            "leechers": t.get("leechers"),
            "downloads": t.get("torrent_downloaded_count"),
            **dated(t.get("timestamp")),
            "category": "Anime",
            "files": t.get("num_files"),
            "nzb": t.get("nzb_url"),
            "anidb_id": t.get("anidb_aid"),
            "nyaa_id": t.get("nyaa_id"),
        }

    async def _feed(self, page, limit, **params):
        start_time = time.time()
        body = await get_json(f"{self.BASE_URL}/json?" + urlencode({**params, "page": page}))
        if not isinstance(body, list):
            return None
        data = [self._row(t) for t in body[:limit]]
        return {"data": data, "current_page": page, "time": time.time() - start_time, "total": len(data)}

    async def search(self, query, page, limit):
        return await self._feed(page, limit, q=query)

    async def recent(self, category, page, limit):
        return await self._feed(page, limit)
