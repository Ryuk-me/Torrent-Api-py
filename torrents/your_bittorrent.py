from constants.base_url import YOURBITTORRENT
from torrents.torznab_site import TorznabSite


class YourBittorrent(TorznabSite):
    """YourBittorrent asks automated tools to use its API instead of scraping pages (yourbittorrent.com/api.html)."""

    _name = "Your BitTorrent"
    BASE_URL = YOURBITTORRENT
