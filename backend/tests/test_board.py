"""Player tools added in the final polish: "Lie!" (callout), the deduction board,
the detective's hints, quick questions, and the rank and epilogue after the accusation.
None of them calls the LLM except the callout, which is a normal turn like presenting."""
import copy

import pytest
from fastapi.testclient import TestClient

from app import game, suspect
from app.case_loader import load_case
from app.main import app
from app.models import Case


@pytest.fixture
def case():
    return load_case("case_01_last_take")


@pytest.fixture
def state(case):
    return game.new_game(case, "ru")


def card_ids(case, state):
    return {c["id"] for c in game.board_cards(case, state)}


# ---------- "Lie!" ----------

def test_callout_with_disproving_evidence_exposes_the_lie(case, state):
    before = state.suspects["juno"].nerves
    r = game.callout(state, case, "juno", "E1")      # E1: the sign-in log shows she was there
    assert r["correct"] and "home" in r["lie_claim"]
    s = state.suspects["juno"]
    assert s.exposed == ["L1"]
    assert "E1" in s.presented                       # counts as shown: it unlocks S1 too
    assert r["unlocked"] == ["S1"]
    assert s.nerves > before + game.NERVES_CALLOUT
    assert state.questions_left == 19


def test_wrong_callout_calms_the_suspect_and_costs_a_question(case, state):
    state.suspects["juno"].nerves = 40
    r = game.callout(state, case, "juno", "E5")      # the monitor log says nothing about Juno
    assert not r["correct"]
    assert state.suspects["juno"].nerves == 40 + game.NERVES_WRONG_CALLOUT
    assert state.suspects["juno"].exposed == []
    assert state.questions_left == 19


def test_a_lie_is_exposed_only_once(case, state):
    game.callout(state, case, "juno", "E1")
    assert not game.callout(state, case, "juno", "E1")["correct"]


def test_callout_needs_owned_evidence(case, state):
    with pytest.raises(game.RuleError):
        game.callout(state, case, "silas", "E3")


def test_exposed_lie_leaves_the_cover_story(case, state):
    game.callout(state, case, "juno", "E1")
    sl = game.suspect_slice(case, state, "juno")
    assert sl["lies"] == [] and len(sl["exposed_lies"]) == 1
    prompt = suspect.build_system_prompt(sl)
    assert "PROVEN FALSE" in prompt


# ---------- deduction board ----------

def test_board_starts_with_the_starting_evidence(case, state):
    assert card_ids(case, state) == set(state.evidence_found)


def test_inspected_flavour_hotspot_becomes_a_card(case, state):
    game.inspect(state, case, "tape_archive", "log")
    cards = {c["id"]: c for c in game.board_cards(case, state)}
    assert cards["tape_archive/log"]["kind"] == "place"
    assert cards["tape_archive/log"]["place"] == "Архив плёнок"


def test_admitted_secret_becomes_a_testimony_card(case, state):
    game.present(state, case, "juno", "E1")          # unlocks S1
    cards = {c["id"]: c for c in game.board_cards(case, state)}
    assert cards["S1"]["kind"] == "testimony" and cards["S1"]["title"] == "Джуно Харт"


def test_right_link_is_a_deduction_and_presses_the_suspect(case, state):
    game.inspect(state, case, "tape_archive", "log")
    before = state.suspects["silas"].nerves
    r = game.deduce(state, case, "tape_archive/log", "E1")   # order does not matter
    assert r["ok"] and r["id"] == "D1" and r["suspect_id"] == "silas"
    assert state.deductions == ["D1"]
    assert state.suspects["silas"].nerves == before + game.NERVES_DEDUCTION
    assert state.questions_left == 20                        # free
    # linking it again changes nothing
    game.deduce(state, case, "E1", "tape_archive/log")
    assert state.suspects["silas"].nerves == before + game.NERVES_DEDUCTION


def test_wrong_link_is_refused_and_counted(case, state):
    r = game.deduce(state, case, "E1", "E5")
    assert not r["ok"] and state.wrong_links == 1 and state.deductions == []


def test_link_needs_two_owned_cards(case, state):
    with pytest.raises(game.RuleError):
        game.deduce(state, case, "E1", "E3")         # E3 not found yet
    with pytest.raises(game.RuleError):
        game.deduce(state, case, "E1", "E1")


def test_every_deduction_can_be_reached(case):
    """Each deduction's cards are things the player can actually get."""
    reachable = {e.id for e in case.evidence} \
        | {f"{loc.id}/{h.id}" for loc in case.locations if loc.kind == "scene"
           for h in loc.hotspots if not h.reveals_evidence} \
        | {sec.id for s in case.suspects for sec in s.secrets if sec.testimony}
    for d in case.deductions:
        assert set(d.cards) <= reachable, d.id


