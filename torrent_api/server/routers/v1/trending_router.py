from typing import Optional
from fastapi import APIRouter
from torrent_api._core.results import serve

router = APIRouter(tags=["Trending Torrents"])


@router.get("/")
@router.get("")
async def get_trending(
    site: str,
    limit: Optional[int] = 0,
    category: Optional[str] = None,
    page: Optional[int] = 1,
    uploader: Optional[str] = None,
    language: Optional[str] = None,
):
    category = category.lower() if category else None
    return await serve(
        site, "trending", (category,), page, limit,
        category=category, uploader=uploader, language=language,
    )
