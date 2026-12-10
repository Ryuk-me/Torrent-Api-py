import asyncio
import re
import time
from urllib.parse import quote
from selectolax.lexbor import LexborHTMLParser
from torrent_api._core.asyncio_fix import decorator_asyncio_fix
import logging
from torrent_api._core.http import Scraper, fetch_text, http_session
from torrent_api._sites.urls import KICKASS

log = logging.getLogger("torrent_api")


class Kickass:
    _name = "Kick Ass"
    def __init__(self):
        self.BASE_URL = KICKASS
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
                poster = tree.css_first("a.movieCover")
                if poster:
                    poster = poster.css_first("img").attributes["src"]
                    obj["poster"] = self.BASE_URL + poster
                imgs = tree.css_first("div.data").css("img")
                if imgs and len(imgs) > 0:
                    obj["screenshot"] = [img.attributes["src"] for img in imgs]
                magnet_and_torrent = tree.css("a.kaGiantButton")
                magnet = magnet_and_torrent[0].attributes["href"]
                obj["hash"] = re.search(
                    r"([{a-f\d,A-F\d}]{32,40})\b", magnet
                ).group(0)
                obj["magnet"] = magnet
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

    def _parser(self, htmls):
        try:
            for html in htmls:
                if not html:  # not fetched (blocked, down or timed out); already logged
                    return None, None
                tree = LexborHTMLParser(html)
                list_of_urls = []
                my_dict = {"data": []}
                for tr in tree.css("tr.odd,tr.even"):
                    td = tr.css("td")
                    name = tr.css_first("a.cellMainLink").text().strip()
                    url = self.BASE_URL + tr.css_first("a.cellMainLink").attributes["href"]
                    list_of_urls.append(url)
                    if name:
                        size = td[1].text().strip()
                        seeders = td[4].text().strip()
                        leechers = td[5].text().strip()
                        uploader = td[2].text().strip()
                        date = td[3].text().strip()

                        my_dict["data"].append(
                            {
                                "name": name,
                                "size": size,
                                "date": date,
                                "seeders": seeders,
                                "leechers": leechers,
                                "url": url,
                                "uploader": uploader,
                            }
                        )
                    if len(my_dict["data"]) == self.LIMIT:
                        break
                try:
                    pages = tree.css_first("div.pages")
                    current_page = int(pages.css_first("a.active").text())
                    pages = pages.css("a")
                    total_page = pages[-1].text()
                    if total_page == ">>":
                        total_page = pages[-2].text()
                    my_dict["current_page"] = current_page
                    my_dict["total_pages"] = int(total_page)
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
            url = self.BASE_URL + "/usearch/{}/{}/".format(query, page)
            return await self.parser_result(start_time, url, session)

    async def parser_result(self, start_time, url, session):
        htmls = await Scraper().get_all_results(session, url)
        result, urls = self._parser(htmls)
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
            if not category:
                url = self.BASE_URL + "/top-100"
            else:
                if category == "tv":
                    category == "television"
                elif category == "apps":
                    category = "applications"
                url = self.BASE_URL + "/top-100-{}/".format(category)
            return await self.parser_result(start_time, url, session)

    async def recent(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            if not category:
                url = self.BASE_URL + "/new/"
            else:
                url = self.BASE_URL + "/{}/".format(category)
            return await self.parser_result(start_time, url, session)
