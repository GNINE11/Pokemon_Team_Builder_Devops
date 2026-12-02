from typing import Annotated

from fastapi import Depends, Request

from app.schemas.errors import ErrorResponse
from app.services.pokemon_service import PokemonService

UPSTREAM_RESPONSES = {
    502: {"model": ErrorResponse, "description": "Falha ao consultar a PokéAPI"},
    503: {"model": ErrorResponse, "description": "Serviço ainda não inicializado"},
    504: {"model": ErrorResponse, "description": "Tempo limite da PokéAPI excedido"},
}
VALIDATION_RESPONSE = {"model": ErrorResponse, "description": "Parâmetros de requisição inválidos"}


class ServiceNotReady(Exception):
    pass


async def get_pokemon_service(request: Request) -> PokemonService:
    service = getattr(request.app.state, "pokemon_service", None)
    if service is None:
        raise ServiceNotReady
    return service


PokemonServiceDependency = Annotated[PokemonService, Depends(get_pokemon_service)]
