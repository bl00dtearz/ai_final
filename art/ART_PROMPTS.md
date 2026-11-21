# ALIBI: art list and image prompts

New direction (replaces the neon look): **graphic-novel noir**, Port Lumen in 1987. Scenes have dark rooms, a single warm lamp, rain on the windows, cigarette smoke, deep shadows and muted colours. Characters are drawn in a hand-inked comic style and show strong emotions.

## Status (21 Nov)

Done and in the game: 16 character sprites, the victim's portrait, 4 of 5 places (interrogation room, control room, Vale's office, tape archive), the title screen (the precinct lobby) and 5 evidence photos. The city map is drawn in code as a paper map on a cork board.

**Still needed:** the **Front Desk** of the studio (the "monitor room", see the corrected prompt below) and the **main menu** picture (section 3). The first try came out as a police station lobby, which is now the title screen. Until the new picture arrives, the game shows the old SVG scene toned down to the noir palette.

Raw images are processed by `art/process_art.py`. It cuts the emotion sheets, resizes the pictures and adds the chalk outline to the crime scene.

The prompts are in English because most image generators work best with English text. Paste the **style block** at the start of every prompt so all pictures look like one game.

## Style block (paste into every prompt)

```
graphic novel noir illustration, hand-inked thick black outlines, cel shading with flat color areas and soft gradients, muted desaturated palette of deep blue-black shadows, warm tungsten amber light and a touch of dull crimson, film grain, 1987, rainy coastal city, cinematic lighting, moody, high detail, no text, no logos, no watermark
```

Negative prompt, for tools that support one:
```
neon, cyberpunk, anime, chibi, 3d render, photo, text, letters, watermark, logo, signature, extra fingers, deformed hands, blurry, oversaturated
```

## 1. Characters: 4 suspects × 4 emotions = 16 images

These work in the game **right away**: put the file in the right folder and the game uses it instead of the SVG figure.

- **Path:** `frontend/public/assets/characters/<id>/<emotion>.webp` (made from your PNG by `art/process_art.py`)
- **Emotions:** `calm`, `nervous`, `angry`, `broken`
- **Format:** PNG with a **transparent background**, portrait 4:5, about 800×1000 px. Show the character as a half-body bust, centred, in a 3/4 turn, at the same size and position in all 4 images.
- **How to keep one face in all 4 images:**
  1. Generate the `calm` image first and pick the best one.
  2. Make the other three from that image. Use character reference or image-to-image (Midjourney `--cref`, Leonardo Character Reference, or ChatGPT/Gemini with "same person, same clothes, same framing, change only the expression to …").
  3. Remove the background (remove.bg or Photoshop) and save as PNG.

Framing to add to every character prompt:
```
half-body portrait, 3/4 view, centered, facing slightly left, plain flat dark grey background, consistent framing
```

### juno: Juno Hart, 24, rising synth-pop singer
```
[style block], half-body portrait of a 24-year-old woman, synth-pop singer in 1987, sharp cheekbones, short asymmetric bleached-platinum bob, smudged dark eyeliner, oversized black leather jacket over a torn band t-shirt, large silver hoop earrings, proud defiant posture, sarcastic half-smile, [framing]
```
- nervous: `eyes darting to the side, biting her lip, arms crossed tightly, mascara slightly smudged`
- angry: `leaning forward, glaring, mouth open mid-shout, jaw clenched, finger pointing`
- broken: `tears running mascara down her cheeks, looking down, shoulders collapsed, jacket slipping off one shoulder`

### silas: Silas Crane, 41, sound engineer, the killer
```
[style block], half-body portrait of a 41-year-old man, studio sound engineer in 1987, thin and neat, receding dark hair combed back, round wire-rimmed glasses, pale tired face, grey cardigan over a buttoned white shirt, headphones hanging around his neck, polite quiet expression, hands folded, [framing]
```
- nervous: `adjusting his glasses, a thin line of sweat on his temple, forced polite smile`
- angry: `cold stare over the glasses, lips pressed thin, tense neck, a controlled rage`
- broken: `glasses removed in one hand, eyes red and empty, face half in shadow, whispering`

### ivy: Ivy Lark, 33, Vale's manager
```
[style block], half-body portrait of a 33-year-old woman, music manager in 1987, power suit with big shoulder pads in dark burgundy, sleek dark hair in a tight chignon, red lipstick, gold earrings, a brick-sized 1980s mobile phone in her hand, confident salesperson smile, [framing]
```
- nervous: `smile frozen, glancing at the phone, fingers tapping, a strand of hair loose`
- angry: `eyebrows raised, sharp cold look, chin up, pointing with the phone antenna`
- broken: `chignon falling apart, lipstick smeared, staring at nothing, phone dropped on the table`

### otto: Otto Brask, 62, night guard
```
[style block], half-body portrait of a 62-year-old man, night security guard in 1987, heavy-set, grey walrus mustache, sleepy kind eyes, wrinkled navy guard uniform with a faded badge, cap pushed back, holding a paper coffee cup, friendly tired smile, [framing]
```
- nervous: `rubbing the back of his neck, guilty sideways glance, cap in hands`
- angry: `red-faced, mustache bristling, slamming his palm, offended pride`
- broken: `slumped, eyes wet, cap pressed to his chest, ashamed`

### (optional) vale: Victor Vale, 58, the victim. One portrait for the case file.
```
[style block], portrait of a 58-year-old man, powerful record producer in 1987, slicked silver hair, heavy gold rings, cigar, expensive camel coat over a black turtleneck, arrogant cruel smile, photo pinned to a case board, [framing]
```

## 2. Places: 5 backgrounds

