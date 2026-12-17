# REFLECTION.md

## 1. What I built

ALIBI is a browser detective game in visual-novel style. The player questions four suspects in free text, shows them evidence, catches them lying and names the killer. Every suspect is an LLM agent that sees only its own part of the case: facts tied to a secret are added to its prompt only after the player unlocks that secret. A second LLM call, the judge, sees the full truth and checks risky replies: a leak or an invented fact is regenerated, and a suspect contradicting itself is shown to the player as "CONTRADICTION!". I compared this design with a baseline that puts the whole story into one prompt with no judge.

## 2. What I delegated and what I did myself

I delegated almost all of the code to Claude Code: the FastAPI backend, the game rules, the suspect and judge prompts, the React frontend, the tests and the evaluation scripts. I worked as the person who sets the goal and checks the result:

- I wrote PLAN.md and CLAUDE.md before the code: the story of the case, the rules and the AI design.
- At the start of every milestone I asked for a plan first and approved or changed it. For the checkpoint I added three things to the agent's plan: a mock mode so development does not spend the free API limit, defensive handling of broken JSON and rate limits, and a plain safety-net frontend before the styled one.
- I made the decisions when the agent asked: Russian and English instead of English only, staying on the free OpenRouter tier, real places to inspect, the city map, and in the last week which player tools to add after the agent searched what players of detective games like.
- I played the game myself and reported what felt wrong. I generated all the art (characters, places, evidence) with AI image tools from prompts the agent wrote, and the agent processed it.

## 3. Where the agent was wrong, and how I noticed

- **A stronger prompt made the leak worse.** Silas, the killer, confessed on the first question. The agent's first fix was a stricter prompt, and the leak got worse. The real fix was structural: Silas's prompt does not contain the murder at all until the player has cornered him. I learned that a small model cannot keep a secret it can see.
- **"As I already told you" in a new game.** I noticed Juno talking as if she remembered an earlier game. It was not memory: the secret unlocked on that turn was listed under "already admitted" in the prompt. The agent found the cause once I described the symptom.
- **The free judge was too strict.** In the first evaluation trial it rejected the suspects' planned lies as leaks, so 67% of replies became deflections. The judge now gets each suspect's public story and has to quote the exact words it objects to; the server checks that the quote is really in the reply.
- **The judge also missed something.** It accepted an invented detail ("the guard dozing near the loading dock") that only the keyword check caught. The judge is useful but not reliable on its own.
- **Visual quality.** The first neon look worked but looked cheap to me, and the first cut-out sprites still showed their painted background. The agent reported both as done; I saw the problems on screen. After that I asked it to check its work with screenshots, which it did.
- **Spending my quota by mistake.** While taking screenshots, the agent started a test playthrough against an old server that was still in real mode and spent 12 free requests. Now it checks that the port is free before testing.

## 4. What I would do differently

- Run the full evaluation early, with a small paid API budget. On the free tier (about 50 requests a day) I only finished a 3-question trial: the baseline leaked in 2 of 3 replies and the full design in 0 of 3. The tooling for 50 adversarial prompts, 20-turn scripted runs and 30 hand-labelled replies exists, but the numbers are too small to prove much.
- Fix the art style before building the interface. The restyle from neon to noir happened at the end and touched almost every component.
- Set up git with my real name from the first commit, keep REFLECTION.md and the agent logs up to date every week, and record the demo video as soon as the game worked.

## 5. What I think of the tools

I used Claude Code (paid subscription) as the only coding agent. It was strongest at planning, keeping the code tested (more than 200 tests), committing in small steps and explaining what it did. It was weakest where a person has to look: visual quality, game feel, and whether a reply "sounds right". It sometimes reported a task as done when it only worked in tests. The free OpenRouter model shaped the whole design: the mock mode, the "judge only risky replies" rule and the small evaluation all come from the 50-requests-a-day limit. The main lesson for me is that the agent writes code fast, but I still have to decide what is good and check every result myself.
