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

## Rights and disclosure

- The person is made up, by `ai-influencer`. Freefield's `speak` and `try-on` notes ask for footage of yourself,
  fictional characters, or people who agreed to it.
- The watch and its name belong to Bell & Ross. The product photo is used only as a reference input. It isn't
  committed here.
- The ad says it is AI twice: the line "this whole video is a hundred percent AI" and the note on top. Keep both if
  you post it. Most platforms also want their AI label switched on.
