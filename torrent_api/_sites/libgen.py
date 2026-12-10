import re
import time
from urllib.parse import urlencode
from selectolax.lexbor import LexborHTMLParser
from torrent_api._core.http import Scraper, http_session
from torrent_api._sites.urls import LIBGEN_MIRRORS


class Libgen:
    _name = "Libgen"

    def __init__(self):
        self.BASE_URL = LIBGEN_MIRRORS[0]
        self.LIMIT = None

    def _parser(self, html):
        tree = LexborHTMLParser(html)
        table = tree.css_first("table#tablelibgen")
        my_dict = {"data": []}
        if table is None:
            # a real libgen page without the table is an empty search; anything else is a failure
            title = tree.css_first("title")
            return my_dict if title is not None and "Library Genesis" in title.text() else None
        for tr in table.css("tbody tr"):
            td = tr.css("td")
            if len(td) < 9:
                continue
            title = td[0].css_first("a")
            md5 = next(
                (m.group(1) for a in td[8].css("a") if (m := re.search(r"md5=([0-9a-fA-F]{32})", a.attributes.get("href") or ""))),
                None,
            )
            file_id = re.search(r"id=(\d+)", (td[6].css_first("a") or title).attributes.get("href") or "")
            # query strings are dropped: they carry the site's referral and tracking tags
            mirrors = [
                a.attributes["href"].split("?")[0]
                for a in td[8].css("a")
                if (a.attributes.get("href") or "").startswith("http")
            ]
            my_dict["data"].append(
                {
                    "id": file_id.group(1) if file_id else None,
                    "authors": [a.strip() for a in td[1].text().split(";") if a.strip()],
                    "name": title.text().strip(),
                    "publisher": td[2].text().strip(),
                    "year": td[3].text().strip(),
                    "pages": td[5].text().strip(),
                    "language": td[4].text().strip(),
                    "size": td[6].text().strip(),
                    "extension": td[7].text().strip(),
                    "url": f"{self.BASE_URL}/{title.attributes['href'].lstrip('/')}",
                    "md5": md5,
                    "download": f"{self.BASE_URL}/ads.php?md5={md5}" if md5 else None,
                    "annas_archive": next((m for m in mirrors if "annas-archive" in m), None),
                    "mirrors": mirrors,
                }
            )
            if len(my_dict["data"]) == self.LIMIT:
                break
        return my_dict

    async def search(self, query, page, limit):
        start_time = time.time()
        self.LIMIT = limit
        params = urlencode({"req": query, "res": 100, "page": page})
        async with http_session() as session:
            # mirrors come and go: use the first one that answers with a results table
            for base in LIBGEN_MIRRORS:
                html = (await Scraper().get_all_results(session, f"{base}/index.php?{params}"))[0]
                self.BASE_URL = base
                result = self._parser(html) if html else None
                if result is not None:
                    result["current_page"] = page
                    result["time"] = time.time() - start_time
                    result["total"] = len(result["data"])
                    return result
        return None
