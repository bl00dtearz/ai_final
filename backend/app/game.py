"""Game state and rules (CLAUDE.md "Game rules"). Everything here is enforced
server-side, and this module has no LLM calls and no I/O, so it is easy to test.

Flow for one ask/present (see main.py):
  copy state -> spend question -> nerves -> unlocks -> build suspect slice -> LLM
  -> if the LLM fails, the copy is thrown away (no question spent).
"""
import uuid

from pydantic import BaseModel, Field

from .config import ACTIVE_SUBSET, MAX_QUESTIONS
from .models import LANGUAGE_NAMES, Case, Clue, Lang, Secret, UnlockCondition

# Nerves bumps (CLAUDE.md: nerves rise on pressure, caught lies and relevant evidence).
NERVES_PER_QUESTION = 5
NERVES_RELEVANT_EVIDENCE = 15
NERVES_OTHER_EVIDENCE = 2
NERVES_CAUGHT_LIE = 10           # a secret unlocked: the suspect was caught
# "Pressure": how the suspect itself says it feels after the question (emotion_hint).
NERVES_PRESSURE = {"calm": 0, "nervous": 2, "angry": 4, "broken": 6}

# Accusation score parts (sum = 100).
SCORE_CULPRIT, SCORE_MOTIVE, SCORE_EVIDENCE = 60, 20, 20


class RuleError(Exception):
    """A move the rules don't allow. `status` is the HTTP status main.py returns."""

    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


class SuspectState(BaseModel):
    nerves: int
    presented: list[str] = Field(default_factory=list)  # evidence shown to this suspect
    unlocked: list[str] = Field(default_factory=list)   # secret ids


class AccusationResult(BaseModel):
    correct: bool
    culprit_correct: bool
    motive_correct: bool
    evidence_correct: bool
    score: int
    reveal: dict


class GameState(BaseModel):
    id: str
    case_id: str
    questions_left: int
    evidence_found: list[str]
    suspects: dict[str, SuspectState]
    accusation: AccusationResult | None = None
    cost_usd: float = 0.0  # LLM cost of this game so far
    lang: Lang = "en"
    clues_found: list[str] = Field(default_factory=list)
    inspected: list[str] = Field(default_factory=list)   # "location/hotspot"
    player_id: str | None = None                         # anonymous, for the city map

    @property
    def finished(self) -> bool:
        return self.accusation is not None


# ---------- helpers ----------

def active_suspect_ids(case: Case) -> list[str]:
    ids = [s.id for s in case.suspects]
    return ids if ACTIVE_SUBSET is None else [i for i in ids if i in ACTIVE_SUBSET["active_suspects"]]


def active_evidence_ids(case: Case) -> list[str]:
    ids = [e.id for e in case.evidence]
    return ids if ACTIVE_SUBSET is None else [i for i in ids if i in ACTIVE_SUBSET["active_evidence"]]


def emotion_for(nerves: int) -> str:
    """calm < 30 <= nervous < 60 <= angry < 85 <= broken"""
    if nerves < 30:
        return "calm"
    if nerves < 60:
        return "nervous"
    if nerves < 85:
        return "angry"
    return "broken"


def _clamp(n: int) -> int:
    return max(0, min(100, n))


# ---------- player-visible texts in the game's language ----------

def text_title(case: Case, lang: str) -> str:
    tr = case.i18n.get(lang)
    return tr.title if tr else case.title


def text_intro(case: Case, lang: str) -> str:
    tr = case.i18n.get(lang)
    return tr.intro if tr else case.intro


def text_evidence(case: Case, evidence_id: str, lang: str) -> dict:
    ev = case.evidence_item(evidence_id).model_dump()
    tr = case.i18n.get(lang)
    if tr:
        ev.update(tr.evidence[evidence_id].model_dump())
    return ev


def text_suspect(case: Case, suspect_id: str, lang: str) -> dict:
    sus = case.suspect(suspect_id)
    tr = case.i18n.get(lang)
    if tr:
        return tr.suspects[suspect_id].model_dump()
    return {"name": sus.name, "role": sus.role}


def text_motive(case: Case, motive_id: str, lang: str) -> str:
    tr = case.i18n.get(lang)
    if tr:
        return tr.motives[motive_id]
    return next(m.label for m in case.motives if m.id == motive_id)


# ---------- creating a game ----------

