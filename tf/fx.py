"""Extra cartoon fun: sound effects, character reactions, stickers, punch-in zoom, entrances, prop drops.

On by default; set TF_FX=0 to turn it off. Episodes mark their funny moments per line:
  {"speaker": "narr", "text": "...", "sfx": "boing", "react": {"who": "zip", "fx": "shock"},
   "sticker": "41 PHOTOS", "punch": true}
Everything is a single short beat (no continuous shaking), to stay easy on the eyes.
"""
import math
import os

import numpy as np

from .art import P, INK, g, text, path, ell, rect

SR = 24000
ON = os.environ.get("TF_FX", "1") == "1"

SFX = ["boing", "whoosh", "scratch", "rimshot", "crash", "ding", "slide_up", "slide_down", "pop", "thud", "ooh"]
REACTIONS = ["shock", "question", "sweat", "steam", "dizzy", "hearts", "sparkle_eyes", "jump", "squash"]


# ------------------------------------------------------------------ sound effects (synthesised, no files)
def _t(d):
    return np.arange(int(d * SR)) / SR


def _env(n, a=0.005, r=0.05):
    e = np.ones(n)
    na, nr = max(1, min(int(a * SR), n // 2)), max(1, min(int(r * SR), n // 2))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _noise(d, seed=0):
    return np.random.default_rng(seed).standard_normal(int(d * SR))


def _lowpass(x, k):
    k = max(1, int(k))
    return np.convolve(x, np.ones(k) / k, mode="same")


def sfx_wave(name):
    if name == "boing":
        t = _t(0.55)
        f = 180 + 140 * np.exp(-6 * t) * np.cos(2 * np.pi * 9 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        return np.sin(ph) * np.exp(-4.5 * t) * _env(len(t))
    if name == "whoosh":
        t = _t(0.45)
        n = _noise(0.45, 3)
        lo = _lowpass(n, 6) - _lowpass(n, 40)
        return lo * np.sin(np.pi * t / t[-1]) ** 2 * 2.2
    if name == "scratch":
        t = _t(0.42)
        n = _noise(0.42, 5)
        f = 300 + 1400 * np.abs(np.sin(2 * np.pi * 3.5 * t))
        ph = 2 * np.pi * np.cumsum(f) / SR
        s = (0.55 * np.sign(np.sin(ph)) + 0.45 * (_lowpass(n, 3))) * np.abs(np.sin(2 * np.pi * 3.5 * t))
        return s * _env(len(t), 0.003, 0.08) * 0.6
    if name == "rimshot":  # ba-dum-tss
        out = np.zeros(int(1.1 * SR))
        for at, f0 in ((0.0, 180), (0.16, 120)):
            t = _t(0.25)
            tom = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.6 * np.exp(-25 * t))) / SR) * np.exp(-14 * t)
            a = int(at * SR); out[a:a + len(tom)] += tom
        t = _t(0.8)
        cym = (_noise(0.8, 9) - _lowpass(_noise(0.8, 9), 3)) * np.exp(-5 * t) * 0.9
        a = int(0.34 * SR); out[a:a + len(cym)] += cym[: len(out) - a]
        return out
    if name == "crash":
        t = _t(0.7)
        n = _noise(0.7, 11)
        thump = np.sin(2 * np.pi * 70 * t) * np.exp(-12 * t)
        return (n * np.exp(-6 * t) * 0.8 + thump) * _env(len(t), 0.002, 0.1)
    if name == "ding":
        t = _t(1.2)
        return sum(a * np.sin(2 * np.pi * 1320 * r * t) * np.exp(-d * t) for r, a, d in ((1, 1, 3), (2.76, .4, 5), (5.4, .2, 8)))
    if name in ("slide_up", "slide_down"):
        t = _t(0.5)
        f = 400 + 900 * (t / t[-1]) if name == "slide_up" else 1300 - 900 * (t / t[-1])
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 + 0.15 * np.sin(2 * np.pi * 7 * t)) * _env(len(t), 0.02, 0.08) * 0.6
    if name == "pop":
        t = _t(0.08)
        return np.sin(2 * np.pi * 820 * t * (1 - 3 * t)) * np.exp(-55 * t)
    if name == "thud":
        t = _t(0.3)
        return (np.sin(2 * np.pi * 90 * t) * np.exp(-18 * t) + 0.3 * _lowpass(_noise(0.3, 13), 8) * np.exp(-25 * t))
    if name == "ooh":  # cartoon "ooh" made of a few detuned voice-like tones
        t = _t(0.9)
        f = 220 * (1 + 0.08 * np.sin(np.pi * t / t[-1]))
        s = sum(np.sin(2 * np.pi * np.cumsum(f * d) / SR) for d in (1, 1.5, 2.01))
        return s * np.sin(np.pi * t / t[-1]) ** 1.5 * 0.35
    return np.zeros(1)


GAIN = {"boing": 0.35, "whoosh": 0.25, "scratch": 0.4, "rimshot": 0.45, "crash": 0.4, "ding": 0.2,
        "slide_up": 0.25, "slide_down": 0.25, "pop": 0.18, "thud": 0.35, "ooh": 0.3}


def mix_sfx(buf, events):
    for at, name in events:
        w = sfx_wave(name)
        a = int(at * SR)
        if 0 <= a < len(buf):
            b = min(a + len(w), len(buf))
            buf[a:b] += w[: b - a] * GAIN.get(name, 0.3)
    return buf


