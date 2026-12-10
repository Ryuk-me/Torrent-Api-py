import re
import time
from urllib.parse import quote_plus
from selectolax.lexbor import LexborHTMLParser
import logging
from torrent_api._core.http import Scraper, http_session
from torrent_api._sites.urls import BITSEARCH

log = logging.getLogger("torrent_api")


class Bitsearch:
    _name = "Bit Search"
    def __init__(self):
        self.BASE_URL = BITSEARCH
        self.LIMIT = None

    @staticmethod
    def _stat(meta, *icons):
        # stats are found by their icon, since the site leaves out ones that are empty
        # and uses different icons on search and trending pages
        for span in meta.css("span.inline-flex"):
            if any(span.css_first(f"i.{icon}") is not None for icon in icons):
                value = span.css_first("span.font-medium") or span.css("span")[-1]
                return value.text().strip()
        return None

    def _card(self, link):
        # the result card is the closest ancestor that also holds the magnet link
        node = link
        while node is not None and node.css_first('a[href^="magnet:"]') is None:
            node = node.parent
        return node

    def _parser(self, htmls):
        try:
            for html in htmls:
                if not html:  # not fetched (blocked, down or timed out); already logged
                    return None
                tree = LexborHTMLParser(html)
                my_dict = {"data": []}
                for link in tree.css("h3 a[data-listed-torrent]"):
                    card = self._card(link)
                    if card is None:
                        continue
                    meta = card.css("div.torrent-result-meta")
                    category = meta[0].css_first("span.inline-flex > span").text().strip()
                    if not category:
                        continue
                    magnet = card.css_first('a[href^="magnet:"]').attributes["href"]
                    torrent = card.css_first('a[href^="/download/torrent/"]')
                    my_dict["data"].append(
                        {
                            "name": link.text().strip(),
                            "size": self._stat(meta[0], "fa-download", "fa-hdd"),
                            "seeders": card.css_first('[data-swarm-field="seeders"]').text().strip(),
                            "leechers": card.css_first('[data-swarm-field="leechers"]').text().strip(),
                            "category": category,
                            "hash": re.search(r"([{a-f\d,A-F\d}]{32,40})\b", magnet).group(0),
                            "magnet": magnet,
                            "torrent": self.BASE_URL + torrent.attributes["href"] if torrent else None,
                            "url": self.BASE_URL + link.attributes["href"],
                            "date": self._stat(meta[0], "fa-calendar", "fa-clock"),
                            "downloads": self._stat(meta[1], "fa-download") or "0",
                        }
                    )
                    if len(my_dict["data"]) == self.LIMIT:
                        break
                # pagination: the current page is the highlighted number, the last page the highest link
                numbers = [
                    int(n.text().strip())
                    for n in tree.css("nav a, nav span")
                    if n.text().strip().isdigit()
                ]
                current = tree.css_first("nav span.bg-primary")
                if numbers and current is not None:
                    my_dict["current_page"] = int(current.text().strip())
                    my_dict["total_pages"] = max(numbers)
                return my_dict
        except Exception:
            log.exception("%s: could not parse the page; its layout may have changed", self._name)
            return None

    async def search(self, query, page, limit):
        query = quote_plus(query, safe="")  # ':', '/', '#', '?' would otherwise break the URL
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL + "/search?q={}&page={}".format(query, page)
            return await self.parser_result(start_time, url, session)

    async def parser_result(self, start_time, url, session):
        html = await Scraper().get_all_results(session, url)
        results = self._parser(html)
        if results is not None:
            results["time"] = time.time() - start_time
            results["total"] = len(results["data"])
            return results
        return results

    async def trending(self, category, page, limit):
        async with http_session() as session:
            start_time = time.time()
            self.LIMIT = limit
            url = self.BASE_URL + "/trending"
            return await self.parser_result(start_time, url, session)
