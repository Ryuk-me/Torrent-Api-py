from typing import Optional
from fastapi import APIRouter
from torrent_api._core.results import run
from torrent_api.server.errors import reply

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
    return reply(await run(site, "search", (query,), page=page, limit=limit, uploader=uploader, language=language))
