"""Running summary memory (from own claims) and nerves from pressure / caught lies."""
import json

import pytest
from fastapi.testclient import TestClient

from app import game, llm, suspect
from app.case_loader import load_case
from app.main import app


@pytest.fixture
def case():
    return load_case("case_01_last_take")


@pytest.fixture
def state(case):
    return game.new_game(case)


# ---------- running summary ----------

def test_running_summary_dedups_and_caps():
    turns = [{"claims": [f"claim {i}", "I left at 22:30.", "i left at 22:30."]} for i in range(30)]
    s = suspect.running_summary(turns)
    assert sum(c.lower() == "i left at 22:30." for c in s) == 1   # duplicates merged
    assert len(s) == suspect.SUMMARY_MAX_CLAIMS
    assert s[-1].lower() == "i left at 22:30."    # repeated in the last turn -> counts as newest
    assert "claim 29" in s and "claim 0" not in s  # newest kept, oldest dropped


def test_summary_in_prompt_only_when_present(case, state):
    sl = game.suspect_slice(case, state, "silas")
    assert "ALREADY TOLD THE DETECTIVE" not in suspect.build_system_prompt(sl)
    p = suspect.build_system_prompt(sl, said_before=["I left at 22:30."])
    assert "ALREADY TOLD THE DETECTIVE EARLIER" in p and "I left at 22:30." in p


def test_api_old_claims_reach_the_prompt(monkeypatch):
    """After more than HISTORY_TURNS questions, the first answers survive as a summary."""
    prompts = []
    n = {"i": 0}

    def fake_chat(messages, **kw):
        prompts.append(messages[0]["content"])
        n["i"] += 1
        return llm.LLMResult(text=json.dumps({"reply": "ok", "claims": [f"fact number {n['i']}"]}),
                             model="m", input_tokens=0, output_tokens=0, cost_usd=0)
    monkeypatch.setattr(llm, "chat", fake_chat)
    c = TestClient(app)
    gid = c.post("/games", json={}).json()["game_id"]
    for _ in range(suspect.HISTORY_TURNS + 2):
        c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "?"})
    # 8th question: 7 earlier turns, the last 6 are the window, turn 1 is only in the summary
    summary = prompts[-1].split("ALREADY TOLD")[1].split("EVIDENCE THE DETECTIVE")[0]
    assert "fact number 1" in summary
    assert "fact number 2" not in summary   # still in the recent window, not summarised


# ---------- nerves ----------

def test_pressure_from_emotion_hint(case, state):
    before = state.suspects["juno"].nerves
    assert game.apply_pressure(state, "juno", "angry") == game.NERVES_PRESSURE["angry"]
    assert state.suspects["juno"].nerves == before + game.NERVES_PRESSURE["angry"]
    assert game.apply_pressure(state, "juno", "calm") == 0


def test_caught_lie_adds_nerves(case, state):
    before = state.suspects["juno"].nerves
    game.present(state, case, "juno", "E1")    # relevant evidence + caught (S1)
    assert state.suspects["juno"].nerves == before + game.NERVES_RELEVANT_EVIDENCE + game.NERVES_CAUGHT_LIE


def test_nerves_capped(case, state):
    state.suspects["silas"].nerves = 99
    game.apply_pressure(state, "silas", "broken")
    assert state.suspects["silas"].nerves == 100


def test_api_pressure_changes_emotion(monkeypatch):
    def fake_chat(messages, **kw):
        return llm.LLMResult(text='{"reply": "Stop it!", "emotion_hint": "broken", "claims": []}',
                             model="m", input_tokens=0, output_tokens=0, cost_usd=0)
    monkeypatch.setattr(llm, "chat", fake_chat)
    c = TestClient(app)
    gid = c.post("/games", json={}).json()["game_id"]
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "You did it."}).json()
    # Silas 15 + 5 (question) + 6 (broken pressure) = 26
    assert d["nerves"] == 15 + game.NERVES_PER_QUESTION + game.NERVES_PRESSURE["broken"]
