import pytest

from conftest import FakeSite, FakeSite2
from torrent_api._core.registry import all_sites, resolve
from torrent_api._core.results import lookup, run, site_list
from torrent_api.exceptions import InvalidUrl, SiteRetired, SiteUnavailable, UnknownSite, UnsupportedFeature
from torrent_api.models import SearchResult

HASH = "A" * 40
ROW = {"name": "Some Movie ITA 1080p", "magnet": f"magnet:?xt=urn:btih:{HASH}", "seeders": "5",
       "size": "1 GB", "uploader": "Bob"}
OTHER = {"name": "Other Movie", "magnet": "magnet:?xt=urn:btih:" + "B" * 40, "seeders": "9", "uploader": "Ann"}
ROW_WITHOUT_LINK = {"name": "no link"}


async def test_single_site_ok(fake_sites):
    FakeSite.rows = [ROW]
    r = await run("fake", "search", ("Q",))
    assert isinstance(r, SearchResult)
    assert r.total == 1 and r.sites == {"fake": "ok"} and r.duplicates_merged == 0
    assert r.data[0].seeders == 5
    assert FakeSite.calls == [("search", ("q", 1, 50))]  # query lowercased, no limit means the site's max


async def test_single_site_empty_is_not_an_error(fake_sites):
    FakeSite.rows = []
    r = await run("fake", "search", ("q",))
    assert r.data == [] and r.sites == {"fake": "no results"}


async def test_single_site_unavailable(fake_sites):
    FakeSite.fail = True
    with pytest.raises(SiteUnavailable, match="Couldn't get results from fake"):
        await run("fake", "search", ("q",))


async def test_all_rows_dropped_is_unavailable(fake_sites):
    FakeSite.rows = [ROW_WITHOUT_LINK]
    with pytest.raises(SiteUnavailable) as e:
        await run("fake", "search", ("q",))
    assert e.value.dropped_without_link == 1


async def test_bad_row_is_dropped_not_the_page(fake_sites):
    FakeSite.rows = [ROW, {**OTHER, "poster": ["not", "a", "string"]}]
    r = await run("fake", "search", ("q",))
    assert [t.name for t in r.data] == [ROW["name"]] and r.total == 1


async def test_unsupported_category(fake_sites):
    with pytest.raises(UnsupportedFeature, match="Category 'tv' is not available for fake.") as e:
        await run("fake", "search_by_category", ("q", "TV"), category="TV")
    assert e.value.categories == ["movies"]


async def test_unsupported_feature_on_a_real_site():
    with pytest.raises(UnsupportedFeature, match="Trending is not available for libgen."):
        await run("libgen", "trending", (None,))


async def test_category_is_lowercased(fake_sites):
    FakeSite.rows = [ROW]
    await run("fake", "search_by_category", ("Q", "Movies"), category="Movies", limit=500)
    assert FakeSite.calls == [("search_by_category", ("q", "movies", 1, 50))]


async def test_multi_site_merges_and_reports(fake_sites):
    FakeSite.rows = [ROW]
    r = await run("fake,fake2", "search", ("q",))
    assert r.total == 1 and r.duplicates_merged == 1
    assert r.data[0].found_on == ["fake", "fake2"]
    assert r.sites == {"fake": "ok", "fake2": "ok"}


async def test_multi_site_failure_is_reported_not_raised(fake_sites, monkeypatch):
    FakeSite.rows = [ROW]
    monkeypatch.setattr(FakeSite2, "fail", True)
    r = await run(["fake", "fake2"], "search", ("q",))
    assert r.total == 1 and r.sites == {"fake": "ok", "fake2": "blocked or down"}


async def test_multi_site_all_failing_is_empty_not_raised(fake_sites):
    FakeSite.fail = True
    r = await run("fake,fake2", "search", ("q",))
    assert r.data == [] and r.sites == {"fake": "blocked or down", "fake2": "blocked or down"}


async def test_multi_site_unsupported_is_reported(fake_sites):
    FakeSite.rows = [ROW]
    r = await run("fake,libgen", "trending", (None,))
    assert r.total == 1 and r.sites == {"libgen": "not supported", "fake": "ok"}


async def test_uploader_and_language_filters(fake_sites):
    FakeSite.rows = [ROW, OTHER]
    assert [t.name for t in (await run("fake", "search", ("q",), uploader="BOB")).data] == [ROW["name"]]
    assert [t.name for t in (await run("fake", "search", ("q",), language="italian")).data] == [ROW["name"]]
    r = await run("fake,fake2", "search", ("q",), uploader="ann")
    assert [t.name for t in r.data] == [OTHER["name"]] and r.total == 1


async def test_cache_does_not_leak_between_tests_part1(fake_sites):
    FakeSite.rows = [ROW]
    assert (await run("fake", "search", ("leak",))).total == 1


async def test_cache_does_not_leak_between_tests_part2(fake_sites):
    FakeSite.rows = []
    assert (await run("fake", "search", ("leak",))).total == 0


