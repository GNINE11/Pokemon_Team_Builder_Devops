from __future__ import annotations

from app.models.team import TeamPokemon
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker


def test_create_and_get_team(client: TestClient) -> None:
    create_response = client.post("/api/teams", json={"name": "  Kanto Champions  "})

    assert create_response.status_code == 201
    created = create_response.json()
    assert set(created.keys()) == {"id", "name", "pokemon", "created_at"}
    assert created["id"] > 0
    assert created["name"] == "Kanto Champions"
    assert created["pokemon"] == []

    get_response = client.get(f"/api/teams/{created['id']}")
    assert get_response.status_code == 200
    body = get_response.json()
    assert set(body.keys()) == {"id", "name", "pokemon", "created_at"}
    assert body["name"] == "Kanto Champions"
    assert body["pokemon"] == []


def test_create_team_validates_name_length(client: TestClient) -> None:
    assert client.post("/api/teams", json={"name": ""}).status_code == 422
    assert client.post("/api/teams", json={"name": "   "}).status_code == 422
    assert client.post("/api/teams", json={"name": "a" * 81}).status_code == 422
    assert client.post("/api/teams", json={"name": "a" * 80}).status_code == 201


def test_list_teams_pagination_and_pokemon_count(client: TestClient) -> None:
    t1 = client.post("/api/teams", json={"name": "Team One"}).json()
    t2 = client.post("/api/teams", json={"name": "Team Two"}).json()
    t3 = client.post("/api/teams", json={"name": "Team Three"}).json()

    assert (
        client.post(f"/api/teams/{t1['id']}/pokemon", json={"pokemon": "charizard"}).status_code
        == 201
    )
    assert (
        client.post(f"/api/teams/{t1['id']}/pokemon", json={"pokemon": "gengar"}).status_code
        == 201
    )
    assert client.post(f"/api/teams/{t2['id']}/pokemon", json={"pokemon": 25}).status_code == 201

    default_list = client.get("/api/teams")
    assert default_list.status_code == 200
    body = default_list.json()
    assert body["count"] == 3
    assert all(set(item.keys()) == {"id", "name", "pokemon_count"} for item in body["results"])
    assert [item["name"] for item in body["results"]] == ["Team One", "Team Two", "Team Three"]
    assert [item["pokemon_count"] for item in body["results"]] == [2, 1, 0]

    paginated = client.get("/api/teams", params={"limit": 1, "offset": 1})
    assert paginated.status_code == 200
    page_body = paginated.json()
    assert page_body["count"] == 3
    assert len(page_body["results"]) == 1
    assert page_body["results"][0]["id"] == t2["id"]
    assert page_body["results"][0]["pokemon_count"] == 1
    assert t3["id"] > t2["id"]


def test_get_and_delete_team_not_found(client: TestClient) -> None:
    assert client.get("/api/teams/999").status_code == 404
    assert client.delete("/api/teams/999").status_code == 404


def test_delete_team_cascades_team_pokemon(
    client: TestClient,
    db_session_factory: sessionmaker[Session],
) -> None:
    team_id = client.post("/api/teams", json={"name": "To Delete"}).json()["id"]
    assert (
        client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"}).status_code
        == 201
    )

    delete_response = client.delete(f"/api/teams/{team_id}")
    assert delete_response.status_code == 204
    assert client.get(f"/api/teams/{team_id}").status_code == 404

    with db_session_factory() as session:
        remaining = session.execute(
            select(TeamPokemon).where(TeamPokemon.team_id == team_id)
        ).scalars().all()
        assert remaining == []


def test_add_pokemon_by_name_and_id(client: TestClient) -> None:
    team_id = client.post("/api/teams", json={"name": "Mixed"}).json()["id"]

    by_name = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "Charizard"})
    assert by_name.status_code == 201
    assert by_name.json() == {
        "team_id": team_id,
        "pokemon": {"pokemon_id": 6, "name": "charizard"},
    }

    by_id = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": 25})
    assert by_id.status_code == 201
    assert by_id.json() == {
        "team_id": team_id,
        "pokemon": {"pokemon_id": 25, "name": "pikachu"},
    }

    team = client.get(f"/api/teams/{team_id}").json()
    assert set(team.keys()) == {"id", "name", "pokemon", "created_at"}
    assert team["pokemon"] == [
        {"pokemon_id": 6, "name": "charizard"},
        {"pokemon_id": 25, "name": "pikachu"},
    ]


