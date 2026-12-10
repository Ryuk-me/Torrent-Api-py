"""SDK exceptions. Each str() is the HTTP API's error message for the same case."""


class TorrentApiError(Exception):
    """Base class of every torrent_api error."""


class UnknownSite(TorrentApiError, ValueError):
    def __init__(self, site, supported):
        self.site, self.supported = site, list(supported)
        super().__init__(f"Selected site not available: {site}" if site else "No site given.")

    def __reduce__(self):  # args holds only the message; rebuild from the init arguments (pickle, copy)
        return type(self), (self.site, self.supported)


class SiteRetired(TorrentApiError):
    def __init__(self, site, reason):
        self.site, self.reason = site, reason
        super().__init__(f"{site} is deprecated: {reason}")

    def __reduce__(self):
        return type(self), (self.site, self.reason)


class UnsupportedFeature(TorrentApiError, ValueError):
    """The message names the missing feature or category, e.g. "Trending is not available for x."."""

    def __init__(self, message, site, categories):
        self.site, self.categories = site, list(categories)
        super().__init__(message)

    def __reduce__(self):
        return type(self), (str(self), self.site, self.categories)


class SiteUnavailable(TorrentApiError):
    def __init__(self, site, dropped_without_link=0):
        self.site, self.dropped_without_link = site, dropped_without_link
        super().__init__(
            f"{site} listed {dropped_without_link} results, but none of their "
            "magnet links could be fetched. Try again later."
            if dropped_without_link
            else f"Couldn't get results from {site}: the site is blocked, down, timed out "
            "or has changed its layout. Try again later."
        )

    def __reduce__(self):
        return type(self), (self.site, self.dropped_without_link)


class InvalidUrl(TorrentApiError, ValueError):
    """The message says why, e.g. "URL is not on a supported site." or "URL belongs to x, not y."."""

    def __init__(self, message, supported=()):
        self.supported = list(supported)
        super().__init__(message)
