import re
import time
from urllib.parse import urlencode, urljoin
from selectolax.lexbor import LexborHTMLParser
from torrent_api._sites.urls import TOKYOTOSHO
from torrent_api._core.http import get_text

_STATS = re.compile(r"S:\s*(\d+)\s*L:\s*(\d+)\s*C:\s*(\d+)")
_INFO = re.compile(r"Size:\s*([\d.]+\s*[KMGT]?i?B)|Date:\s*([\d-]+ [\d:]+) UTC|Submitter:\s*([^|]+)")


class Tokyotosho:
    """Tokyo Toshokan: a BitTorrent library for Japanese media. Each torrent spans two table rows."""

    _name = "TokyoTosho"

    def __init__(self):
        self.BASE_URL = TOKYOTOSHO

    def _parser(self, html):
        rows, item = [], None
        for tr in LexborHTMLParser(html).css("table.listing tr"):
            top, bottom = tr.css_first("td.desc-top"), tr.css_first("td.desc-bot")
            if top:
                links = top.css("a")
                torrent = next((a for a in links if a.attributes.get("type") == "application/x-bittorrent"), None)
                if not torrent:
                    item = None
                    continue
                magnet = next((a for a in links if (a.attributes.get("href") or "").startswith("magnet:")), None)
                details = tr.css_first("td.web a[href*='details.php']")  # the cell may also link the release's website
                icon = tr.css_first("span[class^=sprite_cat-]")
                item = {
                    "name": torrent.text(strip=True),
                    "url": urljoin(self.BASE_URL + "/", details.attributes["href"]) if details else None,
                    "magnet": magnet.attributes["href"] if magnet else None,
                    "torrent": torrent.attributes.get("href"),
                    "category": icon.attributes["class"].removeprefix("sprite_cat-").title() if icon else None,
                }
                rows.append(item)
            elif bottom and item:
                for size, date, submitter in _INFO.findall(bottom.text()):
                    if size:
                        item["size"] = size
                    if date:
                        item["date"] = date
                    if submitter:
                        item["uploader"] = submitter.strip()
                stats = tr.css_first("td.stats")
                m = _STATS.search(stats.text()) if stats else None
                if m:
                    item["seeders"], item["leechers"], item["downloads"] = m.groups()
                item = None
        return rows

    async def _list(self, path, page, limit, **params):
        start_time = time.time()
        html = await get_text(f"{self.BASE_URL}/{path}?" + urlencode({**params, "page": page}))
        if html is None:
            return None
        data = self._parser(html)[:limit]
        return {"data": data, "current_page": page, "time": time.time() - start_time, "total": len(data)}

    async def search(self, query, page, limit):
        return await self._list("search.php", page, limit, terms=query, type=0)

    async def recent(self, category, page, limit):
        return await self._list("index.php", page, limit, cat=0)
