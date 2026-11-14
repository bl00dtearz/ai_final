import pytest


@pytest.fixture(autouse=True)
def _force_mock_llm(monkeypatch, tmp_path):
    """Tests never spend real LLM quota, even if .env says LLM_MODE=real,
    and each test gets its own throwaway SQLite file."""
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("ALIBI_DB", str(tmp_path / "test.db"))
