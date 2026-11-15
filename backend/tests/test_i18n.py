import copy
import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app import game, suspect
from app.case_loader import load_case
from app.config import CASES_DIR
from app.main import app
from app.models import Case


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def raw():
    with open(CASES_DIR / "case_01_last_take.json", encoding="utf-8") as f:
        return json.load(f)


def test_russian_game_view(client):
    d = client.post("/games", json={"lang": "ru"}).json()
    assert d["lang"] == "ru"
    assert d["title"] == "Последний дубль"
    assert d["suspects"][0]["name"] == "Джуно Харт"
    assert d["evidence_found"][0]["name"] == "Журнал охраны"
    assert d["motives"][0]["label"].startswith("Месть")


def test_default_is_english(client):
    d = client.post("/games", json={}).json()
    assert d["lang"] == "en" and d["title"] == "Last Take"


def test_unknown_language_rejected(client):
    assert client.post("/games", json={"lang": "de"}).status_code == 422


def test_russian_flow_and_reveal(client):
    gid = client.post("/games", json={"lang": "ru"}).json()["game_id"]
    d = client.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"}).json()
    assert d["new_evidence"][0]["name"] == "Плёнка из аппаратной"
    assert any("а" <= ch <= "я" for ch in d["reply"].lower())  # mock gives a Russian line
    r = client.post(f"/games/{gid}/accuse",
                    json={"culprit_id": "silas", "motive_id": "stolen_song", "evidence_id": "E2"}).json()
    assert r["correct"]
    assert r["reveal"]["culprit"]["name"] == "Сайлас Крейн"
    assert r["reveal"]["timeline"][0] == {"time": "22:00", "event": "Вечерняя сессия закончена. Всех отправляют по домам."}


def test_prompt_states_language():
    case = load_case("case_01_last_take")
    state = game.new_game(case, "ru")
    prompt = suspect.build_system_prompt(game.suspect_slice(case, state, "juno"))
    assert "Always answer in Russian" in prompt
    assert "Victor Vale = Виктор Вейл" in prompt
    en = suspect.build_system_prompt(game.suspect_slice(case, game.new_game(case), "juno"))
    assert "Write names exactly" not in en


def test_russian_texts_do_not_reach_the_suspect_truth():
    """The translated reveal (truth) must not enter a suspect prompt either."""
    case = load_case("case_01_last_take")
    state = game.new_game(case, "ru")
    sl = json.dumps(game.suspect_slice(case, state, "silas"), ensure_ascii=False)
    assert case.i18n["ru"].summary not in sl


@pytest.mark.parametrize("mutate, message", [
    (lambda r: r["i18n"]["ru"]["evidence"].pop("E5"), "evidence"),
    (lambda r: r["i18n"]["ru"]["timeline"].pop(), "timeline"),
    (lambda r: r["i18n"]["ru"]["suspects"].update(bob={"name": "x", "role": "y"}), "suspects"),
])
def test_broken_translation_rejected(raw, mutate, message):
    broken = copy.deepcopy(raw)
    mutate(broken)
    with pytest.raises(ValidationError, match=message):
        Case.model_validate(broken)
