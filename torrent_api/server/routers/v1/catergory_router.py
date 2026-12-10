from typing import Optional
from fastapi import APIRouter
from torrent_api.models import SearchResult
from torrent_api.server.auth import Client
from torrent_api.server.errors import reply, several

router = APIRouter(tags=["Category Torrents Route"])


@router.get("/", response_model=SearchResult)
@router.get("", response_model=SearchResult)
async def get_category(
    client: Client,
    site: str,
    query: str,
    category: str,
    limit: Optional[int] = 0,
    page: Optional[int] = 1,
    uploader: Optional[str] = None,
    language: Optional[str] = None,
):
    return reply(await client.search(
        query, site, category=category, page=page, limit=limit, uploader=uploader, language=language,
    ), several(site))
