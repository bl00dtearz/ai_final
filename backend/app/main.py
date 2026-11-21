"""FastAPI app: the HTTP API from PLAN.md section 3.

Rules live in game.py, the suspect prompt in suspect.py, LLM calls in llm.py.
This file only wires them together and turns errors into HTTP responses.
"""
import logging

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from . import campaign, game, judge, llm, storage, suspect
from .case_loader import load_case
from .game import RuleError
from .models import (PLAYER_ID, AccuseRequest, AskRequest, CalloutRequest, DeduceRequest, InspectRequest,
                     NewGameRequest, PresentRequest)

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
# "Lie!": the stage note tells the suspect whether the evidence really nails the lie.
CALLOUT_RIGHT = {
    "en": "[The detective slams down evidence: {name}. {description} \"You lied to me: '{claim}'.\" "
          "This evidence really proves that claim false.] React: you are caught on this point.",
    "ru": "[Детектив бросает на стол улику: {name}. {description} «Вы мне солгали: '{claim}'.» "
          "Эта улика действительно опровергает ваши слова.] Отреагируйте: на этом вас поймали.",
}
CALLOUT_WRONG = {
    "en": "[The detective accuses you of lying and shows: {name}. {description}] "
          "It proves nothing against you. Stay calm, a little smug.",
    "ru": "[Детектив обвиняет вас во лжи и показывает: {name}. {description}] "
          "Против вас это ничего не доказывает. Держитесь спокойно, даже чуть самодовольно.",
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
    games = storage.list_games(req.player_id) if req.player_id else []
    if not campaign.case_is_open(case.id, games):
        raise HTTPException(403, "This case is not open on your map yet")
    state = game.new_game(case, req.lang, req.player_id)
    storage.save_game(state)
    return game.public_view(case, state)


@app.get("/campaign")
def get_campaign(player_id: str = Query(pattern=PLAYER_ID), lang: str = "en"):
    """The city map for one player: which incidents are open, solved, coming soon or locked."""
    return campaign.campaign_view(storage.list_games(player_id), lang)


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
    callout = None
    try:
        if kind == "ask":
            unlocked = game.ask(draft, case, suspect_id)
        elif kind == "present":
            unlocked = game.present(draft, case, suspect_id, evidence_id)
        else:  # "callout": the stage note depends on whether the evidence nails a lie
            callout = game.callout(draft, case, suspect_id, evidence_id)
            unlocked = callout["unlocked"]
            ev = game.text_evidence(case, evidence_id, draft.lang)
            line = CALLOUT_RIGHT if callout["correct"] else CALLOUT_WRONG
            player_message = line[draft.lang].format(name=ev["name"], description=ev["description"],
                                                     claim=callout["lie_claim"])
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

    sus = case.suspect(suspect_id)
    just_unlocked = [sec.content for sec in sus.secrets if sec.id in unlocked]

    def draft_reply(retry: bool = False):
        return suspect.respond(sl, history, player_message, suspect_id=suspect_id,
                               game_id=game_id, evidence_lookup=evidence_lookup,
                               just_unlocked=just_unlocked, lang=draft.lang,
                               let_slip=[c.hint for c in forced], said_before=said_before,
                               retry=retry)

    try:
        r = draft_reply()
        cost = r.cost_usd
        r, cost_j, extra = _judge_loop(case, draft, suspect_id, sl, all_turns, game_id,
                                       r, bool(just_unlocked), draft_reply)
        cost += cost_j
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
            "new_leads": [],
            "error": "rate_limited" if rate_limited else "provider_error",
            "callout": None,
            "game": game.public_view(case, state),
        }

    # clues the suspect reports it let slip -> evidence found
    mentioned = r.mentioned + game.keyword_mentions(case, offered, r.reply)
    game.apply_mentions(draft, case, offered, mentioned)
    new_clues = [c for c in draft.clues_found if c not in state.clues_found]
    game.apply_pressure(draft, suspect_id, r.emotion_hint)
    contradiction = _localise_contradiction(case, draft.lang, extra.get("contradiction"),
                                             storage.get_turns(game_id))
    if contradiction:
        game.apply_caught(draft, suspect_id)
    new_evidence = [e for e in draft.evidence_found if e not in state.evidence_found]
    draft.cost_usd += cost
    storage.save_game(draft)
    extra["contradiction"] = contradiction
    storage.add_turn(game_id, suspect_id, kind, player_text, r.reply, r.claims, extra)
    st = draft.suspects[suspect_id]
    return {
        "reply": r.reply,
        "emotion": game.emotion_for(st.nerves),   # server nerves decide the sprite
        "nerves": st.nerves,
        "questions_left": draft.questions_left,
        "contradiction": contradiction,           # caught by the judge -> UI effect
        "unlocked": unlocked,
        "new_evidence": [game.text_evidence(case, e, draft.lang) for e in new_evidence],
        "new_leads": [game.lead_text(case, c, draft.lang) for c in new_clues],
        "error": None,
        "callout": {"correct": callout["correct"]} if callout else None,
        "game": game.public_view(case, draft),
    }


