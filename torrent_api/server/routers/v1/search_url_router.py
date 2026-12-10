from typing import Optional
from fastapi import APIRouter
from torrent_api._core.results import lookup
from torrent_api.models import SearchResult
from torrent_api.server.auth import Client
from torrent_api.server.errors import reply

router = APIRouter(tags=["Torrent By Url"])


@router.get("/", response_model=SearchResult)
@router.get("", response_model=SearchResult)
async def get_torrent_from_url(client: Client, url: str, site: Optional[str] = None):
    """Returns the magnet and details of one torrent page. The site is worked out from the URL."""
    # lookup through the client's runtime: the public get_torrent(url) has no `site` check
    return reply(await client._call(lookup, url, site), multi=False)
