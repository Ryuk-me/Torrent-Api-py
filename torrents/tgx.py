from constants.base_url import TGX
from torrents.therarbg import TheRarbg


class Tgx(TheRarbg):
    """torrentgalaxy.one is a clone of the old TorrentGalaxy that runs TheRARBG's software."""

    _name = "TorrentGalaxy"

    def __init__(self):
        self.BASE_URL = TGX
