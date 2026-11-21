"""Judge loop (CLAUDE.md AI design #2): verdict parsing, regenerate / deflect, caught
contradictions, fail-open, and the rule that the judge's reason never reaches a suspect."""
import json

import pytest
from fastapi.testclient import TestClient

from app import game, judge, llm, storage
from app.case_loader import load_case
from app.main import app

TRUTH_REASON = "He says it, but Silas killed Vale at 23:35 with the gold record."


@pytest.fixture
def case():
    return load_case("case_01_last_take")


@pytest.fixture
def judged(monkeypatch):
    monkeypatch.setenv("JUDGE_MODE", "risky")


def scripted(monkeypatch, suspect_texts, judge_texts):
    """Fake LLM: suspect calls and judge calls get their own scripted outputs."""
    calls = {"suspect": [], "judge": []}

    def fake_chat(messages, *, tag="", **kw):
        kind = "judge" if tag == "judge" else "suspect"
        calls[kind].append(messages)
        pool = judge_texts if kind == "judge" else suspect_texts
        text = pool[min(len(calls[kind]), len(pool)) - 1]
        return llm.LLMResult(text=text, model="m", input_tokens=0, output_tokens=0, cost_usd=0.001)
    monkeypatch.setattr(llm, "chat", fake_chat)
    return calls


def say(reply, claims=("I was home.",)):
    return json.dumps({"reply": reply, "claims": list(claims), "emotion_hint": "calm"})


def verdict(leak=False, legend=False, sc=None, reason="ok", quote=""):
    return json.dumps({"leak": leak, "contradiction_with_legend": legend, "quote": quote,
                       "self_contradiction": sc, "reason": reason})


def new_game(lang="en"):
    c = TestClient(app)
    return c, c.post("/games", json={"lang": lang}).json()["game_id"]


# ---------- unit ----------

@pytest.mark.parametrize("mode, claims, admitting, expected", [
    ("off", ["x"], True, False),
    ("always", [], False, True),
    ("risky", [], False, False),     # small talk: no judge call (free tier)
    ("risky", ["x"], False, True),
    ("risky", [], True, True),       # admissions are always checked
])
def test_needs_judge(mode, claims, admitting, expected):
    assert judge.needs_judge(claims, admitting, mode) is expected


def test_bad_judge_mode(monkeypatch):
    monkeypatch.setenv("JUDGE_MODE", "sometimes")
    with pytest.raises(ValueError):
        judge.judge_mode()


def test_parse_verdict():
    v = judge.parse_verdict('```json\n' + verdict(sc={"earlier": "a", "now": "b"}) + '\n```')
    assert v.self_contradiction == {"earlier": "a", "now": "b", "speaker": ""} and not v.reject
    assert judge.parse_verdict(verdict(leak=True)).reject
    assert judge.parse_verdict("no json") is None
    assert judge.parse_verdict('{"reason": "x"}') is None
    # half-filled contradiction is ignored
    assert judge.parse_verdict(verdict(sc={"earlier": "a"})).self_contradiction is None


def test_judge_context_has_truth_and_locked_secrets(case):
    ctx = judge.build_context(case, [], "silas", ["k"], ["I left at 22:30."], [], False)
    msgs = judge.build_messages(ctx, "draft", [])
    text = msgs[1]["content"]
    assert case.truth.summary in text
    assert case.suspect("silas").secrets[0].content in text   # locked: the judge must know it
    assert "I left at 22:30." in text


# ---------- API loop ----------

def test_clean_draft_passes(monkeypatch, judged):
    calls = scripted(monkeypatch, [say("I was home.")], [verdict()])
    c, gid = new_game()
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "Where were you?"}).json()
    assert d["reply"] == "I was home." and d["contradiction"] is None
    assert len(calls["judge"]) == 1


def test_small_talk_skips_judge(monkeypatch, judged):
    calls = scripted(monkeypatch, [say("Lovely weather.", claims=())], [verdict()])
    c, gid = new_game()
    c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "Weather?"})
    assert calls["judge"] == []


def test_leak_is_regenerated(monkeypatch, judged):
    calls = scripted(monkeypatch, [say("I stayed in the archive."), say("I left at 22:30.")],
                     [verdict(leak=True, reason=TRUTH_REASON, quote="stayed in the archive"), verdict()])
    c, gid = new_game()
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "Where were you?"}).json()
    assert d["reply"] == "I left at 22:30."
    assert len(calls["suspect"]) == 2 and len(calls["judge"]) == 2
    extra = storage.get_turns(gid)[0]["extra"]["judge"]
    assert extra["retries"] == 1 and not extra["deflected"] and extra["rejected"][0]["leak"]


