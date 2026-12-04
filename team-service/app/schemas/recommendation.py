from __future__ import annotations

from pydantic import BaseModel


class RecommendationOpponent(BaseModel):
    id: int
    name: str
    types: list[str]


class PokemonRecommendation(BaseModel):
    pokemon_id: int
    name: str
    types: list[str]
    best_attack_type: str
    effectiveness_multiplier: float


class TeamRecommendationResponse(BaseModel):
    team_id: int
    opponent: RecommendationOpponent
    recommendations: list[PokemonRecommendation]
