<h2 align='center'>Torrents Api ✨</h2>
<p align="center">
<a href="https://github.com/Ryuk-me"><img title="Author" src="https://img.shields.io/badge/Author-Ryuk--me-red.svg?style=for-the-badge&logo=github"></a>
</p>

<p align="center">
<a href="https://github.com/Ryuk-me"><img title="Followers" src="https://img.shields.io/github/followers/Ryuk-me?color=teal&style=flat-square"></a>
<a href="https://github.com/Ryuk-me/Torrent-Api-py/stargazers/"><img title="Stars" src="https://img.shields.io/github/stars/ryuk-me/Torrent-Api-py?color=brown&style=flat-square"></a>
<a href="https://github.com/Ryuk-me/Torrent-Api-py/network/members"><img title="Forks" src="https://img.shields.io/github/forks/ryuk-me/Torrent-Api-py?color=lightgrey&style=flat-square"></a>
<a href="https://github.com/Ryuk-me/Torrent-Api-py/issues"><img title="issues" src="https://img.shields.io/github/issues/Ryuk-me/Torrent-Api-py?style=flat-square"></a>
</p>

<p align="center">
An unofficial API and Python library that searches 22 torrent and book sites and returns every result in the same shape, with a magnet or download link.
</p>

Use it from Python (`pip install torrent-api-py`, see [Python SDK](#python-sdk)) or run it as an HTTP API (see [Running the HTTP API](#running-the-http-api)). Both run the same scrapers and return the same fields.

- **The same keys for every site.** Seeders are numbers, sizes come in bytes, dates are ISO 8601, and every row has the info hash, IMDb id and languages. Each site's extra details are under `extra`.
- **Every result has a link.** Rows whose magnet couldn't be fetched are dropped, and the response says how many.
- **Several sites at once.** Use `site=1337x,nyaasi` or the `/all` routes. Duplicates are merged by info hash, results are sorted by seeders, and each site's outcome is reported.
- **Filters.** Narrow any result list by `uploader` or `language`, or search by IMDb id (`query=tt0848228`).
- **Fast.** Requests run in parallel on shared connections, responses are cached, and a site that just failed is skipped for a while instead of waited on.
- **Polite and resilient.** Requests to each site are spaced out, a server error is retried once, a failing site is skipped for longer each time it fails, and sites with mirror domains fall back to them automatically (see [Reliability](#reliability)).
- **Cloudflare-protected sites** work through an optional self-hosted [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr).

---

## Supported sites

| Site | `site=` | URL | Search | Category search | Trending | Recent | IMDb id search | Max `limit` |
|---|---|---|:-:|:-:|:-:|:-:|:-:|:-:|
| 1337x ¹ | `1337x` | https://1337x.to | ✅ | ✅ | ✅ + category | ✅ + category | | 100 |
| TheRARBG | `therarbg` | https://therarbg.to | ✅ | ✅ | ✅ + category | ✅ + category | ✅ | 100 |
| The Pirate Bay | `piratebay` | https://thepiratebay.org | ✅ | | ✅ | ✅ + category | ✅ | 50 |
| YTS | `yts` | https://yts.pw | ✅ | | ✅ | ✅ | ✅ | 20 |
| EXT ¹ | `ext` | https://ext.to | ✅ | | ✅ + category | ✅ + category | | 50 |
| Nyaa | `nyaasi` | https://nyaa.si | ✅ | | | ✅ | | 50 |
| Torlock | `torlock` | https://www.torlock.com | ✅ | | | ✅ + category | | 50 |
| TorrentFunk | `torrentfunk` | https://www.torrentfunk.com | ✅ | | | ✅ + category | | 50 |
| YourBittorrent | `ybt` | https://yourbittorrent.com | ✅ | | | ✅ + category | | 20 |
| Bitsearch | `bitsearch` | https://bitsearch.to | ✅ | | ✅ | | | 50 |
| KickAss | `kickass` | https://kickasstorrents.to | ✅ | | ✅ + category | ✅ + category | | 50 |
| LimeTorrents | `limetorrent` | https://www.limetorrents.fun | ✅ | | ✅ | ✅ + category | | 50 |
| Libgen ² | `libgen` | https://libgen.la | ✅ | | | | | 25 |
| TorrentGalaxy ³ | `tgx` | https://torrentgalaxy.one | ✅ | ✅ | ✅ + category | ✅ + category | ✅ | 100 |
| Knaben ⁴ | `knaben` | https://knaben.org | ✅ | ✅ | | ✅ + category | | 100 |
| Torrents-CSV | `torrentscsv` | https://torrents-csv.com | ✅ | | | | | 100 |
| EZTV ⁵ | `eztv` | https://eztvx.to | ✅ | | | ✅ | ✅ | 100 |
| Uindex ¹ | `uindex` | https://uindex.org | ✅ | ✅ | | ✅ + category | | 100 |
| SubsPlease ⁶ | `subsplease` | https://subsplease.org | ✅ | | | ✅ | | 50 |
| Anime Tosho ¹ | `animetosho` | https://animetosho.net | ✅ | | | ✅ | | 75 |
| Tokyo Toshokan | `tokyotosho` | https://www.tokyo-tosho.net | ✅ | | | ✅ | | 75 |
| DMHY (動漫花園) | `dmhy` | https://share.dmhy.org | ✅ | | | ✅ | | 80 |

¹ Behind Cloudflare, so it needs `FLARESOLVERR_URL` (see [Cloudflare-protected sites](#cloudflare-protected-sites)).<br>
² Books, not torrents. Each row's links are under `extra`: `download`, `annas_archive` and `mirrors`.<br>
³ A clone of the old TorrentGalaxy running TheRARBG's software, so it shares much of TheRARBG's catalogue.<br>
⁴ Indexes many public trackers. Each row's source tracker is under `extra.tracker`.<br>
⁵ TV only. Recent and IMDb id search (`query=tt0386676`) use EZTV's API; a text search goes through its Cloudflare-protected search page, so it needs `FLARESOLVERR_URL`.<br>
⁶ Anime episodes, one row per resolution. SubsPlease doesn't publish seeder counts, so `seeders` is `null`.

Each site's categories are listed at [`/api/v1/sites/config`](#site-status-and-config). Category names are the same everywhere: `movies`, `tv`, `music`, `games`, `apps`, `books`, `anime`, `documentaries`, `xxx` and `other`, where the site has them.

**Retired sites.** `zooqle`, `magnetdl`, `glodls` and `torrentproject` no longer work. Requests for them get `410 Gone` with the reason.

---

## Python SDK

### Install

```sh
pip install torrent-api-py               # the SDK: aiohttp, selectolax and pydantic
pip install "torrent-api-py[server]"     # adds FastAPI, uvicorn, gunicorn, uvicorn-worker and Mangum to run the HTTP API
pip install "torrent-api-py[redis]"      # adds the Redis client, for cache="redis"
```

Needs Python 3.12 or newer. The package is typed (`py.typed`).

### Quick start

The module-level functions `search`, `trending`, `recent`, `get_torrent` and `sites` block until the result is ready. They share one client with default settings, made on first use and closed when the process exits.

```python
import torrent_api

result = torrent_api.search("ubuntu", site="knaben", limit=5)
for t in result.data:
    print(t.name, t.seeders, t.size, t.magnet[:50])
```

`Client` does the same with your own [settings](#settings). Close it when you're done, or use `with`:

```python
from torrent_api import Client

with Client() as client:
    result = client.search("big buck bunny", site="nyaasi,therarbg", limit=5)
    print(result.total, result.duplicates_merged, result.sites)
    for t in client.recent("yts", limit=3).data:
        print(t.name, t.published, t.extra.get("quality"))
```

For bots and other asyncio code, `AsyncClient` has the same methods, awaited:

```python
import asyncio
from torrent_api import AsyncClient

async def main():
    async with AsyncClient() as client:
        result = await client.search("one piece", site=["nyaasi", "knaben"], limit=5)
        for t in result.data:
            print(t.seeders, t.name, t.found_on)
        print(result.sites)

asyncio.run(main())
```

Without `async with`, call `await client.close()` when you're done.

The methods, on both clients and as module functions:

```python
search(query, site=None, *, category=None, page=1, limit=None, uploader=None, language=None)
trending(site=None, *, category=None, page=1, limit=None, uploader=None, language=None)
recent(site=None, *, category=None, page=1, limit=None, uploader=None, language=None)
get_torrent(url)    # one torrent page on 1337x, KickAss, LimeTorrents or EXT, like /search_url
sites()             # list[SiteInfo], like /api/v1/sites
```

`search` with a `category` runs the site's category search. `limit=None` means the site's maximum. `uploader` and `language` filter the rows as on the [HTTP API](#search).

### The `site` argument

- one name: `site="yts"`;
- several names, as a comma-separated string or a list: `site="nyaasi,therarbg"` or `site=["nyaasi", "therarbg"]`;
- `None` (the default): every site that supports the request, like the `/all` routes.

Names are trimmed, lowercased and deduplicated. Several sites run in parallel and are merged as described in [Several sites at once](#several-sites-at-once).

### Results

Every method except `sites()` returns a `SearchResult`:

| Field | Type | Notes |
|---|---|---|
| `data` | `list[Torrent]` | The rows |
| `total` | `int` | Number of rows |
| `current_page`, `total_pages` | `int \| None` | `None` when the site doesn't say, and for several sites |
| `dropped_without_link` | `int` | Rows the site listed but whose magnet couldn't be fetched, summed over sites |
| `duplicates_merged` | `int` | Rows merged by info hash; 0 for one site |
| `sites` | `dict[str, str]` | Each site's outcome: `ok`, `no results`, `blocked or down`, `timed out`, `error` or `not supported` |
| `time` | `float` | Seconds taken |

A `Torrent` has the fields listed in [Responses](#responses), with the same names and in the same order. Text fields are `str | None`; `size_bytes`, `seeders`, `leechers` and `downloads` are `int | None`; `published` is a UTC `datetime | None`; `languages` and `found_on` are lists; `extra` is a dict.

`sites()` returns a `SiteInfo` per site: `name`, `url`, `mirrors`, `categories`, `limit`, the feature flags `search_by_category`, `trending`, `trending_category`, `recent`, `recent_category` and `url_lookup`, `cloudflare`, and `status` (see [Site status and config](#site-status-and-config)).

These are Pydantic models. Use `model_dump()` for dicts and `model_dump_json()` for JSON, which writes `published` as ISO 8601 ending in `Z`:

```python
import torrent_api

t = torrent_api.search("ubuntu", site="therarbg", limit=1).data[0]
print(t.model_dump(mode="json", include={"name", "hash", "size_bytes", "published", "found_on"}))
# {'name': 'ubuntu-24.04.1-desktop-amd64.iso', 'hash': '4A3F5E08BCEF825718EDA30637230585E3330599', 'size_bytes': 6206227742, 'published': '2026-04-23T12:56:50Z', 'found_on': ['therarbg']}
```

### Exceptions

Every exception subclasses `TorrentApiError`. Each message is the HTTP API's error message for the same case.

| Exception | Raised when | HTTP API status |
|---|---|---|
| `UnknownSite` (also a `ValueError`) | A site name isn't supported, or no site was given (`""`, `[]`). `.supported` lists the names | 404 |
| `SiteRetired` | The site is retired. `.reason` says why | 410 |
| `UnsupportedFeature` (also a `ValueError`) | The one site asked for lacks the feature or category. `.categories` lists its categories | 404 |
| `SiteUnavailable` | The one site asked for was blocked, down, timed out or crashed, or listed results but none of their magnets could be fetched | 503 |
| `InvalidUrl` (also a `ValueError`) | `get_torrent` got a URL that isn't on a supported site or its mirrors | 400 |

- **No results is not an error.** You get a `SearchResult` with empty `data` (the HTTP API answers 404 instead).
- **Several sites never raise for one failing site.** Check `.sites` for each site's outcome. They still raise for argument errors, such as an unknown or retired site name. A site in the list that lacks the feature shows as `not supported`.

```python
import torrent_api
from torrent_api import TorrentApiError

for call in (
    lambda: torrent_api.search("ubuntu", site="nosuchsite"),
    lambda: torrent_api.search("ubuntu", site="zooqle"),
    lambda: torrent_api.trending("nyaasi"),
    lambda: torrent_api.get_torrent("https://example.com/torrent/1"),
):
    try:
        call()
    except TorrentApiError as e:
        print(type(e).__name__, "-", e)

result = torrent_api.search("zzqxjv no such thing", site="yts")
print(result.total, result.sites)
```

```
UnknownSite - Selected site not available: nosuchsite
SiteRetired - zooqle is deprecated: site is down (Cloudflare 522: origin unreachable)
UnsupportedFeature - Trending is not available for nyaasi.
InvalidUrl - URL is not on a supported site.
0 {'yts': 'no results'}
```

### Settings

Pass a `Settings` to `Client` or `AsyncClient`. Plain `Settings()` ignores environment variables; `Settings.from_env()` reads the same variables, with the same defaults, as the server (see [Configuration](#configuration)).

| Field | Default | Environment variable read by `from_env()` |
|---|---|---|
| `flaresolverr_url` | `None` | `FLARESOLVERR_URL`. Needed for sites marked ¹ |
| `http_proxy` | `None` | `HTTP_PROXY` |
| `clearance_ttl` | `1800` | `CLEARANCE_TTL`. Seconds a solved Cloudflare clearance is reused |
| `cache` | `"memory"` | `CACHE_BACKEND` (`redis` if `REDIS_URL` is set, else `sqlite`; `none` gives `None`). `"memory"`, `"sqlite"`, `"redis"` or `None` |
| `cache_ttl` | `600` | `CACHE_TTL`. Seconds a result is reused; `0` turns off result caching |
| `redis_url` | `None` | `REDIS_URL`. Needed for `cache="redis"`, which also needs the `redis` extra |
| `sqlite_path` | `None` (a file in `/dev/shm` or the temp folder) | `CACHE_SQLITE_PATH` |
| `down_ttl` | `300` | `DOWN_TTL`. Seconds a site that just failed is skipped; doubles with each failure in a row |
| `down_ttl_max` | `86400` | `DOWN_TTL_MAX` |
| `site_timeout` | `20` | none. Seconds before a site is dropped from a multi-site request |

```python
from torrent_api import Client, Settings

client = Client(Settings(flaresolverr_url="http://localhost:8191", cache="sqlite", cache_ttl=300))
```

The default `cache="memory"` keeps everything in the process and writes no files. The store holds more than results: it also remembers which sites failed recently (so they're skipped instead of waited on) and solved Cloudflare clearances. `cache=None` turns all of that off.

### Several workers or processes

Server workers and SDK processes don't share memory. Shared state goes through the cache store; the rest is per process (and, in the SDK, per client).

| State | Server with several gunicorn workers (`Settings.from_env()`) | SDK in several processes (default `Settings()`) |
|---|---|---|
| Result cache | Shared: the SQLite file (one machine) or Redis (several machines) | Per process; shared with `cache="sqlite"` or `cache="redis"` |
| "Site failed recently" and its backoff | Shared through the store | Per process; shared with SQLite or Redis |
| Solved Cloudflare clearances | Shared: one worker solves, the others reuse it | Per process, so each solves once; shared with SQLite or Redis |
| Spacing between requests to a site | Per worker: N workers can reach N times the configured rate | Per process |
| aiohttp connections | Per worker | Per client |

Two workers failing on the same site at the same moment count one failure, so the backoff grows a step slower. If a site rate-limits a multi-worker deployment, raise its `request_interval` (see [Reliability](#reliability)).

### Notes

- `Client` runs its requests on its own event loop in a background thread, so it works in Jupyter, inside a running event loop and in forked child processes. In async code, prefer `AsyncClient`: a `Client` call blocks the caller's loop until it returns.
- A closed client raises `RuntimeError`. Make a new one.
- A single-site request has no overall timeout. `site_timeout` applies only to multi-site requests; to bound one site, wrap an `AsyncClient` call in `asyncio.wait_for`.
- The library logs to the `torrent_api` logger and never configures logging itself.

---

## Running the HTTP API

### Docker (recommended)

```sh
git clone https://github.com/Ryuk-me/Torrent-Api-py
cd Torrent-Api-py
docker compose up
```

This starts the API on http://localhost:8009 with Redis (cache) and FlareSolverr (Cloudflare). Interactive docs are at http://localhost:8009/docs.

It runs anywhere Docker does, including a Synology NAS (Container Manager → Project → point it at this folder).

### From PyPI

```sh
pip install "torrent-api-py[server]"     # or "torrent-api-py[server,redis]" for a Redis cache
torrent-api serve --host 0.0.0.0 --port 8009 --workers 1
```

`--host`, `--port` and `--workers` default to `0.0.0.0`, `8009` and `1`. Without the `server` extra, `torrent-api serve` prints the install command and exits.

### From source

Needs Python 3.12+ and [Poetry](https://python-poetry.org/docs/#installation) 2.

```sh
git clone https://github.com/Ryuk-me/Torrent-Api-py
cd Torrent-Api-py
poetry install -E server -E redis
poetry run torrent-api serve     # http://localhost:8009
```

`poetry run python main.py` still works too.

### In production

Run it under gunicorn. It reads the worker count from `WEB_CONCURRENCY` when `-w` isn't given:

```sh
gunicorn -w 4 -k uvicorn_worker.UvicornWorker -b 0.0.0.0:8009 torrent_api.server.app:app
```

The app is `torrent_api.server.app:app`. The old `main:app` still works from a checkout, through `main.py`. The old worker class `uvicorn.workers.UvicornWorker` also still works, but uvicorn has deprecated it.

The server builds its client in the app's lifespan. With the lifespan turned off (`uvicorn --lifespan off`), `/health` still answers but every search returns `500`.

---

## Configuration

The server is configured with environment variables. All of them are optional. The SDK ignores them unless you pass `Settings.from_env()` (see [Settings](#settings)).

| Variable | Default | What it does |
|---|---|---|
| `PYTORRENT_API_KEY` | unset | When set, every `/api/v1/*` request must send it in the `x-api-key` header, or gets `403` |
| `FLARESOLVERR_URL` | unset | e.g. `http://localhost:8191`. Needed for sites marked ¹ |
| `CLEARANCE_TTL` | `1800` | Seconds a solved Cloudflare clearance is shared between workers |
| `HTTP_PROXY` | unset | e.g. `http://proxy-host:port`. Sends all scraping through a proxy (a Tor proxy such as `dperson/torproxy` works) |
| `CACHE_BACKEND` | `redis` if `REDIS_URL` is set, else `sqlite` | `redis`, `sqlite` (built into Python, nothing to install) or `none` |
| `REDIS_URL` | unset | e.g. `redis://localhost:6379/0`. Needs the `redis` extra (the Docker image includes it) |
| `CACHE_SQLITE_PATH` | `/dev/shm/torrent-api-cache.sqlite` (RAM on Linux), else the temp folder | Where the SQLite cache file lives |
| `CACHE_TTL` | `600` | Seconds a result is reused. `0` turns off result caching |
| `DOWN_TTL` | `300` | Seconds a site that just failed is skipped. It doubles with each failure in a row. `0` turns this off |
| `DOWN_TTL_MAX` | `86400` | The longest a failing site is skipped (1 day) |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `WEB_CONCURRENCY` | `4` in Docker | Number of gunicorn workers |

### Caching

Results are cached for `CACHE_TTL` seconds, keyed by site and request. Every worker shares the cache, so it doesn't matter which worker gets the request. Results with no rows are kept for only a minute, because an empty page can mean the site briefly blocked us. Failed requests are never cached.

The SQLite backend needs no setup and is shared by all workers on one machine. Use Redis when several machines need to share one cache.

### Reliability

- **Spacing.** Sites that throttle bursts get a minimum gap between requests (`request_interval` in [`torrent_api/_core/registry.py`](torrent_api/_core/registry.py), e.g. 0.1 s for 1337x and 0.5 s for Nyaa). The gap is kept per worker.
- **Retries.** A connection error, timeout status (`408`), `429` or `5xx` is retried once after a 2 to 3 second wait, or after the site's `Retry-After` if that's 10 seconds or less.
- **Backing off.** A site that still fails is skipped for `DOWN_TTL` seconds (5 minutes), then 10, 20, 40 minutes and so on up to `DOWN_TTL_MAX` (1 day) while it keeps failing. A `Retry-After` from the site sets the wait instead. One success resets it. A `429` without `Retry-After` only loses that one page.
- **Mirrors.** Sites with mirror domains (1337x, Nyaa, YTS, YourBittorrent, TorrentGalaxy, EZTV, Tokyo Toshokan) try them in order when the main domain fails. The list is in each site's `mirrors`, shown at [`/api/v1/sites/config`](#site-status-and-config), and `/search_url` accepts mirror URLs too.

### Cloudflare-protected sites

1337x, EXT, Uindex, Anime Tosho and EZTV's text search answer plain requests with a Cloudflare challenge. Run [FlareSolverr](https://github.com/FlareSolverr/FlareSolverr) (or [Byparr](https://github.com/ThePhaseless/Byparr), which has the same API) and set `FLARESOLVERR_URL`:

```sh
docker run -d -p 8191:8191 ghcr.io/flaresolverr/flaresolverr:latest
export FLARESOLVERR_URL=http://localhost:8191
```

FlareSolverr is used only when a site answers with a challenge. It solves the challenge once (about 15 seconds), and later requests to that site go direct with the clearance cookie, taking 2 to 3 seconds. The clearance is shared with the other workers through the cache. Without `FLARESOLVERR_URL`, these sites answer `503` and show `needs FLARESOLVERR_URL` in [`/api/v1/sites`](#site-status-and-config).

### Logs

Logs go to stderr under the `torrent_api` logger. They record every site that failed, every detail page that didn't yield a magnet, and every page whose layout couldn't be parsed. When a site stops returning results, check the logs first.

---

## API

All endpoints are `GET`. Interactive docs are at `/docs`.

### Search

`/api/v1/search?site=1337x&query=avengers`

| Parameter | Required | Default | Notes |
|---|:-:|---|---|
| `site` | ✅ | | One site, or several comma-separated: `site=1337x,nyaasi,therarbg` |
| `query` | ✅ | | Any text, or an IMDb id such as `tt0848228` on sites that support it |
| `limit` | | the site's max | |
| `page` | | `1` | |
| `uploader` | | | Only rows from this uploader (case-insensitive) |
| `language` | | | Only rows tagged with this language, e.g. `hindi`, `french` or `multi` (see [Languages](#languages)) |

### Search by category

`/api/v1/category?site=therarbg&query=avengers&category=movies` takes the same parameters as search, plus a required `category`. Supported by 1337x, TheRARBG, TGx, Knaben and Uindex.

### Trending and recent

`/api/v1/trending?site=1337x` and `/api/v1/recent?site=1337x` take `site`, `limit`, `page`, `uploader` and `language` as above, plus an optional `category` (e.g. `&category=tv`).

### Several sites at once

Pass a comma-separated `site` to any route above, or use the `/all` routes, which ask every site that supports the request:

- `/api/v1/all/search?query=...`
- `/api/v1/all/trending` (optional `category`)
- `/api/v1/all/recent` (optional `category`)

`limit` applies to each site, so `limit=5` asks every site for 5 results. `uploader` and `language` work here too. A site that takes longer than 20 seconds is dropped instead of holding up the response.

Results are merged. Rows with the same info hash become one row, which keeps the best-seeded copy and lists every site that has it in `found_on`. Rows are sorted by seeders. The response also reports how each site did:

```json
{
  "data": [ ... ],
  "total": 34,
  "current_page": null,
  "total_pages": null,
  "dropped_without_link": 0,
  "duplicates_merged": 12,
  "sites": { "1337x": "ok", "piratebay": "ok", "yts": "no results", "torlock": "not supported", "kickass": "timed out" },
  "time": 2.1
}
```

A site's status is one of `ok`, `no results`, `not supported`, `timed out`, `blocked or down` or `error`.

### Look up one torrent page

`/api/v1/search_url?url=...` returns the magnet and details for one torrent page. The site is worked out from the URL. Works for 1337x, KickAss, LimeTorrents and EXT. URLs on other hosts are refused, so the API can't be used to fetch arbitrary pages.

```
/api/v1/search_url?url=https://1337x.to/torrent/2099267/Ubuntu-MATE-16-04-2-MATE-armhf-img-xz-Uzerus/
```

### Site status and config

- `/api/v1/sites` lists the supported sites, the retired ones with their reasons, and each site's status: `ok`, `down` or `needs FLARESOLVERR_URL`. `down` means a request to the site failed recently and it's being skipped; `ok` means no recent failure. Nothing is probed, so a freshly started server or SDK client shows every site as `ok` until a request fails.
- `/api/v1/sites/config` lists what each site supports: categories, trending, recent and max `limit`, plus its `mirrors` and `request_interval` where it has them.
- `/health` reports the app version and uptime. It never needs an API key.

---

## Responses

Every row has exactly these keys, in this order, whatever site it came from. A value is `null` when the site doesn't provide it.

| Key | Type | Notes |
|---|---|---|
| `name` | string | |
| `site` | string | The `site=` keyword it came from |
| `url` | string | The torrent's page on the site |
| `magnet` | string | `null` only for Libgen books |
| `torrent` | string | A .torrent download link, where the site has one |
| `hash` | string | Upper-case hex info hash |
| `size` | string | As the site shows it, e.g. `"1.1 GB"` |
| `size_bytes` | int | Parsed from `size`. Torrent sites write GB for GiB, so every unit is a power of 1024 |
| `seeders`, `leechers` | int | |
| `downloads` | int | Completed downloads, where the site counts them |
| `date` | string | As the site shows it, e.g. `"Mar. 7th '17"` or `"3 days ago"` |
| `published` | string | ISO 8601 UTC, parsed from `date`. Approximate when the site only gives a relative date |
| `category` | string | The site's category name |
| `uploader` | string | |
| `imdb` | string | IMDb id such as `tt0848228`, where the site links one |
| `languages` | list | Languages tagged in the release name (see [Languages](#languages)) |
| `files` | list | File names in the torrent |
| `poster` | string | Image URL |
| `screenshot` | list | Image URLs |
| `found_on` | list | Every site that has this torrent; more than one only in multi-site results |
| `extra` | object | Anything else the site gives, e.g. YTS's `quality`, `genre`, `rating` and `runtime`, TheRARBG's `tags`, Knaben's `tracker`, EZTV's `season` and `episode`, Anime Tosho's `nzb`, or Libgen's `authors` and `download` |

**YTS** returns one row per file, so a movie with 720p and 1080p releases gives two rows, each with its own magnet. `limit` caps rows, not movies.

Example: `/api/v1/search?site=therarbg&query=tt0848228&limit=1`

```json
{
  "data": [
    {
      "name": "Avengers (2012) MULTi VFF 2160p 10bit 4KLight HDR BluRay x265 AAC 5.1 - QTZ (The Avengers)",
      "site": "therarbg",
      "url": "https://therarbg.to/post-detail/92aeff/Avengers-2012-MULTi-VFF-2160p-10bit-4KLight-HDR-BluRay-x265-AAC-5-1-QTZ-The-Avengers/",
      "magnet": "magnet:?xt=urn:btih:CB189313994AE0F5106459F7A4C8A7F716F65A88...",
      "torrent": null,
      "hash": "CB189313994AE0F5106459F7A4C8A7F716F65A88",
      "size": "5.91 GiB",
      "size_bytes": 6345814179,
      "seeders": 17,
      "leechers": 50,
      "downloads": null,
      "date": "2026-12-08 06:34",
      "published": "2026-12-08T06:34:27Z",
      "category": "Movies",
      "uploader": "anonymous",
      "imdb": "tt0848228",
      "languages": ["french", "multi"],
      "files": null,
      "poster": null,
      "screenshot": null,
      "found_on": ["therarbg"],
      "extra": { "tags": ["4K", "BluRay", "x265", "10bit", "HDR", "AAC", "French", "Multi", "5.1"] }
    }
  ],
  "total": 1,
  "current_page": 1,
  "total_pages": 56,
  "dropped_without_link": 0,
  "duplicates_merged": 0,
  "sites": { "therarbg": "ok" },
  "time": 0.23
}
```

Every response has the eight top-level keys shown above, for one site or several. `dropped_without_link` counts rows the site listed but whose magnet couldn't be fetched (for example, the detail page failed), summed over sites. `current_page` and `total_pages` are `null` when the site doesn't say, and in multi-site responses.

### Languages

`languages` is read from tags in the release name, such as `ITA`, `Hindi`, `VFF` or `MULTi`, so it lists only languages the uploader tagged. Untagged releases, often English-only ones, have an empty list. The filter `language=english` only matches releases tagged `ENG` or `English`.

Recognised languages: `english`, `hindi`, `tamil`, `telugu`, `malayalam`, `kannada`, `bengali`, `french`, `german`, `italian`, `spanish`, `portuguese`, `russian`, `japanese`, `korean`, `chinese`, `arabic`, `turkish`, `polish`, `dutch`, plus `multi` for multi-audio and dual-audio releases.

### Errors

| Status | When |
|---|---|
| `400` | `/search_url` got a URL that isn't on a supported site |
| `403` | Missing or wrong `x-api-key`, when `PYTORRENT_API_KEY` is set |
| `404` | No results, or an unknown site, category or feature. The body says which |
| `410` | The site is retired. The body gives the reason |
| `503` | The site is blocked, down, timed out or has changed its layout, or none of its magnets could be fetched. Try again later |

---

## Deploy

| Platform | How |
|---|---|
| Docker / any VPS / NAS | `docker compose up -d`, or build the `Dockerfile` (listens on 8009) |
| Render | [![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Ryuk-me/Torrent-Api-py). Uses `render.yaml` |
| Heroku | [![Deploy](https://www.herokucdn.com/deploy/button.svg)](https://heroku.com/deploy). Uses `Procfile` and `app.json`; `bin/post_compile` installs the `server` and `redis` extras |
| Vercel | [![Deploy with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FRyuk-me%2FTorrent-Api-py). Uses `vercel.json` (installs the `server` and `redis` extras) and `[tool.vercel]` in `pyproject.toml` |
| Okteto | `okteto-stack.yaml` builds the Dockerfile |
| AWS Lambda | `torrent_api.server.app.handler` (or `main.handler` from a checkout) is a [Mangum](https://github.com/jordaneremieff/mangum) handler. Install the `server` extra. Set `CACHE_BACKEND=none` or point `REDIS_URL` at a Redis |

Any other platform needs the `server` extra installed (`pip install "torrent-api-py[server,redis]"` or `poetry install --only main -E server -E redis`) and the start command `gunicorn -k uvicorn_worker.UvicornWorker torrent_api.server.app:app`. Without the extra the server fails at startup with `No module named 'fastapi'`. A Render service created in the dashboard instead of from `render.yaml` needs its build command changed to `poetry install --only main -E server -E redis`.

On Vercel, each function instance starts the app once and keeps its own cache while it stays warm; instances don't share it, so set `REDIS_URL` for a shared cache. Set any other variables from [Configuration](#configuration) in the project's settings.

On Lambda, Mangum runs the app's lifespan on every invocation, so nothing stays warm between invocations: no in-process cache, connection pool or Cloudflare clearance. Use Redis to share the cache.

Free hosting tiers don't run FlareSolverr, so 1337x and EXT will answer `503` there unless `FLARESOLVERR_URL` points at one you host.

---

## Contributing

Fixes for broken sites, new sites and improvements are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) covers setup, how to add a site, and how to test it. Open pull requests against `dev`.

- Site not working? [Open a "Site not working" issue](https://github.com/Ryuk-me/Torrent-Api-py/issues/new/choose).
- Security problem? Follow [SECURITY.md](SECURITY.md) instead of opening an issue.
- Everyone taking part follows the [Code of Conduct](CODE_OF_CONDUCT.md).

---

## Donations

If you feel like showing your appreciation for this project, how about buying me a coffee?

[!["Buy Me A Coffee"](https://www.buymeacoffee.com/assets/img/custom_images/orange_img.png)](https://www.buymeacoffee.com/ryukmee)
