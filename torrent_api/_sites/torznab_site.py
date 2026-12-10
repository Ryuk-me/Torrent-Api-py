import time
from urllib.parse import urlencode
from torrent_api._core import torznab
from torrent_api._core.http import Scraper, http_session

# our category names -> Newznab ids that Torznab feeds accept
CATEGORIES = {
    "movies": 2000, "tv": 5000, "anime": 5070, "music": 3000, "games": 4050,
    "apps": 4000, "xxx": 6000, "books": 7020, "other": 8000,
}


class TorznabSite:
    """A site searched through its Torznab API instead of scraped pages.
    Torznab has no top list, so these sites offer search and recent, not trending.
    Subclasses set _name and BASE_URL."""

    _name = None
    BASE_URL = None

    def __init__(self):
        self.LIMIT = None

    async def _feed(self, limit, page=1, **params):
        start_time = time.time()
        self.LIMIT = limit
        params = {"t": "search", "limit": limit, "offset": (page - 1) * limit, **params}
        url = f"{self.BASE_URL}/torznab/api?{urlencode(params)}"
        async with http_session() as session:
            texts = await Scraper().get_all_results(session, url)
        try:
            items = torznab.parse(texts[0])
        except Exception:
            return None
        data = [{**i, "size": torznab.human_size(i["size"])} for i in items[:limit]]
        return {"data": data, "current_page": page, "time": time.time() - start_time, "total": len(data)}

    async def search(self, query, page, limit):
        return await self._feed(limit, page, q=query)

    async def recent(self, category, page, limit):
        cat = {"cat": CATEGORIES[category]} if category else {}
        return await self._feed(limit, page, **cat)
