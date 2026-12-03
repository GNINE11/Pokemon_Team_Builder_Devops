from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from app.config import ConfigurationError, Settings
from app.database import create_db_engine
from sqlalchemy import inspect


def test_alembic_upgrade_and_downgrade(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_file}"

    service_root = Path(__file__).resolve().parents[1]
    alembic_cfg = Config(str(service_root / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(service_root / "migrations"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)

    command.upgrade(alembic_cfg, "head")

    engine = create_db_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert {"teams", "team_pokemon"}.issubset(tables)

        team_cols = {col["name"] for col in inspector.get_columns("teams")}
        assert team_cols == {"id", "name", "created_at"}

        member_cols = {col["name"] for col in inspector.get_columns("team_pokemon")}
        assert member_cols == {"id", "team_id", "pokemon_id", "pokemon_name", "created_at"}

        uniques = inspector.get_unique_constraints("team_pokemon")
        assert any(set(u["column_names"]) == {"team_id", "pokemon_id"} for u in uniques)

        fks = inspector.get_foreign_keys("team_pokemon")
        assert any(
            fk["referred_table"] == "teams"
            and fk["constrained_columns"] == ["team_id"]
            and fk["options"].get("ondelete") == "CASCADE"
            for fk in fks
        )
    finally:
        engine.dispose()

    command.downgrade(alembic_cfg, "base")

    engine = create_db_engine(db_url)
    try:
        inspector = inspect(engine)
        tables = set(inspector.get_table_names())
        assert "teams" not in tables
        assert "team_pokemon" not in tables
    finally:
        engine.dispose()


def test_settings_builds_url_from_env_without_hardcoded_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for var in (
        "DATABASE_URL",
        "DATABASE_HOST",
        "DATABASE_PORT",
        "POSTGRES_HOST",
        "POSTGRES_PORT",
        "POSTGRES_DB",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
    ):
        monkeypatch.delenv(var, raising=False)

    with pytest.raises(ConfigurationError):
        Settings.from_env().build_database_url()

    # Fallback using POSTGRES_HOST/POSTGRES_PORT
    monkeypatch.setenv("POSTGRES_HOST", "postgres-fallback")
    monkeypatch.setenv("POSTGRES_PORT", "5433")
    monkeypatch.setenv("POSTGRES_DB", "pokemon_team_builder")
    monkeypatch.setenv("POSTGRES_USER", "team_builder")
    monkeypatch.setenv("POSTGRES_PASSWORD", "test-secret-value")

    fallback_url = Settings.from_env().build_database_url()
    assert fallback_url.drivername == "postgresql+psycopg"
    assert fallback_url.host == "postgres-fallback"
    assert fallback_url.port == 5433
    assert fallback_url.database == "pokemon_team_builder"
    assert fallback_url.username == "team_builder"
    assert fallback_url.password == "test-secret-value"

    # DATABASE_HOST/DATABASE_PORT take precedence over POSTGRES_HOST/POSTGRES_PORT
    monkeypatch.setenv("DATABASE_HOST", "db-primary")
    monkeypatch.setenv("DATABASE_PORT", "5432")

    primary_url = Settings.from_env().build_database_url()
    assert primary_url.host == "db-primary"
    assert primary_url.port == 5432
