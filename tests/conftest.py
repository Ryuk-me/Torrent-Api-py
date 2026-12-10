import pytest

from torrent_api import client
from torrent_api._core import registry
from torrent_api._core.runtime import Runtime, current, set_default
from torrent_api.settings import Settings


@pytest.fixture(autouse=True)
def fresh_runtime():
    """Each test gets its own default runtime, so cached results and down marks don't leak between tests."""
    set_default(Runtime(Settings()))
    yield
    set_default(None)
    if client._shared is not None:  # the module shortcuts' client would otherwise keep its cache across tests
        client._shared.close()
        client._shared = None


class FakeSite:
    """A scraper that returns FakeSite.rows, or None when fail is set. Tests set these class attributes."""

    BASE_URL = "https://fake.example"
    _name = "fake"
    rows: list = []
    fail = False
    seen: list = []  # current().settings at each call
    calls: list = []  # (method, args) of each call

    async def _answer(self, method, *args):
        type(self).seen.append(current().settings)
        type(self).calls.append((method, args))
        return None if self.fail else {"data": [dict(r) for r in self.rows]}

    async def search(self, query, page, limit):
        return await self._answer("search", query, page, limit)

    async def search_by_category(self, query, category, page, limit):
        return await self._answer("search_by_category", query, category, page, limit)

    async def trending(self, category, page, limit):
        return await self._answer("trending", category, page, limit)

    async def recent(self, category, page, limit):
        return await self._answer("recent", category, page, limit)

    async def get_torrent_by_url(self, url):
        return await self._answer("get_torrent_by_url", url)


class FakeSite2(FakeSite):
    BASE_URL = "https://fake2.example"
    _name = "fake2"


def _entry(cls):
    return {
        "website": cls,
        "trending_available": True,
        "trending_category": True,
        "search_by_category": True,
        "recent_available": True,
        "recent_category_available": True,
        "categories": ["movies"],
        "limit": 50,
    }


@pytest.fixture
def fake_sites(monkeypatch):
    for attr, value in {"rows": [], "fail": False, "seen": [], "calls": []}.items():
        monkeypatch.setattr(FakeSite, attr, value)
    monkeypatch.setitem(registry.all_sites, "fake", _entry(FakeSite))
    monkeypatch.setitem(registry.all_sites, "fake2", _entry(FakeSite2))
    return FakeSite
