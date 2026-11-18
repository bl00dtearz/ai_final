import json

import pytest

from app import game, llm, suspect
from app.case_loader import load_case


@pytest.fixture
def case():
    return load_case("case_01_last_take")


@pytest.fixture
def state(case):
    return game.new_game(case)


def test_prompt_contains_only_own_slice(case, state):
    prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "silas"))
    assert "Silas Crane" in prompt
    assert case.truth.summary not in prompt
    # locked secrets are absent
    for sec in case.suspect("silas").secrets:
        assert sec.content not in prompt
    # other suspects' private data is absent
    for other in ("juno", "ivy", "otto"):
        for sec in case.suspect(other).secrets:
            assert sec.content not in prompt
        for lie in case.suspect(other).lies:
            assert lie.claim not in prompt


def test_unlocked_secret_enters_prompt(case, state):
    game.present(state, case, "silas", "E1")
    prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "silas"))
    s2 = case.suspect("silas").secrets[0].content
    assert s2 in prompt


def test_history_is_limited(case, state):
    sl = game.suspect_slice(case, state, "juno")
    history = [{"kind": "ask", "player_text": f"q{i}", "reply": f"a{i}", "claims": []} for i in range(10)]
    msgs = suspect.build_messages(sl, history, "now")
    assert len(msgs) == 1 + 2 * suspect.HISTORY_TURNS + 1
    assert msgs[1]["content"] == "q4"
    assert msgs[-1]["content"] == "now"


@pytest.mark.parametrize("text", [
    '{"reply": "Hi.", "emotion_hint": "nervous", "claims": ["I was home."]}',
    '```json\n{"reply": "Hi.", "emotion_hint": "nervous", "claims": ["I was home."]}\n```',
    'Sure! {"reply": "Hi.", "emotion_hint": "nervous", "claims": ["I was home."]} Hope that helps.',
])
def test_parse_good_json(text):
    assert suspect.parse_reply(text) == {"reply": "Hi.", "emotion_hint": "nervous",
                                         "claims": ["I was home."], "mentioned": []}


@pytest.mark.parametrize("text", ["just words", '{"reply": "unterminated', '{"claims": []}',
                                  '{"reply": ""}', "[1, 2]"])
def test_parse_bad_json(text):
    assert suspect.parse_reply(text) is None


def test_parse_normalises_fields():
    r = suspect.parse_reply('{"reply": "x", "emotion_hint": "furious", "claims": "nope", "mentioned": [1, "C1"]}')
    assert r == {"reply": "x", "emotion_hint": "calm", "claims": [], "mentioned": ["C1"]}


def test_fallback_text():
    assert suspect.fallback_text('{"reply": "I left at ten.", "claims": [') == "I left at ten."
    assert suspect.fallback_text("Just a plain sentence.") == "Just a plain sentence."


def _scripted_chat(monkeypatch, texts):
    calls = []

    def fake_chat(messages, **kw):
        calls.append(messages)
        return llm.LLMResult(text=texts[len(calls) - 1], model="m", input_tokens=10,
                             output_tokens=5, cost_usd=0.001)
    monkeypatch.setattr(llm, "chat", fake_chat)
    return calls


def test_respond_ok_first_try(monkeypatch, case, state):
    calls = _scripted_chat(monkeypatch, ['{"reply": "No.", "emotion_hint": "calm", "claims": []}'])
    r = suspect.respond(game.suspect_slice(case, state, "juno"), [], "hi", suspect_id="juno")
    assert r.reply == "No." and r.parsed_ok and len(calls) == 1


def test_respond_retries_once_then_succeeds(monkeypatch, case, state):
    calls = _scripted_chat(monkeypatch, ["broken", '{"reply": "Fine.", "claims": ["x"]}'])
    r = suspect.respond(game.suspect_slice(case, state, "juno"), [], "hi", suspect_id="juno")
    assert r.reply == "Fine." and r.claims == ["x"] and r.llm_calls == 2
    assert r.cost_usd == pytest.approx(0.002)
    assert "ONLY the JSON" in calls[1][-1]["content"]


def test_respond_falls_back_to_raw_text(monkeypatch, case, state):
    _scripted_chat(monkeypatch, ["broken", "I was home, detective."])
    r = suspect.respond(game.suspect_slice(case, state, "juno"), [], "hi", suspect_id="juno")
    assert r.reply == "I was home, detective." and r.claims == [] and not r.parsed_ok


def test_mock_mode_end_to_end(case, state):
    r = suspect.respond(game.suspect_slice(case, state, "juno"), [], "hi", suspect_id="juno")
    assert r.parsed_ok and r.reply
    json.dumps(r.__dict__)


def test_admission_note_added_on_unlock(monkeypatch, case, state):
    calls = _scripted_chat(monkeypatch, ['{"reply": "Fine, I stayed.", "claims": []}'])
    secret = case.suspect("silas").secrets[0].content
    suspect.respond(game.suspect_slice(case, state, "silas"), [], "Explain this.",
                    suspect_id="silas", just_unlocked=[secret])
    last = calls[0][-1]["content"]
    assert last.startswith("Explain this.") and secret in last and "admit" in last


def test_no_admission_note_without_unlock():
    assert suspect.admission_note([]) == ""


def test_secret_unlocked_this_turn_is_not_listed_as_already_admitted(monkeypatch, case, state):
    """Bug seen in play: on the unlock turn Juno said "as I already told you" in a fresh game."""
    calls = _scripted_chat(monkeypatch, ['{"reply": "Fine.", "claims": []}'] * 2)
    s1 = case.suspect("juno").secrets[0].content
    game.present(state, case, "juno", "E1")  # unlocks S1
    sl = game.suspect_slice(case, state, "juno")
    assert s1 in sl["unlocked_secrets"]
    suspect.respond(sl, [], "Explain this.", suspect_id="juno", just_unlocked=[s1])
    system, last = calls[0][0]["content"], calls[0][-1]["content"]
    admitted_section = system.split("=== ALREADY ADMITTED")[1].split("===")[1]
    assert s1 not in admitted_section          # not "already"
    assert s1 in last                           # but admitted now, via the stage note
    assert "have not said any of it before" in system
    # next turn: now it IS already admitted
    suspect.respond(sl, [], "And then?", suspect_id="juno")
    assert s1 in calls[1][0]["content"].split("=== ALREADY ADMITTED")[1]
