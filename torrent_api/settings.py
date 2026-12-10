import os
from typing import Literal

from pydantic import BaseModel


class Settings(BaseModel, frozen=True):
    """What a client needs to know. Plain Settings() ignores the environment; from_env() reads it."""

    flaresolverr_url: str | None = None
    http_proxy: str | None = None
    clearance_ttl: int = 1800  # seconds a solved Cloudflare clearance is reused
    cache: Literal["memory", "sqlite", "redis"] | None = "memory"
    cache_ttl: int = 600  # seconds a scraped result is reused
    redis_url: str | None = None
    sqlite_path: str | None = None  # None means a file in /dev/shm or the temp folder
    down_ttl: int = 300  # seconds an unreachable site is first skipped
    down_ttl_max: int = 86400  # each failure in a row doubles the skip, up to this
    site_timeout: float = 20  # seconds before a site is dropped from a multi-site request

    @classmethod
    def from_env(cls) -> "Settings":
        """The server's settings: the same environment variables and defaults it has always used."""
        env = os.environ
        redis_url = env.get("REDIS_URL")
        backend = (env.get("CACHE_BACKEND") or ("redis" if redis_url else "sqlite")).lower()
        if backend not in ("redis", "sqlite", "none"):
            raise RuntimeError(f"Unknown CACHE_BACKEND={backend!r}: use redis, sqlite or none")
        return cls(
            flaresolverr_url=env.get("FLARESOLVERR_URL", "").rstrip("/") or None,
            http_proxy=env.get("HTTP_PROXY") or None,
            clearance_ttl=int(env.get("CLEARANCE_TTL", 1800)),
            cache=None if backend == "none" else backend,
            cache_ttl=int(env.get("CACHE_TTL", 600)),
            redis_url=redis_url,
            sqlite_path=env.get("CACHE_SQLITE_PATH") or None,
            down_ttl=int(env.get("DOWN_TTL", 300)),
            down_ttl_max=int(env.get("DOWN_TTL_MAX", 86400)),
        )
