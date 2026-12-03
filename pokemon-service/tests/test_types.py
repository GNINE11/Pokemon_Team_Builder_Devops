import httpx
import pytest

pytestmark = pytest.mark.anyio


@pytest.fixture
def fire_payload():
    return {
        "name": "fire",
        "damage_relations": {
            "double_damage_from": [{"name": "ground"}, {"name": "rock"}, {"name": "water"}],
            "half_damage_from": [
                {"name": name} for name in ["bug", "fairy", "fire", "grass", "ice", "steel"]
            ],
            "no_damage_from": [],
            "double_damage_to": [{"name": "grass"}],
        },
    }


async def test_list_all_types_and_cache(mock_api):
    offsets = []

    def pokeapi(request):
        assert request.url.path == "/api/v2/type/"
        offset = int(request.url.params["offset"])
        offsets.append(offset)
        name = ["normal", "fire"][offset]
        return httpx.Response(200, json={"count": 2, "results": [{"name": name, "url": "/"}]})

    async with mock_api(pokeapi) as client:
        response = await client.get("/api/types")
        cached = await client.get("/api/types")

    assert response.status_code == cached.status_code == 200
    assert (
        response.json()
        == cached.json()
        == {
            "count": 2,
            "results": [{"name": "normal"}, {"name": "fire"}],
        }
    )
    assert offsets == [0, 1]


@pytest.mark.parametrize("type_name", ["fire", "6"])
async def test_damage_relations_and_independent_resource_keys(
    mock_api, charizard_payload, fire_payload, type_name
):
    paths = []

    def pokeapi(request):
        paths.append(request.url.path)
        if request.url.path == "/api/v2/pokemon/6/":
            return httpx.Response(200, json=charizard_payload)
        assert request.url.path == f"/api/v2/type/{type_name}/"
        return httpx.Response(200, json=fire_payload)

    async with mock_api(pokeapi) as client:
        assert (await client.get("/api/pokemon/6")).status_code == 200
        response = await client.get(f"/api/types/{type_name}")
        cached = await client.get(f"/api/types/{type_name}")

    assert response.status_code == cached.status_code == 200
    assert (
        response.json()
        == cached.json()
        == {
            "name": "fire",
            "damage_relations": {
                "double_damage_from": ["ground", "rock", "water"],
                "half_damage_from": ["bug", "fairy", "fire", "grass", "ice", "steel"],
                "no_damage_from": [],
            },
        }
    )
    assert paths == ["/api/v2/pokemon/6/", f"/api/v2/type/{type_name}/"]


async def test_unknown_type(mock_api):
    async with mock_api(lambda _: httpx.Response(404)) as client:
        response = await client.get("/api/types/nonexistent")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "TYPE_NOT_FOUND", "message": "Tipo não encontrado."}
    }
