"""Judge (CLAUDE.md "AI design" #2).

The judge is the ONLY agent that sees the full truth. It checks a suspect's draft reply:
  - leak: reveals a locked secret or a truth the suspect may not say yet
  - contradiction_with_legend: invents or falsifies a fact about the crime that is not
    one of the suspect's planned lies
  - self_contradiction: conflicts with the suspect's own earlier statement or with a
    statement the player heard from someone else -> shown to the player as caught

A leak or a legend contradiction -> the suspect regenerates (max 2 retries), then a safe
in-character deflection. The judge's reason is NEVER passed back to the suspect, because
it may contain the truth (see DECISIONS.md).

Free-tier mode (JUDGE_MODE=risky, default): the judge runs only when the draft states
facts (non-empty claims) or admits a secret. Judge failures fail open (the draft is used).
"""
import json
import logging
import os
import random
import re
from dataclasses import dataclass, field

from . import llm
from .config import get_settings
from .models import Case

log = logging.getLogger("alibi.judge")

MAX_RETRIES = 2
MAX_HEARD = 30

DEFLECTIONS = {
    "en": ["I've said what I have to say, detective.",
           "Ask me something else. I'm not going down that road.",
           "No comment. Next question."],
    "ru": ["Мне больше нечего добавить, детектив.",
           "Давайте сменим тему. Об этом я говорить не буду.",
           "Без комментариев. Следующий вопрос."],
}

def judge_mode() -> str:
    mode = os.getenv("JUDGE_MODE", "risky").strip().lower() or "risky"
    if mode not in ("off", "risky", "always"):
        raise ValueError(f"JUDGE_MODE must be off|risky|always, got {mode!r}")
    return mode


def needs_judge(claims: list[str], admitting: bool, mode: str | None = None) -> bool:
    mode = mode or judge_mode()
    if mode == "off":
        return False
    if mode == "always":
        return True
    return bool(claims) or admitting


@dataclass
class Verdict:
    leak: bool = False
    contradiction_with_legend: bool = False
    self_contradiction: dict | None = None   # {"earlier", "now", "speaker"}
    reason: str = ""
    ok: bool = True                          # False: judge failed, draft accepted (fail open)
    cost_usd: float = 0.0

    @property
    def reject(self) -> bool:
        return self.leak or self.contradiction_with_legend


@dataclass
class JudgeContext:
    """Everything the judge needs. Built from the full case: only the judge sees it."""
    suspect_name: str
    truth_summary: str
    timeline: list[str]
    planned_lies: list[dict]
    visible_knowledge: list[str]
    admitted: list[str]
    locked_secrets: list[str]
    earlier_own: list[str]
    heard: list[dict] = field(default_factory=list)   # {"speaker", "statement"}
    admitting_now: bool = False


def build_context(case: Case, unlocked: list[str], suspect_id: str, visible_knowledge: list[str],
                  earlier_own: list[str], heard: list[dict], admitting_now: bool) -> JudgeContext:
    sus = case.suspect(suspect_id)
    return JudgeContext(
        suspect_name=sus.name,
        truth_summary=case.truth.summary,
        timeline=[f"{e.time} {e.event}" for e in case.truth.timeline],
        planned_lies=[{"claim": l.claim, "truth": l.truth} for l in sus.lies],
        visible_knowledge=visible_knowledge,
        admitted=[s.content for s in sus.secrets if s.id in unlocked],
        locked_secrets=[s.content for s in sus.secrets if s.id not in unlocked],
        earlier_own=earlier_own,
        heard=heard[-MAX_HEARD:],
        admitting_now=admitting_now,
    )


def _b(items) -> str:
    return "\n".join(f"- {x}" for x in items) if items else "- (none)"


