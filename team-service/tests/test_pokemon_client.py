from __future__ import annotations

import httpx
import pytest
from app.clients.pokemon_client import (
    PokemonClient,
    PokemonNotFoundError,
    PokemonServiceBadGatewayError,
    PokemonServiceUnavailableError,
)


def _build_client(handler) -> PokemonClient:
    http_client = httpx.Client(
        base_url="http://pokemon-service.test",
        transport=httpx.MockTransport(handler),
        timeout=httpx.Timeout(3.0),
    )
    return PokemonClient(
        base_url="http://pokemon-service.test",
        timeout=3.0,
        http_client=http_client,
    )


def test_pokemon_client_get_pokemon_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/pokemon/charizard"
        return httpx.Response(
            200,
            json={
                "id": 6,
                "name": "charizard",
                "height": 17,
                "weight": 905,
                "types": ["fire", "flying"],
                "abilities": ["blaze"],
                "stats": {
                    "hp": 78,
                    "attack": 84,
                    "defense": 78,
                    "special_attack": 109,
                    "special_defense": 85,
                    "speed": 100,
                },
            },
        )

    client = _build_client(handler)
    pokemon = client.get_pokemon("Charizard")
    assert pokemon.id == 6
    assert pokemon.name == "charizard"
    assert pokemon.types == ["fire", "flying"]


def test_pokemon_client_list_types_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/types"
        return httpx.Response(
            200,
            json={
                "count": 2,
                "results": [{"name": "normal"}, {"name": "fire"}],
            },
        )

    client = _build_client(handler)
    types_list = client.list_types()
    assert types_list.count == 2
    assert [item.name for item in types_list.results] == ["normal", "fire"]


def test_pokemon_client_get_type_success() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/types/flying"
        return httpx.Response(
            200,
            json={
                "name": "flying",
                "damage_relations": {
                    "double_damage_from": ["electric", "ice", "rock"],
                    "half_damage_from": ["grass", "fighting", "bug"],
                    "no_damage_from": ["ground"],
                },
            },
        )

    client = _build_client(handler)
    type_data = client.get_type("Flying")
    assert type_data.name == "flying"
    assert type_data.damage_relations.no_damage_from == ["ground"]


def test_pokemon_client_error_mapping() -> None:
    not_found_client = _build_client(lambda _req: httpx.Response(404))
    with pytest.raises(PokemonNotFoundError):
        not_found_client.get_pokemon("unknown")

    bad_gateway_client = _build_client(lambda _req: httpx.Response(502))
    with pytest.raises(PokemonServiceBadGatewayError):
        bad_gateway_client.get_pokemon("charizard")

    unavailable_client = _build_client(lambda _req: httpx.Response(503))
    with pytest.raises(PokemonServiceUnavailableError):
        unavailable_client.get_pokemon("charizard")

    def raise_timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    timeout_client = _build_client(raise_timeout)
    with pytest.raises(PokemonServiceUnavailableError):
        timeout_client.get_type("fire")

    def raise_connect(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    connect_client = _build_client(raise_connect)
    with pytest.raises(PokemonServiceUnavailableError):
        connect_client.get_pokemon("charizard")

    invalid_json_client = _build_client(lambda _req: httpx.Response(200, text="not-json"))
    with pytest.raises(PokemonServiceBadGatewayError):
        invalid_json_client.get_pokemon("charizard")

    invalid_schema_client = _build_client(lambda _req: httpx.Response(200, json={"id": 6}))
    with pytest.raises(PokemonServiceBadGatewayError):
        invalid_schema_client.get_pokemon("charizard")
