#!/usr/bin/env python3
"""Cuts the four `speak` clips of "Watch Blokes Are Gonna Hate This" into one 9:16 UGC-style ad.

    python3 build.py <work dir> <out.mp4> [--watch <product photo>] [--no-endcard] [--font <ttf/otf>]

Per clip: trims the silence LTX-2.5 leaves around the line (from the audio level), fills a 720x1280 frame, punches in
on the third line for a jump cut, and burns in big captions, phrase by phrase. Then a small "AI-generated" note on
top for the whole ad, an optional 1.8 s end card with the watch cut out of its product photo, and loudness at -14 LUFS.
Needs ffmpeg, numpy and Pillow.
"""
import argparse
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SR = 720, 1280, 24, 48000

# What each clip says, split the way the captions show it (the spoken text is in render-freefield.sh)
CAPTIONS = [
    ["Watch blokes are", "gonna hate this."],
    ["Bell & Ross", "BR 05 Chrono.", "Blue dial. Full steel.", "100 metres."],
    ["Brands pay me", "two grand a month", "to wear this.", "Two grand a month, mate!"],
    ["And I'm not even", "a real bloke.", "This whole video is", "100% AI."],
]
PUNCH_IN = {2: 1.12}            # clip index → zoom, for a jump cut
NOTE = "AI-generated  ·  unofficial concept  ·  not affiliated with Bell & Ross"
FONTS = [
    "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf",
    "/usr/share/fonts/opentype/inter/Inter-Bold.otf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
    "/Library/Fonts/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


def sh(*args: str) -> bytes:
    return subprocess.run(args, check=True, capture_output=True).stdout


def duration(path: Path) -> float:
    return float(sh("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)))


def speech_span(path: Path, pad_in=0.12, pad_out=0.28) -> tuple[float, float]:
    """Start and end of the speech in a clip, from its audio level, with a little air on each side."""
    raw = sh("ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-")
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    dur = duration(path)
    if a.size < SR // 10:
        return 0.0, dur
    hop = SR // 50                                   # 20 ms
    n = a.size // hop
    rms = np.sqrt((a[: n * hop].reshape(n, hop) ** 2).mean(1) + 1e-12)
    db = 20 * np.log10(rms)
    loud = np.flatnonzero(db > max(db.max() - 30, -50))
    if loud.size == 0:
        return 0.0, dur
    start = max(0.0, loud[0] * hop / SR - pad_in)
    end = min(dur, (loud[-1] + 1) * hop / SR + pad_out)
    return start, end


def esc(path: Path) -> str:
    """A path inside an ffmpeg filter argument."""
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")


def caption_filters(chunks: list[str], t0: float, t1: float, font: Path, tmp: Path, tag: str) -> list[str]:
    """One drawtext per phrase, each shown for a share of the speech as long as its share of the letters."""
    weights = np.array([max(len(c), 4) for c in chunks], float)
    edges = t0 + np.concatenate([[0], np.cumsum(weights)]) / weights.sum() * (t1 - t0)
    out = []
    for i, text in enumerate(chunks):
        f = tmp / f"cap-{tag}-{i}.txt"
        f.write_text(text)
        a, b = edges[i], (edges[i + 1] if i < len(chunks) - 1 else 1e9)
        out.append(
            f"drawtext=fontfile='{esc(font)}':textfile='{esc(f)}':expansion=none:fontsize=58:fontcolor=white:borderw=6:"
            f"bordercolor=black@0.9:x=(w-text_w)/2:y=h*0.64:enable='between(t\\,{a:.3f}\\,{b:.3f})'"
        )
    return out


def cutout(photo: Path) -> Image.Image:
    """The watch without its white studio background: flood fill from the borders, softened at the edge."""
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
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    im.putalpha(alpha)
    return im.crop(im.getbbox())


def endcard(photo: Path, font: Path, path: Path) -> None:
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    top, bottom = np.array([14, 30, 58]), np.array([4, 8, 18])
    img = top + (bottom - top) * (y / H)[..., None]
    glow = np.exp(-(((x - W / 2) / 300) ** 2 + ((y - 560) / 360) ** 2))[..., None]
    img = np.clip(img + glow * np.array([20, 70, 140]), 0, 255).astype(np.uint8)
    card = Image.fromarray(img, "RGB").convert("RGBA")

    watch = cutout(photo)
    s = 660 / watch.height
    watch = watch.resize((round(watch.width * s), 660), Image.LANCZOS)
    shadow = Image.new("RGBA", watch.size, (0, 0, 0, 0))
    shadow.putalpha(watch.getchannel("A").point(lambda v: v * 0.55))
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    pos = ((W - watch.width) // 2, 560 - watch.height // 2)
    card.alpha_composite(shadow, (pos[0] + 10, pos[1] + 22))
    card.alpha_composite(watch, pos)

    d = ImageDraw.Draw(card)

    def center(text, size, yy, fill, spacing=0):
        f = ImageFont.truetype(str(font), size)
        widths = [d.textlength(c, font=f) for c in text]
        total = sum(widths) + spacing * (len(text) - 1)
        xx = (W - total) / 2
        for c, cw in zip(text, widths):
            d.text((xx, yy), c, font=f, fill=fill)
            xx += cw + spacing

    center("BELL & ROSS", 30, 950, (210, 225, 245, 255), spacing=9)
    center("BR 05 CHRONO BLUE", 52, 995, (255, 255, 255, 255), spacing=2)
    center("Real watch. Fake bloke.", 34, 1080, (120, 190, 255, 255))
    center("Unofficial concept · not affiliated with Bell & Ross", 18, 1210, (150, 165, 190, 255))
    card.convert("RGB").save(path)


def ticks(path: Path, seconds: float) -> None:
    """Two soft watch ticks under the end card."""
    n = int(SR * seconds)
    a = np.zeros(n, np.float32)
    rng = np.random.default_rng(5)
    for t in (0.25, 1.25):
        i = int(t * SR)
        k = np.arange(int(0.012 * SR))
        burst = rng.standard_normal(k.size) * np.exp(-k / (0.0025 * SR))
        burst = np.convolve(burst, [1, -0.9], "same") * 0.18
        a[i : i + k.size] += burst
    pcm = (np.clip(a, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("work")
    p.add_argument("out")
    p.add_argument("--watch", help="product photo of the watch on white, for the end card")
    p.add_argument("--no-endcard", action="store_true")
    p.add_argument("--font", help="a bold TTF/OTF for the captions")
    args = p.parse_args()

    work, out = Path(args.work), Path(args.out)
    font = Path(args.font) if args.font else next((Path(f) for f in FONTS if Path(f).exists()), None)
    if not font or not font.exists():
        sys.exit("no bold font found: pass --font <path to a .ttf or .otf>")
    tmp = work / "build"
    tmp.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)

    segs = []
    for i, chunks in enumerate(CAPTIONS):
        clips = sorted(f for f in (work / f"4-line{i + 1}").glob("*") if f.is_file())
        if not clips:
            sys.exit(f"no clip in {work / f'4-line{i + 1}'}: run render-freefield.sh first")
        clip = clips[0]
        t0, t1 = speech_span(clip)
        z = PUNCH_IN.get(i, 1.0)
        vf = [f"scale={W}:{H}:force_original_aspect_ratio=increase", f"crop={W}:{H}"]
        if z != 1.0:
            vf += [f"scale={round(W * z / 2) * 2}:-2", f"crop={W}:{H}:(iw-{W})/2:(ih-{H})*0.35"]
        vf += [f"fps={FPS}", "setsar=1"]
        vf += caption_filters(chunks, 0.1, t1 - t0 - 0.2, font, tmp, str(i))
        vf += ["format=yuv420p"]
        seg = tmp / f"seg{i}.mp4"
        sh("ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.3f}", "-to", f"{t1:.3f}", "-i", str(clip),
           "-vf", ",".join(vf),
           "-af", f"aresample={SR},aformat=channel_layouts=stereo,afade=t=in:d=0.03,"
                  f"afade=t=out:st={max(0.0, t1 - t0 - 0.06):.3f}:d=0.06",
           "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-c:a", "aac", "-b:a", "192k", str(seg))
        segs.append(seg)
        print(f"line {i + 1}: {clip.name}  speech {t0:.2f}–{t1:.2f} s")

    end_len = 0.0
    if not args.no_endcard:
        if not args.watch:
            sys.exit("--watch <product photo> is needed for the end card (or pass --no-endcard)")
        end_len = 1.8
        endcard(Path(args.watch), font, tmp / "endcard.png")
        ticks(tmp / "ticks.wav", end_len)
        seg = tmp / "seg-end.mp4"
        sh("ffmpeg", "-y", "-v", "error", "-loop", "1", "-framerate", str(FPS), "-t", f"{end_len}",
           "-i", str(tmp / "endcard.png"), "-i", str(tmp / "ticks.wav"),
           "-vf", f"zoompan=z='1+0.0009*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},"
                  "fade=t=in:d=0.15,format=yuv420p",
           "-af", f"aresample={SR},aformat=channel_layouts=stereo",
           "-c:v", "libx264", "-crf", "16", "-c:a", "aac", "-b:a", "192k", "-shortest", str(seg))
        segs.append(seg)

    total = sum(duration(s) for s in segs)
    note = tmp / "note.txt"
    note.write_text(NOTE)
    ins = [x for s in segs for x in ("-i", str(s))]
    chain = "".join(f"[{i}:v][{i}:a]" for i in range(len(segs)))
    fc = (f"{chain}concat=n={len(segs)}:v=1:a=1[v][a];"
          f"[v]drawtext=fontfile='{esc(font)}':textfile='{esc(note)}':fontsize=19:fontcolor=white@0.85:"
          f"shadowcolor=black@0.7:shadowx=1:shadowy=1:x=(w-text_w)/2:y=64:"
          f"enable='lt(t\\,{total - end_len:.3f})'[vo];"
          f"[a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample={SR}[ao]")
    sh("ffmpeg", "-y", "-v", "error", *ins, "-filter_complex", fc, "-map", "[vo]", "-map", "[ao]",
       "-c:v", "libx264", "-crf", "17", "-preset", "slow", "-pix_fmt", "yuv420p", "-r", str(FPS),
       "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(out))
    print(f"wrote {out}: {duration(out):.1f} s, {W}x{H}")


if __name__ == "__main__":
    main()
