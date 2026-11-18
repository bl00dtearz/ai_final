"""FastAPI app: the HTTP API from PLAN.md section 3.

Rules live in game.py, the suspect prompt in suspect.py, LLM calls in llm.py.
This file only wires them together and turns errors into HTTP responses.
"""
import logging

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from . import game, llm, storage, suspect
from .case_loader import load_case
from .game import RuleError
from .models import AccuseRequest, AskRequest, NewGameRequest, PresentRequest

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")

app = FastAPI(title="ALIBI")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shown when the provider fails. The question is NOT spent.
RATE_LIMIT_LINE = {
    "en": "{name} stares at the clock and says nothing. (The line went quiet. Try again in a moment; no question was spent.)",
    "ru": "{name} смотрит на часы и молчит. (Связь пропала. Попробуйте через минуту; вопрос не потрачен.)",
}
PROVIDER_ERROR_LINE = {
    "en": "{name} looks away. (Something went wrong on our side. Try again; no question was spent.)",
    "ru": "{name} отводит взгляд. (Что-то пошло не так. Попробуйте ещё раз; вопрос не потрачен.)",
}
PRESENT_LINE = {
    "en": "[The detective shows you evidence: {name}. {description}] Explain this.",
    "ru": "[Детектив показывает вам улику: {name}. {description}] Объясните это.",
}


def _load(game_id: str):
    state = storage.load_game(game_id)
    if state is None:
        raise HTTPException(404, "Game not found")
    return state, load_case(state.case_id)


def _rule_error(e: RuleError) -> HTTPException:
    return HTTPException(e.status, str(e))


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/games")
def create_game(req: NewGameRequest):
    try:
        case = load_case(req.case_id)
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "Case not found")
    state = game.new_game(case, req.lang)
    storage.save_game(state)
    return game.public_view(case, state)


@app.get("/games/{game_id}")
def get_game(game_id: str):
    state, case = _load(game_id)
    view = game.public_view(case, state)
    view["turns"] = storage.get_turns(game_id)
    return view


def _turn(game_id: str, suspect_id: str, kind: str, player_text: str,
          player_message: str, evidence_id: str | None = None):
    """Shared logic for ask and present. Works on a copy of the state, so if
    the LLM fails nothing is saved and no question is spent."""
    state, case = _load(game_id)
    draft = state.model_copy(deep=True)
    try:
        if kind == "ask":
            unlocked = game.ask(draft, case, suspect_id)
        else:
            unlocked = game.present(draft, case, suspect_id, evidence_id)
    except RuleError as e:
        raise _rule_error(e)

    forced = game.force_clues(draft, case, suspect_id)  # safety net: let slip now
    sl = game.suspect_slice(case, draft, suspect_id)
    offered = [c["id"] for c in sl["clues"]]
    all_turns = storage.get_turns(game_id, suspect_id)
    history = all_turns[-suspect.HISTORY_TURNS:]
    said_before = suspect.running_summary(all_turns[:-suspect.HISTORY_TURNS])
    evidence_lookup = {e.id: game.text_evidence(case, e.id, draft.lang) for e in case.evidence}
    name = game.text_suspect(case, suspect_id, draft.lang)["name"]

    try:
        sus = case.suspect(suspect_id)
        just_unlocked = [sec.content for sec in sus.secrets if sec.id in unlocked]
        r = suspect.respond(sl, history, player_message, suspect_id=suspect_id,
                            game_id=game_id, evidence_lookup=evidence_lookup,
                            just_unlocked=just_unlocked, lang=draft.lang,
                            let_slip=[c.hint for c in forced], said_before=said_before)
    except (llm.LLMRateLimited, llm.LLMError) as e:
        rate_limited = isinstance(e, llm.LLMRateLimited)
        st = state.suspects[suspect_id]
        return {
            "reply": (RATE_LIMIT_LINE if rate_limited else PROVIDER_ERROR_LINE)[state.lang].format(name=name),
            "emotion": game.emotion_for(st.nerves),
            "nerves": st.nerves,
            "questions_left": state.questions_left,
            "contradiction": None,
            "unlocked": [],
            "new_evidence": [],
            "error": "rate_limited" if rate_limited else "provider_error",
            "game": game.public_view(case, state),
        }

    # clues the suspect reports it let slip -> evidence found
    mentioned = r.mentioned + game.keyword_mentions(case, offered, r.reply)
    game.apply_mentions(draft, case, offered, mentioned)
    game.apply_pressure(draft, suspect_id, r.emotion_hint)
    new_evidence = [e for e in draft.evidence_found if e not in state.evidence_found]
    draft.cost_usd += r.cost_usd
    storage.save_game(draft)
    storage.add_turn(game_id, suspect_id, kind, player_text, r.reply, r.claims)
    st = draft.suspects[suspect_id]
    return {
        "reply": r.reply,
        "emotion": game.emotion_for(st.nerves),   # server nerves decide the sprite
        "nerves": st.nerves,
        "questions_left": draft.questions_left,
        "contradiction": None,                    # week 3: judge + contradiction alerts
        "unlocked": unlocked,
        "new_evidence": [game.text_evidence(case, e, draft.lang) for e in new_evidence],
        "error": None,
        "game": game.public_view(case, draft),
    }


@app.post("/games/{game_id}/ask")
def ask(game_id: str, req: AskRequest):
    return _turn(game_id, req.suspect_id, "ask", req.text, req.text)


@app.post("/games/{game_id}/present")
def present(game_id: str, req: PresentRequest):
    state, case = _load(game_id)
    if req.evidence_id not in state.evidence_found:
        raise HTTPException(400, "You don't have that evidence")
    ev = game.text_evidence(case, req.evidence_id, state.lang)
    message = PRESENT_LINE[state.lang].format(**ev)
    return _turn(game_id, req.suspect_id, "present", req.evidence_id, message, req.evidence_id)


@app.post("/games/{game_id}/accuse")
def accuse(game_id: str, req: AccuseRequest):
    state, case = _load(game_id)
    try:
        result = game.accuse(state, case, req.culprit_id, req.motive_id, req.evidence_id)
    except RuleError as e:
        raise _rule_error(e)
    storage.save_game(state)
    return result.model_dump() | {"questions_left": state.questions_left,
                                  "cost_usd": round(state.cost_usd, 6)}
