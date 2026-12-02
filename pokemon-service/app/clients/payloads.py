from pydantic import BaseModel, Field


class NamedResource(BaseModel):
    name: str


class PokemonReference(NamedResource):
    url: str


class PokemonPage(BaseModel):
    count: int = Field(ge=0)
    results: list[PokemonReference]


class PokemonType(BaseModel):
    type: NamedResource


class PokemonAbility(BaseModel):
    ability: NamedResource


class PokemonStat(BaseModel):
    stat: NamedResource
    base_stat: int


class PokemonPayload(NamedResource):
    id: int
    height: int
    weight: int
    types: list[PokemonType]
    abilities: list[PokemonAbility]
    stats: list[PokemonStat]


class TypePage(BaseModel):
    count: int = Field(ge=0)
    results: list[NamedResource]


class DamageRelationsPayload(BaseModel):
    double_damage_from: list[NamedResource]
    half_damage_from: list[NamedResource]
    no_damage_from: list[NamedResource]


class TypePayload(NamedResource):
    damage_relations: DamageRelationsPayload
