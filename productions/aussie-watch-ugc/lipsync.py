#!/usr/bin/env python3
"""Lip-syncs a still portrait to a voice line with MuseTalk 1.5, on CPU, for machines that can't run Freefield's
`speak` (LTX-2.5 needs a 32 GB GPU). Only the mouth and jaw move. Save the clips as work/lipsync/line1.mp4 … and
render_ad.py uses them for the selfie shots. Not yet run end to end: the finished cut was made without it.

    python lipsync.py <portrait.png> <line.wav> <out.mp4> [--face x1,y1,x2,y2] [--fps 25]

Run it from a MuseTalk checkout (github.com/TMElyralab/MuseTalk) with its models in ./models: musetalkV15/unet.pth
and musetalk.json (TMElyralab/MuseTalk), sd-vae (stabilityai/sd-vae-ft-mse) and whisper (openai/whisper-tiny).
--face is MuseTalk's crop: the jaw's width, from as far above the nose as the chin is below it, down to the chin.
Without it, OpenCV's face detector guesses it. The portrait is a still, so its latents are encoded once and each
frame is one UNet pass and one VAE decode, in bfloat16 (fast on CPUs with AMX). The new lower face is blended back
with a feathered mask instead of MuseTalk's face-parsing model.
"""
import argparse
import subprocess
import sys
import time

import cv2
import numpy as np
import torch
from transformers import WhisperModel

sys.path.insert(0, ".")
from musetalk.utils.audio_processor import AudioProcessor  # noqa: E402
from musetalk.utils.utils import load_all_model  # noqa: E402

EXTRA_MARGIN = 10  # MuseTalk 1.5 crops this much below the chin


def guess_face(img: np.ndarray) -> tuple[int, int, int, int]:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    faces = det.detectMultiScale(gray, 1.1, 6, minSize=(120, 120))
    if len(faces) == 0:
        sys.exit("no face found: pass --face x1,y1,x2,y2")
    x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
    nose, chin = y + 0.58 * h, y + 1.02 * h
    return int(x + 0.02 * w), int(nose - (chin - nose)), int(x + 0.98 * w), int(chin)


def blend_mask(w: int, h: int) -> np.ndarray:
    """Soft mask over the lower face: from just under the eyes to the chin, the jaw's width."""
    m = np.zeros((h, w), np.float32)
    cv2.ellipse(m, (w // 2, int(h * 0.74)), (int(w * 0.42), int(h * 0.30)), 0, 0, 360, 1.0, -1)
    m[: int(h * 0.50)] = 0
    k = max(3, int(min(w, h) * 0.10) | 1)
    return cv2.GaussianBlur(m, (k, k), 0)[..., None]


@torch.no_grad()
def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("audio")
    p.add_argument("out")
    p.add_argument("--face")
    p.add_argument("--fps", type=int, default=25)
    p.add_argument("--batch", type=int, default=8)
    a = p.parse_args()

    torch.set_num_threads(max(1, torch.get_num_threads()))
    dtype = torch.bfloat16
    frame = cv2.imread(a.image)
    x1, y1, x2, y2 = map(int, a.face.split(",")) if a.face else guess_face(frame)
    y2 = min(y2 + EXTRA_MARGIN, frame.shape[0])
    print(f"face crop {x1},{y1},{x2},{y2} ({x2 - x1}x{y2 - y1})")

    vae, unet, pe = load_all_model(unet_model_path="models/musetalkV15/unet.pth", vae_type="sd-vae",
                                   unet_config="models/musetalkV15/musetalk.json", device=torch.device("cpu"))
    unet.model = unet.model.to(dtype).eval()
    vae.vae = vae.vae.to(dtype).eval()
    pe = pe.to(dtype)
    whisper = WhisperModel.from_pretrained("models/whisper").to(dtype).eval()
    audio = AudioProcessor(feature_extractor_path="models/whisper")

    feats, n = audio.get_audio_feature(a.audio)
    chunks = audio.get_whisper_chunk(feats, torch.device("cpu"), dtype, whisper, n, fps=a.fps,
                                     audio_padding_length_left=2, audio_padding_length_right=2)
    crop = cv2.resize(frame[y1:y2, x1:x2], (256, 256), interpolation=cv2.INTER_LANCZOS4)
    latents = vae.get_latents_for_unet(crop).to(dtype)               # [1, 8, 32, 32], once for a still
    mask = blend_mask(x2 - x1, y2 - y1)
    t = torch.tensor([0])

    H, W = frame.shape[:2]
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}",
                            "-r", str(a.fps), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
                            "-pix_fmt", "yuv420p", a.out], stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(0, len(chunks), a.batch):
        w = chunks[i:i + a.batch]
        pred = unet.model(latents.repeat(len(w), 1, 1, 1), t, encoder_hidden_states=pe(w)).sample
        for face in vae.decode_latents(pred):                          # BGR uint8, 256x256
            face = cv2.resize(face, (x2 - x1, y2 - y1), interpolation=cv2.INTER_CUBIC).astype(np.float32)
            out = frame.copy()
            region = out[y1:y2, x1:x2].astype(np.float32)
            out[y1:y2, x1:x2] = (face * mask + region * (1 - mask)).round().clip(0, 255).astype(np.uint8)
            enc.stdin.write(out.tobytes())
        done = min(i + a.batch, len(chunks))
        print(f"  {done}/{len(chunks)} frames, {(time.time() - t0) / done:.2f} s/frame", flush=True)
    enc.stdin.close()
    enc.wait()
    print(f"wrote {a.out}: {len(chunks)} frames at {a.fps} fps")


if __name__ == "__main__":
    main()
