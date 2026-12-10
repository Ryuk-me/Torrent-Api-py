"""Runs site scrapers through the response cache, puts their results in one shape and returns SearchResult models.

Every request goes through run(): one site, several sites, or all of them; lookup() fetches one torrent page.
"""
import asyncio
import json
import logging
import time
from urllib.parse import urlsplit
from pydantic import ValidationError
from torrent_api._core.cache import EMPTY_TTL, cache_get, cache_set, is_down
from torrent_api._core.runtime import current
from torrent_api._core.registry import all_sites, deprecated_sites, resolve
from torrent_api._core.normalize import normalize
from torrent_api.exceptions import InvalidUrl, SiteRetired, SiteUnavailable, TorrentApiError
from torrent_api.models import SearchResult, SiteInfo, Torrent

log = logging.getLogger("torrent_api")
# bump when the shape of a result changes, so stale cached results are not served
_VERSION = "v3"

async def _scrape(site, method, args):
    """Runs the scraper on the site's main domain, then on each mirror until one answers."""
    info = all_sites[site]
    scraper = info["website"]()
    if method == "get_torrent_by_url":  # the URL already names the domain to use
        parts = urlsplit(args[0])
        bases = [f"{parts.scheme}://{parts.netloc}"]
    else:
        bases = [scraper.BASE_URL, *info.get("mirrors", [])]
    for i, base in enumerate(bases):
        scraper.BASE_URL = base
        result = await getattr(scraper, method)(*args)
        if result is not None:
            return result
        if i + 1 < len(bases):
            log.info("%s: %s failed, trying mirror %s", site, base, bases[i + 1])
    return None


async def get_results(site, method, *args):
    """Runs the site's scraper method, reusing a recent result for the same arguments."""
    key = "cache:" + json.dumps([_VERSION, site, method, *args])
    cache_ttl = current().settings.cache_ttl
    if cache_ttl > 0:
        hit = await cache_get(key)
        if hit is not None:
            return json.loads(hit)
    result = normalize(await _scrape(site, method, args), site)
    if result is None:
        log.warning("%s %s%r returned nothing: blocked, down, timed out or layout changed", site, method, args)
        return None
    # empty results are cached only briefly, as they may be a soft block
    ttl = cache_ttl if result["data"] else min(cache_ttl, EMPTY_TTL)
    await cache_set(key, json.dumps(result), ttl)
    return result


def _filter(resp, uploader, language):
    if resp is None or not (uploader or language):
        return resp
    data = [
        r for r in resp["data"]
        if (not uploader or (r["uploader"] or "").lower() == uploader.lower())
        and (not language or language.lower() in r["languages"])
    ]
    return {**resp, "data": data, "total": len(data)}


def _limit(site, limit):
    most = all_sites[site]["limit"]
    return most if not limit or limit > most else limit


def _merge(rows):
    """Keeps one row per info hash (the best-seeded, listing every site that has it), most seeded first."""
    best = {}
    for row in rows:
        key = row["hash"] or id(row)  # rows without a hash (books) are never merged
        kept = best.get(key)
        if kept is None:
            best[key] = row
            continue
        found_on = kept["found_on"] + [row["site"]]
        if (row["seeders"] or 0) > (kept["seeders"] or 0):
            best[key] = row
        best[key] = {**best[key], "found_on": found_on}
    return sorted(best.values(), key=lambda r: r["seeders"] or 0, reverse=True)


async def _one(site, method, args, page, limit):
    # a slow or dead site is dropped after this many seconds instead of holding up a multi-site response
    timeout = current().settings.site_timeout
    try:
        resp = await asyncio.wait_for(get_results(site, method, *args, page, limit), timeout)
    except asyncio.TimeoutError:
        log.warning("%s %s timed out after %ss in a multi-site request", site, method, timeout)
        return [], "timed out", 0
    except Exception:
        log.exception("%s %s failed in a multi-site request", site, method)
        return [], "error", 0
    if resp is None:
        return [], "blocked or down", 0
    return resp["data"], "ok" if resp["data"] else "no results", resp["dropped_without_link"]


async def combined(sites, method, args, page=1, limit=0, uploader=None, language=None, skipped=None):
    """Runs one request on several sites at once and merges the results."""
    start_time = time.time()
    statuses = dict(skipped or {})
    results = await asyncio.gather(*(_one(s, method, args, page, _limit(s, limit)) for s in sites))
    rows, dropped = [], 0
    for site, (data, state, site_dropped) in zip(sites, results):
        statuses[site] = state
        rows += data
        dropped += site_dropped
    merged = _merge(rows)
    filtered = _filter({"data": merged, "total": len(merged)}, uploader, language)["data"]
    return _model({
        "data": filtered,
        "duplicates_merged": len(rows) - len(merged),
        "dropped_without_link": dropped,
        "sites": statuses,
        "time": time.time() - start_time,
    })


