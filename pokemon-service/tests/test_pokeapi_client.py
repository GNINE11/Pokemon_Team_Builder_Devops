import httpx
import pytest

pytestmark = pytest.mark.anyio


async def test_configured_url_and_timeout(mock_api):
    def pokeapi(request):
        assert str(request.url) == "https://pokeapi.test/api/v2/pokemon/6/"
        assert request.extensions["timeout"]["read"] == 1.5
        raise httpx.ReadTimeout("internal upstream detail", request=request)

    async with mock_api(pokeapi) as client:
        response = await client.get("/api/pokemon/6")

    assert response.status_code == 504
    assert response.json() == {
        "error": {"code": "POKEAPI_TIMEOUT", "message": "A PokéAPI excedeu o tempo limite."}
    }


@pytest.mark.parametrize("status_code", [404, 429, 503])
async def test_upstream_error_on_list(mock_api, status_code):
    async with mock_api(lambda _: httpx.Response(status_code, text="internal detail")) as client:
        response = await client.get("/api/pokemon")

    assert response.status_code == 502
    assert response.json() == {
        "error": {"code": "POKEAPI_ERROR", "message": "Não foi possível consultar a PokéAPI."}
    }


@pytest.mark.parametrize("content", [b"invalid JSON", b'{"count":"1","results":[]}'])
async def test_malformed_upstream_payload(mock_api, content):
    async with mock_api(lambda _: httpx.Response(200, content=content)) as client:
        response = await client.get("/api/types")

    assert response.status_code == 502
    assert response.json()["error"]["code"] == "POKEAPI_ERROR"


async def test_pokeapi_outage_does_not_affect_health_or_cache_errors(mock_api, charizard_payload):
    calls = 0

    def pokeapi(request):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise httpx.ConnectError("internal detail", request=request)
        return httpx.Response(200, json=charizard_payload)

    async with mock_api(pokeapi) as client:
        failure = await client.get("/api/pokemon/6")
        live = await client.get("/health/live")
        ready = await client.get("/health/ready")
        assert calls == 1
        recovered = await client.get("/api/pokemon/6")

    assert failure.status_code == 502
    assert live.status_code == ready.status_code == recovered.status_code == 200
    assert live.json() == {"status": "alive"}
    assert ready.json() == {"status": "ready"}
    assert calls == 2


async def test_readiness_requires_startup(mock_api):
    def pokeapi(_request):
        pytest.fail("Health checks must not call PokéAPI")

    async with mock_api(pokeapi, initialized=False) as client:
        assert (await client.get("/health/live")).status_code == 200
        response = await client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "SERVICE_NOT_READY"


async def test_swagger_documents_contracts(mock_api):
    def pokeapi(_request):
        pytest.fail("Serving OpenAPI must not call PokéAPI")

    async with mock_api(pokeapi) as client:
        docs = await client.get("/docs")
        schema = await client.get("/openapi.json")

    assert docs.status_code == schema.status_code == 200
    assert "/openapi.json" in docs.text
    paths = schema.json()["paths"]
    assert set(paths) == {
        "/api/pokemon",
        "/api/pokemon/{identifier}",
        "/api/types",
        "/api/types/{type_name}",
        "/health/live",
        "/health/ready",
    }
    pokemon_list = paths["/api/pokemon"]["get"]
    assert {parameter["name"] for parameter in pokemon_list["parameters"]} == {"limit", "offset"}
    assert set(pokemon_list["responses"]) == {"200", "422", "502", "503", "504"}
    response = paths["/api/types/{type_name}"]["get"]["responses"]["200"]
    assert response["content"]["application/json"]["schema"]["$ref"].endswith("/TypeDetails")
    for path in ("/api/pokemon", "/api/pokemon/{identifier}", "/api/types/{type_name}"):
        response = paths[path]["get"]["responses"]["422"]
        assert response["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorResponse")
