from torrent_api._sites.urls import TORRENTFUNK
from torrent_api._sites.torznab_site import TorznabSite


class TorrentFunk(TorznabSite):
    """TorrentFunk asks automated tools to use its Torznab API instead of scraping pages (torrentfunk.com/apis.html)."""

    _name = "Torrent Funk"
    BASE_URL = TORRENTFUNK
