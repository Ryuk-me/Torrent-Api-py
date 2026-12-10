import asyncio
import hashlib
import re
import logging
import time
import weakref
from urllib.parse import urlencode
from selectolax.lexbor import LexborHTMLParser
from torrent_api._core.http import Scraper, http_session, post_json
from torrent_api._sites.urls import EXT

log = logging.getLogger("torrent_api")
# ext.to answers "Too many requests" when magnets are fetched in a burst; one semaphore per event loop
# because a semaphore binds to the loop it first waits on (asyncio.run twice, sync and async clients)
_MAGNET_CONCURRENCY: "weakref.WeakKeyDictionary[asyncio.AbstractEventLoop, asyncio.Semaphore]" = (
    weakref.WeakKeyDictionary()
)


def _magnet_slots() -> asyncio.Semaphore:
    loop = asyncio.get_running_loop()
    if loop not in _MAGNET_CONCURRENCY:
        _MAGNET_CONCURRENCY[loop] = asyncio.Semaphore(4)
    return _MAGNET_CONCURRENCY[loop]
_CATEGORIES = {"movies": 1, "tv": 2, "music": 3, "games": 4, "apps": 5, "books": 6, "anime": 7, "other": 8}


class Ext:
    """ext.to is behind Cloudflare, so it needs FLARESOLVERR_URL.
    Listings carry no magnets; the page fetches each one from /ajax/getSearchMagnet.php,
    signing the request with tokens embedded in the page, and so do we."""

    _name = "EXT"

    def __init__(self):
        self.BASE_URL = EXT
        self.LIMIT = None

    @staticmethod
    def _cell(td):
        # each cell is "<span class=add-block>Label</span> <span>value</span>"
        spans = td.css("div.add-block-wrapper > span")
        return spans[-1] if spans else None

    def _parser(self, html):
        tree = LexborHTMLParser(html)
        table = tree.css_first("table.search-table")
        if table is None:
            return None
        my_dict = {"data": []}
        for tr in table.css("tbody tr"):
            link = tr.css_first("a.torrent-title-link")
            td = tr.css("td")
            if link is None or len(td) < 6:
                continue
            posted = tr.css_first("div.related-posted")
            uploader = posted.css_first("a.external-user") if posted else None
            category = posted.css('a[href^="/"]') if posted else []
            age = self._cell(td[3])
            my_dict["data"].append(
                {
                    "name": link.text().strip(),
                    "size": self._cell(td[1]).text().strip(),
                    "files": self._cell(td[2]).text().strip(),
                    # the cell shows "3 weeks ago"; its title holds the exact date
                    "date": (age.attributes.get("title") or age.text()).strip(),
                    "seeders": self._cell(td[4]).text().strip(),
                    "leechers": self._cell(td[5]).text().strip(),
                    "uploader": uploader.text().strip() if uploader else None,
                    "category": category[-1].text().strip() if category else None,
                    "url": self.BASE_URL + link.attributes["href"],
                    "magnet": None,
                    "_id": (tr.css_first("a.search-magnet-btn") or link).attributes.get("data-id"),
                }
            )
            if len(my_dict["data"]) == self.LIMIT:
                break
        pages = [
            int(a.text().strip())
            for a in tree.css("ul.pages a")
            if a.text().strip().isdigit()
        ]
        if pages:
            my_dict["total_pages"] = max(pages)
        token = re.search(r"searchPageToken = '([0-9a-f]+)'", html)
        csrf = tree.css_first('meta[name="csrf-token"]')
        my_dict["_tokens"] = (token.group(1), csrf.attributes.get("content")) if token and csrf else None
        return my_dict

    async def _magnet(self, session, item, tokens, referer):
        torrent_id = item.pop("_id")
        if not (tokens and torrent_id):
            return
        page_token, csrf = tokens
        data = {"torrent_id": torrent_id, "hash": "", "name": "", "sessid": csrf}
        try:
            async with _magnet_slots():
                for attempt in range(3):
                    data["timestamp"] = ts = int(time.time())
                    data["hmac"] = hashlib.sha256(f"{torrent_id}|{ts}|{page_token}".encode()).hexdigest()
                    body = await post_json(session, f"{self.BASE_URL}/ajax/getSearchMagnet.php", data, referer)
                    if body.get("success") or "too many" not in str(body.get("error")).lower():
                        break
                    await asyncio.sleep(1.5 * (attempt + 1))
            if body.get("success"):
                item["magnet"] = body.get("url")
            else:
                log.warning("ext magnet for %s refused: %s", torrent_id, body.get("error"))
        except Exception as e:
            log.warning("ext magnet for %s failed: %s: %s", torrent_id, type(e).__name__, e)

    async def _browse(self, page, limit, **params):
        start_time = time.time()
        self.LIMIT = limit
        url = f"{self.BASE_URL}/browse/?{urlencode({**params, 'page': page})}"
        async with http_session() as session:
            html = (await Scraper().get_all_results(session, url))[0]
            result = self._parser(html) if html else None
            if result is not None:
                tokens = result.pop("_tokens")
                await asyncio.gather(*(self._magnet(session, i, tokens, url) for i in result["data"]))
        if result is not None:
            result["current_page"] = page
            result["time"] = time.time() - start_time
            result["total"] = len(result["data"])
        return result

    async def get_torrent_by_url(self, url):
        """Reads a torrent page and asks for its magnet the way the page's own button does."""
        start_time = time.time()
        async with http_session() as session:
            html = (await Scraper().get_all_results(session, url))[0]
            if not html:
                return None
            tree = LexborHTMLParser(html)
            button = tree.css_first("a.download-btn-magnet")
            token = re.search(r"pageToken = '([0-9a-f]+)'", html)
            csrf = tree.css_first('meta[name="csrf-token"]')
            if button is None or token is None or csrf is None:
                return {"data": []}
            torrent_id, ts = button.attributes.get("data-id"), int(time.time())
            data = {
                "torrent_id": torrent_id,
                "download_type": "magnet",
                "timestamp": ts,
                "hmac": hashlib.sha256(f"{torrent_id}|{ts}|{token.group(1)}".encode()).hexdigest(),
                "sessid": csrf.attributes.get("content"),
            }
            body = await post_json(session, f"{self.BASE_URL}/ajax/getTorrentMagnet.php", data, url)
        magnet = body.get("url") or (body.get("hash") and f"magnet:?xt=urn:btih:{body['hash']}")
        if not body.get("success") or not magnet:
            log.warning("ext magnet for %s refused: %s", url, body.get("error"))
            return None
        name = tree.css_first("h1")
        item = {"name": name.text(strip=True) if name else None, "url": url, "magnet": magnet}
        return {"data": [item], "time": time.time() - start_time, "total": 1}

    async def search(self, query, page, limit):
        return await self._browse(page, limit, q=query)

    async def recent(self, category, page, limit):
        cat = {"cat": _CATEGORIES[category]} if category else {}
        # unfiltered /browse/ is a category index, so a filter is needed; age=4 (last month) keeps the newest-first order
        return await self._browse(page, limit, sort="age", order="desc", age=4, **cat)

    # most seeded among torrents added in the last month (age=4)
    async def trending(self, category, page, limit):
        cat = {"cat": _CATEGORIES[category]} if category else {}
        return await self._browse(page, limit, sort="seeds", order="desc", age=4, **cat)
