# Security Policy

## Supported versions

Only the latest code on `main` gets security fixes.

## Reporting a vulnerability

Please don't open a public issue for a security problem.

Report it privately through [GitHub's private vulnerability reporting](https://github.com/Ryuk-me/Torrent-Api-py/security/advisories/new). Include what's affected, how to reproduce it, and what an attacker could do with it.

You'll get a reply within a week. Once a fix is released, the advisory is published with credit to you, unless you'd rather stay anonymous.

## Scope

In scope:

- Getting past `PYTORRENT_API_KEY` authentication.
- Making the API fetch hosts other than the supported sites, through `/api/v1/search_url` or otherwise (SSRF).
- Code or command injection through request parameters or scraped pages.
- Leaking secrets: API keys, `REDIS_URL`, `FLARESOLVERR_URL` or proxy credentials.
- Vulnerable dependencies that the API can actually be exploited through.

Out of scope:

- What the indexed sites themselves host or link to.
- A site blocking or rate limiting the API.
- Denial of service through high request volume. Put the API behind a rate-limiting proxy if you expose it publicly.
