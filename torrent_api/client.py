"""AsyncClient (awaited, for bots) and Client (blocking, for scripts), plus the module-level shortcuts.

Each client owns a Runtime (settings, cache store, aiohttp session, Cloudflare clearances), made current
for the duration of each call. A closed client raises RuntimeError on its next call; make a new one instead.
"""
import asyncio
import atexit
import concurrent.futures
import os
import threading
import weakref
from collections.abc import Sequence

from torrent_api._core.results import lookup, run, site_list
from torrent_api._core.runtime import Runtime, using
from torrent_api.models import SearchResult, SiteInfo
from torrent_api.settings import Settings


Sites = str | Sequence[str] | None  # one name, "1337x,nyaasi", a list of names, or None for all


class AsyncClient:
    """Async client. Use `async with AsyncClient() as c:` or call `await c.close()` when done."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or Settings()
        self._runtime = Runtime(self._settings)
        self._closed = False

    async def _call(self, fn, *args, **kwargs):
        if self._closed:
            raise RuntimeError("This client is closed; create a new one.")
        with using(self._runtime):
            return await fn(*args, **kwargs)

    async def search(self, query: str, site: Sites = None, *, category: str | None = None, page: int = 1,
                     limit: int | None = None, uploader: str | None = None,
                     language: str | None = None) -> SearchResult:
        """Searches one site, several ("1337x,nyaasi" or a list) or all (None). A category uses category search."""
        # category="" is a category search for an unknown category, as on the HTTP API's /category route
        method, args = ("search_by_category", (query, category)) if category is not None else ("search", (query,))
        return await self._call(run, site, method, args, page=page, limit=limit, category=category,
                                uploader=uploader, language=language)

    async def trending(self, site: Sites = None, *, category: str | None = None, page: int = 1,
                       limit: int | None = None, uploader: str | None = None,
                       language: str | None = None) -> SearchResult:
        category = category or None  # an empty category means none, as on the HTTP API
        return await self._call(run, site, "trending", (category,), page=page, limit=limit, category=category,
                                uploader=uploader, language=language)

    async def recent(self, site: Sites = None, *, category: str | None = None, page: int = 1,
                     limit: int | None = None, uploader: str | None = None,
                     language: str | None = None) -> SearchResult:
        category = category or None  # an empty category means none, as on the HTTP API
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


_clients: "weakref.WeakSet[Client]" = weakref.WeakSet()


class Client:
    """Blocking client. Runs an AsyncClient on a private event loop in a daemon thread, started on first
    call, so it also works where an event loop is already running (Jupyter, async code). Use `with Client()`
    or call close() when done; close() stops the thread. A forked child process gets a fresh, unused client."""

    def __init__(self, settings: Settings | None = None):
        self._async = AsyncClient(settings)
        self._reset()
        _clients.add(self)

    def _reset(self):
        self._loop = self._thread = None
        self._lock = threading.Lock()
        self._closing = False

    def _after_fork(self):
        # the parent's loop thread doesn't exist in the child, and its session and store connections
        # belong to the parent: start over with the same settings (unless it was closed)
        closed = self._async._closed
        self._reset()
        self._async = AsyncClient(self._async._settings)
        self._async._closed = closed

    def _run(self, coro):
        if threading.current_thread() is self._thread:
            coro.close()
            raise RuntimeError("A Client can't be called from its own event loop thread; use AsyncClient there.")
        with self._lock:
            if self._async._closed or self._closing:
                coro.close()
                raise RuntimeError("This client is closed; create a new one.")
            if self._loop is None:
                self._loop = asyncio.new_event_loop()
                self._thread = threading.Thread(target=self._loop.run_forever, name="torrent_api.Client", daemon=True)
                self._thread.start()
            fut = asyncio.run_coroutine_threadsafe(coro, self._loop)
        try:
            return fut.result()
        except concurrent.futures.CancelledError:
            if self._closing or self._async._closed:
                raise RuntimeError("The client was closed during this call.") from None
            raise
        except BaseException:
            fut.cancel()  # Ctrl-C or a timeout in the caller: don't leave the request running
            raise

    def search(self, query: str, site: Sites = None, *, category: str | None = None, page: int = 1,
               limit: int | None = None, uploader: str | None = None,
               language: str | None = None) -> SearchResult:
        """Searches one site, several ("1337x,nyaasi" or a list) or all (None). A category uses category search."""
        return self._run(self._async.search(query, site, category=category, page=page, limit=limit,
                                            uploader=uploader, language=language))

    def trending(self, site: Sites = None, *, category: str | None = None, page: int = 1,
                 limit: int | None = None, uploader: str | None = None,
                 language: str | None = None) -> SearchResult:
        return self._run(self._async.trending(site, category=category, page=page, limit=limit,
                                              uploader=uploader, language=language))

    def recent(self, site: Sites = None, *, category: str | None = None, page: int = 1,
               limit: int | None = None, uploader: str | None = None,
               language: str | None = None) -> SearchResult:
        return self._run(self._async.recent(site, category=category, page=page, limit=limit,
                                            uploader=uploader, language=language))

    def get_torrent(self, url: str) -> SearchResult:
        """The one torrent on a torrent page URL of a supported site."""
        return self._run(self._async.get_torrent(url))

    def sites(self) -> list[SiteInfo]:
        return self._run(self._async.sites())

    async def _shutdown(self):
        # cancel calls still running so their callers get an error instead of waiting forever
        me = asyncio.current_task()
        tasks = [t for t in asyncio.all_tasks() if t is not me]
        for t in tasks:
            t.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await self._async.close()

    def close(self) -> None:
        """Cancels calls in progress, closes the session and the cache store, and stops the thread.
        Safe to call twice."""
        if threading.current_thread() is self._thread:
            raise RuntimeError("A Client can't be closed from its own event loop thread.")
        with self._lock:
            if self._async._closed or self._closing:
                return
            if self._loop is None:  # never used: nothing is open, as sessions and stores connect lazily
                self._async._closed = True
                return
            self._closing = True
            asyncio.run_coroutine_threadsafe(self._shutdown(), self._loop).result()
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join()
            self._loop.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


_shared: Client | None = None
_shared_lock = threading.Lock()


def _after_fork_in_child():
    global _shared_lock
    _shared_lock = threading.Lock()  # another thread may have held it at the fork
    for client in list(_clients):
        client._after_fork()


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_after_fork_in_child)


def _shared_client() -> Client:
    """The Client behind the module shortcuts, with default Settings; made on first use, closed at exit."""
    global _shared
    with _shared_lock:
        if _shared is None:
            _shared = Client()
            atexit.register(_shared.close)
        return _shared


def search(query: str, site: Sites = None, *, category: str | None = None, page: int = 1,
           limit: int | None = None, uploader: str | None = None, language: str | None = None) -> SearchResult:
    """Client.search on a shared client with default Settings."""
    return _shared_client().search(query, site, category=category, page=page, limit=limit,
                                   uploader=uploader, language=language)


def trending(site: Sites = None, *, category: str | None = None, page: int = 1, limit: int | None = None,
             uploader: str | None = None, language: str | None = None) -> SearchResult:
    """Client.trending on a shared client with default Settings."""
    return _shared_client().trending(site, category=category, page=page, limit=limit,
                                     uploader=uploader, language=language)


def recent(site: Sites = None, *, category: str | None = None, page: int = 1, limit: int | None = None,
           uploader: str | None = None, language: str | None = None) -> SearchResult:
    """Client.recent on a shared client with default Settings."""
    return _shared_client().recent(site, category=category, page=page, limit=limit,
                                   uploader=uploader, language=language)


def get_torrent(url: str) -> SearchResult:
    """Client.get_torrent on a shared client with default Settings."""
    return _shared_client().get_torrent(url)


def sites() -> list[SiteInfo]:
    """Client.sites on a shared client with default Settings."""
    return _shared_client().sites()
