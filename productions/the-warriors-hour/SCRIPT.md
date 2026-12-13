# THE WARRIOR'S HOUR

An unofficial spec ad, an Avatar-inspired fan concept: a tribal alien warrior fights a war on a jungle moon, and the
ad sells the Bell & Ross BR 05 Chrono Blue. It is not affiliated with or endorsed by Bell & Ross, Disney, 20th
Century Studios or Lightstorm. Any commercial use needs rights from all of them.

**Format:** 32 s, 16:9, 1280×720, 24 fps · **Tone:** war epic, night battle to dawn victory · **Product:** Bell & Ross
BR 05 Chrono Blue Steel (BR05C-BU-ST/SST)

## Research

### The world (Avatar, 2009 → *Fire and Ash*, December 2025)

- **The war.** The RDA ("Sky People") come to Pandora with gunships, AMP mech suits and fire. In *Fire and Ash*, the
  recombinant Colonel Quaritch allies with **Varang** and the **Mangkwan, the Ash People**, a volcanic clan that turned
  to fire after an eruption destroyed their Hometree. The Sully family fights both, and Varang is still at large when
  the film ends.
- **What we take from it:** a bioluminescent night jungle (cyan and violet), a winged war mount, war paint, bows
  against gunships, and the invaders who come "from the sky". The Na'vi themselves and Pandora's landmarks (floating
  mountains, the gas giant) stay out: they are the film's own designs, and the image models refuse them as such.
- **Na'vi language (Paul Frommer):** *Oel ngati kameie*, "I see you". We use it as the closing line.

### The watch (Bell & Ross BR 05 Chrono Blue Steel)

- 42 mm square steel case with a round bezel and four screws, the BR "circle in a square", taken from aircraft
  cockpit instruments. Integrated steel bracelet.
- Sunray blue dial, two contrasting sub-dials (30-minute counter at 3 o'clock, small seconds at 9 o'clock), date at
  4:30, Super-LumiNova numerals and indices.
- Swiss automatic chronograph, 28,800 vph, about 42 h of power reserve, water-resistant to 100 m. Retailer listings
  give the calibre as BR-CAL.301 or BR-CAL.321: check Bell & Ross before printing a calibre name.
- Brand story: Bell & Ross makes instruments for professionals: pilots, divers, bomb disposal units. A chronograph
  that times a counter-attack fits that story.

### Creative idea

War is decided in seconds. The Sky People bring machines; the warrior brings timing. The chronograph starts on the
first shot of the counter-attack and stops at dawn. **Line: "Built for the hour that decides everything."**

## Shot list and voiceover

| # | Time | Picture | Voiceover (V.O., deep, gravelly, slow) | Sound |
|---|---|---|---|---|
| 1 | 0–5 s | **THE INVASION.** Night. Twin-rotor gunships sweep searchlights over a glowing alien jungle. Smoke, embers. In the ferns the warrior crouches, his quill crest glowing. Slow push-in. | "They came from the sky… with machines, and fire." | Low drone, distant rotors, first war drum |
| 2 | 5–10 s | **SYNCHRONIZE.** Macro on the warrior's bronze striped wrist: the BR 05, rain on the crystal, jungle light in the dial. Thumb presses the pusher; the seconds hand starts. | "But a warrior keeps his own time." | The chronograph *click*, then the ticking takes over the beat |
| 3 | 10–15 s | **THE DRAW.** The warrior draws a huge bow, arrow at the cheek, amber eyes locked, the watch on his bow arm. Fire and smoke behind him. | "Every breath. Every heartbeat." | Bowstring creak, drums double |
| 4 | 15–20 s | **THE STRIKE.** On a winged mount the warrior dives past a burning gunship over the glowing canopy. | "Every second… counts." | Drums at full, impact, ticking |
| 5 | 20–25 s | **THE HOUR IS OURS.** Dawn. On a cliff above the jungle the warrior raises his wrist and reads the watch. Smoke rises from the jungle below. | "When the hour comes… be ready." | Drums stop; a single held chord |
| 6 | 25–32 s | **END CARD.** The BR 05 Chrono Blue on deep blue. BELL & ROSS · BR 05 CHRONO · "Built for the hour that decides everything." · *Oel ngati kameie.* | "Bell and Ross. B-R zero five chrono. Built for the hour that decides everything." | Final tick, chord fades |

## How it was made

Freefield's apps run open-weights models in ComfyUI on a GPU, and this session had no GPU (no Modal, RunPod or local
card). So each shot follows Freefield's **Cinema Studio Video** recipe (a cinematic still, then image-to-video with a
camera move), and the models ran on fal.ai through Composio:

- **Stills:** Seedream 5.0 Lite, text-to-image. Seedream (Lite and Pro) and GPT Image refused every prompt for a
  blue-skinned, braided Na'vi-like warrior and any prompt with Pandora's floating mountains, and it was the blue
  skin that tipped them. So the warrior is an original species, keeping the reference's war paint, amber eyes,
  pointed ears and tribal armor: **deep bronze-copper skin with darker stripes, a crest of glowing cyan quills,
  white war paint slashes, a carved bone collar over bark-and-leather armor.**
- **Motion:** Wan 2.2 A14B image-to-video, 720p, 81 frames at 16 fps (open weights, the same family as Freefield's
  `effects` and `camera-moves` apps) for shots 1, 2 and 5. Wan's output safety checker refused shot 3 (the drawn
  bow, twice) and shot 4 (the dive past the burning gunship), so those two are the stills moved by `stillmotion.py`:
  a push-in, camera shake, flickering firelight and drifting embers.
- **Voice:** Fish Audio TTS, voice "Adrian", model s3-pro. **Score:** drums, drone and watch ticks synthesized in
  `score.py`. **End card:** `endcard.py` cuts the watch out of the Bell & Ross product photo. **Edit:** ffmpeg
  (`build.sh`).
- **Cost:** about $3.50 on fal.ai through the Composio wallet (the failed jobs were billed too), and 394 Fish Audio
  credits.

## Make it again

```sh
python score.py work/score.wav
python endcard.py <BR 05 product photo on white> work/endcard
python stillmotion.py kf3_bow.jpg work/shots/s3.mp4 --focus 0.62,0.36 --zoom 1.14 --shake 1.2 --embers 70 \
  --ember-speed 0.9 --ember-dir=-0.5,-1 --fire 0.42,0.6
python stillmotion.py kf4_strike.jpg work/shots/s4.mp4 --focus 0.3,0.45 --zoom 1.22 --shake 7 --embers 90 \
  --ember-speed 3.2 --ember-dir=1,0.35 --fire 0.6,0.35
# work/shots/s1, s2, s5.mp4 from Wan 2.2, work/vo/vo1.mp3 (line 1) and vo2.mp3 (lines 2-6) from Fish Audio
bash build.sh work out/the-warriors-hour.mp4
```

The video, the stills and the product photo stay out of git (`out/` is ignored): they carry Bell & Ross's product
photo and trademarks. To make the shots on Freefield itself with a GPU, `render-freefield.sh` runs each one through
`cinema-video` (FLUX 3 Klein still → LTX-2.5 with sound).
