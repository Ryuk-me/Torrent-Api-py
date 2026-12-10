import json
import os
import subprocess
import sys

CODE = r"""
import json, logging, os, sys
read = []
def record(key):  # only reads made by torrent_api itself; aiohttp, yarl and others read their own switches
    f = sys._getframe(2)
    while f and f.f_globals.get("__name__") in ("os", "_collections_abc", "__main__"):
        f = f.f_back
    if f and f.f_globals.get("__name__", "").startswith("torrent_api"):
        read.append(key)
class Recording(type(os.environ)):
    def __getitem__(self, key):
        record(key)
        return super().__getitem__(key)
    def get(self, key, default=None):
        record(key)
        return super().get(key, default)
e = os.environ
os.environ = Recording(e._data, e.encodekey, e.decodekey, e.encodevalue, e.decodevalue)
import torrent_api
heavy = ("fastapi", "starlette", "uvicorn", "gunicorn", "mangum", "torrent_api.server")
print(json.dumps({
    "env": read,
    "handlers": len(logging.getLogger().handlers),
    "modules": sorted(m for m in sys.modules if m.split(".")[0] in heavy or m.startswith("torrent_api.server")),
    "threads": __import__("threading").active_count(),
}))
"""


def _shm():
    return set(os.listdir("/dev/shm")) if os.path.isdir("/dev/shm") else set()


def test_import_has_no_side_effects(tmp_path):
    shm = _shm()
    env = {**os.environ, "TMPDIR": str(tmp_path)}
    out = subprocess.run([sys.executable, "-c", CODE], cwd=tmp_path, env=env, capture_output=True, text=True, check=True)
    got = json.loads(out.stdout)
    assert got == {"env": [], "handlers": 0, "modules": [], "threads": 1}, out.stderr
    assert list(tmp_path.iterdir()) == []
    assert not [n for n in _shm() - shm if "torrent-api" in n]
