from pydantic import BaseModel


class TypeSummary(BaseModel):
    name: str


class TypeList(BaseModel):
    count: int
    results: list[TypeSummary]


class DamageRelations(BaseModel):
    double_damage_from: list[str]
    half_damage_from: list[str]
    no_damage_from: list[str]


class TypeDetails(TypeSummary):
    damage_relations: DamageRelations
