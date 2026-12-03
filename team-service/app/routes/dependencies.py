from __future__ import annotations

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.clients.pokemon_client import PokemonClient, PokemonClientProtocol
from app.config import Settings, get_settings
from app.database import db_manager, get_db
from app.repositories.team_repository import TeamRepository
from app.services.analysis_service import AnalysisService
from app.services.team_service import TeamService


def get_app_settings(request: Request) -> Settings:
    settings = getattr(request.app.state, "settings", None)
    if settings is None:
        settings = get_settings()
        request.app.state.settings = settings
    return settings


def get_pokemon_client(request: Request) -> PokemonClientProtocol:
    client = getattr(request.app.state, "pokemon_client", None)
    if client is None:
        settings = get_app_settings(request)
        client = PokemonClient(
            base_url=settings.pokemon_service_url,
            timeout=settings.pokemon_service_timeout,
        )
        request.app.state.pokemon_client = client
    return client


def get_db_readiness_checker() -> Callable[[], bool]:
    return db_manager.check_connection


def get_team_service(
    db: Annotated[Session, Depends(get_db)],
    pokemon_client: Annotated[PokemonClientProtocol, Depends(get_pokemon_client)],
    settings: Annotated[Settings, Depends(get_app_settings)],
) -> TeamService:
    repository = TeamRepository(db)
    return TeamService(
        repository=repository,
        pokemon_client=pokemon_client,
        max_team_size=settings.max_team_size,
    )


def get_analysis_service(
    db: Annotated[Session, Depends(get_db)],
    pokemon_client: Annotated[PokemonClientProtocol, Depends(get_pokemon_client)],
) -> AnalysisService:
    repository = TeamRepository(db)
    return AnalysisService(repository=repository, pokemon_client=pokemon_client)
