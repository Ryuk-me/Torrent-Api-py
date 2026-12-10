from torrent_api._sites.urls import YOURBITTORRENT
from torrent_api._sites.torznab_site import TorznabSite


class YourBittorrent(TorznabSite):
    """YourBittorrent asks automated tools to use its API instead of scraping pages (yourbittorrent.com/api.html)."""

    _name = "Your BitTorrent"
    BASE_URL = YOURBITTORRENT
