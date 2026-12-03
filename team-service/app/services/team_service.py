from __future__ import annotations

from sqlalchemy.exc import IntegrityError

from app.clients.pokemon_client import PokemonClientProtocol
from app.repositories.team_repository import TeamRepository
from app.schemas.team import (
    TeamDetailResponse,
    TeamListResponse,
    TeamPokemonAddedResponse,
    TeamPokemonItem,
    TeamSummaryResponse,
)


class TeamNotFoundError(Exception):
    """Raised when a team does not exist."""


class TeamPokemonNotFoundError(Exception):
    """Raised when a Pokemon is not part of the team."""


class DuplicatePokemonError(Exception):
    """Raised when attempting to add a duplicate Pokemon to a team."""


class TeamFullError(Exception):
    """Raised when attempting to exceed the maximum number of Pokemon per team."""


class TeamService:
    def __init__(
        self,
        repository: TeamRepository,
        pokemon_client: PokemonClientProtocol,
        max_team_size: int = 6,
    ) -> None:
        self._repository = repository
        self._pokemon_client = pokemon_client
        self._max_team_size = max_team_size

    def create_team(self, name: str) -> TeamDetailResponse:
        team = self._repository.create(name=name)
        return TeamDetailResponse(
            id=team.id,
            name=team.name,
            pokemon=[],
            created_at=team.created_at,
        )

    def list_teams(self, limit: int = 20, offset: int = 0) -> TeamListResponse:
        total_count, rows = self._repository.list_teams(limit=limit, offset=offset)
        results = [
            TeamSummaryResponse(
                id=team.id,
                name=team.name,
                pokemon_count=pokemon_count,
            )
            for team, pokemon_count in rows
        ]
        return TeamListResponse(count=total_count, results=results)

    def get_team(self, team_id: int) -> TeamDetailResponse:
        team = self._repository.get_by_id(team_id)
        if team is None:
            raise TeamNotFoundError(f"Team {team_id} not found")
        pokemon = [
            TeamPokemonItem(pokemon_id=item.pokemon_id, name=item.pokemon_name)
            for item in team.pokemon
        ]
        return TeamDetailResponse(
            id=team.id,
            name=team.name,
            pokemon=pokemon,
            created_at=team.created_at,
        )

    def delete_team(self, team_id: int) -> None:
        team = self._repository.get_by_id(team_id)
        if team is None:
            raise TeamNotFoundError(f"Team {team_id} not found")
        self._repository.delete_team(team)

    def add_pokemon(self, team_id: int, pokemon_identifier: str) -> TeamPokemonAddedResponse:
        if not self._repository.exists(team_id):
            raise TeamNotFoundError(f"Team {team_id} not found")

        # End any implicit read transaction before making an external HTTP call.
        self._repository.session.rollback()

        pokemon_data = self._pokemon_client.get_pokemon(pokemon_identifier)

        team = self._repository.get_for_update(team_id)
        if team is None:
            self._repository.session.rollback()
            raise TeamNotFoundError(f"Team {team_id} not found")

        current_members = self._repository.list_pokemon_for_team(team_id)
        if any(member.pokemon_id == pokemon_data.id for member in current_members):
            self._repository.session.rollback()
            raise DuplicatePokemonError(
                f"Pokemon {pokemon_data.name} (id={pokemon_data.id}) is already in team {team_id}"
            )

        if len(current_members) >= self._max_team_size:
            self._repository.session.rollback()
            raise TeamFullError(
                f"Team {team_id} already has the maximum of {self._max_team_size} Pokemon"
            )

        entry = self._repository.add_pokemon(
            team_id=team_id,
            pokemon_id=pokemon_data.id,
            pokemon_name=pokemon_data.name,
        )
        try:
            self._repository.session.commit()
        except IntegrityError as exc:
            self._repository.session.rollback()
            raise DuplicatePokemonError(
                f"Pokemon {pokemon_data.name} (id={pokemon_data.id}) is already in team {team_id}"
            ) from exc

        self._repository.session.refresh(entry)
        return TeamPokemonAddedResponse(
            team_id=entry.team_id,
            pokemon=TeamPokemonItem(
                pokemon_id=entry.pokemon_id,
                name=entry.pokemon_name,
            ),
        )

    def remove_pokemon(self, team_id: int, pokemon_id: int) -> None:
        if not self._repository.exists(team_id):
            raise TeamNotFoundError(f"Team {team_id} not found")

        entry = self._repository.get_team_pokemon(team_id=team_id, pokemon_id=pokemon_id)
        if entry is None:
            raise TeamPokemonNotFoundError(
                f"Pokemon {pokemon_id} not found in team {team_id}"
            )

        self._repository.delete_team_pokemon(entry)