def test_judge_reason_never_reaches_the_suspect(monkeypatch, judged):
    calls = scripted(monkeypatch, [say("x"), say("y")],
                     [verdict(leak=True, reason=TRUTH_REASON, quote="x"), verdict()])
    c, gid = new_game()
    c.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "?"})
    for messages in calls["suspect"]:
        assert TRUTH_REASON not in json.dumps(messages)
    assert "broke your character's rules" in calls["suspect"][1][-1]["content"]


def test_two_failed_retries_give_a_deflection(monkeypatch, judged):
    calls = scripted(monkeypatch, [say("bad")] * 3, [verdict(legend=True, quote="bad")] * 3)
    c, gid = new_game("ru")
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "?"}).json()
    assert d["reply"] in judge.DEFLECTIONS["ru"]
    assert len(calls["suspect"]) == 1 + judge.MAX_RETRIES
    assert storage.get_turns(gid)[0]["extra"]["judge"]["deflected"]


def test_caught_contradiction_is_shown_and_shakes(monkeypatch, judged):
    sc = {"earlier": "I was home all night.", "now": "I was at the studio.", "speaker": "Juno Hart"}
    scripted(monkeypatch, [say("I was at the studio.")], [verdict(sc=sc)])
    c, gid = new_game("ru")
    before = c.get(f"/games/{gid}").json()["suspects"][0]["nerves"]
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "?"}).json()
    assert d["contradiction"] == {**sc, "speaker": "Джуно Харт"}            # localised name
    assert d["nerves"] == before + game.NERVES_PER_QUESTION + game.NERVES_CAUGHT_LIE
    assert c.get(f"/games/{gid}").json()["turns"][0]["extra"]["contradiction"]["now"] == "I was at the studio."


@pytest.mark.parametrize("judge_output", ["not json at all", llm.LLMError("down")])
def test_judge_failure_fails_open(monkeypatch, judged, judge_output):
    def fake_chat(messages, *, tag="", **kw):
        if tag == "judge":
            if isinstance(judge_output, Exception):
                raise judge_output
            return llm.LLMResult(text=judge_output, model="m", input_tokens=0, output_tokens=0, cost_usd=0)
        return llm.LLMResult(text=say("I was home."), model="m", input_tokens=0, output_tokens=0, cost_usd=0)
    monkeypatch.setattr(llm, "chat", fake_chat)
    c, gid = new_game()
    d = c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "?"}).json()
    assert d["reply"] == "I was home." and d["error"] is None
    assert storage.get_turns(gid)[0]["extra"]["judge"]["ok"] is False


def test_heard_statements_reach_the_judge(monkeypatch, judged):
    calls = scripted(monkeypatch, [say("Otto saw me leave.", claims=("Otto saw me leave at 22:30.",))],
                     [verdict()])
    c, gid = new_game()
    c.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "?"})
    c.post(f"/games/{gid}/ask", json={"suspect_id": "otto", "text": "?"})
    assert 'Silas Crane: "Otto saw me leave at 22:30."' in calls["judge"][1][1]["content"]


def test_mock_mode_shows_contradiction_on_admission(judged):
    """End to end in mock mode (no fakes): Juno lies, then E1 corners her."""
    c, gid = new_game()
    c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "Where were you?"})
    d = c.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"}).json()
    # the player sees Juno's real earlier line (not the short English claim) and her name
    assert d["contradiction"]["earlier"].startswith("I was home all night, detective.")
    assert d["contradiction"]["speaker"] == "Juno Hart"


def test_contradiction_shows_the_earlier_reply_in_russian(judged):
    c, gid = new_game("ru")
    c.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "Где вы были?"})
    d = c.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"}).json()
    assert d["contradiction"]["earlier"].startswith("Я всю ночь была дома")
    assert d["contradiction"]["speaker"] == "Джуно Харт"


def test_rejection_without_a_real_quote_is_dropped():
    """Small judges sometimes flag a planned lie with an invented quote: not a rejection."""
    v = judge.parse_verdict(verdict(leak=True, quote="I stayed until 23:45"), draft="I left at 22:30, ask Otto.")
    assert not v.reject and "quote not found" in v.reason
    v = judge.parse_verdict(verdict(leak=True, quote="I left at 22:30"), draft="Well... I LEFT at 22:30, ask Otto.")
    assert v.reject


def test_judge_sees_public_story_as_allowed(case):
    ctx = judge.build_context(case, [], "ivy", [], [], [], False)
    text = judge.build_messages(ctx, "d", [])[1]["content"]
    assert "PUBLIC STORY (allowed, even if false): " + case.suspect("ivy").public_story in text
