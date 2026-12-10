import os
import asyncio
import json
import logging
import random
from contextlib import asynccontextmanager
import aiohttp
from urllib.parse import urlsplit
from selectolax.lexbor import LexborHTMLParser
from .asyncio_fix import decorator_asyncio_fix
from torrent_api._core.headers import HEADER_AIO
from .cache import cache_get, cache_set, is_down, mark_down, mark_up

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
# minimum seconds between two requests to a host, for sites that throttle bursts (per worker);
# filled from each site's "request_interval" in torrent_api/_core/registry.py
REQUEST_INTERVAL = {}
# statuses worth one more try; a Cloudflare 403/503 is handled separately
RETRY_STATUSES = {408, 429, 500, 502, 503, 504}
# a 429 asking us to wait longer than this marks the site down for that long instead
MAX_RETRY_WAIT = 10


class SiteError(Exception):
    """The site answered with an error status even after a retry."""

    def __init__(self, url, status, retry_after=None):
        super().__init__(f"{url} answered {status}")
        self.status, self.retry_after = status, retry_after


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


async def _flaresolverr(session, url, cookies=None):
    payload = {"cmd": "request.get", "url": url, "maxTimeout": FLARESOLVERR_TIMEOUT * 1000}
    if cookies:
        payload["cookies"] = [{"name": k, "value": v} for k, v in cookies.items()]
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


_next_slot = {}


async def _pace(host):
    gap = REQUEST_INTERVAL.get(host)
    if not gap:
        return
    now = asyncio.get_running_loop().time()
    slot = max(now, _next_slot.get(host, 0))
    _next_slot[host] = slot + gap  # no await between read and write, so no lock is needed
    if slot > now:
        await asyncio.sleep(slot - now)


def _retry_after(value):
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return None


async def _get(session, url, headers, encoding):
    """One GET with one retry on a connection error or a 408/429/5xx, waiting longer before it.
    Read timeouts are not retried: a slow site stays slow, and the caller has its own deadline."""
    host = urlsplit(url).netloc
    for attempt in range(2):
        await _pace(host)
        try:
            async with session.get(url, headers=headers, proxy=HTTP_PROXY) as r:
                text = await r.text(encoding=encoding)
                blocked, status = _cloudflare_blocked(r), r.status
                wait = _retry_after(r.headers.get("Retry-After"))
        except aiohttp.ClientConnectorError:
            if attempt:
                raise
            await asyncio.sleep(1 + random.random())
            continue
        if blocked or status not in RETRY_STATUSES:
            return text, blocked
        if attempt or (wait or 0) > MAX_RETRY_WAIT:
            raise SiteError(url, status, wait if status == 429 else None)
        await asyncio.sleep(max(wait or 0, 2 + random.random()))


async def post_json(session, url, data, referer):
    """POSTs a form the way the site's own page does, reusing any clearance cookie for the host."""
    await _pace(urlsplit(url).netloc)
    headers = {
        **_clearance.get(urlsplit(url).netloc, HEADER_AIO),
        "X-Requested-With": "XMLHttpRequest",
        "Referer": referer,
    }
    async with session.post(url, data=data, headers=headers, proxy=HTTP_PROXY) as r:
        return await r.json(content_type=None)


def _with_cookies(headers, cookies):
    if not cookies:
        return headers
    extra = "; ".join(f"{k}={v}" for k, v in cookies.items())
    return {**headers, "Cookie": "; ".join(filter(None, [headers.get("Cookie"), extra]))}


async def fetch_text(session, url, encoding=None, cookies=None):
    """GETs a page; if Cloudflare blocks it, reuses a clearance another worker solved,
    else solves one through FlareSolverr when FLARESOLVERR_URL is set.
    cookies: extra site cookies to send, e.g. a layout preference."""
    host = urlsplit(url).netloc
    tried = _clearance.get(host, HEADER_AIO)
    text, blocked = await _get(session, url, _with_cookies(tried, cookies), encoding)
    if not blocked:
        return text
    async with _solving.setdefault(host, asyncio.Lock()):
        shared = await cache_get("clearance:" + host)
        if shared:
            _clearance[host] = json.loads(shared)
        if _clearance.get(host, tried) != tried:
            text, blocked = await _get(session, url, _with_cookies(_clearance[host], cookies), encoding)
            if not blocked:
                return text
        if FLARESOLVERR_URL:
            solved = await _flaresolverr(session, url, cookies)
            # the browser's copy is its rendered DOM; fetch the raw page now that we hold the clearance
            text, blocked = await _get(session, url, _with_cookies(_clearance[host], cookies), encoding)
            return solved if blocked else text
    log.warning("Cloudflare blocked %s; set FLARESOLVERR_URL to get past it", host)
    return None  # a challenge page has no results; None makes the route answer 503, not "no results"


class Scraper:
    @decorator_asyncio_fix
    async def _get_html(self, session, url, **kwargs):
        if await is_down(url):
            log.info("skipping %s: it failed recently", urlsplit(url).netloc)
            return None
        try:
            html = await fetch_text(session, url, **kwargs)
        except SiteError as e:
            if e.status == 429 and not e.retry_after:
                # throttled without being told for how long: lose this page, keep using the site
                log.warning("%s is rate limiting %s", urlsplit(url).netloc, url)
                return None
            ttl = await mark_down(url, e.retry_after)
            log.warning("%s failed (%s); skipping its site for %ss", url, e, ttl)
            return None
        except Exception as e:
            # unreachable, timed out or erroring: skip this site for a while instead of waiting on it again;
            # the wait doubles with each failure in a row, or follows the site's Retry-After
            ttl = await mark_down(url)
            log.warning("%s failed (%s: %s); skipping its site for %ss", url, type(e).__name__, e, ttl)
            return None
        await mark_up(url)
        return html

    async def get_all_results(self, session, url, **kwargs):
        return await asyncio.gather(asyncio.create_task(self._get_html(session, url, **kwargs)))


async def get_text(url, **kwargs):
    """GETs one page with pacing, retries, down-skipping and Cloudflare handling; None on failure."""
    async with http_session() as session:
        return await Scraper()._get_html(session, url, **kwargs)


async def get_json(url, **kwargs):
    """get_text for a JSON API; None on failure."""
    text = await get_text(url, **kwargs)
    if text and text.lstrip().startswith("<"):
        # FlareSolverr's copy is the browser's rendering of the JSON, wrapped in <pre>
        pre = LexborHTMLParser(text).css_first("pre")
        text = pre.text() if pre else None
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return None


async def post_api(url, payload):
    """POSTs JSON to a site's API with the same pacing and down-skipping as page fetches; None on failure."""
    if await is_down(url):
        log.info("skipping %s: it failed recently", urlsplit(url).netloc)
        return None
    await _pace(urlsplit(url).netloc)
    try:
        async with http_session() as session:
            async with session.post(url, json=payload, headers=HEADER_AIO, proxy=HTTP_PROXY) as r:
                if r.status in RETRY_STATUSES:
                    raise SiteError(url, r.status, _retry_after(r.headers.get("Retry-After")) if r.status == 429 else None)
                r.raise_for_status()
                body = await r.json(content_type=None)
    except Exception as e:
        if isinstance(e, SiteError) and e.status == 429 and not e.retry_after:
            log.warning("%s is rate limiting us", urlsplit(url).netloc)
            return None
        ttl = await mark_down(url, getattr(e, "retry_after", None))
        log.warning("%s failed (%s: %s); skipping its site for %ss", url, type(e).__name__, e, ttl)
        return None
    await mark_up(url)
    return body
