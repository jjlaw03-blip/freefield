#!/usr/bin/env bash
# Renders every shot of "Watch Blokes Are Gonna Hate This" on a Freefield backend, app by app:
#
#   portrait  ai-influencer   the made-up Aussie bloke, 9:16
#   stills    character x2    him in a beach house at golden hour: a selfie frame and a wrist-to-lens frame
#   watch     try-on x2       the BR 05 Chrono Blue from your product photo onto his left wrist, in both frames
#   speak     speak x4        each still says its line: LTX-2.5 makes the voice, lip sync and motion in one pass
#
# Needs a Freefield backend with the image-flux3 and video-ltx25 packs (a GPU with 32 GB or more for `speak`),
# and COMFY_BASE_URL and FREEFIELD_TOKEN in the repo's .env or the environment: see SCRIPT.md, "Run it".
#
#   bash render-freefield.sh <watch photo> <work dir> [step ...]
#
# Steps run in the order above; name some to run only those. A shot already in the work dir is kept: delete it to
# render it again, or change its seed (SEED_PORTRAIT, SEED_SELFIE, SEED_WRIST, SEED_LINE1 … SEED_LINE4).
# CHECK=1 checks every value against the app manifests without a GPU (it points the CLI at a closed port).
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
repo=$(cd "$here/../.." && pwd)
[ $# -ge 2 ] || { sed -n 2,17p "$0" | sed 's/^# \{0,1\}//'; exit 2; }
watch=$(realpath "$1"); work=$(realpath -m "$2"); shift 2
steps=${*:-portrait stills watch speak}
mkdir -p "$work"

if [ "${CHECK:-}" = 1 ]; then export COMFY_BASE_URL=http://127.0.0.1:9 FREEFIELD_TOKEN=check; fi

# --- the character -------------------------------------------------------------------------------------------------
BLOKE_DETAILS="He is a white Australian surfer type: sun-bleached, messy dirty-blonde hair, a light sun tan on fair \
skin, a few faint freckles across the nose, light stubble and an easy, cheeky grin. A plain white linen shirt with \
the sleeves rolled up and beige chino shorts. Bare wrists, no watch, no jewelry."

ROOM="a bright Australian beach-house living room at golden hour behind him: white-washed timber walls, a rattan \
armchair, a surfboard leaning on the wall and big open windows onto the ocean. Warm low sunlight on his face, the \
slight wide angle of a phone's front camera, a candid phone photo with natural skin texture"

SELFIE_SCENE="filming a selfie video for social media: his right arm holds the phone at arm's length, out of frame, \
framed from the chest up in a vertical phone frame, his left hand raised loosely at chest height with the back of the \
wrist toward the camera, $ROOM"

WRIST_SCENE="filming a selfie video for social media, holding his left forearm up close to the phone camera so his \
bare wrist sits sharp in the lower half of the vertical frame, his grinning face just behind it and slightly soft, \
$ROOM"

WATCH_FIT="The clothing item is a wristwatch: put it on his left wrist with the dial facing the camera, at the true \
size of a 42 mm watch on a man's wrist. Keep its rounded-square steel case with four screws, the blue sunray dial, \
the two silver-framed sub-dials, the date window and the integrated steel bracelet exactly as in its photo."

# --- the lines (what LTX-2.5 hears; the captions in build.py spell them for the eye) -------------------------------
SPEAK_SCENE="Vertical selfie video shot on a phone held at arm's length, slight natural handheld shake, warm \
golden-hour sunlight, a beach-house living room with the ocean behind him. A white Australian man in his late \
twenties with a broad, laid-back Australian accent"
LINE1="Watch blokes are gonna hate this."
ACT1="smirks and leans toward the lens, raising one eyebrow"
LINE2="Bell and Ross, B R oh-five Chrono. Blue dial, full steel, hundred metres."
ACT2="holds his wrist up to the lens and tilts it so the blue dial flashes in the sun"
LINE3="Brands pay me two grand a month to wear this. Two grand a month, mate!"
ACT3="shakes his head in disbelief and laughs, gesturing with his free hand"
LINE4="And I'm not even a real bloke. This whole video is a hundred percent AI."
ACT4="shrugs, grins and throws a shaka sign with his free hand"
VOICE="a relaxed voice with a slight smile"

# --- helpers -------------------------------------------------------------------------------------------------------
first() { local f; f=$(find "$1" -maxdepth 1 -type f 2>/dev/null | sort | head -1); [ -n "$f" ] && echo "$f"; }

# run <shot dir> <app> <cli args…>: renders the shot unless it is there, then prints its file
run() {
  local dir=$1 app=$2 f; shift 2
  if [ "${CHECK:-}" != 1 ] && f=$(first "$dir"); then echo "  have  ${f#"$work"/}" >&2; echo "$f"; return; fi
  echo "  run   freefield $app → ${dir#"$work"/}" >&2
  if [ "${CHECK:-}" = 1 ]; then
    local log; log=$(cd "$repo" && npm run --silent app -- "$app" "$@" --out "$dir" 2>&1 || true)
    if grep -q "is not one of the options\|expected\|required\|must be" <<<"$log"; then echo "$log" >&2; exit 1; fi
    echo "        values ok" >&2; echo "$watch"; return
  fi
  mkdir -p "$dir"
  (cd "$repo" && npm run --silent app -- "$app" "$@" --out "$dir") >&2
  first "$dir" || { echo "freefield $app saved nothing in $dir" >&2; exit 1; }
}
want() { [[ " $steps " == *" $1 "* ]]; }
need() { [ -f "$1" ] || [ "${CHECK:-}" = 1 ] || { echo "missing $1: run the step before" >&2; exit 1; }; }

# --- steps ---------------------------------------------------------------------------------------------------------
if want portrait; then
  echo "portrait" >&2
  run "$work/1-portrait" ai-influencer \
    --set kind="an ordinary, believable person" --set gender="A man" --set age=" aged around 28" \
    --set origin=" of European descent" --set skin="Fair skin." --set build="Athletic build." \
    --set hair="Short hair." --set haircolor="Blonde hair." --set eyecolor="Blue eyes." --set feature='[]' \
    --set facialhair="Stubble." --set style="Wearing casual everyday clothes." \
    --set scene="Standing in a plain light-gray photo studio, full body, soft even light." \
    --set details="$BLOKE_DETAILS" --set aspect=9:16 --set resolution=2 \
    --set seed="${SEED_PORTRAIT:-2811}" >/dev/null
fi
portrait=$(first "$work/1-portrait" || true)

if want stills; then
  echo "stills" >&2; need "$portrait"
  run "$work/2-selfie" character --file reference="${portrait:-$watch}" --set scene="$SELFIE_SCENE" \
    --set steps=20 --set seed="${SEED_SELFIE:-61}" >/dev/null
  run "$work/2-wrist" character --file reference="${portrait:-$watch}" --set scene="$WRIST_SCENE" \
    --set steps=20 --set seed="${SEED_WRIST:-62}" >/dev/null
fi
selfie=$(first "$work/2-selfie" || true); wrist=$(first "$work/2-wrist" || true)

if want watch; then
  echo "watch" >&2; need "$selfie"; need "$wrist"
  run "$work/3-selfie-watch" try-on --file image="${selfie:-$watch}" --file image2="$watch" \
    --set details="$WATCH_FIT" --set steps=20 --set seed="${SEED_SELFIE:-61}" >/dev/null
  run "$work/3-wrist-watch" try-on --file image="${wrist:-$watch}" --file image2="$watch" \
    --set details="$WATCH_FIT It is large in the frame, sharp, and catches the warm sunlight." \
    --set steps=20 --set seed="${SEED_WRIST:-62}" >/dev/null
fi
selfie_w=$(first "$work/3-selfie-watch" || true); wrist_w=$(first "$work/3-wrist-watch" || true)

if want speak; then
  echo "speak" >&2; need "$selfie_w"; need "$wrist_w"
  say() {  # say <n> <still> <seconds> <line> <action>
    run "$work/4-line$1" speak --file image="${2:-$watch}" --set line="$4" --set voice="$VOICE" \
      --set scene="$SPEAK_SCENE $5" --set duration="$3" --set aspect="9:16 (Portrait Widescreen)" \
      --set seed="$(eval echo "\${SEED_LINE$1:-$((400 + $1))}")" >/dev/null
  }
  say 1 "$selfie_w" 4 "$LINE1" "$ACT1"
  say 2 "$wrist_w" 5 "$LINE2" "$ACT2"
  say 3 "$selfie_w" 5 "$LINE3" "$ACT3"
  say 4 "$selfie_w" 5 "$LINE4" "$ACT4"
fi

echo "done: $work" >&2
[ "${CHECK:-}" = 1 ] || echo "next: python3 $here/build.py $work out/watch-blokes.mp4 --watch <watch photo>" >&2
