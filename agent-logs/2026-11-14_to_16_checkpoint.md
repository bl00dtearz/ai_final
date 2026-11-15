# Agent log: checkpoint milestone (14–16 Nov 2026)

Tool: Claude Code (agent) in VS Code. Author: Rakhat Musagaliev.

## Task given to the agent
Read CLAUDE.md and PLAN.md, propose a step-by-step plan for the checkpoint (Case 1 with Juno and Silas, E1/E2, real LLM, accusation with reveal, styled scene), wait for approval, then implement one step at a time with tests, a commit and a summary after each step.

## Plan (approved with three changes from me)
1. Repo setup · 2. Case file + loader · 3. LLM wrapper · 4. Game rules + SQLite · 5. Suspect agent + API · 5b. Minimal plain frontend (safety net) · 6. Styled interrogation scene · 7. Accusation + reveal · 8. Wrap-up.

My changes to the agent's plan:
- add a mock LLM mode (default) so tests and UI work don't spend the free OpenRouter quota (~50 requests/day);
- parse the model's JSON defensively and turn 429s into a friendly in-game message;
- build a plain end-to-end frontend first and commit it before any styling.

## What happened (short)
- Steps 1–5: backend with 81 tests, all LLM calls mocked in tests.
- First real call: `nemotron-3-ultra-550b:free` timed out (a reasoning model). The agent added `LLM_REASONING=off`; the next call worked but took 148 s. I switched to `nemotron-3.5-lightning:free`: ~1–3 s per reply.
- **Leak found with a real call:** Silas admitted being in the tape archive before any evidence. A stronger prompt made it worse. Fix: gated knowledge (facts tied to a secret are not in the prompt until it unlocks) + a stage note on the unlock turn. Re-tested with 3 real calls: no leak, admission happens after E1.
- I asked for Russian: the agent proposed an EN/RU switch (translated case texts + UI strings, language passed to the suspect prompt).
- Steps 6–7: styled scenes. The agent checked them with headless Edge screenshots and found two real bugs (input disabled while text animates; Enter only skipping) and a stale Vite dev server.

## Real LLM calls used
About 10 in total (connection check, leak investigation and fix, Russian check).

## Where to look
- Decisions and mistakes: `DECISIONS.md`
- Commits: `git log --oneline`
