# Torrent-Api-py as an SDK: design

Date: 2026-12-10. Status: approved by the user on 2026-12-10.

## Intent

Publish this project on PyPI so it can be used two ways from one codebase:

- as the HTTP API it is today, and
- as a Python library: `pip install torrent-api-py`, then call the scrapers directly from Python.

Both ways run the same scrapers and return the same result format. The expected users are **people writing bots and scripts**. Scripts want plain blocking calls. Bots (discord.py, aiogram, python-telegram-bot) run on asyncio and want async calls. Both must be supported.

## Goals

- `pip install torrent-api-py` installs the SDK with a small dependency set: aiohttp, selectolax and pydantic. No FastAPI, uvicorn or gunicorn.
- `pip install "torrent-api-py[server]"` adds what's needed to run the HTTP API, and `torrent-api serve` starts it.
- A sync interface for scripts and an async interface for bots, with the same methods and arguments.
- Results are **Pydantic v2 models** (the user's decision), not dicts. The same models describe the HTTP API's responses, so `/docs` shows real schemas.
- Everything the HTTP API can do, the SDK can do too:
  - search, category search, trending and recent, on one site, several sites or all sites;
  - lookup by torrent page URL;
  - the `uploader` and `language` filters;
  - the site list with each site's status.
- Failures in the SDK raise exceptions, not error responses.
- Existing HTTP API clients keep working. See [Compatibility](#compatibility).

## Non-goals

- No new sites and no changes to how the scrapers parse pages.
- No Torznab or other indexer output format.
- No command-line search tool. The CLI only starts the server for now.
- No second PyPI package. One package with extras was chosen.

## Anti-goals: failures even if it technically works

- **Side effects on import.** Importing `torrent_api` must not read environment variables, create files, open network connections or configure logging.
- **Heavy SDK install.** Installing the SDK must not pull in the server's dependencies.
- **Breaking existing users silently.** Existing API clients must not see a key disappear or change type. Deployments started from the repo's own config files must keep working. Deployments configured outside the repo may need a one-line build change, which the 2.0.0 release notes must spell out (see [Deployments](#deployments)).
- **Silent failure.** A user's bot must be able to tell "no results" apart from "the site is down".

## Constraints

- Python 3.12 or newer, as today. CI, `.python-version` and the Docker image use 3.13.
- Built with Poetry 2. Publishing needs `package-mode = true` and a package list.
- Today's code lives in top-level folders named `helper`, `constants`, `torrents` and `routers`. Installed from PyPI, these generic names would collide with other packages, so everything moves under one package.
- The core result logic (`helper/results.py`) imports FastAPI and returns `JSONResponse` errors. That has to be split.
- Settings are read from environment variables at import time:
  - in `helper/cache.py`, which also creates the cache store, a SQLite file by default;
  - in `helper/html_scraper.py`: `FLARESOLVERR_URL`, `HTTP_PROXY` and `CLEARANCE_TTL`.
- Runtime state is module-global:
  - the shared aiohttp session;
  - solved Cloudflare clearances;
  - per-host request spacing (`REQUEST_INTERVAL`, filled from the site registry);
  - the cache store.

## Approaches considered

**A. One package, with the server as an optional extra (chosen).** There's one `torrent_api` package. The core and scrapers sit at its top level and the FastAPI app is in `torrent_api.server`. The install options are:

- `pip install torrent-api-py` for the SDK;
- `pip install "torrent-api-py[server]"` for the HTTP API;
- adding `redis` to the extras for a Redis cache.

There's one version and one release, so the SDK and the API can't drift apart. The cost is one large, mechanical move of files and imports.

**B. Two packages from one repo:** `torrent-api-py` (SDK) and `torrent-api-server`, which depends on it. Rejected: every release would ship twice with pinned versions, and a scraper fix would need both bumped, for no benefit to the stated goal.

**C. A thin SDK that calls a hosted API over HTTP.** Rejected: it needs someone to run a server, and the user wants the scrapers usable directly.

## Design

### Package layout

```
torrent_api/
  __init__.py      # the public API (below), __version__
  client.py        # AsyncClient and Client
  models.py        # Pydantic models
  exceptions.py
  settings.py      # Settings
  _core/           # private: http (was helper/html_scraper), cache, normalize,
                   # results (no FastAPI), registry (was helper/is_site_available), torznab
  _sites/          # the scrapers (was torrents/), with their URLs (was constants/);
                   # underscored so it can't shadow the sites() function
  server/          # FastAPI app, routers, API-key auth; imports fastapi, needs the [server] extra
  cli.py           # `torrent-api serve`
main.py            # kept: `from torrent_api.server.app import app, handler`, so `main:app` still works
```

Only names exported from `torrent_api/__init__.py` are public. `_core` and `_sites` are internal and may change between minor versions.

### Public API

```python
from torrent_api import (
    AsyncClient, Client, Settings,
    search, trending, recent, get_torrent, sites,      # sync shortcuts
    Torrent, SearchResult, SiteInfo,                   # models
    TorrentApiError, UnknownSite, SiteRetired, UnsupportedFeature, SiteUnavailable, InvalidUrl,
)
```

`AsyncClient` and `Client` have the same methods. `Client` blocks; `AsyncClient` is awaited. The routes they mirror are in brackets.

```python
search(query, site=None, *, category=None, page=1, limit=None, uploader=None, language=None) -> SearchResult
trending(site=None, *, category=None, page=1, limit=None, uploader=None, language=None) -> SearchResult
recent(site=None, *, category=None, page=1, limit=None, uploader=None, language=None) -> SearchResult
get_torrent(url) -> SearchResult        # [/search_url]
sites() -> list[SiteInfo]               # [/sites]: support, categories, limits, mirrors, recent-failure status
```

`site` takes three forms:

- one site name: `"1337x"`;
- a comma-separated string or a list: `"1337x,nyaasi"` or `["1337x", "nyaasi"]`;
- `None`, meaning every site that supports the request (like the `/all` routes).

`search` with a `category` uses the site's category search. `limit=None` means the site's maximum, as `limit=0` does today.

Usage:

```python
# script
from torrent_api import search
for t in search("ubuntu", site="1337x", limit=10).data:
    print(t.name, t.seeders, t.magnet)

# bot
from torrent_api import AsyncClient, Settings
client = AsyncClient(Settings(flaresolverr_url="http://localhost:8191"))
result = await client.search("one piece", site="nyaasi,subsplease")
...
await client.close()            # or: async with AsyncClient() as client: ...
```

The module-level shortcuts (`torrent_api.search(...)` and the others) use a shared default `Client` with default settings. It's created on first use and closed when the process exits.

### Models (Pydantic v2)

- **`Torrent`**: one field per entry in today's response table, in the same order and with the same names. Types are lenient, because scraped data is messy and one odd value mustn't reject a page:
  - text fields are `str | None`;
  - `size_bytes`, `seeders`, `leechers` and `downloads` are `int | None`;
  - `published` is `datetime | None`;
  - `languages` and `found_on` are `list[str]`;
  - `files` and `screenshot` are `list[str] | None`;
  - `extra` is `dict[str, Any]`.

  The model ignores unknown keys instead of raising.
- **`SearchResult`**: one model for single-site and multi-site results, so users always handle one type. Its fields:
  - `data: list[Torrent]` and `total: int`;
  - `current_page: int | None` and `total_pages: int | None`;
  - `dropped_without_link: int`;
  - `duplicates_merged: int`, which is 0 for a single site;
  - `sites: dict[str, str]`, the per-site status (`ok`, `no results`, `blocked or down`, `timed out`, `error`, `not supported`); a single site gives one entry;
  - `time: float`.
- **`SiteInfo`**:
  - `name` and `url`;
  - `mirrors`, `categories` and `limit`;
  - one flag per feature: search by category, trending, trending by category, recent, recent by category, lookup by URL;
  - `cloudflare`;
  - `status`: `ok`, `down` or `needs FLARESOLVERR_URL`, exactly as `/sites` reports it today. `down` means a request to the site failed recently and it's being skipped (see backoff); `ok` means no recent failure, not that the site was checked. Nothing is probed. A fresh SDK client therefore reports every site as `ok` until a request fails. The README states this plainly. *(Builder-check call: a live check would add a network fan-out and change `/sites` load, and wasn't asked for.)*

Users get dicts with `model_dump()` and JSON with `model_dump_json()`.

The normalizer (`_core/normalize.py`) keeps producing dicts with the exact `FIELDS` keys. The result layer converts them into models at the end. The scrapers don't change.

### Errors

All exceptions subclass `TorrentApiError`.

| Exception | When | HTTP status the server maps it to |
|---|---|---|
| `UnknownSite` (also a `ValueError`) | site name not supported | 404 |
| `SiteRetired` | site is in the retired list; carries `.reason` | 410 |
| `UnsupportedFeature` (also a `ValueError`) | the site lacks the feature or category asked for | 404 |
| `SiteUnavailable` | one site requested, and it was blocked, down, timed out, or listed results but no magnets could be fetched | 503 |
| `InvalidUrl` (also a `ValueError`) | `get_torrent` URL is not on a supported site or its mirrors | 400 |

Two further rules:

- **No results is not an error in the SDK.** It returns a `SearchResult` with empty `data`. The server still answers 404 for an empty result, as today.
- **Multi-site requests don't raise for one failing site.** The failure shows up in `sites`, as `/all` does today. They raise only for argument errors such as an unknown site name.

### Settings

`Settings` is a Pydantic model passed to a client. Its fields mirror today's environment variables:

- `flaresolverr_url`, `http_proxy`, `clearance_ttl`;
- `cache` (`"memory"`, `"sqlite"`, `"redis"` or `None`);
- `cache_ttl`, `redis_url`, `sqlite_path`;
- `down_ttl`, `down_ttl_max`;
- `site_timeout`.

`Settings.from_env()` reads the same environment variables and defaults the server uses today, so server behavior doesn't change.

Plain `Settings()` ignores the environment, so the SDK does what the code says (see Anti-goals). Its defaults:

- `cache="memory"`: a new in-process store with expiry, written for this. *(The user confirmed this default.)*
- Everything else as on the server: `cache_ttl` 600, `down_ttl` 300 and so on.

**Why memory and not off:** the store does more than cache results. It also holds:

- the "site failed recently, skip it" state and the backoff count;
- solved Cloudflare clearances.

With no store, a long-running bot would keep hitting a dead site and re-solving Cloudflare on every request. The memory store writes no files, so the import and file anti-goals still hold. A one-off script loses nothing by having it. *(This revised "cache off by default" from early in the conversation; the user accepted it.)*

### How settings and state reach the scrapers

The scrapers keep their signatures. They call the existing fetch helpers (`get_text`, `get_json`, `post_api`), which today read module globals.

The fix: each client owns a runtime object holding its settings, its aiohttp session, its cache store and its clearance table. While a client runs a request, it sets that runtime in a `contextvars.ContextVar`. The HTTP and cache layers read the runtime from there instead of from module globals. `asyncio.gather` copies the context into child tasks, so fan-out keeps working.

Per-host request spacing (`REQUEST_INTERVAL` and the next-slot table) stays process-wide. It describes the sites, not a client, and two clients in one process should still share one gap per host.

### Multiple workers and processes

Server workers and SDK processes don't share memory. Shared state goes through the cache store; anything else stays per process. *(The user approved this behaviour.)*

| State | Server with several gunicorn workers (`Settings.from_env()`) | SDK in several processes (default `Settings()`) |
|---|---|---|
| Result cache | Shared: the SQLite file (one machine) or Redis (several machines), as today | Per process (memory store); shared if the user passes `cache="sqlite"` or `cache="redis"` |
| "Site failed recently" and backoff count | Shared through the store | Per process with memory; shared with SQLite or Redis |
| Solved Cloudflare clearances | Shared through the store: one worker solves, the others reuse it | Per process with memory, so each solves once |
| Spacing between requests to a site (`request_interval`) | Per worker, as today: N workers can reach N× the configured rate | Per process |
| aiohttp connections | Per worker | Per client |

Known and accepted:

- The failure count is a get-then-set, so two workers failing on the same site at once count it once. The backoff just grows one step slower.
- Spacing is not shared across workers. Sharing it would cost a store round trip before every request to every site. If a site rate-limits a multi-worker deployment, raise that site's `request_interval`.

The README's configuration section explains both columns, including how to share the SDK's state between processes.

### Sync client

`Client` starts one private event loop in a daemon thread on first use. Each method submits the async call to that loop and waits for the result. A thread is used instead of `asyncio.run` per call for two reasons:

- the aiohttp session and the solved clearances stay warm between calls;
- it works when the caller already runs an event loop, as in Jupyter, where `asyncio.run` fails.

`Client.close()` stops the loop. The default shared client closes on interpreter exit.

### The server

`torrent_api.server.app` holds today's `main.py` app: routes, CORS, `/health` and the API-key check, with the same paths and parameters.

- It builds one `AsyncClient(Settings.from_env())` at startup and closes it on shutdown.
- Routes call the client and map exceptions to the status codes in the table above.
- Logging is configured here (`LOG_LEVEL`), never in the library. The library logs to the `torrent_api` logger, which has a `NullHandler`.
- `/health` reports `torrent_api.__version__`.

Every file that names `main:app` switches to `torrent_api.server.app:app`:

- the Dockerfile and docker-compose;
- `Procfile`, `render.yaml`, `app.json` and `okteto-stack.yaml`;
- the README.

The `main.py` shim keeps old start commands working.

### Deployments

The server's packages live in the `[server]` extra, so every install path for the server must ask for it. *(The user chose to update the repo's configs and document the break, rather than keep the server packages in the core install.)*

