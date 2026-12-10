from typing import Optional
from fastapi import APIRouter
from torrent_api._core.results import run
from torrent_api.server.errors import reply

router = APIRouter(tags=["Category Torrents Route"])


@router.get("/")
@router.get("")
async def get_category(
    site: str,
    query: str,
    category: str,
    limit: Optional[int] = 0,
    page: Optional[int] = 1,
    uploader: Optional[str] = None,
    language: Optional[str] = None,
):
    return reply(await run(
        site, "search_by_category", (query, category), page=page, limit=limit,
        category=category, uploader=uploader, language=language,
    ))
