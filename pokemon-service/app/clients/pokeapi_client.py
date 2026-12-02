import re
from typing import Literal

import httpx
from pydantic import BaseModel

from app.clients.payloads import PokemonPage, PokemonPayload, TypePage, TypePayload

type Resource = Literal["pokemon", "type"]


class PokeAPIError(Exception):
    pass


class PokeAPITimeout(PokeAPIError):
    pass


class PokeAPIResourceNotFound(PokeAPIError):
    def __init__(self, resource: Resource) -> None:
        super().__init__(resource)
        self.resource = resource


class PokeAPIClient:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self._client = client

    async def list_pokemon(self, limit: int, offset: int) -> PokemonPage:
        return await self._get("pokemon/", PokemonPage, params={"limit": limit, "offset": offset})

    async def get_pokemon(self, identifier: str) -> PokemonPayload:
        return await self._get_resource("pokemon", identifier, PokemonPayload)

    async def list_types(self, offset: int = 0) -> TypePage:
        return await self._get("type/", TypePage, params={"limit": 100, "offset": offset})

    async def get_type(self, type_name: str) -> TypePayload:
        return await self._get_resource("type", type_name, TypePayload)

    async def _get_resource[Payload: BaseModel](
        self, resource: Resource, identifier: str, model: type[Payload]
    ) -> Payload:
        if re.fullmatch(r"[a-z0-9-]+", identifier) is None:
            raise PokeAPIResourceNotFound(resource)
        return await self._get(f"{resource}/{identifier}/", model, resource=resource)

    async def _get[Payload: BaseModel](
        self,
        path: str,
        model: type[Payload],
        *,
        params: dict[str, int] | None = None,
        resource: Resource | None = None,
    ) -> Payload:
        try:
            response = await self._client.get(path, params=params)
            if response.status_code == 404 and resource is not None:
                raise PokeAPIResourceNotFound(resource)
            response.raise_for_status()
            return model.model_validate(response.json(), strict=True)
        except httpx.TimeoutException as exc:
            raise PokeAPITimeout from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise PokeAPIError from exc
