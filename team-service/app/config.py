from __future__ import annotations

import os
from dataclasses import dataclass

from sqlalchemy.engine import URL, make_url


class ConfigurationError(RuntimeError):
    """Raised when required environment configuration is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    database_url: str | None
    postgres_host: str | None
    postgres_port: int
    postgres_db: str | None
    postgres_user: str | None
    postgres_password: str | None
    pokemon_service_url: str
    pokemon_service_timeout: float
    max_team_size: int
    log_level: str

    @classmethod
    def from_env(cls) -> Settings:
        host = os.getenv("DATABASE_HOST") or os.getenv("POSTGRES_HOST") or None
        port_raw = os.getenv("DATABASE_PORT") or os.getenv("POSTGRES_PORT") or "5432"
        try:
            postgres_port = int(port_raw)
        except ValueError as exc:
            raise ConfigurationError(
                f"Invalid DATABASE_PORT/POSTGRES_PORT value: {port_raw!r}"
            ) from exc

        timeout_raw = os.getenv("POKEMON_SERVICE_TIMEOUT", "3.0")
        try:
            pokemon_service_timeout = float(timeout_raw)
        except ValueError as exc:
            raise ConfigurationError(
                f"Invalid POKEMON_SERVICE_TIMEOUT value: {timeout_raw!r}"
            ) from exc

        max_team_size_raw = os.getenv("MAX_TEAM_SIZE", "6")
        try:
            max_team_size = int(max_team_size_raw)
        except ValueError as exc:
            raise ConfigurationError(
                f"Invalid MAX_TEAM_SIZE value: {max_team_size_raw!r}"
            ) from exc

        return cls(
            database_url=os.getenv("DATABASE_URL") or None,
            postgres_host=host,
            postgres_port=postgres_port,
            postgres_db=os.getenv("POSTGRES_DB") or None,
            postgres_user=os.getenv("POSTGRES_USER") or None,
            postgres_password=os.getenv("POSTGRES_PASSWORD") or None,
            pokemon_service_url=os.getenv(
                "POKEMON_SERVICE_URL",
                "http://pokemon-service:8001",
            ).rstrip("/"),
            pokemon_service_timeout=pokemon_service_timeout,
            max_team_size=max_team_size,
            log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        )

    def build_database_url(self) -> URL:
        if self.database_url:
            return make_url(self.database_url)

        missing = [
            name
            for name, value in (
                ("DATABASE_HOST/POSTGRES_HOST", self.postgres_host),
                ("POSTGRES_DB", self.postgres_db),
                ("POSTGRES_USER", self.postgres_user),
                ("POSTGRES_PASSWORD", self.postgres_password),
            )
            if not value
        ]
        if missing:
            raise ConfigurationError(
                "Database configuration incomplete. Set DATABASE_URL or all of: "
                + ", ".join(missing)
            )

        return URL.create(
            drivername="postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )


def get_settings() -> Settings:
    return Settings.from_env()
