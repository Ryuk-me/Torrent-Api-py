import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

import torrent_api
from conftest import FakeSite
from torrent_api import Settings
from torrent_api._core import registry
from torrent_api.server.app import create_app

ROW = {
    "name": "Some Movie", "magnet": "magnet:?xt=urn:btih:" + "A" * 40, "seeders": "5",
    "published": "2024-01-02T03:04:05+00:00",
}


@pytest.fixture
def only_fakes(fake_sites, monkeypatch):
    """Leaves only the fake sites registered, so all-site routes never reach the network."""
    for name in [n for n in registry.all_sites if n not in ("fake", "fake2")]:
        monkeypatch.delitem(registry.all_sites, name)


@pytest.fixture
def client(only_fakes):
    FakeSite.rows = [ROW]
    with TestClient(create_app(Settings(cache=None))) as c:
        yield c


def test_search_ok_has_old_and_new_keys(client):
    r = client.get("/api/v1/search?site=fake&query=q")
    assert r.status_code == 200
    assert r.json().keys() >= {
        "data", "total", "current_page", "total_pages", "dropped_without_link", "time", "sites", "duplicates_merged",
    }
    assert r.json()["sites"] == {"fake": "ok"}


def test_published_ends_in_z(client):
    assert client.get("/api/v1/search?site=fake&query=q").json()["data"][0]["published"] == "2024-01-02T03:04:05Z"


@pytest.mark.parametrize("url,status,body", [
    ("/api/v1/search?site=nope&query=q", 404, {"error": "Selected site not available: nope", "supported_sites": ...}),
    ("/api/v1/search?site=,&query=q", 404, {"error": "No site given."}),
    ("/api/v1/search?site=zooqle&query=q", 410,
     {"error": "zooqle is deprecated: site is down (Cloudflare 522: origin unreachable)"}),
    ("/api/v1/category?site=fake&query=q&category=tv", 404,
     {"error": "Category 'tv' is not available for fake.", "available_categories": ["movies"]}),
    ("/api/v1/category?site=fake&query=q&category=", 404,
     {"error": "Category '' is not available for fake.", "available_categories": ["movies"]}),
    ("/api/v1/search_url?url=https://example.com/x", 400,
     {"error": "URL is not on a supported site.", "supported_sites": ...}),
    ("/api/v1/search_url?url=https://fake.example/x&site=fake2", 400, {"error": "URL belongs to fake, not fake2."}),
])
def test_error_statuses(client, url, status, body):
    r = client.get(url)
    assert r.status_code == status
    got = r.json()
    assert got.keys() == body.keys()
    for key, want in body.items():
        if want is not ...:
            assert got[key] == want
    if "supported_sites" in got:
        assert "fake" in got["supported_sites"]


def test_unavailable_is_503(client):
    FakeSite.fail = True
    r = client.get("/api/v1/search?site=fake&query=q")
    assert r.status_code == 503
    assert r.json() == {"error": "Couldn't get results from fake: the site is blocked, down, timed out "
                                 "or has changed its layout. Try again later."}


def test_scraper_crash_is_503(client, monkeypatch):
    async def boom(*a):
        raise ValueError("layout changed")
    monkeypatch.setattr(FakeSite, "search", boom)
    assert client.get("/api/v1/search?site=fake&query=q").status_code == 503


def test_empty_is_404(client):
    FakeSite.rows = []
    r = client.get("/api/v1/search?site=fake&query=q")
    assert (r.status_code, r.json()) == (404, {"error": "Result not found."})


def test_empty_multi_site_lists_sites(client):
    FakeSite.rows = []
    r = client.get("/api/v1/search?site=fake,fake2&query=q")
    assert (r.status_code, r.json()) == (404, {"error": "Result not found.", "sites": {"fake": "no results", "fake2": "no results"}})
    r = client.get("/api/v1/all/search?query=q")
    assert r.status_code == 404 and r.json()["sites"]["fake"] == "no results"