def _model(resp):
    """Builds the SearchResult, dropping (and logging) any row that doesn't fit the Torrent model."""
    rows = []
    for row in resp["data"]:
        try:
            rows.append(Torrent.model_validate(row))
        except ValidationError as e:
            log.warning("dropped a %s row that doesn't fit the model: %s", row.get("site"), e)
    # time: results cached before normalize defaulted it to 0 can hold null
    return SearchResult.model_validate({**resp, "data": rows, "total": len(rows), "time": resp.get("time") or 0})


async def _get_single(site, method, *args):
    """get_results for a one-site request: a scraper crash becomes SiteUnavailable, like a block or a timeout."""
    try:
        return await get_results(site, method, *args)
    except TorrentApiError:
        raise
    except Exception as e:
        log.exception("%s %s failed", site, method)
        raise SiteUnavailable(site) from e


def _single(site, resp, uploader=None, language=None):
    if resp is None:
        raise SiteUnavailable(site)
    if not resp["data"] and resp["dropped_without_link"]:
        raise SiteUnavailable(site, resp["dropped_without_link"])
    result = _model(_filter(resp, uploader, language))
    result.sites = {site: "ok" if result.data else "no results"}
    return result


async def run(site, method, args, *, page=1, limit=None, category=None, uploader=None, language=None):
    """Runs search, search_by_category, trending or recent on one site, several, or all of them (site=None).

    One site raises SiteUnavailable when it fails; several sites report each failure in .sites instead.
    No results is an empty SearchResult, not an error. limit None or 0 means each site's maximum.
    """
    args = tuple(a.lower() if isinstance(a, str) else a for a in args)
    category = category.lower() if category is not None else None
    sites, skipped = resolve(site, method, category)
    if site is not None and len(sites) == 1 and not skipped:
        site = sites[0]
        return _single(site, await _get_single(site, method, *args, page, _limit(site, limit)), uploader, language)
    return await combined(sites, method, args, page, limit, uploader, language, skipped)


def _host(url):
    return urlsplit(url).netloc.lower().removeprefix("www.")


def _lookup_sites():
    return [s for s, info in all_sites.items() if hasattr(info["website"], "get_torrent_by_url")]


async def lookup(url, site=None):
    """Returns the one torrent on a torrent page. The site is worked out from the URL; site, if given, must match."""
    site = site.lower() if site else None
    if site in deprecated_sites:
        raise SiteRetired(site, deprecated_sites[site])
    parts = urlsplit(url)
    # only fetch pages on a supported site's own domain, so the API can't be pointed at arbitrary hosts
    matches = [
        s for s, info in all_sites.items()
        if _host(url) in {_host(b) for b in [info["website"]().BASE_URL, *info.get("mirrors", [])]}
    ]
    if parts.scheme not in ("http", "https") or not matches:
        raise InvalidUrl("URL is not on a supported site.", _lookup_sites())
    found = matches[0]
    if site and site != found:
        raise InvalidUrl(f"URL belongs to {found}, not {site}.")
    if found not in _lookup_sites():
        raise InvalidUrl(f"Lookup by URL is not available for {found}.", _lookup_sites())
    resp = await _get_single(found, "get_torrent_by_url", parts._replace(scheme="https", fragment="").geturl())
    return _single(found, resp)


async def _status(name, info):
    url = info["website"]().BASE_URL
    if info.get("cloudflare") and not current().settings.flaresolverr_url:
        status = "needs FLARESOLVERR_URL"
    elif await is_down(url):
        status = "down"  # failed recently, so requests skip it until down_ttl passes
    else:
        status = "ok"
    return SiteInfo(
        name=name,
        url=url,
        mirrors=info.get("mirrors", []),
        categories=info["categories"],
        limit=info["limit"],
        search_by_category=info["search_by_category"],
        trending=info["trending_available"],
        trending_category=info["trending_category"],
        recent=info["recent_available"],
        recent_category=info["recent_category_available"],
        url_lookup=hasattr(info["website"], "get_torrent_by_url"),
        cloudflare=bool(info.get("cloudflare")),
        status=status,
    )


async def site_list():
    """Every working site with its features and its status: ok, down (failed recently) or needs FLARESOLVERR_URL."""
    return list(await asyncio.gather(*(_status(name, info) for name, info in all_sites.items())))
