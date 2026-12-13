"""Moves a still into a 5 s shot without a video model: a push-in toward a point, camera shake, firelight flicker
and drifting embers. Used for the two shots Wan 2.2's safety checker refused (the drawn bow, the dive past the burning
gunship), so they cost nothing and come out the same every run.

    python stillmotion.py still.jpg out.mp4 --focus 0.66,0.32 --zoom 1.12 [--shake 0] [--embers 70]
        [--ember-speed 1.0] [--ember-dir=-0.4,-1] [--fire 0.45,0.55] [--seconds 5]
"""

import argparse
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

p = argparse.ArgumentParser()
p.add_argument("still")
p.add_argument("out")
p.add_argument("--focus", default="0.5,0.5", help="point the camera pushes toward, as fractions of the frame")
p.add_argument("--zoom", type=float, default=1.1, help="zoom at the end of the shot (1 = the whole still)")
p.add_argument("--shake", type=float, default=0.0, help="camera shake in output pixels")
p.add_argument("--embers", type=int, default=60)
p.add_argument("--ember-speed", type=float, default=1.0)
p.add_argument("--ember-dir", default="-0.3,-1", help="direction the embers drift, x,y")
p.add_argument("--fire", default="", help="where the fire is, as fractions: its glow flickers there")
p.add_argument("--seconds", type=float, default=5.0)
a = p.parse_args()

W, H, FPS = 1280, 720, 24
n = int(round(a.seconds * FPS))
rng = np.random.default_rng(11)
src = Image.open(a.still).convert("RGB")
# Fill a 16:9 frame from the still.
sw, sh = src.size
if sw / sh > W / H:
    cw = round(sh * W / H)
    src = src.crop(((sw - cw) // 2, 0, (sw - cw) // 2 + cw, sh))
else:
    ch = round(sw * H / W)
    src = src.crop((0, (sh - ch) // 2, sw, (sh - ch) // 2 + ch))
sw, sh = src.size
fx, fy = (float(v) for v in a.focus.split(","))
dx, dy = (float(v) for v in a.ember_dir.split(","))
norm = (dx * dx + dy * dy) ** 0.5
dx, dy = dx / norm, dy / norm


def smooth_noise(count, scale):
    """Noise that changes slowly from frame to frame."""
    keys = rng.standard_normal(count // scale + 3)
    x = np.arange(count) / scale
    i = x.astype(int)
    t = x - i
    t = t * t * (3 - 2 * t)
    return keys[i] * (1 - t) + keys[i + 1] * t


shake_x, shake_y = smooth_noise(n, 3) * a.shake, smooth_noise(n, 3) * a.shake
flicker = smooth_noise(n, 2)

# Embers: born anywhere, drifting the same way with some wander, each with its own size and glow.
pos = rng.uniform(0, 1, (a.embers, 2)) * [W, H]
speed = rng.uniform(1.5, 5.0, a.embers) * a.ember_speed
size = rng.uniform(1.2, 3.6, a.embers)
phase = rng.uniform(0, 2 * np.pi, a.embers)

fire_mask = None
if a.fire:
    gx, gy = (float(v) for v in a.fire.split(","))
    yy, xx = np.mgrid[0:H, 0:W]
    fire_mask = np.exp(-(((xx - gx * W) / (W * 0.28)) ** 2 + ((yy - gy * H) / (H * 0.35)) ** 2))[..., None]

ff = subprocess.Popen(
    ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
     "-i", "-", "-c:v", "libx264", "-crf", "15", "-pix_fmt", "yuv420p", a.out],
    stdin=subprocess.PIPE,
)
for k in range(n):
    u = k / max(n - 1, 1)
    e = u * u * (3 - 2 * u) * 0.35 + u * 0.65  # mostly linear, eased at the start
    z = 1 + (a.zoom - 1) * e
    cw, ch = sw / z, sh / z
    cx = sw / 2 + (fx * sw - sw / 2) * (1 - 1 / z) / (1 - 1 / a.zoom if a.zoom != 1 else 1)
    cy = sh / 2 + (fy * sh - sh / 2) * (1 - 1 / z) / (1 - 1 / a.zoom if a.zoom != 1 else 1)
    cx += shake_x[k] * sw / W / z
    cy += shake_y[k] * sh / H / z
    cx = min(max(cx, cw / 2), sw - cw / 2)
    cy = min(max(cy, ch / 2), sh - ch / 2)
    frame = src.resize((W, H), Image.LANCZOS, box=(cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2))
    img = np.asarray(frame).astype(np.float32)

    # Firelight: the warm glow breathes.
    if fire_mask is not None:
        img += fire_mask * np.array([255, 120, 40], np.float32) * (0.10 + 0.06 * flicker[k])
    img *= 1 + 0.025 * flicker[k]

    # Embers.
    layer = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    pos[:, 0] += dx * speed + np.sin(phase + k * 0.15) * 0.8
    pos[:, 1] += dy * speed + np.cos(phase + k * 0.11) * 0.5
    pos[:, 0] %= W
    pos[:, 1] %= H
    for (x, y), r, ph, v in zip(pos, size, phase, speed):
        glow = 0.6 + 0.4 * np.sin(ph + k * 0.4)
        c = (int(255 * glow), int(150 * glow), int(50 * glow))
        if a.ember_speed > 1.5:  # fast: a streak along the drift
            d.line((x, y, x - dx * v * 2.5, y - dy * v * 2.5), fill=c, width=max(1, int(r)))
        else:
            d.ellipse((x - r, y - r, x + r, y + r), fill=c)
    halo = np.asarray(layer.filter(ImageFilter.GaussianBlur(3))).astype(np.float32)
    img += np.asarray(layer).astype(np.float32) + 1.6 * halo

    # Grain.
    img += rng.normal(0, 3.0, (H, W, 1)).astype(np.float32)
    ff.stdin.write(np.clip(img, 0, 255).astype(np.uint8).tobytes())
ff.stdin.close()
ff.wait()
print(a.out)