- **Path:** `frontend/public/assets/locations/<id>.jpg`
- **Format:** 16:9, 1920×1080, JPG. Keep the image **free of people**. Leave space at the bottom, where the dialogue box goes, and on the left side, where the suspect stands.
- These are not wired into the game yet. When the images are ready, I will add support and move the inspection markers onto the objects in each picture. Each scene must clearly show the objects listed for it.

### interrogation: interrogation room, 3rd Precinct, 2 a.m.
Must show: **a case board with photos and red string**, and **a one-way mirror**.
```
[style block], wide shot of a police interrogation room at 2 a.m., one hanging lamp over a metal table with two chairs, a large dark one-way mirror on the right wall reflecting the lamp, a cork case board on the left wall with pinned photos connected by red string, peeling green paint, cigarette smoke in the lamp light, rain streaks on a small barred window, empty room, 16:9
```

### control_room: studio control room, the crime scene
Must show: **a chalk body outline on the floor**, **a cracked gold record lying nearby**, **a large mixing desk with glowing meters**, **a reel-to-reel tape machine**.
```
[style block], wide shot of a 1980s recording studio control room at night, a huge analog mixing desk with faint amber VU meters, a reel-to-reel tape machine on the right with reels still turning, a large window into a dark recording booth, a white chalk body outline on the carpet between the desk and the window, a cracked gold record award lying near the outline, police tape, rain on the glass, a single desk lamp, empty room, 16:9
```

### vale_office: Victor Vale's office
Must show: **papers on the desk**, **a desk with a locked drawer**, **a wall of gold records with one empty hook**.
```
[style block], wide shot of a rich music producer's office in 1987, dark wood and leather, a massive desk with scattered contract papers and an overflowing ashtray, a brass-handled locked desk drawer, a wall covered with twelve framed gold records and one empty hook, venetian blinds with city light, cigar smoke, green banker's lamp, empty room, 16:9
```

### tape_archive: tape archive next to the control room
Must show: **a work table with an ashtray and open reels**, **an archive log book**, **a thin wall shared with the control room**.
```
[style block], wide shot of a narrow tape archive room, metal shelves from floor to ceiling full of labeled tape reel boxes, one bare light bulb, a small work table with a pulled-out chair, a full ashtray and several open reel boxes, a log book on a clipboard hanging on a nail, a thin plaster wall with cracks, dust in the air, empty room, 16:9
```

### front_desk: night guard's front desk (at the recording studio, NOT a police station)
Must show: **four CRT monitors**, **a coffee cup on a saucer**, **the loading dock door in the back**. No police signs, flags or badges: this is the lobby of the record company Lumen Sound.
```
[style block], wide shot of the small night lobby of a 1980s recording studio, a private security guard's desk with an open sign-in book, a stack of four small black-and-white CRT security monitors on the desk showing grainy corridors, a cold coffee cup on a saucer next to them, framed gold records and band posters on the wood-panelled walls, in the back of the room a heavy grey metal service door with a push bar, slightly ajar, rain and a dark alley visible through the gap, one green desk lamp, flickering fluorescent tube, empty room, no police, no flags, no readable text, 16:9
```

## 3. Screens: map and title

- **Path:** `frontend/public/assets/ui/<name>.jpg`, 1920×1080. Not wired in yet either.

### map: city map as a detective's evidence board
```
[style block], top-down view of a detective's cork evidence board covering a hand-drawn paper street map of a fictional rainy coastal city, harbor and piers on the bottom, pinned photographs, newspaper clippings, index cards and blank sticky notes, red string connecting pins, a coffee ring, desk lamp light from the top left, leave empty space on the right third, no readable text, 16:9
```

### menu: main menu background (black and white with one red accent)
References from the author: an ink-and-wash street with a lone figure walking away, and a black-and-white night city with a single red dress. The game shows this picture in black and white; the logo and the main button are red. Keep the centre and the top third calm and dark: the logo and the menu sit there. **Two variants, pick one:**

A, street (like the first reference):
```
black and white ink wash illustration, graphic novel noir, extreme contrast, heavy black shadows, splattered ink edges, a lone detective in a long trench coat and fedora walking away from the viewer down the middle of a wet empty street at night, 1987, tall old brick buildings on both sides, fire escapes, one street lamp, rain, light reflecting on the wet asphalt, fog at the far end of the street, the only colour in the whole image is one small red element: a red umbrella of a distant passer-by, empty dark sky in the upper third, no text, no logos, 16:9, 2560x1440
```

B, balcony (like the second reference):
```
black and white graphic novel noir, Sin City style high contrast, night, view from behind of a woman with short hair in a long red evening dress standing at the railing of a rooftop terrace, looking down at a rainy 1980s harbor city full of lit windows, wet stone tiles reflecting the lights, wrought-iron railing, the red dress is the only colour in the image, the figure small and off-centre to the right, large calm dark area in the upper half, no text, no logos, 16:9, 2560x1440
```

Path: `frontend/public/assets/ui/menu.jpg`. Until it exists, the menu uses the precinct lobby (`ui/title.jpg`) shown in black and white.

## 4. (Optional) Evidence items: 5 images

`frontend/public/assets/evidence/<id>.png`, square, 600×600, a single object on a dark background, shown as a photo in the case file.

- E1: `a paper sign-in sheet on a clipboard, handwritten names and times`
- E2: `a reel-to-reel tape in an evidence bag with a police tag`
- E3: `an old cassette tape with a handwritten label, in an evidence bag`
- E4: `an open accounting ledger with handwritten numbers, some crossed out`
- E5: `a monitor log sheet with times every 15 minutes and a coffee stain`

## Order of work

1. Characters (16 images). The game picks them up at once, so you can see the result right away.
2. 5 places, then the map and the title. Send them to me and I will wire them in, place the markers and change the interface colours to match the new style.
