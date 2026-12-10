"""Runs site scrapers through the response cache, puts their results in one shape and builds the reply.

Every route goes through serve(): one site, a comma-separated list of sites, or all of them.
"""
import asyncio
import json
import logging
import time
from urllib.parse import urlsplit
from fastapi import status
from torrent_api._core.cache import EMPTY_TTL, cache_get, cache_set
from torrent_api._core.runtime import current
from torrent_api.server.errors import error_handler
from torrent_api._core.registry import all_sites, check_if_site_available
from torrent_api._core.normalize import normalize

log = logging.getLogger("torrent_api")
# bump when the shape of a result changes, so stale cached results are not served
_VERSION = "v3"

# method -> (flag that says the site supports it, flag that says it supports a category)
_FEATURES = {
    "search": (None, None),
    "search_by_category": ("search_by_category", None),
    "trending": ("trending_available", "trending_category"),
    "recent": ("recent_available", "recent_category_available"),
}
_LABELS = {"search": "Search", "search_by_category": "Category search", "trending": "Trending", "recent": "Recent"}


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


def respond(site, resp):
    if resp is None:
        return error_handler(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            json_message={
                "error": f"Couldn't get results from {site}: the site is blocked, down, timed out "
                "or has changed its layout. Try again later."
            },
        )
    if not resp["data"] and resp["dropped_without_link"]:
        return error_handler(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            json_message={
                "error": f"{site} listed {resp['dropped_without_link']} results, but none of their "
                "magnet links could be fetched. Try again later."
            },
        )
    if not resp["data"]:
        return error_handler(
            status_code=status.HTTP_404_NOT_FOUND,
            json_message={"error": "Result not found."},
        )
    return resp


def _limit(site, limit):
    most = all_sites[site]["limit"]
    return most if not limit or limit > most else limit


def unsupported(site, method, category):
    """Returns why the site can't serve this request, or None if it can."""
    info = all_sites[site]
    feature, category_flag = _FEATURES[method]
    if feature and not info[feature]:
        return f"{_LABELS[method]} is not available for {site}."
    if category is not None:
        if category_flag and not info[category_flag]:
            return f"{_LABELS[method]} by category is not available for {site}."
        if category not in info["categories"]:
            return f"Category {category!r} is not available for {site}."
    return None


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
        return [], "timed out"
    except Exception:
        log.exception("%s %s failed in a multi-site request", site, method)
        return [], "error"
    if resp is None:
        return [], "blocked or down"
    return resp["data"], "ok" if resp["data"] else "no results"


async def combined(sites, method, args, page=1, limit=0, uploader=None, language=None, skipped=None):
    """Runs one request on several sites at once and merges the results."""
    start_time = time.time()
    statuses = dict(skipped or {})
    results = await asyncio.gather(*(_one(s, method, args, page, _limit(s, limit)) for s in sites))
    rows = []
    for site, (data, state) in zip(sites, results):
        statuses[site] = state
        rows += data
    merged = _merge(rows)
    filtered = _filter({"data": merged, "total": len(merged)}, uploader, language)["data"]
    if not filtered:
        return error_handler(
            status_code=status.HTTP_404_NOT_FOUND,
            json_message={"error": "Result not found.", "sites": statuses},
        )
    return {
        "data": filtered,
        "total": len(filtered),
        "duplicates_merged": len(rows) - len(merged),
        "sites": statuses,
        "time": time.time() - start_time,
    }


async def serve(site_param, method, args, page=1, limit=0, category=None, uploader=None, language=None):
    """Answers a request for one site, or for a comma-separated list of sites."""
    names = list(dict.fromkeys(s.strip().lower() for s in site_param.split(",") if s.strip()))
    for site in names:
        if not check_if_site_available(site):  # raises the 410 for retired sites
            return error_handler(
                status_code=status.HTTP_404_NOT_FOUND,
                json_message={"error": f"Selected site not available: {site}", "supported_sites": list(all_sites)},
            )
    if not names:
        return error_handler(status_code=status.HTTP_404_NOT_FOUND, json_message={"error": "No site given."})
    if len(names) == 1:
        site = names[0]
        problem = unsupported(site, method, category)
        if problem:
            return error_handler(
                status_code=status.HTTP_404_NOT_FOUND,
                json_message={"error": problem, "available_categories": all_sites[site]["categories"]},
            )
        resp = await get_results(site, method, *args, page, _limit(site, limit))
        return respond(site, _filter(resp, uploader, language))
    skipped = {s: "not supported" for s in names if unsupported(s, method, category)}
    sites = [s for s in names if s not in skipped]
    return await combined(sites, method, args, page, limit, uploader, language, skipped)
