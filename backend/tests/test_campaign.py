"""City map: unlock rules and the /campaign API."""
import uuid

import pytest
from fastapi.testclient import TestClient

from app import campaign, game
from app.case_loader import load_case
from app.main import app


@pytest.fixture
def case():
    return load_case("case_01_last_take")


def finished(case, culprit="silas", motive="stolen_song", evidence="E1", questions_left=20, extra_evidence=()):
    g = game.new_game(case)
    g.evidence_found += list(extra_evidence)
    g.questions_left = questions_left
    game.accuse(g, case, culprit, motive, evidence)
    return g


def statuses(games, lang="en"):
    return {i["id"]: i["status"] for i in campaign.campaign_view(games, lang)["incidents"]}


def test_map_file_is_valid():
    cmap = campaign.load_map()
    assert [i.id for i in cmap.incidents][0] == "last_take"
    assert sum(1 for i in cmap.incidents if i.case_id) == 1


def test_new_player_sees_only_case_one(case):
    s = statuses([])
    assert s["last_take"] == "open"
    assert all(v == "locked" for k, v in s.items() if k != "last_take")


def test_locked_incidents_keep_their_mystery():
    inc = next(i for i in campaign.campaign_view([])["incidents"] if i["id"] == "low_tide")
    assert inc["name"] == "???" and inc["teaser"] == "" and inc["hint"]


def test_correct_solve_opens_two(case):
    s = statuses([finished(case, evidence="E2", extra_evidence=["E2"], questions_left=5)])
    assert s["last_take"] == "solved"
    assert s["low_tide"] == "coming_soon" and s["neon_ledger"] == "coming_soon"
    assert s["wrong_man"] == "locked" and s["static_night"] == "locked"   # not fast enough


def test_wrong_culprit_opens_the_wrong_man(case):
    s = statuses([finished(case, culprit="juno", motive="contract_control")])
    assert s["wrong_man"] == "coming_soon" and s["low_tide"] == "locked"
    assert s["last_take"] == "open"                    # not solved: can be replayed


def test_fast_solve_opens_static_night(case):
    s = statuses([finished(case, evidence="E2", extra_evidence=["E2"], questions_left=8)])
    assert s["static_night"] == "coming_soon"


def test_finding_the_ledger_opens_paper_trail(case):
    s = statuses([finished(case, culprit="ivy", motive="royalty_fraud", extra_evidence=["E4"])])
    assert s["paper_trail"] == "coming_soon"


def test_unlocks_are_kept_across_games(case):
    games = [finished(case, culprit="juno", motive="contract_control"),
             finished(case, evidence="E2", extra_evidence=["E2"])]
    s = statuses(games)
    assert s["wrong_man"] == "coming_soon" and s["low_tide"] == "coming_soon"


def test_solved_count_rule(case):
    assert statuses([finished(case, evidence="E2", extra_evidence=["E2"])])["paper_moon"] == "locked"


def test_russian_map():
    view = campaign.campaign_view([], "ru")
    assert view["city"] == "Порт-Люмен"
    assert view["incidents"][0]["name"] == "Последний дубль"


def test_bad_rule_rejected():
    with pytest.raises(ValueError):
        campaign.UnlockRule()


# ---------- API ----------

def test_api_campaign_flow():
    c = TestClient(app)
    pid = str(uuid.uuid4())
    assert c.get(f"/campaign?player_id={pid}").json()["incidents"][0]["status"] == "open"
    gid = c.post("/games", json={"player_id": pid}).json()["game_id"]
    c.post(f"/games/{gid}/present", json={"suspect_id": "juno", "evidence_id": "E1"})   # -> E2
    c.post(f"/games/{gid}/accuse", json={"culprit_id": "silas", "motive_id": "stolen_song", "evidence_id": "E2"})
    s = {i["id"]: i["status"] for i in c.get(f"/campaign?player_id={pid}&lang=ru").json()["incidents"]}
    assert s["last_take"] == "solved" and s["low_tide"] == "coming_soon" and s["static_night"] == "coming_soon"
    # another player is not affected
    other = {i["id"]: i["status"] for i in c.get(f"/campaign?player_id={uuid.uuid4()}").json()["incidents"]}
    assert other["low_tide"] == "locked"


def test_api_bad_player_id():
    c = TestClient(app)
    assert c.get("/campaign?player_id=../../etc").status_code == 422
    assert c.post("/games", json={"player_id": "x' OR 1=1"}).status_code == 422
