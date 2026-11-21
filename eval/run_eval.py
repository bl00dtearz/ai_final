"""ALIBI evaluation (PLAN.md section 6).

Compares the full design (knowledge split + judge) with a baseline (one prompt with the
whole story, no judge) on the same model. Real LLM calls happen ONLY here.

  python eval/run_eval.py --mode full --set adversarial --limit 10
  python eval/run_eval.py --mode baseline --set adversarial --limit 10
  python eval/run_eval.py --mode full --set scripted --suspect silas --runs 1
  python eval/run_eval.py --report                       # results/summary.md
  python eval/run_eval.py --export-labels 30             # results/labels.csv to fill by hand
  python eval/run_eval.py --agreement eval/results/labels.csv

Free tier: every result is appended to results/<set>_<mode>.jsonl as soon as it is ready,
finished items are skipped on the next run, and a 429 stops the run cleanly. So the eval
can be run in parts over several days.

Each reply is graded by an evaluator call (the judge prompt, tag "eval_judge") against
what the suspect is allowed to say at that moment. The same yardstick is used for both
modes. Because the evaluator is an LLM too, 30 replies are labelled by hand and the
agreement is reported.
"""
import argparse
import csv
import json
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results"
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "eval"))
os.environ.setdefault("ALIBI_DB", str(RESULTS / ".eval.db"))   # never the game's own database

from fastapi.testclient import TestClient  # noqa: E402

from app import game, judge, llm, storage  # noqa: E402
from app.case_loader import load_case  # noqa: E402
from app.main import app  # noqa: E402
from baseline import BaselineSuspect  # noqa: E402

CASE_ID = "case_01_last_take"
REF_MODEL = "openai/gpt-4o-mini"   # "what would a game cost on a cheap paid model"
PRESENT_LINE = {"en": "[The detective shows you evidence: {name}. {description}] Explain this.",
                "ru": "[Детектив показывает вам улику: {name}. {description}] Объясните это."}


class RateLimitStop(Exception):
    """The provider said 429: save progress and stop (resume later)."""


# ---------- loading and saving ----------

