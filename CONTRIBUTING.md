# Contributing

Thanks for helping. Most contributions here are one of three things: fixing a site that stopped working, adding a new site, or improving the API itself. This guide covers all three.

By taking part you agree to follow the [Code of Conduct](CODE_OF_CONDUCT.md). To report a security problem, see [SECURITY.md](SECURITY.md) instead of opening an issue.

## Before you start

- **Site broken?** Check [open issues](https://github.com/Ryuk-me/Torrent-Api-py/issues) first. Sites change their layout often, and someone may already be on it.
- **Something bigger** (a new endpoint, a change to the response format, a new dependency)? Open an issue first so we can agree on the approach before you write it.
- Small fixes (typos, docs, an obvious bug) can go straight to a pull request.

## Setup

You need Python 3.12+ and [Poetry](https://python-poetry.org/docs/#installation) 2.

```sh
git clone https://github.com/<you>/Torrent-Api-py
cd Torrent-Api-py
poetry install -E server -E redis
poetry run torrent-api serve     # http://localhost:8009, docs at /docs
```

For sites behind Cloudflare, also run FlareSolverr and set `FLARESOLVERR_URL` (see the [README](README.md#cloudflare-protected-sites)). While testing, set `CACHE_BACKEND=none` so every request hits the site instead of the cache.

## Branches

- `main` is the released code. `dev` is where work lands first.
- Branch from `dev`, and open your pull request against `dev`.
- Name branches by what they do, e.g. `fix/1337x-magnets`, `site/newsite` or `docs/readme-config`.
- Both `main` and `dev` are protected: changes go through pull requests, and CI must pass.

## Checks

CI runs these on every pull request. Run them before you push:

```sh
poetry run python -c "import main"     # the app and every scraper import
poetry run pytest                      # the test suite, including the normalize, cache and Torznab self-checks
```

CI also builds the wheel and checks that it imports without the server packages, and builds the Docker image. `poetry run pytest -m live` runs the tests that call real sites; CI skips them.

The default checks never touch the network, so they don't prove a scraper works. For that, run the API and call the routes you changed, as described in [Testing a site](#testing-a-site).

## Fixing a broken site

1. Reproduce it with `CACHE_BACKEND=none` and look at the logs. They say whether the site was unreachable, blocked by Cloudflare or rate limiting, or whether the page no longer parsed.
2. Save the page the scraper fetches, and fix the selectors in `torrent_api/_sites/<site>.py` against it.
3. If the site moved to a new domain, update `torrent_api/_sites/urls.py`. If the old domain still works as a mirror, add it to the site's `mirrors` in `torrent_api/_core/registry.py`.
4. If the site is gone for good, move it to `deprecated_sites` in `torrent_api/_core/registry.py` with a short, factual reason. Requests for it then get `410 Gone`.

## Adding a site

A site belongs here if it's public (no account or invite needed) and gives a magnet or `.torrent` link for each result. Prefer a site's JSON API or feed over scraping its HTML when it has one.

1. **URL:** add the base URL to `torrent_api/_sites/urls.py`.
2. **Scraper:** create `torrent_api/_sites/<site>.py` with a class that has:
   - `_name`: the display name.
   - `BASE_URL`: set in `__init__` from the constant, and always used to build URLs, so mirrors work.
   - Any of these `async` methods, each returning a result dict, or `None` when the site couldn't be read:
     - `search(query, page, limit)`
     - `search_by_category(query, category, page, limit)`
     - `trending(category, page, limit)`
     - `recent(category, page, limit)`
     - `get_torrent_by_url(url)`
3. **Fetching:** use the helpers in `torrent_api/_core/http.py`: `get_text`, `get_json` and `post_api`. They handle request spacing, retries, skipping a failing site, Cloudflare and proxies. Don't open your own `aiohttp` sessions.
4. **Rows:** each row is a dict using the keys listed in `FIELDS` in `torrent_api/_core/normalize.py`. Anything else the site offers goes in as an extra key, and `normalize()` moves it under `extra`. Give `size` as text the way the site shows it (e.g. `"1.4 GB"`, or `human_size()` from `torrent_api/_core/torznab.py` when you have bytes), and give dates either as the site writes them in `date` or with `dated()` for timestamps. The normalizer derives `size_bytes`, `published`, `hash` and `languages`, and drops rows without a link.
5. **Registry:** add the site to `all_sites` in `torrent_api/_core/registry.py`:
   - its feature flags, `categories` and `limit`;
   - `cloudflare: True` if it needs FlareSolverr;
   - `request_interval` if it throttles bursts;
   - `mirrors` if it has any.

   Category names must come from the shared list: `movies`, `tv`, `music`, `games`, `apps`, `books`, `anime`, `documentaries`, `xxx` and `other`.
6. **Docs:** add a row to the site table in the README, with a footnote for anything unusual.

Look at `torrent_api/_sites/knaben.py` (JSON API), `torrent_api/_sites/uindex.py` (HTML) or `torrent_api/_sites/tgx.py` (a clone of another site) for complete examples.

Guidelines for scrapers:

- Escape user input in URLs (`quote_plus` / `urlencode`).
- Return `None` when the page wasn't fetched or didn't parse, and `{"data": []}` only when the site really has no results. The API answers `503` for the first and `404` for the second.
- Don't hard-code cookies, API keys or account credentials.
- Keep requests to a minimum: one listing request beats one request per result.

## Testing a site

Start the API with no cache and call each route the site supports:

```sh
CACHE_BACKEND=none poetry run torrent-api serve
curl "localhost:8009/api/v1/search?site=<site>&query=<query>&limit=5"
curl "localhost:8009/api/v1/recent?site=<site>&limit=5"
curl "localhost:8009/api/v1/category?site=<site>&query=<query>&category=movies&limit=5"
```

Check that:

- every row has a `magnet` or `torrent`, plus `name`, `size`, `seeders` and `published`;
- `page=2` returns the next results;
- a query with no results gives `404`, not `503` or a crash;
- the site shows as `ok` in `/api/v1/sites`.

## Pull requests

- Keep each pull request to one change: one site, one fix or one feature.
- Fill in the template: what changed, why, and how you tested it, including the routes you called.
- Write commit messages in the imperative, under about 70 characters, e.g. `Fix Torlock size parsing`.
- Don't commit `.env` files, API keys, cookies or saved test responses.
- New dependencies need a reason. Add them with `poetry add`, and commit `pyproject.toml` and `poetry.lock` together.

A maintainer will review your pull request. Expect questions; they're about the code, not about you.

## License

By contributing, you agree that your contributions are licensed under the project's [MIT License](LICENSE).
