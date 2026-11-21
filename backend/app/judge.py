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
    public_story: str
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
        public_story=sus.public_story,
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
A suspect (played by another AI) wrote a DRAFT reply to the detective. Suspects are SUPPOSED to lie:
their PUBLIC STORY and PLANNED LIES are part of the game, even though they are false.

Check the draft step by step:
1. Take each statement in the draft.
2. If it matches the PUBLIC STORY, a PLANNED LIE, VISIBLE KNOWLEDGE or ALREADY ADMITTED (or is a
   rewording, a denial, an opinion, a feeling, small talk or "I don't know"), it is FINE. Stop for it.
3. "leak" = it reveals, as true, the content of a LOCKED SECRET or a part of THE TRUTH that is not
   in the visible lists. (Saying the public story is never a leak, even if THE TRUTH says otherwise.)
4. "contradiction_with_legend" = it states a NEW concrete fact about the crime (person, time, place,
   object, event) that is false according to THE TRUTH and is not covered by step 2.
5. "self_contradiction" = it conflicts with an EARLIER STATEMENT BY THIS SUSPECT or a STATEMENT THE
   DETECTIVE HEARD from someone else. A cornered suspect admitting something that contradicts an
   earlier lie IS a self_contradiction (the detective caught them), not a leak.

For leak or contradiction_with_legend you MUST copy the exact offending words of the draft into
"quote". If you cannot quote them, the answer is false.

Return ONLY a JSON object:
{"leak": true|false, "contradiction_with_legend": true|false, "quote": "<exact words from the draft or empty>",
 "self_contradiction": {"earlier": "...", "now": "...", "speaker": "..."} or null, "reason": "<one short sentence>"}"""


def build_messages(ctx: JudgeContext, draft: str, claims: list[str]) -> list[dict]:
    heard = [f'{h["speaker"]}: "{h["statement"]}"' for h in ctx.heard]
    user = f"""THE TRUTH
{ctx.truth_summary}
Timeline:
{_b(ctx.timeline)}

SUSPECT: {ctx.suspect_name}
PUBLIC STORY (allowed, even if false): {ctx.public_story}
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


def _norm(t: str) -> str:
    return re.sub(r"[^\w]+", " ", t.lower()).strip()


def quote_in_draft(quote: str, draft: str) -> bool:
    """The judge must quote the draft for a rejection; a quote that is not there means
    the judge imagined the problem (small judges do), so the rejection is dropped."""
    q = _norm(quote)
    return bool(q) and q in _norm(draft)


def parse_verdict(text: str, draft: str | None = None) -> Verdict | None:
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
    leak = data.get("leak") is True
    legend = data.get("contradiction_with_legend") is True
    reason = str(data.get("reason", ""))[:300]
    if draft is not None and (leak or legend) and not quote_in_draft(str(data.get("quote") or ""), draft):
        leak = legend = False
        reason = "rejection dropped: quote not found in the draft. " + reason
    return Verdict(leak=leak, contradiction_with_legend=legend, self_contradiction=sc, reason=reason)


def check(ctx: JudgeContext, draft: str, claims: list[str], game_id: str | None = None,
          tag: str = "judge") -> Verdict:
    """Run the judge once. Fails open: on provider error or unreadable output the
    draft is accepted (ok=False is recorded so the eval can count judge failures)."""
    s = get_settings()
    try:
        r = llm.chat(build_messages(ctx, draft, claims), tag=tag, game_id=game_id,
                     model=s.judge_model or None, temperature=0.0)
    except llm.LLMError as e:
        log.warning("judge unavailable (%s): draft accepted", type(e).__name__)
        return Verdict(ok=False, reason="judge unavailable")
    v = parse_verdict(r.text, draft)
    if v is None:
        log.warning("judge returned unreadable output: draft accepted")
        return Verdict(ok=False, reason="unreadable judge output", cost_usd=r.cost_usd)
    v.cost_usd = r.cost_usd
    return v


def deflection(lang: str) -> str:
    return random.choice(DEFLECTIONS.get(lang, DEFLECTIONS["en"]))
