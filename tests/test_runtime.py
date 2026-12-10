import asyncio

from torrent_api._core.cache import cache_get, cache_set, is_down, mark_down
from torrent_api._core.runtime import Runtime, current, using
from torrent_api.settings import Settings


async def test_memory_store_expires():
    with using(Runtime(Settings())):
        await cache_set("k", "v", 1)
        assert await cache_get("k") == "v"
        await asyncio.sleep(1.1)
        assert await cache_get("k") is None


async def test_no_store_when_cache_is_off():
    rt = Runtime(Settings(cache=None))
    assert rt.store is None
    with using(rt):
        await cache_set("k", "v", 60)
        assert await cache_get("k") is None


async def test_backoff_uses_runtime_settings():
    with using(Runtime(Settings(down_ttl=10))):
        assert await mark_down("https://a.example/x") == 10
        assert await mark_down("https://a.example/y") == 20
        assert await is_down("https://a.example/z")


async def test_concurrent_runtimes_do_not_leak():  # Review Focus 2
    a, b = Runtime(Settings(flaresolverr_url="http://a")), Runtime(Settings(flaresolverr_url="http://b"))

    async def seen(rt):
        with using(rt):
            await asyncio.sleep(0.01)
            return (await asyncio.gather(asyncio.sleep(0, result=current().settings.flaresolverr_url)))[0]

    assert await asyncio.gather(seen(a), seen(b)) == ["http://a", "http://b"]


def test_runtime_survives_a_new_event_loop():  # Review Focus 3
    rt = Runtime(Settings())
    s1 = asyncio.run(rt.session())
    s2 = asyncio.run(rt.session())
    assert s2 is not s1 and not s2.closed and s1.closed  # the old loop's session is closed, not abandoned
    asyncio.run(rt.aclose())


def test_ext_magnet_slots_work_across_event_loops():
    from torrent_api._sites.ext import _magnet_slots

    async def contend():
        sem = _magnet_slots()

        async def hold():
            async with sem:
                await asyncio.sleep(0.001)

        await asyncio.gather(*(hold() for _ in range(8)))

    asyncio.run(contend())
    asyncio.run(contend())  # raised "bound to a different event loop" with a module-level semaphore
