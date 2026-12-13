"""The score of THE WARRIOR'S HOUR, synthesized: a low drone, war drums and the watch's ticks, 31.5 s at 44.1 kHz.

The beat is 120 BPM, so a beat is 0.5 s and each tick of the watch falls on it. Sections follow the shot list:
0-5 s the threat (drone, two distant drums), 5 s the chronograph starts (click, then ticks), 10-15 s drums on every
beat, 15-20 s eighth notes and a riser, 20 s the impact, 20-31.5 s a held chord, the ticks alone and the end card.

    python score.py out.wav
"""

import sys
import wave

import numpy as np

SR = 44100
DUR = 31.5
N = int(SR * DUR)
rng = np.random.default_rng(7)
t_all = np.arange(N) / SR


def env(n, attack, decay):
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-4), 0, 1)
    return a * np.exp(-t / decay)


def add(buf, start, sig, gain=1.0, pan=0.0):
    i = int(start * SR)
    if i >= N:
        return
    sig = sig[: N - i]
    left, right = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    buf[0, i : i + len(sig)] += sig * gain * left
    buf[1, i : i + len(sig)] += sig * gain * right


def drum(size=1.0):
    """A taiko-like hit: a sine that drops in pitch, a thud and a little skin noise."""
    n = int(SR * 1.6 * size)
    t = np.arange(n) / SR
    f = 48 + 70 * np.exp(-t * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.35 * size)
    skin = rng.standard_normal(n) * env(n, 0.001, 0.03)
    skin = np.convolve(skin, np.ones(12) / 12, mode="same")
    return np.tanh(1.8 * (body + 0.5 * skin))


def tick(bright=1.0):
    """A watch tick: a short metallic click."""
    n = int(SR * 0.04)
    t = np.arange(n) / SR
    click = np.sin(2 * np.pi * 3200 * t) + 0.6 * np.sin(2 * np.pi * 5100 * t) + 0.4 * rng.standard_normal(n)
    return click * env(n, 0.0003, 0.006 * bright)


def pusher():
    """The chronograph pusher: a double mechanical click."""
    a = tick(1.6)
    out = np.zeros(int(SR * 0.08))
    out[: len(a)] += a
    out[int(SR * 0.025) : int(SR * 0.025) + len(a)] += 0.8 * a
    return out


def pad(freqs, dur, attack=1.5, release=2.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    sig = np.zeros(n)
    for k, f in enumerate(freqs):
        for det in (-0.15, 0.0, 0.15):
            sig += np.sin(2 * np.pi * (f + det) * t + k) / (len(freqs) * 3)
    shape = np.clip(t / attack, 0, 1) * np.clip((dur - t) / release, 0, 1)
    return sig * shape


def riser(dur):
    n = int(SR * dur)
    t = np.arange(n) / SR
    noise = rng.standard_normal(n)
    out = np.zeros(n)
    width = (np.linspace(200, 8, n)).astype(int)
    csum = np.cumsum(noise)
    for i in range(0, n, 512):
        w = max(width[i], 2)
        seg = slice(i, min(i + 512, n))
        idx = np.arange(seg.start, seg.stop)
        lo = np.clip(idx - w, 0, n - 1)
        out[seg] = (csum[idx] - csum[lo]) / w
    return out * (t / dur) ** 2


buf = np.zeros((2, N))

# Drone under the war (A1 and its fifth), swelling in, gone at the impact at 20 s.
drone = pad([55.0, 82.4, 110.0], 21.0, attack=3.0, release=1.0)
add(buf, 0.0, drone, 0.55)
# Wind: slow filtered noise.
wind = np.convolve(rng.standard_normal(N), np.ones(400) / 400, mode="same")
wind *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.11 * t_all)
add(buf, 0.0, wind * np.clip((22 - t_all) / 2, 0, 1), 0.9)

# 0-5 s: two distant drums.
add(buf, 0.0, drum(1.3), 0.5)
add(buf, 2.5, drum(1.3), 0.55)

# 5 s: the pusher, then a tick on every beat until the end.
add(buf, 5.0, pusher(), 0.9)
for k in range(int((31.0 - 5.5) / 0.5) + 1):
    t0 = 5.5 + 0.5 * k
    add(buf, t0, tick(), 0.32 if t0 < 25 else 0.42, pan=0.15)

# 5-10 s: drums on beats 1 and 3 of each bar.
for t0 in np.arange(5.0, 10.0, 1.0):
    add(buf, t0, drum(1.0), 0.6, pan=-0.2)
# 10-15 s: every beat, accents on the bar.
for k, t0 in enumerate(np.arange(10.0, 15.0, 0.5)):
    add(buf, t0, drum(1.0 if k % 4 == 0 else 0.7), 0.75 if k % 4 == 0 else 0.5, pan=(-0.3, 0.3)[k % 2])
# 15-20 s: eighth notes, louder, with a riser into the impact.
for k, t0 in enumerate(np.arange(15.0, 19.75, 0.25)):
    add(buf, t0, drum(0.9 if k % 4 == 0 else 0.55), (0.8 if k % 4 == 0 else 0.45) * (1 + (t0 - 15) / 10), pan=(-0.4, 0.4)[k % 2])
add(buf, 16.0, riser(4.0), 0.5)

# 20 s: the impact.
add(buf, 20.0, drum(2.2), 1.1)
add(buf, 20.0, drum(2.2), 0.7, pan=0.5)

# 20-31.5 s: the held chord (D major over A, the dawn), then the end card.
add(buf, 20.2, pad([73.4, 110.0, 146.8, 185.0, 220.0], 11.3, attack=2.0, release=3.5), 0.9)
add(buf, 25.0, pad([293.7, 370.0, 440.0], 6.5, attack=1.5, release=3.0), 0.35)

# Master: soft-clip, normalize to -1 dBFS, fade the last half second.
buf = np.tanh(buf * 1.2)
buf *= 10 ** (-1 / 20) / np.max(np.abs(buf))
buf[:, -int(SR * 0.5) :] *= np.linspace(1, 0, int(SR * 0.5))

out = sys.argv[1] if len(sys.argv) > 1 else "score.wav"
with wave.open(out, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((buf.T * 32767).astype("<i2").tobytes())
print(out)
