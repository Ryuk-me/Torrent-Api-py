# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [2.0.0] - 2026-12-10

The project is now also a Python library, published on PyPI as `torrent-api-py`. The HTTP API keeps its paths, parameters and environment variables, but deployments need a changed build command (see "Changed: deployments").

### Added

- The Python SDK (`import torrent_api`):
  - `Client` (blocking) and `AsyncClient` (awaited), with `search`, `trending`, `recent`, `get_torrent` and `sites`;
  - module-level shortcuts `torrent_api.search(...)` and the others, on a shared client with default settings;
  - Pydantic models `SearchResult`, `Torrent` and `SiteInfo`;
  - exceptions `TorrentApiError`, `UnknownSite`, `SiteRetired`, `UnsupportedFeature`, `SiteUnavailable` and `InvalidUrl`;
  - `Settings`, with `Settings.from_env()` reading the server's environment variables.
- An in-memory cache store, the SDK's default (`Settings(cache="memory")`). It writes no files.
- The `torrent-api serve [--host] [--port] [--workers]` command.
- `py.typed`: the package ships type information.
- Vercel deployment: `vercel.json` and a "Deploy with Vercel" button in the README.
- PyPI releases: pushing a `v*` tag builds the package and publishes it to PyPI with the `PYPI_API_TOKEN` secret.
- A pytest suite, run in CI, plus a CI check that the bare wheel imports without the server packages.

### Changed: deployments

- The code moved into the `torrent_api` package. The app is now `torrent_api.server.app:app`, and the Lambda handler `torrent_api.server.app.handler`. `main:app`, `main.handler` and `python main.py` still work from a checkout, through `main.py`.
- FastAPI, uvicorn, gunicorn and Mangum moved to the `server` extra. Every deployment must install it: `poetry install --only main -E server -E redis` or `pip install "torrent-api-py[server,redis]"` (`-E redis`/`[redis]` only if you use a Redis cache). Without it, the server fails at startup with `No module named 'fastapi'`.
  - The Dockerfile, `render.yaml` and the `Procfile` in this repository are updated.
  - `render.yaml`'s `buildCommand` changed from `poetry install --only main --no-root` to `poetry install --only main -E server -E redis`. Render services set up in the dashboard need the same change by hand.
  - Heroku installs the extras through `bin/post_compile`, because its Python buildpack can't install extras itself.
- The gunicorn worker class is now `uvicorn_worker.UvicornWorker`, from the new `uvicorn-worker` dependency in the `server` extra. The old `uvicorn.workers.UvicornWorker` still works, but uvicorn has deprecated it.
- Logging is configured when the server starts, not when `main` is imported. The library itself never configures logging.

### Changed: HTTP responses

- `published` ends in `Z` instead of `+00:00`. It's the same instant.
- Single-site responses gain `duplicates_merged` (always 0) and `sites`. Multi-site responses gain `current_page` and `total_pages` (both `null`) and `dropped_without_link`, summed across the sites.
- A scraper crash on a single-site request returns `503` instead of `500`.
- When the `uploader` or `language` filter empties a single-site page on which some rows had no fetchable magnet, the response is `404` instead of `503`.
- `/` redirects to `/docs` when there's no `README.md` in the working directory, instead of returning `500`.
- Rows are checked against the `Torrent` model: a number in a text field becomes a string, and a row that still doesn't fit is dropped and logged instead of failing the page. `null` entries are removed from `files` and `screenshot` lists.
- `time` is `0` instead of `null` when a site gives none.
- `/health` reports the package version (`v2.0.0`) instead of `v1.0.1`.
- The API key is compared in constant time.
- The server needs its lifespan to run, because that's where it builds its client. Without it (for example `uvicorn --lifespan off`), `/health` still answers but searches return `500` and log why. In 1.x they worked.

Environment variables are unchanged.

### Removed

- The top-level `helper`, `torrents`, `constants` and `routers` packages. Their code is now in `torrent_api._core`, `torrent_api._sites` and `torrent_api.server`; `_core` and `_sites` are private.
- The `python -m helper.normalize`, `python -m helper.cache` and `python -m helper.torznab` self-checks. They're now tests, run with `poetry run pytest`.

[2.0.0]: https://github.com/Ryuk-me/Torrent-Api-py/releases/tag/v2.0.0
