from pydantic import BaseModel, PositiveInt


class PokemonSummary(BaseModel):
    id: PositiveInt
    name: str


class PokemonList(BaseModel):
    count: int
    limit: int
    offset: int
    results: list[PokemonSummary]


class PokemonStats(BaseModel):
    hp: int
    attack: int
    defense: int
    special_attack: int
    special_defense: int
    speed: int


class PokemonDetails(PokemonSummary):
    height: int
    weight: int
    types: list[str]
    abilities: list[str]
    stats: PokemonStats
