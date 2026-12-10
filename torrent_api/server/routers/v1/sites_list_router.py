import asyncio
from fastapi import APIRouter, status
from torrent_api._core.registry import active_sites, deprecated_sites, sites_config
from torrent_api.server.errors import error_handler
from torrent_api._core.cache import is_down
from torrent_api._core.runtime import current

router = APIRouter(tags=["Get all sites"])


async def _status(info):
    url = info["website"]().BASE_URL
    if info.get("cloudflare") and not current().settings.flaresolverr_url:
        state = "needs FLARESOLVERR_URL"
    elif await is_down(url):
        state = "down"  # failed recently, so requests skip it until DOWN_TTL passes
    else:
        state = "ok"
    return {"url": url, "status": state}


@router.get("/")
@router.get("")
async def get_all_supported_sites():
    sites = active_sites()
    statuses = await asyncio.gather(*(_status(info) for info in sites.values()))
    return error_handler(
        status_code=status.HTTP_200_OK,
        json_message={
            "supported_sites": list(sites),
            "deprecated_sites": deprecated_sites,
            "status": dict(zip(sites, statuses)),
        },
    )


@router.get("/config")
async def get_site_config():
    return error_handler(
        status_code=status.HTTP_200_OK,
        json_message=sites_config
    )
