"""Result models. Fields follow torrent_api._core.normalize.FIELDS; types are lenient because scraped data is messy."""
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, field_validator


class Torrent(BaseModel):
    # a site API returning 5 where text is expected mustn't reject the row (and with it the page)
    model_config = ConfigDict(extra="ignore", coerce_numbers_to_str=True)

    name: str | None = None
    site: str | None = None
    url: str | None = None
    magnet: str | None = None
    torrent: str | None = None
    hash: str | None = None
    size: str | None = None
    size_bytes: int | None = None
    seeders: int | None = None
    leechers: int | None = None
    downloads: int | None = None
    date: str | None = None
    published: datetime | None = None
    category: str | None = None
    uploader: str | None = None
    imdb: str | None = None
    languages: list[str] = []
    files: list[str] | None = None
    poster: str | None = None
    screenshot: list[str] | None = None
    found_on: list[str] = []
    extra: dict[str, Any] = {}

    @field_validator("published")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        """Always UTC so it serializes with Z; a naive time is taken as UTC."""
        if v is None:
            return v
        return v.replace(tzinfo=timezone.utc) if v.tzinfo is None else v.astimezone(timezone.utc)


class SearchResult(BaseModel):
    data: list[Torrent] = []
    total: int = 0
    current_page: int | None = None
    total_pages: int | None = None
    dropped_without_link: int = 0
    duplicates_merged: int = 0
    sites: dict[str, str] = {}
    time: float = 0


class SiteInfo(BaseModel):
    name: str
    url: str
    mirrors: list[str]
    categories: list[str]
    limit: int
    search_by_category: bool
    trending: bool
    trending_category: bool
    recent: bool
    recent_category: bool
    url_lookup: bool
    cloudflare: bool
    status: Literal["ok", "down", "needs FLARESOLVERR_URL"]
