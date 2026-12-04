from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


def _create_team(client: TestClient, *members: str) -> int:
    team = client.post("/api/teams", json={"name": "Recommendation Team"})
    assert team.status_code == 201
    team_id = team.json()["id"]
    for member in members:
        response = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": member})
        assert response.status_code == 201
    return team_id


def test_recommendation_considers_both_gyarados_types(
    client: TestClient, fake_pokemon_client
) -> None:
    team_id = _create_team(client, "venusaur", "aerodactyl", "charizard")

    response = client.get(f"/api/teams/{team_id}/recommendation", params={"opponent": "gyarados"})

    assert response.status_code == 200
    assert response.json() == {
        "team_id": team_id,
        "opponent": {"id": 130, "name": "gyarados", "types": ["water", "flying"]},
        "recommendations": [
            {
                "pokemon_id": 142,
                "name": "aerodactyl",
                "types": ["rock", "flying"],
                "best_attack_type": "rock",
                "effectiveness_multiplier": 2.0,
            },
        ],
    }
    assert fake_pokemon_client.type_calls == ["water", "flying"]


def test_recommendation_against_single_type_by_id(client: TestClient, fake_pokemon_client) -> None:
    team_id = _create_team(client, "charizard", "venusaur")

    response = client.get(f"/api/teams/{team_id}/recommendation", params={"opponent": 7})

    assert response.status_code == 200
    assert response.json() == {
        "team_id": team_id,
        "opponent": {"id": 7, "name": "squirtle", "types": ["water"]},
        "recommendations": [
            {
                "pokemon_id": 3,
                "name": "venusaur",
                "types": ["grass", "poison"],
                "best_attack_type": "grass",
                "effectiveness_multiplier": 2.0,
            },
        ],
    }
    assert fake_pokemon_client.type_calls == ["water"]


def test_recommendation_returns_all_ties_ordered_by_pokemon_id(client: TestClient) -> None:
    team_id = _create_team(client, "aerodactyl", "charizard")

    response = client.get(f"/api/teams/{team_id}/recommendation", params={"opponent": "squirtle"})

    assert response.status_code == 200
    recommendations = response.json()["recommendations"]
    assert [item["pokemon_id"] for item in recommendations] == [6, 142]
    assert [item["best_attack_type"] for item in recommendations] == ["flying", "rock"]
    assert [item["effectiveness_multiplier"] for item in recommendations] == [1.0, 1.0]


def test_recommendation_rejects_empty_team(client: TestClient, fake_pokemon_client) -> None:
    team_id = _create_team(client)

    response = client.get(f"/api/teams/{team_id}/recommendation", params={"opponent": "squirtle"})

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "TEAM_EMPTY"
    assert fake_pokemon_client.pokemon_calls == []


def test_recommendation_returns_404_for_missing_team(
    client: TestClient, fake_pokemon_client
) -> None:
    response = client.get("/api/teams/999/recommendation", params={"opponent": "squirtle"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TEAM_NOT_FOUND"
    assert fake_pokemon_client.pokemon_calls == []


def test_recommendation_returns_404_for_missing_opponent(client: TestClient) -> None:
    team_id = _create_team(client, "charizard")

    response = client.get(f"/api/teams/{team_id}/recommendation", params={"opponent": "missingno"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "POKEMON_NOT_FOUND"


@pytest.mark.parametrize(
    ("failure", "on_type", "status_code", "error_code"),
    [
        ("set_unavailable", False, 503, "POKEMON_SERVICE_UNAVAILABLE"),
        ("set_unavailable", True, 503, "POKEMON_SERVICE_UNAVAILABLE"),
        ("set_bad_gateway", False, 502, "POKEMON_SERVICE_BAD_GATEWAY"),
        ("set_bad_gateway", True, 502, "POKEMON_SERVICE_BAD_GATEWAY"),
    ],
)
def test_recommendation_reuses_upstream_error_handling(
    client: TestClient, fake_pokemon_client, failure, on_type, status_code, error_code
) -> None:
    team_id = _create_team(client, "charizard")
    getattr(fake_pokemon_client, failure)(on_type=on_type)

    response = client.get(f"/api/teams/{team_id}/recommendation", params={"opponent": "squirtle"})

    assert response.status_code == status_code
    assert response.json()["error"]["code"] == error_code
