import re
import time
from urllib.parse import urljoin
from selectolax.lexbor import LexborHTMLParser
from torrent_api._sites.urls import EZTV
from torrent_api._core.http import get_json, get_text
from torrent_api._core.normalize import dated
from torrent_api._core.torznab import human_size

_IMDB = re.compile(r"^(?:tt)?(\d{5,})$", re.I)
# the search page lists 100 rows with magnet links only with these display settings
_COOKIES = {"layout": "def_wlinks", "sort_no": "100"}


class Eztv:
    """EZTV (TV episodes). Recent and IMDb-id searches use its JSON API; text searches
    use its search page, which is behind Cloudflare."""

    _name = "EZTV"

    def __init__(self):
        self.BASE_URL = EZTV

    def _api_row(self, t):
        shot = t.get("large_screenshot") or t.get("small_screenshot")
        return {
            "name": t.get("title") or t.get("filename"),
            "url": t.get("episode_url"),
            "magnet": t.get("magnet_url"),
            "torrent": t.get("torrent_url"),
            "hash": t.get("hash"),
            "size": human_size(int(t["size_bytes"])) if t.get("size_bytes") else None,
            "seeders": t.get("seeds"),
            "leechers": t.get("peers"),
            **dated(t.get("date_released_unix")),
            "category": "TV",
            "imdb": f"tt{t['imdb_id']}" if str(t.get("imdb_id") or "0") != "0" else None,
            "screenshot": urljoin("https:", shot) if shot else None,
            "season": t.get("season"),
            "episode": t.get("episode"),
        }

    async def _api(self, page, limit, **params):
        start_time = time.time()
        query = "&".join(f"{k}={v}" for k, v in {"limit": limit, "page": page, **params}.items())
        body = await get_json(f"{self.BASE_URL}/api/get-torrents?{query}")
        if body is None:
            return None
        data = [self._api_row(t) for t in body.get("torrents") or []]
        return {
            "data": data,
            "current_page": page,
            "total_pages": -(-(body.get("torrents_count") or 0) // limit),
            "time": time.time() - start_time,
            "total": len(data),
        }

    def _parser(self, html):
        rows = []
        for tr in LexborHTMLParser(html).css("tr.forum_header_border"):
            link, magnet = tr.css_first("a.epinfo"), tr.css_first("a.magnet")
            tds = tr.css("td")
            if not link or len(tds) < 6:
                continue
            torrent = tr.css_first("a.download_1")
            rows.append(
                {
                    "name": link.text(strip=True),
                    "url": urljoin(self.BASE_URL, link.attributes["href"]),
                    "magnet": magnet.attributes.get("href") if magnet else None,
                    "torrent": urljoin(self.BASE_URL, torrent.attributes["href"]) if torrent else None,
                    "size": tds[3].text(strip=True),
                    "date": tds[4].text(strip=True),
                    "seeders": tds[5].text(strip=True),
                    "category": "TV",
                }
            )
        return rows

    async def search(self, query, page, limit):
        imdb = _IMDB.match(query.strip())
        if imdb:
            return await self._api(page, limit, imdb_id=imdb.group(1))
        start_time = time.time()
        slug = re.sub(r"[^a-z0-9]+", "-", query.lower()).strip("-")
        html = await get_text(f"{self.BASE_URL}/search/{slug}", cookies=_COOKIES)
        if html is None:
            return None
        rows = self._parser(html)
        data = rows[(page - 1) * limit: page * limit]  # one page of results
        return {
            "data": data,
            "current_page": page,
            "total_pages": -(-len(rows) // limit),
            "time": time.time() - start_time,
            "total": len(data),
        }

    async def recent(self, category, page, limit):
        return await self._api(page, limit)
