from contextlib import AsyncExitStack, asynccontextmanager
from functools import partial

import httpx
import pytest
from app import main


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def mock_api(monkeypatch):
    @asynccontextmanager
    async def create_client(handler, *, initialized=True):
        monkeypatch.setenv("POKEAPI_BASE_URL", "https://pokeapi.test/api/v2")
        monkeypatch.setenv("POKEAPI_TIMEOUT_SECONDS", "1.5")
        monkeypatch.setenv("CACHE_TTL_SECONDS", "21600")
        monkeypatch.setattr(
            main,
            "AsyncClient",
            partial(httpx.AsyncClient, transport=httpx.MockTransport(handler)),
        )
        async with AsyncExitStack() as stack:
            if initialized:
                await stack.enter_async_context(main.app.router.lifespan_context(main.app))
            yield await stack.enter_async_context(
                httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=main.app), base_url="http://testserver"
                )
            )

    return create_client


@pytest.fixture
def charizard():
    return {
        "id": 6,
        "name": "charizard",
        "height": 17,
        "weight": 905,
        "types": ["fire", "flying"],
        "abilities": ["blaze", "solar-power"],
        "stats": {
            "hp": 78,
            "attack": 84,
            "defense": 78,
            "special_attack": 109,
            "special_defense": 85,
            "speed": 100,
        },
    }


@pytest.fixture
def charizard_payload(charizard):
    return {
        **charizard,
        "types": [{"type": {"name": name}} for name in charizard["types"]],
        "abilities": [{"ability": {"name": name}} for name in charizard["abilities"]],
        "stats": [
            {"stat": {"name": name.replace("_", "-")}, "base_stat": value}
            for name, value in charizard["stats"].items()
        ],
        "sprites": {"front_default": "https://example.test/charizard.png"},
    }