# ------------------------------------------------------------------ motion helpers
def bounce_in(t, t0, dur=0.5):
    """0 -> 1 with a gentle overshoot (ease-out-back), for slide-ins and pops."""
    if t < t0:
        return 0.0
    x = (t - t0) / dur
    if x >= 1:
        return 1.0
    c1 = 1.9
    return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2


def drop_in(t, t0, dur=0.6):
    """0 -> 1 like an object falling and bouncing twice (ease-out-bounce)."""
    if t < t0:
        return 0.0
    x = (t - t0) / dur
    if x >= 1:
        return 1.0
    n, d = 7.5625, 2.75
    if x < 1 / d:
        return n * x * x
    if x < 2 / d:
        x -= 1.5 / d; return n * x * x + 0.75
    if x < 2.5 / d:
        x -= 2.25 / d; return n * x * x + 0.9375
    x -= 2.625 / d; return n * x * x + 0.984375


def jump(t, t0):
    """(y_offset, sx, sy) for a cartoon jump with squash on landing."""
    x = t - t0
    if x < 0 or x > 0.75:
        return 0.0, 1.0, 1.0
    if x < 0.08:                      # anticipation squash
        k = x / 0.08
        return 0.0, 1 + 0.12 * k, 1 - 0.12 * k
    if x < 0.40:                      # in the air, stretched
        k = (x - 0.08) / 0.32
        return -110 * math.sin(math.pi * k), 0.92, 1.1
    k = (x - 0.40) / 0.35              # landing squash, wobble back
    s = 0.16 * math.exp(-7 * k) * math.cos(k * 14)
    return 0.0, 1 + s, 1 - s


def squash(t, t0):
    x = t - t0
    if x < 0 or x > 0.6:
        return 1.0, 1.0
    s = 0.2 * math.exp(-6 * x) * math.cos(x * 22)
    return 1 + s, 1 - s


def punch(t, t0):
    """Single quick zoom-in on a punchline, then a gentle ease back."""
    x = t - t0
    if x < 0 or x > 0.95:
        return 0.0
    if x < 0.08:
        return x / 0.08
    if x < 0.45:
        return 1.0
    return 1 - (x - 0.45) / 0.5


# ------------------------------------------------------------------ drawings
def _star(n, r1, r2, rot=0.0):
    pts = []
    for i in range(n * 2):
        r = r1 if i % 2 == 0 else r2
        a = math.pi * i / n + rot
        pts.append(f"{r*math.cos(a):.1f} {r*math.sin(a):.1f}")
    return "M" + " L".join(pts) + " Z"


def reaction(kind, t, t0, x, y):
    """Draw a reaction symbol near a character's head. (x, y) = top right of the head on screen."""
    age = t - t0
    if age < 0 or age > 1.6:
        return ""
    k = bounce_in(t, t0, 0.35)
    fade = 1.0 if age < 1.25 else max(0.0, 1 - (age - 1.25) / 0.35)
    o = ""
    if kind in ("shock", "jump"):
        o = (path("M-14 -95 L14 -95 L8 10 L-8 10 Z", P["terra"], 7) + ell(0, 40, 15, 15, P["terra"], 7))
        o = g(o, 0, 0, 1, r=8 * math.sin(age * 18) * math.exp(-3 * age))
    elif kind == "question":
        o = text(0, 30, "?", 150, P["teal_d"])
        o = g(o, 0, 0, 1, r=12 * math.sin(age * 6))
    elif kind == "sweat":
        dy = 60 * min(age / 1.2, 1)
        o = path("M0 -40 Q30 0 0 25 Q-30 0 0 -40 Z", "#8fd3ff", 6)
        o = g(o, -40, dy)
    elif kind == "steam":
        for i in range(3):
            ph = (age * 1.4 + i / 3) % 1
            o += ell(-70 + i * 70, 20 - ph * 130, 26 + 22 * ph, 22 + 18 * ph, "#f4f4f4", 6, extra=f'opacity="{(1-ph):.2f}"')
    elif kind == "dizzy":
        for i in range(3):
            a = age * 6 + i * 2.1
            o += g(path(_star(5, 26, 11), P["mustard"], 5), -110 + 70 * math.cos(a), 40 + 22 * math.sin(a))
    elif kind == "hearts":
        for i in range(3):
            ph = (age * 0.9 + i / 3) % 1
            o += g(path("M0 18 C-40 -10 -22 -40 0 -22 C22 -40 40 -10 0 18 Z", P["terra"], 5),
                   -90 + i * 55, -ph * 110, 1 + 0.3 * ph, opacity=1 - ph)
    elif kind == "sparkle_eyes":
        for i in range(4):
            a = i * math.pi / 2 + age * 2
            r = 60 + 15 * math.sin(age * 8 + i)
            o += g(path(_star(4, 24, 7), "#fff3b0", 4), -90 + r * math.cos(a), 40 + r * math.sin(a))
    else:
        return ""
    return g(o, x, y, 1.45 * k, opacity=fade)


def sticker(label, t, t0, t1, x=820, y=420):
    """Comic-book burst with text, popping in at t0 and out at t1."""
    if t < t0 or t > t1 + 0.25:
        return ""
    k = bounce_in(t, t0, 0.4)
    if t > t1:
        k *= max(0.0, 1 - (t - t1) / 0.25)
    size = 50 if len(label) <= 9 else 42
    w = max(200, size * 0.62 * len(label) + 70)
    burst = path(_star(13, w * 0.6, w * 0.47), P["mustard"], 8)
    inner = text(0, size * 0.35, label, size, INK)
    return g(burst + inner, x, y, k, r=-8 + 2 * math.sin(t * 3))
