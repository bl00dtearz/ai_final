"""Clues (evidence found by talking) and locations (evidence picked up by inspecting).

A clue points to a place: Otto's rolling tape opens the tape machine in the control room
(E2); Ivy's desk drawer opens the drawer in Vale's office (E3, E4).
"""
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


def fake_reply(monkeypatch, text):
    monkeypatch.setattr(llm, "chat", lambda messages, **kw: llm.LLMResult(
        text=text, model="m", input_tokens=0, output_tokens=0, cost_usd=0))


# ---------- clues ----------

def test_otto_offers_tape_from_the_start(case, state):
    assert ids(game.available_clues(case, state, "otto")) == ["C1"]


def test_clue_evidence_includes_places(case):
    assert game.clue_evidence(case, case.clue("C1")) == ["E2"]
    assert game.clue_evidence(case, case.clue("C2")) == ["E3", "E4"]


def test_ivy_desk_only_when_pressed(case, state):
    assert game.available_clues(case, state, "ivy") == []       # nerves 20 < 30
    game.ask(state, case, "ivy")
    game.ask(state, case, "ivy")                                 # 20 + 5 + 5 = 30
    assert ids(game.available_clues(case, state, "ivy")) == ["C2"]


def test_mention_finds_clue_not_evidence_yet(case, state):
    assert game.apply_mentions(state, case, offered=["C1"], mentioned=["C1"]) == ["C1"]
    assert "E2" not in state.evidence_found              # it waits in the control room
    assert game.available_clues(case, state, "otto") == []


def test_unoffered_mention_is_ignored(case, state):
    """The model can't unlock a clue that wasn't in its prompt this turn."""
    assert game.apply_mentions(state, case, offered=[], mentioned=["C2", "S1", "nonsense"]) == []
    assert state.clues_found == []


def test_clue_hidden_when_its_evidence_already_found(case, state):
    game.present(state, case, "juno", "E1")              # Juno's S1 reveals E2 directly
    assert game.available_clues(case, state, "otto") == []


def test_safety_net_forces_clue(case, state):
    st = state.suspects["otto"]
    st.nerves = 39
    assert game.force_clues(state, case, "otto") == []
    st.nerves = 40
    assert ids(game.force_clues(state, case, "otto")) == ["C1"] and "C1" in state.clues_found


def test_clue_hint_in_prompt_and_let_slip_note(case, state):
    prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "otto"))
    assert "[C1]" in prompt and "THINGS YOU MIGHT LET SLIP" in prompt
    juno_prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "juno"))
    assert "=== THINGS YOU MIGHT LET SLIP" not in juno_prompt and "[C" not in juno_prompt
    assert "let slip" in suspect.admission_note([], ["the tape was rolling"])


def test_clue_hints_never_leak_to_other_suspects(case, state):
    for sid in ("juno", "silas", "otto"):
        sl = json.dumps(game.suspect_slice(case, state, sid))
        assert case.clue("C2").hint not in sl


@pytest.mark.parametrize("reply, expected", [
    ("Если ищут секреты, лучший способ — это его стол.", ["C2"]),   # real reply that missed the self-report
    ("Check his DESK drawer, darling.", ["C2"]),
    ("I was posting contracts.", []),
])
def test_keyword_backup(case, reply, expected):
    assert game.keyword_mentions(case, ["C2"], reply) == expected


def test_keywords_only_for_offered_clues(case):
    assert game.keyword_mentions(case, [], "the tape was rolling, check the desk") == []


# ---------- locations ----------

def test_locked_hotspot_gives_locked_text_only(case, state):
    r = game.inspect(state, case, "vale_office", "drawer")
    assert r["locked"] and r["new_evidence"] == [] and "locked" in r["text"].lower()
    assert state.inspected == []


def test_open_hotspot_after_clue_gives_evidence_once(case, state):
    game.apply_mentions(state, case, offered=["C2"], mentioned=["C2"])
    r = game.inspect(state, case, "vale_office", "drawer")
    assert not r["locked"] and r["new_evidence"] == ["E3", "E4"]
    again = game.inspect(state, case, "vale_office", "drawer")
    assert again["new_evidence"] == [] and again["text"] == r["text"]   # can re-read


def test_flavour_hotspot_is_free_and_repeatable(case, state):
    r = game.inspect(state, case, "control_room", "gold_record")
    assert "Midnight Static" in r["text"] and r["new_evidence"] == []
    assert state.questions_left == 20


