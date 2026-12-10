import re
import time
from urllib.parse import quote_plus, urljoin
from selectolax.lexbor import LexborHTMLParser
import logging
from torrent_api._core.http import Scraper, http_session
from torrent_api._sites.urls import NYAASI

log = logging.getLogger("torrent_api")


class NyaaSi:
    _name = "Nyaa"
    def __init__(self):
        self.BASE_URL = NYAASI
        self.LIMIT = None

    def _parser(self, htmls):
        try:
            for html in htmls:
                if not html:  # not fetched (blocked, down or timed out); already logged
                    return None
                tree = LexborHTMLParser(html)

                my_dict = {"data": []}
                for tr in tree.css_first("table").css("tr")[1:]:
                    td = tr.css("td")
                    name = td[1].css("a")[-1].text()
                    url = td[1].css("a")[-1].attributes["href"]
                    magnet_and_torrent = td[2].css("a")
                    magnet = magnet_and_torrent[-1].attributes["href"]
                    torrent = urljoin(self.BASE_URL, magnet_and_torrent[0].attributes["href"])
                    size = td[3].text()
                    date = td[4].text()
                    seeders = td[5].text()
                    leechers = td[6].text()
                    downloads = td[7].text()
                    category = td[0].css_first("a").attributes["title"].split("-")[0].strip()
                    my_dict["data"].append(
                        {
                            "name": name,
                            "size": size,
                            "seeders": seeders,
                            "leechers": leechers,
                            "category": category,
                            "hash": re.search(
                                r"([{a-f\d,A-F\d}]{32,40})\b", magnet
                            ).group(0),
                            "magnet": magnet,
                            "torrent": torrent,
                            "url": urljoin(self.BASE_URL, url),  # the nyaa.wiki mirror writes absolute links
                            "date": date,
                            "downloads": downloads,
                        }
                    )
                    if len(my_dict["data"]) == self.LIMIT:
                        break

                try:
                    ul = tree.css_first("ul.pagination")
                    tpages = ul.css("a")[-2].text()
                    current_page = ul.css_first("li.active").css_first("a").text()
                    my_dict["current_page"] = int(current_page)
                    my_dict["total_pages"] = int(tpages)
                except:
                    my_dict["current_page"] = None
                    my_dict["total_pages"] = None
                return my_dict
        except Exception:
            log.exception("%s: could not parse the page; its layout may have changed", self._name)
            return None

    async def search(self, query, page, limit):
        query = quote_plus(query, safe="")  # ':', '/', '#', '?' would otherwise break the URL
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL + "/?f=0&c=0_0&q={}&p={}".format(query, page)
            return await self.parser_result(start_time, url, session)

    async def parser_result(self, start_time, url, session):
        html = await Scraper().get_all_results(session, url)
        results = self._parser(html)
        if results is not None:
            results["time"] = time.time() - start_time
            results["total"] = len(results["data"])
            return results
        return results

    async def recent(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL
            return await self.parser_result(start_time, url, session)
