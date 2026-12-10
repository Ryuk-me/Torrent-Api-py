from fastapi import APIRouter, status
from torrent_api._core.registry import deprecated_sites, sites_config
from torrent_api.server.auth import Client
from torrent_api.server.errors import error_handler

router = APIRouter(tags=["Get all sites"])


@router.get("/")
@router.get("")
async def get_all_supported_sites(client: Client):
    sites = await client.sites()
    return error_handler(
        status_code=status.HTTP_200_OK,
        json_message={
            "supported_sites": [s.name for s in sites],
            "deprecated_sites": deprecated_sites,
            "status": {s.name: {"url": s.url, "status": s.status} for s in sites},
        },
    )


@router.get("/config")
async def get_site_config():
    return error_handler(
        status_code=status.HTTP_200_OK,
        json_message=sites_config
    )
