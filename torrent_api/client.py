"""AsyncClient (awaited, for bots) and Client (blocking, for scripts), plus the module-level shortcuts.

Each client owns a Runtime (settings, cache store, aiohttp session, Cloudflare clearances), made current
for the duration of each call. A closed client raises RuntimeError on its next call; make a new one instead.
"""
import asyncio
import atexit
import threading

from torrent_api._core.results import lookup, run, site_list
from torrent_api._core.runtime import Runtime, using
from torrent_api.models import SearchResult, SiteInfo
from torrent_api.settings import Settings


class AsyncClient:
    """Async client. Use `async with AsyncClient() as c:` or call `await c.close()` when done."""

    def __init__(self, settings: Settings | None = None):
        self._runtime = Runtime(settings or Settings())
        self._closed = False

    async def _call(self, fn, *args, **kwargs):
        if self._closed:
            raise RuntimeError("This client is closed; create a new one.")
        with using(self._runtime):
            return await fn(*args, **kwargs)

    async def search(self, query: str, site=None, *, category=None, page=1, limit=None,
                     uploader=None, language=None) -> SearchResult:
        """Searches one site, several ("1337x,nyaasi" or a list) or all (None). A category uses category search."""
        method, args = ("search_by_category", (query, category)) if category else ("search", (query,))
        return await self._call(run, site, method, args, page=page, limit=limit, category=category,
                                uploader=uploader, language=language)

    async def trending(self, site=None, *, category=None, page=1, limit=None,
                       uploader=None, language=None) -> SearchResult:
        return await self._call(run, site, "trending", (category,), page=page, limit=limit, category=category,
                                uploader=uploader, language=language)

    async def recent(self, site=None, *, category=None, page=1, limit=None,
                     uploader=None, language=None) -> SearchResult:
        return await self._call(run, site, "recent", (category,), page=page, limit=limit, category=category,
                                uploader=uploader, language=language)

    async def get_torrent(self, url: str) -> SearchResult:
        """The one torrent on a torrent page URL of a supported site."""
        return await self._call(lookup, url)

    async def sites(self) -> list[SiteInfo]:
        return await self._call(site_list)

    async def close(self) -> None:
        """Closes the session and the cache store. Safe to call twice."""
        if not self._closed:
            self._closed = True
            await self._runtime.aclose()

    aclose = close  # the name contextlib.aclosing() calls

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.close()


class Client:
    """Blocking client. Runs an AsyncClient on a private event loop in a daemon thread, started on first
    call, so it also works where an event loop is already running (Jupyter, async code). Use `with Client()`
    or call close() when done; close() stops the thread."""

    def __init__(self, settings: Settings | None = None):
        self._async = AsyncClient(settings)
        self._loop = self._thread = None
        self._lock = threading.Lock()

    def _run(self, coro):
        with self._lock:
            if self._async._closed:
                coro.close()
                raise RuntimeError("This client is closed; create a new one.")
            if self._loop is None:
                self._loop = asyncio.new_event_loop()
                self._thread = threading.Thread(target=self._loop.run_forever, name="torrent_api.Client", daemon=True)
                self._thread.start()
        return asyncio.run_coroutine_threadsafe(coro, self._loop).result()

    def search(self, query: str, site=None, **options) -> SearchResult:
        """Same arguments as AsyncClient.search."""
        return self._run(self._async.search(query, site, **options))

    def trending(self, site=None, **options) -> SearchResult:
        return self._run(self._async.trending(site, **options))

    def recent(self, site=None, **options) -> SearchResult:
        return self._run(self._async.recent(site, **options))

    def get_torrent(self, url: str) -> SearchResult:
        return self._run(self._async.get_torrent(url))

    def sites(self) -> list[SiteInfo]:
        return self._run(self._async.sites())

    def close(self) -> None:
        """Closes the session and the cache store and stops the thread. Safe to call twice."""
        with self._lock:
            if self._async._closed:
                return
            if self._loop is None:  # never used: nothing is open, as sessions and stores connect lazily
                self._async._closed = True
                return
            asyncio.run_coroutine_threadsafe(self._async.close(), self._loop).result()
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join()
            self._loop.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


_shared: Client | None = None
_shared_lock = threading.Lock()


def _shared_client() -> Client:
    """The Client behind the module shortcuts, with default Settings; made on first use, closed at exit."""
    global _shared
    with _shared_lock:
        if _shared is None:
            _shared = Client()
            atexit.register(_shared.close)
        return _shared


def search(query: str, site=None, **options) -> SearchResult:
    """Client.search on a shared default client. Same arguments as AsyncClient.search."""
    return _shared_client().search(query, site, **options)


def trending(site=None, **options) -> SearchResult:
    return _shared_client().trending(site, **options)


def recent(site=None, **options) -> SearchResult:
    return _shared_client().recent(site, **options)


def get_torrent(url: str) -> SearchResult:
    return _shared_client().get_torrent(url)


def sites() -> list[SiteInfo]:
    return _shared_client().sites()
