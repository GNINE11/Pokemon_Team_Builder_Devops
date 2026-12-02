import httpx
import pytest

pytestmark = pytest.mark.anyio


@pytest.mark.parametrize("identifier, upstream", [("Charizard", "charizard"), ("6", "6")])
async def test_pokemon_details(mock_api, charizard, charizard_payload, identifier, upstream):
    def pokeapi(request):
        assert request.url.path == f"/api/v2/pokemon/{upstream}/"
        return httpx.Response(200, json=charizard_payload)

    async with mock_api(pokeapi) as client:
        response = await client.get(f"/api/pokemon/{identifier}")

    assert response.status_code == 200
    assert response.json() == charizard


async def test_unknown_pokemon(mock_api):
    async with mock_api(lambda _: httpx.Response(404)) as client:
        response = await client.get("/api/pokemon/unknown")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "POKEMON_NOT_FOUND", "message": "Pokémon não encontrado."}
    }


@pytest.mark.parametrize("query, limit, offset", [("", 20, 0), ("?limit=1&offset=5", 1, 5)])
async def test_paged_pokemon_and_cache(mock_api, query, limit, offset):
    requests = []

    def pokeapi(request):
        requests.append(request.url)
        assert request.url.path == "/api/v2/pokemon/"
        assert dict(request.url.params) == {"limit": str(limit), "offset": str(offset)}
        return httpx.Response(
            200,
            json={
                "count": 1350,
                "next": "https://pokeapi.test/api/v2/pokemon/?offset=6",
                "results": [{"name": "charizard", "url": "https://pokeapi.test/pokemon/6/"}],
            },
        )

    async with mock_api(pokeapi) as client:
        response = await client.get(f"/api/pokemon{query}")
        cached = await client.get(f"/api/pokemon?limit={limit}&offset={offset}")

    assert response.status_code == cached.status_code == 200
    assert (
        response.json()
        == cached.json()
        == {
            "count": 1350,
            "limit": limit,
            "offset": offset,
            "results": [{"id": 6, "name": "charizard"}],
        }
    )
    assert len(requests) == 1


@pytest.mark.parametrize("query", ["limit=0", "limit=101", "offset=-1", "limit=bad"])
async def test_invalid_pagination(mock_api, query):
    def pokeapi(_request):
        pytest.fail("Invalid requests must not reach PokéAPI")

    async with mock_api(pokeapi) as client:
        response = await client.get(f"/api/pokemon?{query}")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_incomplete_stats(mock_api, charizard_payload):
    charizard_payload["stats"].pop()
    async with mock_api(lambda _: httpx.Response(200, json=charizard_payload)) as client:
        response = await client.get("/api/pokemon/6")

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "POKEAPI_ERROR"


async def test_list_rejects_invalid_resource_url(mock_api):
    upstream = {"count": 1, "results": [{"name": "charizard", "url": "/pokemon/invalid/"}]}
    async with mock_api(lambda _: httpx.Response(200, json=upstream)) as client:
        response = await client.get("/api/pokemon")

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "POKEAPI_ERROR"
