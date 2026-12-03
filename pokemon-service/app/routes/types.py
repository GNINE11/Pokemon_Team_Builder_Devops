from fastapi import APIRouter

from app.routes.dependencies import (
    UPSTREAM_RESPONSES,
    VALIDATION_RESPONSE,
    PokemonServiceDependency,
)
from app.schemas.errors import ErrorResponse
from app.schemas.types import TypeDetails, TypeList

router = APIRouter(prefix="/api/types", tags=["Tipos"], responses=UPSTREAM_RESPONSES)


@router.get("")
async def list_types(service: PokemonServiceDependency) -> TypeList:
    return await service.list_types()


@router.get(
    "/{type_name}",
    responses={
        404: {"model": ErrorResponse, "description": "Tipo não encontrado"},
        422: VALIDATION_RESPONSE,
    },
)
async def get_type(type_name: str, service: PokemonServiceDependency) -> TypeDetails:
    return await service.get_type(type_name)
