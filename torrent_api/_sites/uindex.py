import time
from datetime import datetime
from urllib.parse import urlencode
from selectolax.lexbor import LexborHTMLParser
from torrent_api._sites.urls import UINDEX
from torrent_api._core.http import get_text
from torrent_api._core.normalize import dated

_CATEGORIES = {"movies": 1, "tv": 2, "games": 3, "music": 4, "apps": 5, "xxx": 6, "anime": 7, "other": 8}


class Uindex:
    """uindex.org: a general index. Its search pages are behind Cloudflare."""

    _name = "Uindex"

    def __init__(self):
        self.BASE_URL = UINDEX

    def _parser(self, html):
        rows = []
        for tr in LexborHTMLParser(html).css("table.uk-table > tbody > tr"):
            link, magnet = tr.css_first("a.uk-link"), tr.css_first("a.uk-mag")
            if not link:
                continue
            cell = lambda c: (tr.css_first(c).text(strip=True) if tr.css_first(c) else None)
            stamp = tr.css_first("td.c-age time")
            when = stamp.attributes.get("datetime") if stamp else None
            rows.append(
                {
                    "name": link.attributes.get("title") or link.text(strip=True),
                    "url": self.BASE_URL + link.attributes["href"],
                    "magnet": magnet.attributes.get("href") if magnet else None,
                    "size": cell("td.c-size"),
                    "seeders": cell("td.c-seed"),
                    "leechers": cell("td.c-leech"),
                    "category": cell("td.c-cat"),
                    **dated(datetime.fromisoformat(when) if when else None),
                }
            )
        return rows

    async def _search(self, page, limit, query="", category=None):
        start_time = time.time()
        params = {"search": query, "c": _CATEGORIES[category] if category else 0, "p": page}
        html = await get_text(f"{self.BASE_URL}/search.php?{urlencode(params)}")
        if html is None:
            return None
        data = self._parser(html)[:limit]
        return {"data": data, "current_page": page, "time": time.time() - start_time, "total": len(data)}

    async def search(self, query, page, limit):
        return await self._search(page, limit, query)

    async def search_by_category(self, query, category, page, limit):
        return await self._search(page, limit, query, category)

    async def recent(self, category, page, limit):
        return await self._search(page, limit, category=category)
