"""The end card: the BR 05 Chrono Blue cut out of its product photo, on deep blue, with the lines of the script.

    python endcard.py <product photo on white> <out dir>

Writes watch.png (the watch on transparency) and endcard_bg.png / endcard_text.png (1280x720), which build.sh
animates: the background and the watch push in slowly while the text fades in.
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
W, H = 1280, 720
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SERIF_I = "/usr/share/fonts/truetype/liberation/LiberationSerif-Italic.ttf"

# 1. Cut the watch out: flood the near-white background in from the borders, so the steel's own highlights
#    (inside the case outline) stay.
photo = Image.open(src).convert("RGB")
gray = photo.convert("L")
mask = Image.new("L", photo.size, 0)
bright = gray.point(lambda v: 255 if v >= 238 else 0)
seed_layer = bright.copy()
w, h = photo.size
for x in range(0, w, 7):
    for y in (0, h - 1):
        if seed_layer.getpixel((x, y)) == 255:
            ImageDraw.floodfill(seed_layer, (x, y), 128)
for y in range(0, h, 7):
    for x in (0, w - 1):
        if seed_layer.getpixel((x, y)) == 255:
            ImageDraw.floodfill(seed_layer, (x, y), 128)
background = seed_layer.point(lambda v: 255 if v == 128 else 0)
alpha = background.point(lambda v: 0 if v else 255).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
watch = photo.convert("RGBA")
watch.putalpha(alpha)
watch = watch.crop(alpha.getbbox())
watch.save(out / "watch.png")

# 2. Background: deep navy with a cyan glow behind the watch, like the jungle's light.
bg = Image.new("RGB", (W, H), (4, 10, 24))
glow = Image.new("L", (W, H), 0)
ImageDraw.Draw(glow).ellipse((W * 0.62 - 330, H / 2 - 300, W * 0.62 + 330, H / 2 + 300), fill=170)
glow = glow.filter(ImageFilter.GaussianBlur(120))
bg = Image.composite(Image.new("RGB", (W, H), (20, 70, 120)), bg, glow)
specks = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(specks)
import random

random.seed(4)
for _ in range(140):
    x, y, r = random.uniform(0, W), random.uniform(0, H), random.uniform(0.8, 2.4)
    d.ellipse((x - r, y - r, x + r, y + r), fill=(120, 230, 255, random.randint(40, 150)))
bg = Image.alpha_composite(bg.convert("RGBA"), specks.filter(ImageFilter.GaussianBlur(0.8)))

# The watch, right of center, with a soft shadow.
target_h = 600
wr = watch.resize((round(watch.width * target_h / watch.height), target_h), Image.LANCZOS)
wx, wy = round(W * 0.62 - wr.width / 2), round(H / 2 - wr.height / 2)
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
shadow.paste((0, 0, 0, 150), (wx + 18, wy + 24), wr.split()[3])
bg = Image.alpha_composite(bg, shadow.filter(ImageFilter.GaussianBlur(22)))
bg.alpha_composite(wr, (wx, wy))
bg.convert("RGB").save(out / "endcard_bg.png")

# 3. Text, on its own layer so it can fade in.
text = Image.new("RGBA", (W, H), (0, 0, 0, 0))
t = ImageDraw.Draw(text)


def spaced(draw, xy, s, font, fill, spacing):
    x, y = xy
    for ch in s:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + spacing
    return x


left = 96
spaced(t, (left, 228), "BELL & ROSS", ImageFont.truetype(BOLD, 52), (240, 244, 250, 255), 9)
spaced(t, (left, 300), "BR 05 CHRONO BLUE", ImageFont.truetype(SANS, 26), (150, 205, 240, 255), 6)
t.line((left, 352, left + 120, 352), fill=(150, 205, 240, 200), width=2)
tag = ImageFont.truetype(BOLD, 21)
t.text((left, 376), "BUILT FOR THE HOUR", font=tag, fill=(235, 240, 248, 255))
t.text((left, 404), "THAT DECIDES EVERYTHING.", font=tag, fill=(235, 240, 248, 255))
t.text((left, 470), "Oel ngati kameie.", font=ImageFont.truetype(SERIF_I, 24), fill=(120, 230, 255, 230))
t.text((left, 500), "I see you.", font=ImageFont.truetype(SERIF_I, 18), fill=(150, 190, 215, 200))
small = ImageFont.truetype(SANS, 12)
t.text((left, H - 40), "Unofficial fan concept. Not affiliated with Bell & Ross, Disney or 20th Century Studios.",
       font=small, fill=(130, 150, 175, 200))
text.save(out / "endcard_text.png")
print(out)
