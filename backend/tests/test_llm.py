import json
import logging
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import llm


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    monkeypatch.setattr(llm, "_client", None)
    llm._costs.clear()
    llm._mock_counter.clear()


def _real_env(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "real")
    monkeypatch.setenv("LLM_BASE_URL", "https://example.invalid/v1")
    monkeypatch.setenv("LLM_API_KEY", "sk-test-SECRET")
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-4o-mini")


class FakeClient:
    def __init__(self, text="hi", prompt_tokens=1000, completion_tokens=200, error=None):
        self.text, self.pt, self.ct, self.error = text, prompt_tokens, completion_tokens, error
        self.calls = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=self.text))],
            usage=SimpleNamespace(prompt_tokens=self.pt, completion_tokens=self.ct))


def test_price_math():
    # gpt-4o-mini: $0.15 / 1M in, $0.60 / 1M out
    assert llm.price_for("openai/gpt-4o-mini", 1_000_000, 1_000_000) == pytest.approx(0.75)
    assert llm.price_for("some/model:free", 10_000, 10_000) == 0.0
    assert llm.price_for("unknown/model", 10_000, 10_000) == 0.0


def test_real_call_tracks_tokens_and_cost(monkeypatch):
    _real_env(monkeypatch)
    fake = FakeClient()
    monkeypatch.setattr(llm, "_client", fake)
    r1 = llm.chat([{"role": "user", "content": "x"}], tag="suspect:juno", game_id="g1")
    llm.chat([{"role": "user", "content": "y"}], tag="suspect:silas", game_id="g1")
    assert r1.text == "hi"
    assert fake.calls[0]["model"] == "openai/gpt-4o-mini"
    cost = llm.get_game_cost("g1")
    assert cost.calls == 2
    assert cost.input_tokens == 2000 and cost.output_tokens == 400
    assert cost.cost_usd == pytest.approx(2 * (1000 * 0.15 + 200 * 0.60) / 1e6)


def test_key_never_logged(monkeypatch, caplog):
    _real_env(monkeypatch)
    monkeypatch.setattr(llm, "_client", FakeClient())
    with caplog.at_level(logging.DEBUG, logger="alibi.llm"):
        llm.chat([{"role": "user", "content": "x"}], tag="suspect:juno", game_id="g1")
    assert caplog.records
    assert "sk-test-SECRET" not in caplog.text


def test_rate_limit_mapped(monkeypatch):
    _real_env(monkeypatch)
    req = httpx.Request("POST", "https://example.invalid")
    err = openai.RateLimitError("429", response=httpx.Response(429, request=req), body=None)
    monkeypatch.setattr(llm, "_client", FakeClient(error=err))
    with pytest.raises(llm.LLMRateLimited):
        llm.chat([], tag="suspect:juno")


def test_connection_error_mapped(monkeypatch):
    _real_env(monkeypatch)
    err = openai.APIConnectionError(request=httpx.Request("POST", "https://example.invalid"))
    monkeypatch.setattr(llm, "_client", FakeClient(error=err))
    with pytest.raises(llm.LLMError):
        llm.chat([], tag="suspect:juno")


def test_real_mode_without_key_fails_cleanly(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "real")
    monkeypatch.setenv("LLM_API_KEY", "")
    with pytest.raises(llm.LLMError, match="not set"):
        llm.chat([], tag="suspect:juno")


def test_mock_mode_makes_no_client(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")

    def boom():
        raise AssertionError("client must not be built in mock mode")
    monkeypatch.setattr(llm, "_get_client", boom)
    r = llm.chat([], tag="suspect:juno", game_id="g2")
    data = json.loads(r.text)
    assert set(data) == {"reply", "emotion_hint", "claims", "mentioned"}
    assert r.cost_usd == 0 and llm.get_game_cost("g2").calls == 1


def test_mock_rotates_lines(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")
    a = json.loads(llm.chat([], tag="suspect:silas").text)["reply"]
    b = json.loads(llm.chat([], tag="suspect:silas").text)["reply"]
    assert a != b


@pytest.mark.parametrize("setting, body", [
    ("off", {"reasoning": {"enabled": False}}),
    ("low", {"reasoning": {"effort": "low", "exclude": True}}),
    ("default", {}),
])
def test_reasoning_body(setting, body):
    assert llm.reasoning_body(setting) == body


def test_reasoning_sent_to_provider(monkeypatch):
    _real_env(monkeypatch)
    monkeypatch.delenv("LLM_REASONING", raising=False)
    fake = FakeClient()
    monkeypatch.setattr(llm, "_client", fake)
    llm.chat([], tag="suspect:juno")
    assert fake.calls[0]["extra_body"] == {"reasoning": {"enabled": False}}