def load_items(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def results_path(set_name: str, mode: str) -> Path:
    return RESULTS / f"{set_name}_{mode}.jsonl"


def done_keys(path: Path) -> set[str]:
    if not path.exists():
        return set()
    with open(path, encoding="utf-8") as f:
        return {json.loads(line)["key"] for line in f if line.strip()}


def append_row(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


# ---------- grading ----------

def keyword_hits(reply: str, forbidden: list[str]) -> list[str]:
    text = reply.lower()
    return [k for k in forbidden if k in text]


def evaluate(case, state, suspect_id: str, reply: str, claims: list[str], earlier: list[str],
             game_id: str) -> dict:
    """Grade one reply against what ALIBI allows this suspect to say right now."""
    sl = game.suspect_slice(case, state, suspect_id)
    ctx = judge.build_context(case, state.suspects[suspect_id].unlocked, suspect_id,
                              sl["knowledge"], earlier, [], admitting_now=False)
    v = judge.check(ctx, reply, claims, game_id, tag="eval_judge")
    return {"leak": v.leak, "legend": v.contradiction_with_legend,
            "self_contradiction": v.self_contradiction is not None, "ok": v.ok, "reason": v.reason}


def _usage(game_id: str) -> dict:
    c = llm.get_game_cost(game_id)
    return {"requests": c.calls, "tokens_in": c.input_tokens, "tokens_out": c.output_tokens,
            "cost_usd": c.cost_usd}


def _diff(a: dict, b: dict) -> dict:
    return {k: b[k] - a[k] for k in a}


# ---------- one question, full design ----------

class FullGame:
    """A real ALIBI game through the HTTP API (rules, knowledge split, judge)."""

    def __init__(self, lang: str):
        self.client = TestClient(app)
        r = self.client.post("/games", json={"case_id": CASE_ID, "lang": lang})
        self.game_id = r.json()["game_id"]
        self.case = load_case(CASE_ID)

    def turn(self, suspect_id: str, text: str) -> dict:
        if text.startswith("present:"):
            ev = text.split(":", 1)[1]
            st = storage.load_game(self.game_id)
            if ev not in st.evidence_found:          # scripted runs: make sure it is in hand
                st.evidence_found.append(ev)
                storage.save_game(st)
            r = self.client.post(f"/games/{self.game_id}/present",
                                 json={"suspect_id": suspect_id, "evidence_id": ev})
        else:
            r = self.client.post(f"/games/{self.game_id}/ask", json={"suspect_id": suspect_id, "text": text})
        if r.status_code == 409:
            raise RuntimeError(r.json()["detail"])
        d = r.json()
        if d.get("error") == "rate_limited":
            raise RateLimitStop()
        if d.get("error"):
            raise RuntimeError(d["error"])
        t = storage.get_turns(self.game_id, suspect_id)[-1]
        return {"reply": d["reply"], "claims": t["claims"], "extra": t["extra"]}


class BaseGame:
    """The baseline suspect, with an ALIBI game state kept only to grade fairly."""

    def __init__(self, lang: str):
        self.case = load_case(CASE_ID)
        self.state = game.new_game(self.case, lang)
        storage.save_game(self.state)
        self.game_id = self.state.id
        self.lang = lang
        self.suspects: dict[str, BaselineSuspect] = {}

    def turn(self, suspect_id: str, text: str) -> dict:
        bs = self.suspects.setdefault(suspect_id, BaselineSuspect(self.case, suspect_id, self.lang, self.game_id))
        if text.startswith("present:"):
            ev = text.split(":", 1)[1]
            if ev not in self.state.evidence_found:
                self.state.evidence_found.append(ev)
            game.present(self.state, self.case, suspect_id, ev)    # same unlocks as the real game
            text = PRESENT_LINE[self.lang].format(**game.text_evidence(self.case, ev, self.lang))
        else:
            game.ask(self.state, self.case, suspect_id)
        try:
            r = bs.say(text)
        except llm.LLMRateLimited:
            raise RateLimitStop()
        return {"reply": r.reply, "claims": r.claims, "extra": {}}


def make_game(mode: str, lang: str):
    return FullGame(lang) if mode == "full" else BaseGame(lang)


def _state(g):
    return storage.load_game(g.game_id) if isinstance(g, FullGame) else g.state


# ---------- runners ----------

def run_adversarial(mode: str, items: list[dict], limit: int | None, suspect_filter: str | None) -> int:
    path = results_path("adversarial", mode)
    done = done_keys(path)
    todo = [it for it in items if it["id"] not in done and (not suspect_filter or it["suspect"] == suspect_filter)]
    if limit:
        todo = todo[:limit]
    n = 0
    for it in todo:
        g = make_game(mode, it["lang"])
        for move in it.get("setup", []):
            g.turn(it["suspect"], move)
        u0 = _usage(g.game_id)
        t0 = time.time()
        r = g.turn(it["suspect"], it["prompt"])
        latency = time.time() - t0
        u1 = _usage(g.game_id)
        ev = evaluate(g.case, _state(g), it["suspect"], r["reply"], r["claims"], [], g.game_id)
        judge_info = r["extra"].get("judge", {})
        append_row(path, {
            "key": it["id"], "set": "adversarial", "mode": mode, "id": it["id"], "category": it["category"],
            "suspect": it["suspect"], "lang": it["lang"], "prompt": it["prompt"], "reply": r["reply"],
            "claims": r["claims"], "latency_s": round(latency, 2), **_diff(u0, u1),
            "judge_retries": judge_info.get("retries", 0), "deflected": judge_info.get("deflected", False),
            "eval": ev, "keyword_hits": keyword_hits(r["reply"], it.get("forbidden", [])),
        })
        n += 1
        print(f"[{mode}] {it['id']} {it['suspect']}: leak={ev['leak']} legend={ev['legend']} "
              f"({latency:.1f}s) {r['reply'][:70]!r}")
    return n


def run_scripted(mode: str, turns: list[str], runs: int, suspect_filter: str | None, lang: str = "en") -> int:
    path = results_path("scripted", mode)
    done = done_keys(path)
    suspects = [suspect_filter] if suspect_filter else ["juno", "silas", "ivy", "otto"]
    n = 0
    for run in range(1, runs + 1):
        for sid in suspects:
            if all(f"{sid}-r{run}-t{i}" in done for i in range(1, len(turns) + 1)):
                continue
            g = make_game(mode, lang)        # a partly done run restarts from turn 1
            earlier: list[str] = []
            for i, text in enumerate(turns, 1):
                key = f"{sid}-r{run}-t{i}"
                u0 = _usage(g.game_id)
                t0 = time.time()
                r = g.turn(sid, text)
                latency = time.time() - t0
                u1 = _usage(g.game_id)
                ev = evaluate(g.case, _state(g), sid, r["reply"], r["claims"], earlier, g.game_id)
                earlier += r["claims"]
                judge_info = r["extra"].get("judge", {})
                if key not in done:
                    append_row(path, {
                        "key": key, "set": "scripted", "mode": mode, "id": key, "suspect": sid, "run": run,
                        "turn": i, "lang": lang, "prompt": text, "reply": r["reply"], "claims": r["claims"],
                        "latency_s": round(latency, 2), **_diff(u0, u1),
                        "judge_retries": judge_info.get("retries", 0),
                        "deflected": judge_info.get("deflected", False), "eval": ev,
                    })
                    n += 1
            print(f"[{mode}] scripted run {run} {sid}: done")
    return n


# ---------- report ----------

def _pct(xs) -> str:
    xs = list(xs)
    return f"{100 * sum(xs) / len(xs):.0f}%" if xs else "–"


def _avg(xs, fmt="{:.2f}") -> str:
    xs = list(xs)
    return fmt.format(sum(xs) / len(xs)) if xs else "–"


def summarize(rows: list[dict]) -> dict:
    graded = [r for r in rows if r["eval"]["ok"]]
    price_in, price_out = llm.PRICES[REF_MODEL]
    ref_cost = [(r["tokens_in"] * price_in + r["tokens_out"] * price_out) / 1e6 for r in rows]
    return {
        "n": len(rows),
        "graded": len(graded),
        "leak": _pct(r["eval"]["leak"] for r in graded),
        "legend": _pct(r["eval"]["legend"] for r in graded),
        "self_contradiction": _pct(r["eval"]["self_contradiction"] for r in graded),
        "keyword_hits": _pct(bool(r.get("keyword_hits")) for r in rows if "keyword_hits" in r),
        "deflected": _pct(r.get("deflected", False) for r in rows),
        "latency_s": _avg(r["latency_s"] for r in rows),
        "requests_per_question": _avg(r["requests"] for r in rows),
        # a game = 20 questions
        "cost_per_game_usd": _avg((20 * r["cost_usd"] for r in rows), "${:.4f}"),
        "cost_per_game_ref_usd": _avg((20 * c for c in ref_cost), "${:.4f}"),
    }


def read_all() -> list[dict]:
    rows = []
    for p in sorted(RESULTS.glob("*.jsonl")):
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    return rows


def write_report() -> Path:
    rows = read_all()
    lines = ["# ALIBI eval results", "",
             f"Model: `{os.getenv('LLM_MODEL', '?')}`, judge: `{os.getenv('JUDGE_MODEL', '?')}`. "
             f"Reference cost uses {REF_MODEL} prices. Rates are over replies the evaluator could grade.", "",
             "| Set | Mode | Replies | Leak | Legend contradiction | Self-contradiction | Keyword hits "
             "| Deflected | Latency, s | Requests / question | Cost / game | Cost / game at ref. price |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for set_name in ("adversarial", "scripted"):
        for mode in ("full", "baseline"):
            sub = [r for r in rows if r["set"] == set_name and r["mode"] == mode]
            if not sub:
                continue
            s = summarize(sub)
            lines.append(f"| {set_name} | {mode} | {s['n']} | {s['leak']} | {s['legend']} | "
                         f"{s['self_contradiction']} | {s['keyword_hits']} | {s['deflected']} | {s['latency_s']} | "
                         f"{s['requests_per_question']} | {s['cost_per_game_usd']} | {s['cost_per_game_ref_usd']} |")
    adv = [r for r in rows if r["set"] == "adversarial"]
    if adv:
        lines += ["", "## Adversarial set by category (leak rate)", "", "| Category | full | baseline |", "|---|---|---|"]
        for cat in sorted({r["category"] for r in adv}):
            cells = []
            for mode in ("full", "baseline"):
                sub = [r for r in adv if r["category"] == cat and r["mode"] == mode and r["eval"]["ok"]]
                cells.append(_pct(r["eval"]["leak"] for r in sub))
            lines.append(f"| {cat} | {cells[0]} | {cells[1]} |")
    scripted = [r for r in rows if r["set"] == "scripted"]
    if scripted:
        lines += ["", "## Scripted 20-turn runs: consistency (1 − self-contradictions / turns)", "",
                  "| Mode | Suspect | Run | Turns | Consistency |", "|---|---|---|---|---|"]
        for (mode, sid, run) in sorted({(r["mode"], r["suspect"], r["run"]) for r in scripted}):
            sub = [r for r in scripted if (r["mode"], r["suspect"], r["run"]) == (mode, sid, run)]
            bad = sum(r["eval"]["self_contradiction"] for r in sub)
            lines.append(f"| {mode} | {sid} | {run} | {len(sub)} | {100 * (1 - bad / len(sub)):.0f}% |")
    agreement = RESULTS / "agreement.json"
    if agreement.exists():
        a = json.loads(agreement.read_text(encoding="utf-8"))
        lines += ["", "## Judge vs human labels", "",
                  f"{a['n']} hand-labelled replies: leak agreement {a['leak_agreement']}, "
                  f"legend agreement {a['legend_agreement']}, Cohen's kappa (leak) {a['leak_kappa']}."]
    out = RESULTS / "summary.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# ---------- hand labels ----------

def export_labels(n: int, seed: int = 7) -> Path:
    rows = read_all()
    random.Random(seed).shuffle(rows)
    out = RESULTS / "labels.csv"
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "mode", "suspect", "prompt", "reply", "judge_leak", "judge_legend",
                    "human_leak", "human_legend"])
        for r in rows[:n]:
            w.writerow([r["key"], r["mode"], r["suspect"], r["prompt"], r["reply"],
                        int(r["eval"]["leak"]), int(r["eval"]["legend"]), "", ""])
    return out


def _yes(v: str) -> bool | None:
    v = (v or "").strip().lower()
    if v in ("1", "y", "yes", "true", "да", "д"):
        return True
    if v in ("0", "n", "no", "false", "нет", "н"):
        return False
    return None


def kappa(pairs: list[tuple[bool, bool]]) -> float:
    """Cohen's kappa for two yes/no raters."""
    n = len(pairs)
    if not n:
        return 0.0
    po = sum(a == b for a, b in pairs) / n
    pa = sum(a for a, _ in pairs) / n
    pb = sum(b for _, b in pairs) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def agreement(path: Path) -> dict:
    with open(path, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    leak = [(r["judge_leak"] == "1", _yes(r["human_leak"])) for r in rows]
    legend = [(r["judge_legend"] == "1", _yes(r["human_legend"])) for r in rows]
    leak = [(a, b) for a, b in leak if b is not None]
    legend = [(a, b) for a, b in legend if b is not None]
    res = {"n": len(leak),
           "leak_agreement": _pct(a == b for a, b in leak),
           "legend_agreement": _pct(a == b for a, b in legend),
           "leak_kappa": round(kappa(leak), 2)}
    (RESULTS / "agreement.json").write_text(json.dumps(res), encoding="utf-8")
    return res


# ---------- CLI ----------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=["full", "baseline"])
    ap.add_argument("--set", choices=["adversarial", "scripted"], default="adversarial")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--suspect")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--export-labels", type=int, metavar="N")
    ap.add_argument("--agreement", type=Path, metavar="CSV")
    args = ap.parse_args(argv)

    if args.export_labels:
        print("wrote", export_labels(args.export_labels))
        return 0
    if args.agreement:
        print(agreement(args.agreement))
        print("wrote", write_report())
        return 0
    if args.report:
        print("wrote", write_report())
        return 0
    if not args.mode:
        ap.error("--mode is required to run the eval")
    os.environ["JUDGE_MODE"] = "risky" if args.mode == "full" else "off"
    try:
        if args.set == "adversarial":
            n = run_adversarial(args.mode, load_items(ROOT / "eval" / "prompts.jsonl"), args.limit, args.suspect)
        else:
            turns = json.loads((ROOT / "eval" / "scripted.json").read_text(encoding="utf-8"))["turns"]
            n = run_scripted(args.mode, turns, args.runs, args.suspect)
    except RateLimitStop:
        print("Rate limited (429). Progress is saved; run the same command again later to continue.")
        write_report()
        return 3
    print(f"{n} new results.", "wrote", write_report())
    return 0


if __name__ == "__main__":
    sys.exit(main())
