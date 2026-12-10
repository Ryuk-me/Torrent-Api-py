from typing import Optional
from fastapi import APIRouter
from torrent_api.models import SearchResult
from torrent_api.server.auth import Client
from torrent_api.server.errors import reply

router = APIRouter(tags=["Combo Routes"])


@router.get("/search", response_model=SearchResult)
async def get_search_combo(
    client: Client, query: str, limit: Optional[int] = 0, uploader: Optional[str] = None, language: Optional[str] = None
):
    """`limit` applies to each site. Shares cache entries with the single-site routes."""
    return reply(await client.search(query, None, limit=limit, uploader=uploader, language=language), multi=True)


@router.get("/trending", response_model=SearchResult)
async def get_all_trending(
    client: Client, limit: Optional[int] = 0, category: Optional[str] = None,
    uploader: Optional[str] = None, language: Optional[str] = None,
):
    return reply(await client.trending(
        None, category=category, limit=limit, uploader=uploader, language=language,
    ), multi=True)


@router.get("/recent", response_model=SearchResult)
async def get_all_recent(
    client: Client, limit: Optional[int] = 0, category: Optional[str] = None,
    uploader: Optional[str] = None, language: Optional[str] = None,
):
    return reply(await client.recent(
        None, category=category, limit=limit, uploader=uploader, language=language,
    ), multi=True)
