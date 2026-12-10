import pytest

import torrent_api

pytestmark = pytest.mark.live


def test_live_search():
    r = torrent_api.search("ubuntu", site="therarbg", limit=3)
    assert len(r.data) == 3
    assert all(t.magnet and t.magnet.startswith("magnet:?xt=urn:btih:") for t in r.data)
