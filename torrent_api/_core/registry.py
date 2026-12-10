from torrent_api._sites.bitsearch import Bitsearch
from torrent_api._sites.kickass import Kickass
from torrent_api._sites.libgen import Libgen
from torrent_api._sites.limetorrents import Limetorrent
from torrent_api._sites.nyaa_si import NyaaSi
from torrent_api._sites.pirate_bay import PirateBay
from torrent_api._sites.torlock import Torlock
from torrent_api._sites.torrentfunk import TorrentFunk
from torrent_api._sites.x1337 import x1337
from torrent_api._sites.your_bittorrent import YourBittorrent
from torrent_api._sites.yts import Yts
from torrent_api._sites.ext import Ext
from torrent_api._sites.therarbg import TheRarbg
from torrent_api._sites.tgx import Tgx
from torrent_api._sites.knaben import Knaben
from torrent_api._sites.torrents_csv import TorrentsCsv
from torrent_api._sites.subsplease import SubsPlease
from torrent_api._sites.eztv import Eztv
from torrent_api._sites.animetosho import AnimeTosho
from torrent_api._sites.uindex import Uindex
from torrent_api._sites.tokyotosho import Tokyotosho
from torrent_api._sites.dmhy import Dmhy
from collections.abc import Sequence
from urllib.parse import urlsplit
from torrent_api._core.http import REQUEST_INTERVAL
from torrent_api.exceptions import SiteRetired, UnknownSite, UnsupportedFeature

# Optional keys of a site:
#   cloudflare       - its pages are behind a Cloudflare check, so it needs FLARESOLVERR_URL
#   mirrors          - other domains serving the same site, tried in order when the main one fails
#   request_interval - minimum seconds between two requests to it, for sites that throttle bursts

all_sites = {
    "1337x": {
        "mirrors": ["https://1337x.st", "https://x1337x.ws", "https://x1337x.eu", "https://x1337x.cc"],
        "request_interval": 0.1,
        "website": x1337,
        "cloudflare": True,  # needs FLARESOLVERR_URL
        "trending_available": True,
        "trending_category": True,
        "search_by_category": True,
        "recent_available": True,
        "recent_category_available": True,
        "categories": [
            "anime",
            "music",
            "games",
            "tv",
            "apps",
            "documentaries",
            "other",
            "xxx",
            "movies",
        ],
        "limit": 100,
    },
    "torlock": {
        "website": Torlock,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": [
            "anime",
            "music",
            "games",
            "tv",
            "apps",
            "other",
            "xxx",
            "movies",
            "books",
        ],  # served by Torlock's Torznab API, which has no documentaries or images category
        "limit": 50,
    },
    "nyaasi": {
        "mirrors": ["https://nyaa.wiki"],
        "request_interval": 0.5,
        "website": NyaaSi,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 50,
    },
    "piratebay": {
        "website": PirateBay,
        "trending_available": True,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["tv"],
        "limit": 50,
    },
    "bitsearch": {
        "website": Bitsearch,
        "trending_available": True,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": False,
        "recent_category_available": False,
        "categories": [],
        "limit": 50,
    },
    "kickass": {
        "request_interval": 0.1,
        "website": Kickass,
        "trending_available": True,
        "trending_category": True,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": [
            "anime",
            "music",
            "games",
            "tv",
            "apps",
            "documentaries",
            "other",
            "xxx",
            "movies",
            "books",
        ],  # television applications
        "limit": 50,
    },
    "libgen": {
        "website": Libgen,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": False,
        "recent_category_available": False,
        "categories": [],
        "limit": 25,
    },
    "yts": {
        "mirrors": ["https://movies-api.accel.li"],
        "request_interval": 0.5,
        "website": Yts,
        "trending_available": True,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 20,
    },
    "limetorrent": {
        "request_interval": 0.1,
        "website": Limetorrent,
        "trending_available": True,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": [
            "anime",
            "music",
            "games",
            "tv",
            "apps",
            "other",
            "movies",
            "books",
        ],  # applications and tv-shows
        "limit": 50,
    },
    "torrentfunk": {
        "website": TorrentFunk,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": [
            "anime",
            "music",
            "games",
            "tv",
            "apps",
            "xxx",
            "movies",
            "books",
        ],  # television # software #adult # ebooks
        "limit": 50,
    },
    "ybt": {
        "mirrors": ["https://yourbittorrent2.com"],  # behind Cloudflare, so only used with FLARESOLVERR_URL
        "website": YourBittorrent,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": [
            "anime",
            "music",
            "games",
            "tv",
            "apps",
            "xxx",
            "movies",
            "books",
            "other",
        ],  # served by its Torznab API, which has no pictures category
        "limit": 20,
    },
    "therarbg": {
        "website": TheRarbg,
        "trending_available": True,
        "trending_category": True,
        "search_by_category": True,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["movies", "tv", "games", "music", "apps", "anime", "books", "documentaries", "other", "xxx"],
        "limit": 100,
    },
    "ext": {
        "request_interval": 0.1,
        "website": Ext,
        "cloudflare": True,  # needs FLARESOLVERR_URL
        "trending_available": True,
        "trending_category": True,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["movies", "tv", "music", "games", "apps", "books", "anime", "other"],
        "limit": 50,
    },
    "tgx": {
        "website": Tgx,
        "mirrors": ["https://torrentgalaxy.info"],
        "trending_available": True,
        "trending_category": True,
        "search_by_category": True,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["movies", "tv", "games", "music", "apps", "anime", "books", "documentaries", "other", "xxx"],
        "limit": 100,
    },
    "knaben": {
        "website": Knaben,
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": True,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["movies", "tv", "music", "games", "apps", "anime", "books", "xxx", "other"],
        "limit": 100,
    },
    "torrentscsv": {
        "website": TorrentsCsv,
        "request_interval": 1,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": False,
        "recent_category_available": False,
        "categories": [],
        "limit": 100,
    },
    "subsplease": {
        "website": SubsPlease,
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 50,
    },
    "eztv": {
        "website": Eztv,
        "cloudflare": True,  # text search needs FLARESOLVERR_URL; recent and IMDb-id search (tt1234567) don't
        "mirrors": ["https://eztv.wf", "https://eztv.tf"],
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 100,
    },
    "animetosho": {
        "website": AnimeTosho,
        "cloudflare": True,  # needs FLARESOLVERR_URL
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 75,
    },
    "uindex": {
        "website": Uindex,
        "cloudflare": True,  # needs FLARESOLVERR_URL
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": True,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["movies", "tv", "games", "music", "apps", "xxx", "anime", "other"],
        "limit": 100,
    },
    "tokyotosho": {
        "website": Tokyotosho,
        "mirrors": ["https://www.tokyotosho.info"],  # behind Cloudflare
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 75,
    },
    "dmhy": {
        "website": Dmhy,
        "request_interval": 0.5,
        "trending_available": False,
        "trending_category": False,
        "search_by_category": False,
        "recent_available": True,
        "recent_category_available": False,
        "categories": [],
        "limit": 80,
    },
}

