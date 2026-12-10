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
An unofficial API that searches 22 torrent and book sites and returns every result in the same shape, with a magnet or download link.
</p>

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

## Quick start

### Docker (recommended)

```sh
git clone https://github.com/Ryuk-me/Torrent-Api-py
cd Torrent-Api-py
docker compose up
```

This starts the API on http://localhost:8009 with Redis (cache) and FlareSolverr (Cloudflare). Interactive docs are at http://localhost:8009/docs.

It runs anywhere Docker does, including a Synology NAS (Container Manager → Project → point it at this folder).

### Without Docker

Needs Python 3.12+ and [Poetry](https://python-poetry.org/docs/#installation) 2.

```sh
git clone https://github.com/Ryuk-me/Torrent-Api-py
cd Torrent-Api-py
poetry install                 # add -E redis to use a Redis cache
poetry run python main.py      # http://localhost:8009
```

For production, run it under gunicorn. It reads the worker count from `WEB_CONCURRENCY`:

```sh
poetry run gunicorn -w 4 -k uvicorn.workers.UvicornWorker -b 0.0.0.0:8009 main:app
```

---

## Configuration

Everything is set with environment variables. All of them are optional.

| Variable | Default | What it does |
|---|---|---|
| `PYTORRENT_API_KEY` | unset | When set, every `/api/v1/*` request must send it in the `x-api-key` header, or gets `403` |
| `FLARESOLVERR_URL` | unset | e.g. `http://localhost:8191`. Needed for sites marked ¹ |
| `CLEARANCE_TTL` | `1800` | Seconds a solved Cloudflare clearance is shared between workers |
| `HTTP_PROXY` | unset | e.g. `http://proxy-host:port`. Sends all scraping through a proxy (a Tor proxy such as `dperson/torproxy` works) |
| `CACHE_BACKEND` | `redis` if `REDIS_URL` is set, else `sqlite` | `redis`, `sqlite` (built into Python, nothing to install) or `none` |
| `REDIS_URL` | unset | e.g. `redis://localhost:6379/0`. Needs `poetry install -E redis` (the Docker image includes it) |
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

- **Spacing.** Sites that throttle bursts get a minimum gap between requests (`request_interval` in [`helper/is_site_available.py`](helper/is_site_available.py), e.g. 0.1 s for 1337x and 0.5 s for Nyaa). The gap is kept per worker.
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

`/api/v1/category?site=therarbg&query=avengers&category=movies` takes the same parameters as search, plus a required `category`. Supported by 1337x and TheRARBG.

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

- `/api/v1/sites` lists the supported sites, the retired ones with their reasons, and each site's live status: `ok`, `down` (it failed recently and is being skipped) or `needs FLARESOLVERR_URL`.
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
      "published": "2026-12-08T06:34:27+00:00",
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
  "time": 0.23
}
```

Single-site responses always have the six top-level keys shown above. `dropped_without_link` counts rows the site listed but whose magnet couldn't be fetched (for example, the detail page failed). `current_page` and `total_pages` are `null` when the site doesn't say.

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
| Heroku | [![Deploy](https://www.herokucdn.com/deploy/button.svg)](https://heroku.com/deploy). Uses `Procfile` and `app.json` |
| Okteto | `okteto-stack.yaml` builds the Dockerfile |
| AWS Lambda | `main.handler` is a [Mangum](https://github.com/jordaneremieff/mangum) handler. Set `CACHE_BACKEND=none` or point `REDIS_URL` at a Redis |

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
