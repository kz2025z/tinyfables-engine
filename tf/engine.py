"""Turn one episode JSON into a finished 1080x1920 MP4: voices, music, animation, captions."""
import json, math, os, re, shutil, subprocess, tempfile
from functools import lru_cache
from multiprocessing import Pool

import numpy as np
import soundfile as sf
import cairosvg
from PIL import ImageFont

from . import art
from .art import P, INK, g, text, rect, path, ell
from .schema import normalize
from . import fx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT_PATH = os.path.join(ROOT, "assets", "fonts", "Poppins-Bold.ttf")
MODEL_DIR = os.environ.get("TF_MODEL_DIR", os.path.join(ROOT, "models"))
FPS = 30
SR = 24000

VOICES = {  # Kokoro voice, speed
    "narr": ("af_heart", 1.0), "fen": ("am_puck", 1.08), "shelly": ("bf_emma", 0.92),
    "tiku": ("am_michael", 1.12), "bholu": ("am_onyx", 0.92), "zip": ("am_fenrir", 1.15),
    "pavo": ("bm_george", 1.0), "santa": ("am_santa", 0.95), "pip": ("af_sky", 1.12),
}
CAP_COL = {"narr": "#ffffff", "fen": "#ffd2a8", "shelly": "#c9f2c0", "tiku": "#d6dcff",
           "bholu": "#ffe9a8", "zip": "#c8f7e1", "pavo": "#bfe6ff",
           "santa": "#ffc9c9", "pip": "#d4f7c5"}
X_POS = {"left": 270, "center": 540, "right": 810}

# closing beat: the episode's hero asks for a subscribe, in their own voice and personality
SUBSCRIBE_LINES = {
    "fen": "Psst. Subscribe. It's free. I checked.",
    "shelly": "Subscribe, dear. Take your time.",
    "tiku": "Subscribe! I need the numbers!",
    "bholu": "Would you maybe subscribe? Only if that's okay!",
    "zip": "Quick, subscribe before I forget!",
    "pavo": "Subscribe. You'd look great in my followers.",
    "santa": "Ho ho... subscribe! I'm making a list.",
    "pip": "Subscribe, please! Santa's watching!",
}

# ------------------------------------------------------------------ voice + timeline
@lru_cache(maxsize=1)
def _kokoro():
    from kokoro_onnx import Kokoro
    return Kokoro(os.path.join(MODEL_DIR, "kokoro-v1.0.onnx"), os.path.join(MODEL_DIR, "voices-v1.0.bin"))

def _trim(x, thr=0.01):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    return x[max(idx[0] - int(0.02 * SR), 0): min(idx[-1] + int(0.06 * SR), len(x))]

def build_voice(ep, work):
    """Synthesize every line; return timeline dict and write voice.wav."""
    plan = []
    for si, s in enumerate(ep["shots"]):
        for li, l in enumerate(s["lines"]):
            gap = (0.35 if si == 0 else 0.55) if li == 0 else 0.25
            plan.append((si, l["speaker"], l["text"], gap))
    m1, m2 = ep["moral"]
    plan.append(("moral", "narr", m1, 1.2))
    if m2:
        plan.append(("moral", "narr", m2, 0.25))
    prefix = "Tomorrow: " if ep["teaser"]["mode"] == "tomorrow" else "Coming up later today: "
    plan.append(("teaser", "narr", prefix + ep["teaser"]["text"], 0.8))
    if ep.get("subscribe_end"):
        hero = ep.get("hero") or ep["cast"][0]
        plan.append(("subscribe", hero, SUBSCRIBE_LINES.get(hero, "Subscribe for more Tiny Fables!"), 0.55))

    k = _kokoro()
    pace = float(os.environ.get("TF_PACE", "0.95"))  # 0.95 = 5% slower than the voice's natural speed
    buf = np.zeros(int(150 * SR), dtype=np.float32)
    t, lines = 0.0, []
    for shot, spk, txt, gap in plan:
        voice, speed = VOICES.get(spk, VOICES["narr"])
        t += gap
        line_start = t
        words_out = []
        # speak sentence by sentence with a short breath in between, for clearer delivery
        sentences = [x for x in re.split(r"(?<=[.!?…:])\s+", txt.strip()) if x]
        for si_, sent in enumerate(sentences):
            s, sr = k.create(sent, voice=voice, speed=speed * pace, lang="en-us")
            s = _trim(np.asarray(s, dtype=np.float32))
            a = int(t * SR)
            buf[a:a + len(s)] += s
            dur = len(s) / SR
            words = sent.split()
            wts = np.array([len(re.sub(r"[^\w]", "", w)) + 2.5 for w in words], float)
            edges = np.concatenate([[0], np.cumsum(wts)]) / wts.sum() * dur
            words_out += [{"w": w, "s": round(t + edges[i], 3), "e": round(t + edges[i + 1], 3)} for i, w in enumerate(words)]
            t += dur
            if si_ < len(sentences) - 1:
                t += 0.28 if sent[-1] in "?!" else 0.2
        lines.append({"shot": shot, "speaker": spk, "text": txt, "start": round(line_start, 3), "end": round(t, 3),
                      "words": words_out})
    total = t + 1.3
    if any(sh == "subscribe" for sh, *_ in plan):
        total = t + 1.6
    buf = buf[: int(total * SR)]
    buf = buf / (np.max(np.abs(buf)) + 1e-9) * 0.85
    sf.write(os.path.join(work, "voice.wav"), buf, SR)

    # shot start times
    starts = []
    for si in range(len(ep["shots"])):
        first = next(l for l in lines if l["shot"] == si)
        starts.append(0.0 if si == 0 else first["start"] - 0.3)
    moral_start = next(l for l in lines if l["shot"] == "moral")["start"] - 1.0
    teaser_start = next(l for l in lines if l["shot"] == "teaser")["start"] - 0.35
    tl = {"duration": round(total, 3), "lines": lines, "shot_starts": starts,
          "moral_start": moral_start, "teaser_start": teaser_start}
    sub = next((l for l in lines if l["shot"] == "subscribe"), None)
    if sub:
        tl["subscribe_start"] = sub["start"] - 0.3
        tl["subscribe_tap"] = round(sub["end"] + 0.15, 3)       # the paw taps once the hero has asked
        tl["duration"] = round(max(total, sub["end"] + 1.6), 3)
    json.dump(tl, open(os.path.join(work, "timeline.json"), "w"), indent=1)
    return tl

