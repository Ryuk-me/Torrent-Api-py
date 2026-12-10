from typing import Optional
from fastapi import APIRouter
from torrent_api._core.results import run
from torrent_api.server.errors import reply

router = APIRouter(tags=["Combo Routes"])


@router.get("/search")
async def get_search_combo(
    query: str, limit: Optional[int] = 0, uploader: Optional[str] = None, language: Optional[str] = None
):
    """`limit` applies to each site. Shares cache entries with the single-site routes."""
    return reply(await run(None, "search", (query,), limit=limit, uploader=uploader, language=language), multi=True)


@router.get("/trending")
async def get_all_trending(
    limit: Optional[int] = 0, category: Optional[str] = None,
    uploader: Optional[str] = None, language: Optional[str] = None,
):
    return reply(await run(
        None, "trending", (category,), limit=limit, category=category, uploader=uploader, language=language,
    ), multi=True)


@router.get("/recent")
async def get_all_recent(
    limit: Optional[int] = 0, category: Optional[str] = None,
    uploader: Optional[str] = None, language: Optional[str] = None,
):
    return reply(await run(
        None, "recent", (category,), limit=limit, category=category, uploader=uploader, language=language,
    ), multi=True)
