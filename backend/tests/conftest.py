import pytest

from app import llm


@pytest.fixture(autouse=True)
def _force_mock_llm(monkeypatch, tmp_path):
    """Tests never spend real LLM quota, even if .env says LLM_MODE=real,
    and each test gets its own throwaway SQLite file."""
    monkeypatch.setenv("LLM_MODE", "mock")
    # The judge is tested on its own (test_judge.py); other tests run without it.
    monkeypatch.setenv("JUDGE_MODE", "off")
    llm._mock_counter.clear()  # mock lines rotate; every test starts from the first line
    monkeypatch.setenv("ALIBI_DB", str(tmp_path / "test.db"))