def test_duplicate_site_names_are_one_site(client):
    FakeSite.rows = []
    assert client.get("/api/v1/search?site=fake,FAKE&query=q").json() == {"error": "Result not found."}


def test_all_search_reports_sites(client):
    r = client.get("/api/v1/all/search?query=q")
    assert r.status_code == 200
    assert r.json()["sites"]["fake"] == "ok"


@pytest.mark.parametrize("url", [
    "/api/v1/trending?site=fake", "/api/v1/recent?site=fake", "/api/v1/category?site=fake&query=q&category=movies",
    "/api/v1/all/trending", "/api/v1/all/recent", "/api/v1/search_url?url=https://fake.example/x",
])
def test_other_routes(client, url):
    r = client.get(url)
    assert r.status_code == 200
    assert r.json()["data"][0]["name"] == "Some Movie"


def test_sites(client):
    body = client.get("/api/v1/sites").json()
    assert body.keys() == {"supported_sites", "deprecated_sites", "status"}
    assert "fake" in body["supported_sites"] and "zooqle" in body["deprecated_sites"]
    assert body["status"]["fake"] == {"url": "https://fake.example", "status": "ok"}
    assert client.get("/api/v1/sites/config").status_code == 200


def test_api_key(monkeypatch, client):
    monkeypatch.setenv("PYTORRENT_API_KEY", "secret")
    for headers in ({}, {"x-api-key": "wrong"}, {"x-api-key": "sécret".encode()}):
        r = client.get("/api/v1/search?site=fake&query=q", headers=headers)
        assert r.status_code == 403 and r.json() == {"detail": "Access forbidden: Incorrect credentials."}
    assert client.get("/api/v1/search?site=fake&query=q", headers={"x-api-key": "secret"}).status_code == 200
    monkeypatch.delenv("PYTORRENT_API_KEY")
    assert client.get("/api/v1/search?site=fake&query=q").status_code == 200


def test_home_redirects_without_readme(client, tmp_path, monkeypatch):  # Review Focus 4
    monkeypatch.chdir(tmp_path)
    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/docs"


def test_home_serves_readme(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "README.md").write_text("# hello")
    assert client.get("/").text == "# hello"


def test_health_reports_version(client):
    assert client.get("/health").json()["version"] == "v" + torrent_api.__version__


def test_without_lifespan_fails_loudly(fake_sites):
    app = create_app(Settings(cache=None))  # no `with` below: the lifespan never runs
    with pytest.raises(RuntimeError, match="lifespan didn't run"):
        TestClient(app).get("/api/v1/search?site=fake&query=q")
    assert TestClient(app, raise_server_exceptions=False).get("/api/v1/search?site=fake&query=q").status_code == 500
    assert not FakeSite.calls


def test_lifespan_uses_given_settings(fake_sites):
    FakeSite.rows = [ROW]
    settings = Settings(cache=None, site_timeout=7)
    with TestClient(create_app(settings)) as c:
        c.get("/api/v1/search?site=fake&query=q")
    assert FakeSite.seen == [settings]


def test_lifespan_reads_env_when_no_settings(fake_sites, monkeypatch):
    monkeypatch.setenv("CACHE_BACKEND", "none")
    monkeypatch.setenv("FLARESOLVERR_URL", "http://solver:8191/")
    FakeSite.rows = [ROW]
    with TestClient(create_app()) as c:
        c.get("/api/v1/search?site=fake&query=q")
    assert FakeSite.seen[0].flaresolverr_url == "http://solver:8191"


def test_importing_the_app_reads_no_env(tmp_path):
    from test_import_hygiene import CODE
    code = CODE.replace("import torrent_api\n", "import torrent_api.server.app\nimport main\n")
    root = __import__("pathlib").Path(__file__).parents[1]
    out = subprocess.run([sys.executable, "-c", code], cwd=root, capture_output=True, text=True, check=True)
    got = json.loads(out.stdout)
    assert (got["env"], got["handlers"]) == ([], 0), out.stderr