def new_game(case: Case, lang: Lang = "en", player_id: str | None = None) -> GameState:
    active_ev = active_evidence_ids(case)
    return GameState(
        id=uuid.uuid4().hex,
        case_id=case.id,
        lang=lang,
        player_id=player_id,
        questions_left=MAX_QUESTIONS,
        evidence_found=[e.id for e in case.evidence if e.found_at_start and e.id in active_ev],
        suspects={sid: SuspectState(nerves=case.suspect(sid).nerves_start)
                  for sid in active_suspect_ids(case)},
    )


# ---------- moves ----------

def _check_move(state: GameState, case: Case, suspect_id: str) -> None:
    if state.finished:
        raise RuleError("The case is closed.")
    if suspect_id not in state.suspects:
        raise RuleError(f"Unknown suspect {suspect_id!r}", status=400)
    if state.questions_left <= 0:
        raise RuleError("No questions left. Time to make your accusation.")


def ask(state: GameState, case: Case, suspect_id: str) -> list[str]:
    """Apply the rule effects of a question. Returns newly unlocked secret ids."""
    _check_move(state, case, suspect_id)
    state.questions_left -= 1
    s = state.suspects[suspect_id]
    s.nerves = _clamp(s.nerves + NERVES_PER_QUESTION)
    return _unlock_and_shake(state, case, suspect_id)


def present(state: GameState, case: Case, suspect_id: str, evidence_id: str) -> list[str]:
    """Present evidence (costs 1 question). Returns newly unlocked secret ids."""
    _check_move(state, case, suspect_id)
    if evidence_id not in state.evidence_found:
        raise RuleError(f"You don't have evidence {evidence_id!r}", status=400)
    state.questions_left -= 1
    s = state.suspects[suspect_id]
    if evidence_id not in s.presented:
        s.presented.append(evidence_id)
    relevant = any(evidence_id in sec.unlock_condition.evidence
                   for sec in case.suspect(suspect_id).secrets)
    s.nerves = _clamp(s.nerves + (NERVES_RELEVANT_EVIDENCE if relevant else NERVES_OTHER_EVIDENCE))
    return _unlock_and_shake(state, case, suspect_id)


def _unlock_and_shake(state: GameState, case: Case, suspect_id: str) -> list[str]:
    """Unlock secrets; being caught (a secret unlocked) shakes the suspect.
    Unlocks are checked once per move, so a nerves-only secret this bump reaches
    unlocks on the next move (and is admitted then, with its stage note)."""
    newly = check_unlocks(state, case, suspect_id)
    if newly:
        s = state.suspects[suspect_id]
        s.nerves = _clamp(s.nerves + NERVES_CAUGHT_LIE * len(newly))
    return newly


def apply_caught(state: GameState, suspect_id: str) -> None:
    """The judge found a self-contradiction the player caught: like a caught lie."""
    s = state.suspects[suspect_id]
    s.nerves = _clamp(s.nerves + NERVES_CAUGHT_LIE)


def apply_pressure(state: GameState, suspect_id: str, emotion_hint: str) -> int:
    """After the reply: the suspect's own emotion_hint is the pressure signal.
    Returns the bump applied."""
    bump = NERVES_PRESSURE.get(emotion_hint, 0)
    s = state.suspects[suspect_id]
    s.nerves = _clamp(s.nerves + bump)
    return bump


def cond_met(cond: UnlockCondition, s: SuspectState) -> bool:
    """All parts must hold: every listed evidence was shown to this suspect, and nerves high enough."""
    if not all(e in s.presented for e in cond.evidence):
        return False
    if cond.nerves_at_least is not None and s.nerves < cond.nerves_at_least:
        return False
    return True


def condition_met(secret: Secret, s: SuspectState) -> bool:
    return cond_met(secret.unlock_condition, s)


def _reveal(state: GameState, case: Case, evidence_ids: list[str]) -> None:
    active_ev = active_evidence_ids(case)
    for eid in evidence_ids:
        if eid in active_ev and eid not in state.evidence_found:
            state.evidence_found.append(eid)


def check_unlocks(state: GameState, case: Case, suspect_id: str) -> list[str]:
    s = state.suspects[suspect_id]
    newly = []
    for sec in case.suspect(suspect_id).secrets:
        if sec.id not in s.unlocked and condition_met(sec, s):
            s.unlocked.append(sec.id)
            newly.append(sec.id)
            _reveal(state, case, sec.reveals_evidence)
    return newly


# ---------- clues: evidence found by talking ----------

def clue_evidence(case: Case, clue: Clue) -> list[str]:
    """All evidence a clue leads to: given directly, or lying at hotspots it opens."""
    via_places = [e for loc in case.locations for h in loc.hotspots
                  if h.requires_clue == clue.id for e in h.reveals_evidence]
    return clue.reveals_evidence + via_places


