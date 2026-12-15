#!/usr/bin/env python3
"""The finished cut of "Watch Blokes Are Gonna Hate This", rendered frame by frame from Freefield stills.

    python render_ad.py <work dir> <out.mp4> --watch <product photo> [--font <ttf/otf>] [--preview]

The work dir holds 720x1280 stills with their depth maps from Freefield's depth-map app (MoGe-2), the four voice
lines, and optional lip-synced clips of the hero still:

    shots/hero.png  shots/hero_depth.png      the bloke, BR 05 on his wrist
    shots/wrist.png shots/wrist_depth.png     wrist close-up
    shots/still.png shots/still_depth.png     the watch on a deck rail
    shots/surf.png  shots/surf_depth.png      walking to the surf
    vo/line1.wav … vo/line4.wav
    lipsync/line1.mp4 …                       optional: the hero still lip-synced to each line, 25 fps

What it does, per frame: a 2.5D camera move on each still from its depth map (dolly, push, slide, parallax),
a hand-held phone sway on top, a warm golden-hour grade with film grain, vignette and light leaks, captions
that pop in phrase by phrase with the spoken word in the dial's blue, a glitch on "100% AI" for the reveal,
and an animated end card with a light sweep across the watch. The sound is built here too: the voice lines,
a soft lo-fi house bed ducked under the voice, ocean air, whooshes on the cuts, a glitch hit and watch ticks.
Needs numpy, OpenCV, Pillow and ffmpeg.
"""
import argparse
import json
import math
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SR = 720, 1280, 25, 48000
BLUE = (88, 172, 255)
CAPTIONS = [
    ["Watch blokes are", "gonna hate this."],
    ["Bell & Ross", "BR 05 Chrono.", "Blue dial.", "Full steel.", "100 metres."],
    ["Brands pay me", "two grand a month", "to wear this.", "Two grand", "a month, mate!"],
    ["And I'm not even", "a real bloke.", "This whole video", "is 100% AI."],
]
SPOKEN = {"BR": 4, "05": 7, "100": 9, "100%": 16, "&": 3, "I'm": 3}   # letters as heard, for word timing
FONTS = ["/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf", "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/Library/Fonts/Arial Bold.ttf",
         "C:/Windows/Fonts/arialbd.ttf"]
NOTE = "AI-generated  ·  unofficial concept  ·  not affiliated with Bell & Ross"
RNG = np.random.default_rng(7)


# ---------------------------------------------------------------- audio helpers
def load_wav(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def envelope_db(x: np.ndarray, hop: int) -> np.ndarray:
    n = len(x) // hop
    return 20 * np.log10(np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12))


def speech_span(x: np.ndarray) -> tuple[int, int]:
    hop = SR // 100
    db = envelope_db(x, hop)
    loud = np.flatnonzero(db > db.max() - 32)
    return max(0, loud[0] * hop - int(0.05 * SR)), min(len(x), (loud[-1] + 1) * hop + int(0.18 * SR))


def pauses(x: np.ndarray, min_len=0.10) -> list[tuple[float, float]]:
    """Quiet runs inside the speech, as (start, end) seconds."""
    hop = SR // 100
    db = envelope_db(x, hop)
    q = db < db.max() - 26
    out, i = [], 0
    while i < len(q):
        if q[i]:
            j = i
            while j < len(q) and q[j]:
                j += 1
            if (j - i) * 0.01 >= min_len and i > 0 and j < len(q):
                out.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    return out


def word_times(chunks: list[str], x: np.ndarray) -> list[tuple[int, str, float, float]]:
    """(chunk index, word, start, end) for every caption word: sentences are pinned to the longest pauses, words
    share their sentence's time by how long they are to say."""
    d = len(x) / SR
    words = [(ci, w) for ci, c in enumerate(chunks) for w in c.split()]
    ends = [k for k, (ci, w) in enumerate(words) if w[-1] in ".!?" and k < len(words) - 1]
    ps = sorted(pauses(x), key=lambda p: p[0] - p[1])[: len(ends)]
    ps = sorted(ps)
    bounds = [0.03] + [b for p in ps for b in p] + [d - 0.12]
    groups, k0 = [], 0
    for e in ends[: len(ps)]:
        groups.append(words[k0 : e + 1])
        k0 = e + 1
    groups.append(words[k0:])
    out = []
    for g, (a, b) in zip(groups, zip(bounds[0::2], bounds[1::2])):
        wts = np.array([SPOKEN.get(w.strip(".,!?"), len(w.strip(".,!?"))) + 2.0 for _, w in g])
        edges = a + np.concatenate([[0], np.cumsum(wts)]) / wts.sum() * (b - a)
        out += [(ci, w, edges[i], edges[i + 1]) for i, (ci, w) in enumerate(g)]
    return out


