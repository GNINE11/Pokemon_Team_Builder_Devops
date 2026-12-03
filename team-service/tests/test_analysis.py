from __future__ import annotations

from app.services.analysis_service import ALL_POKEMON_TYPES
from fastapi.testclient import TestClient


def _index_matchups(matchups: list[dict]) -> dict[str, dict]:
    return {item["attacking_type"]: item for item in matchups}


def test_analysis_404_when_team_not_found(client: TestClient) -> None:
    response = client.get("/api/teams/999/analysis")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "TEAM_NOT_FOUND"


def test_analysis_empty_team(client: TestClient, fake_pokemon_client) -> None:
    team_id = client.post("/api/teams", json={"name": "Empty"}).json()["id"]

    response = client.get(f"/api/teams/{team_id}/analysis")
    assert response.status_code == 200

    body = response.json()
    assert set(body.keys()) == {
        "team_id",
        "team_name",
        "members_count",
        "stat_averages",
        "weaknesses",
        "resistances",
        "immunities",
        "matchups",
    }
    assert body["team_id"] == team_id
    assert body["team_name"] == "Empty"
    assert body["members_count"] == 0
    assert body["stat_averages"] == {
        "hp": 0.0,
        "attack": 0.0,
        "defense": 0.0,
        "special_attack": 0.0,
        "special_defense": 0.0,
        "speed": 0.0,
    }
    assert body["weaknesses"] == []
    assert body["resistances"] == []
    assert body["immunities"] == []
    assert body["matchups"] == []
    assert fake_pokemon_client.pokemon_calls == []
    assert fake_pokemon_client.type_calls == []


def test_analysis_dual_type_multiplication_and_immunity(client: TestClient) -> None:
    team_id = client.post("/api/teams", json={"name": "Fire Flying"}).json()["id"]
    client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})

    response = client.get(f"/api/teams/{team_id}/analysis")
    assert response.status_code == 200
    body = response.json()

    assert body["members_count"] == 1
    assert body["stat_averages"] == {
        "hp": 78.0,
        "attack": 84.0,
        "defense": 78.0,
        "special_attack": 109.0,
        "special_defense": 85.0,
        "speed": 100.0,
    }

    assert len(body["matchups"]) == 18
    assert [m["attacking_type"] for m in body["matchups"]] == list(ALL_POKEMON_TYPES)
    matchups = _index_matchups(body["matchups"])

    # ground: fire (2x) * flying (0x) = 0x -> immune
    assert matchups["ground"] == {
        "attacking_type": "ground",
        "weak_members": 0,
        "resistant_members": 0,
        "immune_members": 1,
        "neutral_members": 0,
    }
    assert body["immunities"] == ["ground"]

    # rock: fire (2x) * flying (2x) = 4x -> weak
    assert matchups["rock"] == {
        "attacking_type": "rock",
        "weak_members": 1,
        "resistant_members": 0,
        "immune_members": 0,
        "neutral_members": 0,
    }
    # water: fire (2x) * flying (1x) = 2x -> weak
    assert matchups["water"]["weak_members"] == 1
    # electric: fire (1x) * flying (2x) = 2x -> weak
    assert matchups["electric"]["weak_members"] == 1
    assert set(body["weaknesses"]) == {"water", "electric", "rock"}

    # ice: fire (0.5x) * flying (2x) = 1x -> neutral (cancels out)
    assert matchups["ice"] == {
        "attacking_type": "ice",
        "weak_members": 0,
        "resistant_members": 0,
        "immune_members": 0,
        "neutral_members": 1,
    }

    # grass: fire (0.5x) * flying (0.5x) = 0.25x -> resistant
    assert matchups["grass"] == {
        "attacking_type": "grass",
        "weak_members": 0,
        "resistant_members": 1,
        "immune_members": 0,
        "neutral_members": 0,
    }
    assert set(body["resistances"]) == {"fire", "grass", "fighting", "bug", "steel", "fairy"}


def test_analysis_multi_pokemon_rounding_immunities_and_type_deduplication(
    client: TestClient,
    fake_pokemon_client,
) -> None:
    team_id = client.post("/api/teams", json={"name": "Trio"}).json()["id"]
    for pokemon in ("charizard", "gengar", "bulbasaur"):
        assert (
            client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": pokemon}).status_code
            == 201
        )

    fake_pokemon_client.type_calls.clear()
    response = client.get(f"/api/teams/{team_id}/analysis")
    assert response.status_code == 200
    body = response.json()

    assert body["members_count"] == 3
    assert body["stat_averages"] == {
        "hp": 61.0,
        "attack": 66.0,
        "defense": 62.33,
        "special_attack": 101.33,
        "special_defense": 75.0,
        "speed": 85.0,
    }

    matchups = _index_matchups(body["matchups"])
    assert set(body["immunities"]) == {"normal", "fighting", "ground"}
    assert matchups["fighting"] == {
        "attacking_type": "fighting",
        "weak_members": 0,
        "resistant_members": 2,
        "immune_members": 1,
        "neutral_members": 0,
    }
    assert matchups["ground"] == {
        "attacking_type": "ground",
        "weak_members": 1,
        "resistant_members": 0,
        "immune_members": 1,
        "neutral_members": 1,
    }

    assert sorted(fake_pokemon_client.type_calls) == ["fire", "flying", "ghost", "grass", "poison"]


def test_analysis_502_and_503_errors(client: TestClient, fake_pokemon_client) -> None:
    team_id = client.post("/api/teams", json={"name": "Upstream Fail"}).json()["id"]
    client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})

    fake_pokemon_client.set_bad_gateway(on_type=False)
    assert client.get(f"/api/teams/{team_id}/analysis").status_code == 502

    fake_pokemon_client.fail_pokemon_with = None
    fake_pokemon_client.set_bad_gateway(on_type=True)
    assert client.get(f"/api/teams/{team_id}/analysis").status_code == 502

    fake_pokemon_client.fail_type_with = None
    fake_pokemon_client.set_unavailable(on_type=False)
    assert client.get(f"/api/teams/{team_id}/analysis").status_code == 503

    fake_pokemon_client.fail_pokemon_with = None
    fake_pokemon_client.set_unavailable(on_type=True)
    assert client.get(f"/api/teams/{team_id}/analysis").status_code == 503
