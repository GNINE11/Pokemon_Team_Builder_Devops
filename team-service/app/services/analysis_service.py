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
from app.schemas.pokemon import PokemonData
from app.schemas.recommendation import (
    PokemonRecommendation,
    RecommendationOpponent,
    TeamRecommendationResponse,
)
from app.services.team_service import TeamNotFoundError

type TypeRelations = dict[str, tuple[set[str], set[str], set[str]]]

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


class EmptyTeamError(Exception):
    """Raised when a recommendation has no team members to compare."""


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

        pokemon_details = [self._get_member_details(member.pokemon_id) for member in team.pokemon]
        defending_types = [
            pokemon_type.strip().lower()
            for details in pokemon_details
            for pokemon_type in details.types
        ]
        type_relations = self._get_type_relations(defending_types)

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

    def recommend_pokemon(
        self, team_id: int, opponent_identifier: str
    ) -> TeamRecommendationResponse:
        team = self._repository.get_by_id(team_id)
        if team is None:
            raise TeamNotFoundError(f"Team {team_id} not found")

        member_ids = [member.pokemon_id for member in team.pokemon]
        if not member_ids:
            raise EmptyTeamError(f"Team {team_id} has no Pokemon")

        self._repository.session.rollback()
        opponent = self._pokemon_client.get_pokemon(opponent_identifier)
        if not opponent.types:
            raise PokemonServiceBadGatewayError(f"Pokemon {opponent.id} has no types")

        defending_types = [pokemon_type.strip().lower() for pokemon_type in opponent.types]
        type_relations = self._get_type_relations(defending_types)
        candidates = [
            self._recommendation_for(
                opponent if member_id == opponent.id else self._get_member_details(member_id),
                defending_types,
                type_relations,
            )
            for member_id in sorted(member_ids)
        ]
        best_multiplier = max(candidate.effectiveness_multiplier for candidate in candidates)

        return TeamRecommendationResponse(
            team_id=team_id,
            opponent=RecommendationOpponent(
                id=opponent.id,
                name=opponent.name,
                types=opponent.types,
            ),
            recommendations=[
                candidate
                for candidate in candidates
                if candidate.effectiveness_multiplier == best_multiplier
            ],
        )

    def _recommendation_for(
        self, pokemon: PokemonData, defending_types: list[str], type_relations: TypeRelations
    ) -> PokemonRecommendation:
        if not pokemon.types:
            raise PokemonServiceBadGatewayError(f"Pokemon {pokemon.id} has no types")

        attack_types = [pokemon_type.strip().lower() for pokemon_type in pokemon.types]
        multipliers = {
            attack_type: self._calculate_defensive_multiplier(
                attack_type, defending_types, type_relations
            )
            for attack_type in attack_types
        }
        best_type = max(multipliers, key=multipliers.__getitem__)
        return PokemonRecommendation(
            pokemon_id=pokemon.id,
            name=pokemon.name,
            types=pokemon.types,
            best_attack_type=best_type,
            effectiveness_multiplier=multipliers[best_type],
        )

    def _get_member_details(self, pokemon_id: int) -> PokemonData:
        try:
            return self._pokemon_client.get_pokemon(pokemon_id)
        except PokemonNotFoundError as exc:
            raise PokemonServiceBadGatewayError(
                f"Pokemon {pokemon_id} could not be resolved by pokemon-service"
            ) from exc

    def _get_type_relations(self, defending_types: list[str]) -> TypeRelations:
        type_relations: TypeRelations = {}
        for type_name in dict.fromkeys(defending_types):
            try:
                relations = self._pokemon_client.get_type(type_name).damage_relations
            except PokemonNotFoundError as exc:
                raise PokemonServiceBadGatewayError(
                    f"Type {type_name!r} could not be resolved by pokemon-service"
                ) from exc

            type_relations[type_name] = (
                {item.strip().lower() for item in relations.double_damage_from},
                {item.strip().lower() for item in relations.half_damage_from},
                {item.strip().lower() for item in relations.no_damage_from},
            )
        return type_relations

    @staticmethod
    def _calculate_defensive_multiplier(
        attacking_type: str,
        defending_types: list[str],
        type_relations: TypeRelations,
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
