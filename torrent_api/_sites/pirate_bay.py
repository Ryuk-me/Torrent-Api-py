import json
import time
from datetime import datetime, timezone
from urllib.parse import quote, quote_plus
from torrent_api._core.http import Scraper, http_session
from torrent_api._sites.urls import PIRATEBAY, PIRATEBAY_API

# category names as the site shows them, keyed by the API's numeric category
_MAIN = {1: "Audio", 2: "Video", 3: "Applications", 4: "Games", 5: "Porn", 6: "Other"}
_SUB = {
    101: "Music", 102: "Audio books", 103: "Sound clips", 104: "FLAC", 199: "Other",
    201: "Movies", 202: "Movies DVDR", 203: "Music videos", 204: "Movie clips",
    205: "TV shows", 206: "Handheld", 207: "HD - Movies", 208: "HD - TV shows",
    209: "3D", 210: "CAM/TS", 211: "UHD/4k - Movies", 212: "UHD/4k - TV shows", 299: "Other",
    301: "Windows", 302: "Mac", 303: "UNIX", 304: "Handheld", 305: "IOS (iPad/iPhone)",
    306: "Android", 399: "Other OS",
    401: "PC", 402: "Mac", 403: "PSx", 404: "XBOX360", 405: "Wii", 406: "Handheld",
    407: "IOS (iPad/iPhone)", 408: "Android", 499: "Other",
    501: "Movies", 502: "Movies DVDR", 503: "Pictures", 504: "Games", 505: "HD - Movies",
    506: "Movie clips", 507: "UHD/4k - Movies", 599: "Other",
    601: "E-books", 602: "Comics", 603: "Pictures", 604: "Covers", 605: "Physibles", 699: "Other",
}
# the trackers the site itself puts in its magnet links
_TRACKERS = "".join(
    "&tr=" + quote(t, safe="")
    for t in [
        "http://p4p.arenabg.com:1337/announce",
        "udp://47.ip-51-68-199.eu:6969/announce",
        "udp://9.rarbg.me:2780/announce",
        "udp://9.rarbg.to:2710/announce",
        "udp://9.rarbg.to:2730/announce",
        "udp://9.rarbg.to:2920/announce",
        "udp://open.stealth.si:80/announce",
        "udp://opentracker.i2p.rocks:6969/announce",
        "udp://tracker.coppersurfer.tk:6969/announce",
        "udp://tracker.cyberia.is:6969/announce",
        "udp://tracker.dler.org:6969/announce",
        "udp://tracker.internetwarriors.net:1337/announce",
        "udp://tracker.leechers-paradise.org:6969/announce",
        "udp://tracker.openbittorrent.com:6969/announce",
        "udp://tracker.opentrackr.org:1337",
        "udp://tracker.pirateparty.gr:6969/announce",
        "udp://tracker.tiny-vps.com:6969/announce",
        "udp://tracker.torrent.eu.org:451/announce",
    ]
)


def _size(n):
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if n < 1024 or unit == "TiB":
            return f"{n:.2f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


def _date(ts):
    # the site shows "MM-DD HH:MM" for this year and "MM-DD YYYY" for older uploads
    d = datetime.fromtimestamp(ts, timezone.utc)
    return d.strftime("%m-%d %H:%M" if d.year == datetime.now(timezone.utc).year else "%m-%d %Y")


class PirateBay:
    _name = "Pirate Bay"

    def __init__(self):
        self.BASE_URL = PIRATEBAY
        self.LIMIT = None

    def _parser(self, texts):
        try:
            rows = json.loads(texts[0])
        except Exception:
            return None
        my_dict = {"data": []}
        for row in rows:
            # an empty search returns one placeholder row with id 0
            if str(row["id"]) == "0":
                continue
            cat = int(row["category"])
            name = row["name"]
            info_hash = row["info_hash"]
            my_dict["data"].append(
                {
                    "name": name,
                    "size": _size(int(row["size"])),
                    "seeders": str(row["seeders"]),
                    "leechers": str(row["leechers"]),
                    "category": f"{_MAIN.get(cat // 100, 'Other')} > {_SUB.get(cat, 'Other')}",
                    "uploader": row["username"],
                    "url": f"{self.BASE_URL}/description.php?id={row['id']}",
                    "date": _date(int(row["added"])),
                    "published": datetime.fromtimestamp(int(row["added"]), timezone.utc).isoformat(),
                    "hash": info_hash,
                    "imdb": row.get("imdb") or None,
                    "magnet": f"magnet:?xt=urn:btih:{info_hash}&dn={quote_plus(name)}{_TRACKERS}",
                }
            )
            if len(my_dict["data"]) == self.LIMIT:
                break
        return my_dict

    async def parser_result(self, start_time, url, session):
        texts = await Scraper().get_all_results(session, url)
        results = self._parser(texts)
        if results is not None:
            results["time"] = time.time() - start_time
            results["total"] = len(results["data"])
        return results

    # the API has no paging: a search returns its top 100 results at once
    async def search(self, query, page, limit):
        async with http_session() as session:
            self.LIMIT = limit
            url = PIRATEBAY_API + "/q.php?q=" + quote_plus(query)
            return await self.parser_result(time.time(), url, session)

    async def trending(self, category, page, limit):
        async with http_session() as session:
            self.LIMIT = limit
            url = PIRATEBAY_API + "/precompiled/data_top100_all.json"
            return await self.parser_result(time.time(), url, session)

    async def recent(self, category, page, limit):
        async with http_session() as session:
            self.LIMIT = limit
            # "tv" (the only category offered) has no recent feed, so it serves the top 100 TV shows
            name = "205" if category == "tv" else "recent"
            url = PIRATEBAY_API + f"/precompiled/data_top100_{name}.json"
            return await self.parser_result(time.time(), url, session)
