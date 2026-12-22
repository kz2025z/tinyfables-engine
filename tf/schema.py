"""Episode format for Tiny Fables, and a normaliser that repairs small mistakes instead of failing.

An episode is a JSON file like episodes/ep002.json:

{
  "id": "ep002",
  "title": "The Crow Who Borrowed Feathers",
  "moral": ["Borrowed feathers fall off.", "Your own keep growing."],
  "cast": ["tiku", "pavo"],
  "shots": [
    {"scene": "market", "time": "day",
     "characters": [{"who": "tiku", "pos": "center", "expr": "sad", "pose": "hold", "holding": "phone"}],
     "props": [{"name": "likes", "value": "3", "pos": "top", "at": "three"}],
     "label": "3 likes",
     "effects": ["sparkle"],
     "lines": [{"speaker": "narr", "text": "Tiku the crow posted a selfie."}]}
  ],
  "teaser": {"who": "bholu", "text": "Tomorrow: Bholu says yes."},
  "youtube": {"title": "...", "description": "..."},
  "instagram": {"caption": "..."}
}
"""
import re

CHARACTERS = ["fen", "shelly", "tiku", "bholu", "zip", "pavo", "santa", "pip"]
SPEAKERS = ["narr"] + CHARACTERS
SCENES = ["den", "stall", "market", "rooftop", "park", "home", "workshop"]
TIMES = ["day", "evening", "night"]
POSITIONS = ["left", "center", "right"]
PROP_POSITIONS = ["left", "center", "right", "top", "top-left", "top-right", "ground-left", "ground-right", "table"]
EXPRESSIONS = ["normal", "happy", "excited", "worried", "sad", "surprised", "wince", "angry"]
POSES = ["down", "point", "wave", "hold", "type", "flop", "cheer", "think", "shrug"]
PROPS = ["phone", "laptop", "cup", "kettle", "book", "cake", "boxes", "mango", "stopwatch", "bag", "likes",
         "tabs", "lightbulb", "heart", "clock", "coins", "trophy", "calendar", "gift", "ringlight", "podcast",
         "sign", "plant", "money", "tree", "snowglobe", "stocking", "candycane", "list", "bell",
         "cookie", "sleigh"]
EFFECTS = ["sparkle", "rain", "hearts", "zzz", "shake", "smoke", "snow"]

ALIASES = {"frazzled": "worried", "nervous": "worried", "scared": "worried", "shocked": "surprised",
           "proud": "happy", "calm": "normal", "tired": "sad", "joyful": "happy", "neutral": "normal",
           "standing": "down", "idle": "down", "holding": "hold", "pointing": "point", "waving": "wave",
           "narrator": "narr", "banyan": "narr", "centre": "center", "middle": "center"}

def _pick(v, allowed, default):
    v = str(v or "").strip().lower()
    v = ALIASES.get(v, v)
    return v if v in allowed else default

def word_count(ep):
    n = sum(len(l["text"].split()) for s in ep["shots"] for l in s["lines"])
    n += len(" ".join(ep["moral"]).split()) + len(ep["teaser"]["text"].split())
    return n

