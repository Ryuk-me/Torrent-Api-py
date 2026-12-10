from functools import partial

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from torrent_api.exceptions import InvalidUrl, SiteRetired, SiteUnavailable, UnknownSite, UnsupportedFeature
from torrent_api.models import SearchResult

STATUS = {UnknownSite: 404, SiteRetired: 410, UnsupportedFeature: 404, SiteUnavailable: 503, InvalidUrl: 400}


def error_handler(status_code, json_message):
    return JSONResponse(
        status_code=status_code,
        content=jsonable_encoder(json_message),
    )


async def sdk_error(status_code: int, req: Request, exc: Exception):
    """Turns an SDK exception into the API's error response for the same case."""
    body = {"error": str(exc)}
    # "No site given." and "URL belongs to x, not y." carry no site list
    if isinstance(exc, UnknownSite) and exc.site or isinstance(exc, InvalidUrl) and exc.supported:
        body["supported_sites"] = exc.supported
    if isinstance(exc, UnsupportedFeature):
        body["available_categories"] = exc.categories
    return error_handler(status_code, body)


def add_error_handlers(app):
    # Starlette picks a handler by walking the exception's class hierarchy, so subclasses are covered too
    for exc_class, status_code in STATUS.items():
        app.add_exception_handler(exc_class, partial(sdk_error, status_code))


def several(site: str) -> bool:
    """Whether a `site` parameter names more than one site, e.g. "1337x,nyaasi" (as the service splits it)."""
    return len({n.strip().lower() for n in site.split(",") if n.strip()}) > 1


def reply(result: SearchResult, multi: bool):
    """The result, or a 404 when it's empty; a multi-site 404 also lists each site's status."""
    if result.data:
        return result
    return error_handler(404, {"error": "Result not found.", **({"sites": result.sites} if multi else {})})
