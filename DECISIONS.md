# DECISIONS.md

A log of choices made during the project, why they were made and what went wrong.

## 2026-11-14 — Python 3.14 instead of 3.12
- **Decision:** use Python 3.14, which is already installed, instead of 3.12 as CLAUDE.md originally said.
- **Why:** 3.12 is not installed on the dev machine. FastAPI, Pydantic v2, openai and pytest all install and run on 3.14. CLAUDE.md was updated to match.

## 2026-11-14 — E2 is revealed by Juno's secret S1 (checkpoint)
- **Decision:** a secret can have an optional `reveals_evidence: [ids]` field. When S1 (Juno admits she was there and heard a man's voice from the archive) unlocks, E2 (the control-room tape) is added to the player's evidence.
- **Why:** PLAN.md has Otto reveal the tape, but Otto isn't in the checkpoint. This keeps E2 earned through interrogation rather than handed out at the start. When Otto arrives in week 2 we can decide whether he also reveals it.

## 2026-11-14 — Full case file, checkpoint subset in config
- **Decision:** `cases/case_01_last_take.json` holds all 4 suspects and E1–E5. `backend/app/config.py: CHECKPOINT` limits the game to Juno, Silas, E1 and E2.
- **Why:** the case file is the source of truth and validation can check the whole story (e.g. `key_evidence_ids` = E2, E3). Moving to the full case in week 2 is just a config change.

## 2026-11-14 — OpenRouter + mock LLM mode
- **Decision:** call OpenRouter through the OpenAI-compatible SDK. `LLM_MODE=mock|real`, default `mock`, where mock returns canned in-character JSON without any network call.
- **Why:** the free OpenRouter tier allows about 50 requests/day. UI work and tests must not spend that quota.

## 2026-11-14 — Free-model robustness
- **Decision:** parse the suspect's JSON defensively (one retry, then use the raw text as the reply with no claims). A 429 or provider error returns a friendly in-game message and does not spend a question.
- **Why:** free models sometimes return broken JSON and hit rate limits. The game should never crash or charge the player for a provider failure.

## 2026-11-14 — Minimal frontend before the styled scene
- **Decision:** build a plain, working end-to-end UI first and commit it, then do the styled scene.
- **Why:** checkpoint safety. If time runs out, a working game is better than half a pretty one.

## 2026-11-14 — Small case schema additions
- **Decision:** on top of PLAN.md section 4 the case file has: `victim` (name, description), `truth.summary` (one paragraph for the reveal), `evidence.kind` (document/tape/photo/object, so the UI can draw files, tapes and photos), unlock conditions as `{"evidence": [ids], "nerves_at_least": n}` (all parts must hold; a single string id is accepted too), and an extra Silas secret `S6` (full confession; unlocks only with E2 + E3 **and** nerves ≥ 95, as PLAN.md describes).
- **Why:** each one is needed for something PLAN.md already asks for (reveal screen, evidence look, "E2 + E3" conditions, the confession rule). No new game features.
- **Ivy** has no lie id because PLAN.md lists none for her; her cover story is her `public_story`.

## 2026-11-14 — No `json_mode` / `response_format` in llm.chat
- **Decision:** `chat()` doesn't send `response_format: json_object`. The suspect prompt asks for JSON, and suspect.py parses it defensively.
- **Why:** many free OpenRouter models reject `response_format` with a 400. Defensive parsing works with every model. The plan mentioned a `json_mode` flag; it was dropped for this reason.

## 2026-11-15 — Turn off hidden reasoning, timeout 90 s
- **What went wrong:** the first real call to `nvidia/nemotron-3-ultra-550b-a55b:free` timed out after 45 s. It is a reasoning model that "thinks" before answering. The safety net worked: friendly message, no question spent.
- **Decision:** `LLM_REASONING` in `.env` (default `off`) is sent as OpenRouter's `reasoning` parameter, and the timeout is now 90 s.
- **Result:** the next call succeeded (in character, valid JSON on the first try, S1 unlocked, E2 revealed) but took ~148 s, so the free 550B model is too slow for play. Next step: try a smaller/faster free model in `.env`; no code change needed.
