# Watch Blokes Are Gonna Hate This

A 9:16 AI-influencer spot, about 17 s, for the Bell & Ross BR 05 Chrono Blue (steel). A made-up Australian bloke
talks into his phone's front camera in a beach house at golden hour. He shows the watch and then admits he isn't real.
Everything in it comes from Freefield apps: the person, the stills, the watch on his wrist, his voice and his lip sync.

An unofficial fan concept. It is not affiliated with or endorsed by Bell & Ross, and the video says so on screen.

## The reference, and what we keep

The reference clip is 12.75 s, 720x1280. A young woman talks into a selfie camera in her bedroom, gesturing
(a peace sign, open hands). It has three beats:

1. **Hook, a rivalry:** "Real influencers are going to hate this."
2. **Money, repeated:** "Two grand a month. Two grand a month."
3. **Reveal:** "And I'm not even a real person. This whole video is 100% AI."

We keep that structure, the selfie framing, the hand-held energy and the jump cuts. We change the person to a white
Australian man and make the middle beat about the watch.

## Script

| # | ~Time | Frame | He says (what LTX-2.5 hears) | Caption | Action |
|---|---|---|---|---|---|
| 1 | 0–2.5 s | selfie | "Watch blokes are gonna hate this." | Watch blokes are / gonna hate this. | smirks, leans into the lens, eyebrow up |
| 2 | 2.5–7 s | wrist to lens | "Bell and Ross, B R oh-five Chrono. Blue dial, full steel, hundred metres." | Bell & Ross / BR 05 Chrono. / Blue dial. Full steel. / 100 metres. | tilts the wrist so the blue dial flashes in the sun |
| 3 | 7–11.5 s | selfie, punched in | "Brands pay me two grand a month to wear this. Two grand a month, mate!" | Brands pay me / two grand a month / to wear this. / Two grand a month, mate! | shakes his head, laughs, free hand going |
| 4 | 11.5–15.5 s | selfie | "And I'm not even a real bloke. This whole video is a hundred percent AI." | And I'm not even / a real bloke. / This whole video is / 100% AI. | shrugs, grins, throws a shaka |
| 5 | 15.5–17.3 s | end card | two soft watch ticks | BELL & ROSS · BR 05 CHRONO BLUE · Real watch. Fake bloke. | the watch, cut out of its product photo, slow push |

The spoken lines spell "B R oh-five" and "a hundred percent" so the voice model reads them right. The captions spell
them for the eye. "Two grand a month" is his pay as an influencer, as in the reference, not the watch's price. The
real watch costs much more, so don't move the line onto the watch. The facts he says are on the dial in the product
photo: "Automatic Chronograph", "100 M".

A small line runs on top for the whole ad: *AI-generated · unofficial concept · not affiliated with Bell & Ross*.

## The bloke

He is a made-up person from `ai-influencer`, so his likeness isn't anyone's. These are the values it gets; the labels
are those in the studio's form:

| Field | Pick |
|---|---|
| Kind | Human |
| Gender | Man |
| Age | Adult (about 28) |
| Origin | European |
| Skin | Fair |
| Build | Athletic |
| Hair / Hair color | Short / Blonde |
| Eye color | Blue |
| Features | none |
| Facial hair | Stubble |
| Style | Casual |
| Scene | Studio (a clean reference for the next steps) |
| Aspect / Resolution | 9:16 / 2K |
| Extra direction | *He is a white Australian surfer type: sun-bleached, messy dirty-blonde hair, a light sun tan on fair skin, a few faint freckles across the nose, light stubble and an easy, cheeky grin. A plain white linen shirt with the sleeves rolled up and beige chino shorts. Bare wrists, no watch, no jewelry.* |

## Pipeline