# sites that stopped working; requests for them get a 410 with the reason
deprecated_sites = {
    "zooqle": "site is down (Cloudflare 522: origin unreachable)",
    "magnetdl": "site is down (Cloudflare 522: origin unreachable)",
    "glodls": "site serves a placeholder page instead of torrents",
    "torrentproject": "torrentproject2.com and torrentproject.cc have both expired",
}

for _info in all_sites.values():
    if _info.get("request_interval"):
        for _base in [_info["website"]().BASE_URL, *_info.get("mirrors", [])]:
            REQUEST_INTERVAL[urlsplit(_base).netloc] = _info["request_interval"]

sites_config = {
    key: {
        **site_info, 
        "website": site_info["website"]._name
    } for key, site_info in all_sites.items()
}

# method -> (flag that says the site supports it, flag that says it supports a category)
_FEATURES = {
    "search": (None, None),
    "search_by_category": ("search_by_category", None),
    "trending": ("trending_available", "trending_category"),
    "recent": ("recent_available", "recent_category_available"),
}
_LABELS = {"search": "Search", "search_by_category": "Category search", "trending": "Trending", "recent": "Recent"}


def unsupported(site, method, category):
    """Returns why the site can't serve this request, or None if it can."""
    info = all_sites[site]
    feature, category_flag = _FEATURES[method]
    if feature and not info[feature]:
        return f"{_LABELS[method]} is not available for {site}."
    if category is not None:
        if category_flag and not info[category_flag]:
            return f"{_LABELS[method]} by category is not available for {site}."
        if category not in info["categories"]:
            return f"Category {category!r} is not available for {site}."
    return None


def resolve(site: str | Sequence[str] | None, method: str, category: str | None) -> tuple[list[str], dict[str, str]]:
    """Returns (sites to run, {site: "not supported"}) for a site argument.

    None means every site that supports the request. A string is split on commas; names are
    stripped, lowercased and deduplicated in order. One named site that can't serve the request
    raises UnsupportedFeature; in a list of several it is skipped instead.
    """
    if site is None:
        return [s for s in all_sites if not unsupported(s, method, category)], {}
    parts = site.split(",") if isinstance(site, str) else site
    if not isinstance(parts, (list, tuple)) or not all(isinstance(n, str) for n in parts):
        raise TypeError(f"site must be a name, a comma-separated string or a list of names, not {site!r}")
    names = list(dict.fromkeys(n.strip().lower() for n in parts if n.strip()))
    if not names:
        raise UnknownSite("", all_sites)
    for name in names:
        if name in deprecated_sites:
            raise SiteRetired(name, deprecated_sites[name])
        if name not in all_sites:
            raise UnknownSite(name, all_sites)
    if len(names) == 1 and (problem := unsupported(names[0], method, category)):
        raise UnsupportedFeature(problem, names[0], all_sites[names[0]]["categories"])
    skipped = {n: "not supported" for n in names if unsupported(n, method, category)}
    return [n for n in names if n not in skipped], skipped
