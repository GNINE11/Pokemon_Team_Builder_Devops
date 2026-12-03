from __future__ import annotations

from pydantic import BaseModel, Field


class PokemonStats(BaseModel):
    hp: int = Field(ge=0)
    attack: int = Field(ge=0)
    defense: int = Field(ge=0)
    special_attack: int = Field(ge=0)
    special_defense: int = Field(ge=0)
    speed: int = Field(ge=0)


class PokemonData(BaseModel):
    id: int = Field(ge=1)
    name: str
    height: int = Field(ge=0)
    weight: int = Field(ge=0)
    types: list[str]
    abilities: list[str]
    stats: PokemonStats


class TypeListItem(BaseModel):
    name: str


class TypeListData(BaseModel):
    count: int = Field(ge=0)
    results: list[TypeListItem]


class TypeDamageRelations(BaseModel):
    double_damage_from: list[str] = Field(default_factory=list)
    half_damage_from: list[str] = Field(default_factory=list)
    no_damage_from: list[str] = Field(default_factory=list)


class TypeData(BaseModel):
    name: str
    damage_relations: TypeDamageRelations
