import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from httpx import AsyncClient
from pydantic import AnyHttpUrl, BaseModel, Field

from app.cache.memory_cache import MemoryCache
from app.clients.pokeapi_client import (
    PokeAPIClient,
    PokeAPIError,
    PokeAPIResourceNotFound,
    PokeAPITimeout,
)
from app.routes import pokemon, types
from app.routes.dependencies import PokemonServiceDependency, ServiceNotReady
from app.schemas.errors import ErrorDetail, ErrorResponse
from app.services.pokemon_service import PokemonService


class Settings(BaseModel):
    base_url: AnyHttpUrl
    timeout_seconds: float = Field(gt=0, allow_inf_nan=False)
    cache_ttl_seconds: int = Field(gt=0)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = Settings.model_validate(
        {
            "base_url": os.getenv("POKEAPI_BASE_URL", "https://pokeapi.co/api/v2"),
            "timeout_seconds": os.getenv("POKEAPI_TIMEOUT_SECONDS", "2"),
            "cache_ttl_seconds": os.getenv("CACHE_TTL_SECONDS", "21600"),
        }
    )
    cache = MemoryCache[BaseModel](ttl_seconds=settings.cache_ttl_seconds)

    async with AsyncClient(
        base_url=str(settings.base_url), timeout=settings.timeout_seconds
    ) as http:
        app.state.pokemon_service = PokemonService(PokeAPIClient(http), cache)
        try:
            yield
        finally:
            del app.state.pokemon_service


app = FastAPI(title="Pokémon Service", lifespan=lifespan)
app.include_router(pokemon.router)
app.include_router(types.router)


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status_code, content=body.model_dump())


@app.exception_handler(PokeAPIError)
async def handle_pokeapi_error(_request: Request, exc: PokeAPIError) -> JSONResponse:
    if isinstance(exc, PokeAPIResourceNotFound):
        if exc.resource == "pokemon":
            return error_response(404, "POKEMON_NOT_FOUND", "Pokémon não encontrado.")
        return error_response(404, "TYPE_NOT_FOUND", "Tipo não encontrado.")
    if isinstance(exc, PokeAPITimeout):
        return error_response(504, "POKEAPI_TIMEOUT", "A PokéAPI excedeu o tempo limite.")
    return error_response(502, "POKEAPI_ERROR", "Não foi possível consultar a PokéAPI.")


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "VALIDATION_ERROR", "Parâmetros de requisição inválidos.")


@app.exception_handler(ServiceNotReady)
async def handle_service_not_ready(_request: Request, _exc: ServiceNotReady) -> JSONResponse:
    return error_response(503, "SERVICE_NOT_READY", "O serviço ainda não está pronto.")


@app.get("/health/live", tags=["Health"])
async def liveness() -> dict[str, str]:
    return {"status": "alive"}


@app.get(
    "/health/ready",
    tags=["Health"],
    responses={503: {"model": ErrorResponse, "description": "Serviço ainda não inicializado"}},
)
async def readiness(_service: PokemonServiceDependency) -> dict[str, str]:
    return {"status": "ready"}
