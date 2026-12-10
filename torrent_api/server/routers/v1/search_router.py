from typing import Optional
from fastapi import APIRouter
from torrent_api.models import SearchResult
from torrent_api.server.auth import Client
from torrent_api.server.errors import reply, several

router = APIRouter(tags=["Search"])


@router.get("/", response_model=SearchResult)
@router.get("", response_model=SearchResult)
async def search_for_torrents(
    client: Client,
    site: str,
    query: str,
    limit: Optional[int] = 0,
    page: Optional[int] = 1,
    uploader: Optional[str] = None,
    language: Optional[str] = None,
):
    """`site` may be one site or several, comma-separated (e.g. `1337x,nyaasi`)."""
    return reply(
        await client.search(query, site, page=page, limit=limit, uploader=uploader, language=language), several(site)
    )
