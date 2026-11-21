# Agent log: restyle and player tools (21 Nov 2026, evening)

Tool: Claude Code (agent) in VS Code.

## What I asked for
1. "The style looks cheap. Not neon: noir, like these references." I generated the art myself with AI image tools from the agent's prompt list (`art/ART_PROMPTS.md`) and asked the agent to fix the drafts and make what was missing.
2. After the first restyle: "Some characters still show their background; the places need better quality; the main menu needs a different background (two references); the monitor room is missing; improve the interaction. Search the internet for what players want."

## Questions the agent asked (my answers)
- Which tools to add after its search of reviews and design write-ups → all four: deduction board, hints and quick questions, "Lie!", polish (rank, epilogue, continue, settings, ambience).
- Who makes the remaining pictures (menu, monitor room) → the agent writes prompts, I generate. The agent has no image generator, and code-drawn SVG looks cheap.
- Do I still have the raw sheets → no, work with the processed copies.

## What was done (commits)
1. `Restyle to graphic-novel noir with painted art`: sprites cut from 2x2 emotion sheets, places, title, evidence photos; chalk outline added to the crime scene; noir palette; paper map on a cork board.
2. `Add Lie! callouts, deduction board, hints, rank and epilogues; cut sprites out`: backend rules and case content (EN/RU), 24 new tests; sprites re-cut with a segmentation model.
3. `Frontend: Lie!, deduction board, hints, quick questions, rank, menu, settings`.
4. Places upscaled x4 with Real-ESRGAN (ONNX).

## Mistakes and how they were found
- First sprites kept their painted background with a soft fade. I saw it and pointed it out. Fixed with real cut-outs.
- A backend from an earlier session was still running in real mode on port 8000; the screenshot run sent 12 real requests. Now the agent checks that the port is free before starting the mock server.
- Running a downloaded upscaler program was blocked by the agent's safety check; the agent used the same model as ONNX weights in Python instead.

## Real LLM requests used
12 (by mistake, see above). Everything else ran on the mock backend.
