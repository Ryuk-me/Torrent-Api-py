"""Search torrent sites from Python: `torrent_api.search("ubuntu", site="1337x")`, Client, or AsyncClient."""
import logging
from importlib.metadata import PackageNotFoundError, version

from torrent_api.client import AsyncClient, Client, get_torrent, recent, search, sites, trending
from torrent_api.exceptions import (
    InvalidUrl, SiteRetired, SiteUnavailable, TorrentApiError, UnknownSite, UnsupportedFeature,
)
from torrent_api.models import SearchResult, SiteInfo, Torrent
from torrent_api.settings import Settings

try:
    __version__ = version("torrent-api-py")
except PackageNotFoundError:  # running from a source tree that isn't installed
    __version__ = "0+unknown"

# the library never configures logging; applications add their own handlers
logging.getLogger("torrent_api").addHandler(logging.NullHandler())

__all__ = [
    "AsyncClient", "Client", "Settings",
    "search", "trending", "recent", "get_torrent", "sites",
    "Torrent", "SearchResult", "SiteInfo",
    "TorrentApiError", "UnknownSite", "SiteRetired", "UnsupportedFeature", "SiteUnavailable", "InvalidUrl",
    "__version__",
]
