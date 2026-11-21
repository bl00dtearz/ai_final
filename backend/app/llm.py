"""The ONLY place that talks to an LLM (CLAUDE.md hard rule).

- `chat()` sends messages to an OpenAI-compatible API (OpenRouter by default),
  or, when LLM_MODE=mock, returns canned in-character JSON with no network call.
- Every call's input/output tokens and cost are logged and added up per game.
- The API key is never logged.
"""
import json
import logging
from collections import defaultdict
from dataclasses import dataclass, field

import openai

from .config import get_settings

log = logging.getLogger("alibi.llm")

# USD per 1M tokens: (input, output). Free OpenRouter models (":free") cost 0.
# Unknown models are logged with cost 0 and a warning, so add them here.
PRICES: dict[str, tuple[float, float]] = {
    "openai/gpt-4o-mini": (0.15, 0.60),
    "google/gemini-2.0-flash-001": (0.10, 0.40),
    "meta-llama/llama-3.3-70b-instruct": (0.13, 0.40),
    "mock": (0.0, 0.0),
}


class LLMError(Exception):
    """The provider failed (network, server error, bad response)."""


class LLMRateLimited(LLMError):
    """The provider returned 429 (free tier quota or rate limit)."""


@dataclass
class LLMResult:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


@dataclass
class GameCost:
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    by_tag: dict[str, int] = field(default_factory=lambda: defaultdict(int))


# game_id -> totals. In memory; game.py also stores totals in SQLite.
_costs: dict[str, GameCost] = defaultdict(GameCost)
_client: openai.OpenAI | None = None


def price_for(model: str, input_tokens: int, output_tokens: int) -> float:
    if model.endswith(":free"):
        return 0.0
    if model not in PRICES:
        log.warning("no price for model %s; cost counted as 0", model)
        return 0.0
    p_in, p_out = PRICES[model]
    return (input_tokens * p_in + output_tokens * p_out) / 1_000_000


def reasoning_body(setting: str) -> dict:
    """OpenRouter's `reasoning` parameter. Suspect replies don't need long hidden
    thinking, and on free reasoning models it makes calls slow (timeouts)."""
    if setting == "off":
        return {"reasoning": {"enabled": False}}
    if setting == "default":
        return {}
    return {"reasoning": {"effort": setting, "exclude": True}}


def get_game_cost(game_id: str) -> GameCost:
    return _costs[game_id]


def _get_client() -> openai.OpenAI:
    global _client
    if _client is None:
        s = get_settings()
        if not s.llm_api_key or not s.llm_base_url:
            raise LLMError("LLM_MODE=real but LLM_BASE_URL / LLM_API_KEY are not set in .env")
        # max_retries=0: we decide about retries ourselves (suspect.py).
        _client = openai.OpenAI(base_url=s.llm_base_url, api_key=s.llm_api_key,
                                timeout=90, max_retries=0)
    return _client


def chat(messages: list[dict], *, tag: str = "", game_id: str | None = None,
         model: str | None = None, temperature: float = 0.7) -> LLMResult:
    """Send a chat request. `tag` says who is calling (e.g. "suspect:juno");
    it is used for logs and to pick canned replies in mock mode."""
    s = get_settings()
    if s.llm_mode == "mock":
        result = _mock_judge(messages) if tag in ("judge", "eval_judge") else _mock_reply(tag)
    else:
        model = model or s.llm_model
        try:
            resp = _get_client().chat.completions.create(
                model=model, messages=messages, temperature=temperature,
                extra_body=reasoning_body(s.llm_reasoning))
        except openai.RateLimitError as e:
            log.warning("rate limited (429) tag=%s", tag)
            raise LLMRateLimited("rate limited") from e
        except openai.OpenAIError as e:
            log.warning("provider error tag=%s: %s", tag, type(e).__name__)
            raise LLMError(type(e).__name__) from e
        if not resp.choices or resp.choices[0].message.content is None:
            raise LLMError("empty response")
        usage = resp.usage
        in_tok = usage.prompt_tokens if usage else 0
        out_tok = usage.completion_tokens if usage else 0
        result = LLMResult(text=resp.choices[0].message.content, model=model,
                           input_tokens=in_tok, output_tokens=out_tok,
                           cost_usd=price_for(model, in_tok, out_tok))

    log.info("llm call tag=%s model=%s in=%d out=%d cost=$%.6f",
             tag, result.model, result.input_tokens, result.output_tokens, result.cost_usd)
    if game_id:
        c = _costs[game_id]
        c.calls += 1
        c.input_tokens += result.input_tokens
        c.output_tokens += result.output_tokens
        c.cost_usd += result.cost_usd
        c.by_tag[tag] += 1
    return result


# ---------- mock mode ----------

