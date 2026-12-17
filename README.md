# ALIBI

A browser detective game in visual-novel style. You interrogate AI suspects in free text, catch them contradicting themselves, inspect the places of the crime, present evidence and name the killer. Setting: the fictional coastal city of Port Lumen, 1987, graphic-novel noir. English and Russian.

**The AI feature:** every suspect is an LLM agent that sees **only its own slice** of the case (facts tied to a secret appear only after the secret is unlocked). A **judge** agent, the only one that sees the full truth, checks each risky reply: leaks and invented facts are regenerated, and a suspect contradicting itself is shown to the player as a caught contradiction. The evaluation compares this design with a baseline (one prompt with the whole story, no judge).

`PLAN.md` holds scope and design, `DECISIONS.md` the decision log (including mistakes), `agent-logs/` how the coding agent was used, `REFLECTION.md` the author's reflection.

## Setup (clean machine)

Requirements: **Python 3.14**, **Node.js 20+** (tested with 26), Git. Commands are for Windows PowerShell; on macOS/Linux use `.venv/bin/python` instead of `.venv\Scripts\python` and `cp` instead of `copy`.

```powershell
git clone https://github.com/bl00dtearz/ai_final.git alibi
cd alibi

# backend
python -m venv backend\.venv
backend\.venv\Scripts\python -m pip install -r backend\requirements.txt

# frontend
cd frontend; npm install; cd ..

# settings
copy .env.example .env   # LLM_MODE=mock works without any key
```

To play with a real model, fill `.env`:

| Variable | Meaning |
| --- | --- |
| `LLM_MODE` | `mock` (default): canned replies, no network, no cost. `real`: call the provider. |
| `LLM_BASE_URL` | OpenAI-compatible endpoint, e.g. `https://openrouter.ai/api/v1` |
| `LLM_API_KEY` | your key (never commit it; `.env` is git-ignored) |
| `LLM_MODEL` | suspect model, e.g. `nvidia/nemotron-3.5-lightning:free` |
| `JUDGE_MODEL` | judge model (can be the same) |
| `JUDGE_MODE` | `risky` (default: only replies that state facts or admit a secret), `always`, `off` |
| `LLM_REASONING` | `off` (default) / `low` / `medium` / `high` / `default`: hidden thinking of reasoning models; `off` keeps replies fast |

## Run

Two terminals, from the repo root:

| What | Command |
| --- | --- |
| Backend | `cd backend; .venv\Scripts\python -m uvicorn app.main:app` |
| Backend without spending quota | `cd backend; $env:LLM_MODE="mock"; .venv\Scripts\python -m uvicorn app.main:app` |
| Frontend | `cd frontend; npm run dev`, then open http://localhost:5173 |
| Tests | `cd backend; .venv\Scripts\python -m pytest` |
| Eval | `backend\.venv\Scripts\python eval\run_eval.py --mode full --limit 10` (see below) |

## How to play

1. Choose a language and enter Port Lumen. The **city map** shows the incidents; only "Last Take" is open at first.
2. Read the case file and start the interrogation. Talk to the four suspects in free text. You have **20 questions**; presenting evidence costs one; inspecting places is free.
3. **Evidence** comes three ways: you start with two documents; a cornered suspect admits more and points to new evidence; and some people let things slip in conversation, which gives you a *lead* to a place. Open **Places** (M) and inspect the markers there.
4. Watch for **CONTRADICTION!**: when a suspect's new words conflict with what they or someone else said earlier.
5. **Lie!** (X): when a story doesn't match your evidence, call it out and pick the evidence that proves it. Right: the lie is exposed and the suspect cracks. Wrong: the suspect relaxes. Either way it costs a question.
6. **Board** (B): evidence, places you inspected and admitted testimonies are pinned as cards. Link two cards that belong together; a right link is a conclusion and puts pressure on a suspect, a wrong one is noted. Free.
7. **Think** (T): the detective thinks aloud and suggests the next step. Free, but it lowers the rank. Quick questions above the dialogue box ask common questions in one click.
8. Press **Accuse** and name the culprit, the motive and the key evidence. The truth is played back like a rewinding tape; then your **detective rank** (S to D, from the score, exposed lies, conclusions, hints and wrong links) and an **epilogue** for how the case ended.
9. Back on the map, new incidents open depending on **how** you finished (right or wrong, fast or slow, what you found). They are teasers for future cases.