def lowpass(x: np.ndarray, hz: float) -> np.ndarray:
    f = np.fft.rfft(x)
    fr = np.fft.rfftfreq(len(x), 1 / SR)
    return np.fft.irfft(f / np.sqrt(1 + (fr / hz) ** 4), len(x)).astype(np.float32)


def highpass(x: np.ndarray, hz: float) -> np.ndarray:
    return x - lowpass(x, hz)


# ---------------------------------------------------------------- the sound
def music_bed(total: float, stop: float, bpm=100.0) -> np.ndarray:
    """Soft lo-fi house: four-on-the-floor kick, off-beat shaker, a light clap and warm e-piano sevenths."""
    n = int(total * SR)
    out = np.zeros(n, np.float32)
    beat = 60 / bpm
    t = np.arange(int(0.5 * SR)) / SR
    kick = (np.sin(2 * np.pi * (48 * t + 70 * (1 - np.exp(-t * 28)) / 28)) * np.exp(-t * 9)).astype(np.float32)
    shaker = highpass(RNG.normal(0, 1, int(0.05 * SR)).astype(np.float32), 6000) * np.exp(-np.arange(int(0.05 * SR)) / (0.012 * SR))
    clap = lowpass(highpass(RNG.normal(0, 1, int(0.16 * SR)).astype(np.float32), 900), 5000) * np.exp(-np.arange(int(0.16 * SR)) / (0.04 * SR))
    chords = [[53, 57, 60, 64], [52, 55, 59, 62], [50, 53, 57, 60], [48, 52, 55, 59]]   # Fmaj7 Em7 Dm7 Cmaj7

    def put(sig, at, gain):
        i = int(at * SR)
        if i < n:
            m = min(len(sig), n - i)
            out[i : i + m] += sig[:m] * gain

    b = 0
    while b * beat < stop:
        tb = b * beat
        put(kick, tb, 0.55)
        put(shaker, tb + beat / 2 + 0.02, 0.10)
        put(shaker, tb + beat / 4 * 3, 0.05)
        if b % 2 == 1:
            put(clap, tb, 0.16)
        if b % 4 == 0:
            notes = chords[(b // 4) % 4]
            dur = 4 * beat
            tt = np.arange(int(dur * SR)) / SR
            env = (1 - np.exp(-tt * 60)) * (0.55 + 0.45 * np.exp(-tt * 1.6)) * np.clip((dur - tt) / 0.25, 0, 1)
            trem = 1 + 0.12 * np.sin(2 * np.pi * 4.2 * tt)
            for k, m in enumerate(notes):
                f0 = 440 * 2 ** ((m - 69) / 12)
                tone = (np.sin(2 * np.pi * f0 * tt) + 0.35 * np.sin(4 * np.pi * f0 * tt) * np.exp(-tt * 3)
                        + 0.12 * np.sin(6 * np.pi * f0 * tt) * np.exp(-tt * 6))
                put((tone * env * trem).astype(np.float32), tb + 0.012 * k, 0.055)
            bass = 440 * 2 ** ((notes[0] - 12 - 69) / 12)
            for q in range(4):
                tq = np.arange(int(beat * 0.9 * SR)) / SR
                put((np.sin(2 * np.pi * bass * tq) * np.exp(-tq * 3.5)).astype(np.float32), tb + q * beat + beat / 2, 0.16)
        b += 1
    # kick pump on everything but the kick itself
    pump = np.ones(n, np.float32)
    for k in range(int(stop / beat) + 1):
        i = int(k * beat * SR)
        m = min(int(beat * SR), n - i)
        if m > 0:
            pump[i : i + m] = 0.55 + 0.45 * (1 - np.exp(-np.arange(m) / (0.07 * SR)))
    out = lowpass(out * pump, 7000)
    fade = np.clip((stop - np.arange(n) / SR) / 0.04, 0, 1)
    return out * fade


def ocean(total: float) -> np.ndarray:
    n = int(total * SR)
    x = lowpass(RNG.normal(0, 1, n).astype(np.float32), 900)
    t = np.arange(n) / SR
    swell = 0.55 + 0.45 * np.sin(2 * np.pi * 0.11 * t) ** 2 + 0.2 * np.sin(2 * np.pi * 0.047 * t + 1)
    return (x / (np.abs(x).max() + 1e-9) * swell * 0.06).astype(np.float32)


def whoosh(length=0.32) -> np.ndarray:
    m = int(length * SR)
    t = np.arange(m) / SR
    x = highpass(lowpass(RNG.normal(0, 1, m).astype(np.float32), 3500), 400)
    env = np.sin(np.pi * np.clip(t / length, 0, 1)) ** 2
    return (x / (np.abs(x).max() + 1e-9) * env * 0.22).astype(np.float32)


def glitch_hit(length=0.55) -> np.ndarray:
    m = int(length * SR)
    t = np.arange(m) / SR
    x = np.zeros(m, np.float32)
    for k in range(9):
        a, b = int(RNG.uniform(0, 0.8) * m), 0
        b = min(m, a + int(RNG.uniform(0.015, 0.06) * SR))
        f = RNG.choice([180, 360, 720, 1440, 2880])
        seg = np.sign(np.sin(2 * np.pi * f * t[: b - a])) * 0.25 + RNG.normal(0, 0.2, b - a)
        x[a:b] += np.round(seg * 6) / 6
    return x * np.exp(-t * 2.5)


def tick() -> np.ndarray:
    k = np.arange(int(0.012 * SR))
    b = RNG.normal(0, 1, k.size) * np.exp(-k / (0.0022 * SR))
    return highpass(b.astype(np.float32), 2500) * 0.35


# ---------------------------------------------------------------- the picture
def font_path(arg):
    for f in ([arg] if arg else []) + FONTS:
        if f and Path(f).exists():
            return f
    raise SystemExit("no bold font found: pass --font")


def load_rgb(path: Path) -> np.ndarray:
    im = Image.open(path).convert("RGB")
    if im.size != (W, H):
        s = max(W / im.width, H / im.height)
        im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
        l, t = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((l, t, l + W, t + H))
    return np.asarray(im).astype(np.float32) / 255


def load_depth(path: Path) -> np.ndarray:
    """depth-map's grayscale (near is light) as nearness 0..1, dilated so foreground edges stretch the background,
    not the subject."""
    d = np.asarray(Image.open(path).convert("L").resize((W, H), Image.BILINEAR)).astype(np.float32)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    d = np.clip((d - lo) / max(hi - lo, 1), 0, 1)
    d = cv2.dilate(d, np.ones((9, 9), np.uint8))
    return cv2.GaussianBlur(d, (0, 0), 7)


UU, VV = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
YN = (VV / H)[..., None]
VIGNETTE = (1 - 0.32 * (((UU - W / 2) / (W * 0.62)) ** 2 + ((VV - H * 0.45) / (H * 0.62)) ** 2).clip(0, 1) ** 1.4)[..., None]


def camera(img, depth, z, fx, fy, par_x, par_y, sway, rot, src_frame=None):
    """One frame of a 2.5D move: zoom z about (fx, fy) of the frame, parallax shift par (px at the nearest depth)."""
    src = img if src_frame is None else src_frame
    cx = np.clip(W * fx + sway[0], W / (2 * z), W - W / (2 * z))
    cy = np.clip(H * fy + sway[1], H / (2 * z), H - H / (2 * z))
    c, s = math.cos(rot), math.sin(rot)
    du, dv = (UU - W / 2) / z, (VV - H / 2) / z
    xs = cx + c * du - s * dv
    ys = cy + s * du + c * dv
    xs, ys = xs.astype(np.float32), ys.astype(np.float32)
    d = cv2.remap(depth, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    xs = (xs - par_x * (d - 0.5) / z).astype(np.float32)
    ys = (ys - par_y * (d - 0.5) / z).astype(np.float32)
    return cv2.remap(src, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def grade(f: np.ndarray, frame_no: int, leak: float, leak_x: float) -> np.ndarray:
    f = np.clip(f, 0, 1)
    f = f * 0.78 + (f * f * (3 - 2 * f)) * 0.22                                   # gentle S-curve
    lum = (f @ np.array([0.299, 0.587, 0.114], np.float32))[..., None]
    f = f + (1 - lum) * np.array([-0.018, 0.004, 0.022], np.float32) + lum * np.array([0.03, 0.008, -0.03], np.float32)
    if leak > 0:
        g = np.exp(-(((UU - W * leak_x) / (W * 0.55)) ** 2 + ((VV - H * 0.18) / (H * 0.45)) ** 2))[..., None]
        f = 1 - (1 - f) * (1 - leak * g * np.array([1.0, 0.55, 0.22], np.float32))   # screen
    f = f * VIGNETTE
    grain = cv2.resize(RNG.normal(0, 1, (H // 2, W // 2)).astype(np.float32), (W, H))[..., None]
    f = f + grain * 0.022 * (0.6 + 0.8 * lum * (1 - lum) * 4)
    return np.clip(f, 0, 1)


def glitch(f: np.ndarray, k: float) -> np.ndarray:
    """k 0..1: RGB split, torn scanline bands, blocky noise."""
    if k <= 0:
        return f
    o = f.copy()
    sh = int(4 + 22 * k)
    o[..., 0] = np.roll(f[..., 0], sh, 1)
    o[..., 2] = np.roll(f[..., 2], -sh, 1)
    for _ in range(int(3 + 14 * k)):
        y = int(RNG.uniform(0, H - 40))
        h = int(RNG.uniform(6, 60))
        o[y : y + h] = np.roll(o[y : y + h], int(RNG.normal(0, 60 * k)), 1)
    if k > 0.5:
        for _ in range(int(10 * k)):
            y, x = int(RNG.uniform(0, H - 64)), int(RNG.uniform(0, W - 64))
            o[y : y + 32, x : x + 64] = o[y : y + 32, x : x + 64].mean((0, 1)) * RNG.uniform(0.5, 1.6)
    o[::3] *= 1 - 0.18 * k
    return np.clip(o, 0, 1)


class Captions:
    def __init__(self, font: str):
        self.f = ImageFont.truetype(font, 58)
        self.cache = {}

    def phrase(self, words: list[str], active: int) -> Image.Image:
        key = (tuple(words), active)
        if key in self.cache:
            return self.cache[key]
        d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
        sp = d.textlength(" ", font=self.f)
        ws = [d.textlength(w, font=self.f) for w in words]
        lines, cur, cw = [], [], 0.0
        for i, w in enumerate(ws):                                                 # wrap at 640 px
            if cur and cw + sp + w > 640:
                lines.append((cur, cw))
                cur, cw = [], 0.0
            cw = cw + (sp if cur else 0) + w
            cur.append(i)
        lines.append((cur, cw))
        lh = 70
        img = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        dr, ds = ImageDraw.Draw(img), ImageDraw.Draw(sh)
        for li, (idx, lw) in enumerate(lines):
            x = (W - lw) / 2
            for i in idx:
                col = BLUE if i == active else (255, 255, 255)
                y = 18 + li * lh
                ds.text((x + 2, y + 5), words[i], font=self.f, fill=(0, 0, 0, 150))
                dr.text((x, y), words[i], font=self.f, fill=col + (255,), stroke_width=5, stroke_fill=(10, 10, 14, 255))
                x += ws[i] + sp
        sh = sh.filter(ImageFilter.GaussianBlur(6))
        sh.alpha_composite(img)
        self.cache[key] = sh
        return sh


def overlay(frame: np.ndarray, rgba: Image.Image, cx: float, cy: float, scale=1.0, alpha=1.0) -> np.ndarray:
    if scale != 1.0:
        rgba = rgba.resize((max(1, int(rgba.width * scale)), max(1, int(rgba.height * scale))), Image.BILINEAR)
    a = np.asarray(rgba).astype(np.float32) / 255
    x0, y0 = int(cx - a.shape[1] / 2), int(cy - a.shape[0] / 2)
    xa, ya, xb, yb = max(0, x0), max(0, y0), min(W, x0 + a.shape[1]), min(H, y0 + a.shape[0])
    if xa >= xb or ya >= yb:
        return frame
    p = a[ya - y0 : yb - y0, xa - x0 : xb - x0]
    m = p[..., 3:4] * alpha
    frame[ya:yb, xa:xb] = frame[ya:yb, xa:xb] * (1 - m) + p[..., :3] * m
    return frame


def cutout(photo: Path) -> Image.Image:
    im = Image.open(photo).convert("RGB")
    a = np.asarray(im).astype(np.int16)
    white = ((a.min(2) > 232) & (np.ptp(a, 2) < 18)).astype(np.uint8)
    n, lab = cv2.connectedComponents(white, connectivity=4)
    border = set(np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))) - {0}
    bg = np.isin(lab, list(border))
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.0))
    im.putalpha(alpha)
    return im.crop(im.getbbox())


class EndCard:
    """The watch with a light sweep and the name. brand=True is the clean brand version: black like the brand's own
    pages, the wordmark spaced wide, a hairline and the model, and none of the concept's lines."""

    def __init__(self, photo: Path, font: str, brand: bool = False):
        self.brand = brand
        y, x = np.mgrid[0:H, 0:W].astype(np.float32)
        if brand:
            top, bot = np.array([10, 11, 13]) / 255, np.array([2, 2, 3]) / 255
            tint, spot = np.array([0.11, 0.13, 0.17]), 330
        else:
            top, bot = np.array([13, 27, 54]) / 255, np.array([3, 6, 14]) / 255
            tint, spot = np.array([0.07, 0.25, 0.52]), 300
        bg = top + (bot - top) * (y / H)[..., None]
        glow = np.exp(-(((x - W / 2) / spot) ** 2 + ((y - 540) / 360) ** 2))[..., None]
        self.bg = np.clip(bg + glow * tint, 0, 1).astype(np.float32)
        w = cutout(photo)
        s = 640 / w.height
        self.watch = w.resize((round(w.width * s), 640), Image.LANCZOS)
        sh = Image.new("RGBA", self.watch.size, (0, 0, 0, 0))
        sh.putalpha(self.watch.getchannel("A").point(lambda v: v * 0.6))
        self.shadow = sh.filter(ImageFilter.GaussianBlur(20))

        def weight(name):
            alt = Path(font).with_name(name)
            return str(alt) if alt.exists() else font

        def text(t, size, col, spacing=0, face=None):
            f = ImageFont.truetype(face or font, size)
            d = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
            ws = [d.textlength(c, font=f) for c in t]
            im = Image.new("RGBA", (int(sum(ws) + spacing * len(t)) + 20, size + 30), (0, 0, 0, 0))
            dr, xx = ImageDraw.Draw(im), 10
            for c, cw in zip(t, ws):
                dr.text((xx, 8), c, font=f, fill=col)
                xx += cw + spacing
            return im
        if brand:
            rule = Image.new("RGBA", (64, 2), (200, 204, 212, 200))
            self.lines = [(text("BELL & ROSS", 46, (255, 255, 255, 255), 13, weight("InterDisplay-SemiBold.otf")), 978, 0.30),
                          (rule, 1036, 0.50),
                          (text("BR 05 CHRONO BLUE", 25, (196, 200, 210, 255), 9, weight("Inter-Medium.otf")), 1072, 0.60)]
        else:
            self.lines = [(text("BELL & ROSS", 30, (210, 225, 245, 255), 9), 960, 0.30),
                          (text("BR 05 CHRONO BLUE", 54, (255, 255, 255, 255), 2), 1010, 0.45),
                          (text("Real watch. Fake bloke.", 36, BLUE + (255,)), 1092, 0.85),
                          (text("Unofficial concept · not affiliated with Bell & Ross", 18, (150, 165, 190, 255)), 1222, 0.0)]

    def frame(self, t: float, dur: float) -> np.ndarray:
        f = self.bg.copy()
        z = 1.0 + 0.04 * t / dur
        wimg = self.watch.resize((int(self.watch.width * z), int(self.watch.height * z)), Image.BILINEAR)
        simg = self.shadow.resize(wimg.size, Image.BILINEAR)
        f = overlay(f, simg, W / 2 + 10, 560 + 26)
        a = np.asarray(wimg).astype(np.float32) / 255
        # light sweep: a soft diagonal band crossing the watch between 0.3 s and 1.1 s
        p = (t - 0.3) / 0.8
        if 0 < p < 1:
            hh, ww = a.shape[:2]
            yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
            band = np.exp(-(((xx + yy * 0.6) - (-0.3 + 1.6 * p) * (ww + hh * 0.6)) / (ww * 0.09)) ** 2)
            a[..., :3] = np.clip(a[..., :3] + band[..., None] * 0.55, 0, 1)
        f = overlay(f, Image.fromarray((a * 255).astype(np.uint8), "RGBA"), W / 2, 560)
        for img, y, t0 in self.lines:
            k = np.clip((t - t0) / 0.3, 0, 1)
            if k > 0:
                f = overlay(f, img, W / 2, y + 14 * (1 - k) ** 2, alpha=float(k))
        if t < 0.12:
            f = np.clip(f + (0.12 - t) / 0.12 * 0.5, 0, 1)
        return f


def loudnorm(wav: Path) -> str:
    """Two-pass loudnorm to -14 LUFS: one pass on a 20 s clip lands a dB or two short."""
    target = "I=-14:TP=-1.5:LRA=11"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", f"loudnorm={target}:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):])
    return (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")


# ---------------------------------------------------------------- the cut
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("work")
    ap.add_argument("out")
    ap.add_argument("--watch", required=True)
    ap.add_argument("--font")
    ap.add_argument("--preview", action="store_true", help="every 5th frame only, for a quick look")
    ap.add_argument("--brand", action="store_true",
                    help="the clean brand cut: no label on top, the black brand end card without the concept's lines")
    a = ap.parse_args()
    work, out = Path(a.work), Path(a.out)
    font = font_path(a.font)
    out.parent.mkdir(parents=True, exist_ok=True)

    shots = {}
    for name in ("hero", "wrist", "still", "surf"):
        p, dp = work / "shots" / f"{name}.png", work / "shots" / f"{name}_depth.png"
        if p.exists():
            shots[name] = (load_rgb(p), load_depth(dp) if dp.exists() else np.full((H, W), 0.5, np.float32))
    lines = []
    for n in range(1, 5):
        x = load_wav(work / "vo" / f"line{n}.wav")
        i0, i1 = speech_span(x)
        lip = work / "lipsync" / f"line{n}.mp4"
        frames = None
        if lip.exists():
            cap, frames = cv2.VideoCapture(str(lip)), []
            while True:
                ok, fr = cap.read()
                if not ok:
                    break
                frames.append(fr)
        lines.append(dict(x=x[i0:i1], trim=i0 / SR, d=(i1 - i0) / SR, lip=frames))

    # timeline: tight jump cuts, a beat of air before the reveal
    gap, t = 0.06, 0.12
    for n, ln in enumerate(lines):
        ln["start"] = t
        ln["words"] = word_times(CAPTIONS[n], ln["x"])
        t += ln["d"] + (0.18 if n == 2 else gap)
    end_dur = 2.3
    ai_word = [w for w in lines[3]["words"] if "AI" in w[1]][-1]
    reveal = lines[3]["start"] + ai_word[2] - 0.04
    card_at = lines[3]["start"] + lines[3]["d"] + 0.05
    total = card_at + end_dur

    def mid_pause(ln, k=1):
        ps = [p for p in pauses(ln["x"]) if 0.6 < p[0] < ln["d"] - 0.6]
        if not ps:
            return ln["d"] * 0.45
        p = sorted(ps, key=lambda p: p[0] - p[1])[:k]
        return sorted(p)[0][1] - 0.02

    # (start, end, shot, move) in seconds; move = z0, z1, fx, fy, parx0, parx1, pary0, pary1, sway, leak
    L = lines
    c2, c3 = mid_pause(L[1]), mid_pause(L[2])
    have = lambda s, alt: s if s in shots else alt  # noqa: E731
    plan = [
        (0.0, L[0]["start"] + L[0]["d"], "hero", (1.10, 1.17, 0.5, 0.42, -10, 14, 0, -6, 1.0, 0.18), 0),
        (L[1]["start"], L[1]["start"] + c2, have("wrist", "hero"), (1.06, 1.15, 0.5, 0.5, 0, 0, 14, -10, 1.2, 0.10), 1),
        (L[1]["start"] + c2, L[1]["start"] + L[1]["d"], have("still", "hero"), (1.12, 1.05, 0.5, 0.5, -22, 22, 0, 0, 0.5, 0.22), None),
        (L[2]["start"], L[2]["start"] + c3, have("surf", "hero"), (1.08, 1.13, 0.5, 0.5, 26, -8, 0, 0, 1.3, 0.30), None),
        (L[2]["start"] + c3, L[2]["start"] + L[2]["d"] + 0.18, "hero", (1.32, 1.37, 0.5, 0.40, 8, -8, 0, 0, 1.8, 0.12), 2),
        (L[3]["start"], card_at, "hero", (1.16, 1.08, 0.5, 0.42, 12, -12, -6, 6, 1.0, 0.15), 3),
    ]
    plan = [(p[0], plan[i + 1][0] if i + 1 < len(plan) else p[1], *p[2:]) for i, p in enumerate(plan)]  # no gaps
    cuts = [p[0] for p in plan[1:]] + [card_at]

    # ---- sound
    n = int(total * SR) + SR
    vo = np.zeros(n, np.float32)
    for ln in lines:
        i = int(ln["start"] * SR)
        vo[i : i + len(ln["x"])] += ln["x"] / (np.abs(ln["x"]).max() + 1e-9) * 0.8
    env = np.convolve(np.abs(vo), np.ones(int(0.12 * SR)) / int(0.12 * SR), "same")
    duck = 1 - 0.55 * np.clip(env / (env.max() * 0.25 + 1e-9), 0, 1)
    music = music_bed(n / SR, reveal) * duck * 0.9
    amb = ocean(n / SR) * np.clip((card_at - np.arange(n) / SR) / 0.3, 0, 1)
    sfx = np.zeros(n, np.float32)
    for c in cuts[:-1]:
        w = whoosh()
        i = int((c - 0.16) * SR)
        sfx[i : i + len(w)] += w * 0.6
    g = glitch_hit()
    i = int(reveal * SR)
    sfx[i : i + len(g)] += g[: n - i] * 0.5
    for k in range(3):
        tk = tick()
        i = int((card_at + 0.35 + k * 0.5) * SR)
        sfx[i : i + len(tk)] += tk
    chord_t = np.arange(int(end_dur * SR)) / SR
    swell = sum(np.sin(2 * np.pi * 440 * 2 ** ((m - 69) / 12) * chord_t) for m in (53, 57, 60, 64, 69)) * 0.05
    swell = swell * (1 - np.exp(-chord_t * 3)) * np.clip((end_dur - chord_t) / 0.6, 0, 1)
    i = int(card_at * SR)
    sfx[i : i + len(swell)] += swell[: n - i].astype(np.float32)
    mix = vo + music + amb + sfx
    mix = mix[: int(total * SR)]
    mix = np.tanh(mix * 1.1) / 1.1
    wav_path = out.with_suffix(".wav")
    with wave.open(str(wav_path), "wb") as wv:
        wv.setnchannels(1)
        wv.setsampwidth(2)
        wv.setframerate(SR)
        wv.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())

    # ---- picture
    caps = Captions(font)
    card = EndCard(Path(a.watch), font, brand=a.brand)
    note = Image.new("RGBA", (W, 40), (0, 0, 0, 0))
    ImageDraw.Draw(note).text((W / 2, 20), NOTE, font=ImageFont.truetype(font, 19), fill=(255, 255, 255, 215),
                              anchor="mm", stroke_width=1, stroke_fill=(0, 0, 0, 120))
    sway_f = RNG.uniform(0.25, 1.4, 6)
    sway_p = RNG.uniform(0, 6.28, 6)
    nframes = int(total * FPS)
    step = 5 if a.preview else 1
    fps_out = FPS / step
    enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", f"{fps_out}", "-i", "-", "-i", str(wav_path),
                            "-af", loudnorm(wav_path), "-ar", str(SR),
                            "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", str(out)],
                           stdin=subprocess.PIPE)
    for fi in range(0, nframes, step):
        t = fi / FPS
        if t >= card_at:
            f = card.frame(t - card_at, end_dur)
            k = np.clip(1 - (t - card_at) / 0.25, 0, 1)
            f = grade(glitch(f, k * 0.8), fi, 0, 0.5) if k > 0 else grade(f, fi, 0, 0.5)
        else:
            s0, s1, name, mv, li = next(p for p in plan if p[0] <= t < p[1] or p is plan[-1])
            img, depth = shots[name]
            p = np.clip((t - s0) / max(s1 - s0, 0.1), 0, 1)
            e = p * p * (3 - 2 * p)
            z = mv[0] + (mv[1] - mv[0]) * e
            sw = mv[8]
            sway = (sw * (5 * math.sin(2 * math.pi * sway_f[0] * t + sway_p[0]) + 2.5 * math.sin(2 * math.pi * sway_f[1] * t + sway_p[1])),
                    sw * (6 * math.sin(2 * math.pi * sway_f[2] * t + sway_p[2]) + 2.5 * math.sin(2 * math.pi * sway_f[3] * t + sway_p[3])))
            rot = sw * (0.005 * math.sin(2 * math.pi * sway_f[4] * t + sway_p[4]) + 0.002 * math.sin(2 * math.pi * sway_f[5] * t + sway_p[5]))
            src = None
            if name == "hero" and li is not None and lines[li]["lip"]:
                fr = lines[li]["lip"]
                k = min(len(fr) - 1, max(0, int(round((lines[li]["trim"] + t - lines[li]["start"]) * 25))))
                src = cv2.cvtColor(fr[k], cv2.COLOR_BGR2RGB).astype(np.float32) / 255
                if src.shape[:2] != (H, W):
                    src = cv2.resize(src, (W, H))
            # every cut is a whip: the outgoing shot smears sideways for 0.1 s, the incoming one lands with a
            # punch-in that settles in 0.2 s
            since, until = t - s0, s1 - t
            whip = 0.0
            if s0 > 0 and since < 0.2:
                q = since / 0.2
                z *= 1 + 0.09 * (1 - q) ** 2
                whip = max(0.0, 1 - since / 0.1)
            if s1 < card_at - 0.01 and until < 0.1:
                whip = max(whip, 1 - until / 0.1)
            f = camera(img, depth, z, mv[2], mv[3], mv[4] + (mv[5] - mv[4]) * e, mv[6] + (mv[7] - mv[6]) * e,
                       sway, rot, src)
            if whip > 0.02:
                k = int(4 + 60 * whip ** 1.5) | 1
                f = cv2.filter2D(f, -1, np.full((1, k), 1 / k, np.float32), borderType=cv2.BORDER_REFLECT)
                f = np.clip(f * (1 + 0.12 * whip), 0, 1)
            f = grade(f, fi, mv[9] * (0.7 + 0.3 * math.sin(t * 1.3)), 0.2 + 0.6 * p)
            if t >= reveal:
                f = glitch(f, min(1.0, (t - reveal) / 0.35) * 0.9)
            # captions
            for ln in lines:
                lt = t - ln["start"]
                if -0.02 <= lt <= ln["d"] + 0.05:
                    ws = ln["words"]
                    cur = max([k for k, w in enumerate(ws) if w[2] <= max(lt, 0.0)] or [0])
                    ci = ws[cur][0]
                    grp = [k for k, w in enumerate(ws) if w[0] == ci]
                    start = ws[grp[0]][2]
                    pop = np.clip((lt - start) / 0.12, 0, 1)
                    img_c = caps.phrase([ws[k][1] for k in grp], cur - grp[0])
                    f = overlay(f, img_c, W / 2, H * (0.80 if name == "still" else 0.67), scale=0.86 + 0.14 * (1 - (1 - pop) ** 3), alpha=float(min(1, pop * 2)))
            if not a.brand:
                f = overlay(f, note, W / 2, 70)
        enc.stdin.write((f * 255).astype(np.uint8).tobytes())
        if fi % 50 == 0:
            print(f"  frame {fi}/{nframes}", flush=True)
    enc.stdin.close()
    enc.wait()
    wav_path.unlink()
    print(f"wrote {out}: {total:.1f} s, {W}x{H}, {FPS} fps")


if __name__ == "__main__":
    main()