_MOCK_LINES: dict[str, list[tuple]] = {
    "juno": [
        ("I was home all night, detective. Alone, with a bad record and a worse mood.", "calm",
         ["I was home all night."]),
        ("You think I'd waste my evening on Victor? Please. I have better ways to ruin my night.", "nervous",
         ["I did not see Victor tonight."]),
        ("Fine. You want a confession? I hated him. Half this city did. That's not a crime.", "angry",
         ["I hated Victor Vale."]),
    ],
    "silas": [
        ("I left at 22:30. I said goodbye at the front desk. Otto saw me.", "calm",
         ["I left at 22:30."]),
        ("The session ran long, but the tape deck was aligned by ten. Nothing else to do there.", "calm",
         ["The session ended around 22:00."]),
        ("I... the bias on the old Studer drifts when it's humid. Sorry. What was the question?", "nervous",
         []),
    ],
    "ivy": [
        ("Bottom line? I was posting contracts at 22:15. Let's circle back to who actually had a motive.",
         "calm", ["I left at 22:15 to post contracts."]),
        ("Victor had secrets, darling. He kept an old cassette locked in his desk drawer like a holy relic. "
         "Start there, not with me.", "nervous", ["Vale kept a cassette locked in his desk."], ["C2"]),
    ],
    "otto": [
        ("Watched those monitors all night, chief. Nobody came in after Miss Hart left, swear on my badge.",
         "calm", ["I watched the monitors all night."]),
        ("Funny thing, chief: when I found him, that big tape machine was still turning. Recording away "
         "like nothing happened.", "nervous", ["The tape machine was still recording."], ["C1"]),
    ],
}
_mock_counter: dict[str, int] = defaultdict(int)


_MOCK_LINES_RU: dict[str, list[tuple]] = {
    "juno": [
        ("Я всю ночь была дома, детектив. Одна, с плохой пластинкой и ещё худшим настроением.", "calm",
         ["I was home all night."]),
        ("Думаете, я бы тратила вечер на Виктора? Умоляю. У меня есть способы испортить себе ночь получше.",
         "nervous", ["I did not see Victor tonight."]),
        ("Ладно, хотите признание? Я его ненавидела. Полгорода его ненавидело. Это не преступление.", "angry",
         ["I hated Victor Vale."]),
    ],
    "silas": [
        ("Я ушёл в 22:30. Попрощался на проходной. Отто меня видел.", "calm", ["I left at 22:30."]),
        ("Сессия затянулась, но к десяти магнитофон был настроен. Больше там делать было нечего.", "calm",
         ["The session ended around 22:00."]),
        ("Я... подмагничивание на старом аппарате плывёт, когда влажно. Простите. Какой был вопрос?",
         "nervous", []),
    ],
    "ivy": [
        ("Если коротко: в 22:15 я поехала отправлять контракты. Давайте вернёмся к тем, у кого был мотив.",
         "calm", ["I left at 22:15 to post contracts."]),
        ("У Виктора были секреты, дорогой мой. Старую кассету он держал под замком в ящике стола, как святыню. "
         "Начните оттуда, а не с меня.", "nervous", ["Vale kept a cassette locked in his desk."], ["C2"]),
    ],
    "otto": [
        ("Всю ночь глядел в мониторы, шеф. После мисс Харт никто не входил, вот вам крест.",
         "calm", ["I watched the monitors all night."]),
        ("Странное дело, шеф: когда я его нашёл, большой магнитофон всё ещё крутился. Писал себе, будто "
         "ничего не случилось.", "nervous", ["The tape machine was still recording."], ["C1"]),
    ],
}


def _mock_reply(tag: str) -> LLMResult:
    # tag looks like "suspect:<id>" or "suspect:<id>:<lang>"
    parts = tag.split(":")
    suspect_id = parts[1] if len(parts) > 1 else ""
    lang = parts[2] if len(parts) > 2 else "en"
    table = _MOCK_LINES_RU if lang == "ru" else _MOCK_LINES
    lines = table.get(suspect_id) or _MOCK_LINES.get(suspect_id) or [("...", "calm", [])]
    i = _mock_counter[tag] % len(lines)
    _mock_counter[tag] += 1
    reply, emotion, claims, *rest = lines[i]
    mentioned = rest[0] if rest else []
    text = json.dumps({"reply": reply, "emotion_hint": emotion, "claims": claims, "mentioned": mentioned},
                      ensure_ascii=False)
    return LLMResult(text=text, model="mock", input_tokens=0, output_tokens=0, cost_usd=0.0)


def _mock_judge(messages: list[dict]) -> LLMResult:
    """Mock judge: passes every draft, except that on an admission turn it reports a
    caught self-contradiction (first earlier statement vs the new admission), so the
    contradiction effect can be seen in mock mode. No network."""
    user = messages[-1]["content"] if messages else ""
    verdict = {"leak": False, "contradiction_with_legend": False, "self_contradiction": None,
               "reason": "mock"}
    if "admits a secret: yes" in user:
        earlier = user.split("EARLIER STATEMENTS BY THIS SUSPECT:\n", 1)[-1].split("\n", 1)[0]
        draft = user.split("DRAFT REPLY:\n", 1)[-1].split("\n", 1)[0]
        if earlier.startswith("- ") and earlier != "- (none)":
            verdict["self_contradiction"] = {"earlier": earlier[2:], "now": draft[:200], "speaker": ""}
    return LLMResult(text=json.dumps(verdict, ensure_ascii=False), model="mock",
                     input_tokens=0, output_tokens=0, cost_usd=0.0)
