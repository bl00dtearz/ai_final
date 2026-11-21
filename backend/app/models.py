"""Pydantic v2 models for the case file (PLAN.md section 4) and API payloads.

The case file is validated at load time: every id referenced anywhere must exist.
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# ---------- Case file ----------


class TimelineEntry(BaseModel):
    time: str
    event: str


class Truth(BaseModel):
    """Full truth. Used ONLY by the judge and the accusation check, never by suspects."""
    culprit_id: str
    motive_id: str
    key_evidence_ids: list[str] = Field(min_length=1)
    summary: str
    timeline: list[TimelineEntry]


class Motive(BaseModel):
    id: str
    label: str


class Evidence(BaseModel):
    id: str
    name: str
    kind: Literal["document", "tape", "photo", "object"] = "document"
    description: str
    found_at_start: bool = False


class UnlockCondition(BaseModel):
    """All listed parts must hold: every evidence id was presented to this suspect,
    and (if set) the suspect's nerves are at least the threshold."""
    evidence: list[str] = Field(default_factory=list)
    nerves_at_least: int | None = Field(default=None, ge=0, le=100)

    @field_validator("evidence", mode="before")
    @classmethod
    def _single_to_list(cls, v):
        # PLAN.md writes {"evidence": "E1"}; accept a single id too.
        return [v] if isinstance(v, str) else v

    @model_validator(mode="after")
    def _not_empty(self):
        if not self.evidence and self.nerves_at_least is None:
            raise ValueError("unlock_condition needs evidence and/or nerves_at_least")
        return self


class KnowledgeItem(BaseModel):
    """One fact a suspect knows. If `revealed_by` is set, the fact is NOT in the
    suspect's prompt until that secret unlocks: a model can't leak what it doesn't see."""
    text: str
    revealed_by: str | None = None


class Lie(BaseModel):
    id: str
    claim: str
    truth: str
    # evidence that proves this claim false: calling the lie out with it works ("Lie!" button)
    disproved_by: list[str] = Field(default_factory=list)


class Clue(BaseModel):
    """Something a suspect may let slip in conversation (PLAN.md: "discovered by asking
    the right suspects"). The suspect reports it in its JSON (`mentioned`); the server then
    adds `reveals_evidence` and opens every hotspot that `requires_clue` it (the evidence is
    picked up there). Safety net: when `auto_unlock` holds, the suspect is told to let it
    slip, so the case can always be solved."""
    id: str
    hint: str            # what the suspect may say (English, for the suspect prompt)
    lead: str = ""       # what the player is told when the clue is found
    reveals_evidence: list[str] = Field(default_factory=list)
    available_when: UnlockCondition | None = None  # None = from the start
    auto_unlock: UnlockCondition
    # Backup for the self-report: lower-case word stems (any language). If an offered
    # clue's keyword appears in the reply, the clue counts as mentioned.
    keywords: list[str] = Field(default_factory=list)


class Secret(BaseModel):
    id: str
    content: str
    unlock_condition: UnlockCondition
    reveals_evidence: list[str] = Field(default_factory=list)
    # short public statement for the deduction board once admitted ("Juno: heard a man's voice")
    testimony: str = ""


class Deduction(BaseModel):
    """Two facts on the board that together prove something. Card ids are evidence ids,
    "location/hotspot" keys, or secret ids (the admitted testimony)."""
    id: str
    cards: list[str] = Field(min_length=2, max_length=2)
    suspect_id: str          # who feels the pressure of this conclusion
    conclusion: str


class Suspect(BaseModel):
    id: str
    name: str
    role: str
    persona: str
    voice: str
    knowledge: list[KnowledgeItem]
    public_story: str
    lies: list[Lie] = Field(default_factory=list)
    secrets: list[Secret] = Field(default_factory=list)
    clues: list[Clue] = Field(default_factory=list)
    nerves_start: int = Field(ge=0, le=100)
    voice_blip_pitch: float = 1.0

    @field_validator("knowledge", mode="before")
    @classmethod
    def _plain_strings(cls, v):
        # A plain string is an always-known fact.
        return [{"text": x} if isinstance(x, str) else x for x in v]

    @model_validator(mode="after")
    def _gates_are_own_secrets(self):
        own = {s.id for s in self.secrets}
        for k in self.knowledge:
            if k.revealed_by is not None and k.revealed_by not in own:
                raise ValueError(f"suspect {self.id}: knowledge revealed_by unknown secret {k.revealed_by!r}")
        return self


class Hotspot(BaseModel):
    """A thing to look at in a location. Inspecting is free (no question, no LLM)."""
    id: str
    label: str
    text: str
    x: float = Field(ge=0, le=100)   # position on the scene, percent
    y: float = Field(ge=0, le=100)
    requires_clue: str | None = None  # locked until this clue is found
    locked_text: str = ""
    reveals_evidence: list[str] = Field(default_factory=list)


