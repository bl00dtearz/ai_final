# ALIBI

A browser detective game in visual-novel style. You interrogate AI suspects in free text, catch contradictions, present evidence and name the killer. Setting: Port Lumen, 1987, neon-noir.

See `PLAN.md` for scope and design, and `DECISIONS.md` for the decision log.

## Setup

Requirements: Python 3.14, Node.js LTS.

```powershell
# backend
python -m venv backend/.venv
backend\.venv\Scripts\python -m pip install -r backend/requirements.txt
copy .env.example .env      # then fill in the values; LLM_MODE=mock needs no key
```

## Run

Open two terminals in the repo root.

| What | Command |
| --- | --- |
| Backend | `cd backend; .venv\Scripts\python -m uvicorn app.main:app --reload` |
| Backend without spending LLM quota | `cd backend; $env:LLM_MODE="mock"; .venv\Scripts\python -m uvicorn app.main:app --reload` |
| Frontend | `cd frontend; npm install; npm run dev`, then open http://localhost:5173 |
| Tests | `cd backend; .venv\Scripts\python -m pytest` |
| Eval | *(week 4)* |

`.env` settings:

| Variable | Meaning |
| --- | --- |
| `LLM_MODE` | `mock` (default): canned replies, no network, no cost. `real`: call the provider. |
| `LLM_BASE_URL` | OpenAI-compatible endpoint, e.g. `https://openrouter.ai/api/v1` |
| `LLM_API_KEY` | your key (never commit it) |
| `LLM_MODEL` | suspect model, e.g. `nvidia/nemotron-3.5-lightning:free` |
| `JUDGE_MODEL` | judge model (week 3) |
| `LLM_REASONING` | `off` (default) / `low` / `medium` / `high` / `default`: hidden thinking of reasoning models; `off` keeps replies fast |

## How to play

Pick English or Russian, open the case, and question the suspects in free text. You have 20 questions; presenting evidence costs one. Show the right evidence to the right person to break their story, then press **Accuse** and name the culprit, the motive and the key evidence.

Keys: **Enter** ask (or finish the current line and ask), **Space** skip the text animation, **E** open/close the evidence folder, **Esc** close it.

## Checkpoint scope (16 Nov)

Case 1 with Juno and Silas, evidence E1 and E2, free-text interrogation through a real LLM, EN/RU, accusation with the reveal. Ivy, Otto, E3–E5, the judge loop, contradiction alerts and music come in the next milestones (see `PLAN.md`).

## Third-party libraries

Backend: FastAPI, Uvicorn, Pydantic v2, python-dotenv, openai (Python SDK, used as an OpenAI-compatible client for OpenRouter), pytest, httpx.

Frontend: React, React DOM, TypeScript, Vite, @vitejs/plugin-react, Framer Motion (animation).

Fonts (Google Fonts): Oswald, IBM Plex Mono, Inter.
