import time
from torrent_api._sites.urls import KNABEN
from torrent_api._core.http import post_api
from torrent_api._core.torznab import human_size

# our category names -> Knaben's category ids (a parent id matches all of its subcategories)
_CATEGORIES = {
    "music": [1000000], "tv": [2000000], "movies": [3000000], "games": [4001000, 7000000],
    "apps": [4002000, 8000000], "xxx": [5000000], "anime": [6000000], "books": [9000000], "other": [10000000],
}


class Knaben:
    """Knaben indexes many public trackers and answers through a JSON API."""

    _name = "Knaben"

    def __init__(self):
        self.BASE_URL = KNABEN

    @staticmethod
    def _row(h):
        return {
            "name": h["title"],
            "url": h.get("details"),
            "magnet": h.get("magnetUrl"),
            "torrent": h.get("link"),
            "hash": h.get("hash"),
            "size": human_size(h["bytes"]) if h.get("bytes") else None,
            "seeders": h.get("seeders"),
            "leechers": h.get("peers"),
            "downloads": h.get("grabs"),
            "date": (h.get("date") or "")[:16].replace("T", " ") or None,
            "published": h.get("date"),
            "category": h.get("category"),
            "tracker": h.get("cachedOrigin"),
        }

    async def _search(self, page, limit, query=None, category=None, order_by="seeders"):
        start_time = time.time()
        payload = {
            "order_by": order_by, "order_direction": "desc",
            "from": (page - 1) * limit, "size": limit, "hide_unsafe": True,
        }
        if query:
            payload.update(query=query, search_type="100%", search_field="title")
        if category:
            payload["categories"] = _CATEGORIES[category]
        body = await post_api(self.BASE_URL + "/v1", payload)
        if body is None:
            return None
        data = [self._row(h) for h in body.get("hits") or []]
        total = (body.get("total") or {}).get("value") or 0
        return {
            "data": data,
            "current_page": page,
            "total_pages": -(-total // limit),
            "time": time.time() - start_time,
            "total": len(data),
        }

    async def search(self, query, page, limit):
        return await self._search(page, limit, query)

    async def search_by_category(self, query, category, page, limit):
        return await self._search(page, limit, query, category)

    async def recent(self, category, page, limit):
        return await self._search(page, limit, category=category, order_by="date")