def normalize(ep):
    """Return (episode, warnings). Raises ValueError only for unrecoverable problems."""
    w = []
    out = {"id": str(ep.get("id") or "ep000"), "title": str(ep.get("title") or "Untitled fable").strip()}
    moral = ep.get("moral") or ["Small steps.", "Big change."]
    if isinstance(moral, str):
        parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", moral) if p.strip()]
        moral = parts[:2] if len(parts) >= 2 else [moral, ""]
    out["moral"] = [str(moral[0]).strip(), str(moral[1]).strip() if len(moral) > 1 else ""]
    cast = [c for c in (_pick(c, CHARACTERS, None) for c in ep.get("cast", [])) if c]
    shots = []
    for i, s in enumerate(ep.get("shots", [])):
        lines = []
        for l in s.get("lines", []):
            txt = str(l.get("text", "")).strip()
            if not txt:
                continue
            spk = _pick(l.get("speaker"), SPEAKERS, "narr")
            line = {"speaker": spk, "text": txt}
            from . import fx as _fx
            if l.get("sfx"):
                sx_ = _pick(l.get("sfx"), _fx.SFX, None)
                if sx_:
                    line["sfx"] = sx_
            r = l.get("react")
            if isinstance(r, dict):
                rw, rk = _pick(r.get("who"), CHARACTERS, None), _pick(r.get("fx"), _fx.REACTIONS, None)
                if rw and rk:
                    line["react"] = {"who": rw, "fx": rk}
            if l.get("sticker"):
                line["sticker"] = str(l["sticker"]).strip()[:16]
            if l.get("punch"):
                line["punch"] = True
            if l.get("fx_at"):
                line["fx_at"] = str(l["fx_at"]).strip().lower()
            lines.append(line)
        if not lines:
            w.append(f"shot {i+1} had no lines and was dropped")
            continue
        chars = []
        used_pos = set()
        for c in s.get("characters", [])[:3]:
            who = _pick(c.get("who"), CHARACTERS, None)
            if not who:
                w.append(f"shot {i+1}: unknown character {c.get('who')!r} dropped")
                continue
            pos = _pick(c.get("pos"), POSITIONS, "center")
            if pos in used_pos:
                pos = next(p for p in POSITIONS if p not in used_pos)
            used_pos.add(pos)
            ch = {"who": who, "pos": pos, "expr": _pick(c.get("expr"), EXPRESSIONS, "normal"),
                  "pose": _pick(c.get("pose"), POSES, "down")}
            if c.get("holding"):
                hp = _pick(c.get("holding"), PROPS, None)
                if hp:
                    ch["holding"] = hp
                    ch["pose"] = "hold"
            chars.append(ch)
            if who not in cast:
                cast.append(who)
        # characters who speak in this shot must be visible
        for l in lines:
            if l["speaker"] != "narr" and l["speaker"] not in [c["who"] for c in chars]:
                free = [p for p in POSITIONS if p not in used_pos]
                if free:
                    chars.append({"who": l["speaker"], "pos": free[0], "expr": "normal", "pose": "down"})
                    used_pos.add(free[0])
        props = []
        for p in s.get("props", [])[:4]:
            name = _pick(p.get("name"), PROPS, None)
            if not name:
                w.append(f"shot {i+1}: unknown prop {p.get('name')!r} dropped")
                continue
            props.append({"name": name, "pos": _pick(p.get("pos"), PROP_POSITIONS, "top"),
                          "value": (str(p["value"])[:14] if p.get("value") is not None else None),
                          "at": (str(p.get("at")).strip().lower() if p.get("at") else None)})
        effects = [e for e in (_pick(e, EFFECTS, None) for e in s.get("effects", [])) if e]
        label = s.get("label")
        shots.append({"scene": _pick(s.get("scene"), SCENES, shots[-1]["scene"] if shots else "park"),
                      "time": _pick(s.get("time"), TIMES, "day"),
                      "characters": chars, "props": props, "effects": effects,
                      "label": str(label)[:22] if label else None, "lines": lines})
    if len(shots) < 3:
        raise ValueError("episode needs at least 3 shots with lines")
    if len(shots) > 8:
        w.append(f"{len(shots)} shots; trimmed to 8")
        shots = shots[:8]
    out["shots"] = shots
    # Christmas series: snow + fairy lights everywhere, and a small "Day 3 · Part B" badge
    out["festive"] = bool(ep.get("festive"))
    out["series_badge"] = str(ep.get("series_badge") or "").strip()[:28] or None
    out["cast"] = cast or ["shelly"]
    # the episode's hero: named in the script, else whoever speaks the most words
    hero = _pick(ep.get("hero"), CHARACTERS, None)
    if not hero:
        words = {}
        for s_ in shots:
            for l in s_["lines"]:
                if l["speaker"] in CHARACTERS:
                    words[l["speaker"]] = words.get(l["speaker"], 0) + len(l["text"].split())
        hero = max(words, key=words.get) if words else out["cast"][0]
    out["hero"] = hero
    # cute closing beat where the hero asks viewers to subscribe (set by render_batch for new renders)
    out["subscribe_end"] = bool(ep.get("subscribe_end"))
    tz = ep.get("teaser") or {}
    ttxt = str(tz.get("text") or "").strip()
    ttxt = re.sub(r"^(tomorrow|next( up)?|up next|coming up( next)?( later today)?|later today)\s*[:,\-–—]?\s*", "", ttxt, flags=re.I)
    out["teaser"] = {"who": _pick(tz.get("who"), CHARACTERS, out["cast"][0]),
                     "text": ttxt or "A new fable from Banyan Town.",
                     "mode": "tomorrow" if str(ep.get("teaser_mode", "tomorrow")) == "tomorrow" else "today"}
    yt = ep.get("youtube") or {}
    out["youtube"] = {"title": str(yt.get("title") or out["title"])[:95],
                      "description": str(yt.get("description") or "").strip()}
    ig = ep.get("instagram") or {}
    out["instagram"] = {"caption": str(ig.get("caption") or out["youtube"]["description"]).strip()[:2000]}
    n = word_count(out)
    if n < 60 or n > 130:
        w.append(f"narration is {n} words (aim for 75-115)")
    return out, w
