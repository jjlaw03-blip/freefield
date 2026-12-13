#!/usr/bin/env bash
# Renders the five shots of THE WARRIOR'S HOUR with Freefield's own Cinema Studio Video app (FLUX 3 Image Klein still,
# then LTX-2.5 image-to-video with sound) on your GPU: Modal, RunPod, Vast.ai or your own card (see the README).
#
#   cd <freefield checkout> && bash productions/the-warriors-hour/render-freefield.sh [out dir]
#
# Then put the clips in <work dir>/shots/s1.mp4 … s5.mp4 and run build.sh. The prompts are the ones the fal.ai cut
# used, with the camera move picked from Cinema Studio's list instead of written into the scene.
set -euo pipefail
OUT="${1:-out/the-warriors-hour}"
mkdir -p "$OUT"

WARRIOR="a tall lean alien warrior with deep bronze-copper skin and darker stripes along the arms, a crest of glowing cyan quills running over his head like a mohawk, white war paint slashes across the face, amber eyes, pointed ears, a carved bone collar over bark-and-leather armor"
WATCH="a stainless steel chronograph wristwatch with a square brushed-steel case, a round polished bezel with four screws, a sunburst blue dial with two silver-ringed sub-dials and an integrated steel bracelet"

shot() { # id, scene, moves (JSON list of Cinema Studio move values), lighting, palette
  npm run app -- cinema-video --out "$OUT/$1" \
    --set prompt="$2" \
    --set moves="$3" \
    --set genre=" from a science-fiction film" \
    --set tempo=" Calm pacing: slow, unhurried movement in one long take." \
    --set lighting="$4" \
    --set palette="$5" \
    --set duration=5
}

shot s1 "Night in a towering alien jungle of giant twisted trees hung with glowing vines and bioluminescent cyan and violet plants. Twin-rotor aircraft hover above the canopy, their white searchlights sweeping through smoke and orange embers. In the foreground $WARRIOR crouches low in the glowing ferns and turns his head toward the lights" \
  '["slowly dollies in toward the subject"]' "low-key lighting, mostly shadow, one small key light" "teal shadows and warm orange skin tones"
shot s2 "Macro close-up of the warrior's bronze-copper striped wrist wearing $WATCH. His thumb presses the chronograph pusher and the seconds hand starts to sweep. Rain on the crystal, a searchlight and fire blurred behind" \
  '["arcs right around the subject"]' "low-key lighting, mostly shadow, one small key light" "cold blue and steel-gray tones"
shot s3 "$WARRIOR draws a large carved bow, arrow at his cheek, eyes locked on a target, the steel watch with a blue dial on his wrist. Firelight and smoke behind him" \
  '["slowly dollies in toward the subject"]' "a strong light behind the subject, a glowing rim and flare" "teal shadows and warm orange skin tones"
shot s4 "The warrior rides a large winged flying creature with striped red-and-teal wings, diving past a twin-rotor aircraft that trails fire and smoke over a glowing alien jungle" \
  '["tracks alongside the subject, moving sideways with them"]' "a strong light behind the subject, a glowing rim and flare" "teal shadows and warm orange skin tones"
shot s5 "Dawn after the battle. $WARRIOR stands on a mossy cliff above an endless alien jungle where thin columns of smoke rise, and raises his forearm to read the steel watch on his wrist" \
  '["cranes up and back, rising over the scene"]' "a strong light behind the subject, a glowing rim and flare" "warm amber and brown tones"