class Location(BaseModel):
    id: str
    kind: Literal["interrogation", "scene"] = "scene"
    name: str
    description: str
    hotspots: list[Hotspot] = Field(default_factory=list)


class Victim(BaseModel):
    name: str
    description: str


Lang = Literal["en", "ru"]
LANGUAGE_NAMES = {"en": "English", "ru": "Russian"}


class EvidenceText(BaseModel):
    name: str
    description: str


class SuspectText(BaseModel):
    name: str
    role: str


class HotspotText(BaseModel):
    label: str
    text: str
    locked_text: str = ""


class LocationText(BaseModel):
    name: str
    description: str
    hotspots: dict[str, HotspotText] = Field(default_factory=dict)


class Translation(BaseModel):
    """Player-visible texts in another language. The truth itself (ids, culprit,
    key evidence) is not duplicated; only how it is shown to the player."""
    title: str
    intro: str
    motives: dict[str, str]
    evidence: dict[str, EvidenceText]
    suspects: dict[str, SuspectText]
    summary: str
    timeline: list[str]
    glossary: dict[str, str] = Field(default_factory=dict)  # how names are written in this language
    locations: dict[str, LocationText] = Field(default_factory=dict)
    leads: dict[str, str] = Field(default_factory=dict)       # clue id -> lead text
    testimonies: dict[str, str] = Field(default_factory=dict) # secret id -> testimony
    deductions: dict[str, str] = Field(default_factory=dict)  # deduction id -> conclusion
    questions: list[str] = Field(default_factory=list)        # quick questions
    epilogues: dict[str, str] = Field(default_factory=dict)   # "solved" / suspect id -> text


