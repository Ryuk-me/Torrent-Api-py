import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from torrent_api._core.normalize import FIELDS, normalize_item
from torrent_api.exceptions import (
    InvalidUrl, SiteRetired, SiteUnavailable, TorrentApiError, UnknownSite, UnsupportedFeature,
)
from torrent_api.models import SearchResult, SiteInfo, Torrent

NOW = datetime(2026, 12, 10, tzinfo=timezone.utc)
FIXTURES = Path(__file__).parent.parent / "response-fixtures"


def test_torrent_fields_match_normalizer():
    assert tuple(Torrent.model_fields) == FIELDS


def test_torrent_from_normalized_row_and_json_roundtrip():
    row = normalize_item({"name": "Ubuntu 24.04", "magnet": "magnet:?xt=urn:btih:" + "a" * 40,
                          "size": "1.5 GB", "seeders": "1,204", "date": "2026-11-13 19:45"}, "fake", NOW)
    t = Torrent.model_validate(row)
    assert t.seeders == 1204 and t.size_bytes == int(1.5 * 1024**3) and t.hash == "A" * 40
    dumped = t.model_dump(mode="json")
    assert dumped["published"] == "2026-11-13T19:45:00Z"
    assert dumped == {**row, "published": "2026-11-13T19:45:00Z"}


def test_odd_values_do_not_reject_the_row():
    assert Torrent.model_validate({"name": "x", "seeders": None, "unknown_key": 1, "screenshot": None}).name == "x"


@pytest.mark.skipif(not FIXTURES.is_dir(), reason="response-fixtures/ is not checked in")
@pytest.mark.parametrize("path", sorted(FIXTURES.glob("*.json")) if FIXTURES.is_dir() else [], ids=lambda p: p.stem)
def test_captured_responses_roundtrip(path):
    resp = json.loads(path.read_text()).get("response")
    if not isinstance(resp, dict) or "data" not in resp:
        pytest.skip("not a result response")
    result = SearchResult.model_validate(resp)
    for row, t in zip(resp["data"], result.data):
        expected = {**row, "published": row["published"] and row["published"].replace("+00:00", "Z")}
        assert t.model_dump(mode="json") == expected


def test_search_result_defaults():
    r = SearchResult()
    assert (r.data, r.total, r.sites, r.duplicates_merged, r.current_page) == ([], 0, {}, 0, None)


def test_site_info_status_is_checked():
    info = dict(name="x", url="https://x", mirrors=[], categories=[], limit=50, search_by_category=True,
                trending=True, trending_category=False, recent=True, recent_category=False,
                url_lookup=True, cloudflare=False)
    assert SiteInfo(**info, status="ok").status == "ok"
    with pytest.raises(ValueError):
        SiteInfo(**info, status="unknown")


def test_exceptions_are_value_errors_where_arguments_are_wrong():
    assert issubclass(UnknownSite, ValueError) and issubclass(UnsupportedFeature, ValueError)
    assert issubclass(InvalidUrl, ValueError) and not issubclass(SiteUnavailable, ValueError)
    for cls in (UnknownSite, SiteRetired, UnsupportedFeature, SiteUnavailable, InvalidUrl):
        assert issubclass(cls, TorrentApiError)


def test_exception_messages_match_todays_errors():
    e = UnknownSite("foo", ["1337x"])
    assert str(e) == "Selected site not available: foo" and e.site == "foo" and e.supported == ["1337x"]
    assert str(UnknownSite("", ["1337x"])) == "No site given."
    e = SiteRetired("zooqle", "shut down")
    assert str(e) == "zooqle is deprecated: shut down" and e.reason == "shut down"
    e = UnsupportedFeature("Trending is not available for x.", "x", ["movies"])
    assert str(e) == "Trending is not available for x." and e.site == "x" and e.categories == ["movies"]
    assert str(SiteUnavailable("x")) == (
        "Couldn't get results from x: the site is blocked, down, timed out "
        "or has changed its layout. Try again later.")
    assert str(SiteUnavailable("x", dropped_without_link=3)) == (
        "x listed 3 results, but none of their magnet links could be fetched. Try again later.")
    e = InvalidUrl("URL is not on a supported site.", ["1337x"])
    assert str(e) == "URL is not on a supported site." and e.supported == ["1337x"]


def test_numbers_where_text_is_expected_are_kept_as_text():
    assert Torrent.model_validate({"category": 5, "uploader": 123}).category == "5"


def test_published_is_always_utc_z():
    from torrent_api.models import Torrent as T

    assert T(published="2026-11-13T21:45:00+02:00").model_dump(mode="json")["published"] == "2026-11-13T19:45:00Z"
    assert T(published="2026-11-13T19:45:00").model_dump(mode="json")["published"] == "2026-11-13T19:45:00Z"


def test_missing_time_is_zero_not_a_validation_error():
    from torrent_api._core.normalize import normalize
    from torrent_api.models import SearchResult as SR

    assert SR.model_validate(normalize({"data": []}, "ext")).time == 0


def test_exceptions_survive_pickle():
    import pickle

    from torrent_api.exceptions import InvalidUrl, SiteRetired, SiteUnavailable, UnknownSite, UnsupportedFeature

    for e in (
        UnknownSite("x", ["yts"]),
        UnknownSite("", []),
        SiteRetired("zooqle", "gone"),
        UnsupportedFeature("Trending is not available for x.", "x", ["movies"]),
        SiteUnavailable("x"),
        SiteUnavailable("x", 3),
        InvalidUrl("URL is not on a supported site.", ["yts"]),
    ):
        back = pickle.loads(pickle.dumps(e))
        assert type(back) is type(e) and str(back) == str(e) and vars(back) == vars(e)
