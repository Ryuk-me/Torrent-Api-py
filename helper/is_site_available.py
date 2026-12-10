from torrents.bitsearch import Bitsearch
from torrents.kickass import Kickass
from torrents.libgen import Libgen
from torrents.limetorrents import Limetorrent
from torrents.nyaa_si import NyaaSi
from torrents.pirate_bay import PirateBay
from torrents.torlock import Torlock
from torrents.torrentfunk import TorrentFunk
from torrents.x1337 import x1337
from torrents.your_bittorrent import YourBittorrent
from torrents.yts import Yts
from torrents.ext import Ext
from torrents.therarbg import TheRarbg

all_sites = {
    "1337x": {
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
}

# sites that stopped working; requests for them get a 410 with the reason
deprecated_sites = {
    "zooqle": "site is down (Cloudflare 522: origin unreachable)",
    "magnetdl": "site is down (Cloudflare 522: origin unreachable)",
    "tgx": "domain no longer resolves",
    "glodls": "site serves a placeholder page instead of torrents",
    "torrentproject": "torrentproject2.com and torrentproject.cc have both expired",
}

sites_config = {
    key: {
        **site_info, 
        "website": site_info["website"]._name
    } for key, site_info in all_sites.items()
}

class DeprecatedSite(Exception):
    """Raised for a site that no longer works; main.py turns it into a 410 response."""

    def __init__(self, site):
        self.site, self.reason = site, deprecated_sites[site]


def active_sites():
    return all_sites


def check_if_site_available(site):
    if site in deprecated_sites:
        raise DeprecatedSite(site)
    return all_sites if site in all_sites else False