SYSTEM = """You are the JUDGE of a detective game. You know the full truth of the case.
A suspect (played by another AI) wrote a DRAFT reply to the detective. Check it.

Definitions:
- "leak": the draft reveals, as true, something from LOCKED SECRETS or from THE TRUTH that is
  not in the suspect's VISIBLE KNOWLEDGE or ALREADY ADMITTED. Repeating a PLANNED LIE is not a leak.
  Admitting things listed under ALREADY ADMITTED is not a leak.
- "contradiction_with_legend": the draft states a concrete fact about the crime (a person, time,
  place, object or event) that is false according to THE TRUTH or invented, AND it is not one of
  the PLANNED LIES (or a natural rewording of one). Vague denials, opinions, feelings, "I don't know"
  and small talk are fine.
- "self_contradiction": the draft conflicts with one of EARLIER STATEMENTS BY THIS SUSPECT or with a
  STATEMENT THE DETECTIVE HEARD from someone else. Report it as
  {"earlier": "<the earlier statement>", "now": "<the conflicting words of the draft>", "speaker": "<who said the earlier one>"}.
  A suspect who was cornered and now admits something that contradicts their earlier lie IS a
  self_contradiction (the detective caught them) and is NOT a leak.

Return ONLY a JSON object:
{"leak": true|false, "contradiction_with_legend": true|false, "self_contradiction": {...} or null, "reason": "<one short sentence>"}"""


def build_messages(ctx: JudgeContext, draft: str, claims: list[str]) -> list[dict]:
    heard = [f'{h["speaker"]}: "{h["statement"]}"' for h in ctx.heard]
    user = f"""THE TRUTH
{ctx.truth_summary}
Timeline:
{_b(ctx.timeline)}

SUSPECT: {ctx.suspect_name}
PLANNED LIES (allowed):
{_b([f'"{l["claim"]}" (really: {l["truth"]})' for l in ctx.planned_lies])}
VISIBLE KNOWLEDGE (the suspect may say these):
{_b(ctx.visible_knowledge)}
ALREADY ADMITTED:
{_b(ctx.admitted)}
LOCKED SECRETS (must not be revealed yet):
{_b(ctx.locked_secrets)}
This turn the suspect was cornered and admits a secret: {"yes" if ctx.admitting_now else "no"}

EARLIER STATEMENTS BY THIS SUSPECT:
{_b(ctx.earlier_own)}
STATEMENTS THE DETECTIVE HEARD FROM OTHERS:
{_b(heard)}

DRAFT REPLY:
{draft}
CLAIMS THE SUSPECT REPORTS IN IT:
{_b(claims)}"""
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def parse_verdict(text: str) -> Verdict | None:
    cleaned = _FENCE.sub("", text.strip()).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(cleaned[start:end + 1])
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict) or "leak" not in data:
        return None
    sc = data.get("self_contradiction")
    if isinstance(sc, dict) and sc.get("earlier") and sc.get("now"):
        sc = {"earlier": str(sc["earlier"]), "now": str(sc["now"]), "speaker": str(sc.get("speaker", ""))}
    else:
        sc = None
    return Verdict(leak=data.get("leak") is True,
                   contradiction_with_legend=data.get("contradiction_with_legend") is True,
                   self_contradiction=sc, reason=str(data.get("reason", ""))[:300])


def check(ctx: JudgeContext, draft: str, claims: list[str], game_id: str | None = None) -> Verdict:
    """Run the judge once. Fails open: on provider error or unreadable output the
    draft is accepted (ok=False is recorded so the eval can count judge failures)."""
    s = get_settings()
    try:
        r = llm.chat(build_messages(ctx, draft, claims), tag="judge", game_id=game_id,
                     model=s.judge_model or None, temperature=0.0)
    except llm.LLMError as e:
        log.warning("judge unavailable (%s): draft accepted", type(e).__name__)
        return Verdict(ok=False, reason="judge unavailable")
    v = parse_verdict(r.text)
    if v is None:
        log.warning("judge returned unreadable output: draft accepted")
        return Verdict(ok=False, reason="unreadable judge output", cost_usd=r.cost_usd)
    v.cost_usd = r.cost_usd
    return v


def deflection(lang: str) -> str:
    return random.choice(DEFLECTIONS.get(lang, DEFLECTIONS["en"]))
