from torrent_api._sites.urls import TORLOCK
from torrent_api._sites.torznab_site import TorznabSite


class Torlock(TorznabSite):
    """Torlock asks automated tools to use its Torznab API instead of scraping pages (torlock.com/apis.html)."""

    _name = "Torlock"
    BASE_URL = TORLOCK
