# CLAUDE.md — instructions for the coding agent

You are building **ALIBI**, a browser detective game in visual-novel style. The player interrogates AI suspects in free text, catches contradictions, presents evidence and names the killer. This is a graded university project: correctness, tests, evaluation and a clean repository matter as much as the game itself.

Read `PLAN.md` before any task. It holds the scope, milestones, architecture, the case file schema and the story of Case 1.

## How we work

- **Plan before code.** For every task: restate the goal, list the files you will touch, then implement. If a task is large, split it and do one part at a time.
- **Small steps, working state.** After each step the app must still start and the tests must pass. Commit after each working step with a clear message.
- **Explain what you did.** After each task, write a short plain-language summary: what changed, why, and anything I should understand to defend this code. I must be able to explain every line at the defense.
- **Record decisions.** When we choose between options, or when you made a mistake and fixed it, add an entry to `DECISIONS.md` (date, decision, why, what went wrong if anything).
- **Ask, don't guess,** when a requirement in this file or `PLAN.md` is unclear or conflicts with something.
- **Never invent features** that are not in `PLAN.md` without asking.

## Hard rules

- **No secrets in the repository.** API keys live only in `.env` (loaded with python-dotenv). `.env` is in `.gitignore`. Provide `.env.example` with empty values. Never print keys in logs.
- **Suspects never see the full truth.** Each suspect agent receives only its own knowledge slice from the case file. The full truth is used only by the judge and the accusation check. This separation is the core of the AI feature; never break it for convenience.
- **Every LLM call goes through one module** (`backend/app/llm.py`) so we can switch provider/model, count tokens and compute cost per game.
- **Tests for every backend module** (pytest). LLM calls are mocked in unit tests; real calls only in `eval/`.
- **Name every third-party library** in `README.md`.
- **All characters are fictional.** No real people, brands or existing game characters. No copying art or text from existing games.

## Stack

- Backend: Python 3.14 (see DECISIONS.md), FastAPI, Pydantic v2, python-dotenv, SQLite (sessions), pytest.
- LLM: provider-agnostic wrapper. Default: an OpenAI-compatible API (works with OpenRouter) configured by `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, `JUDGE_MODEL` in `.env`. Use prompt caching where the provider supports it.
- Frontend: React + TypeScript + Vite, Framer Motion (animation), Howler.js (audio). Plain CSS modules or vanilla-extract; **no component library that gives a generic look** (no shadcn, MUI, Bootstrap, default Tailwind UI kits).
- One command each to run backend, frontend, tests and eval; document them in `README.md`.

## Project structure

```
backend/app/        main.py (API), game.py (state, rules), suspect.py (suspect agent),
                    judge.py (judge loop), llm.py (LLM wrapper + cost), case_loader.py, models.py
