import sys

import pytest

from torrent_api import cli


@pytest.mark.parametrize("missing", ["uvicorn", "fastapi"])
def test_cli_without_server_extra(monkeypatch, capsys, missing):
    monkeypatch.setitem(sys.modules, missing, None)  # makes `import <missing>` fail
    assert cli.main(["serve"]) == 1
    assert 'pip install "torrent-api-py[server]"' in capsys.readouterr().err


def test_serve_runs_uvicorn(monkeypatch):
    import uvicorn
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: calls.append((app, kw)))
    assert cli.main(["serve", "--host", "127.0.0.1", "--port", "9000", "--workers", "2"]) == 0
    assert calls == [("torrent_api.server.app:app", {"host": "127.0.0.1", "port": 9000, "workers": 2})]


def test_serve_defaults(monkeypatch):
    import uvicorn
    calls = []
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: calls.append(kw))
    cli.main(["serve"])
    assert calls == [{"host": "0.0.0.0", "port": 8009, "workers": 1}]


def test_no_command_is_a_usage_error():
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code == 2


def test_serve_help_mentions_the_server_extra(capsys):
    import pytest as _pytest

    from torrent_api.cli import HINT, main

    with _pytest.raises(SystemExit):
        main(["serve", "--help"])
    assert " ".join(HINT.split()) in " ".join(capsys.readouterr().out.split())
