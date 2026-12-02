import httpx
import pytest
from app.cache import memory_cache
from app.cache.memory_cache import MemoryCache


def test_cache_evicts_least_recently_used():
    cache = MemoryCache[int]()
    for index in range(500):
        cache.set(str(index), index)

    assert cache.get("0") == 0
    cache.set("500", 500)

    assert cache.get("1") is None
    assert cache.get("0") == 0
    assert cache.get("500") == 500
    assert all(cache.get(str(index)) == index for index in range(2, 500))


def test_cache_prefers_removing_expired_entries(monkeypatch):
    now = 0
    monkeypatch.setattr(memory_cache, "monotonic", lambda: now)
    cache = MemoryCache[int](ttl_seconds=10, max_entries=2)

    cache.set("expired", 1)
    now = 5
    cache.set("valid", 2)
    assert cache.get("expired") == 1
    now = 10
    cache.set("new", 3)

    assert cache.get("expired") is None
    assert cache.get("valid") == 2
    assert cache.get("new") == 3


@pytest.mark.anyio
async def test_pokemon_cache_expires_after_six_hours(mock_api, monkeypatch, charizard_payload):
    now = 0
    calls = 0
    monkeypatch.setattr(memory_cache, "monotonic", lambda: now)

    def pokeapi(request):
        nonlocal calls
        calls += 1
        assert request.url.path == "/api/v2/pokemon/charizard/"
        return httpx.Response(200, json=charizard_payload)

    async with mock_api(pokeapi) as client:
        first = await client.get("/api/pokemon/charizard")
        now = 21_599
        cached = await client.get("/api/pokemon/CHARIZARD")
        assert first.status_code == cached.status_code == 200
        assert cached.json() == first.json()
        assert calls == 1

        now = 21_600
        renewed = await client.get("/api/pokemon/charizard")
        assert renewed.status_code == 200
        assert renewed.json() == first.json()
        assert calls == 2
