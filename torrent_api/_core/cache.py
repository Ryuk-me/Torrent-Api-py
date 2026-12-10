"""
Response cache and "site is down" memory; with sqlite or redis, shared by all workers.

Settings.cache picks the store (the server sets it from CACHE_BACKEND):
  memory - a dict in this process (the SDK default)
  redis  - needs redis_url and the optional redis package (poetry install -E redis)
  sqlite - Python's built-in sqlite3, a file shared by all workers (the server default without REDIS_URL)
  None   - no caching and no site skipping
cache_ttl=0 turns off only the response cache; down_ttl=0 turns off only site skipping.
A site that keeps failing is skipped for down_ttl, then twice that, and so on up to down_ttl_max.
"""
import asyncio
import os
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from urllib.parse import urlsplit

from .runtime import current

EMPTY_TTL = 60  # seconds a result with no torrents is reused
_PREFIX = "torrent-api:"


def _default_sqlite_path():
    # /dev/shm is RAM-backed on Linux, so the shared file never touches disk
    folder = "/dev/shm" if os.access("/dev/shm", os.W_OK) else tempfile.gettempdir()
    return os.path.join(folder, "torrent-api-cache.sqlite")


class _RedisStore:
    def __init__(self, url):
        try:
            import redis.asyncio as redis
        except ImportError:
            raise RuntimeError(
                "CACHE_BACKEND=redis needs the redis package: poetry install -E redis"
            ) from None
        if not url:
            raise RuntimeError("CACHE_BACKEND=redis needs REDIS_URL")
        self._redis, self._url = redis, url
        self._client = self._loop = None

    def _conn(self):
        loop = asyncio.get_running_loop()
        # clients are bound to their loop; recreate if the loop changed (e.g. Mangum/Lambda)
        if self._client is None or self._loop is not loop:
            self._client = self._redis.from_url(
                self._url, socket_timeout=0.5, socket_connect_timeout=0.5
            )
            self._loop = loop
        return self._client

    async def get(self, key):
        return await self._conn().get(key)

    async def set(self, key, value, ttl):
        await self._conn().set(key, value, ex=ttl)

    async def delete(self, key):
        await self._conn().delete(key)

    async def close(self):
        if self._client is not None:
            await self._client.aclose()


class _SqliteStore:
    def __init__(self, path):
        self._path = path
        self._local = threading.local()
        # workers start together and race to create the db; switching to WAL fails at once
        # (no busy wait) while another worker holds it, so setup retries for a while
        for attempt in range(100):
            try:
                with closing(sqlite3.connect(path, timeout=15)) as conn:
                    conn.executescript(
                        "PRAGMA journal_mode=WAL;"
                        "CREATE TABLE IF NOT EXISTS kv (key TEXT PRIMARY KEY, value TEXT, expires REAL);"
                        "CREATE INDEX IF NOT EXISTS kv_expires ON kv (expires);"
                    )
                break
            except sqlite3.OperationalError:
                if attempt == 99:
                    raise
                time.sleep(0.1)

    def _conn(self):
        # one connection per thread; asyncio.to_thread may run us on any pool thread
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self._path, timeout=0.5, isolation_level=None)
            self._local.conn = conn
        return conn

    def _get(self, key):
        row = self._conn().execute(
            "SELECT value FROM kv WHERE key = ? AND expires > ?", (key, time.time())
        ).fetchone()
        return row[0] if row else None

    def _set(self, key, value, ttl):
        now = time.time()
        conn = self._conn()
        conn.execute("DELETE FROM kv WHERE expires <= ?", (now,))
        conn.execute(
            "INSERT OR REPLACE INTO kv VALUES (?, ?, ?)", (key, str(value), now + ttl)
        )

    def _delete(self, key):
        self._conn().execute("DELETE FROM kv WHERE key = ?", (key,))

    # sqlite3 blocks, so it runs off the event loop
    async def get(self, key):
        return await asyncio.to_thread(self._get, key)

    async def set(self, key, value, ttl):
        await asyncio.to_thread(self._set, key, value, ttl)

    async def delete(self, key):
        await asyncio.to_thread(self._delete, key)

    async def close(self):
        pass


class _MemoryStore:
    def __init__(self):
        self._data = {}  # key -> (value, expires_at)

    def _purge(self, now):
        for key in [k for k, (_, exp) in self._data.items() if exp <= now]:
            del self._data[key]

    async def get(self, key):
        item = self._data.get(key)
        if item is None:
            return None
        if item[1] <= time.monotonic():
            self._data.pop(key, None)
            return None
        return item[0]

    async def set(self, key, value, ttl):
        now = time.monotonic()
        self._purge(now)  # like the sqlite store, so a long-running process doesn't grow forever
        self._data[key] = (value, now + ttl)

    async def delete(self, key):
        self._data.pop(key, None)

    async def close(self):
        pass


def make_store(settings):
    if settings.cache == "memory":
        return _MemoryStore()
    if settings.cache == "redis":
        return _RedisStore(settings.redis_url)
    if settings.cache == "sqlite":
        return _SqliteStore(settings.sqlite_path or _default_sqlite_path())
    return None


# The store is best-effort: an error counts as a cache miss, never a failed request.
async def cache_get(key):
    store = current().store
    if store is None:
        return None
    try:
        return await store.get(_PREFIX + key)
    except Exception:
        return None


async def cache_set(key, value, ttl):
    store = current().store
    if store is None or ttl <= 0:
        return
    try:
        await store.set(_PREFIX + key, value, ttl)
    except Exception:
        pass


async def cache_delete(key):
    store = current().store
    if store is None:
        return
    try:
        await store.delete(_PREFIX + key)
    except Exception:
        pass


async def is_down(url):
    if current().settings.down_ttl <= 0:
        return False
    return await cache_get("down:" + urlsplit(url).netloc) is not None


def backoff(fails, retry_after=None):
    """Seconds to skip a site after its fails-th failure in a row, or what the site asked for."""
    s = current().settings
    if retry_after:
        return min(retry_after, s.down_ttl_max)
    return min(s.down_ttl * 2 ** (fails - 1), s.down_ttl_max)


async def mark_down(url, retry_after=None):
    """Skips the site for a while; returns how many seconds."""
    if current().settings.down_ttl <= 0:
        return 0
    host = urlsplit(url).netloc
    # shortcut: get-then-set is not atomic, so two workers failing together count once; harmless here
    fails = int(await cache_get("fails:" + host) or 0) + 1
    await cache_set("fails:" + host, fails, current().settings.down_ttl_max)
    ttl = backoff(fails, retry_after)
    await cache_set("down:" + host, 1, ttl)
    return ttl


async def mark_up(url):
    """A success resets the failure count."""
    key = "fails:" + urlsplit(url).netloc
    if current().settings.down_ttl > 0 and await cache_get(key) is not None:
        await cache_delete(key)

