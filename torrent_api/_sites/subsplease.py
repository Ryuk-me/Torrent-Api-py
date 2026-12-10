import time
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, quote_plus, urlsplit
from torrent_api._sites.urls import SUBSPLEASE
from torrent_api._core.http import get_json
from torrent_api._core.normalize import dated
from torrent_api._core.torznab import human_size


class SubsPlease:
    """SubsPlease releases anime episodes and lists them through a small JSON API (no seeder counts)."""

    _name = "SubsPlease"

    def __init__(self):
        self.BASE_URL = SUBSPLEASE

    def _rows(self, body):
        rows = []
        # the API answers with an object keyed by "Show - Episode", or [] when nothing matches
        for ep in (body.values() if isinstance(body, dict) else []):
            when = parsedate_to_datetime(ep["release_date"]) if ep.get("release_date") else None
            for dl in ep.get("downloads") or []:
                size = parse_qs(urlsplit(dl["magnet"]).query).get("xl")  # the magnet carries the size
                rows.append(
                    {
                        "name": f"[SubsPlease] {ep['show']} - {ep['episode']} ({dl['res']}p)",
                        "url": f"{self.BASE_URL}/shows/{ep['page']}/" if ep.get("page") else None,
                        "magnet": dl["magnet"],
                        "size": human_size(int(size[0])) if size else None,
                        **dated(when),
                        "category": "Anime",
                        "uploader": "SubsPlease",
                        "poster": self.BASE_URL + ep["image_url"] if ep.get("image_url") else None,
                        "show": ep["show"],
                        "episode": ep["episode"],
                        "resolution": f"{dl['res']}p",
                    }
                )
        return rows

    async def _list(self, params, page, limit):
        start_time = time.time()
        body = await get_json(f"{self.BASE_URL}/api/?{params}&tz=UTC")
        if body is None:
            return None
        rows = self._rows(body)
        data = rows[(page - 1) * limit: page * limit]  # the API has no paging
        return {
            "data": data,
            "current_page": page,
            "total_pages": -(-len(rows) // limit),
            "time": time.time() - start_time,
            "total": len(data),
        }

    async def search(self, query, page, limit):
        return await self._list(f"f=search&s={quote_plus(query)}", page, limit)

    async def recent(self, category, page, limit):
        return await self._list("f=latest", page, limit)
