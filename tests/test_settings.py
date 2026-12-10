import pytest

from torrent_api.settings import Settings


def test_from_env_matches_server_defaults(monkeypatch):
    for k in ("CACHE_BACKEND", "REDIS_URL", "FLARESOLVERR_URL", "HTTP_PROXY", "CLEARANCE_TTL",
              "CACHE_SQLITE_PATH", "CACHE_TTL", "DOWN_TTL", "DOWN_TTL_MAX"):
        monkeypatch.delenv(k, raising=False)
    s = Settings.from_env()
    assert (s.cache, s.cache_ttl, s.down_ttl, s.down_ttl_max, s.clearance_ttl) == ("sqlite", 600, 300, 86400, 1800)
    assert s.flaresolverr_url is None and s.http_proxy is None and s.sqlite_path is None


def test_from_env_reads_variables(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://x:6379/0")
    monkeypatch.setenv("FLARESOLVERR_URL", "http://fs:8191/")
    monkeypatch.setenv("CACHE_BACKEND", "none")
    s = Settings.from_env()
    assert s.cache is None and s.flaresolverr_url == "http://fs:8191" and s.redis_url == "redis://x:6379/0"


def test_from_env_picks_redis_when_redis_url_is_set(monkeypatch):
    monkeypatch.delenv("CACHE_BACKEND", raising=False)
    monkeypatch.setenv("REDIS_URL", "redis://x:6379/0")
    monkeypatch.setenv("DOWN_TTL", "7")
    s = Settings.from_env()
    assert s.cache == "redis" and s.down_ttl == 7


def test_from_env_rejects_unknown_backend(monkeypatch):
    monkeypatch.setenv("CACHE_BACKEND", "mongo")
    with pytest.raises(RuntimeError, match="Unknown CACHE_BACKEND"):
        Settings.from_env()


def test_plain_settings_ignore_environment(monkeypatch):
    monkeypatch.setenv("FLARESOLVERR_URL", "http://fs:8191")
    monkeypatch.setenv("CACHE_BACKEND", "sqlite")
    assert Settings().flaresolverr_url is None and Settings().cache == "memory"