def available_clues(case: Case, state: GameState, suspect_id: str) -> list[Clue]:
    """Clues this suspect may let slip right now: not found yet, available, and
    still useful (at least one of their evidence items is not found yet)."""
    s = state.suspects[suspect_id]
    active_ev = active_evidence_ids(case)
    out = []
    for clue in case.suspect(suspect_id).clues:
        if clue.id in state.clues_found:
            continue
        if clue.available_when and not cond_met(clue.available_when, s):
            continue
        if all(e in state.evidence_found or e not in active_ev for e in clue_evidence(case, clue)):
            continue
        out.append(clue)
    return out


def force_clues(state: GameState, case: Case, suspect_id: str) -> list[Clue]:
    """Safety net: clues whose `auto_unlock` holds are found now (the suspect is told
    to let them slip in this reply). Keeps the case solvable even if the model never
    mentions the clue on its own."""
    s = state.suspects[suspect_id]
    forced = [c for c in available_clues(case, state, suspect_id) if cond_met(c.auto_unlock, s)]
    for clue in forced:
        state.clues_found.append(clue.id)
        _reveal(state, case, clue.reveals_evidence)
    return forced


def keyword_mentions(case: Case, offered: list[str], reply: str) -> list[str]:
    """Free backup for the model's self-report: small models sometimes mention a clue
    but forget to list its id. Only offered clues are checked."""
    text = reply.lower()
    hits = []
    for sus in case.suspects:
        for clue in sus.clues:
            if clue.id in offered and any(k in text for k in clue.keywords):
                hits.append(clue.id)
    return hits


def apply_mentions(state: GameState, case: Case, offered: list[str], mentioned: list[str]) -> list[str]:
    """The suspect reported clue ids it mentioned. Only clues that were offered in this
    turn's prompt count (the model can't unlock something it wasn't given)."""
    found = []
    for cid in mentioned:
        if cid in offered and cid not in state.clues_found:
            clue = case.clue(cid)
            state.clues_found.append(cid)
            _reveal(state, case, clue.reveals_evidence)
            found.append(cid)
    return found


# ---------- locations: inspect hotspots (free: no question, no LLM) ----------

def hotspot_status(state: GameState, location_id: str, hotspot) -> str:
    if hotspot.requires_clue and hotspot.requires_clue not in state.clues_found:
        # the evidence already reached the player another way (e.g. Juno's S1 gives the tape)
        if hotspot.reveals_evidence and all(e in state.evidence_found for e in hotspot.reveals_evidence):
            return "done"
        return "locked"
    return "done" if f"{location_id}/{hotspot.id}" in state.inspected else "open"


def inspect(state: GameState, case: Case, location_id: str, hotspot_id: str) -> dict:
    """Look at a hotspot. Returns {text, new_evidence}. Locked hotspots only give their
    locked text; evidence is added the first time an open hotspot is inspected."""
    if state.finished:
        raise RuleError("The case is closed.")
    try:
        loc = case.location(location_id)
        hs = next(h for h in loc.hotspots if h.id == hotspot_id)
    except StopIteration:
        raise RuleError("Unknown place", status=400)
    tr = case.i18n.get(state.lang)
    t = tr.locations[location_id].hotspots[hotspot_id] if tr and tr.locations else hs
    if hotspot_status(state, location_id, hs) == "locked":
        return {"text": t.locked_text or t.text, "new_evidence": [], "locked": True}
    before = list(state.evidence_found)
    key = f"{location_id}/{hotspot_id}"
    if key not in state.inspected:
        state.inspected.append(key)
        _reveal(state, case, hs.reveals_evidence)
    return {"text": t.text, "new_evidence": [e for e in state.evidence_found if e not in before],
            "locked": False}


def locations_view(case: Case, state: GameState) -> list[dict]:
    tr = case.i18n.get(state.lang)
    out = []
    for loc in case.locations:
        lt = tr.locations.get(loc.id) if tr else None
        out.append({
            "id": loc.id, "kind": loc.kind,
            "name": lt.name if lt else loc.name,
            "description": lt.description if lt else loc.description,
            "hotspots": [{
                "id": h.id, "x": h.x, "y": h.y,
                "label": lt.hotspots[h.id].label if lt else h.label,
                "status": hotspot_status(state, loc.id, h),
            } for h in loc.hotspots],
        })
    return out


def lead_text(case: Case, clue_id: str, lang: str) -> str:
    tr = case.i18n.get(lang)
    if tr and clue_id in tr.leads:
        return tr.leads[clue_id]
    return case.clue(clue_id).lead


