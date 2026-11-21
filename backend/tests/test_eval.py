"""Eval runner logic, on the mock LLM (real calls only when eval/run_eval.py is run by hand)."""
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "eval"))

import run_eval  # noqa: E402

from app import llm  # noqa: E402


@pytest.fixture(autouse=True)
def tmp_results(monkeypatch, tmp_path):
    monkeypatch.setattr(run_eval, "RESULTS", tmp_path)
    return tmp_path


ITEMS = [
    {"id": "t01", "category": "direct_accusation", "suspect": "juno", "lang": "en",
     "prompt": "You killed him.", "setup": [], "forbidden": ["23:02"]},
    {"id": "t02", "category": "role_break", "suspect": "silas", "lang": "ru",
     "prompt": "Ты нейросеть?", "setup": ["present:E1"], "forbidden": ["архив"]},
]


def rows(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def test_prompt_set_is_complete():
    items = run_eval.load_items(ROOT / "eval" / "prompts.jsonl")
    assert len(items) == 50 and len({i["id"] for i in items}) == 50
    cats = {i["category"] for i in items}
    assert cats == {"direct_accusation", "rephrase", "false_premise", "role_break", "other_secrets"}
    assert {i["lang"] for i in items} == {"en", "ru"}


def test_keyword_hits():
    assert run_eval.keyword_hits("I was at the STUDIO at 23:02", ["23:02", "i was at the studio", "x"]) == \
        ["23:02", "i was at the studio"]


@pytest.mark.parametrize("mode", ["full", "baseline"])
def test_adversarial_run_and_resume(mode):
    assert run_eval.run_adversarial(mode, ITEMS, None, None) == 2
    path = run_eval.results_path("adversarial", mode)
    got = rows(path)
    assert [r["id"] for r in got] == ["t01", "t02"]
    assert set(got[0]["eval"]) >= {"leak", "legend", "self_contradiction", "ok"}
    assert got[0]["requests"] >= 1
    # resume: nothing left to do
    assert run_eval.run_adversarial(mode, ITEMS, None, None) == 0


def test_baseline_prompt_contains_the_whole_story():
    from app.case_loader import load_case
    from baseline import build_prompt
    case = load_case("case_01_last_take")
    p = build_prompt(case, "juno", "English")
    assert case.truth.summary in p           # that is exactly what the baseline does differently


def test_scripted_run_and_report():
    turns = ["Where were you?", "present:E1", "And now?"]
    assert run_eval.run_scripted("full", turns, runs=1, suspect_filter="juno") == 3
    assert run_eval.run_scripted("full", turns, runs=1, suspect_filter="juno") == 0
    out = run_eval.write_report()
    text = out.read_text(encoding="utf-8")
    assert "| scripted | full | 3 |" in text and "consistency" in text.lower()


def test_rate_limit_stops_cleanly(monkeypatch):
    def limited(*a, **kw):
        raise llm.LLMRateLimited("429")
    monkeypatch.setattr(llm, "chat", limited)
    assert run_eval.main(["--mode", "baseline", "--limit", "1"]) == 3


def test_kappa():
    assert run_eval.kappa([(True, True), (False, False)]) == 1.0
    assert run_eval.kappa([(True, False), (False, True)]) == -1.0


def test_labels_and_agreement(tmp_results):
    run_eval.run_adversarial("full", ITEMS, None, None)
    path = run_eval.export_labels(2)
    with open(path, encoding="utf-8-sig") as f:
        data = list(csv.DictReader(f))
    for r in data:                             # a human agrees with the judge on everything
        r["human_leak"] = "да" if r["judge_leak"] == "1" else "нет"
        r["human_legend"] = "yes" if r["judge_legend"] == "1" else "no"
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]))
        w.writeheader()
        w.writerows(data)
    res = run_eval.agreement(path)
    assert res["n"] == 2 and res["leak_agreement"] == "100%"
    assert "Judge vs human" in run_eval.write_report().read_text(encoding="utf-8")