def test_inspect_unknown_place(case, state):
    with pytest.raises(game.RuleError):
        game.inspect(state, case, "moon", "x")
    with pytest.raises(game.RuleError):
        game.inspect(state, case, "control_room", "x")


def test_locations_view_statuses(case, state):
    view = {loc["id"]: loc for loc in game.locations_view(case, state)}
    assert view["interrogation"]["kind"] == "interrogation"
    drawer = next(h for h in view["vale_office"]["hotspots"] if h["id"] == "drawer")
    assert drawer["status"] == "locked"
    game.apply_mentions(state, case, offered=["C2"], mentioned=["C2"])
    game.inspect(state, case, "vale_office", "drawer")
    view = {loc["id"]: loc for loc in game.locations_view(case, state)}
    assert next(h for h in view["vale_office"]["hotspots"] if h["id"] == "drawer")["status"] == "done"


def test_russian_locations(case):
    st = game.new_game(case, "ru")
    names = [loc["name"] for loc in game.locations_view(case, st)]
    assert "Кабинет Вейла" in names
    assert "Запертый ящик" in game.inspect(st, case, "vale_office", "drawer")["text"]


# ---------- API ----------

def test_api_mention_gives_lead_then_inspect_gives_evidence(monkeypatch):
    fake_reply(monkeypatch, json.dumps({"reply": "The reel was still turning, chief.",
                                        "claims": [], "mentioned": ["C1"]}))
    c = TestClient(app)
    gid = c.post("/games", json={}).json()["game_id"]
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "otto", "text": "What did you find?"}).json()
    assert d["new_evidence"] == [] and "tape machine" in d["new_leads"][0]
    r = c.post(f"/games/{gid}/inspect", json={"location_id": "control_room", "hotspot_id": "tape_machine"}).json()
    assert [e["id"] for e in r["new_evidence"]] == ["E2"]
    assert r["game"]["questions_left"] == 19            # inspecting is free


def test_api_inspect_errors():
    c = TestClient(app)
    gid = c.post("/games", json={}).json()["game_id"]
    assert c.post(f"/games/{gid}/inspect", json={"location_id": "moon", "hotspot_id": "x"}).status_code == 400
    assert c.post("/games/nope/inspect", json={"location_id": "a", "hotspot_id": "b"}).status_code == 404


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
    assert "let slip" in seen[-1] and d["new_leads"]


def test_api_keyword_backup_opens_the_drawer(monkeypatch):
    fake_reply(monkeypatch, '{"reply": "Посмотрите в его столе.", "claims": [], "mentioned": []}')
    c = TestClient(app)
    gid = c.post("/games", json={"lang": "ru"}).json()["game_id"]
    c.post(f"/games/{gid}/ask", json={"suspect_id": "ivy", "text": "?"})        # 25: desk not offered yet
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "ivy", "text": "?"}).json()  # 30: offered
    assert d["new_leads"] == ["Айви: Вейл что-то прятал в ящике стола. Обыщите его кабинет."]
    r = c.post(f"/games/{gid}/inspect", json={"location_id": "vale_office", "hotspot_id": "drawer"}).json()
    assert {e["id"] for e in r["new_evidence"]} == {"E3", "E4"}


def test_full_case_is_solvable_by_rules(case, state):
    """Scripted path with no help from the model: the case can always be solved."""
    game.present(state, case, "juno", "E1")       # S1 -> E2
    game.present(state, case, "otto", "E5")       # S5: Otto admits he slept
    for _ in range(5):                             # press Ivy: 20 -> 45 => desk forced
        game.ask(state, case, "ivy")
    game.force_clues(state, case, "ivy")
    game.inspect(state, case, "vale_office", "drawer")
    assert {"E3", "E4"} <= set(state.evidence_found)
    game.present(state, case, "silas", "E2")
    game.present(state, case, "silas", "E3")      # S3: Midnight Static
    assert "S3" in state.suspects["silas"].unlocked
    assert state.questions_left >= 0
    assert game.accuse(state, case, "silas", "stolen_song", "E3").score == 100


def test_hotspot_done_when_its_evidence_came_another_way(case, state):
    game.present(state, case, "juno", "E1")              # S1 gives the tape directly
    view = {loc["id"]: loc for loc in game.locations_view(case, state)}
    tape = next(h for h in view["control_room"]["hotspots"] if h["id"] == "tape_machine")
    assert tape["status"] == "done"
    r = game.inspect(state, case, "control_room", "tape_machine")
    assert not r["locked"] and r["new_evidence"] == []