# ---------- what one suspect is allowed to know ----------

def suspect_slice(case: Case, state: GameState, suspect_id: str) -> dict:
    """The ONLY case data a suspect agent sees (CLAUDE.md hard rule).
    Never includes case.truth, locked secrets, or other suspects' private data."""
    sus = case.suspect(suspect_id)
    s = state.suspects[suspect_id]
    return {
        "name": sus.name,
        "role": sus.role,
        "persona": sus.persona,
        "voice": sus.voice,
        "setting": case.setting,
        "victim": case.victim.model_dump(),
        # gated facts appear only after their secret unlocks
        "knowledge": [k.text for k in sus.knowledge
                      if k.revealed_by is None or k.revealed_by in s.unlocked],
        "public_story": sus.public_story,
        # only the claim; the truth behind a lie is for the judge, not the suspect
        "lies": [lie.claim for lie in sus.lies],
        "unlocked_secrets": [sec.content for sec in sus.secrets if sec.id in s.unlocked],
        "presented_evidence": [case.evidence_item(e).model_dump(include={"name", "description"})
                               for e in s.presented],
        "others": [{"name": o.name, "role": o.role} for o in case.suspects if o.id != suspect_id],
        "clues": [{"id": c.id, "hint": c.hint} for c in available_clues(case, state, suspect_id)],
        "nerves": s.nerves,
        "emotion": emotion_for(s.nerves),
        "language": LANGUAGE_NAMES[state.lang],
        "glossary": dict(case.i18n[state.lang].glossary) if state.lang in case.i18n else {},
    }


# ---------- accusation ----------

def accuse(state: GameState, case: Case, culprit_id: str, motive_id: str,
           evidence_id: str) -> AccusationResult:
    if state.finished:
        raise RuleError("You already made your accusation.")
    if culprit_id not in state.suspects:
        raise RuleError(f"Unknown suspect {culprit_id!r}", status=400)
    if motive_id not in {m.id for m in case.motives}:
        raise RuleError(f"Unknown motive {motive_id!r}", status=400)
    if evidence_id not in state.evidence_found:
        raise RuleError(f"You don't have evidence {evidence_id!r}", status=400)

    t = case.truth
    culprit_ok = culprit_id == t.culprit_id
    motive_ok = motive_id == t.motive_id
    evidence_ok = evidence_id in t.key_evidence_ids
    score = SCORE_CULPRIT * culprit_ok + SCORE_MOTIVE * motive_ok + SCORE_EVIDENCE * evidence_ok
    lang = state.lang
    tr = case.i18n.get(lang)
    timeline = [{"time": e.time, "event": tr.timeline[i] if tr else e.event}
                for i, e in enumerate(t.timeline)]
    result = AccusationResult(
        correct=culprit_ok and motive_ok and evidence_ok,
        culprit_correct=culprit_ok,
        motive_correct=motive_ok,
        evidence_correct=evidence_ok,
        score=score,
        reveal={
            "culprit": {"id": t.culprit_id, "name": text_suspect(case, t.culprit_id, lang)["name"]},
            "motive": text_motive(case, t.motive_id, lang),
            "key_evidence": [text_evidence(case, e, lang)["name"] for e in t.key_evidence_ids],
            "summary": tr.summary if tr else t.summary,
            "timeline": timeline,
        },
    )
    state.accusation = result
    return result


# ---------- public view (what the browser gets) ----------

def public_view(case: Case, state: GameState) -> dict:
    lang = state.lang
    return {
        "game_id": state.id,
        "case_id": case.id,
        "lang": lang,
        "title": text_title(case, lang),
        "intro": text_intro(case, lang),
        "questions_left": state.questions_left,
        "max_questions": MAX_QUESTIONS,
        "suspects": [{
            "id": sid,
            **text_suspect(case, sid, lang),
            "nerves": st.nerves,
            "emotion": emotion_for(st.nerves),
            "voice_blip_pitch": case.suspect(sid).voice_blip_pitch,
        } for sid, st in state.suspects.items()],
        "evidence_found": [text_evidence(case, e, lang) for e in state.evidence_found],
        "motives": [{"id": m.id, "label": text_motive(case, m.id, lang)} for m in case.motives],
        "accusation": state.accusation.model_dump() if state.accusation else None,
        "locations": locations_view(case, state),
        "leads": [lead_text(case, c, lang) for c in state.clues_found if lead_text(case, c, lang)],
        "cost_usd": round(state.cost_usd, 6),
    }
