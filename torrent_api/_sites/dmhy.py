import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from selectolax.lexbor import LexborHTMLParser
from torrent_api._sites.urls import DMHY
from torrent_api._core.normalize import dated
from torrent_api._core.http import get_text

_CHINA = timezone(timedelta(hours=8))  # the site shows times in China Standard Time


class Dmhy:
    """動漫花園 (share.dmhy.org): a Chinese anime tracker."""

    _name = "DMHY"

    def __init__(self):
        self.BASE_URL = DMHY

    def _parser(self, html):
        rows = []
        for tr in LexborHTMLParser(html).css("table#topic_list tbody tr"):
            tds = tr.css("td")
            title = tr.css_first("td.title > a")
            if len(tds) < 9 or not title:
                continue
            magnet, team = tr.css_first("a.arrow-magnet"), tr.css_first("td.title span.tag a")
            stamp = tds[0].css_first("span")
            try:
                when = datetime.strptime(stamp.text(strip=True), "%Y/%m/%d %H:%M").replace(tzinfo=_CHINA)
            except (AttributeError, ValueError):
                when = None
            rows.append(
                {
                    "name": " ".join(title.text().split()),  # keywords are wrapped in spans; keep the spaces between them
                    "url": self.BASE_URL + title.attributes["href"],
                    "magnet": magnet.attributes.get("href") if magnet else None,
                    "size": tds[4].text(strip=True),
                    "seeders": tds[5].text(strip=True),
                    "leechers": tds[6].text(strip=True),
                    "downloads": tds[7].text(strip=True),
                    "uploader": tds[8].text(strip=True),
                    "category": tds[1].text(strip=True),
                    "team": team.text(strip=True) if team else None,
                    **dated(when),
                }
            )
        return rows

    async def _list(self, page, limit, **params):
        start_time = time.time()
        query = f"?{urlencode(params)}" if params else ""
        html = await get_text(f"{self.BASE_URL}/topics/list/page/{page}{query}")
        if html is None:
            return None
        data = self._parser(html)[:limit]
        return {"data": data, "current_page": page, "time": time.time() - start_time, "total": len(data)}

    async def search(self, query, page, limit):
        return await self._list(page, limit, keyword=query)

    async def recent(self, category, page, limit):
        return await self._list(page, limit)
