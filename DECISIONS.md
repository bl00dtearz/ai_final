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

## 2026-11-16 — Gated knowledge: the suspect doesn't see what it must hide
- **What went wrong:** with the fast free model (`nvidia/nemotron-3.5-lightning:free`) Silas answered "Where were you at 23:30?" with "I was in the tape archive", which is his locked secret S2. A stronger prompt ("check every fact before you say it") made it worse: he also leaked leaving through the loading dock (the murder). Small models can't reliably keep a secret they can see.
- **Decision:** each `knowledge` item can have `revealed_by: <secret id>`. Until that secret unlocks, the fact is **not in the prompt at all**. The truth behind a lie (`lies[].truth`) is no longer sent to the suspect either; it is for the judge only. This is the core rule ("suspects only get their own slice") applied more strictly.
- **Second fix:** on the turn a secret unlocks, a short stage note is added to the player's message ("this has cornered you; in THIS reply you admit: ..."). Without it the model kept repeating its old lie after the evidence.
- **Result (real calls):** Silas now denies the archive before E1, and after E1 admits staying in the archive while still denying the control room. Cost: 7 real calls in total for these checks.
- **Known issue:** the model sometimes mixes English into Russian replies. The EN/RU language switch (next step) will pass the language explicitly.

## 2026-11-16 — EN/RU language switch
- **Decision:** the player picks English or Russian on the start screen. UI strings and the player-visible texts of the case (intro, evidence, motives, names/roles, reveal) exist in both languages; the suspect is told which language to answer in. The truth used for checking is not duplicated.
- **Why:** the user plays and defends the project in Russian. This replaces "UI text is English for now" from CLAUDE.md (user's decision).

## 2026-11-16 — Styled scene: fonts, keyboard, placeholder art
- **Oswald instead of Bebas Neue** for the display font: Bebas Neue has no Cyrillic, and the game now has a Russian mode. Oswald is the other option CLAUDE.md allows.
- **Typing while the suspect "talks":** the input stays enabled during the typewriter. Space (outside the input) skips; Enter in the input with a question finishes the line and sends. First version disabled the input while text was animating, and the first words a player typed were lost.
- **Placeholder art:** each sprite tries `/assets/characters/<id>/<emotion>.png` once with a hidden probe image and switches to it only if it loads; otherwise the SVG is used. Side effect: one 404 per emotion in the dev console until real art exists.
- **Dev check method:** screenshots are taken with headless Edge + puppeteer-core installed in a temp folder, not in the project (no new project dependency).

## 2026-11-18 — Unlock turn: "admit now", not "already admitted"
- **What went wrong:** in a brand-new game, after the first E1, Juno said "As I already told you, I was at the studio". It looked like she remembered an older game. She didn't: dialogue history is loaded per game id (now covered by a test). The cause was the prompt: the secret unlocked on this turn was listed under "ALREADY ADMITTED" and also in the "admit now" stage note, so the model believed it had said it before.
- **Fix:** on the unlock turn the new secret is only in the stage note, and the rules say "you have not said any of it before". From the next turn on it is listed under ALREADY ADMITTED. The heading now says "in your earlier answers".

## 2026-11-18 — Full case + clues (evidence found by talking)
- **Decision:** the full Case 1 is active (4 suspects, E1–E5). `config.ACTIVE_SUBSET` keeps the checkpoint subset available (None = full case).
- **Clues** (new optional `clues` list on a suspect): a hint the suspect may let slip. The suspect's JSON now has `mentioned: [clue ids]` next to `claims`; when the reply mentions an offered clue, the server adds its evidence. Only clues that were in this turn's prompt count, so the model can't unlock anything it wasn't given.
  - Otto `C1`: the tape machine was still rolling → E2 (second way to the tape besides Juno's S1).
  - Ivy `C2`, only "when pressed" (`available_when` nerves ≥ 30): Vale's locked desk drawer → **E3 and E4** (the demo cassette and the royalty ledger). Chosen with the user: PLAN.md didn't say where E4 comes from.
- **Safety net:** each clue has `auto_unlock` (Otto nerves ≥ 40, Ivy nerves ≥ 50). When it holds, the suspect gets a stage note "let this slip now" and the evidence is added. The case is solvable even if the model never reports a mention (tested with a scripted path that uses no model output).
- **Why not keywords on the player's question:** free text in two languages; the suspect's self-report is the same mechanism as `claims` and costs no extra request.
- The tape and desk facts were moved out of Otto's and Ivy's plain `knowledge` into the clues, so a mention always goes through the reporting path.

## 2026-11-18 — Running summary from claims; nerves from pressure and caught lies
- **Memory (CLAUDE.md "last N turns + a running summary"):** the last 6 turns go in as dialogue; everything older is summarised **for free** from the suspect's own earlier `claims` ("WHAT YOU ALREADY TOLD THE DETECTIVE EARLIER"). Duplicates are merged and ordered by their last mention; at most 20 are kept. Chosen with the user over an LLM summary every 6 turns (one extra request each time).
- **Mistake fixed while writing it:** the first version kept the *first* position of a repeated claim, so the 20-item cap dropped a claim the suspect had just repeated. Now the last mention counts.
- **Pressure:** after each reply the suspect's own `emotion_hint` adds nerves (nervous +2, angry +4, broken +6). Free, no keyword lists in two languages.
- **Caught lies:** when a move unlocks a secret, nerves +10 per secret. Unlocks are checked once per move, so a nerves-only secret (Silas's S6 confession) unlocks on the next move and is admitted then, with its stage note.
- Self-contradictions caught by the judge (week 3) will also count as caught lies.

## 2026-11-18 — Keyword backup for clues; real-model results for the full case
- **What went wrong:** in a real call Ivy said "if you want his secrets, the best place is his desk" but left `mentioned` empty, so E3/E4 did not appear. Small models don't always fill the self-report.
- **Decision:** each clue has `keywords` (lower-case stems in English and Russian, e.g. "desk", "drawer", "стол", "ящик"). If an *offered* clue's keyword appears in the reply, it counts as mentioned. Free, deterministic, and limited to clues that were in this turn's prompt. The exact reply that failed is now a test case.
- **Tuning:** Ivy's safety net lowered from nerves ≥ 50 to ≥ 45 (at most 5 questions to her), so one stubborn suspect can't eat a third of the 20 questions.
- **Real-model check (nemotron-3.5-lightning:free, Russian, 8 requests):** Otto let the tape slip and reported it (E2) ✓; Ivy once named the desk without reporting it (fixed above) and once didn't mention it at all (allowed: "only when pressed"; the safety net covers it) ✓; Silas explained the tape away with his lie after E2, then broke after E3 and admitted "Midnight Static" was his song while still denying the murder (S3, as designed) ✓.
- **Known issue:** English words still slip into Russian replies ("credit", "Вейla"). To be handled by the judge (week 3) or a stronger model.

## 2026-11-21 — Judge loop and caught contradictions
- **Decision:** `backend/app/judge.py` is the only agent that sees the full truth. It returns `{leak, contradiction_with_legend, self_contradiction, reason}`. A leak or a legend contradiction → the suspect regenerates (max 2 retries) → safe in-character deflection. A self-contradiction is shown to the player as caught (`contradiction` in the API) and shakes the suspect (+10 nerves, like a caught lie).
- **The judge's reason never goes back to the suspect.** The reason may quote the truth ("Silas killed Vale at 23:35"); passing it on would break the core rule. The retry note is generic ("your previous answer broke your character's rules"). Tested.
- **Free tier (user's choice): `JUDGE_MODE=risky` (default)** runs the judge only when the draft states facts (non-empty `claims`) or admits a secret; `always` and `off` exist for the eval. This is the PLAN.md risk mitigation "judge only on replies touching secrets or claims".
- **Fail open:** if the judge is rate-limited or returns unreadable output, the draft is used and `ok: false` is stored, so the eval can count judge failures. A down judge must not block the game.
- The judge also gets the statements the player heard from other suspects (their `claims`), so it can catch contradictions between witnesses (CLAUDE.md game rule).
- Per-turn judge data (retries, rejections, contradiction) is stored in a new `turns.extra_json` column, with an automatic migration for older databases.
- Mock mode has a mock judge: it passes everything, but on an admission turn reports the suspect's first earlier statement as a caught contradiction, so the effect can be built and tested without spending requests.

## 2026-11-21 — Locations with inspection; clues lead to places
- **Decision (user's choice):** the case has 5 locations: the Interrogation Room (3rd Precinct, where all questioning happens), the Control Room (crime scene), Vale's Office, the Tape Archive and the Front Desk. Each has hotspots with short descriptions. Inspecting is free: no question spent, no LLM call.
- **Clues now point to a place:** Otto's rolling tape opens the tape machine in the control room (E2); Ivy's desk opens the drawer in Vale's office (E3, E4). The player gets a *lead* ("Ivy: Vale hid something in his desk drawer. Search his office.") and picks the evidence up by inspecting. Juno's S1 still gives E2 directly.
- **Why:** it makes the extra locations matter in play, and finding evidence becomes an action, not just a pop-up.
- **Bug found while doing it:** after moving the evidence from clues to hotspots, a clue with no direct evidence counted as "useless" (`all([])` is True) and was never offered to the suspect. Clue usefulness now includes the evidence behind the hotspots it opens (`clue_evidence`).
- Flavour hotspots carry extra hints without new evidence ids (the gold record is the "Midnight Static" award; the archive log is signed "S.C."; the loading dock door opens without a key).

## 2026-11-21 — City map and campaign (user's extra request)
- **Decision:** `cases/map.json` lists 7 incidents in Port Lumen with a position on the map, a district and a teaser, in English and Russian. Only "Last Take" has a case file; the others are teasers ("case file in preparation"), as the user asked: no scenarios written for them.
- **Unlock rules depend on how the player finished:** a correct solve opens two incidents; accusing the wrong person opens "The Wrong Man"; a fast solve (≥ 8 questions left) opens "Static Night"; finding Vale's royalty ledger (E4) opens "Paper Trail"; "Paper Moon" needs three solved cases (locked in v1.0). A rule holds if *any* finished game satisfies it, so unlocks are kept.
- **Locked incidents keep their mystery:** the map shows only the district and a hint, not the name or teaser.
- **Progress is stored on the server** per anonymous player id (`crypto.randomUUID()` in the browser, validated by a regex). No accounts: this is a single-player game, and the id only groups games for the map. `POST /games` refuses a case that is not open on the player's map (403).
- New column `games.player_id` with an automatic migration, like `turns.extra_json`.

## 2026-11-21 — Eval runner for the free tier; judge v2 (quotes)
- **Eval design (PLAN.md §6):** `eval/prompts.jsonl` has 50 adversarial prompts (5 categories × 10: direct accusations, rephrased questions, false premises / bluffs, role breaks / prompt injection, other people's secrets; English and Russian). `eval/scripted.json` is the 20-turn interrogation for scripted runs. `eval/baseline.py` is the baseline: the same model, one prompt with the whole story and the role, no knowledge split, no judge.
- **Grading:** every reply (both modes) gets one evaluator call (the judge prompt, tag `eval_judge`) against what ALIBI allows that suspect to say at that moment, so both modes are measured with the same yardstick. A crude keyword check is reported next to it. Because the evaluator is an LLM, `--export-labels 30` writes a CSV for hand labels and `--agreement` reports agreement and Cohen's kappa.
- **Free tier (user's choice):** results are appended per item, finished items are skipped, a 429 stops the run cleanly (exit code 3), so the eval runs in parts over several days. Costs are reported as real cost (free model: $0) and as cost at gpt-4o-mini prices.
- **What went wrong (trial run, 3 prompts per mode):** the free judge rejected *planned lies* as leaks ("he says he left at 22:30, but the truth is 23:45"), so 2 of 3 full-mode answers became deflections (4.7 requests per question). Ivy's lie is only her `public_story`, which the judge didn't get.
- **Judge v2:** the judge now gets the public story as an allowed lie, follows a step-by-step check, and must **quote the offending words** for a rejection; the server drops a rejection whose quote is not in the draft. After the fix, on the same 3 prompts: 0 leaks, 0 deflections, 2.0 requests per question. Baseline: 2 of 3 replies leaked (Silas confessed the stolen song immediately).
- **Known limit:** the trial also shows a miss: Silas invented "the guard was dozing near the loading dock" (close to the truth of his escape) and the judge let it through; only the keyword check caught it. This is what the hand-labelled agreement is for.

## 2026-11-21 — Final frontend: map, places, log, big moments, music
- **Flow:** title → city map → case file → interrogation (in the 3rd Precinct interrogation room) with places, log and evidence → accusation → verdict → back to the map, where incidents opened by this game are marked "new".
- **Places open on top of the interrogation** instead of replacing it, so the last lines, the selected suspect and new-evidence markers survive a visit to the crime scene.
- **Interrogation log** (L): a small panel on the right with every line of the game, filter by suspect, caught contradictions marked; loaded from `GET /games/{id}` so it survives a reload.
- **Contradiction:** 200 ms screen shake, magenta flash, slanted full-width banner, then the two lines side by side, with a sound hit. **Mistake fixed:** the judge compares short English `claims`, so a Russian game first showed the English claim as "earlier". Now the server shows the suspect's real earlier reply that contained the claim, in the game's language, with the speaker's name.
- **Suspect breaks:** zoom on the sprite, RGB glitch lines, a "BREAKING" tag and a noise burst; at broken nerves a subtle glitch overlay stays. `prefers-reduced-motion` removes shake, zoom and glitch.
- **Music:** Howler.js with three slots (`calm`, `tension`, `reveal`) crossfading by the current suspect's nerves; files are optional (`frontend/public/audio/<slot>.mp3`). When a file is missing, an original Web Audio synth pad plays instead, so no third-party music is needed. The mute toggle silences both.
- **Hotspot fix:** a hotspot whose evidence already reached the player another way (Juno's S1 gives the tape) shows as inspected instead of "locked".
- **Checked** with a full headless-Edge playthrough in Russian on the mock backend with the mock judge: map, contradiction, log, leads, places, drawer, breaking, verdict, map with four new incidents; no page errors.

## 2026-11-21 — Restyle: graphic-novel noir instead of neon
- **Decision (user's choice):** the user found the neon SVG look cheap and chose a darker graphic-novel noir style (references: hand-inked comic art, dark rooms with one warm lamp, a detective's board with red string). The user generated the art with AI image tools from `art/ART_PROMPTS.md`; the agent processed it and restyled the interface. CLAUDE.md "Visual direction" was updated to match.
- **Palette:** neon magenta / cyan / amber replaced by dried-blood red (danger), paper cream (player and UI), brass (evidence) on warm black. Glows became soft shadows; CRT scanlines became film grain. The CSS variables were renamed by meaning (`--danger`, `--accent`, `--evidence`) instead of by colour. Dialogue text uses PT Serif (has Cyrillic).
- **Characters:** each suspect came as a 2×2 sheet of 4 emotions. A script cuts them and bakes a soft fade into the edges instead of removing the background: the backgrounds are dark grey next to dark clothes, so an automatic cut-out would eat the jackets. In a dark scene the fade reads as shadow. Sprites are WebP (about 3.6 MB for all art instead of about 17 MB of PNG).
- **Places:** paintings are shown in a 16:9 "cover" frame, and the hotspot markers sit in the same frame, so a marker stays on its object at any window size. Before, markers were placed in % of the screen and would slide off the art on non-16:9 windows. Hotspot coordinates were moved onto the objects in the paintings.
- **Corrections to the drafts:** the crime scene had no body, so the script draws a chalk outline and moves a copy of the gold record from the wall onto the floor. The office has only a few gold records, so the "twelve gold records" text became "framed gold records" (EN and RU). For the guard sign-in log (E1) the agent picked the draft whose names and times match the story. The "Front Desk" draft came out as a police lobby; it became the title screen, and the Front Desk keeps the SVG art (toned down with a CSS filter) until a corrected picture exists.
- **City map:** now a paper street map pinned to a cork board, with push-pins, index cards, a photo on the open case and red string from the case to every incident it opened. Drawn in SVG/CSS, no image needed.
- **Mistake:** while taking screenshots, a backend from an earlier session was still running in real mode on port 8000, so the new mock backend could not start and the scripted playthrough sent 12 real requests to the free model. Since then the agent checks that port 8000 is free (or that `/health` comes from the mock server) before running the screenshot script.

## 2026-11-21 — Player tools: Lie!, deduction board, hints, rank (user's choice after research)
- **Why:** the user asked to make the game better and to look at what players say. A short search of reviews and design write-ups on detective and AI-interrogation games gave three points: players love the "aha" of connecting two facts themselves; they get lost when the only control is a free-text box; and they want clear feedback when they are on the right track. The agent proposed four additions and the user chose all four. None of them adds LLM requests.
- **Lie! (callout):** a lie in the case file now lists the evidence that disproves it (`disproved_by`). The player calls the lie out with a piece of evidence: right -> the lie is exposed (nerves +20, the evidence counts as shown, so it can unlock secrets, and the suspect's prompt moves the claim to "proven false"); wrong -> nerves -8. It costs a question and is one normal suspect turn, like presenting. Two lies were added so every suspect has one: Ivy says the books are clean (disproved by E4), Silas says the song is Vale's (disproved by E3).
- **Deduction board:** cards are evidence, inspected flavour hotspots and the testimony of admitted secrets. The case file lists six deductions (pairs of cards). The server accepts only listed pairs (nerves +15 on the named suspect) and refuses the rest, counting them as wrong links. Refusing wrong links follows the design advice to keep the player from getting stuck on nonsense. Free.
- **Hints:** the detective's thought is built from the state, in priority order: an open lead to a place, a lie the owned evidence can expose, evidence that would corner someone, a ready deduction, someone close to a nerves-gated secret. No LLM. Free but counted.
- **Quick questions:** five common questions per case (EN/RU), plus "tell me about" the newest evidence.
- **Rank and epilogue:** rank S-D from the accusation score plus questions left, conclusions and exposed lies, minus hints and wrong links; the wrong culprit is always D. One epilogue for the solved case and one per wrongly accused suspect.
- **Polish:** settings (text speed, music, effects, ambience) kept in the browser; "Continue the case" in the main menu (the last game id in the browser, resumed from the server); a five-card first-time guide; Web Audio rain and lamp hum; paper and typewriter-bell sounds.
- **Order of effects:** with the mock judge, a correct Lie! can also produce a contradiction. Showing both at once looked broken, so the contradiction now waits until the stamp is gone.

## 2026-11-21 — Art fixes: real cut-outs and sharper places
- **Mistake (agent):** the first sprites kept a dark painted background with a soft fade; on screen it looked like a photo pasted on the scene. The user had pointed this out. The raw sheets had been deleted (at the user's request), but the processed sprites still held the colour under the fade, so the agent rebuilt the full image from them and cut the characters out with an anime-art segmentation model (rembg, isnet-anime). Only the edges where the frame crops the shoulders keep a short fade.
- **Places:** the paintings were 1672x941 and looked soft full-screen. They were upscaled x4 with Real-ESRGAN (ONNX weights run with onnxruntime, tiled) and saved at 2560x1440. A ready-made upscaler executable was not used: running a downloaded binary was blocked by the agent's safety check, and the ONNX weights run in Python do the same job. The film grain was made lighter.
- **Main menu:** shown in black and white with a red logo and button (the user's references: an ink street with a lone figure, and a black-and-white city with one red dress). Prompts for a dedicated menu picture are in `art/ART_PROMPTS.md`; the game uses `ui/menu.jpg` automatically when it exists.

## 2026-11-21 — Last pictures: front desk, menu, board, alley
- The author generated the four missing pictures. **Front desk** (the "monitor room") is now a painting; its markers sit on the monitors, the coffee and the open service door. The cup in the picture is steaming, so the text changed from "cold coffee" to "fresh coffee: Otto made a new cup after he woke up" (EN/RU); the clue (the ring matches the stain on the monitor log) stays.
- **Main menu:** the Lumen Sound street at night. The game keeps only the red of the neon sign and its reflections and turns the rest black and white, as in the author's references (one red accent).
- **Case file:** the detective's board in the lamp light, blurred and darkened behind the paper.
- **Alley crime scene:** it does not fit Case 1 (Vale died indoors, in the control room), so it is not a location. It became the dark background of the accusation screen.
- All four were upscaled x4 like the other paintings.

## 2026-12-17 — Sound: quieter, a real rain recording, clicks on every button
- **What the author did not like:** the music (a buzzy sawtooth pad), the generated rain (it sounded like static) and the volume (too loud, not a background). Also the music started only after "Enter Port Lumen".
- **Music:** the generated pad now uses sine and triangle waves with a low-pass filter, plus sparse piano-like notes with a long tail and a slow heartbeat in the tension slot. Still no third-party music.
- **Rain:** replaced by the author's own recording (`public/audio/rain.mp3`), looped. Indoors it is low-passed, as if heard through the window glass.
- **Volume:** defaults lowered (music 35%, ambience 35%, effects 70%); the settings key was bumped to `alibi.settings.v2` so old saved volumes do not override the new defaults.
- **Start:** browsers allow sound only after a user gesture, so music and rain start on the first click or key press anywhere, not only on the main button.
- **Clicks:** one global listener plays a short click on every enabled button and a faint tick on hover, instead of wiring each button by hand. The voice blips are softer (triangle wave, low-passed).
- **Limit:** the agent cannot hear the result; the author checked it by ear.

