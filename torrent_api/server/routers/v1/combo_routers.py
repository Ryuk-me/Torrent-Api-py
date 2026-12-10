from typing import Optional
from fastapi import APIRouter
from torrent_api._core.registry import active_sites
from torrent_api._core.results import combined, unsupported

router = APIRouter(tags=["Combo Routes"])


def _sites(method, category=None):
    return [s for s in active_sites() if not unsupported(s, method, category)]


@router.get("/search")
async def get_search_combo(
    query: str, limit: Optional[int] = 0, uploader: Optional[str] = None, language: Optional[str] = None
):
    """`limit` applies to each site. Shares cache entries with the single-site routes."""
    return await combined(_sites("search"), "search", (query.lower(),), 1, limit, uploader, language)


@router.get("/trending")
async def get_all_trending(
    limit: Optional[int] = 0, category: Optional[str] = None,
    uploader: Optional[str] = None, language: Optional[str] = None,
):
    category = category.lower() if category else None
    return await combined(_sites("trending", category), "trending", (category,), 1, limit, uploader, language)


@router.get("/recent")
async def get_all_recent(
    limit: Optional[int] = 0, category: Optional[str] = None,
    uploader: Optional[str] = None, language: Optional[str] = None,
):
    category = category.lower() if category else None
    return await combined(_sites("recent", category), "recent", (category,), 1, limit, uploader, language)
