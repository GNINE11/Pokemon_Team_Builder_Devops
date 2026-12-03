from __future__ import annotations

import re
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

_IDENTIFIER_PATTERN = re.compile(r"^[a-z0-9-]+$")


class TeamCreateRequest(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


class TeamPokemonAddRequest(BaseModel):
    pokemon: str | int

    @field_validator("pokemon", mode="before")
    @classmethod
    def validate_pokemon_identifier(cls, value: object) -> str:
        if isinstance(value, bool):
            raise ValueError("Pokemon identifier must be a string or positive integer")
        if isinstance(value, int):
            if value < 1:
                raise ValueError("Pokemon ID must be a positive integer")
            return str(value)
        if isinstance(value, str):
            normalized = value.strip().lower()
            if not normalized or len(normalized) > 100:
                raise ValueError("Pokemon identifier must be between 1 and 100 characters")
            if not _IDENTIFIER_PATTERN.match(normalized):
                raise ValueError(
                    "Pokemon identifier must contain only letters, digits, or hyphens"
                )
            return normalized
        raise ValueError("Pokemon identifier must be a string or positive integer")


class TeamPokemonItem(BaseModel):
    pokemon_id: int
    name: str


class TeamPokemonAddedResponse(BaseModel):
    team_id: int
    pokemon: TeamPokemonItem


class TeamSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    pokemon_count: int


class TeamListResponse(BaseModel):
    count: int
    results: list[TeamSummaryResponse]


class TeamDetailResponse(BaseModel):
    id: int
    name: str
    pokemon: list[TeamPokemonItem]
    created_at: datetime