class Case(BaseModel):
    id: str
    title: str
    setting: str
    intro: str
    victim: Victim
    truth: Truth
    motives: list[Motive]
    evidence: list[Evidence]
    suspects: list[Suspect]
    locations: list[Location] = Field(default_factory=list)
    deductions: list[Deduction] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)   # quick questions offered to the player
    # epilogue after the accusation: "solved" (right culprit) or the wrongly accused suspect's id
    epilogues: dict[str, str] = Field(default_factory=dict)
    i18n: dict[Lang, Translation] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check_references(self):
        suspect_ids = [s.id for s in self.suspects]
        evidence_ids = [e.id for e in self.evidence]
        motive_ids = [m.id for m in self.motives]
        for label, ids in (("suspect", suspect_ids), ("evidence", evidence_ids), ("motive", motive_ids)):
            if len(ids) != len(set(ids)):
                raise ValueError(f"duplicate {label} id")

        if self.truth.culprit_id not in suspect_ids:
            raise ValueError(f"truth.culprit_id {self.truth.culprit_id!r} is not a suspect")
        if self.truth.motive_id not in motive_ids:
            raise ValueError(f"truth.motive_id {self.truth.motive_id!r} is not a motive")
        for eid in self.truth.key_evidence_ids:
            if eid not in evidence_ids:
                raise ValueError(f"truth.key_evidence_ids: unknown evidence {eid!r}")

        item_ids: list[str] = []
        for s in self.suspects:
            item_ids += [lie.id for lie in s.lies] + [sec.id for sec in s.secrets] + [c.id for c in s.clues]
            for sec in s.secrets:
                for eid in sec.unlock_condition.evidence + sec.reveals_evidence:
                    if eid not in evidence_ids:
                        raise ValueError(f"secret {sec.id}: unknown evidence {eid!r}")
            for clue in s.clues:
                conds = [clue.auto_unlock] + ([clue.available_when] if clue.available_when else [])
                for eid in clue.reveals_evidence + [e for c in conds for e in c.evidence]:
                    if eid not in evidence_ids:
                        raise ValueError(f"clue {clue.id}: unknown evidence {eid!r}")
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("duplicate lie/secret/clue id")

        clue_ids = {c.id for s in self.suspects for c in s.clues}
        loc_ids = [loc.id for loc in self.locations]
        if len(loc_ids) != len(set(loc_ids)):
            raise ValueError("duplicate location id")
        opened = set()
        for loc in self.locations:
            hs_ids = [h.id for h in loc.hotspots]
            if len(hs_ids) != len(set(hs_ids)):
                raise ValueError(f"location {loc.id}: duplicate hotspot id")
            for h in loc.hotspots:
                if h.requires_clue is not None:
                    if h.requires_clue not in clue_ids:
                        raise ValueError(f"hotspot {loc.id}/{h.id}: unknown clue {h.requires_clue!r}")
                    opened.add(h.requires_clue)
                for eid in h.reveals_evidence:
                    if eid not in evidence_ids:
                        raise ValueError(f"hotspot {loc.id}/{h.id}: unknown evidence {eid!r}")
        for s in self.suspects:
            for clue in s.clues:
                if not clue.reveals_evidence and clue.id not in opened:
                    raise ValueError(f"clue {clue.id} neither reveals evidence nor opens a hotspot")
            for lie in s.lies:
                for eid in lie.disproved_by:
                    if eid not in evidence_ids:
                        raise ValueError(f"lie {lie.id}: unknown evidence {eid!r}")

        card_ids = set(evidence_ids) | {f"{loc.id}/{h.id}" for loc in self.locations for h in loc.hotspots}             | {sec.id for s in self.suspects for sec in s.secrets if sec.testimony}
        ded_ids = [d.id for d in self.deductions]
        if len(ded_ids) != len(set(ded_ids)):
            raise ValueError("duplicate deduction id")
        for d in self.deductions:
            if d.suspect_id not in suspect_ids:
                raise ValueError(f"deduction {d.id}: unknown suspect {d.suspect_id!r}")
            for c in d.cards:
                if c not in card_ids:
                    raise ValueError(f"deduction {d.id}: unknown card {c!r}")
            if d.cards[0] == d.cards[1]:
                raise ValueError(f"deduction {d.id}: a card can't be linked to itself")
        for key in self.epilogues:
            if key != "solved" and key not in suspect_ids:
                raise ValueError(f"epilogue {key!r} is neither 'solved' nor a suspect")

        # a translation must cover exactly the same ids
        for lang, tr in self.i18n.items():
            for label, got, want in (("motives", tr.motives, motive_ids),
                                     ("evidence", tr.evidence, evidence_ids),
                                     ("suspects", tr.suspects, suspect_ids)):
                if set(got) != set(want):
                    raise ValueError(f"i18n.{lang}.{label}: ids don't match the case")
            if len(tr.timeline) != len(self.truth.timeline):
                raise ValueError(f"i18n.{lang}.timeline: length doesn't match truth.timeline")
            if self.locations:
                if set(tr.locations) != set(loc_ids):
                    raise ValueError(f"i18n.{lang}.locations: ids don't match the case")
                for loc in self.locations:
                    if set(tr.locations[loc.id].hotspots) != {h.id for h in loc.hotspots}:
                        raise ValueError(f"i18n.{lang}.locations.{loc.id}: hotspot ids don't match")
            if set(tr.leads) != {c.id for s in self.suspects for c in s.clues if c.lead}:
                raise ValueError(f"i18n.{lang}.leads: ids don't match the clues")
            if set(tr.testimonies) != {sec.id for s in self.suspects for sec in s.secrets if sec.testimony}:
                raise ValueError(f"i18n.{lang}.testimonies: ids don't match the secrets")
            if set(tr.deductions) != set(ded_ids):
                raise ValueError(f"i18n.{lang}.deductions: ids don't match the case")
            if set(tr.epilogues) != set(self.epilogues):
                raise ValueError(f"i18n.{lang}.epilogues: keys don't match the case")
            if len(tr.questions) != len(self.questions):
                raise ValueError(f"i18n.{lang}.questions: length doesn't match")
        return self

    def suspect(self, suspect_id: str) -> Suspect:
        return next(s for s in self.suspects if s.id == suspect_id)

    def evidence_item(self, evidence_id: str) -> Evidence:
        return next(e for e in self.evidence if e.id == evidence_id)

    def location(self, location_id: str) -> Location:
        return next(loc for loc in self.locations if loc.id == location_id)

    def clue(self, clue_id: str) -> Clue:
        return next(c for s in self.suspects for c in s.clues if c.id == clue_id)


# ---------- API payloads ----------


PLAYER_ID = r"^[0-9a-fA-F-]{8,64}$"  # anonymous id made by the browser (crypto.randomUUID)


class NewGameRequest(BaseModel):
    case_id: str = "case_01_last_take"
    lang: Lang = "en"
    player_id: str | None = Field(default=None, pattern=PLAYER_ID)


class AskRequest(BaseModel):
    suspect_id: str
    text: str = Field(min_length=1, max_length=500)


class PresentRequest(BaseModel):
    suspect_id: str
    evidence_id: str


class CalloutRequest(BaseModel):
    """The player says the suspect is lying and backs it with a piece of evidence."""
    suspect_id: str
    evidence_id: str


class DeduceRequest(BaseModel):
    """Link two cards on the deduction board."""
    a: str = Field(min_length=1, max_length=80)
    b: str = Field(min_length=1, max_length=80)


class AccuseRequest(BaseModel):
    culprit_id: str
    motive_id: str
    evidence_id: str


class InspectRequest(BaseModel):
    location_id: str
    hotspot_id: str
