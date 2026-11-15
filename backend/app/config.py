"""Central settings. Values come from the environment (.env via python-dotenv).

Secrets (LLM_API_KEY) are read here and never printed or logged.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
CASES_DIR = REPO_ROOT / "cases"

# Load .env from the repo root (does nothing if the file is missing).
load_dotenv(REPO_ROOT / ".env")

# Game rules
MAX_QUESTIONS = 20

# Checkpoint subset (PLAN.md section 5): the case file holds the full story,
# but the game only exposes these suspects and evidence for now.
CHECKPOINT = {
    "active_suspects": ["juno", "silas"],
    "active_evidence": ["E1", "E2"],
}


@dataclass(frozen=True)
class Settings:
    llm_mode: str
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    judge_model: str
    db_path: str
    llm_reasoning: str = "off"

    def __repr__(self) -> str:  # never show the key
        return (f"Settings(llm_mode={self.llm_mode!r}, llm_base_url={self.llm_base_url!r}, "
                f"llm_model={self.llm_model!r}, judge_model={self.judge_model!r}, api_key=***)")


def get_settings() -> Settings:
    mode = os.getenv("LLM_MODE", "mock").strip().lower() or "mock"
    if mode not in ("mock", "real"):
        raise ValueError(f"LLM_MODE must be 'mock' or 'real', got {mode!r}")
    return Settings(
        llm_mode=mode,
        llm_base_url=os.getenv("LLM_BASE_URL", ""),
        llm_api_key=os.getenv("LLM_API_KEY", ""),
        llm_model=os.getenv("LLM_MODEL", ""),
        judge_model=os.getenv("JUDGE_MODEL", ""),
        db_path=os.getenv("ALIBI_DB", str(REPO_ROOT / "backend" / "alibi.db")),
        llm_reasoning=_reasoning(),
    )


def _reasoning() -> str:
    v = os.getenv("LLM_REASONING", "off").strip().lower() or "off"
    if v not in ("off", "low", "medium", "high", "default"):
        raise ValueError(f"LLM_REASONING must be off|low|medium|high|default, got {v!r}")
    return v
