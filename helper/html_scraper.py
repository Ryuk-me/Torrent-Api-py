import os
import asyncio
import json
import logging
from contextlib import asynccontextmanager
import aiohttp
from urllib.parse import urlsplit
from .asyncioPoliciesFix import decorator_asyncio_fix
from constants.headers import HEADER_AIO
from .cache import DOWN_TTL, cache_get, cache_set, is_down, mark_down

log = logging.getLogger("torrent_api")

HTTP_PROXY = os.environ.get("HTTP_PROXY", None)
# optional self-hosted FlareSolverr (or Byparr, same API) used only when a site answers with a Cloudflare block
FLARESOLVERR_URL = os.environ.get("FLARESOLVERR_URL", "").rstrip("/")
FLARESOLVERR_TIMEOUT = 60
# a solved clearance is shared with the other workers through the cache for this long
CLEARANCE_TTL = int(os.environ.get("CLEARANCE_TTL", 1800))

# sock_* bounds each network step without counting time spent queued for a pooled connection
TIMEOUT = aiohttp.ClientTimeout(total=None, sock_connect=5, sock_read=10)
# caps parallel requests to one site so detail-page fan-out doesn't trip rate limits
LIMIT_PER_HOST = 10

_session = None
_session_loop = None


@asynccontextmanager
async def http_session():
    """Yields the process-wide session, reusing pooled connections and DNS across requests."""
    global _session, _session_loop
    loop = asyncio.get_running_loop()
    # sessions are bound to their loop; recreate if the loop changed (e.g. Mangum/Lambda)
    if _session is None or _session.closed or _session_loop is not loop:
        _session = aiohttp.ClientSession(
            timeout=TIMEOUT,
            connector=aiohttp.TCPConnector(limit_per_host=LIMIT_PER_HOST),
        )
        _session_loop = loop
    yield _session


async def close_http_session():
    if _session is not None and not _session.closed:
        await _session.close()


def _cloudflare_blocked(r):
    return r.status in (403, 503) and (
        "cf-mitigated" in r.headers or r.headers.get("server", "").lower() == "cloudflare"
    )


# per-host headers carrying a solved Cloudflare clearance cookie, reused for direct requests;
# also kept in the cache so one solve serves every worker
_clearance = {}
_solving = {}  # one FlareSolverr solve per host at a time; the other requests wait and reuse it


async def _flaresolverr(session, url):
    payload = {"cmd": "request.get", "url": url, "maxTimeout": FLARESOLVERR_TIMEOUT * 1000}
    async with session.post(
        FLARESOLVERR_URL + "/v1",
        json=payload,
        timeout=aiohttp.ClientTimeout(total=FLARESOLVERR_TIMEOUT + 10),
    ) as r:
        body = await r.json()
    if body.get("status") != "ok":
        raise RuntimeError(f"FlareSolverr failed for {url}: {body.get('message')}")
    solution = body["solution"]
    cookies = "; ".join(f"{c['name']}={c['value']}" for c in solution.get("cookies", []))
    host = urlsplit(url).netloc
    # the clearance cookie only works with the browser's User-Agent
    _clearance[host] = {
        **HEADER_AIO,
        "User-Agent": solution["userAgent"],
        "Cookie": "; ".join(filter(None, [HEADER_AIO.get("Cookie"), cookies])),
    }
    await cache_set("clearance:" + host, json.dumps(_clearance[host]), CLEARANCE_TTL)
    log.info("solved Cloudflare for %s with FlareSolverr", host)
    return solution["response"]


async def _get(session, url, headers, encoding):
    async with session.get(url, headers=headers, proxy=HTTP_PROXY) as r:
        return await r.text(encoding=encoding), _cloudflare_blocked(r)


async def post_json(session, url, data, referer):
    """POSTs a form the way the site's own page does, reusing any clearance cookie for the host."""
    headers = {
        **_clearance.get(urlsplit(url).netloc, HEADER_AIO),
        "X-Requested-With": "XMLHttpRequest",
        "Referer": referer,
    }
    async with session.post(url, data=data, headers=headers, proxy=HTTP_PROXY) as r:
        return await r.json(content_type=None)


async def fetch_text(session, url, encoding=None):
    """GETs a page; if Cloudflare blocks it, reuses a clearance another worker solved,
    else solves one through FlareSolverr when FLARESOLVERR_URL is set."""
    host = urlsplit(url).netloc
    tried = _clearance.get(host, HEADER_AIO)
    text, blocked = await _get(session, url, tried, encoding)
    if not blocked:
        return text
    async with _solving.setdefault(host, asyncio.Lock()):
        shared = await cache_get("clearance:" + host)
        if shared:
            _clearance[host] = json.loads(shared)
        if _clearance.get(host, tried) != tried:
            text, blocked = await _get(session, url, _clearance[host], encoding)
            if not blocked:
                return text
        if FLARESOLVERR_URL:
            return await _flaresolverr(session, url)
    log.warning("Cloudflare blocked %s; set FLARESOLVERR_URL to get past it", host)
    return None  # a challenge page has no results; None makes the route answer 503, not "no results"


class Scraper:
    @decorator_asyncio_fix
    async def _get_html(self, session, url):
        if await is_down(url):
            log.info("skipping %s: it failed recently", urlsplit(url).netloc)
            return None
        try:
            return await fetch_text(session, url)
        except Exception as e:
            # unreachable or timed out: skip this site for a while instead of waiting on it again
            log.warning("%s failed (%s: %s); skipping its site for %ss", url, type(e).__name__, e, DOWN_TTL)
            await mark_down(url)
            return None

    async def get_all_results(self, session, url):
        return await asyncio.gather(asyncio.create_task(self._get_html(session, url)))
