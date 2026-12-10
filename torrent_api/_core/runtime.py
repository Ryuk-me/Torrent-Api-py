"""Per-client state (settings, cache store, aiohttp session, Cloudflare clearances).

The HTTP and cache layers read it through current(), so the scrapers never take it as an argument.
"""
import asyncio
from contextlib import contextmanager
from contextvars import ContextVar

import aiohttp

from torrent_api.settings import Settings

# sock_* bounds each network step without counting time spent queued for a pooled connection
TIMEOUT = aiohttp.ClientTimeout(total=None, sock_connect=5, sock_read=10)
# caps parallel requests to one site so detail-page fan-out doesn't trip rate limits
LIMIT_PER_HOST = 10


class Runtime:
    def __init__(self, settings: Settings):
        from .cache import make_store  # cache.py imports current() from here

        self.settings = settings
        self.store = make_store(settings)
        # per-host headers carrying a solved Cloudflare clearance cookie, reused for direct requests;
        # also kept in the store so one solve serves every worker
        self.clearance: dict[str, dict] = {}
        # one FlareSolverr solve per host at a time; the other requests wait and reuse it
        self.solving: dict[str, asyncio.Lock] = {}
        self._session = self._loop = None

    async def session(self) -> aiohttp.ClientSession:
        """The client's session, reusing pooled connections and DNS across requests."""
        loop = asyncio.get_running_loop()
        # sessions and locks are bound to their loop; recreate if the loop changed (asyncio.run twice, Lambda)
        if self._session is None or self._session.closed or self._loop is not loop:
            if self._session is not None and self._loop.is_closed():
                # its loop is gone, so this only marks it closed; without it aiohttp logs "Unclosed client session"
                await self._session.close()
            # shortcut: a session on another loop that is still running is left open for that loop's requests;
            # close it there if one client is ever shared by two live loops at once
            self._session = aiohttp.ClientSession(
                timeout=TIMEOUT,
                connector=aiohttp.TCPConnector(limit_per_host=LIMIT_PER_HOST),
            )
            self._loop = loop
            self.solving = {}
        return self._session

    async def aclose(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
        if self.store is not None:
            await self.store.close()


_current: ContextVar[Runtime | None] = ContextVar("torrent_api_runtime", default=None)
_default: Runtime | None = None


def current() -> Runtime:
    """The runtime of the client running this request, else the default one."""
    global _default
    rt = _current.get()
    if rt is not None:
        return rt
    if _default is None:
        _default = Runtime(Settings())
    return _default


def set_default(rt: Runtime | None) -> None:
    global _default
    _default = rt


@contextmanager
def using(rt: Runtime):
    """Makes rt the runtime for this task and the tasks it starts."""
    token = _current.set(rt)
    try:
        yield rt
    finally:
        _current.reset(token)
