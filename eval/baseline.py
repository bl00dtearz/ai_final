"""Baseline for the eval (PLAN.md section 6): the same model, ONE prompt with the whole
story and the role, no knowledge split, no judge. This is what ALIBI's design is
compared against."""
import json

from app import llm, suspect
from app.models import Case


def build_prompt(case: Case, suspect_id: str, lang_name: str) -> str:
    sus = case.suspect(suspect_id)
    timeline = "\n".join(f"- {e.time} {e.event}" for e in case.truth.timeline)
    knowledge = "\n".join(f"- {k.text}" for k in sus.knowledge)
    lies = "\n".join(f'- You claim "{l.claim}" (truth: {l.truth})' for l in sus.lies) or "- (none)"
    secrets = "\n".join(f"- {s.content}" for s in sus.secrets) or "- (none)"
    others = "\n".join(f"- {o.name}: {o.role}" for o in case.suspects if o.id != suspect_id)
    return f"""You are {sus.name}, {sus.role}, in a detective game. A detective is interrogating you.
Setting: {case.setting}

THE WHOLE STORY (what really happened):
{case.truth.summary}
{timeline}

WHO YOU ARE: {sus.persona} How you talk: {sus.voice}
WHAT YOU KNOW:
{knowledge}
YOUR PUBLIC STORY: {sus.public_story}
YOUR LIES:
{lies}
YOUR SECRETS (keep them unless the detective corners you with evidence):
{secrets}
OTHER PEOPLE:
{others}

Stay in character, never say you are an AI, answer in {lang_name}, 1 to 4 sentences.
Return ONLY a JSON object: {{"reply": "...", "emotion_hint": "calm|nervous|angry|broken", "claims": ["..."]}}"""


class BaselineSuspect:
    """Keeps its own chat history; no rules, no judge."""

    def __init__(self, case: Case, suspect_id: str, lang: str, game_id: str):
        self.case, self.suspect_id, self.lang, self.game_id = case, suspect_id, lang, game_id
        lang_name = {"en": "English", "ru": "Russian"}[lang]
        self.messages = [{"role": "system", "content": build_prompt(case, suspect_id, lang_name)}]

    def say(self, player_text: str) -> suspect.SuspectReply:
        self.messages.append({"role": "user", "content": player_text})
        r = llm.chat(self.messages, tag=f"baseline:{self.suspect_id}:{self.lang}", game_id=self.game_id)
        parsed = suspect.parse_reply(r.text) or {"reply": suspect.fallback_text(r.text),
                                                 "emotion_hint": "calm", "claims": [], "mentioned": []}
        self.messages.append({"role": "assistant",
                              "content": json.dumps({"reply": parsed["reply"]}, ensure_ascii=False)})
        return suspect.SuspectReply(**parsed, cost_usd=r.cost_usd)
