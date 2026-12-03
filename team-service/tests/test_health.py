from __future__ import annotations

from app.config import Settings
from app.database import DatabaseManager
from app.routes.dependencies import get_db_readiness_checker
from fastapi.testclient import TestClient


def test_health_live_returns_200_without_db_or_pokemon_client(
    app,
    client: TestClient,
    fake_pokemon_client,
) -> None:
    app.dependency_overrides[get_db_readiness_checker] = lambda: (lambda: False)

    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}
    assert fake_pokemon_client.pokemon_calls == []
    assert fake_pokemon_client.type_calls == []


def test_health_ready_returns_200_when_database_is_reachable(client: TestClient) -> None:
    response = client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_health_ready_returns_503_when_database_is_unavailable(app, client: TestClient) -> None:
    app.dependency_overrides[get_db_readiness_checker] = lambda: (lambda: False)

    response = client.get("/health/ready")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "not_ready"
    assert body["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_openapi_and_swagger_docs_available(client: TestClient) -> None:
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200

    schema_response = client.get("/openapi.json")
    assert schema_response.status_code == 200
    paths = set(schema_response.json()["paths"].keys())
    assert {
        "/api/teams",
        "/api/teams/{team_id}",
        "/api/teams/{team_id}/pokemon",
        "/api/teams/{team_id}/pokemon/{pokemon_id}",
        "/api/teams/{team_id}/analysis",
        "/health/live",
        "/health/ready",
    }.issubset(paths)


def test_database_manager_check_connection_returns_false_on_missing_config() -> None:
    empty_settings = Settings(
        database_url=None,
        postgres_host=None,
        postgres_port=5432,
        postgres_db=None,
        postgres_user=None,
        postgres_password=None,
        pokemon_service_url="http://pokemon-service:8001",
        pokemon_service_timeout=3.0,
        max_team_size=6,
        log_level="INFO",
    )
    manager = DatabaseManager(settings=empty_settings)

    assert manager.check_connection() is False
