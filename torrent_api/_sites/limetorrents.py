import asyncio
import re
import time
from urllib.parse import quote
from selectolax.lexbor import LexborHTMLParser
from torrent_api._core.asyncio_fix import decorator_asyncio_fix
import logging
from torrent_api._core.http import Scraper, fetch_text, http_session
from torrent_api._sites.urls import LIMETORRENT

log = logging.getLogger("torrent_api")


class Limetorrent:
    _name = "Lime Torrents"
    def __init__(self):
        self.BASE_URL = LIMETORRENT
        self.LIMIT = None

    @decorator_asyncio_fix
    async def _individual_scrap(self, session, url, obj):
        try:
            html = await fetch_text(session, url, encoding="ISO-8859-1")
            tree = LexborHTMLParser(html)
            title = tree.css_first("h1") or tree.css_first("title")
            if title is not None:
                obj.setdefault("name", title.text(strip=True))
            imdb = re.search(r"imdb\.com/title/(tt\d{5,})", html)
            if imdb:
                obj["imdb"] = imdb.group(1)
            try:
                a_tag = tree.css("a.csprite_dltorrent")
                obj["torrent"] = a_tag[0].attributes["href"]
                obj["magnet"] = a_tag[-1].attributes["href"]
                obj["hash"] = re.search(
                    r"([{a-f\d,A-F\d}]{32,40})\b", obj["magnet"]
                ).group(0)
            except Exception:
                log.warning("detail page %s has no magnet link", url)
        except Exception as e:
            log.warning("detail page %s failed: %s: %s", url, type(e).__name__, e)
            return None

    async def get_torrent_by_url(self, url):
        start_time = time.time()
        obj = {"url": url}
        async with http_session() as session:
            await self._individual_scrap(session, url, obj)
        if not obj.get("magnet"):
            return None
        return {"data": [obj], "time": time.time() - start_time, "total": 1}

    async def _get_torrent(self, result, session, urls):
        tasks = []
        for idx, url in enumerate(urls):
            for obj in result["data"]:
                if obj["url"] == url:
                    task = asyncio.create_task(
                        self._individual_scrap(session, url, result["data"][idx])
                    )
                    tasks.append(task)
        await asyncio.gather(*tasks)
        return result

    def _parser(self, htmls, idx=0):
        try:
            for html in htmls:
                if not html:  # not fetched (blocked, down or timed out); already logged
                    return None, None
                tree = LexborHTMLParser(html)
                list_of_urls = []
                my_dict = {"data": []}

                for tr in tree.css("tr")[idx:]:
                    td = tr.css("td")
                    if len(td) == 0:
                        continue
                    name = td[0].text(strip=True)
                    url = self.BASE_URL + td[0].css("a")[-1].attributes["href"]
                    list_of_urls.append(url)
                    added_on_and_category = td[1].text(strip=True)
                    date = (added_on_and_category.split("-")[0]).strip()
                    category = (added_on_and_category.split("in")[-1]).strip()
                    size = td[2].text()
                    seeders = td[3].text()
                    leechers = td[4].text()
                    my_dict["data"].append(
                        {
                            "name": name,
                            "size": size,
                            "date": date,
                            "category": category if category != date else None,
                            "seeders": seeders,
                            "leechers": leechers,
                            "url": url,
                        }
                    )
                    if len(my_dict["data"]) == self.LIMIT:
                        break
                try:
                    div = tree.css_first("div.search_stat")
                    current_page = int(div.css_first("span.active").text())
                    total_page = int(div.css("a")[-2].text())
                    if current_page > total_page:
                        total_page = current_page
                    my_dict["current_page"] = current_page
                    my_dict["total_pages"] = total_page
                except:
                    ...
                return my_dict, list_of_urls
        except Exception:
            log.exception("%s: could not parse the page; its layout may have changed", self._name)
            return None, None

    async def search(self, query, page, limit):
        query = quote(query, safe="")  # ':', '/', '#', '?' would otherwise break the URL
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL + "/search/all/{}//{}".format(query, page)
            return await self.parser_result(start_time, url, session, idx=5)

    async def parser_result(self, start_time, url, session, idx=0):
        htmls = await Scraper().get_all_results(session, url)
        result, urls = self._parser(htmls, idx)
        if result is not None:
            results = await self._get_torrent(result, session, urls)
            results["time"] = time.time() - start_time
            results["total"] = len(results["data"])
            return results
        return result

    async def trending(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL + "/top100"
            return await self.parser_result(start_time, url, session)

    async def recent(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            if not category:
                url = self.BASE_URL + "/latest100"
            else:
                category = (category).capitalize()
                if category == "Apps":
                    category = "Applications"
                elif category == "Tv":
                    category = "TV-shows"
                url = self.BASE_URL + "/browse-torrents/{}/date/{}/".format(
                    category, page
                )
            return await self.parser_result(start_time, url, session)
