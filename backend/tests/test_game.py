import json

import pytest

from app import game, storage
from app.case_loader import load_case
from app.game import RuleError


@pytest.fixture
def case():
    return load_case("case_01_last_take")


@pytest.fixture
def state(case):
    return game.new_game(case)


def test_new_game_full_case(state):
    assert set(state.suspects) == {"juno", "silas", "ivy", "otto"}
    assert state.evidence_found == ["E1", "E5"]
    assert state.questions_left == 20


def test_active_subset_still_works(monkeypatch, case):
    """The checkpoint subset (16 Nov) can still be switched on in config."""
    monkeypatch.setattr(game, "ACTIVE_SUBSET",
                        {"active_suspects": ["juno", "silas"], "active_evidence": ["E1", "E2"]})
    st = game.new_game(case)
    assert set(st.suspects) == {"juno", "silas"} and st.evidence_found == ["E1"]


@pytest.mark.parametrize("nerves, emotion", [
    (0, "calm"), (29, "calm"), (30, "nervous"), (59, "nervous"),
    (60, "angry"), (84, "angry"), (85, "broken"), (100, "broken"),
])
def test_emotion_thresholds(nerves, emotion):
    assert game.emotion_for(nerves) == emotion


def test_question_counter_and_limit(state, case):
    for _ in range(20):
        game.ask(state, case, "juno")
    assert state.questions_left == 0
    with pytest.raises(RuleError):
        game.ask(state, case, "juno")
    with pytest.raises(RuleError):
        game.present(state, case, "juno", "E1")


def test_ask_raises_nerves(state, case):
    before = state.suspects["silas"].nerves
    game.ask(state, case, "silas")
    assert state.suspects["silas"].nerves == before + game.NERVES_PER_QUESTION


def test_present_costs_a_question(state, case):
    game.present(state, case, "silas", "E1")
    assert state.questions_left == 19


def test_cannot_present_unfound_evidence(state, case):
    with pytest.raises(RuleError):
        game.present(state, case, "juno", "E2")
    assert state.questions_left == 20


def test_unknown_suspect(state, case):
    with pytest.raises(RuleError) as e:
        game.ask(state, case, "bob")
    assert e.value.status == 400


def test_e1_to_juno_unlocks_s1_and_reveals_e2(state, case):
    unlocked = game.present(state, case, "juno", "E1")
    assert unlocked == ["S1"]
    assert "E2" in state.evidence_found
    # unlock happens once
    assert game.present(state, case, "juno", "E1") == []


def test_e1_to_silas_unlocks_s2_only(state, case):
    assert game.present(state, case, "silas", "E1") == ["S2"]
    assert "E2" not in state.evidence_found


def test_s3_needs_e3_which_is_not_in_checkpoint(state, case):
    game.present(state, case, "juno", "E1")
    game.present(state, case, "silas", "E2")
    assert "S3" not in state.suspects["silas"].unlocked


def test_nerves_condition(state, case):
    sec = next(s for s in case.suspect("silas").secrets if s.id == "S6")
    st = state.suspects["silas"]
    st.presented = ["E2", "E3"]
    st.nerves = 94
    assert not game.condition_met(sec, st)
    st.nerves = 95
    assert game.condition_met(sec, st)


def test_suspect_slice_hides_truth_and_locked_secrets(state, case):
    sl = json.dumps(game.suspect_slice(case, state, "juno"))
    assert case.truth.summary not in sl
    assert "culprit" not in sl
    for entry in case.truth.timeline:
        assert entry.event not in sl
    # Juno's own locked secret is hidden until E1
    s1 = case.suspect("juno").secrets[0].content
    assert s1 not in sl
    # nothing private from other suspects
    for other in case.suspects:
        if other.id == "juno":
            continue
        own = {k.text for k in case.suspect("juno").knowledge}
        for fact in other.knowledge:
            if fact.text in own:
                continue  # shared lines like "You do not know who killed Vale."
            assert fact.text not in sl
        for sec in other.secrets:
            assert sec.content not in sl
    game.present(state, case, "juno", "E1")
    assert s1 in json.dumps(game.suspect_slice(case, state, "juno"))


def test_gated_knowledge_hidden_until_secret_unlocks(state, case):
    """Silas can't leak that he stayed in the archive: the model never sees it before S2."""
    archive = "After saying goodbye you went to the tape archive room"
    murder = "you hit him with his gold record"
    sl = json.dumps(game.suspect_slice(case, state, "silas"))
    assert archive not in sl and murder not in sl
    # lie truths are for the judge only, never for the suspect
    for lie in case.suspect("silas").lies:
        assert lie.truth not in sl
    game.present(state, case, "silas", "E1")  # unlocks S2
    sl = json.dumps(game.suspect_slice(case, state, "silas"))
    assert archive in sl and murder not in sl


def test_accusation_correct(state, case):
    game.present(state, case, "juno", "E1")
    r = game.accuse(state, case, "silas", "stolen_song", "E2")
    assert r.correct and r.score == 100
    assert r.reveal["culprit"]["name"] == "Silas Crane"
    assert len(r.reveal["timeline"]) == len(case.truth.timeline)
    with pytest.raises(RuleError):
        game.ask(state, case, "juno")
    with pytest.raises(RuleError):
        game.accuse(state, case, "silas", "stolen_song", "E2")


def test_accusation_partial(state, case):
    r = game.accuse(state, case, "juno", "contract_control", "E1")
    assert not r.correct and r.score == 0
    assert r.reveal["culprit"]["id"] == "silas"


def test_accusation_right_culprit_wrong_rest(state, case):
    r = game.accuse(state, case, "silas", "royalty_fraud", "E1")
    assert r.culprit_correct and not r.correct and r.score == 60


def test_accusation_needs_found_evidence(state, case):
    with pytest.raises(RuleError):
        game.accuse(state, case, "silas", "stolen_song", "E2")


def test_accusation_allowed_with_no_questions_left(state, case):
    state.questions_left = 0
    assert game.accuse(state, case, "silas", "stolen_song", "E1").score == 80


def test_public_view_hides_truth(state, case):
    v = json.dumps(game.public_view(case, state))
    assert case.truth.summary not in v
    assert "S1" not in v


def test_storage_roundtrip(state, case):
    game.present(state, case, "juno", "E1")
    storage.save_game(state)
    loaded = storage.load_game(state.id)
    assert loaded == state
    assert storage.load_game("nope") is None


def test_turns_last_n(state):
    storage.save_game(state)
    for i in range(5):
        storage.add_turn(state.id, "juno", "ask", f"q{i}", f"a{i}", [f"c{i}"])
    storage.add_turn(state.id, "silas", "ask", "qs", "as", [])
    last = storage.get_turns(state.id, "juno", limit=2)
    assert [t["player_text"] for t in last] == ["q3", "q4"]
    assert last[1]["claims"] == ["c4"]
    assert len(storage.get_turns(state.id)) == 6
