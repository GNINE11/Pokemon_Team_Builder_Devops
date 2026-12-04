from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.clients.pokemon_client import (
    PokemonClient,
    PokemonNotFoundError,
    PokemonServiceBadGatewayError,
    PokemonServiceUnavailableError,
)
from app.config import get_settings
from app.database import db_manager
from app.logging_config import configure_logging
from app.routes.health import router as health_router
from app.routes.teams import router as teams_router
from app.services.analysis_service import EmptyTeamError
from app.services.team_service import (
    DuplicatePokemonError,
    TeamFullError,
    TeamNotFoundError,
    TeamPokemonNotFoundError,
)

logger = logging.getLogger(__name__)


def _error_response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def _register_exception_handlers(application: FastAPI) -> None:
    @application.exception_handler(TeamNotFoundError)
    async def handle_team_not_found(
        _request: Request,
        _exc: TeamNotFoundError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_404_NOT_FOUND,
            "TEAM_NOT_FOUND",
            "Equipe não encontrada.",
        )

    @application.exception_handler(TeamPokemonNotFoundError)
    async def handle_team_pokemon_not_found(
        _request: Request,
        _exc: TeamPokemonNotFoundError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_404_NOT_FOUND,
            "TEAM_POKEMON_NOT_FOUND",
            "Pokémon não encontrado na equipe.",
        )

    @application.exception_handler(PokemonNotFoundError)
    async def handle_pokemon_not_found(
        _request: Request,
        _exc: PokemonNotFoundError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_404_NOT_FOUND,
            "POKEMON_NOT_FOUND",
            "Pokémon não encontrado.",
        )

    @application.exception_handler(DuplicatePokemonError)
    async def handle_duplicate_pokemon(
        _request: Request,
        _exc: DuplicatePokemonError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_409_CONFLICT,
            "DUPLICATE_POKEMON",
            "Este Pokémon já faz parte da equipe.",
        )

    @application.exception_handler(TeamFullError)
    async def handle_team_full(
        _request: Request,
        _exc: TeamFullError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_409_CONFLICT,
            "TEAM_FULL",
            "A equipe já atingiu o limite máximo de 6 Pokémon.",
        )

    @application.exception_handler(EmptyTeamError)
    async def handle_empty_team(
        _request: Request,
        _exc: EmptyTeamError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_409_CONFLICT,
            "TEAM_EMPTY",
            "A equipe não possui integrantes para recomendar.",
        )

    @application.exception_handler(PokemonServiceBadGatewayError)
    async def handle_pokemon_service_bad_gateway(
        _request: Request,
        _exc: PokemonServiceBadGatewayError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_502_BAD_GATEWAY,
            "POKEMON_SERVICE_BAD_GATEWAY",
            "Resposta inválida ou erro interno no Pokémon Service.",
        )

    @application.exception_handler(PokemonServiceUnavailableError)
    async def handle_pokemon_service_unavailable(
        _request: Request,
        _exc: PokemonServiceUnavailableError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "POKEMON_SERVICE_UNAVAILABLE",
            "Pokémon Service indisponível no momento.",
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request,
        _exc: RequestValidationError,
    ) -> JSONResponse:
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "VALIDATION_ERROR",
            "Dados da requisição inválidos.",
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled error in team-service: %s", exc)
        return _error_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "INTERNAL_SERVER_ERROR",
            "Erro interno no servidor.",
        )


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    configure_logging(settings.log_level)
    application.state.settings = settings
    pokemon_client = PokemonClient(
        base_url=settings.pokemon_service_url,
        timeout=settings.pokemon_service_timeout,
    )
    application.state.pokemon_client = pokemon_client
    logger.info(
        "Starting team-service with pokemon_service_url=%s timeout=%.1fs",
        settings.pokemon_service_url,
        settings.pokemon_service_timeout,
    )
    try:
        yield
    finally:
        pokemon_client.close()
        db_manager.dispose()
        logger.info("Shutting down team-service")


def create_app() -> FastAPI:
    application = FastAPI(title="Team Service", lifespan=lifespan)
    _register_exception_handlers(application)
    application.include_router(health_router)
    application.include_router(teams_router)
    return application


app = create_app()
