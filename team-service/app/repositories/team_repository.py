from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models.team import Team, TeamPokemon


class TeamRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    @property
    def session(self) -> Session:
        return self._session

    def create(self, name: str) -> Team:
        team = Team(name=name)
        self._session.add(team)
        self._session.commit()
        self._session.refresh(team)
        return team

    def list_teams(self, limit: int, offset: int) -> tuple[int, list[tuple[Team, int]]]:
        total_count = self._session.execute(select(func.count(Team.id))).scalar_one()

        stmt = (
            select(Team, func.count(TeamPokemon.id).label("pokemon_count"))
            .outerjoin(TeamPokemon, Team.id == TeamPokemon.team_id)
            .group_by(Team.id)
            .order_by(Team.id.asc())
            .limit(limit)
            .offset(offset)
        )
        rows = self._session.execute(stmt).all()
        return total_count, [(row[0], int(row[1])) for row in rows]

    def get_by_id(self, team_id: int) -> Team | None:
        stmt = (
            select(Team)
            .options(selectinload(Team.pokemon))
            .where(Team.id == team_id)
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def exists(self, team_id: int) -> bool:
        stmt = select(Team.id).where(Team.id == team_id)
        return self._session.execute(stmt).scalar_one_or_none() is not None

    def get_for_update(self, team_id: int) -> Team | None:
        stmt = select(Team).where(Team.id == team_id).with_for_update()
        return self._session.execute(stmt).scalar_one_or_none()

    def list_pokemon_for_team(self, team_id: int) -> list[TeamPokemon]:
        stmt = (
            select(TeamPokemon)
            .where(TeamPokemon.team_id == team_id)
            .order_by(TeamPokemon.id.asc())
        )
        return list(self._session.execute(stmt).scalars().all())

    def add_pokemon(self, team_id: int, pokemon_id: int, pokemon_name: str) -> TeamPokemon:
        entry = TeamPokemon(
            team_id=team_id,
            pokemon_id=pokemon_id,
            pokemon_name=pokemon_name,
        )
        self._session.add(entry)
        return entry

    def get_team_pokemon(self, team_id: int, pokemon_id: int) -> TeamPokemon | None:
        stmt = select(TeamPokemon).where(
            TeamPokemon.team_id == team_id,
            TeamPokemon.pokemon_id == pokemon_id,
        )
        return self._session.execute(stmt).scalar_one_or_none()

    def delete_team(self, team: Team) -> None:
        self._session.delete(team)
        self._session.commit()

    def delete_team_pokemon(self, entry: TeamPokemon) -> None:
        self._session.delete(entry)
        self._session.commit()
