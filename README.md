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

Pick English or Russian, open the case, and question the four suspects in free text. You have 20 questions; presenting evidence costs one.

- **Evidence** is found two ways: show the right evidence to the right person (a caught suspect admits more and can point to new evidence), or ask about the night, the body and the studio: some people let things slip in conversation.
- Pressure works: nerves rise with questions, relevant evidence and being caught, and the sprite changes from calm to nervous, angry and broken.
- When you are sure, press **Accuse** and name the culprit, the motive and the key evidence.

Keys: **Enter** ask (or finish the current line and ask), **Space** skip the text animation, **E** open/close the evidence folder, **Esc** close it.

## Scope so far

- 16 Nov checkpoint: Juno and Silas, E1/E2, real LLM, accusation with reveal.
- 18 Nov (week 2 milestone): the full Case 1 with all four suspects and five evidence items; evidence found in conversation (clues) with a safety net so the case is always solvable; running summary memory; nerves from pressure and caught lies; EN/RU.
- Next (see `PLAN.md`): the judge loop and contradiction alerts, cost per game in the eval, visual "juice" and music.

## Third-party libraries

Backend: FastAPI, Uvicorn, Pydantic v2, python-dotenv, openai (Python SDK, used as an OpenAI-compatible client for OpenRouter), pytest, httpx.

Frontend: React, React DOM, TypeScript, Vite, @vitejs/plugin-react, Framer Motion (animation).

Fonts (Google Fonts): Oswald, IBM Plex Mono, Inter.