@pytest.mark.parametrize("given,expected", [
    ("fake", ["fake"]),
    ("fake,fake2", ["fake", "fake2"]),
    (" fake , FAKE2 ", ["fake", "fake2"]),  # Review Focus 5
    (["fake", "Fake2"], ["fake", "fake2"]),
    (["fake", "fake"], ["fake"]),
    ("fake,fake", ["fake"]),
    ("yts,1337x", ["yts", "1337x"]),
])
def test_site_argument_is_cleaned(fake_sites, given, expected):
    assert resolve(given, "search", None) == (expected, {})


def test_none_means_every_supporting_site(fake_sites):
    sites, skipped = resolve(None, "trending", None)
    assert skipped == {} and "fake" in sites and "libgen" not in sites
    assert resolve(None, "search", None)[0] == list(all_sites)


@pytest.mark.parametrize("given", ["", [], " , "])
def test_empty_site_argument(given):
    with pytest.raises(UnknownSite, match="^No site given.$"):
        resolve(given, "search", None)


def test_unknown_site():
    with pytest.raises(UnknownSite, match="^Selected site not available: nope$") as e:
        resolve("yts,Nope", "search", None)
    assert "yts" in e.value.supported


@pytest.mark.parametrize("given", ["zooqle", "yts,zooqle", ["ZOOQLE"]])
def test_retired_site(given):
    with pytest.raises(SiteRetired, match="^zooqle is deprecated: "):
        resolve(given, "search", None)


async def test_lookup_rejects_other_hosts():
    with pytest.raises(InvalidUrl, match="URL is not on a supported site."):
        await lookup("https://example.com/x")
    with pytest.raises(InvalidUrl):
        await lookup("ftp://fake.example/x")


async def test_lookup(fake_sites, monkeypatch):
    FakeSite.rows = [ROW]
    r = await lookup("http://www.fake.example/t/1#top")
    assert r.total == 1 and r.sites == {"fake": "ok"}
    assert FakeSite.calls == [("get_torrent_by_url", ("https://www.fake.example/t/1",))]
    with pytest.raises(InvalidUrl, match="^URL belongs to fake, not fake2.$"):
        await lookup("https://fake.example/t/1", site="FAKE2")
    with pytest.raises(SiteRetired):
        await lookup("https://fake.example/t/1", site="zooqle")
    monkeypatch.setattr(FakeSite, "fail", True)
    with pytest.raises(SiteUnavailable):
        await lookup("https://fake.example/t/2")


async def test_site_list(fake_sites):
    info = {s.name: s for s in await site_list()}
    assert info["fake"].status == "ok" and info["fake"].url == "https://fake.example" and info["fake"].url_lookup
    assert info["1337x"].status == "needs FLARESOLVERR_URL" and info["1337x"].cloudflare
    assert not info["libgen"].trending and info["yts"].mirrors


async def test_none_inside_a_list_field_is_removed_not_the_row(fake_sites):
    FakeSite.rows = [{**ROW, "screenshot": [None, "https://img"]}]  # kickass can put None in screenshot
    r = await run("fake", "search", ("q",))
    assert r.data[0].screenshot == ["https://img"]


async def test_multi_site_timeout_and_error_are_reported(fake_sites, monkeypatch):
    import asyncio

    from torrent_api._core.runtime import Runtime, using
    from torrent_api.settings import Settings

    FakeSite.rows = [ROW]

    async def slow(self, *a):
        await asyncio.sleep(5)

    async def boom(self, *a):
        raise KeyError("layout changed")

    monkeypatch.setattr(FakeSite2, "search", slow)
    with using(Runtime(Settings(site_timeout=0.1))):
        r = await run("fake,fake2", "search", ("q",))
    assert r.total == 1 and r.sites == {"fake": "ok", "fake2": "timed out"}
    monkeypatch.setattr(FakeSite2, "search", boom)
    r = await run("fake,fake2", "search", ("q2",))
    assert r.sites == {"fake": "ok", "fake2": "error"}


async def test_multi_site_sums_dropped_without_link(fake_sites):
    FakeSite.rows = [ROW, ROW_WITHOUT_LINK]
    r = await run("fake,fake2", "search", ("q",))
    assert r.dropped_without_link == 2


async def test_repeat_request_is_served_from_cache(fake_sites):
    FakeSite.rows = [ROW]
    await run("fake", "search", ("Q",))
    again = await run("FAKE", "search", ("q",), limit=0)
    assert len(FakeSite.calls) == 1 and again.total == 1


async def test_one_name_in_a_list_is_single_and_none_is_multi(fake_sites, monkeypatch):
    FakeSite.fail = True
    with pytest.raises(SiteUnavailable):  # single: raises
        await run(["fake"], "search", ("q",))
    for name in [n for n in all_sites if n != "fake"]:
        monkeypatch.delitem(all_sites, name)
    r = await run(None, "search", ("q",))  # multi even with one site: reports instead of raising
    assert r.sites == {"fake": "blocked or down"}
