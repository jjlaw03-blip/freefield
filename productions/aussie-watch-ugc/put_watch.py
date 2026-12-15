#!/usr/bin/env python3
"""Puts the real watch, cut out of its product photo on white, onto a wrist in a generated image.

    python3 put_watch.py <image> <product photo> <out.png> --at x,y --width px --angle deg [--squash 1.0] [--warm 1.0]

--at is where the centre of the dial goes, --width the case's width there, --angle the turn of the watch's 12 o'clock
from straight up, clockwise. --squash below 1 flattens it vertically after the turn, for a watch lying on a surface
seen from above at an angle (0.7 is about 45 degrees). The cut-out gets the scene's warm light, a little grain and a soft contact shadow, so it
sits in the photo instead of on it. For a local edit where Freefield's `try-on` (FLUX 3 Klein) can't run.
"""
import argparse

import numpy as np
from PIL import Image, ImageFilter


def cutout(photo: str) -> Image.Image:
    im = Image.open(photo).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    white = (a.min(2) > 232) & (np.ptp(a, 2) < 18)
    h, w = white.shape
    bg = np.zeros_like(white)
    stack = [(y, x) for y in range(h) for x in (0, w - 1)] + [(y, x) for x in range(w) for y in (0, h - 1)]
    while stack:
        y, x = stack.pop()
        if 0 <= y < h and 0 <= x < w and white[y, x] and not bg[y, x]:
            bg[y, x] = True
            stack += [(y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)]
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))
    im.putalpha(alpha)
    return im


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("image")
    p.add_argument("photo")
    p.add_argument("out")
    p.add_argument("--at", required=True)
    p.add_argument("--width", type=float, required=True)
    p.add_argument("--angle", type=float, default=0)
    p.add_argument("--squash", type=float, default=1.0)
    p.add_argument("--warm", type=float, default=1.0)
    a = p.parse_args()

    scene = Image.open(a.image).convert("RGBA")
    watch = cutout(a.photo)
    alpha = np.asarray(watch.getchannel("A")) > 128
    rows = alpha.sum(1)
    case_rows = np.flatnonzero(rows > rows.max() * 0.8)              # the case: the widest band of the cut-out
    cy = (case_rows[0] + case_rows[-1]) / 2
    cols = np.flatnonzero(alpha[int(cy)])
    case_w = (cols[-1] - cols[0]) * 0.93                              # less the crown
    cx = cols[0] + case_w / 2

    s = a.width / case_w
    watch = watch.resize((round(watch.width * s), round(watch.height * s)), Image.LANCZOS)
    cx, cy = cx * s, cy * s

    # the scene's light: warmer, a little darker towards the lower left, and its grain
    px = np.asarray(watch).astype(np.float32)
    yy, xx = np.mgrid[0 : watch.height, 0 : watch.width]
    shade = 1 - 0.14 * np.clip((yy / watch.height + (1 - xx / watch.width)) / 2, 0, 1)
    tint = np.array([1.0, 0.93, 0.80]) ** a.warm
    px[..., :3] = px[..., :3] * tint * shade[..., None] * 1.06 + np.random.default_rng(1).normal(0, 3, px[..., :3].shape)
    watch = Image.fromarray(np.clip(px, 0, 255).astype(np.uint8), "RGBA")

    # turn it about the dial's centre
    pad = int(max(watch.size))
    canvas = Image.new("RGBA", (watch.width + 2 * pad, watch.height + 2 * pad))
    canvas.alpha_composite(watch, (pad, pad))
    canvas = canvas.rotate(-a.angle, resample=Image.BICUBIC, center=(cx + pad, cy + pad))
    ccy = cy + pad
    if a.squash != 1:
        canvas = canvas.resize((canvas.width, round(canvas.height * a.squash)), Image.LANCZOS)
        ccy *= a.squash
    x, y = map(float, a.at.split(","))
    ox, oy = round(x - cx - pad), round(y - ccy)

    shadow = Image.new("RGBA", canvas.size, (20, 10, 5, 0))
    shadow.putalpha(canvas.getchannel("A").point(lambda v: v * 0.45).filter(ImageFilter.GaussianBlur(6)))
    scene.alpha_composite(shadow, (ox + 4, oy + 6))
    scene.alpha_composite(canvas, (ox, oy))
    scene.convert("RGB").save(a.out)
    print(f"wrote {a.out}: case {a.width:.0f} px at {x:.0f},{y:.0f}, turned {a.angle:.0f}°, squash {a.squash:g}")


if __name__ == "__main__":
    main()
