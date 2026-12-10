from typing import Optional
from urllib.parse import urlsplit
from fastapi import APIRouter, status
from torrent_api._core.registry import active_sites, check_if_site_available
from torrent_api.server.errors import error_handler
from torrent_api._core.results import get_results, respond

router = APIRouter(tags=["Torrent By Url"])


def _host(url):
    return urlsplit(url).netloc.lower().removeprefix("www.")


def _supported():
    return [s for s, info in active_sites().items() if hasattr(info["website"], "get_torrent_by_url")]


@router.get("/")
@router.get("")
async def get_torrent_from_url(url: str, site: Optional[str] = None):
    """Returns the magnet and details of one torrent page. The site is worked out from the URL."""
    if site:
        check_if_site_available(site.lower())  # raises the 410 for deprecated sites
    parts = urlsplit(url)
    # only fetch pages on a supported site's own domain, so the API can't be pointed at arbitrary hosts
    matches = [
        s for s, info in active_sites().items()
        if _host(url) in {_host(b) for b in [info["website"]().BASE_URL, *info.get("mirrors", [])]}
    ]
    if parts.scheme not in ("http", "https") or not matches:
        return error_handler(
            status_code=status.HTTP_400_BAD_REQUEST,
            json_message={"error": "URL is not on a supported site.", "supported_sites": _supported()},
        )
    found = matches[0]
    if site and site.lower() != found:
        return error_handler(
            status_code=status.HTTP_400_BAD_REQUEST,
            json_message={"error": f"URL belongs to {found}, not {site.lower()}."},
        )
    if found not in _supported():
        return error_handler(
            status_code=status.HTTP_400_BAD_REQUEST,
            json_message={"error": f"Lookup by URL is not available for {found}.", "supported_sites": _supported()},
        )
    resp = await get_results(found, "get_torrent_by_url", parts._replace(scheme="https", fragment="").geturl())
    return respond(found, resp)
