from __future__ import annotations

import os
import sys
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVICE_ROOT))

from app.clients.pokemon_client import (  # noqa: E402
    PokemonNotFoundError,
    PokemonServiceBadGatewayError,
    PokemonServiceUnavailableError,
)
from app.database import Base, create_db_engine, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Team, TeamPokemon  # noqa: E402, F401
from app.routes.dependencies import (  # noqa: E402
    get_db_readiness_checker,
    get_pokemon_client,
)
from app.schemas.pokemon import (  # noqa: E402
    PokemonData,
    PokemonStats,
    TypeDamageRelations,
    TypeData,
    TypeListData,
    TypeListItem,
)

SAMPLE_POKEMON: dict[int, PokemonData] = {
    1: PokemonData(
        id=1,
        name="bulbasaur",
        height=7,
        weight=69,
        types=["grass", "poison"],
        abilities=["overgrow", "chlorophyll"],
        stats=PokemonStats(
            hp=45,
            attack=49,
            defense=49,
            special_attack=65,
            special_defense=65,
            speed=45,
        ),
    ),
    3: PokemonData(
        id=3,
        name="venusaur",
        height=20,
        weight=1000,
        types=["grass", "poison"],
        abilities=["overgrow", "chlorophyll"],
        stats=PokemonStats(
            hp=80,
            attack=82,
            defense=83,
            special_attack=100,
            special_defense=100,
            speed=80,
        ),
    ),
    6: PokemonData(
        id=6,
        name="charizard",
        height=17,
        weight=905,
        types=["fire", "flying"],
        abilities=["blaze", "solar-power"],
        stats=PokemonStats(
            hp=78,
            attack=84,
            defense=78,
            special_attack=109,
            special_defense=85,
            speed=100,
        ),
    ),
    7: PokemonData(
        id=7,
        name="squirtle",
        height=5,
        weight=90,
        types=["water"],
        abilities=["torrent", "rain-dish"],
        stats=PokemonStats(
            hp=44,
            attack=48,
            defense=65,
            special_attack=50,
            special_defense=64,
            speed=43,
        ),
    ),
    25: PokemonData(
        id=25,
        name="pikachu",
        height=4,
        weight=60,
        types=["electric"],
        abilities=["static", "lightning-rod"],
        stats=PokemonStats(
            hp=35,
            attack=55,
            defense=40,
            special_attack=50,
            special_defense=50,
            speed=90,
        ),
    ),
    68: PokemonData(
        id=68,
        name="machamp",
        height=16,
        weight=1300,
        types=["fighting"],
        abilities=["guts", "no-guard"],
        stats=PokemonStats(
            hp=90,
            attack=130,
            defense=80,
            special_attack=65,
            special_defense=85,
            speed=55,
        ),
    ),
    94: PokemonData(
        id=94,
        name="gengar",
        height=15,
        weight=405,
        types=["ghost", "poison"],
        abilities=["cursed-body"],
        stats=PokemonStats(
            hp=60,
            attack=65,
            defense=60,
            special_attack=130,
            special_defense=75,
            speed=110,
        ),
    ),
    130: PokemonData(
        id=130,
        name="gyarados",
        height=65,
        weight=2350,
        types=["water", "flying"],
        abilities=["intimidate", "moxie"],
        stats=PokemonStats(
            hp=95,
            attack=125,
            defense=79,
            special_attack=60,
            special_defense=100,
            speed=81,
        ),
    ),
    142: PokemonData(
        id=142,
        name="aerodactyl",
        height=18,
        weight=590,
        types=["rock", "flying"],
        abilities=["rock-head", "pressure", "unnerve"],
        stats=PokemonStats(
            hp=80,
            attack=105,
            defense=65,
            special_attack=60,
            special_defense=75,
            speed=130,
        ),
    ),
    143: PokemonData(
        id=143,
        name="snorlax",
        height=21,
        weight=4600,
        types=["normal"],
        abilities=["immunity", "thick-fat"],
        stats=PokemonStats(
            hp=160,
            attack=110,
            defense=65,
            special_attack=65,
            special_defense=110,
            speed=30,
        ),
    ),
    149: PokemonData(
        id=149,
        name="dragonite",
        height=22,
        weight=2100,
        types=["dragon", "flying"],
        abilities=["inner-focus", "multiscale"],
        stats=PokemonStats(
            hp=91,
            attack=134,
            defense=95,
            special_attack=100,
            special_defense=100,
            speed=80,
        ),
    ),
}

