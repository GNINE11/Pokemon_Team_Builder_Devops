from urllib.parse import urlsplit

from pydantic import BaseModel, ValidationError

from app.cache.memory_cache import MemoryCache
from app.clients.pokeapi_client import PokeAPIClient, PokeAPIError
from app.schemas.pokemon import PokemonDetails, PokemonList, PokemonStats, PokemonSummary
from app.schemas.types import DamageRelations, TypeDetails, TypeList, TypeSummary


class PokemonService:
    def __init__(self, client: PokeAPIClient, cache: MemoryCache[BaseModel]) -> None:
        self._client = client
        self._cache = cache

    async def list_pokemon(self, limit: int, offset: int) -> PokemonList:
        key = f"pokemon-list:{limit}:{offset}"
        cached = self._cache.get(key)
        if isinstance(cached, PokemonList):
            return cached

        page = await self._client.list_pokemon(limit, offset)
        try:
            results = [
                PokemonSummary(
                    id=int(urlsplit(item.url).path.rstrip("/").rsplit("/", 1)[-1]),
                    name=item.name,
                )
                for item in page.results
            ]
        except ValueError as exc:
            raise PokeAPIError from exc

        result = PokemonList(count=page.count, limit=limit, offset=offset, results=results)
        self._cache.set(key, result)
        return result

    async def get_pokemon(self, identifier: str) -> PokemonDetails:
        identifier = identifier.strip().lower()
        key = f"pokemon:{identifier}"
        cached = self._cache.get(key)
        if isinstance(cached, PokemonDetails):
            return cached

        pokemon = await self._client.get_pokemon(identifier)
        try:
            stats = PokemonStats.model_validate(
                {item.stat.name.replace("-", "_"): item.base_stat for item in pokemon.stats}
            )
            result = PokemonDetails(
                id=pokemon.id,
                name=pokemon.name,
                height=pokemon.height,
                weight=pokemon.weight,
                types=[entry.type.name for entry in pokemon.types],
                abilities=[entry.ability.name for entry in pokemon.abilities],
                stats=stats,
            )
        except ValidationError as exc:
            raise PokeAPIError from exc

        self._cache.set(key, result)
        return result

    async def list_types(self) -> TypeList:
        key = "type-list"
        cached = self._cache.get(key)
        if isinstance(cached, TypeList):
            return cached

        page = await self._client.list_types()
        results = [TypeSummary(name=item.name) for item in page.results]
        while len(results) < page.count:
            page = await self._client.list_types(offset=len(results))
            if not page.results:
                raise PokeAPIError
            results.extend(TypeSummary(name=item.name) for item in page.results)

        if len(results) != page.count:
            raise PokeAPIError

        result = TypeList(count=page.count, results=results)
        self._cache.set(key, result)
        return result

    async def get_type(self, type_name: str) -> TypeDetails:
        type_name = type_name.strip().lower()
        key = f"type:{type_name}"
        cached = self._cache.get(key)
        if isinstance(cached, TypeDetails):
            return cached

        pokemon_type = await self._client.get_type(type_name)
        relations = pokemon_type.damage_relations
        result = TypeDetails(
            name=pokemon_type.name,
            damage_relations=DamageRelations(
                double_damage_from=[item.name for item in relations.double_damage_from],
                half_damage_from=[item.name for item in relations.half_damage_from],
                no_damage_from=[item.name for item in relations.no_damage_from],
            ),
        )
        self._cache.set(key, result)
        return result