# ------------------------------------------------------------------ audio mix
def _env(n, a=0.01, r=0.3):
    e = np.ones(n)
    na, nr = min(int(a * SR), n // 2), min(int(r * SR), n // 2)
    if na: e[:na] = np.linspace(0, 1, na)
    if nr: e[-nr:] *= np.linspace(1, 0, nr)
    return e

def _midi(m):
    return 440 * 2 ** ((m - 69) / 12)

def _pluck(f, dur=1.2, decay=3.0):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = np.sin(2*np.pi*f*tt) + 0.35*np.sin(4*np.pi*f*tt) + 0.12*np.sin(6*np.pi*f*tt)
    return s * np.exp(-decay * tt) * _env(n, 0.004, 0.05)

def _bell(f, dur=2.5):
    n = int(dur * SR); tt = np.arange(n) / SR
    s = sum(a*np.sin(2*np.pi*f*r*tt)*np.exp(-d*tt) for r, a, d in ((1, 1, 1.6), (2.76, .45, 2.6), (5.4, .25, 4), (8.9, .12, 6)))
    return s * _env(n, 0.002, 0.1)

def _place(buf, sig, at, gain):
    a = int(at * SR)
    if a < 0 or a >= len(buf): return
    b = min(a + len(sig), len(buf))
    buf[a:b] += sig[: b - a] * gain

# a few chord progressions so episodes don't all sound identical
PROGRESSIONS = [
    [[48, 55, 59, 64], [45, 52, 55, 60], [41, 48, 52, 57], [43, 50, 55, 59]],
    [[41, 48, 52, 57], [43, 50, 55, 59], [45, 52, 55, 60], [40, 47, 52, 55]],
    [[45, 52, 55, 60], [41, 48, 52, 57], [48, 55, 59, 64], [43, 50, 55, 59]],
]

def build_mix(ep, tl, work, pop_times, sfx_events=()):
    voice, _ = sf.read(os.path.join(work, "voice.wav"))
    N = len(voice); T = N / SR; t = np.arange(N) / SR
    seed = sum(ord(c) for c in ep["id"])
    chords = PROGRESSIONS[seed % len(PROGRESSIONS)]
    bpm = 80 + seed % 10
    music = np.zeros(N); beat = 60 / bpm; bar = 4 * beat
    for ci, start in enumerate(np.arange(0, T, bar)):
        ch = chords[ci % 4]
        n = int(min(bar + 0.6, T - start) * SR)
        if n <= 0: break
        tt = np.arange(n) / SR
        pad = sum(np.sin(2*np.pi*_midi(m)*tt) * (0.6 + 0.4*np.sin(2*np.pi*0.3*tt + m)) for m in ch)
        pad += 0.3 * sum(np.sin(2*np.pi*_midi(m)*1.003*tt) for m in ch)
        _place(music, pad * _env(n, 0.4, 0.6) * 0.05, start, 1)
        arp = [ch[1]+12, ch[2]+12, ch[3]+12, ch[2]+12, ch[1]+24, ch[3]+12, ch[2]+12, ch[3]+12]
        for i, m in enumerate(arp):
            _place(music, _pluck(_midi(m), 1.0, 4.0), start + i * beat / 2, 0.07)
    duck = np.ones(N)
    for l in tl["lines"]:
        duck[max(int((l["start"] - .15) * SR), 0): int((l["end"] + .25) * SR)] = 0.45
    k = int(0.12 * SR)
    duck = np.convolve(duck, np.ones(k) / k, mode="same")
    music *= duck * np.clip(t / 0.6, 0, 1) * np.clip((T - t) / 1.2, 0, 1)
    sfx = np.zeros(N)
    _place(sfx, _pluck(_midi(72), 1.2, 3.0), 0.0, 0.25)
    _place(sfx, _pluck(_midi(79), 1.4, 2.5), 0.12, 0.22)
    for pt in pop_times:
        tt = np.arange(int(0.07 * SR)) / SR
        _place(sfx, np.sin(2*np.pi*820*tt*(1 - 3*tt)) * np.exp(-55*tt), pt, 0.16)
    moral = next(l for l in tl["lines"] if l["shot"] == "moral")["start"]
    for i, m in enumerate((84, 88, 91)):
        _place(sfx, _bell(_midi(m)), moral - 0.95 + i * 0.12, 0.16)
    if tl.get("subscribe_start") is not None:
        tap = tl["subscribe_tap"]
        tt = np.arange(int(0.05 * SR)) / SR
        _place(sfx, np.sin(2*np.pi*1500*tt) * np.exp(-90*tt), tap, 0.25)
        _place(sfx, _bell(_midi(88), 1.6), tap + 0.08, 0.2)
        _place(sfx, _bell(_midi(95), 1.6), tap + 0.2, 0.14)
    fx.mix_sfx(sfx, sfx_events)
    mix = voice + music + sfx
    mix = mix / (np.max(np.abs(mix)) + 1e-9) * 0.9
    sf.write(os.path.join(work, "mix.wav"), np.stack([mix, mix], 1), SR)

# ------------------------------------------------------------------ animation helpers
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)

