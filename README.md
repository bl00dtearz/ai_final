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

| What | Command |
| --- | --- |
| Backend | `cd backend; .venv\Scripts\python -m uvicorn app.main:app --reload` |
| Frontend | `cd frontend; npm install; npm run dev` |
| Tests | `cd backend; .venv\Scripts\python -m pytest` |
| Eval | *(week 4)* |

`LLM_MODE=mock` (the default) uses canned replies and makes no network calls. Set `LLM_MODE=real` together with `LLM_BASE_URL` (e.g. `https://openrouter.ai/api/v1`), `LLM_API_KEY` and `LLM_MODEL` to use a real model.

## Third-party libraries

Backend: FastAPI, Uvicorn, Pydantic v2, python-dotenv, openai (Python SDK, used as an OpenAI-compatible client for OpenRouter), pytest, httpx.

Frontend: React, React DOM, TypeScript, Vite, @vitejs/plugin-react, Framer Motion (animation).

Fonts (Google Fonts): Oswald, IBM Plex Mono, Inter.
