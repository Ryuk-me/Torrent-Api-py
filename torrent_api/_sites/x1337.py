import asyncio
import re
import time
from urllib.parse import quote
from selectolax.lexbor import LexborHTMLParser
from torrent_api._core.asyncio_fix import decorator_asyncio_fix
import logging
from torrent_api._core.http import Scraper, fetch_text, http_session
from torrent_api._sites.urls import X1337

log = logging.getLogger("torrent_api")


class x1337:
    _name = "1337x"
    def __init__(self):
        self.BASE_URL = X1337
        self.LIMIT = None

    @staticmethod
    async def _retry(fetch):
        # in a burst, 1337x answers some requests with a 200 "Error something went wrong." page;
        # the same request a moment later gets the real one
        for attempt in range(3):
            html = await fetch()
            if not html or "<title>Error something went wrong." not in html:
                return html
            await asyncio.sleep(1 + attempt)
        log.warning("1337x kept answering with its error page; giving up on this request")
        return None

    @staticmethod
    async def _listing(session, url):
        return (await Scraper().get_all_results(session, url))[0]

    @decorator_asyncio_fix
    async def _individual_scrap(self, session, url, obj):
        try:
            html = await self._retry(lambda: fetch_text(session, url, encoding="ISO-8859-1"))
            tree = LexborHTMLParser(html)
            title = tree.css_first("h1") or tree.css_first("title")
            if title is not None:
                obj.setdefault("name", title.text(strip=True))
            imdb = re.search(r"imdb\.com/title/(tt\d{5,})", html)
            if imdb:
                obj["imdb"] = imdb.group(1)
            link = tree.css_first('.no-top-radius a[href^="magnet:"]') or tree.css_first('a[href^="magnet:"]')
            if link is None:
                log.warning("detail page %s has no magnet link", url)
                return None
            # the magnet goes in first, so a missing optional field below can't lose it
            obj["magnet"] = magnet = link.attributes["href"]
            obj["hash"] = re.search(r"([{a-f\d,A-F\d}]{32,40})\b", magnet).group(0)
            try:
                lis = tree.css("ul.list")[1].css("li")[0]
                imgs = [
                    img.attributes["data-original"]
                    for img in tree.css_first("div#description").css("img")
                    if (img.attributes.get("data-original") or "").endswith((".png", ".jpg", ".jpeg"))
                ]
                files = [f.text() for f in tree.css_first("div#files").css("li")]
                if len(imgs) > 0:
                    obj["screenshot"] = imgs
                obj["category"] = lis.css_first("span").text()
                obj["files"] = files
                poster = tree.css_first("div.torrent-image img")
                poster = poster.attributes.get("src") if poster else None
                if str(poster).startswith("//"):
                    obj["poster"] = "https:" + poster
                elif str(poster).startswith("/"):
                    obj["poster"] = self.BASE_URL + poster
            except (AttributeError, IndexError, KeyError) as e:
                log.info("detail page %s is missing some optional fields: %s", url, e)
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
                for tr in tree.css("tbody tr"):
                    td = tr.css("td")
                    link = td[0].css("a")[-1]
                    name = link.text()
                    if name:
                        url = self.BASE_URL + link.attributes["href"]
                        list_of_urls.append(url)
                        seeders = td[1].text()
                        leechers = td[2].text()
                        date = td[3].text()
                        size = td[4].text().replace(seeders, "")
                        uploader = td[5].css_first("a").text()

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
                    pages = tree.css(".pagination li a")
                    my_dict["current_page"] = int(pages[0].text())
                    tpages = pages[-1].text()
                    if tpages == ">>":
                        my_dict["total_pages"] = int(pages[-2].text())
                    else:
                        my_dict["total_pages"] = int(pages[-1].text())
                except:
                    ...
                return my_dict, list_of_urls
        except Exception:
            log.exception("%s: could not parse the page; its layout may have changed", self._name)
            return None, None

    async def search(self, query, page, limit):
        query = quote(query, safe="")  # ':', '/', '#', '?' would otherwise break the URL
        async with http_session() as session:
            self.LIMIT = limit
            start_time = time.time()
            url = self.BASE_URL + "/search/{}/{}/".format(query, page)
            return await self.parser_result(
                start_time, url, session, query=query, page=page
            )

    async def parser_result(self, start_time, url, session, page, query=None):
        htmls = [await self._retry(lambda: self._listing(session, url))]
        results, _ = self._parser(htmls)
        if results is None:
            return None
        # collect listing pages first, so detail pages are fetched once and only for kept results
        while query is not None and len(results["data"]) < self.LIMIT:
            page = page + 1
            url = self.BASE_URL + "/search/{}/{}/".format(query, page)
            res, _ = self._parser([await self._retry(lambda: self._listing(session, url))])
            if not res or not res["data"]:
                break
            results["data"].extend(res["data"])
            if "current_page" in res:
                results["current_page"] = res["current_page"]
        results["data"] = results["data"][: self.LIMIT]
        await self._get_torrent(
            results, session, [obj["url"] for obj in results["data"]]
        )
        results["time"] = time.time() - start_time
        results["total"] = len(results["data"])
        return results

    async def trending(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            if not category:
                # /home/ now fills its tables with JavaScript; /top-100 is rendered on the server
                url = self.BASE_URL + "/top-100"
            else:
                url = self.BASE_URL + "/popular-{}".format(category.lower())
            return await self.parser_result(start_time, url, session, page)

    async def recent(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            if not category:
                url = self.BASE_URL + "/trending"
            else:
                url = self.BASE_URL + "/cat/{}/{}/".format(
                    str(category).capitalize(), page
                )
            return await self.parser_result(start_time, url, session, page)

    async def search_by_category(self, query, category, page, limit):
        query = quote(query, safe="")  # ':', '/', '#', '?' would otherwise break the URL
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL + "/category-search/{}/{}/{}/".format(
                query, category.capitalize(), page
            )
            return await self.parser_result(start_time, url, session, page, query)
