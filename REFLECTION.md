# REFLECTION.md

> **Draft skeleton.** This document must be written by the author in his own words. The agent only collected facts from `DECISIONS.md` and `agent-logs/` and listed questions to answer. Delete this note and the hints when you write it.

## 1. What I built
*Hint: two or three sentences in your own words. What is ALIBI, and what is the AI feature?*

## 2. What worked
Facts you can use (from the logs):
- The knowledge split: facts tied to a secret are not in the suspect's prompt until the secret unlocks (DECISIONS, 16 Nov).
- In the eval trial, the baseline leaked in 2 of 3 replies (Silas confessed the stolen song at once), the full design in 0 of 3.
- Mock mode let the whole UI be built and tested without spending the free quota.

*Questions: which of these do you consider your main result? Why?*

## 3. What went wrong and what I learned
Facts:
- A stronger prompt made the leak worse (16 Nov): a small model can't keep a secret it can see.
- The first free judge rejected planned lies as leaks; fixed with the public story and "quote the draft" (21 Nov).
- "As I already told you" in a fresh game: a prompt wording bug, not memory (18 Nov).
- The judge missed an invented fact ("guard dozing near the loading dock") that only the keyword check caught.

*Questions: which mistake taught you the most? What would you design differently from the start?*

## 4. Working with a coding agent
Facts: the agent planned before coding, asked before decisions (language, evidence discovery, budget), committed after each step, and checked the UI with screenshots.

*Questions: where did the agent help most? Where did you have to correct it? What would you not delegate next time?*

## 5. Limits and next steps
Facts: free model mixes English into Russian replies; eval run only as a trial so far; other incidents on the map are teasers.

*Questions: what would you do with one more month?*
