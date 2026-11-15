import pytest

from app import config


def test_default_mode_is_mock(monkeypatch):
    monkeypatch.delenv("LLM_MODE", raising=False)
    assert config.get_settings().llm_mode == "mock"


def test_invalid_mode_rejected(monkeypatch):
    monkeypatch.setenv("LLM_MODE", "banana")
    with pytest.raises(ValueError):
        config.get_settings()


def test_repr_hides_key(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-secret-123")
    assert "sk-secret-123" not in repr(config.get_settings())


def test_invalid_reasoning_rejected(monkeypatch):
    monkeypatch.setenv("LLM_REASONING", "max")
    with pytest.raises(ValueError):
        config.get_settings()
