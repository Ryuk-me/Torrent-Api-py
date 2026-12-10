from constants.base_url import TORLOCK
from torrents.torznab_site import TorznabSite


class Torlock(TorznabSite):
    """Torlock asks automated tools to use its Torznab API instead of scraping pages (torlock.com/apis.html)."""

    _name = "Torlock"
    BASE_URL = TORLOCK