def _judge_loop(case, draft, suspect_id, sl, own_turns, game_id, r, admitting, regenerate):
    """CLAUDE.md AI design #2: judge the draft; a leak or legend contradiction ->
    regenerate (max 2 retries) -> safe deflection. Returns (reply, judge cost, extra)."""
    extra = {"judge": {"ran": False}}
    if not judge.needs_judge(r.claims, admitting):
        return r, 0.0, extra
    all_turns = storage.get_turns(game_id)
    heard = [{"speaker": case.suspect(t["suspect_id"]).name, "statement": c}
             for t in all_turns if t["suspect_id"] != suspect_id for c in t["claims"]]
    earlier_own = [c for t in own_turns for c in t["claims"]]
    ctx = judge.build_context(case, draft.suspects[suspect_id].unlocked, suspect_id,
                              sl["knowledge"], earlier_own, heard, admitting)
    cost, retries, rejected = 0.0, 0, []
    v = judge.check(ctx, r.reply, r.claims, game_id)
    cost += v.cost_usd
    while v.reject and retries < judge.MAX_RETRIES:
        rejected.append({"leak": v.leak, "legend": v.contradiction_with_legend, "reason": v.reason})
        retries += 1
        r = regenerate(retry=True)
        cost += r.cost_usd
        v = judge.check(ctx, r.reply, r.claims, game_id)
        cost += v.cost_usd
    deflected = v.reject
    if deflected:
        rejected.append({"leak": v.leak, "legend": v.contradiction_with_legend, "reason": v.reason})
        r = suspect.SuspectReply(reply=judge.deflection(draft.lang), emotion_hint="nervous")
    extra = {"judge": {"ran": True, "ok": v.ok, "retries": retries, "deflected": deflected,
                       "rejected": rejected},
             "contradiction": None if deflected else v.self_contradiction}
    return r, cost, extra


def _localise_contradiction(case, lang, c, turns=()):
    """The judge compares short English `claims`. Show the player what was really said:
    the earlier reply that contained that claim (in the game's language), and the speaker's
    name in the game's language."""
    if not c:
        return None
    earlier, speaker = c["earlier"], c.get("speaker", "")
    key = earlier.strip().lower()
    for t in reversed(list(turns)):
        if any(key == cl.strip().lower() or key in cl.strip().lower() or cl.strip().lower() in key
               for cl in t["claims"] if cl.strip()):
            earlier = t["reply"]
            speaker = case.suspect(t["suspect_id"]).name
            break
    for s in case.suspects:
        if speaker and (speaker == s.name or speaker.split()[0] == s.name.split()[0]):
            speaker = game.text_suspect(case, s.id, lang)["name"]
    return {"earlier": earlier, "now": c["now"], "speaker": speaker}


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


@app.post("/games/{game_id}/callout")
def callout(game_id: str, req: CalloutRequest):
    """ "Lie!": accuse the suspect of lying and back it with evidence (costs 1 question)."""
    state, _ = _load(game_id)
    if req.evidence_id not in state.evidence_found:
        raise HTTPException(400, "You don't have that evidence")
    return _turn(game_id, req.suspect_id, "callout", req.evidence_id, "", req.evidence_id)


@app.post("/games/{game_id}/deduce")
def deduce(game_id: str, req: DeduceRequest):
    """Link two cards on the deduction board. Free: no question, no LLM."""
    state, case = _load(game_id)
    try:
        r = game.deduce(state, case, req.a, req.b)
    except RuleError as e:
        raise _rule_error(e)
    storage.save_game(state)
    return r | {"game": game.public_view(case, state)}


@app.post("/games/{game_id}/hint")
def get_hint(game_id: str):
    """The detective thinks aloud. Free (no LLM), but counted for the rank."""
    state, case = _load(game_id)
    try:
        text = game.use_hint(state, case)
    except RuleError as e:
        raise _rule_error(e)
    storage.save_game(state)
    return {"text": text, "game": game.public_view(case, state)}


@app.post("/games/{game_id}/inspect")
def inspect(game_id: str, req: InspectRequest):
    """Inspect a hotspot in a location. Free: no question is spent and no LLM is called."""
    state, case = _load(game_id)
    try:
        r = game.inspect(state, case, req.location_id, req.hotspot_id)
    except RuleError as e:
        raise _rule_error(e)
    storage.save_game(state)
    return {"text": r["text"], "locked": r["locked"],
            "new_evidence": [game.text_evidence(case, e, state.lang) for e in r["new_evidence"]],
            "game": game.public_view(case, state)}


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
