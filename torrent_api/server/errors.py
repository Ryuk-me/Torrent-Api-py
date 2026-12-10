from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from torrent_api.exceptions import (
    InvalidUrl, SiteRetired, SiteUnavailable, TorrentApiError, UnknownSite, UnsupportedFeature,
)
from torrent_api.models import SearchResult

STATUS = {UnknownSite: 404, SiteRetired: 410, UnsupportedFeature: 404, SiteUnavailable: 503, InvalidUrl: 400}


def error_handler(status_code, json_message):
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(json_message),
    )


async def sdk_error(req: Request, exc: TorrentApiError):
    """Turns an SDK exception into the API's error response for the same case."""
    body = {"error": str(exc)}
    # "No site given." and "URL belongs to x, not y." carry no site list
    if isinstance(exc, UnknownSite) and exc.site or isinstance(exc, InvalidUrl) and exc.supported:
        body["supported_sites"] = exc.supported
    if isinstance(exc, UnsupportedFeature):
        body["available_categories"] = exc.categories
    return error_handler(STATUS[type(exc)], body)


def reply(result: SearchResult, multi: bool | None = None):
    """The result, or a 404 when it's empty; a multi-site 404 also lists each site's status."""
    if result.data:
        return result
    if multi is None:
        multi = len(result.sites) > 1
    return error_handler(404, {"error": "Result not found.", **({"sites": result.sites} if multi else {})})
