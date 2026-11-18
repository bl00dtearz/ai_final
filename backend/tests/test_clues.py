"""Clues: evidence found by talking (Otto's tape, Ivy's desk)."""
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


def ids(clues):
    return [c.id for c in clues]


def test_otto_offers_tape_from_the_start(case, state):
    assert ids(game.available_clues(case, state, "otto")) == ["C1"]


def test_ivy_desk_only_when_pressed(case, state):
    assert game.available_clues(case, state, "ivy") == []       # nerves 20 < 30
    game.ask(state, case, "ivy")
    game.ask(state, case, "ivy")                                 # 20 + 5 + 5 = 30
    assert ids(game.available_clues(case, state, "ivy")) == ["C2"]


def test_mention_reveals_evidence(case, state):
    found = game.apply_mentions(state, case, offered=["C1"], mentioned=["C1"])
    assert found == ["C1"] and "E2" in state.evidence_found
    assert game.available_clues(case, state, "otto") == []      # not offered again


def test_desk_reveals_two_items(case, state):
    game.apply_mentions(state, case, offered=["C2"], mentioned=["C2"])
    assert {"E3", "E4"} <= set(state.evidence_found)


def test_unoffered_mention_is_ignored(case, state):
    """The model can't unlock a clue that wasn't in its prompt this turn."""
    assert game.apply_mentions(state, case, offered=[], mentioned=["C2", "S1", "nonsense"]) == []
    assert "E3" not in state.evidence_found


def test_clue_hidden_when_its_evidence_already_found(case, state):
    game.present(state, case, "juno", "E1")                      # Juno's S1 reveals E2 too
    assert game.available_clues(case, state, "otto") == []


def test_safety_net_forces_clue(case, state):
    st = state.suspects["otto"]
    st.nerves = 39
    assert game.force_clues(state, case, "otto") == []
    st.nerves = 40
    forced = game.force_clues(state, case, "otto")
    assert ids(forced) == ["C1"] and "E2" in state.evidence_found and "C1" in state.clues_found


def test_clue_hint_in_prompt_and_let_slip_note(case, state):
    prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "otto"))
    assert "[C1]" in prompt and "THINGS YOU MIGHT LET SLIP" in prompt
    juno_prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "juno"))
    assert "=== THINGS YOU MIGHT LET SLIP" not in juno_prompt and "[C" not in juno_prompt
    assert "let slip" in suspect.admission_note([], ["the tape was rolling"])


def test_clue_hints_never_leak_to_other_suspects(case, state):
    for sid in ("juno", "silas", "otto"):
        sl = json.dumps(game.suspect_slice(case, state, sid))
        assert case.suspect("ivy").clues[0].hint not in sl


def test_api_mention_gives_evidence(monkeypatch):
    def fake_chat(messages, **kw):
        return llm.LLMResult(text=json.dumps({"reply": "The reel was still turning, chief.",
                                              "claims": [], "mentioned": ["C1"]}),
                             model="m", input_tokens=0, output_tokens=0, cost_usd=0)
    monkeypatch.setattr(llm, "chat", fake_chat)
    c = TestClient(app)
    gid = c.post("/games", json={}).json()["game_id"]
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "otto", "text": "What did you find?"}).json()
    assert [e["id"] for e in d["new_evidence"]] == ["E2"]


def test_api_safety_net_sends_let_slip_note(monkeypatch):
    seen = []

    def fake_chat(messages, **kw):
        seen.append(messages[-1]["content"])
        return llm.LLMResult(text='{"reply": "Hm.", "claims": []}', model="m",
                             input_tokens=0, output_tokens=0, cost_usd=0)
    monkeypatch.setattr(llm, "chat", fake_chat)
    c = TestClient(app)
    gid = c.post("/games", json={}).json()["game_id"]
    for _ in range(3):  # Otto 25 -> 30 -> 35 -> 40: the third question forces the tape clue
        d = c.post(f"/games/{gid}/ask", json={"suspect_id": "otto", "text": "Anything else?"}).json()
    assert "let slip" in seen[-1]
    assert [e["id"] for e in d["new_evidence"]] == ["E2"]


def test_full_case_is_solvable_by_rules(case, state):
    """Scripted path with no help from the model: the case can always be solved."""
    game.present(state, case, "juno", "E1")       # S1 -> E2
    game.present(state, case, "otto", "E5")       # S5: Otto admits he slept
    for _ in range(5):                             # press Ivy: 20 -> 45 => desk forced
        game.ask(state, case, "ivy")
    game.force_clues(state, case, "ivy")
    assert {"E3", "E4"} <= set(state.evidence_found)
    game.present(state, case, "silas", "E2")
    game.present(state, case, "silas", "E3")      # S3: Midnight Static
    assert "S3" in state.suspects["silas"].unlocked
    assert state.questions_left >= 0
    assert game.accuse(state, case, "silas", "stolen_song", "E3").score == 100


@pytest.mark.parametrize("reply, expected", [
    ("Если ищут секреты, лучший способ — это его стол.", ["C2"]),   # real reply that missed the self-report
    ("Check his DESK drawer, darling.", ["C2"]),
    ("I was posting contracts.", []),
])
def test_keyword_backup(case, reply, expected):
    assert game.keyword_mentions(case, ["C2"], reply) == expected


def test_keywords_only_for_offered_clues(case):
    assert game.keyword_mentions(case, [], "the tape was rolling, check the desk") == []


def test_api_keyword_backup_reveals_evidence(monkeypatch):
    def fake_chat(messages, **kw):
        return llm.LLMResult(text='{"reply": "Посмотрите в его столе.", "claims": [], "mentioned": []}',
                             model="m", input_tokens=0, output_tokens=0, cost_usd=0)
    monkeypatch.setattr(llm, "chat", fake_chat)
    c = TestClient(app)
    gid = c.post("/games", json={"lang": "ru"}).json()["game_id"]
    c.post(f"/games/{gid}/ask", json={"suspect_id": "ivy", "text": "?"})       # 25: desk not offered yet
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "ivy", "text": "?"}).json()  # 30: offered
    assert {e["id"] for e in d["new_evidence"]} == {"E3", "E4"}