backend/tests/
frontend/src/       scenes/, components/, audio/, styles/, api.ts
frontend/public/assets/characters/<id>/<emotion>.png   (optional real art)
cases/              case_01_last_take.json
eval/               prompts.jsonl (adversarial set), run_eval.py, results/
agent-logs/  PLAN.md  CLAUDE.md  DECISIONS.md  REFLECTION.md  README.md
```

## Game rules (must be enforced in backend, not just UI)

- 20 questions per game. Presenting evidence costs 1 question. The counter is server-side.
- Nerves: each suspect has a nerves value 0–100. It rises on pressure, caught lies and relevant evidence; it drives the sprite emotion (calm < 30 ≤ nervous < 60 ≤ angry < 85 ≤ broken).
- Secrets unlock only when their `unlock_condition` in the case file is met (e.g. specific evidence shown, or nerves ≥ threshold).
- Contradiction alert: when a reply conflicts with an earlier statement of the same suspect or with a witness statement the player has heard, the API returns a `contradiction` object (which two statements) and the UI plays the contradiction effect.
- Accusation: player picks culprit + motive + key evidence. Server compares to the truth and returns a verdict, a score and the full reveal.
- Suspects answer in the language chosen on the title screen (English or Russian; see DECISIONS.md). UI text is in both languages.

## AI design (keep exactly this structure)

1. **Suspect agent** (`suspect.py`): builds the prompt from the suspect's persona, voice, knowledge slice, current lies, unlocked secrets, nerves and dialogue memory (last N turns + a running summary). Returns a reply plus a structured self-report: `{emotion_hint, claims: [...]}` where `claims` are short factual statements made in the reply.
2. **Judge** (`judge.py`): gets the draft reply, the claims, the suspect's knowledge slice, the full truth and the suspect's earlier claims. Returns JSON `{leak: bool, contradiction_with_legend: bool, self_contradiction: {...}|null, reason}`. A leak or a legend contradiction → regenerate the reply (max 2 retries, then a safe in-character deflection). A self-contradiction that is part of the suspect's lie is allowed and surfaced to the player as a caught contradiction.
3. **Cost tracking**: `llm.py` logs input/output tokens per call and cost per game (prices in a config dict). The eval reports cost per game.

## Visual direction — make it look like a real game, not a web app

This is the part that must feel special. **No card grids, no dashboard layout, no generic SaaS look.**

**Setting and mood:** graphic-novel noir (changed from neon-noir on 21 Nov, see DECISIONS.md), the fictional coastal city of Port Lumen, 1987. Rain, a single warm lamp, cigarette smoke, cassette tapes, deep shadows. Hand-inked painted art.

**Palette:** warm black background (#0E0C0B), dried-blood red (#C23B3B) for danger and contradiction, paper cream (#E8D9B8) for the player and UI accents, brass (#D9A03F) for evidence. No neon glow: text sits on soft shadows. Keep it to these plus neutrals.

**Typography:** a condensed display face for names and big moments (e.g. "Bebas Neue" or "Oswald"), a typewriter/mono face for case files and evidence ("IBM Plex Mono" or "Special Elite"), a clean sans for dialogue ("Inter"). Load from Google Fonts.

**Interrogation scene (main screen):**
- Full-screen scene. Background: the location (studio control room) with a subtle animated rain/scanline overlay.
- The current suspect is shown large (bust or half-body) in the center-left, with idle breathing animation. The sprite swaps between 4 emotions with a quick transition.
- Dialogue box at the bottom, visual-novel style: name plate in the display font, text appears letter by letter (typewriter), with a short per-character "voice blip" sound (different pitch per suspect, generated with Web Audio until real sounds exist). Click or Space skips the animation.
- Player input field integrated into the dialogue box, not a separate chat panel.
- Suspect switcher: small portraits along the top edge, each with a thin nerves bar.
- Evidence: an "Evidence" button opens a drawer styled like a case-file folder; items look like photos, tapes and documents (amber accents). Dragging or clicking an item presents it.
- Questions left: shown as a row of 20 cassette-tick marks or a tape counter, not a plain number.

**Big moments (the "juice"):**
- **Contradiction caught:** screen shake (200 ms), magenta flash, a full-width slanted banner "CONTRADICTION!" slams in, then the two conflicting lines appear side by side. Sound hit.
- **Suspect breaks:** zoom on the sprite, glitch effect, emotion → broken.
- **Accusation:** dramatic dark screen, the player selects culprit / motive / evidence from the case-file folder, a pause, then the reveal with the true timeline animated as a tape rewinding.
- High nerves: sprite shakes slightly, sweat/glitch overlay.

**Character art:** painted portraits in `/assets/characters/<id>/<emotion>.webp`. **Fallback:** if a file is missing, render a stylized SVG character: a silhouette bust with a distinct color, hair shape and accessory per suspect, and simple expression changes (eyebrows, mouth, eye glints) for the 4 emotions. It must look intentional, not like a grey box.

**Quality bar:** smooth 60 fps animations, no layout jumps, works at 1280×720 and up, keyboard playable (Enter to send, Space to skip, E for evidence), respects `prefers-reduced-motion` (replace shake/flash with a fade).

**Audio:** Howler.js with three music slots (`calm`, `tension`, `reveal`) that crossfade by the current suspect's nerves; files go in `frontend/public/audio/` and are optional. A mute toggle is always visible.

## Definition of done for any task

- The app starts with the documented commands.
- `pytest` passes; new code has tests.
- No secrets in the diff.
- `DECISIONS.md` updated if a decision was made.
- A short summary of the change for me.