def test_add_pokemon_404_when_team_or_pokemon_not_found(
    client: TestClient,
    fake_pokemon_client,
) -> None:
    missing_team = client.post("/api/teams/999/pokemon", json={"pokemon": "charizard"})
    assert missing_team.status_code == 404
    assert missing_team.json()["error"]["code"] == "TEAM_NOT_FOUND"
    assert fake_pokemon_client.pokemon_calls == []

    team_id = client.post("/api/teams", json={"name": "Valid"}).json()["id"]
    missing_pokemon = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "missingno"})
    assert missing_pokemon.status_code == 404
    assert missing_pokemon.json()["error"]["code"] == "POKEMON_NOT_FOUND"


def test_add_pokemon_409_on_duplicate(client: TestClient) -> None:
    team_id = client.post("/api/teams", json={"name": "No Dupes"}).json()["id"]

    first = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})
    assert first.status_code == 201

    duplicate_by_name = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})
    assert duplicate_by_name.status_code == 409
    assert duplicate_by_name.json()["error"]["code"] == "DUPLICATE_POKEMON"

    duplicate_by_id = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": 6})
    assert duplicate_by_id.status_code == 409
    assert duplicate_by_id.json()["error"]["code"] == "DUPLICATE_POKEMON"


def test_add_pokemon_409_on_seventh_pokemon(client: TestClient) -> None:
    team_id = client.post("/api/teams", json={"name": "Full Team"}).json()["id"]

    six_pokemon = ["bulbasaur", "charizard", "squirtle", "pikachu", "machamp", "gengar"]
    for name in six_pokemon:
        res = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": name})
        assert res.status_code == 201

    seventh = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "snorlax"})
    assert seventh.status_code == 409
    assert seventh.json()["error"]["code"] == "TEAM_FULL"

    team = client.get(f"/api/teams/{team_id}").json()
    assert len(team["pokemon"]) == 6


def test_add_pokemon_502_and_503_from_pokemon_service(
    client: TestClient,
    fake_pokemon_client,
) -> None:
    team_id = client.post("/api/teams", json={"name": "Errors"}).json()["id"]

    fake_pokemon_client.set_bad_gateway()
    res_502 = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})
    assert res_502.status_code == 502
    assert res_502.json()["error"]["code"] == "POKEMON_SERVICE_BAD_GATEWAY"

    fake_pokemon_client.set_unavailable()
    res_503 = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})
    assert res_503.status_code == 503
    assert res_503.json()["error"]["code"] == "POKEMON_SERVICE_UNAVAILABLE"


def test_add_pokemon_validation_errors(client: TestClient) -> None:
    team_id = client.post("/api/teams", json={"name": "Validation"}).json()["id"]

    empty_res = client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": ""})
    assert empty_res.status_code == 422
    assert empty_res.json()["error"]["code"] == "VALIDATION_ERROR"
    assert client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": 0}).status_code == 422
    assert client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": True}).status_code == 422
    assert (
        client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "../secret"}).status_code
        == 422
    )


def test_remove_pokemon_from_team(client: TestClient) -> None:
    team_id = client.post("/api/teams", json={"name": "Removable"}).json()["id"]
    client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "charizard"})
    client.post(f"/api/teams/{team_id}/pokemon", json={"pokemon": "pikachu"})

    remove_response = client.delete(f"/api/teams/{team_id}/pokemon/6")
    assert remove_response.status_code == 204

    assert client.delete(f"/api/teams/{team_id}/pokemon/6").status_code == 404
    assert client.delete("/api/teams/999/pokemon/25").status_code == 404

    team = client.get(f"/api/teams/{team_id}").json()
    assert team["pokemon"] == [{"pokemon_id": 25, "name": "pikachu"}]
