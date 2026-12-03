from __future__ import annotations

from pydantic import BaseModel


class StatAveragesResponse(BaseModel):
    hp: float
    attack: float
    defense: float
    special_attack: float
    special_defense: float
    speed: float


class TypeMatchupItem(BaseModel):
    attacking_type: str
    weak_members: int
    resistant_members: int
    immune_members: int
    neutral_members: int


class TeamAnalysisResponse(BaseModel):
    team_id: int
    team_name: str
    members_count: int
    stat_averages: StatAveragesResponse
    weaknesses: list[str]
    resistances: list[str]
    immunities: list[str]
    matchups: list[TypeMatchupItem]
