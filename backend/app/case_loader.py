"""Loads and validates case files from cases/*.json."""
import json
import re
from functools import lru_cache
from pathlib import Path

from .config import CASES_DIR
from .models import Case

_SAFE_ID = re.compile(r"^[a-z0-9_]+$")


def load_case_file(path: Path) -> Case:
    """Read one JSON file and validate it. Raises pydantic.ValidationError if invalid."""
    with open(path, encoding="utf-8") as f:
        return Case.model_validate(json.load(f))


@lru_cache(maxsize=8)
def load_case(case_id: str) -> Case:
    """Load cases/<case_id>.json. The id is checked so it can't escape the cases folder."""
    if not _SAFE_ID.match(case_id):
        raise ValueError(f"invalid case id {case_id!r}")
    path = CASES_DIR / f"{case_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"case {case_id!r} not found")
    return load_case_file(path)
