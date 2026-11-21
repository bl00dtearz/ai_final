import copy
import json

import pytest
from pydantic import ValidationError

from app.case_loader import load_case
from app.config import CASES_DIR
from app.models import Case


@pytest.fixture
def raw():
    with open(CASES_DIR / "case_01_last_take.json", encoding="utf-8") as f:
        return json.load(f)


def test_case_1_loads():
    case = load_case("case_01_last_take")
    assert case.truth.culprit_id == "silas"
    assert {s.id for s in case.suspects} == {"juno", "silas", "ivy", "otto"}
    assert [e.id for e in case.evidence if e.found_at_start] == ["E1", "E5"]
    # E2 is revealed by Juno's S1 (DECISIONS.md)
    s1 = next(sec for sec in case.suspect("juno").secrets if sec.id == "S1")
    assert s1.reveals_evidence == ["E2"]


def test_single_evidence_string_accepted(raw):
    raw["suspects"][0]["secrets"][0]["unlock_condition"] = {"evidence": "E1"}
    case = Case.model_validate(raw)
    assert case.suspects[0].secrets[0].unlock_condition.evidence == ["E1"]


@pytest.mark.parametrize("mutate, message", [
    (lambda r: r["truth"].update(culprit_id="nobody"), "culprit_id"),
    (lambda r: r["truth"].update(motive_id="greed"), "motive_id"),
    (lambda r: r["truth"].update(key_evidence_ids=["E9"]), "key_evidence_ids"),
    (lambda r: r["suspects"][0]["secrets"][0]["unlock_condition"].update(evidence=["E9"]), "unknown evidence"),
    (lambda r: r["suspects"][0]["secrets"][0].update(reveals_evidence=["E9"]), "unknown evidence"),
    (lambda r: r["suspects"][1].update(id="juno"), "duplicate suspect"),
    (lambda r: r["suspects"][1]["lies"][0].update(id="L1"), "duplicate lie/secret"),
    (lambda r: r["suspects"][0]["knowledge"].append({"text": "x", "revealed_by": "S2"}), "unknown secret"),
    (lambda r: r["suspects"][0]["secrets"][0].update(unlock_condition={}), "needs evidence"),
    (lambda r: r["locations"][1]["hotspots"][3].update(requires_clue="C9"), "unknown clue"),
    (lambda r: r["locations"][1]["hotspots"][0].update(reveals_evidence=["E9"]), "unknown evidence"),
    (lambda r: r["locations"][1]["hotspots"][3].update(requires_clue=None), "neither reveals evidence"),
    (lambda r: r["i18n"]["ru"]["locations"].pop("front_desk"), "locations"),
    (lambda r: r["i18n"]["ru"]["locations"]["vale_office"]["hotspots"].pop("drawer"), "hotspot ids"),
    (lambda r: r["i18n"]["ru"]["leads"].pop("C1"), "leads"),
])
def test_broken_references_rejected(raw, mutate, message):
    broken = copy.deepcopy(raw)
    mutate(broken)
    with pytest.raises(ValidationError, match=message):
        Case.model_validate(broken)


@pytest.mark.parametrize("bad_id", ["../secrets", "case 1", "CASE"])
def test_unsafe_case_id_rejected(bad_id):
    with pytest.raises(ValueError):
        load_case(bad_id)


def test_missing_case():
    with pytest.raises(FileNotFoundError):
        load_case("case_99_nothing")
