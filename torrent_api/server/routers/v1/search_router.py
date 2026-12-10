from typing import Optional
from fastapi import APIRouter
from torrent_api._core.results import serve

router = APIRouter(tags=["Search"])


@router.get("/")
@router.get("")
async def search_for_torrents(
    site: str,
    query: str,
    limit: Optional[int] = 0,
    page: Optional[int] = 1,
    uploader: Optional[str] = None,
    language: Optional[str] = None,
):
    """`site` may be one site or several, comma-separated (e.g. `1337x,nyaasi`)."""
    return await serve(site, "search", (query.lower(),), page, limit, uploader=uploader, language=language)