- **The repo's own configs:** they install `-E server -E redis`.
  - The Dockerfile installs the package with those extras.
  - `render.yaml`'s build command becomes `poetry install --only main -E server -E redis`.
- **Heroku:** its Python buildpack can't install extras, so the repo adds a `requirements.txt` that installs the package with the `server` and `redis` extras. The builder must check that the buildpack picks this file over `poetry.lock` when both exist. If it doesn't, document the Heroku setup instead.
- **Release notes for 2.0.0:** deployments configured outside the repo must change their build command to install the `server` extra. The main example is Render services created in the dashboard. Without the change, they fail at startup with "No module named fastapi". The notes give the exact command.

The CLI is `torrent-api serve [--host] [--port] [--workers]`. It runs uvicorn, and prints a hint to install the `[server]` extra if FastAPI is missing.

### Compatibility

The HTTP API changes in only two ways, both additive or same-meaning:

- **More keys in single-site responses.** They gain `duplicates_merged` (0) and `sites`. Multi-site responses gain `current_page`, `total_pages` and `dropped_without_link`.
- **`published` is written with `Z`** instead of `+00:00`. It's the same instant, and both are ISO 8601.

The version goes to **2.0.0**. The import layout changes completely, and the distribution is new on PyPI.

### Packaging and release

