# Agent log: final version (21 Nov 2026)

Tool: Claude Code (agent) in VS Code.

## Task given to the agent
"Make the final version in one go: everything left in PLAN.md, plus: a dialogue log window to go back to, a city map with many incidents where finishing one (depending on how) opens others (only name/description, no scenarios), and more locations inside the story."

## Questions the agent asked first (my answers)
- Budget for the judge and the eval → stay on the free tier: judge only on risky replies, eval resumable over several days, the agent runs only a short trial.
- Locations → real inspection: interrogation room + crime scene, office, archive, front desk with hotspots; clues lead to places.
- City map → 7 incidents, unlock rules by outcome (correct / wrong / fast / found the ledger), progress on the server.
- v1.0 → tag now, REFLECTION only as a skeleton for me to write.

## Parts and commits
1. Judge loop: regenerate leaks/invented facts (max 2), safe deflection, caught contradictions, fail-open, the judge's reason never goes back to the suspect.
2. Locations with free inspection; clues now give leads to places. Bug found: a clue without direct evidence was never offered (`all([])`).
3. City map and campaign (`cases/map.json`, `campaign.py`, `/campaign`).
4. Eval: 50 adversarial prompts, scripted runs, baseline, resumable runner, hand-label agreement. The trial showed the free judge rejected planned lies → judge v2 (public story, step-by-step check, required quote verified by the server).
5. Frontend: map, places, log, contradiction and breaking effects, Howler music with a synth fallback. Checked with a full headless-Edge playthrough; fixed: English "earlier" line in Russian games, map pins under the card, prompt bubble over the Accuse button, "locked" tape machine after the tape was already found.
6. README for a clean machine (verified by cloning into an empty folder), REFLECTION skeleton, tag v1.0.

## Real LLM requests used
About 25 (eval trial in both modes, twice for the judge fix).

## Open issues
- The judge can miss invented facts (see DECISIONS, eval trial).
- The full eval still has to be run in parts; the hand labels are mine to do.
