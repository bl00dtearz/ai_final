"""Game state and rules (CLAUDE.md "Game rules"). Everything here is enforced
server-side, and this module has no LLM calls and no I/O, so it is easy to test.

Flow for one ask/present (see main.py):
  copy state -> spend question -> nerves -> unlocks -> build suspect slice -> LLM
  -> if the LLM fails, the copy is thrown away (no question spent).
"""
import uuid

from pydantic import BaseModel, Field

from .config import CHECKPOINT, MAX_QUESTIONS
from .models import LANGUAGE_NAMES, Case, Lang, Secret

# Nerves bumps (week 2 adds pressure detection and caught-lie bumps).
NERVES_PER_QUESTION = 5
NERVES_RELEVANT_EVIDENCE = 15
NERVES_OTHER_EVIDENCE = 2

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
    cost_usd: float = 0.0
    lang: Lang = "en"  # LLM cost of this game so far

    @property
    def finished(self) -> bool:
        return self.accusation is not None


# ---------- helpers ----------

def active_suspect_ids(case: Case) -> list[str]:
    return [s.id for s in case.suspects if s.id in CHECKPOINT["active_suspects"]]


def active_evidence_ids(case: Case) -> list[str]:
    return [e.id for e in case.evidence if e.id in CHECKPOINT["active_evidence"]]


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


# ---------- creating a game ----------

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


def new_game(case: Case, lang: Lang = "en") -> GameState:
    active_ev = active_evidence_ids(case)
    return GameState(
        id=uuid.uuid4().hex,
        case_id=case.id,
        lang=lang,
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
    return check_unlocks(state, case, suspect_id)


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
    return check_unlocks(state, case, suspect_id)


def condition_met(secret: Secret, s: SuspectState) -> bool:
    cond = secret.unlock_condition
    if not all(e in s.presented for e in cond.evidence):
        return False
    if cond.nerves_at_least is not None and s.nerves < cond.nerves_at_least:
        return False
    return True


def check_unlocks(state: GameState, case: Case, suspect_id: str) -> list[str]:
    s = state.suspects[suspect_id]
    active_ev = active_evidence_ids(case)
    newly = []
    for sec in case.suspect(suspect_id).secrets:
        if sec.id not in s.unlocked and condition_met(sec, s):
            s.unlocked.append(sec.id)
            newly.append(sec.id)
            for eid in sec.reveals_evidence:
                if eid in active_ev and eid not in state.evidence_found:
                    state.evidence_found.append(eid)
    return newly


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
        "cost_usd": round(state.cost_usd, 6),
    }