- In `pyproject.toml`:
  - `package-mode = true`, with the package `torrent_api` and the console script `torrent-api = "torrent_api.cli:main"`;
  - core dependencies: `aiohttp[speedups]`, `selectolax` and `pydantic>=2`;
  - extras: `server` (fastapi, uvicorn[standard], gunicorn, mangum) and `redis`;
  - metadata: description, license, README, URLs and classifiers.
- Release workflow: on a `v*` tag, build with Poetry and publish to PyPI with **trusted publishing** (OIDC, no API token stored in GitHub). *The user sets up the trusted publisher on their PyPI account once. The builder can't do that.*
- The Dockerfile installs the package with the `server` and `redis` extras.

### Tests and CI

pytest is added as a dev dependency, along with httpx for FastAPI's test client. These tests run in CI and never touch the network:

- **Models:** each saved fixture shape parses into `Torrent` and `SearchResult`.
- **Client wiring:** a fake scraper is registered in place of real ones, and the tests check
  - site selection, category routing, filters and multi-site merging;
  - each exception, for both `AsyncClient` and `Client`, including `Client` called from inside a running event loop.
- **Server:** every route via the test client, with the expected status codes and response keys for success, empty, unavailable, unknown site, retired site, unsupported feature and bad URL.
- **Import hygiene:** importing `torrent_api` creates no files, opens no connections and installs no log handlers.
- **Install check:** a fresh virtualenv with the bare wheel can import `torrent_api` and can't import `fastapi`.

The current self-checks (normalize, cache, torznab) move into pytest.

Live tests against real sites get a `live` marker and stay out of CI.

### Docs

The README gains:

- an install section covering SDK only, server, and Redis;
- an SDK quick start, sync and async;
- models and their fields, exceptions and `Settings`.

The API section stays, with the new start command. CONTRIBUTING points at the new paths for adding a site.

## Left to the builder

- Internal file names inside `_core` and `_sites`, and how site URLs move out of `constants/`.
- How the `ContextVar` runtime is threaded through `_core/http.py` and `_core/cache.py`, as long as the scrapers' signatures don't change.
- How the CLI starts uvicorn, and whether `--workers` uses gunicorn.
- Exact `Settings` field names and validation.
- Splitting the move into reviewable commits. A first commit that only moves files and fixes imports, with no behavior change, is recommended.