SAMPLE_TYPES: dict[str, TypeData] = {
    "normal": TypeData(
        name="normal",
        damage_relations=TypeDamageRelations(
            double_damage_from=["fighting"],
            half_damage_from=[],
            no_damage_from=["ghost"],
        ),
    ),
    "fire": TypeData(
        name="fire",
        damage_relations=TypeDamageRelations(
            double_damage_from=["water", "ground", "rock"],
            half_damage_from=["fire", "grass", "ice", "bug", "steel", "fairy"],
            no_damage_from=[],
        ),
    ),
    "flying": TypeData(
        name="flying",
        damage_relations=TypeDamageRelations(
            double_damage_from=["electric", "ice", "rock"],
            half_damage_from=["grass", "fighting", "bug"],
            no_damage_from=["ground"],
        ),
    ),
    "water": TypeData(
        name="water",
        damage_relations=TypeDamageRelations(
            double_damage_from=["electric", "grass"],
            half_damage_from=["fire", "water", "ice", "steel"],
            no_damage_from=[],
        ),
    ),
    "grass": TypeData(
        name="grass",
        damage_relations=TypeDamageRelations(
            double_damage_from=["fire", "ice", "poison", "flying", "bug"],
            half_damage_from=["water", "electric", "grass", "ground"],
            no_damage_from=[],
        ),
    ),
    "poison": TypeData(
        name="poison",
        damage_relations=TypeDamageRelations(
            double_damage_from=["ground", "psychic"],
            half_damage_from=["grass", "fighting", "poison", "bug", "fairy"],
            no_damage_from=[],
        ),
    ),
    "ghost": TypeData(
        name="ghost",
        damage_relations=TypeDamageRelations(
            double_damage_from=["ghost", "dark"],
            half_damage_from=["poison", "bug"],
            no_damage_from=["normal", "fighting"],
        ),
    ),
    "electric": TypeData(
        name="electric",
        damage_relations=TypeDamageRelations(
            double_damage_from=["ground"],
            half_damage_from=["electric", "flying", "steel"],
            no_damage_from=[],
        ),
    ),
    "fighting": TypeData(
        name="fighting",
        damage_relations=TypeDamageRelations(
            double_damage_from=["flying", "psychic", "fairy"],
            half_damage_from=["bug", "rock", "dark"],
            no_damage_from=[],
        ),
    ),
    "dragon": TypeData(
        name="dragon",
        damage_relations=TypeDamageRelations(
            double_damage_from=["ice", "dragon", "fairy"],
            half_damage_from=["fire", "water", "electric", "grass"],
            no_damage_from=[],
        ),
    ),
}


class FakePokemonClient:
    def __init__(self) -> None:
        self._by_id: dict[int, PokemonData] = dict(SAMPLE_POKEMON)
        self._by_name: dict[str, PokemonData] = {
            item.name: item for item in SAMPLE_POKEMON.values()
        }
        self._types: dict[str, TypeData] = dict(SAMPLE_TYPES)
        self.pokemon_calls: list[str] = []
        self.type_calls: list[str] = []
        self.fail_pokemon_with: Exception | None = None
        self.fail_type_with: Exception | None = None

    def get_pokemon(self, identifier: str | int) -> PokemonData:
        key = str(identifier).strip().lower()
        self.pokemon_calls.append(key)
        if self.fail_pokemon_with is not None:
            raise self.fail_pokemon_with
        if key.isdigit():
            pokemon = self._by_id.get(int(key))
        else:
            pokemon = self._by_name.get(key)
        if pokemon is None:
            raise PokemonNotFoundError(f"Pokemon {identifier!r} not found")
        return pokemon

    def list_types(self) -> TypeListData:
        if self.fail_type_with is not None:
            raise self.fail_type_with
        items = [TypeListItem(name=name) for name in sorted(self._types)]
        return TypeListData(count=len(items), results=items)

    def get_type(self, type_name: str) -> TypeData:
        key = type_name.strip().lower()
        self.type_calls.append(key)
        if self.fail_type_with is not None:
            raise self.fail_type_with
        type_data = self._types.get(key)
        if type_data is None:
            raise PokemonNotFoundError(f"Type {type_name!r} not found")
        return type_data

    def set_bad_gateway(self, *, on_type: bool = False) -> None:
        err = PokemonServiceBadGatewayError("Upstream 502")
        if on_type:
            self.fail_type_with = err
        else:
            self.fail_pokemon_with = err

    def set_unavailable(self, *, on_type: bool = False) -> None:
        err = PokemonServiceUnavailableError("Upstream unavailable")
        if on_type:
            self.fail_type_with = err
        else:
            self.fail_pokemon_with = err


@pytest.fixture()
def db_engine() -> Generator[Engine, None, None]:
    test_db_url = os.getenv("TEST_DATABASE_URL", "sqlite:///:memory:")
    engine = create_db_engine(test_db_url)
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db_session_factory(db_engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@pytest.fixture()
def fake_pokemon_client() -> FakePokemonClient:
    return FakePokemonClient()


@pytest.fixture()
def app(
    db_engine: Engine,
    db_session_factory: sessionmaker[Session],
    fake_pokemon_client: FakePokemonClient,
):
    application = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    def check_test_db() -> bool:
        try:
            with db_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True
        except Exception:
            return False

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_pokemon_client] = lambda: fake_pokemon_client
    application.dependency_overrides[get_db_readiness_checker] = lambda: check_test_db
    return application


@pytest.fixture()
def client(app) -> Generator[TestClient, None, None]:
    with TestClient(app) as test_client:
        yield test_client