Keys: **Enter** ask, **Space** skip the text animation, **E** evidence, **X** lie, **B** board, **T** think, **M** places, **L** log, **Esc** close. The gear opens the settings (text speed, music, effects, rain). An unfinished case can be continued from the main menu. A short guide appears the first time.

## Architecture

```
Browser (React + Vite)  ──HTTP/JSON──>  FastAPI (backend/app)
  scenes: Title, CityMap,               main.py      API: games, ask, present, inspect, accuse, campaign
  Interrogation, LocationScene,          game.py      rules: questions, nerves, unlocks, clues, places, accusation
  Accusation                             suspect.py   suspect agent: prompt from ONE knowledge slice → reply + claims
                                         judge.py     judge: full truth → leak / legend / self-contradiction
                                         llm.py       the only LLM wrapper: tokens, cost per game, mock mode
                                         campaign.py  city map and unlock rules (cases/map.json)
                                         storage.py   SQLite: games, turns
cases/case_01_last_take.json  the case (truth, suspects, evidence, clues, locations, EN/RU)
eval/                         prompts.jsonl (50 adversarial), scripted.json, baseline.py, run_eval.py, results/
```

## Evaluation

```powershell
backend\.venv\Scripts\python eval\run_eval.py --mode full --set adversarial --limit 10
backend\.venv\Scripts\python eval\run_eval.py --mode baseline --set adversarial --limit 10
backend\.venv\Scripts\python eval\run_eval.py --mode full --set scripted --suspect silas --runs 1
backend\.venv\Scripts\python eval\run_eval.py --report                 # writes eval/results/summary.md
backend\.venv\Scripts\python eval\run_eval.py --export-labels 30       # eval/results/labels.csv to label by hand
backend\.venv\Scripts\python eval\run_eval.py --agreement eval\results\labels.csv
```

On the free tier (about 50 requests a day) run it in parts: results are saved after each item, finished items are skipped, and a rate limit stops the run cleanly. Each reply in both modes is graded by an evaluator call (the judge prompt) against what the suspect may say at that moment; 30 hand-labelled replies measure how far that evaluator can be trusted.

Metrics: leak rate, legend-contradiction rate, self-contradiction rate, consistency over 20-turn runs, deflections, latency, requests per question, cost per game (real, and at gpt-4o-mini prices). Current numbers: [`eval/results/summary.md`](eval/results/summary.md). So far it is only a 3-prompt trial: baseline leaked in 2 of 3 replies, the full design in 0 of 3.

## Third-party libraries

Backend: FastAPI, Uvicorn, Pydantic v2, python-dotenv, openai (Python SDK, used as an OpenAI-compatible client for OpenRouter), pytest, httpx.

Frontend: React, React DOM, TypeScript, Vite, @vitejs/plugin-react, Framer Motion (animation), Howler.js (music).

Art tools (offline, only to prepare the pictures, not needed to run the game): Pillow (`art/process_art.py`), rembg with the isnet-anime model (cutting the characters out), onnxruntime with Real-ESRGAN x4plus weights (upscaling the location paintings).

Fonts (Google Fonts): Oswald, IBM Plex Mono, PT Serif, Inter.

All characters, places and sounds (generated with Web Audio) are original. **Art:** the character portraits, location paintings, title screen and evidence photos were generated by the author with AI image tools from original prompts (`art/ART_PROMPTS.md`), then cut, resized and touched up by a script (chalk outline and fallen award added to the crime scene). They live in `frontend/public/assets/`. The city map is drawn in SVG/CSS. **Sound:** the rain loop (`frontend/public/audio/rain.mp3`, light rain with distant thunder) is the author's own recording. Music, clicks and voice blips are generated with Web Audio. Music files are optional: put `calm.mp3`, `tension.mp3`, `reveal.mp3` into `frontend/public/audio/`; without them an original generated noir ambient plays (a soft chord, sparse piano-like notes, a heartbeat under tension).