def test_deduction_with_unknown_card_is_rejected(case):
    data = copy.deepcopy(case.model_dump())
    data["deductions"][0]["cards"] = ["E1", "nowhere/nothing"]
    with pytest.raises(ValueError, match="unknown card"):
        Case.model_validate(data)


def test_translation_must_cover_deductions(case):
    data = copy.deepcopy(case.model_dump())
    data["i18n"]["ru"]["deductions"].pop("D1")
    with pytest.raises(ValueError, match="deductions"):
        Case.model_validate(data)


def test_lie_disproof_must_be_real_evidence(case):
    data = copy.deepcopy(case.model_dump())
    data["suspects"][0]["lies"][0]["disproved_by"] = ["E99"]
    with pytest.raises(ValueError, match="unknown evidence"):
        Case.model_validate(data)


# ---------- hints ----------

def test_first_hint_points_to_a_lie_the_evidence_exposes(case, state):
    text = game.use_hint(state, case)
    assert "Ложь" in text
    assert state.hints_used == 1


def test_hint_prefers_an_open_lead(case, state):
    state.clues_found.append("C1")                  # Otto let the tape slip
    assert "Аппаратная" in game.hint(state, case)


def test_hint_points_to_a_ready_deduction(case, state):
    for sid in state.suspects:                      # no lies left to expose, nothing to present
        state.suspects[sid].exposed = [lie.id for lie in case.suspect(sid).lies]
        state.suspects[sid].presented = list(state.evidence_found)
    game.inspect(state, case, "tape_archive", "log")
    assert "доске" in game.hint(state, case)


# ---------- accusation: rank and epilogue ----------

def _found_all(state):
    state.evidence_found = ["E1", "E2", "E3", "E4", "E5"]


def test_correct_accusation_has_rank_stats_and_epilogue(case, state):
    _found_all(state)
    state.deductions = ["D1", "D2", "D3"]
    state.suspects["silas"].exposed = ["L2", "L5"]
    r = game.accuse(state, case, "silas", "stolen_song", "E2")
    assert r.correct and r.rank == "S"
    assert r.stats["deductions"] == 3 and r.stats["lies_exposed"] == 2
    assert "Сайлас" in r.epilogue


def test_wrong_culprit_is_rank_d_with_its_own_epilogue(case, state):
    _found_all(state)
    r = game.accuse(state, case, "otto", "stolen_song", "E2")
    assert r.rank == "D" and "Отто" in r.epilogue


def test_hints_and_wrong_links_lower_the_rank(case, state):
    _found_all(state)
    state.questions_left = 0
    state.hints_used, state.wrong_links = 5, 5
    r = game.accuse(state, case, "silas", "stolen_song", "E2")
    assert r.rank in ("C", "D") and r.score == 100


# ---------- API ----------

@pytest.fixture
def client():
    return TestClient(app)


def test_api_callout_is_a_turn_with_a_verdict(client):
    g = client.post("/games", json={"lang": "en"}).json()
    r = client.post(f"/games/{g['game_id']}/callout", json={"suspect_id": "juno", "evidence_id": "E1"}).json()
    assert r["callout"] == {"correct": True}
    assert r["reply"] and r["questions_left"] == 19
    assert r["game"]["exposed"]["juno"] == ["L1"]
    turns = client.get(f"/games/{g['game_id']}").json()["turns"]
    assert turns[-1]["kind"] == "callout"


def test_api_deduce_and_hint_are_free(client):
    g = client.post("/games", json={"lang": "en"}).json()
    gid = g["game_id"]
    client.post(f"/games/{gid}/inspect", json={"location_id": "tape_archive", "hotspot_id": "log"})
    r = client.post(f"/games/{gid}/deduce", json={"a": "E1", "b": "tape_archive/log"}).json()
    assert r["ok"] and r["game"]["board"]["links"][0]["id"] == "D1"
    h = client.post(f"/games/{gid}/hint").json()
    assert h["text"] and h["game"]["hints_used"] == 1
    assert h["game"]["questions_left"] == 20
    bad = client.post(f"/games/{gid}/deduce", json={"a": "E1", "b": "E9"})
    assert bad.status_code == 400


def test_public_view_has_board_and_quick_questions(client):
    g = client.post("/games", json={"lang": "ru"}).json()
    assert g["board"]["total"] == 6 and g["board"]["links"] == []
    assert g["questions"][0].startswith("Где вы были")
