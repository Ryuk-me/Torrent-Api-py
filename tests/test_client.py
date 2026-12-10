import asyncio
import logging

import pytest

import torrent_api
from conftest import FakeSite
from torrent_api import AsyncClient, Client, Settings, SiteUnavailable, UnknownSite
from torrent_api import client as client_module

ROW = {"name": "Some Movie", "magnet": "magnet:?xt=urn:btih:" + "A" * 40, "seeders": "5"}


@pytest.fixture
def rows(fake_sites):
    FakeSite.rows = [ROW]
    return FakeSite


async def test_async_client_search(rows):
    async with AsyncClient() as c:
        r = await c.search("q", site="fake")
    assert r.total == 1 and r.sites == {"fake": "ok"}


async def test_async_client_uses_its_own_settings(rows):
    async with AsyncClient(Settings(flaresolverr_url="http://a")) as c:
        await c.search("q", site="fake")
    assert FakeSite.seen[-1].flaresolverr_url == "http://a"


async def test_concurrent_clients_see_their_own_settings(rows):  # Review Focus 2, through the client
    a, b = AsyncClient(Settings(flaresolverr_url="http://a")), AsyncClient(Settings(flaresolverr_url="http://b"))
    await asyncio.gather(*(c.search(f"{n}{i}", site="fake") for i in range(3) for n, c in (("a", a), ("b", b))))
    got = {args[0]: s.flaresolverr_url for (_, args), s in zip(FakeSite.calls, FakeSite.seen)}
    assert got == {f"{n}{i}": f"http://{n}" for i in range(3) for n in "ab"}
    await a.close()
    await b.close()


def test_concurrent_sync_clients_see_their_own_settings(rows):
    from concurrent.futures import ThreadPoolExecutor

    with Client(Settings(flaresolverr_url="http://a")) as a, Client(Settings(flaresolverr_url="http://b")) as b:
        def call(i):
            c = (a, b)[i % 2]
            c.search(f"q{i}", site="fake")
            return i

        with ThreadPoolExecutor(8) as pool:
            list(pool.map(call, range(16)))
    got = {args[0]: s.flaresolverr_url for (_, args), s in zip(FakeSite.calls, FakeSite.seen)}
    assert got == {f"q{i}": ("http://a", "http://b")[i % 2] for i in range(16)}


def test_async_client_across_two_event_loops(rows):  # Review Focus 3
    c = AsyncClient()
    assert asyncio.run(c.search("q", site="fake")).total == 1
    assert asyncio.run(c.search("q2", site="fake")).total == 1
    asyncio.run(c.close())


def test_sync_client(rows):
    with Client() as c:
        assert c.search("q", site="fake").total == 1


async def test_sync_client_inside_running_loop(rows):  # Review Focus 1
    with Client() as c:
        assert c.search("q", site="fake").total == 1


def test_module_shortcut(rows):
    assert torrent_api.search("q", site="fake").total == 1


async def test_module_shortcut_inside_running_loop(rows):
    assert torrent_api.search("q", site="fake").total == 1


def test_module_shortcuts_share_one_client(rows):
    torrent_api.trending("fake")
    assert client_module._shared is client_module._shared_client()


@pytest.mark.parametrize("call, expected", [
    (lambda c: c.search("Q", "fake"), ("search", ("q", 1, 50))),
    (lambda c: c.search("Q", "fake", category="Movies", page=2, limit=5),
     ("search_by_category", ("q", "movies", 2, 5))),
    (lambda c: c.trending("fake"), ("trending", (None, 1, 50))),
    (lambda c: c.trending("fake", category="movies"), ("trending", ("movies", 1, 50))),
    (lambda c: c.recent("fake", category="movies", limit=3), ("recent", ("movies", 1, 3))),
    (lambda c: c.get_torrent("https://fake.example/t/1"), ("get_torrent_by_url", ("https://fake.example/t/1",))),
])
def test_calls_route_to_the_scraper_method(rows, call, expected):
    with Client() as c:
        call(c)
    assert FakeSite.calls == [expected]


def test_filters_pass_through(rows):
    FakeSite.rows = [{**ROW, "uploader": "Bob"}]
    with Client() as c:
        assert c.search("q", "fake", uploader="bob").total == 1
        assert c.search("q2", "fake", uploader="ann").total == 0


def test_multi_site_and_sites(rows):  # FakeSite2 returns the same row, so it is merged
    with Client() as c:
        r = c.search("q", ["fake", "fake2"])
        assert r.sites == {"fake": "ok", "fake2": "ok"} and r.duplicates_merged == 1
        names = {s.name for s in c.sites()}
    assert {"fake", "fake2"} <= names


def test_exceptions_reach_the_sync_caller(rows):
    FakeSite.fail = True
    with Client() as c:
        with pytest.raises(SiteUnavailable):
            c.search("q", "fake")
        with pytest.raises(UnknownSite):
            c.search("q", "nope")


@pytest.mark.parametrize("site", [["fake", 1], [None], 5, {"fake": 1}])
def test_bad_site_argument_is_a_type_error(rows, site):
    with Client() as c, pytest.raises(TypeError, match="site must be"):
        c.search("q", site)


def test_scraper_crash_is_site_unavailable(rows, monkeypatch, caplog):
    async def boom(self, *args):
        raise KeyError("layout")

    monkeypatch.setattr(FakeSite, "search", boom)
    with Client() as c, caplog.at_level(logging.ERROR, "torrent_api"):
        with pytest.raises(SiteUnavailable, match="Couldn't get results from fake") as e:
            c.search("q", "fake")
    assert isinstance(e.value.__cause__, KeyError)
    assert "fake search failed" in caplog.text


def test_sync_client_close(rows):
    c = Client()
    c.search("q", "fake")
    thread = c._thread
    assert thread.daemon and thread.is_alive()
    c.close()
    c.close()  # twice is fine
    assert not thread.is_alive()
    with pytest.raises(RuntimeError, match="closed"):
        c.search("q", "fake")


def test_sync_client_closed_before_use():
    c = Client()
    c.close()
    assert c._thread is None
    with pytest.raises(RuntimeError, match="closed"):
        c.sites()


async def test_async_client_close(rows):
    c = AsyncClient()
    await c.search("q", "fake")
    session = await c._runtime.session()  # the fake site makes no requests, so open one to see it closed
    await c.close()
    await c.aclose()  # twice is fine
    assert session.closed
    with pytest.raises(RuntimeError, match="closed"):
        await c.search("q", "fake")


async def test_async_with_closes(rows):
    async with AsyncClient() as c:
        await c.search("q", "fake")
    with pytest.raises(RuntimeError, match="closed"):
        await c.trending("fake")


def test_public_names():
    assert set(torrent_api.__all__) == {
        "AsyncClient", "Client", "Settings",
        "search", "trending", "recent", "get_torrent", "sites",
        "Torrent", "SearchResult", "SiteInfo",
        "TorrentApiError", "UnknownSite", "SiteRetired", "UnsupportedFeature", "SiteUnavailable", "InvalidUrl",
        "__version__",
    }
    assert isinstance(torrent_api.__version__, str) and torrent_api.__version__