| Step | Freefield app | In | Out |
|---|---|---|---|
| portrait | `ai-influencer` (FLUX 3 Klein) | the picks above | `1-portrait/` |
| stills | `character` x2 | the portrait plus a scene: selfie in the beach house; left wrist held up to the lens | `2-selfie/`, `2-wrist/` |
| watch | `try-on` x2 | each still plus the BR 05 product photo; "the clothing item is a wristwatch, on his left wrist…" | `3-selfie-watch/`, `3-wrist-watch/` |
| speak | `speak` x4 (LTX-2.5) | a still, the line, voice "Relaxed", the accent and action in the shot text, 9:16, 4–5 s | `4-line1/` … `4-line4/` |
| edit | `build.py` (ffmpeg) | the four clips plus the product photo | the ad |

`render-freefield.sh` holds every prompt. `speak` voices the line itself, with no separate TTS step. The accent comes
from the shot text: *"…a white Australian man in his late twenties with a broad, laid-back Australian accent…"*.

## Run it

All three ways need a Freefield backend that has the `image-flux3` and `video-ltx25` packs. `speak` needs a GPU with
**32 GB or more** (it peaked at 41.8 GB in the lab), so rent a 48 GB card.

### 1. Start a Freefield pod on RunPod

Do this once, on [Hugging Face](https://huggingface.co):

- Accept the licenses of
  [black-forest-labs/flux-3-image-klein-comfy](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy)
  and [Lightricks/LTX-2.5](https://huggingface.co/Lightricks/LTX-2.5).
- Make a **read** token.
- In RunPod, go to Settings → Secrets and save the token as `hf_token`.

Then:

1. Open the [Freefield template](https://console.runpod.io/deploy?template=p7g587ry3j&ref=4nye3bcy).
2. Pick a 48 GB GPU: an **L40S**, **A40** or **RTX A6000**, filtered to CUDA 13.0 or higher.
3. Edit the template's environment variables:
   - `FREEFIELD_PACKS` = `image-flux3,video-ltx25`
   - `HF_TOKEN` = `{{ RUNPOD_SECRET_hf_token }}`
4. Under Storage, **Add volume → Volume disk**, **100 GB** at `/workspace`. The two packs are 84 GB.
5. Deploy. Wait for the pod's Logs to print the studio link. Pulling the image and the models takes about 10 minutes.

When you're done, **Terminate** the pod so the bill stops.

### 2a. Let Claude drive it

Tell Claude the pod's ID, the part before `-3000` in `https://<pod id>-3000.proxy.runpod.net`. Claude then asks for
the gateway token in a secure form. The pod's log prints it as `FREEFIELD_TOKEN=…`. Never paste the token into the
chat. Claude then runs `render-freefield.sh` and `build.py` against the pod and sends you the video.

### 2b. Or run it yourself

From any machine with Node 22.6+, Python 3 with numpy and Pillow, and ffmpeg (your computer, or the pod's web
terminal), in a clone of this repo:

```sh
npm ci
# .env: the three lines the pod's log prints (COMFY_BASE_URL=https://<pod>-8000.proxy.runpod.net, FREEFIELD_TOKEN, FREEFIELD_BACKEND_NAME)
cd productions/aussie-watch-ugc
CHECK=1 bash render-freefield.sh br05.png work              # checks every value, no GPU used
bash render-freefield.sh br05.png work                      # ~15 min on an L40S
python3 build.py work out/watch-blokes.mp4 --watch br05.png
```

`br05.png` is a product photo of the BR 05 Chrono Blue on white. Use the one from the brand's product page; it is
not in this repo. Before you spend GPU time on the video, look at `work/3-*-watch/`. If the watch isn't right, delete
that folder and run again with another seed, e.g. `SEED_SELFIE=77 bash render-freefield.sh br05.png work watch`.

### 2c. Or click through the studio

Open the studio link from the pod's log. Copy the prompts from `render-freefield.sh` into **AI Influencer**, then
**Character**, **Try-on** and **Speak**, in that order. Then cut the clips with `build.py`, or in CapCut.

### 3. Or on a machine without a GPU

This is the version made in this session, on 4 CPU cores with AMX, 15 GB of RAM and no GPU. LTX-2.5 (22B) can't run
there, and no Hugging Face token was used, so the gated FLUX 3 Klein was out too. The ad becomes a voice-over cut:
four stills from Freefield's ungated `z-image`, the real watch put on each, a 2.5D camera move on every still from
Freefield's `depth-map`, MuseTalk lip sync on the selfie, and the edit, sound and end card made in code. His mouth
and jaw move with the words; his head stays still apart from the camera's sway.

| Step | GPU version | CPU version |
|---|---|---|
| The bloke and the b-roll | `ai-influencer`, `character` | Freefield **`z-image`** (Z-Image Turbo), 768x1280, 8 steps: about 14 min an image in bf16. Four shots: selfie, wrist, still life, walk to the surf |
| Watch on the wrist | `try-on` | `put_watch.py`: the real BR 05 cut from its product photo, scaled, turned, foreshortened and lit to each shot |
| Camera | `speak` | Freefield **`depth-map`** (MoGe-2, `map=depth`) on each 720x1280 shot, then a dolly, push or slide with parallax |
| Voice | `speak` (LTX-2.5) | Fish Audio TTS, voice "Laidback Australian Youth" (s3-pro), 268 credits for the four lines |
| Lip sync | `speak` | `lipsync.py`: MuseTalk 1.5 on the selfie still, lines 1, 3 and 4 (line 2 plays over the watch shots), about 0.57 s a frame in bf16 |
| Edit | `build.py` | `render_ad.py`: see below |

`render_ad.py` cuts the four lines tight and lays the shots on them: the selfie on line 1, the wrist then the
still life on line 2, the surf walk then a punched-in selfie on line 3, the selfie on line 4. Every cut is a whip
with a punch-in. Each still gets a hand-held sway, a warm grade with a light leak, vignette and grain. Captions come in
word by word with the spoken word in blue. On "AI" the picture glitches into the end card: the watch on deep blue, a
light sweep, "BELL & ROSS / BR 05 CHRONO BLUE / Real watch. Fake bloke." The sound is made in code too: a lo-fi house
bed ducked under the voice, the sea, whooshes on the cuts, a glitch hit, three ticks and a chord on the end card, two-pass
loudnorm to -14 LUFS. It uses `work/lipsync/lineN.mp4` for the selfie shots where they exist.

```sh
# backend on CPU (ComfyUI computes in fp32 on CPUs by default; on an AMX CPU, bf16 is ~30x faster:
# allow it in comfy/model_management.py, should_use_bf16, for the CPU device)
python tools/local_backend.py setup ~/freefield-comfy
python tools/local_backend.py download ~/freefield-comfy image && python tools/local_backend.py download ~/freefield-comfy upscale
python tools/local_backend.py serve ~/freefield-comfy -- --cpu --bf16-unet --bf16-text-enc --bf16-vae

# the four shots (prompts below)
npm run app -- z-image --set width=768 --set height=1280 --set steps=8 --set seed=2811 --set prompt="…" --out ff/hero

# the real watch on each, then crop 768 -> 720 wide (x 24..744)
python3 put_watch.py hero.png br05.png hero-w.png  --at 407,1132 --width 108 --angle 39
python3 put_watch.py wrist.png br05.png wrist-w.png --at 355,720 --width 152 --angle -68
python3 put_watch.py still.png br05.png still-w.png --at 386,742 --width 268 --angle -85 --squash 0.95 --warm 0.6

# a depth map of each 720x1280 shot, saved as work/shots/<name>_depth.png
npm run app -- depth-map --file image=work/shots/hero.png --set map=depth --out ff/hero_depth

# work/shots/{hero,wrist,still,surf}.png + _depth.png, work/vo/line1..4.wav
python render_ad.py work out/watch-blokes-final.mp4 --watch br05.png     # numpy, opencv-python, Pillow, ffmpeg
# lip sync, from a MuseTalk checkout with its models (see lipsync.py); then copy the clips to work/lipsync/
python lipsync.py work/shots/hero.png work/vo/line1.wav ls_line1.mp4 --face 211,335,531,745   # and line3, line4
python render_ad.py work out/watch-blokes-brand-talking.mp4 --watch br05.png --brand
```

`--brand` makes the clean cut: no label on top, and a black end card with the wordmark spaced wide, a hairline and
"BR 05 CHRONO BLUE", without "Real watch. Fake bloke." or the unofficial-concept line.

Look at each composite before the edit. Leftovers of the generated watch (an old crown or pusher) need a patch: one
was painted out of the still life with OpenCV's inpainting. The sky in the still life's depth map came out nearer than
the sea, so it was set to the far plane to keep the horizon from tearing.

The prompts, 768x1280, 8 steps:

- **Selfie, seed 2811:** *Vertical smartphone selfie photo taken with the front camera at arm's length. A white
  Australian man, about 28, sun-bleached messy dirty-blonde surfer hair, light sun tan on fair skin, a few faint
  freckles, light stubble, blue eyes, an easy cheeky grin with lips closed, looking straight into the lens, head and
  shoulders centered in the upper half of the frame. Plain white linen shirt, top buttons open. His left hand is raised
  beside his chest showing a steel chronograph wristwatch with a rounded square case and a blue sunburst dial on a
  steel bracelet. Behind him a bright Australian beach-house living room at golden hour: white-washed timber walls, a
  rattan armchair, a surfboard leaning on the wall, big open windows with the ocean. Warm low sunlight on his face.
  Candid phone photo, slight wide angle, natural skin texture with pores, sharp focus on the face.*
- **Wrist, seed 62:** *Close-up vertical smartphone photo: a tanned man's left forearm held up close to the phone
  camera, the back of the wrist facing the lens and filling the middle of the frame, wearing a steel chronograph
  wristwatch with a rounded square case and a blue sunburst dial on an integrated steel bracelet, the dial sharp and
  facing the camera. White linen shirt sleeve rolled up, light sun-bleached arm hair. Behind, softly out of focus: a
  bright beach-house living room at golden hour, white timber walls and big windows with the ocean. Warm low sunlight
  from the side, candid phone photo, shallow depth of field, natural skin texture.*
- **Still life, seed 88:** *Vertical close-up smartphone photo of a steel chronograph wristwatch with a rounded square
  case, four screws on the bezel and a blue sunburst dial on an integrated steel bracelet, lying flat on a weathered
  grey timber deck railing at golden hour, dial facing up toward the camera, a pair of tortoiseshell sunglasses beside
  it. The ocean and a beach softly blurred behind, warm low sunlight with long shadows, shallow depth of field, a
  premium lifestyle product photo.*
- **Surf, seed 77:** *Vertical smartphone photo from behind and slightly to the side: a man with sun-bleached messy
  dirty-blonde hair in a white linen shirt with rolled sleeves walks barefoot down a sandy track through beach grass
  towards the ocean at golden hour, a white surfboard under his right arm, a steel wristwatch on his left wrist
  catching the light. Warm low sun with a soft lens flare, waves and the sea glowing behind, candid phone photo,
  natural colors, slight motion.* (His watch is too small here to swap.)

## Rights and disclosure

- The person is made up, by `ai-influencer`. Freefield's `speak` and `try-on` notes ask for footage of yourself,
  fictional characters, or people who agreed to it.
- The watch and its name belong to Bell & Ross. The product photo is used only as a reference input. It isn't
  committed here.
- The ad says it is AI twice: the line "this whole video is a hundred percent AI" and the note on top. The `--brand`
  cut drops the note and keeps the line. Most platforms also want their AI label switched on for a realistic made-up
  person.
- The `--brand` cut looks like the brand's own ad. Running it as one, or in paid placements, needs Bell & Ross's
  approval.
