"""City map and campaign: which incidents of Port Lumen are open for a player.

Incidents and their unlock rules live in cases/map.json. Only incidents with a
`case_id` are playable; the others are teasers (name, district, description).
A rule holds if ANY finished game of the player satisfies it (unlocks are kept).
"""
import json
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .config import CASES_DIR
from .game import GameState


class UnlockRule(BaseModel):
    always: bool = False
    after: str | None = None                       # a case id that must be finished
    result: Literal["any", "correct", "wrong"] = "any"
    min_questions_left: int | None = None
    evidence: list[str] = Field(default_factory=list)  # evidence found in that game
    solved_count: int | None = None                # number of different cases solved

    @model_validator(mode="after")
    def _one_kind(self):
        if not (self.always or self.after or self.solved_count):
            raise ValueError("unlock rule needs always, after or solved_count")
        return self


class IncidentText(BaseModel):
    name: str
    district: str
    teaser: str
    hint: str = ""


class Incident(BaseModel):
    id: str
    case_id: str | None = None
    x: float = Field(ge=0, le=100)
    y: float = Field(ge=0, le=100)
    name: str
    district: str
    teaser: str
    hint: str = ""
    unlock: UnlockRule


class MapTranslation(BaseModel):
    city: str
    incidents: dict[str, IncidentText]


class CityMap(BaseModel):
    city: str
    incidents: list[Incident]
    i18n: dict[str, MapTranslation] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self):
        ids = [i.id for i in self.incidents]
        if len(ids) != len(set(ids)):
            raise ValueError("duplicate incident id")
        for inc in self.incidents:
            if inc.case_id and not (CASES_DIR / f"{inc.case_id}.json").exists():
                raise ValueError(f"incident {inc.id}: case file {inc.case_id!r} not found")
        for lang, tr in self.i18n.items():
            if set(tr.incidents) != set(ids):
                raise ValueError(f"map i18n.{lang}: incident ids don't match")
        return self


@lru_cache(maxsize=1)
def load_map() -> CityMap:
    with open(CASES_DIR / "map.json", encoding="utf-8") as f:
        return CityMap.model_validate(json.load(f))


def _game_satisfies(g: GameState, rule: UnlockRule) -> bool:
    if g.case_id != rule.after or g.accusation is None:
        return False
    if rule.result == "correct" and not g.accusation.correct:
        return False
    if rule.result == "wrong" and g.accusation.culprit_correct:
        return False
    if rule.min_questions_left is not None and g.questions_left < rule.min_questions_left:
        return False
    return all(e in g.evidence_found for e in rule.evidence)


def solved_cases(games: list[GameState]) -> set[str]:
    return {g.case_id for g in games if g.accusation and g.accusation.correct}


def is_unlocked(rule: UnlockRule, games: list[GameState]) -> bool:
    if rule.always:
        return True
    if rule.solved_count is not None:
        return len(solved_cases(games)) >= rule.solved_count
    return any(_game_satisfies(g, rule) for g in games)


def campaign_view(games: list[GameState], lang: str = "en") -> dict:
    """Map for one player. status: open | solved | coming_soon | locked."""
    cmap = load_map()
    tr = cmap.i18n.get(lang)
    solved = solved_cases(games)
    out = []
    for inc in cmap.incidents:
        t = tr.incidents[inc.id] if tr else inc
        unlocked = is_unlocked(inc.unlock, games)
        if not unlocked:
            status = "locked"
        elif inc.case_id is None:
            status = "coming_soon"
        else:
            status = "solved" if inc.case_id in solved else "open"
        out.append({
            "id": inc.id, "x": inc.x, "y": inc.y, "status": status, "case_id": inc.case_id,
            "district": t.district,
            # locked incidents keep their mystery: only the district and the hint are shown
            "name": t.name if unlocked else "???",
            "teaser": t.teaser if unlocked else "",
            "hint": t.hint if not unlocked else "",
        })
    return {"city": tr.city if tr else cmap.city, "incidents": out}


def case_is_open(case_id: str, games: list[GameState]) -> bool:
    return any(inc.case_id == case_id and is_unlocked(inc.unlock, games) for inc in load_map().incidents)
