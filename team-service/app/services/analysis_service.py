from __future__ import annotations

from app.clients.pokemon_client import (
    PokemonClientProtocol,
    PokemonNotFoundError,
    PokemonServiceBadGatewayError,
)
from app.repositories.team_repository import TeamRepository
from app.schemas.analysis import (
    StatAveragesResponse,
    TeamAnalysisResponse,
    TypeMatchupItem,
)
from app.schemas.pokemon import PokemonData, TypeData
from app.services.team_service import TeamNotFoundError

ALL_POKEMON_TYPES: tuple[str, ...] = (
    "normal",
    "fire",
    "water",
    "electric",
    "grass",
    "ice",
    "fighting",
    "poison",
    "ground",
    "flying",
    "psychic",
    "bug",
    "rock",
    "ghost",
    "dragon",
    "dark",
    "steel",
    "fairy",
)


class AnalysisService:
    def __init__(
        self,
        repository: TeamRepository,
        pokemon_client: PokemonClientProtocol,
    ) -> None:
        self._repository = repository
        self._pokemon_client = pokemon_client

    def analyze_team(self, team_id: int) -> TeamAnalysisResponse:
        team = self._repository.get_by_id(team_id)
        if team is None:
            raise TeamNotFoundError(f"Team {team_id} not found")

        if not team.pokemon:
            return TeamAnalysisResponse(
                team_id=team.id,
                team_name=team.name,
                members_count=0,
                stat_averages=StatAveragesResponse(
                    hp=0.0,
                    attack=0.0,
                    defense=0.0,
                    special_attack=0.0,
                    special_defense=0.0,
                    speed=0.0,
                ),
                weaknesses=[],
                resistances=[],
                immunities=[],
                matchups=[],
            )

        pokemon_details: list[PokemonData] = []
        unique_types: list[str] = []
        seen_types: set[str] = set()

        for member in team.pokemon:
            try:
                details = self._pokemon_client.get_pokemon(member.pokemon_id)
            except PokemonNotFoundError as exc:
                raise PokemonServiceBadGatewayError(
                    f"Pokemon {member.pokemon_id} could not be resolved by pokemon-service"
                ) from exc
            pokemon_details.append(details)

            for raw_type in details.types:
                normalized_type = raw_type.strip().lower()
                if normalized_type not in seen_types:
                    seen_types.add(normalized_type)
                    unique_types.append(normalized_type)

        type_relations: dict[str, tuple[set[str], set[str], set[str]]] = {}
        for type_name in unique_types:
            try:
                type_data: TypeData = self._pokemon_client.get_type(type_name)
            except PokemonNotFoundError as exc:
                raise PokemonServiceBadGatewayError(
                    f"Type {type_name!r} could not be resolved by pokemon-service"
                ) from exc

            relations = type_data.damage_relations
            type_relations[type_name] = (
                {item.strip().lower() for item in relations.double_damage_from},
                {item.strip().lower() for item in relations.half_damage_from},
                {item.strip().lower() for item in relations.no_damage_from},
            )

        count = len(pokemon_details)
        stat_averages = StatAveragesResponse(
            hp=round(sum(p.stats.hp for p in pokemon_details) / count, 2),
            attack=round(sum(p.stats.attack for p in pokemon_details) / count, 2),
            defense=round(sum(p.stats.defense for p in pokemon_details) / count, 2),
            special_attack=round(
                sum(p.stats.special_attack for p in pokemon_details) / count, 2
            ),
            special_defense=round(
                sum(p.stats.special_defense for p in pokemon_details) / count, 2
            ),
            speed=round(sum(p.stats.speed for p in pokemon_details) / count, 2),
        )

        matchups: list[TypeMatchupItem] = []
        for attacking_type in ALL_POKEMON_TYPES:
            weak_members = 0
            resistant_members = 0
            immune_members = 0
            neutral_members = 0

            for pokemon in pokemon_details:
                multiplier = self._calculate_defensive_multiplier(
                    attacking_type=attacking_type,
                    defending_types=[t.strip().lower() for t in pokemon.types],
                    type_relations=type_relations,
                )
                if multiplier == 0.0:
                    immune_members += 1
                elif multiplier > 1.0:
                    weak_members += 1
                elif multiplier < 1.0:
                    resistant_members += 1
                else:
                    neutral_members += 1

            matchups.append(
                TypeMatchupItem(
                    attacking_type=attacking_type,
                    weak_members=weak_members,
                    resistant_members=resistant_members,
                    immune_members=immune_members,
                    neutral_members=neutral_members,
                )
            )

        weaknesses = [m.attacking_type for m in matchups if m.weak_members > 0]
        resistances = [m.attacking_type for m in matchups if m.resistant_members > 0]
        immunities = [m.attacking_type for m in matchups if m.immune_members > 0]

        return TeamAnalysisResponse(
            team_id=team.id,
            team_name=team.name,
            members_count=count,
            stat_averages=stat_averages,
            weaknesses=weaknesses,
            resistances=resistances,
            immunities=immunities,
            matchups=matchups,
        )

    @staticmethod
    def _calculate_defensive_multiplier(
        attacking_type: str,
        defending_types: list[str],
        type_relations: dict[str, tuple[set[str], set[str], set[str]]],
    ) -> float:
        multiplier = 1.0
        for defending_type in defending_types:
            double_from, half_from, no_from = type_relations[defending_type]
            if attacking_type in no_from:
                multiplier *= 0.0
            elif attacking_type in double_from:
                multiplier *= 2.0
            elif attacking_type in half_from:
                multiplier *= 0.5
            else:
                multiplier *= 1.0
        return multiplier
