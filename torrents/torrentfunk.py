from constants.base_url import TORRENTFUNK
from torrents.torznab_site import TorznabSite


class TorrentFunk(TorznabSite):
    """TorrentFunk asks automated tools to use its Torznab API instead of scraping pages (torrentfunk.com/apis.html)."""

    _name = "Torrent Funk"
    BASE_URL = TORRENTFUNK