def pop(t, t0, dur=0.35):
    if t < t0: return 0.0
    x = (t - t0) / dur
    if x >= 1: return 1.0
    return max(0.0, 1 + 0.25 * math.sin(math.pi * x) * (1 - x) - (1 - x) ** 3)

def blink(t, off=0.0, every=3.3):
    return 0.08 if ((t + off) % every) < 0.11 else 1.0

PROP_XY = {"top": (540, 450), "center": (540, 450), "top-left": (230, 480), "left": (230, 480),
           "top-right": (850, 480), "right": (850, 480)}

class Episode:
    def __init__(self, ep, tl, work):
        self.ep, self.tl = ep, tl
        self.dur = tl["duration"]
        self.nf = int(self.dur * FPS)
        voice, _ = sf.read(os.path.join(work, "voice.wav"))
        hop = SR // FPS
        rms = np.array([np.sqrt(np.mean(voice[i*hop:(i+1)*hop] ** 2)) if i*hop < len(voice) else 0 for i in range(self.nf + 2)])
        voiced = rms[rms > 0.01]
        self.rms = rms / ((np.percentile(voiced, 90) if len(voiced) else 1) + 1e-9)
        self.font = ImageFont.truetype(FONT_PATH, 78)
        # shot boundaries (index, start)
        self.bounds = [(i, s) for i, s in enumerate(tl["shot_starts"])] + [("moral", tl["moral_start"]), ("teaser", tl["teaser_start"])]
        if tl.get("subscribe_start") is not None:
            self.bounds.append(("subscribe", tl["subscribe_start"]))
        self.prop_times = {}
        self.pop_times = []
        for si, s in enumerate(ep["shots"]):
            st = tl["shot_starts"][si]
            words = [w for l in tl["lines"] if l["shot"] == si for w in l["words"]]
            for pi, p in enumerate(s["props"]):
                t0 = st + 0.2 + pi * 0.25
                if p.get("at"):
                    key = re.sub(r"[^\w]", "", p["at"])
                    hit = next((w for w in words if key and key in re.sub(r"[^\w]", "", w["w"].lower())), None)
                    if hit:
                        t0 = hit["s"] - 0.05
                self.prop_times[(si, pi)] = t0
                self.pop_times.append(t0)
        self._cur_shot = 0
        self.fx_react, self.fx_stickers, self.fx_punch, self.sfx_events, self.enter = [], [], [], [], {}
        if fx.ON:
            self._plan_fx()

    def _plan_fx(self):
        ep, tl = self.ep, self.tl
        for si, s in enumerate(ep["shots"]):
            st = tl["shot_starts"][si]
            tls = [l for l in tl["lines"] if l["shot"] == si]
            for l_ep, l_tl in zip(s["lines"], tls):
                t0 = l_tl["start"]
                key = re.sub(r"[^\w]", "", str(l_ep.get("fx_at") or "").lower())
                if key:
                    hit = next((w for w in l_tl["words"] if key in re.sub(r"[^\w]", "", w["w"].lower())), None)
                    if hit:
                        t0 = hit["s"]
                r = l_ep.get("react")
                if r:
                    self.fx_react.append((t0, si, r["who"], r["fx"]))
                if l_ep.get("sfx"):
                    self.sfx_events.append((max(t0 - 0.03, 0), l_ep["sfx"]))
                elif r and r["fx"] in ("shock", "jump"):
                    self.sfx_events.append((max(t0 - 0.03, 0), "boing"))
                if l_ep.get("sticker"):
                    self.fx_stickers.append((t0, si, min(l_tl["end"] + 0.3, t0 + 2.2), l_ep["sticker"]))
                if l_ep.get("punch"):
                    self.fx_punch.append(t0)
            if si > 0:
                prev = {c["who"] for c in ep["shots"][si - 1]["characters"]}
                new = [c for c in s["characters"] if c["who"] not in prev]
                for c in new:
                    self.enter[(si, c["who"])] = (st, -1 if X_POS[c["pos"]] < 540 else 1)
                if new:
                    self.sfx_events.append((st, "whoosh"))

    def shot_at(self, t):
        cur = self.bounds[0]
        for b in self.bounds:
            if t >= b[1]:
                cur = b
        return cur

    def next_start(self, key):
        keys = [b[0] for b in self.bounds]
        i = keys.index(key)
        return self.bounds[i + 1][1] if i + 1 < len(self.bounds) else self.dur

    def speaker_at(self, t):
        for l in self.tl["lines"]:
            if l["start"] - 0.02 <= t <= l["end"]:
                return l["speaker"]
        return None

    def mouth(self, who, t, f):
        return float(np.clip(self.rms[f] * 0.9, 0, 1)) if self.speaker_at(t) == who else 0.0

    # -------------------------------------------------------------- drawing
    def draw_character(self, c, t, f, base_y, scale, others_x, crowd=False):
        fn = art.CHARACTERS[c["who"]]
        x = X_POS[c["pos"]]
        if crowd:
            x = {"left": 210, "center": 540, "right": 870}[c["pos"]]
            scale *= 0.8
        look = (0, 6)
        if others_x:
            look = (9 if np.mean(others_x) > x else -9, 4)
        off = sum(map(ord, c["who"])) % 7 * 0.37
        bob = 4 * math.sin(t * 2.2 + off)
        dy, sx, sy = 0.0, 1.0, 1.0
        expr = c["expr"]
        if fx.ON:
            si_ = self._cur_shot
            if (si_, c["who"]) in self.enter:
                t0, side = self.enter[(si_, c["who"])]
                x += side * (1 - fx.bounce_in(t, t0, 0.6)) * 760
            for (t0, rs, who, kind) in self.fx_react:
                if who != c["who"] or rs != si_:
                    continue
                if kind in ("shock", "jump"):
                    jy, jx, js = fx.jump(t, t0)
                    dy += jy; sx *= jx; sy *= js
                    if 0 <= t - t0 < 1.2 and kind == "shock":
                        expr = "surprised"
                else:
                    qx, qy = fx.squash(t, t0)
                    sx *= qx; sy *= qy
        body = fn(self.mouth(c["who"], t, f), blink(t, off), expr, c["pose"], look, t)
        if c.get("holding"):
            hx, hy = art.HOLD_HAND
            body += g(art.PROPS[c["holding"]](None, t), hx + 20, hy - 40, 0.55)
        return g(body, x, base_y + bob * 0.3 + dy * scale, scale * sy, sx=scale * sx)

    def draw_prop(self, si, pi, p, t, base_y, has_front, used=()):
        k = pop(t, self.prop_times[(si, pi)])
        if k <= 0:
            return ""
        fn = art.PROPS[p["name"]]
        body = fn(p.get("value"), t)
        pos = p["pos"]
        drop = 0.0
        if fx.ON and pos not in PROP_XY:
            drop = -(1 - fx.drop_in(t, self.prop_times[(si, pi)] - 0.1, 0.6)) * 520
            k = 1.0
            base_y = base_y + drop
        if pos in PROP_XY:
            x, y = PROP_XY[pos]
            return g(body, x, y + 8 * math.sin(t * 2 + x), k * 1.15)
        if pos == "ground-left":
            return g(body, 160, base_y - 40, k * 0.8)
        if pos == "ground-right":
            return g(body, 920, base_y - 40, k * 0.8)
        # table: in front of the counter, or on the floor in a free spot
        if has_front:
            return g(body, 540, 1150 + drop, k * 0.75)
        free = [p_ for p_ in ("center", "right", "left") if p_ not in used]
        x = X_POS[free[0]] if free else 540
        return g(body, x, base_y - 30, k * 0.75)

    def draw_effects(self, effects, t, chars):
        o = ""
        if "sparkle" in effects:
            for i in range(10):
                x, y = ((i * 0.618) % 1) * 1000 + 40, ((i * 0.3819 + 0.2) % 1) * 900 + 300
                k = 0.5 + 0.5 * math.sin(t * 5 + i * 1.7)
                r = 18 * k + 4
                o += path(f"M{x} {y-r} Q{x} {y} {x+r} {y} Q{x} {y} {x} {y+r} Q{x} {y} {x-r} {y} Q{x} {y} {x} {y-r} Z", "#fff3b0", 3)
        if "rain" in effects:
            for i in range(60):
                x = ((i * 0.618) % 1) * 1080
                y = ((i * 0.37 + t * 1.6) % 1) * 1920
                o += path(f"M{x:.0f} {y:.0f} l-12 40", "none", 5, "#9ec9ff", extra='opacity="0.7"')
        if "hearts" in effects:
            for i in range(8):
                ph = (t * 0.35 + i / 8) % 1
                x = 160 + ((i * 0.618) % 1) * 760 + 30 * math.sin(t * 2 + i)
                o += g(art.prop_heart(), x, 1250 - ph * 900, 0.35, opacity=1 - ph)
        if "zzz" in effects and chars:
            x = X_POS[chars[0]["pos"]] + 90
            for i in range(3):
                ph = (t * 0.5 + i / 3) % 1
                o += text(x + ph * 80, 640 - ph * 220, "z", 50 + 30 * ph, INK, extra=f'opacity="{1-ph:.2f}"')
        if "smoke" in effects:
            for i in range(6):
                ph = (t * 0.5 + i / 6) % 1
                o += ell(560 + 60 * ph + 25 * math.sin(ph * 6 + i), 1000 - ph * 500, 25 + ph * 50, 25 + ph * 50,
                         "#9aa0a6", 0, extra=f'opacity="{0.5*(1-ph):.2f}"')
        return o

    def draw_shot(self, si, t, f):
        s = self.ep["shots"][si]
        self._cur_shot = si
        base_y, scale = art.SCENE_BASE[s["scene"]]
        ev = 1.0 if s["time"] == "evening" else 0.0
        ni = 1.0 if s["time"] == "night" else 0.0
        o = art.SCENES[s["scene"]](ev, ni, t)
        xs = [X_POS[c["pos"]] for c in s["characters"]]
        for c in sorted(s["characters"], key=lambda c: c["pos"] == "center"):
            others = [X_POS[d["pos"]] for d in s["characters"] if d is not c]
            o += self.draw_character(c, t, f, base_y, scale, others, crowd=len(s["characters"]) >= 3)
        front = art.SCENE_FRONT.get(s["scene"])
        if front:
            o += front(t)
        for pi, p in enumerate(s["props"]):
            o += self.draw_prop(si, pi, p, t, base_y, bool(front), [c["pos"] for c in s["characters"]])
        o += self.draw_effects(s["effects"], t, s["characters"])
        o += art.tint(ev * 0.6, ni if s["scene"] != "rooftop" else 0)
        if self.ep.get("festive") or "snow" in s["effects"]:
            outdoor = s["scene"] in ("stall", "market", "park", "rooftop")
            o += art.snow(t, 55 if outdoor else 0, base_y + 10 if outdoor else None)
            win = {"home": (640, 240, 320, 300), "den": (120, 230, 420, 380), "workshop": (110, 230, 380, 360)}.get(s["scene"])
            if win:  # snow falling outside the window
                x, y, w, h = win
                o += (f'<clipPath id="win{si}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="20"/></clipPath>'
                      f'<g clip-path="url(#win{si})">{art.snow(t * 0.8, 60)}</g>')
            o += art.fairy_lights(t, 175)
        if fx.ON:
            crowd = len(s["characters"]) >= 3
            for (t0, rs, who, kind) in self.fx_react:
                c = next((c for c in s["characters"] if c["who"] == who), None)
                if rs != si or not c:
                    continue
                x = {"left": 210, "center": 540, "right": 870}[c["pos"]] if crowd else X_POS[c["pos"]]
                sc = scale * (0.8 if crowd else 1)
                o += fx.reaction(kind, t, t0, x + 150 * sc, base_y - (660 if kind in ('shock', 'jump', 'question') else 560) * sc)
            for (t0, rs, t1, label) in self.fx_stickers:
                if rs == si:
                    o += fx.sticker(label, t, t0, t1)
        if s.get("label"):
            k = pop(t, self.tl["shot_starts"][si] + 0.15, 0.3)
            if k > 0:
                lab = s["label"]
                w = self.font.getlength(lab) * 0.75 + 80
                o += g(rect(-w / 2, -55, w, 110, P["mustard"], 55) + text(0, 22, lab, 58, INK), 540, 270, k)
        return o

    def draw_moral(self, t):
        st = self.tl["moral_start"]
        lt = t - st
        o = f'<rect width="1080" height="1920" fill="{P["cream"]}"/>'
        for i in range(9):
            ph = (lt * 0.12 + i / 9) % 1
            o += art.leaf_shape((i * 137) % 1080 + 40 * math.sin(lt + i), -80 + ph * 2000, 1.4, lt * 40 + i * 50,
                                P["leaf_l"] if i % 2 else P["leaf"])
        k = pop(t, st + 0.1, 0.45)
        if k > 0:
            m1, m2 = self.ep["moral"]
            ml = [l for l in self.tl["lines"] if l["shot"] == "moral"]
            card = (rect(-450, -330, 900, 660, "#ffffff", 48, 10) + rect(-150, -380, 300, 96, P["teal"], 48)
                    + text(0, -316, "MORAL", 50, "#ffffff"))
            parts = [(m1, INK, ml[0]["start"])]
            if m2 and len(ml) > 1:
                parts.append((m2, P["terra"], ml[1]["start"]))
            size, blocks = self._layout([p[0] for p in parts])
            lh = size * 1.18
            total = sum(len(b) for b in blocks) * lh + (len(blocks) - 1) * size * 0.4
            y = -total / 2 + size * 0.85 + 20
            for (txt, col, t0), b in zip(parts, blocks):
                kk = pop(t, t0 - 0.05, 0.3)
                grp = "".join(text(0, i * lh, ln, size, col) for i, ln in enumerate(b))
                if kk:
                    card += g(grp, 0, y, kk)
                y += len(b) * lh + size * 0.4
            o += g(card, 540, 860, k)
            for i, who in enumerate(self.ep["cast"][:2]):
                o += g(art.CHARACTERS[who](0, blink(t, i), "happy", "down", (0, 0), t), 300 + i * 480, 1640, 0.45)
        return o

    def _layout(self, texts, maxw=800, maxh=470):
        for size in (104, 94, 84, 76, 68, 60):
            f = ImageFont.truetype(FONT_PATH, size)
            blocks = []
            for s in texts:
                words, lines, cur = s.split(), [], []
                for w in words:
                    if cur and f.getlength(" ".join(cur + [w])) > maxw:
                        lines.append(" ".join(cur)); cur = [w]
                    else:
                        cur.append(w)
                lines.append(" ".join(cur))
                blocks.append(lines)
            h = sum(len(b) for b in blocks) * size * 1.18 + (len(blocks) - 1) * size * 0.4
            if h <= maxh and all(f.getlength(l) <= maxw for b in blocks for l in b):
                return size, blocks
        return 60, blocks

    def _fit(self, s):
        for size in (104, 92, 82, 72):
            if ImageFont.truetype(FONT_PATH, size).getlength(s) <= 820:
                return size
        return 72

    def _wrap(self, s, size, col):
        f = ImageFont.truetype(FONT_PATH, size)
        if f.getlength(s) <= 820:
            return text(0, size * 0.35, s, size, col)
        words, l1 = s.split(), []
        while words and f.getlength(" ".join(l1 + [words[0]])) <= 820:
            l1.append(words.pop(0))
        return text(0, -size * 0.25, " ".join(l1), size, col) + text(0, size * 0.95, " ".join(words), size, col)

    def draw_teaser(self, t, f):
        st = self.tl["teaser_start"]
        lt = t - st
        o = f'<rect width="1080" height="1920" fill="{P["lilac"]}"/>'
        for i in range(14):
            a = i / 14 * 2 * math.pi + lt * 0.2
            o += path(f"M540 900 L{540+1400*math.cos(a):.0f} {900+1400*math.sin(a):.0f} L{540+1400*math.cos(a+0.2):.0f} {900+1400*math.sin(a+0.2):.0f} Z", "#d8c3e6", 0)
        k = max(pop(t, st + 0.05, 0.4), 0.01)
        pill = "TOMORROW" if self.ep["teaser"]["mode"] == "tomorrow" else "LATER TODAY"
        o += g(rect(-240, -55, 480, 110, P["mustard"], 55) + text(0, 20, pill, 54, INK), 540, 355, k)
        who = self.ep["teaser"]["who"]
        kc = max(pop(t, st + 0.15, 0.45), 0.01)
        o += g(art.CHARACTERS[who](0, blink(t, 0.3), "excited", "wave", (0, 0), t), 540, 1300, 1.05 * kc)
        return o

    def draw_subscribe(self, t, f):
        st = self.tl["subscribe_start"]
        lt = t - st
        tap = self.tl["subscribe_tap"] - st
        o = f'<rect width="1080" height="1920" fill="{P["sky"]}"/>'
        # soft floating hearts and sparkles
        for i in range(10):
            ph = (lt * 0.18 + i / 10) % 1
            x = (i * 211) % 1000 + 40 + 30 * math.sin(lt * 1.3 + i)
            y = 1950 - ph * 2100
            if i % 2:
                o += g(path("M0 18 C-40 -10 -22 -42 0 -22 C22 -42 40 -10 0 18 Z", P["pink"], 5), x, y, 0.9)
            else:
                o += g(path("M0 -22 L6 -6 L22 0 L6 6 L0 22 L-6 6 L-22 0 L-6 -6 Z", P["mustard"], 4), x, y, 0.9)
        if self.ep.get("festive"):
            o += art.snow(t, 45)
        # header pill
        kh = max(pop(t, st + 0.05, 0.4), 0.01)
        o += g(rect(-300, -55, 600, 110, P["mustard"], 55) + text(0, 20, "LIKED THIS ONE?", 54, INK), 540, 300, kh)
        # the hero, waving and talking
        who = self.ep.get("hero") or self.ep["cast"][0]
        done = lt >= tap
        kc = max(pop(t, st + 0.1, 0.45), 0.01)
        bob = 6 * math.sin(t * 3)
        o += g(art.CHARACTERS[who](self.mouth(who, t, f), blink(t, 0.3), "happy" if done else "excited",
                                   "cheer" if done else "wave", (0, 6), t), 540, 1340 + bob, 0.92 * kc)
        # the button below the captions: red SUBSCRIBE, grey SUBSCRIBED after the tap
        BX, BY = 500, 560   # kept above the Shorts and Reels title overlay at the bottom
        kb = max(pop(t, st + 0.35, 0.4), 0.01)
        press = 0.9 if tap - 0.05 <= lt < tap + 0.12 else 1.0
        if not done:
            btn = rect(-300, -80, 600, 160, P["red"], 80, 9) + path("M-232 -32 L-232 32 L-178 0 Z", "#ffffff", 5) + text(28, 24, "SUBSCRIBE", 66, "#ffffff")
            pulse = 1 + 0.04 * math.sin(lt * 9)
        else:
            btn = rect(-300, -80, 600, 160, "#e9e3dc", 80, 9) + path("M-250 0 L-222 28 L-176 -26", "none", 14, P["teal_d"]) + text(28, 22, "SUBSCRIBED", 58, INK)
            pulse = 1
        o += g(btn, BX, BY, kb * press * pulse)
        # bell beside it, rings after the tap
        ring = 16 * math.sin(lt * 26) * math.exp(-3 * (lt - tap)) if done else 0
        bell = (path("M-48 30 Q-50 -40 0 -50 Q50 -40 48 30 L62 46 L-62 46 Z", P["mustard"], 7)
                + ell(0, 60, 14, 12, P["mustard"], 6) + ell(0, -56, 9, 9, P["mustard"], 5))
        o += g(bell, BX + 410, BY - 10, max(pop(t, st + 0.45, 0.4), 0.01) * 0.95, ring)
        if done:
            kk = max(0.0, 1 - (lt - tap) / 0.9)
            r = 240 + 220 * min((lt - tap) / 0.5, 1)
            for i in range(10):
                a = i / 10 * 2 * math.pi
                if kk > 0:
                    o += g(path("M0 -18 L5 -5 L18 0 L5 5 L0 18 L-5 5 L-18 0 L-5 -5 Z", P["mustard"], 4),
                           BX + r * math.cos(a), BY + r * 0.45 * math.sin(a), kk * 1.2)
        # a little paw slides in from the corner and taps
        if lt < tap + 0.5:
            ky = 1 - ease((lt - (tap - 0.7)) / 0.6)
            dip = 16 if tap - 0.06 <= lt < tap + 0.1 else 0
            paw = (ell(0, 0, 46, 40, "#ffffff", 7) + ell(-30, -40, 15, 13, "#ffffff", 6)
                   + ell(0, -50, 15, 13, "#ffffff", 6) + ell(30, -40, 15, 13, "#ffffff", 6)
                   + ell(0, 6, 18, 14, P["pink"], 0))
            fade = 1 - max(0, (lt - tap - 0.25) / 0.25)
            o += g(paw, BX + 170 + 420 * ky, BY + 60 + 120 * ky + dip, 1.0, -20, opacity=max(fade, 0))
        return o

    def captions(self, t):
        lines = self.tl["lines"]
        for li, l in enumerate(lines):
            if l["shot"] == "moral":
                continue
            nxt = lines[li + 1]["start"] if li + 1 < len(lines) else self.dur
            if not (l["start"] - 0.05 <= t <= min(l["end"] + 0.35, nxt - 0.02)):
                continue
            chunks, cur = [], []
            for w in l["words"]:
                cur.append(w)
                if w["w"][-1] in ".,?:!;" or len(cur) >= 3 or len(" ".join(x["w"] for x in cur)) > 15:
                    chunks.append(cur); cur = []
            if cur: chunks.append(cur)
            chunk = chunks[0]
            for c in chunks:
                if t >= c[0]["s"] - 0.05:
                    chunk = c
            widths = [self.font.getlength(w["w"]) for w in chunk]
            sp = self.font.getlength(" ")
            x = -(sum(widths) + sp * (len(chunk) - 1)) / 2
            base = CAP_COL.get(l["speaker"], "#ffffff")
            common = 'font-family="Poppins" font-weight="bold" font-size="78" text-anchor="start"'
            st_, fi = "", ""
            for w, wd in zip(chunk, widths):
                col = P["mustard"] if w["s"] - 0.02 <= t < w["e"] else base
                ww = art.esc(w["w"])
                st_ += f'<text x="{x:.1f}" y="0" {common} fill="{INK}" stroke="{INK}" stroke-width="18" stroke-linejoin="round">{ww}</text>'
                fi += f'<text x="{x:.1f}" y="0" {common} fill="{col}">{ww}</text>'
                x += wd + sp
            return g(st_ + fi, 540, 1420, max(pop(t, chunk[0]["s"] - 0.05, 0.22), 0.01))
        return ""

    def watermark(self):
        o = rect(40, 90, 252, 62, "#ffffff", 31, 5, extra='fill-opacity="0.85"') + text(166, 132, "Tiny Fables", 32, P["teal_d"])
        b = self.ep.get("series_badge")
        if b:
            w = self.font.getlength(b) * 0.42 + 56
            o += rect(1040 - w, 90, w, 62, P["santa"], 31, 5) + text(1040 - w / 2, 133, b, 32, "#ffffff")
        return o

    def frame_svg(self, f, layer=None):
        t = f / FPS
        key, st = self.shot_at(t)
        lt = t - st
        span = max(self.next_start(key) - st, 0.1)
        z = (1.0 + 0.045 * min(lt / span, 1.0)) * (1.0 + 0.06 * (1 - ease(lt / 0.3)))
        if self.fx_punch:
            z *= 1 + 0.12 * max(fx.punch(t, p) for p in self.fx_punch)
        if key == "moral":
            body = self.draw_moral(t)
        elif key == "teaser":
            body = self.draw_teaser(t, f)
        elif key == "subscribe":
            body = self.draw_subscribe(t, f)
        else:
            body = self.draw_shot(key, t, f)
            if "shake" in self.ep["shots"][key]["effects"]:
                body = g(body, 6 * math.sin(t * 50), 4 * math.cos(t * 43))
        body = f'<g transform="translate(540 900) scale({z:.4f}) translate(-540 -900)">{body}</g>'
        if layer == "art":
            return _svg(body)
        if layer == "overlay":
            return _svg(self.watermark() + self.captions(t))
        return _svg(body + self.watermark() + self.captions(t))

