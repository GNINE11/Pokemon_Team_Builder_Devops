from typing import Annotated

from fastapi import APIRouter, Query

from app.routes.dependencies import (
    UPSTREAM_RESPONSES,
    VALIDATION_RESPONSE,
    PokemonServiceDependency,
)
from app.schemas.errors import ErrorResponse
from app.schemas.pokemon import PokemonDetails, PokemonList

router = APIRouter(prefix="/api/pokemon", tags=["Pokémon"], responses=UPSTREAM_RESPONSES)


@router.get("", responses={422: VALIDATION_RESPONSE})
async def list_pokemon(
    service: PokemonServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> PokemonList:
    return await service.list_pokemon(limit, offset)


@router.get(
    "/{identifier}",
    responses={
        404: {"model": ErrorResponse, "description": "Pokémon não encontrado"},
        422: VALIDATION_RESPONSE,
    },
)
async def get_pokemon(identifier: str, service: PokemonServiceDependency) -> PokemonDetails:
    return await service.get_pokemon(identifier)
