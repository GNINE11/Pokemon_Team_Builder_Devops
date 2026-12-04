from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.routes.dependencies import get_analysis_service, get_team_service
from app.schemas.analysis import TeamAnalysisResponse
from app.schemas.recommendation import TeamRecommendationResponse
from app.schemas.team import (
    TeamCreateRequest,
    TeamDetailResponse,
    TeamListResponse,
    TeamPokemonAddedResponse,
    TeamPokemonAddRequest,
)
from app.services.analysis_service import AnalysisService
from app.services.team_service import TeamService

router = APIRouter(prefix="/api/teams", tags=["Teams"])


@router.post(
    "",
    response_model=TeamDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_team(
    payload: TeamCreateRequest,
    service: Annotated[TeamService, Depends(get_team_service)],
) -> TeamDetailResponse:
    return service.create_team(name=payload.name)


@router.get("", response_model=TeamListResponse)
def list_teams(
    service: Annotated[TeamService, Depends(get_team_service)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TeamListResponse:
    return service.list_teams(limit=limit, offset=offset)


@router.get("/{team_id}", response_model=TeamDetailResponse)
def get_team(
    team_id: int,
    service: Annotated[TeamService, Depends(get_team_service)],
) -> TeamDetailResponse:
    return service.get_team(team_id)


@router.delete("/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_team(
    team_id: int,
    service: Annotated[TeamService, Depends(get_team_service)],
) -> Response:
    service.delete_team(team_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{team_id}/pokemon",
    response_model=TeamPokemonAddedResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_pokemon_to_team(
    team_id: int,
    payload: TeamPokemonAddRequest,
    service: Annotated[TeamService, Depends(get_team_service)],
) -> TeamPokemonAddedResponse:
    return service.add_pokemon(team_id=team_id, pokemon_identifier=str(payload.pokemon))


@router.delete(
    "/{team_id}/pokemon/{pokemon_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def remove_pokemon_from_team(
    team_id: int,
    pokemon_id: int,
    service: Annotated[TeamService, Depends(get_team_service)],
) -> Response:
    service.remove_pokemon(team_id=team_id, pokemon_id=pokemon_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{team_id}/analysis", response_model=TeamAnalysisResponse)
def analyze_team(
    team_id: int,
    service: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> TeamAnalysisResponse:
    return service.analyze_team(team_id)


@router.get("/{team_id}/recommendation", response_model=TeamRecommendationResponse)
def recommend_pokemon(
    team_id: int,
    opponent: Annotated[str, Query(min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9-]+$")],
    service: Annotated[AnalysisService, Depends(get_analysis_service)],
) -> TeamRecommendationResponse:
    return service.recommend_pokemon(team_id, opponent)
