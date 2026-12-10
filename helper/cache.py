"""
Response cache and "site is down" memory, shared by all workers.

CACHE_BACKEND picks the store:
  redis  - needs REDIS_URL and the optional redis package (poetry install -E redis)
  sqlite - Python's built-in sqlite3, a file shared by all workers (default without REDIS_URL)
  none   - no caching and no site skipping
CACHE_TTL=0 turns off only the response cache; DOWN_TTL=0 turns off only site skipping.
A site that keeps failing is skipped for DOWN_TTL, then twice that, and so on up to DOWN_TTL_MAX.
"""
import asyncio
import os
import sqlite3
import tempfile
import threading
import time
from contextlib import closing
from urllib.parse import urlsplit

REDIS_URL = os.environ.get("REDIS_URL")
CACHE_BACKEND = (
    os.environ.get("CACHE_BACKEND") or ("redis" if REDIS_URL else "sqlite")
).lower()
CACHE_TTL = int(os.environ.get("CACHE_TTL", 600))  # seconds a scraped result is reused
DOWN_TTL = int(os.environ.get("DOWN_TTL", 300))  # seconds an unreachable site is first skipped
# each failure in a row doubles the skip, up to this many seconds
DOWN_TTL_MAX = int(os.environ.get("DOWN_TTL_MAX", 86400))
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


if CACHE_BACKEND == "redis":
    _store = _RedisStore(REDIS_URL)
elif CACHE_BACKEND == "sqlite":
    _store = _SqliteStore(os.environ.get("CACHE_SQLITE_PATH") or _default_sqlite_path())
elif CACHE_BACKEND == "none":
    _store = None
else:
    raise RuntimeError(f"Unknown CACHE_BACKEND={CACHE_BACKEND!r}: use redis, sqlite or none")


# The store is best-effort: an error counts as a cache miss, never a failed request.
async def cache_get(key):
    if _store is None:
        return None
    try:
        return await _store.get(_PREFIX + key)
    except Exception:
        return None


async def cache_set(key, value, ttl):
    if _store is None or ttl <= 0:
        return
    try:
        await _store.set(_PREFIX + key, value, ttl)
    except Exception:
        pass


async def cache_delete(key):
    if _store is None:
        return
    try:
        await _store.delete(_PREFIX + key)
    except Exception:
        pass


async def is_down(url):
    if DOWN_TTL <= 0:
        return False
    return await cache_get("down:" + urlsplit(url).netloc) is not None


def backoff(fails, retry_after=None):
    """Seconds to skip a site after its fails-th failure in a row, or what the site asked for."""
    if retry_after:
        return min(retry_after, DOWN_TTL_MAX)
    return min(DOWN_TTL * 2 ** (fails - 1), DOWN_TTL_MAX)


async def mark_down(url, retry_after=None):
    """Skips the site for a while; returns how many seconds."""
    if DOWN_TTL <= 0:
        return 0
    host = urlsplit(url).netloc
    # shortcut: get-then-set is not atomic, so two workers failing together count once; harmless here
    fails = int(await cache_get("fails:" + host) or 0) + 1
    await cache_set("fails:" + host, fails, DOWN_TTL_MAX)
    ttl = backoff(fails, retry_after)
    await cache_set("down:" + host, 1, ttl)
    return ttl


async def mark_up(url):
    """A success resets the failure count."""
    key = "fails:" + urlsplit(url).netloc
    if DOWN_TTL > 0 and await cache_get(key) is not None:
        await cache_delete(key)


async def close_cache():
    if _store is not None:
        await _store.close()


if __name__ == "__main__":
    assert backoff(1) == DOWN_TTL and backoff(2) == 2 * DOWN_TTL
    assert backoff(30) == DOWN_TTL_MAX and backoff(3, retry_after=42) == 42
    assert backoff(1, retry_after=10**9) == DOWN_TTL_MAX
    print("ok")
