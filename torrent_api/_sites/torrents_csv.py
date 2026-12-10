import time
from urllib.parse import urlencode, quote_plus
from torrent_api._sites.urls import TORRENTSCSV
from torrent_api._core.http import get_json
from torrent_api._core.normalize import dated
from torrent_api._core.torznab import human_size


class TorrentsCsv:
    """torrents-csv.com: an open database of torrents with a JSON search API. It has no paging."""

    _name = "Torrents-CSV"

    def __init__(self):
        self.BASE_URL = TORRENTSCSV

    async def search(self, query, page, limit):
        start_time = time.time()
        if page > 1 or len(query.strip()) < 3:  # one page only; the API needs 3 or more characters
            return {"data": [], "current_page": page, "time": 0, "total": 0}
        body = await get_json(f"{self.BASE_URL}/service/search?" + urlencode({"q": query, "size": limit}))
        if body is None:
            return None
        data = [
            {
                "name": t["name"],
                "magnet": f"magnet:?xt=urn:btih:{t['infohash']}&dn={quote_plus(t['name'])}",
                "hash": t["infohash"],
                "size": human_size(t["size_bytes"]) if t.get("size_bytes") else None,
                "seeders": t.get("seeders"),
                "leechers": t.get("leechers"),
                "downloads": t.get("completed"),
                **dated(t.get("created_unix")),
            }
            for t in (body.get("torrents") or [])[:limit]  # the API may return more than size
        ]
        return {"data": data, "current_page": page, "total_pages": 1, "time": time.time() - start_time, "total": len(data)}