def _svg(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920" viewBox="0 0 1080 1920">{body}</svg>'

_EP = None
def _init(ep, tl, work):
    global _EP
    _EP = Episode(ep, tl, work)

STYLE = os.environ.get("TF_STYLE", "crayon")

def _render(args):
    f, outdir = args
    path = os.path.join(outdir, f"{f:05d}.png")
    if STYLE != "crayon":
        cairosvg.svg2png(bytestring=_EP.frame_svg(f).encode(), write_to=path)
        return f
    import io
    import numpy as np
    from PIL import Image
    from .crayon import crayon
    art = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=_EP.frame_svg(f, "art").encode()))).convert("RGB")
    over = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=_EP.frame_svg(f, "overlay").encode()))).convert("RGBA")
    img = Image.fromarray(crayon(np.asarray(art), frame=f)).convert("RGBA")
    Image.alpha_composite(img, over).convert("RGB").save(path, compress_level=1)
    return f

def render_episode(ep_raw, out_mp4, keep_work=False, frames=None, log=print):
    ep, warnings = normalize(ep_raw)
    for w in warnings:
        log(f"  warning: {w}")
    work = tempfile.mkdtemp(prefix=f"tf_{ep['id']}_")
    try:
        tl = build_voice(ep, work)
        epo = Episode(ep, tl, work)
        build_mix(ep, tl, work, epo.pop_times, epo.sfx_events)
        fdir = os.path.join(work, "frames"); os.makedirs(fdir)
        todo = frames if frames is not None else range(epo.nf)
        with Pool(os.cpu_count() or 2, initializer=_init, initargs=(ep, tl, work)) as pool:
            for _ in pool.imap_unordered(_render, [(f, fdir) for f in todo], chunksize=8):
                pass
        if frames is not None:
            return work
        subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", str(FPS),
                        "-i", os.path.join(fdir, "%05d.png"), "-i", os.path.join(work, "mix.wav"),
                        "-af", "highpass=f=70,equalizer=f=3000:t=q:w=1.0:g=3,equalizer=f=250:t=q:w=1.0:g=-2,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120,loudnorm=I=-14:TP=-1.5:LRA=11", "-c:v", "libx264", "-preset", "veryfast",
                        "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                        "-shortest", "-movflags", "+faststart", out_mp4], check=True)
        log(f"  rendered {ep['id']} ({tl['duration']:.1f}s)")
        return {"duration": tl["duration"], "warnings": warnings}
    finally:
        if not keep_work and frames is None:
            shutil.rmtree(work, ignore_errors=True)
