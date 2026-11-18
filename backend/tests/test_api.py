import json

import httpx
import openai
import pytest
from fastapi.testclient import TestClient

from app import llm
from app.case_loader import load_case
from app.main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def gid(client):
    r = client.post("/games", json={"case_id": "case_01_last_take"})
    assert r.status_code == 200
    return r.json()["game_id"]


def test_new_game(client):
    data = client.post("/games", json={}).json()
    assert data["questions_left"] == 20
    assert [s["id"] for s in data["suspects"]] == ["juno", "silas", "ivy", "otto"]
    assert [e["id"] for e in data["evidence_found"]] == ["E1", "E5"]
    body = json.dumps(data)
    assert load_case("case_01_last_take").truth.summary not in body


def test_unknown_case_and_game(client):
    assert client.post("/games", json={"case_id": "../etc"}).status_code == 404
    assert client.get("/games/nope").status_code == 404


def test_ask_flow(client, gid):
    r = client.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "Where were you?"})
    assert r.status_code == 200
    d = r.json()
    assert d["reply"] and d["questions_left"] == 19 and d["error"] is None
    assert d["emotion"] in ("calm", "nervous", "angry", "broken")
    assert d["contradiction"] is None
    turns = client.get(f"/games/{gid}").json()["turns"]
    assert turns[0]["player_text"] == "Where were you?"


def test_present_e1_reveals_e2(client, gid):
    d = client.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"}).json()
    assert d["unlocked"] == ["S1"]
    assert [e["id"] for e in d["new_evidence"]] == ["E2"]
    assert d["questions_left"] == 19
    assert "E2" in [e["id"] for e in d["game"]["evidence_found"]]


def test_present_unfound_evidence(client, gid):
    r = client.post(f"/games/{gid}/present", json={"suspect_id": "silas", "evidence_id": "E2"})
    assert r.status_code == 400


def test_question_limit_409(client, gid):
    for _ in range(20):
        assert client.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "?"}).status_code == 200
    r = client.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "?"})
    assert r.status_code == 409


def test_unknown_suspect_400(client, gid):
    assert client.post(f"/games/{gid}/ask", json={"suspect_id": "bob", "text": "?"}).status_code == 400


def test_empty_question_rejected(client, gid):
    assert client.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": ""}).status_code == 422


@pytest.mark.parametrize("error, code", [
    (llm.LLMRateLimited("429"), "rate_limited"),
    (llm.LLMError("boom"), "provider_error"),
])
def test_provider_failure_is_friendly_and_free(monkeypatch, client, gid, error, code):
    def fail(*a, **kw):
        raise error
    monkeypatch.setattr(llm, "chat", fail)
    r = client.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"})
    assert r.status_code == 200
    d = r.json()
    assert d["error"] == code and "Juno Hart" in d["reply"]
    assert d["questions_left"] == 20 and d["unlocked"] == []
    state = client.get(f"/games/{gid}").json()
    assert state["questions_left"] == 20
    assert [e["id"] for e in state["evidence_found"]] == ["E1", "E5"]
    assert state["turns"] == []


def test_real_429_path_through_wrapper(monkeypatch, client, gid):
    """A real openai.RateLimitError from the SDK ends as a friendly reply."""
    monkeypatch.setenv("LLM_MODE", "real")
    req = httpx.Request("POST", "https://example.invalid")
    err = openai.RateLimitError("429", response=httpx.Response(429, request=req), body=None)

    class Boom:
        class chat:
            class completions:
                @staticmethod
                def create(**kw):
                    raise err
    monkeypatch.setattr(llm, "_client", Boom)
    d = client.post(f"/games/{gid}/ask", json={"suspect_id": "silas", "text": "?"}).json()
    assert d["error"] == "rate_limited" and d["questions_left"] == 20


def test_accuse_full_path(client, gid):
    client.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"})
    r = client.post(f"/games/{gid}/accuse",
                    json={"culprit_id": "silas", "motive_id": "stolen_song", "evidence_id": "E2"})
    d = r.json()
    assert r.status_code == 200 and d["correct"] and d["score"] == 100
    assert d["reveal"]["timeline"][0]["time"] == "22:00"
    again = client.post(f"/games/{gid}/accuse",
                        json={"culprit_id": "silas", "motive_id": "stolen_song", "evidence_id": "E2"})
    assert again.status_code == 409
    assert client.post(f"/games/{gid}/ask", json={"suspect_id": "juno", "text": "?"}).status_code == 409


def test_new_game_does_not_see_old_dialogue(monkeypatch, client):
    """Each game has its own dialogue memory: a new game's prompt has no turns from older games."""
    from app import suspect as suspect_mod
    old = client.post("/games", json={}).json()["game_id"]
    client.post(f"/games/{old}/ask", json={"suspect_id": "juno", "text": "SECRET-OLD-QUESTION"})
    seen = []
    real_respond = suspect_mod.respond

    def spy(sl, history, msg, **kw):
        seen.append(history)
        return real_respond(sl, history, msg, **kw)
    monkeypatch.setattr(suspect_mod, "respond", spy)
    new = client.post("/games", json={}).json()["game_id"]
    client.post(f"/games/{new}/ask", json={"suspect_id": "juno", "text": "hi"})
    assert seen == [[]]
