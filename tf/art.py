"""Tiny Fables vector art library: characters, props and scenes, drawn as SVG in code.

Flat 2D style, thick rounded outlines. Every character is drawn with its origin at the
bottom centre of the body, roughly 600 px tall at scale 1.
"""
import math

INK = "#2b1d1a"
SW = 8
P = {
    "orange": "#e8833a", "cream": "#fff4e6", "teal": "#2a9d8f", "teal_d": "#1f7a6f",
    "mustard": "#e9b949", "terra": "#d0623f", "green": "#7cb870", "green_d": "#4f8a4b",
    "green_dd": "#3d6e3a", "plastron": "#f0d79a", "wood": "#b5713d", "wood_d": "#8a522a",
    "wall": "#f6e7c8", "sky": "#bfe3e0", "crow": "#2f3245", "crow_l": "#454a63",
    "leaf": "#3f7d4e", "leaf_l": "#5b9a5f", "trunk": "#8c6a4f", "pink": "#f2a3a0",
    "grey": "#9aa5b1", "grey_d": "#7d8894", "monkey": "#8b5a3c", "peach": "#f1c9a0",
    "peacock": "#1d6fa5", "peacock_l": "#2f8fca", "lilac": "#cdb4db", "neon": "#3ddc97",
    "red": "#e63946", "white": "#ffffff", "river": "#7fc8d8",
}

# ------------------------------------------------------------------ primitives
def g(content, x=0, y=0, s=1.0, r=0.0, sx=None, opacity=None):
    sx = s if sx is None else sx
    op = f' opacity="{opacity:.2f}"' if opacity is not None else ""
    return f'<g transform="translate({x:.1f},{y:.1f}) rotate({r:.2f}) scale({sx:.3f},{s:.3f})"{op}>{content}</g>'

def path(d, fill, sw=SW, stroke=INK, extra=""):
    return (f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" '
            f'stroke-linejoin="round" stroke-linecap="round" {extra}/>')

def ell(cx, cy, rx, ry, fill, sw=SW, stroke=INK, extra=""):
    return (f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{max(rx,0.5):.1f}" ry="{max(ry,0.5):.1f}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')

def rect(x, y, w, h, fill, rx=12, sw=SW, stroke=INK, extra=""):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="{sw}" {extra}/>')

def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

def text(x, y, s, size, fill=INK, weight="bold", anchor="middle", extra=""):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="Poppins" font-weight="{weight}" '
            f'font-size="{size}" fill="{fill}" text-anchor="{anchor}" {extra}>{esc(s)}</text>')

def limb(x0, y0, x1, y1, color, w=44, bend=20):
    mx = (x0 + x1) / 2 + (bend if x1 > 0 else -bend)
    my = (y0 + y1) / 2
    d = f"M{x0} {y0} Q{mx:.0f} {my:.0f} {x1:.0f} {y1:.0f}"
    return path(d, "none", w + 14, INK) + path(d, "none", w, color)

# ------------------------------------------------------------------ faces
def eyes(lx, rx_, y, blink, look=(0, 0), style="open", size=1.0, white=True):
    out = ""
    for ex, side in ((lx, -1), (rx_, 1)):
        d = 18 * size
        if style == "squeeze":
            pts = f"M{ex-d} {y-d} L{ex+d} {y} L{ex-d} {y+d}" if side < 0 else f"M{ex+d} {y-d} L{ex-d} {y} L{ex+d} {y+d}"
            out += path(pts, "none", 7)
        elif style == "happy":
            out += path(f"M{ex-d} {y+6} Q{ex} {y-d} {ex+d} {y+6}", "none", 7)
        elif style == "sad":
            if white:
                out += ell(ex, y, 25 * size, 22 * size * blink, "#ffffff", 6)
            out += ell(ex + look[0], y + 8 + look[1], 11 * size, 11 * size * min(1, blink), INK, 0)
        else:
            big = 1.25 if style == "wide" else 1.0
            if white:
                out += ell(ex, y, 25 * size * big, 29 * size * blink * big, "#ffffff", 6)
            if blink > 0.3:
                pr = 0.75 if style == "wide" else 1.0
                out += ell(ex + look[0], y + 4 + look[1], 12 * size * pr, 13 * size * pr * min(1, blink), INK, 0)
                out += ell(ex + look[0] + 4, y - 1 + look[1], 4 * size, 4 * size, "#ffffff", 0)
    return out

def mouth(x, y, open_, smile=1.0, w=22):
    if open_ > 0.08:
        h = 6 + 26 * open_
        return (ell(x, y + h * 0.4, w * 0.85, h, "#7a2a2a", 6) +
                ell(x, y + h * 0.85, w * 0.5, h * 0.35, "#e2686a", 0))
    c = 14 * smile
    return path(f"M{x-w} {y} Q{x} {y+c} {x+w} {y}", "none", 7)

EXPR_EYES = {"happy": "happy", "wince": "squeeze", "sad": "sad", "surprised": "wide"}
EXPR_SMILE = {"normal": 0.8, "happy": 1.2, "excited": 1.3, "sad": -0.8, "worried": -0.6,
              "wince": -0.7, "surprised": 0.0, "angry": -0.5}

def brows(expr, lx=-52, rx_=52, y=-100, w=26):
    if expr in ("worried", "sad", "wince"):
        return path(f"M{lx-w} {y+8} L{lx+w} {y-6}", "none", 8) + path(f"M{rx_+w} {y+8} L{rx_-w} {y-6}", "none", 8)
    if expr in ("excited", "surprised", "happy"):
        return (path(f"M{lx-w} {y} Q{lx} {y-22} {lx+w} {y-4}", "none", 8) +
                path(f"M{rx_+w} {y} Q{rx_} {y-22} {rx_-w} {y-4}", "none", 8))
    if expr == "angry":
        return path(f"M{lx-w} {y-8} L{lx+w} {y+8}", "none", 9) + path(f"M{rx_+w} {y-8} L{rx_-w} {y+8}", "none", 9)
    return path(f"M{lx-w} {y+2} L{lx+w} {y-2}", "none", 7) + path(f"M{rx_+w} {y+2} L{rx_-w} {y-2}", "none", 7)

def face_extras(expr, x=150, y=-110):
    o = ""
    if expr == "worried":
        o += path(f"M{x} {y} Q{x+15} {y+30} {x} {y+50} Q{x-15} {y+30} {x} {y} Z", "#8fd3f4", 5)
    if expr in ("wince", "sad"):
        o += path("M-60 -10 Q-66 18 -60 40", "none", 8, "#8fd3f4")
    return o

# ------------------------------------------------------------------ hands per pose
def hands(pose, t):
    wig = 10 * math.sin(t * 7)
    return {
        "down": ((-150, -45), (150, -45)),
        "point": ((-150, -45), (205, -400 + 0.5 * wig)),
        "wave": ((-150, -45), (205 + wig, -380)),
        "hold": ((-150, -45), (170, -250)),
        "type": ((-70, -70), (70, -70)),
        "flop": ((-150, -95), (150, -95)),
        "cheer": ((-195, -400 + wig), (195, -400 - wig)),
        "think": ((-150, -45), (60, -330)),
        "shrug": ((-210, -230), (210, -230)),
    }.get(pose, ((-150, -45), (150, -45)))

HOLD_HAND = (170, -250)  # where a held prop is placed (character space, right hand)

# ------------------------------------------------------------------ Fen the fox
def fen(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    o = path("M90 -50 C230 -40 300 -190 230 -330 C215 -260 170 -210 110 -180 Z", P["orange"])
    o += path("M230 -330 C250 -290 250 -250 236 -222 C220 -250 210 -280 230 -330 Z", P["cream"], 6)
    o += path("M-155 0 L-125 -235 Q0 -300 125 -235 L155 0 Z", P["teal"])
    o += path("M-70 -95 L70 -95 L80 -30 L-80 -30 Z", P["teal_d"], 6)
    o += path("M-30 -255 L-38 -170", "none", 6) + path("M30 -255 L38 -170", "none", 6)
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-118, -215, lx, ly), (118, -215, rx_, ry)):
        o += limb(sx, sy, hx, hy, P["teal"]) + ell(hx, hy, 26, 24, P["orange"], 7)
    h = ""
    for s in (-1, 1):
        h += path(f"M{s*55} -125 L{s*125} -255 L{s*135} -95 Z", P["orange"])
        h += path(f"M{s*75} -130 L{s*118} -215 L{s*122} -115 Z", INK, 0)
    shape = "M-140 -20 Q-150 -120 -60 -150 L60 -150 Q150 -120 140 -20 Q90 70 0 100 Q-90 70 -140 -20 Z"
    h += path(shape, P["orange"])
    h += path("M-136 -14 Q-70 0 0 22 Q70 0 136 -14 Q90 70 0 98 Q-90 70 -136 -14 Z", P["cream"], 0)
    h += path(shape, "none")
    h += brows(expr)
    h += eyes(-52, 52, -45, blink, look, EXPR_EYES.get(expr, "open"))
    h += ell(0, 34, 18, 12, INK, 0)
    h += mouth(0, 62, m, EXPR_SMILE.get(expr, 0.8), 20)
    h += ell(-95, 25, 16, 9, P["pink"], 0, extra='opacity="0.7"') + ell(95, 25, 16, 9, P["pink"], 0, extra='opacity="0.7"')
    h += face_extras(expr)
    o += g(h, 0, -360)
    return o

# ------------------------------------------------------------------ Shelly the tortoise
def shelly(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0, pour=0.0):
    o = ell(0, -190, 185, 200, P["green_d"])
    for (cx, cy) in ((-130, -300), (130, -300), (-165, -170), (165, -170), (-120, -60), (120, -60), (0, -360)):
        pts = " ".join(f"{cx+34*math.cos(a):.1f},{cy+30*math.sin(a):.1f}" for a in [i*math.pi/3 for i in range(6)])
        o += f'<polygon points="{pts}" fill="{P["green_dd"]}" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
    for s in (-1, 1):
        o += ell(s * 78, -12, 46, 30, P["green"])
    o += ell(0, -170, 122, 155, P["plastron"])
    for yy in (-250, -190, -130, -70):
        o += path(f"M-100 {yy} Q0 {yy+14} 100 {yy}", "none", 5, P["wood"])
    if pose == "kettle":
        ang = -55 * pour
        kettle = prop_kettle()
        o += limb(100, -230, 175, -170, P["green"], 32)
        o += g(kettle, 180, -150, 0.9, ang)
        o += limb(-100, -230, -130, -140, P["green"], 32)
    else:
        (lx, ly), (rx_, ry) = hands(pose, t)
        ly, ry = max(ly, -330), max(ry, -330)
        o += limb(-100, -230, lx * 0.85, ly, P["green"], 32) + ell(lx * 0.85, ly, 22, 20, P["green"], 6)
        o += limb(100, -230, rx_ * 0.85, ry, P["green"], 32) + ell(rx_ * 0.85, ry, 22, 20, P["green"], 6)
    h = path("M-50 40 L-45 110 L45 110 L50 40 Z", P["green"], 7)
    h += ell(0, 0, 100, 92, P["green"])
    h += ell(-62, 30, 15, 9, P["pink"], 0, extra='opacity="0.8"') + ell(62, 30, 15, 9, P["pink"], 0, extra='opacity="0.8"')
    st = EXPR_EYES.get(expr, "open")
    if st in ("happy", "squeeze"):
        h += eyes(-38, 38, -8, 1, style=st, size=0.7)
    else:
        h += eyes(-38, 38, -8, blink, (look[0] * 0.5, 2), size=0.62, white=False)
    for s in (-1, 1):
        h += f'<circle cx="{s*38}" cy="-8" r="31" fill="#ffffff" fill-opacity="0.18" stroke="{INK}" stroke-width="7"/>'
    h += path("M-8 -10 Q0 -18 8 -10", "none", 7)
    h += path("M-69 -14 L-95 -24", "none", 6) + path("M69 -14 L95 -24", "none", 6)
    if expr in ("worried", "sad"):
        h += path("M-60 -52 L-20 -44", "none", 6) + path("M60 -52 L20 -44", "none", 6)
    h += mouth(0, 42, m, EXPR_SMILE.get(expr, 0.9), 18)
    o += g(h, 0, -430)
    return o

# ------------------------------------------------------------------ Tiku the crow
def tiku(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    o = path("M-40 -40 L-130 -10 L-70 -100 Z", P["crow"])
    o += ell(0, -170, 125, 160, P["crow"])
    o += ell(0, -120, 72, 90, P["crow_l"], 0)
    o += path("M-30 -12 L-30 18 M30 -12 L30 18", "none", 9, P["mustard"])
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-100, -200, lx * 0.95, ly), (100, -200, rx_ * 0.95, ry)):
        hy = min(hy, -60)
        o += limb(sx, sy, hx, hy, P["crow"], 30)
        o += path(f"M{hx} {hy} l{18 if hx>0 else -18} -10 l0 20 Z", P["crow"], 5)
    h = eyes(-44, 44, -36, blink, look, EXPR_EYES.get(expr, "open"), size=1.25)
    h += brows(expr, -44, 44, -95, 24)
    if m > 0.08:
        h += path(f"M-28 6 L28 6 L0 {34+10*m:.0f} Z", P["mustard"], 6)
        h += path(f"M-26 {12+18*m:.0f} L26 {12+18*m:.0f} L0 {52+18*m:.0f} Z", P["mustard"], 6)
    else:
        h += path("M-28 6 L0 50 L28 6 Z", P["mustard"], 6)
    h += path("M-60 -120 L-38 -150 M-8 -128 L2 -160", "none", 7)
    h += face_extras(expr, 130, -100)
    o += g(h, 0, -220)
    return o

# ------------------------------------------------------------------ Bholu the elephant
def bholu(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    o = ""
    for s in (-1, 1):
        o += rect(s * 95 - 45, -90, 90, 95, P["grey"], 30)
    o += path("M-175 -60 Q-190 -280 0 -300 Q190 -280 175 -60 Q0 -10 -175 -60 Z", P["mustard"])
    o += path("M-30 -290 L-20 -60 M30 -290 L20 -60", "none", 6, P["wood"])
    for yy in (-230, -170, -110):
        o += ell(-6, yy, 7, 7, P["cream"], 4)
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-150, -240, lx * 1.1, ly), (150, -240, rx_ * 1.1, ry)):
        o += limb(sx, sy, hx, hy, P["mustard"], 50) + ell(hx, hy, 30, 28, P["grey"], 7)
    h = ""
    flap = 4 * math.sin(t * 2.5)
    for s in (-1, 1):
        h += path(f"M{s*90} -110 Q{s*(250+flap)} -170 {s*(240+flap)} -10 Q{s*200} 70 {s*95} 30 Z", P["grey"])
        h += path(f"M{s*105} -80 Q{s*(205+flap)} -120 {s*(200+flap)} -10 Q{s*170} 40 {s*108} 15 Z", P["pink"], 0, extra='opacity="0.55"')
    h += ell(0, -40, 135, 125, P["grey"])
    sway = 10 * math.sin(t * 2)
    h += path(f"M-38 20 Q-45 120 {-10+sway:.0f} 175 Q{20+sway:.0f} 205 {50+sway:.0f} 175 L{38+sway:.0f} 155 Q{15+sway:.0f} 170 10 120 Q20 80 38 20 Z", P["grey"])
    for k in (60, 95, 130):
        h += path(f"M{-22+sway*k/200:.0f} {k} q22 8 44 0", "none", 5, P["grey_d"])
    h += brows(expr, -55, 55, -110, 24)
    h += eyes(-55, 55, -55, blink, look, EXPR_EYES.get(expr, "open"), size=0.9)
    h += ell(-100, -5, 16, 9, P["pink"], 0, extra='opacity="0.8"') + ell(100, -5, 16, 9, P["pink"], 0, extra='opacity="0.8"')
    if m > 0.08:
        h += ell(70, 45, 14, 6 + 16 * m, "#7a2a2a", 6)
    else:
        sm = EXPR_SMILE.get(expr, 0.8)
        h += path(f"M52 40 Q70 {40+12*sm:.0f} 88 40", "none", 6)
    h += face_extras(expr, 140, -130)
    o += g(h, 0, -380)
    return o

# ------------------------------------------------------------------ Zip the monkey
def zip_(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    tail = 12 * math.sin(t * 3)
    o = path(f"M110 -60 C230 -60 {250+tail:.0f} -230 {170+tail:.0f} -260 C{120+tail:.0f} -280 {110+tail:.0f} -220 {150+tail:.0f} -215", "none", 34, INK)
    o += path(f"M110 -60 C230 -60 {250+tail:.0f} -230 {170+tail:.0f} -260 C{120+tail:.0f} -280 {110+tail:.0f} -220 {150+tail:.0f} -215", "none", 20, P["monkey"])
    o += path("M-130 0 L-110 -230 Q0 -280 110 -230 L130 0 Z", P["monkey"])
    o += ell(0, -110, 75, 90, P["peach"], 0)
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-100, -210, lx, ly), (100, -210, rx_, ry)):
        o += limb(sx, sy, hx, hy, P["monkey"], 34) + ell(hx, hy, 22, 20, P["peach"], 6)
    h = ""
    for s in (-1, 1):
        h += ell(s * 125, -30, 45, 45, P["monkey"]) + ell(s * 125, -30, 25, 25, P["peach"], 0)
    h += ell(0, -20, 120, 115, P["monkey"])
    h += path("M-95 -40 Q-90 -110 -20 -95 Q0 -125 20 -95 Q90 -110 95 -40 Q110 50 0 75 Q-110 50 -95 -40 Z", P["peach"], 0)
    h += path("M-40 -120 Q-30 -160 0 -135 Q20 -170 35 -125", "none", 9, P["monkey"])
    h += brows(expr, -45, 45, -85, 22)
    h += eyes(-45, 45, -40, blink, look, EXPR_EYES.get(expr, "open"), size=0.95)
    h += ell(-14, 8, 6, 5, INK, 0) + ell(14, 8, 6, 5, INK, 0)
    h += mouth(0, 38, m, EXPR_SMILE.get(expr, 0.8), 26)
    h += face_extras(expr, 120, -100)
    o += g(h, 0, -330)
    # neon headphones around the neck
    o += path("M-95 -235 Q0 -175 95 -235", "none", 14, P["neon"]) + path("M-95 -235 Q0 -175 95 -235", "none", 4)
    o += ell(-100, -235, 22, 26, P["neon"], 6) + ell(100, -235, 22, 26, P["neon"], 6)
    return o

# ------------------------------------------------------------------ Pavo the peacock
def pavo(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    o = ""
    fan = 1 + 0.02 * math.sin(t * 2)
    for i in range(11):
        a = math.radians(-160 + i * 14)
        x, y = 330 * fan * math.cos(a), -200 + 330 * fan * math.sin(a)
        o += path(f"M0 -200 L{x*0.9 - 40*math.sin(a):.0f} {y*0.9 + 40*math.cos(a)*0.2:.0f} Q{x:.0f} {y:.0f} {x*0.9 + 40*math.sin(a):.0f} {y*0.9:.0f} Z", P["green_d"], 6)
        o += ell(x * 0.86, y * 0.86 + (1 - 0.86) * -200 * 0 , 26, 22, P["mustard"], 5)
        o += ell(x * 0.86, y * 0.86, 13, 11, P["peacock"], 0)
    o += path("M-110 0 L-95 -250 Q0 -300 95 -250 L110 0 Z", P["peacock"])
    o += ell(0, -110, 60, 90, P["peacock_l"], 0)
    o += path("M-30 0 L-30 30 M30 0 L30 30", "none", 9, P["mustard"])
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-90, -220, lx * 0.9, ly), (90, -220, rx_ * 0.9, ry)):
        o += limb(sx, sy, hx, hy, P["peacock"], 30)
        o += path(f"M{hx} {hy} l{18 if hx>0 else -18} -10 l0 20 Z", P["peacock"], 5)
    h = ""
    for i, dx in enumerate((-30, 0, 30)):
        h += path(f"M0 -95 L{dx} -170", "none", 5) + ell(dx, -178, 12, 12, P["peacock_l"], 5)
    h += ell(0, -20, 95, 92, P["peacock"])
    h += ell(-36, -30, 30, 34, "#ffffff", 0, extra='opacity="0.25"') + ell(36, -30, 30, 34, "#ffffff", 0, extra='opacity="0.25"')
    h += brows(expr, -36, 36, -80, 20)
    h += eyes(-36, 36, -30, blink, look, EXPR_EYES.get(expr, "open"), size=0.85)
    if m > 0.08:
        h += path(f"M-22 8 L22 8 L0 {30+8*m:.0f} Z", P["mustard"], 6) + path(f"M-20 {14+14*m:.0f} L20 {14+14*m:.0f} L0 {44+14*m:.0f} Z", P["mustard"], 6)
    else:
        h += path("M-22 8 L0 44 L22 8 Z", P["mustard"], 6)
    # sunglasses pushed up on the head
    h += rect(-62, -100, 52, 26, INK, 10, 0) + rect(10, -100, 52, 26, INK, 10, 0) + path("M-10 -88 L10 -88", "none", 6)
    h += face_extras(expr, 110, -90)
    o += g(h, 0, -320)
    return o


# ------------------------------------------------------------------ Santa (Christmas series)
P.update({"santa": "#d62828", "santa_d": "#a4161a", "skin": "#f6c9a8", "beard": "#ffffff",
          "elf": "#3a9b4a", "elf_d": "#2a7537", "gold": "#f4c430", "snow": "#f4f9ff", "candy": "#e63946"})

def santa(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    o = path("M-175 0 Q-200 -200 -120 -300 Q0 -340 120 -300 Q200 -200 175 0 Z", P["santa"])
    o += rect(-30, -300, 60, 300, P["beard"], 10, 6)                        # coat front trim
    o += path("M-178 -10 Q0 30 178 -10 L175 0 Q0 40 -175 0 Z", P["beard"], 6)
    o += rect(-182, -130, 364, 46, INK, 14, 0) + rect(-36, -140, 72, 66, P["gold"], 10, 7) + rect(-16, -122, 32, 30, INK, 4, 0)
    for s in (-1, 1):
        o += rect(s * 80 - 45, -10, 90, 40, INK, 16, 0)                     # boots
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-140, -250, lx * 1.05, ly), (140, -250, rx_ * 1.05, ry)):
        o += limb(sx, sy, hx, hy, P["santa"], 48)
        o += ell(hx, hy, 32, 30, P["beard"], 7) if False else ell(hx, hy, 30, 28, INK, 0) + ell(hx, hy, 24, 22, "#3b2a24", 0)
    h = ell(0, -10, 112, 115, P["skin"])
    sm = EXPR_SMILE.get(expr, 0.9)
    # beard and moustache
    h += path("M-118 0 Q-130 150 0 190 Q130 150 118 0 Q60 40 0 30 Q-60 40 -118 0 Z", P["beard"])
    h += path("M-70 40 Q-35 15 0 38 Q35 15 70 40 Q40 62 0 50 Q-40 62 -70 40 Z", P["beard"], 6)
    if m > 0.08:
        h += ell(0, 70, 22, 8 + 18 * m, "#7a2a2a", 6)
    else:
        h += path(f"M-20 66 Q0 {66 + 12 * sm:.0f} 20 66", "none", 6)
    h += ell(0, 18, 22, 18, "#f09a8a", 6)                                     # nose
    h += ell(-62, 8, 16, 9, P["pink"], 0, extra='opacity="0.8"') + ell(62, 8, 16, 9, P["pink"], 0, extra='opacity="0.8"')
    h += eyes(-40, 40, -30, blink, look, EXPR_EYES.get(expr, "open"), size=0.75)
    if expr in ("worried", "sad", "wince"):
        bw = path("M-66 -58 L-16 -70", "none", 14, P["beard"]) + path("M66 -58 L16 -70", "none", 14, P["beard"])
    elif expr == "angry":
        bw = path("M-66 -76 L-16 -60", "none", 14, P["beard"]) + path("M66 -76 L16 -60", "none", 14, P["beard"])
    else:
        bw = path("M-66 -66 Q-40 -84 -16 -68", "none", 14, P["beard"]) + path("M66 -66 Q40 -84 16 -68", "none", 14, P["beard"])
    h += bw
    # hat
    sway = 10 * math.sin(t * 2)
    h += path(f"M-110 -80 Q-90 -190 10 -205 Q120 -205 {170 + sway:.0f} -120 L{150 + sway:.0f} -100 Q100 -160 60 -150 L110 -80 Z", P["santa"])
    h += rect(-125, -105, 250, 50, P["beard"], 25)
    h += ell(170 + sway, -110, 30, 30, P["beard"])
    h += face_extras(expr, 140, -120)
    o += g(h, 0, -400)
    return o

# ------------------------------------------------------------------ Pip the elf (Christmas series)
def pip(m=0.0, blink=1.0, expr="normal", pose="down", look=(0, 0), t=0.0):
    o = ""
    for s in (-1, 1):
        o += path(f"M{s*45} -10 L{s*45} 0 Q{s*95} 10 {s*110} -20", "none", 22, INK) + path(f"M{s*45} -10 L{s*45} 0 Q{s*95} 10 {s*110} -20", "none", 12, P["santa_d"])
    o += path("M-115 -10 L-95 -210 Q0 -250 95 -210 L115 -10 Q60 10 30 -15 Q0 10 -30 -15 Q-60 10 -115 -10 Z", P["elf"])
    o += rect(-112, -95, 224, 30, INK, 10, 0) + rect(-22, -102, 44, 44, P["gold"], 8, 6)
    o += path("M-90 -215 L-50 -170 L-20 -215 L10 -170 L40 -215 L70 -170 L95 -215 Q0 -250 -90 -215 Z", P["santa"], 6)
    (lx, ly), (rx_, ry) = hands(pose, t)
    for (sx, sy, hx, hy) in ((-90, -190, lx * 0.8, ly * 0.85), (90, -190, rx_ * 0.8, ry * 0.85)):
        o += limb(sx, sy, hx, hy, P["elf"], 30) + ell(hx, hy, 20, 19, P["skin"], 6)
    h = ""
    for s in (-1, 1):
        h += path(f"M{s*85} -20 L{s*175} -95 L{s*100} 30 Z", P["skin"])
    h += ell(0, 0, 98, 95, P["skin"])
    h += ell(-55, 30, 15, 9, P["pink"], 0, extra='opacity="0.85"') + ell(55, 30, 15, 9, P["pink"], 0, extra='opacity="0.85"')
    h += brows(expr, -38, 38, -55, 20)
    h += eyes(-38, 38, -8, blink, look, EXPR_EYES.get(expr, "open"), size=0.85)
    h += ell(0, 22, 11, 9, "#f09a8a", 5)
    h += mouth(0, 52, m, EXPR_SMILE.get(expr, 0.9), 20)
    flop = 14 * math.sin(t * 2.4)
    h += path(f"M-100 -50 Q-70 -170 20 -230 Q{110 + flop:.0f} -260 {170 + flop:.0f} -210 Q100 -180 95 -50 Z", P["elf"])
    h += rect(-110, -70, 220, 40, P["santa"], 20)
    h += ell(170 + flop, -205, 24, 24, P["gold"], 6)
    h += face_extras(expr, 120, -80)
    o += g(h, 0, -300)
    return o

CHARACTERS = {"fen": fen, "shelly": shelly, "tiku": tiku, "bholu": bholu, "zip": zip_, "pavo": pavo,
              "santa": santa, "pip": pip}
CHAR_LABEL = {"fen": "Fen", "shelly": "Shelly", "tiku": "Tiku", "bholu": "Bholu", "zip": "Zip", "pavo": "Pavo",
              "santa": "Santa", "pip": "Pip"}

# ------------------------------------------------------------------ props (centred at origin, ~200 px)
def prop_kettle():
    return (path("M-70 -10 L-60 -90 Q0 -110 60 -90 L70 -10 Q0 10 -70 -10 Z", "#d9d4cf")
            + path("M60 -70 Q110 -80 128 -112", "none", 18) + path("M60 -70 Q110 -80 128 -112", "none", 9, "#d9d4cf")
            + path("M-62 -80 Q-110 -60 -64 -24", "none", 9) + ell(0, -104, 22, 9, "#b9b2ab", 5))

def prop_phone(value=None, t=0):
    o = rect(-48, -90, 96, 180, "#3a3f55", 18)
    o += rect(-36, -72, 72, 140, "#cfe8ff", 8, 0)
    if value:
        o += text(0, 10, value, 26, INK)
    return o

def prop_laptop(value=None, t=0):
    return (path("M-150 0 L150 0 L170 22 L-170 22 Z", "#9aa3b5")
            + path("M-130 0 L-115 -190 L115 -190 L130 0 Z", "#6c7488")
            + ell(0, -95, 20, 20, "#8d95a8", 0, extra='opacity="0.6"'))

def prop_cup(value=None, t=0):
    o = path("M-48 -70 L48 -70 L38 0 Q0 10 -38 0 Z", "#ffffff")
    o += '<path d="M-44 -50 L44 -50 L37 -4 Q0 6 -37 -4 Z" fill="#b87a45"/>'
    o += path("M-48 -70 L48 -70 L38 0 Q0 10 -38 0 Z", "none") + path("M48 -55 Q80 -50 70 -25 Q62 -12 42 -18", "none", 8)
    for i in range(3):
        ph = (t * 0.4 + i / 3) % 1
        o += path(f"M{-20+20*i} {-80-ph*120} q12 -20 0 -40 q-12 -20 0 -40", "none", 6, "#c7c2bb", extra=f'opacity="{0.8*(1-ph):.2f}"')
    return o

def prop_book(value=None, t=0):
    return (path("M0 -10 Q-80 -40 -160 -20 L-160 90 Q-80 70 0 100 Z", P["cream"])
            + path("M0 -10 Q80 -40 160 -20 L160 90 Q80 70 0 100 Z", P["cream"])
            + path("M0 -10 L0 100", "none", 6)
            + "".join(path(f"M{s*30} {y} Q{s*80} {y-12} {s*130} {y-4}", "none", 4, "#c3b8a5") for s in (-1, 1) for y in (20, 45, 70)))

def prop_cake(value=None, t=0):
    o = rect(-110, -60, 220, 90, P["pink"], 16) + rect(-80, -130, 160, 72, P["cream"], 16)
    o += path("M-110 -30 Q-80 -10 -55 -30 Q-27 -10 0 -30 Q27 -10 55 -30 Q80 -10 110 -30", "none", 8, "#ffffff")
    for x in (-40, 0, 40):
        o += rect(x - 6, -180, 12, 50, P["mustard"], 4, 5)
        fl = 1 + 0.15 * math.sin(t * 15 + x)
        o += ell(x, -192, 9 * fl, 14 * fl, "#ff9f1c", 4)
    return o

def prop_boxes(value=None, t=0):
    o = ""
    for i, (x, y, w) in enumerate(((-70, 0, 150), (60, 0, 130), (-20, -130, 140), (10, -240, 110))):
        o += rect(x - w / 2, y - 120, w, 120, "#d4a373", 8)
        o += path(f"M{x-w/2+10} {y-60} L{x+w/2-10} {y-60}", "none", 5, "#a47148")
    return o

def prop_mango(value=None, t=0):
    return (path("M0 -90 Q80 -80 70 10 Q50 90 -20 80 Q-80 60 -60 -20 Q-45 -85 0 -90 Z", "#ffb703")
            + path("M0 -90 Q10 -120 40 -125", "none", 7) + path("M10 -110 Q50 -150 80 -110 Q40 -95 10 -110 Z", P["leaf_l"], 6))

def prop_stopwatch(value=None, t=0):
    a = t * 4
    return (ell(0, 0, 90, 90, "#ffffff") + rect(-20, -125, 40, 30, "#c3c9d6", 6, 6)
            + path(f"M0 0 L{60*math.sin(a):.0f} {-60*math.cos(a):.0f}", "none", 8, P["red"]) + ell(0, 0, 9, 9, INK, 0))

def prop_bag(value=None, t=0):
    return (path("M-90 -80 L90 -80 L105 70 L-105 70 Z", P["terra"])
            + path("M-45 -80 Q-45 -150 0 -150 Q45 -150 45 -80", "none", 10))

def prop_likes(value="3", t=0):
    v = str(value if value is not None else "3")
    w = max(260, 150 + 34 * len(v))
    o = rect(-130, -60, w, 120, "#ffffff", 60)
    o += path("M-70 -14 C-70 -40 -30 -40 -30 -14 C-30 -40 10 -40 10 -14 C10 12 -30 30 -30 40 C-30 30 -70 12 -70 -14 Z", P["red"], 5)
    o += text(20, 18, v, 52, INK, anchor="start")
    return o

def prop_tabs_panel(value="25", t=0):
    try:
        n = int(value)
    except (TypeError, ValueError):
        n = 25
    o = rect(-320, -200, 640, 400, "#ffffff", 28) + rect(-320, -200, 640, 64, P["wall"], 28)
    for i, c in enumerate(("#e76f51", "#e9b949", "#7cb870")):
        o += ell(-278 + i * 34, -168, 11, 11, c, 4)
    cols = ["#f4a261", "#8ecae6", "#cdb4db", "#b7e4c7", "#ffd166"]
    for i in range(min(n, 25)):
        r_, c_ = divmod(i, 5)
        x, y = -286 + c_ * 117, -110 + r_ * 58
        o += rect(x, y, 108, 50, cols[(i * 3) % 5], 12, 5)
        o += path(f"M{x+84} {y+18} l12 12 M{x+96} {y+18} l-12 12", "none", 4)
    return o

def prop_lightbulb(value=None, t=0):
    o = ell(0, 0, 46, 50, P["mustard"]) + path("M-22 44 L22 44 L18 74 L-18 74 Z", "#c3c9d6", 6)
    for k in (-2, -1, 0, 1, 2):
        a = -math.pi / 2 + k * 0.7
        o += path(f"M{60*math.cos(a):.0f} {60*math.sin(a):.0f} L{85*math.cos(a):.0f} {85*math.sin(a):.0f}", "none", 7)
    return o

def prop_heart(value=None, t=0):
    return path("M0 50 C-120 -20 -70 -110 0 -50 C70 -110 120 -20 0 50 Z", P["red"])

def prop_clock(value=None, t=0):
    return (ell(0, 0, 95, 95, "#ffffff") + path(f"M0 0 L0 -60", "none", 9)
            + path(f"M0 0 L{50*math.cos(t):.0f} {50*math.sin(t):.0f}", "none", 7, P["red"]) + ell(0, 0, 9, 9, INK, 0)
            + "".join(path(f"M{80*math.cos(a):.0f} {80*math.sin(a):.0f} L{70*math.cos(a):.0f} {70*math.sin(a):.0f}", "none", 6)
                      for a in [i * math.pi / 6 for i in range(12)]))

def prop_coins(value=None, t=0):
    o = ""
    for i in range(5):
        o += ell(-30 + (i % 2) * 20, -i * 28, 70, 22, P["mustard"], 6)
    o += ell(70, 10, 50, 50, P["mustard"], 6) + text(70, 28, "$", 50, INK)
    return o

def prop_trophy(value=None, t=0):
    return (path("M-70 -120 L70 -120 Q70 0 0 20 Q-70 0 -70 -120 Z", P["mustard"])
            + path("M-70 -100 Q-120 -100 -100 -50 Q-90 -30 -60 -40 M70 -100 Q120 -100 100 -50 Q90 -30 60 -40", "none", 9)
            + rect(-14, 20, 28, 50, P["mustard"], 4, 6) + rect(-60, 70, 120, 34, P["wood"], 8, 6))

def prop_calendar(value="Today", t=0):
    o = rect(-120, -110, 240, 230, "#ffffff", 16) + rect(-120, -110, 240, 60, P["red"], 16)
    o += path("M-70 -130 L-70 -90 M70 -130 L70 -90", "none", 10)
    o += text(0, 40, value if value else "Today", 40 if len(str(value or "")) < 9 else 28, INK)
    return o

def prop_gift(value=None, t=0):
    return (rect(-90, -60, 180, 140, P["lilac"], 10) + rect(-105, -95, 210, 45, P["lilac"], 10)
            + path("M0 -95 L0 80", "none", 22, P["red"]) + path("M0 -95 Q-50 -150 -60 -110 Q-55 -90 0 -95 Q50 -150 60 -110 Q55 -90 0 -95", P["red"], 6))

def prop_ringlight(value=None, t=0):
    return (f'<circle cx="0" cy="-160" r="95" fill="none" stroke="{INK}" stroke-width="40"/>'
            f'<circle cx="0" cy="-160" r="95" fill="none" stroke="#fffbe6" stroke-width="26"/>'
            + path("M0 -65 L0 120 M-60 120 L0 60 L60 120", "none", 10))

def prop_podcast(value=None, t=0):
    return (rect(-45, -120, 90, 150, "#6c7488", 45) + path("M-75 -30 Q-75 60 0 60 Q75 60 75 -30", "none", 10)
            + path("M0 60 L0 110 M-45 110 L45 110", "none", 10))

def prop_sign(value="!", t=0):
    v = str(value or "")
    w = max(220, 34 * len(v) + 60)
    return rect(-w / 2, -60, w, 120, "#ffffff", 22) + text(0, 18, v, 52, INK)

def prop_plant(value=None, t=0):
    return (path("M-55 0 L55 0 L42 -90 L-42 -90 Z", P["terra"]) + ell(0, -140, 70, 60, P["leaf_l"])
            + ell(-40, -180, 40, 40, P["leaf"], 6) + ell(40, -175, 36, 36, P["leaf"], 6))

def prop_money_bag(value=None, t=0):
    return (path("M-90 60 Q-110 -40 -40 -80 L40 -80 Q110 -40 90 60 Q0 90 -90 60 Z", "#c9a227")
            + path("M-40 -80 L-55 -120 L55 -120 L40 -80", "#c9a227", 7) + text(0, 30, "$", 70, INK))

# ------------------------------------------------------------------ Christmas props
def prop_tree(value=None, t=0):
    o = rect(-28, -10, 56, 70, P["trunk"], 6)
    for i, (w, y) in enumerate(((190, -10), (150, -120), (105, -220))):
        o += path(f"M{-w} {y} L0 {y-170} L{w} {y} Q0 {y+25} {-w} {y} Z", P["green_d"])
    for i in range(9):
        x, y = ((i * 0.618) % 1 - 0.5) * 220 * (1 - i / 14), -40 - i * 36
        on = 0.6 + 0.4 * math.sin(t * 4 + i)
        o += ell(x, y, 13, 13, (P["red"], P["gold"], "#7fd1ff")[i % 3], 4, extra=f'opacity="{on:.2f}"')
    o += path("M0 -425 L12 -395 L44 -395 L18 -376 L28 -345 L0 -364 L-28 -345 L-18 -376 L-44 -395 L-12 -395 Z", P["gold"], 5)
    return o

def prop_snowglobe(value=None, t=0):
    o = path("M-110 40 L110 40 L90 100 L-90 100 Z", P["wood_d"])
    o += f'<circle cx="0" cy="-80" r="125" fill="#cfefff" fill-opacity="0.75" stroke="{INK}" stroke-width="{SW}"/>'
    o += path("M-40 0 L0 -90 L40 0 Z", P["green_d"], 6) + ell(0, 20, 110, 22, P["snow"], 0)
    if value == "cracked":
        o += path("M-60 -170 L-30 -120 L-55 -90 L-20 -40", "none", 6)
    for i in range(10):
        a = t * 0.8 + i
        o += ell(70 * math.sin(a * 1.3 + i), -80 + 80 * math.cos(a + i * 0.7), 6, 6, "#ffffff", 0)
    return o

def prop_stocking(value=None, t=0):
    return (path("M-50 -150 L50 -150 L50 20 Q50 80 -10 80 L-90 80 Q-130 80 -120 40 Q-110 10 -50 10 Z", P["santa"])
            + rect(-62, -175, 124, 50, P["snow"], 18) + (text(0, -5, str(value)[:6], 34, "#ffffff") if value else ""))

def prop_candycane(value=None, t=0):
    d = "M30 120 L30 -60 Q30 -130 -20 -130 Q-70 -130 -70 -80"
    o = path(d, "none", 46, INK) + path(d, "none", 32, "#ffffff")
    o += path(d, "none", 32, P["candy"], extra='stroke-dasharray="18 22" stroke-linecap="butt"')
    return o

def prop_list(value="NAUGHTY", t=0):
    o = rect(-110, -170, 220, 320, "#fff3d6", 12) + ell(0, -170, 125, 26, "#e9d5a8") + ell(0, 150, 125, 26, "#e9d5a8")
    o += text(0, -110, str(value or "NICE")[:9], 34, P["santa_d"])
    for i in range(5):
        o += path(f"M-70 {-60 + i * 40} L70 {-60 + i * 40}", "none", 5, "#b9a37a")
    return o

def prop_bell(value=None, t=0):
    sw = 12 * math.sin(t * 9)
    b = path("M-70 40 Q-70 -110 0 -110 Q70 -110 70 40 Q80 60 -80 60 Q-70 60 -70 40 Z", P["gold"]) + ell(0, 70, 20, 20, P["gold"], 6)
    return g(b + path("M-30 -150 Q0 -120 30 -150", "none", 10, P["santa"]), 0, 0, 1, sw)

def prop_cookie(value=None, t=0):
    o = ell(0, 0, 85, 80, "#d9a066")
    for (x, y) in ((-30, -20), (25, -30), (5, 25), (-35, 30), (40, 15)):
        o += ell(x, y, 10, 9, "#5a3220", 0)
    return o

def prop_sleigh(value=None, t=0):
    o = path("M-220 40 Q-240 -60 -170 -80 L120 -80 Q200 -140 220 -60 L200 40 Z", P["santa"])
    o += path("M-250 100 L230 100 Q280 100 270 60", "none", 12, P["gold"])
    o += path("M-150 40 L-150 100 M130 40 L130 100", "none", 10, P["gold"])
    o += g(prop_gift(), -60, -100, 0.6) + g(prop_gift(), 60, -120, 0.5)
    return o

PROPS = {
    "phone": prop_phone, "laptop": prop_laptop, "cup": prop_cup, "kettle": lambda v=None, t=0: prop_kettle(),
    "book": prop_book, "cake": prop_cake, "boxes": prop_boxes, "mango": prop_mango, "stopwatch": prop_stopwatch,
    "bag": prop_bag, "likes": prop_likes, "tabs": prop_tabs_panel, "lightbulb": prop_lightbulb, "heart": prop_heart,
    "clock": prop_clock, "coins": prop_coins, "trophy": prop_trophy, "calendar": prop_calendar, "gift": prop_gift,
    "ringlight": prop_ringlight, "podcast": prop_podcast, "sign": prop_sign, "plant": prop_plant,
    "money": prop_money_bag,
    "tree": prop_tree, "snowglobe": prop_snowglobe, "stocking": prop_stocking, "candycane": prop_candycane,
    "list": prop_list, "bell": prop_bell, "cookie": prop_cookie, "sleigh": prop_sleigh,
}

# ------------------------------------------------------------------ scenes
def _tint(evening, night):
    o = ""
    if evening:
        o += f'<rect width="1080" height="1920" fill="#ff8c42" opacity="{0.16*evening:.2f}"/>'
        o += f'<rect width="1080" height="1920" fill="#5a2d82" opacity="{0.14*evening:.2f}"/>'
    if night:
        o += f'<rect width="1080" height="1920" fill="#1b2347" opacity="{0.42*night:.2f}"/>'
    return o

def _sky(evening=0, night=0):
    day, eve, nig = (191, 227, 224), (247, 160, 114), (40, 50, 96)
    c = tuple(int(a + (b - a) * evening) for a, b in zip(day, eve))
    c = tuple(int(a + (b - a) * night) for a, b in zip(c, nig))
    return f"rgb{c}"

def leaf_shape(x, y, s, r, col):
    return g(path("M0 -40 Q34 -10 0 40 Q-34 -10 0 -40 Z", col, 5) + path("M0 -34 L0 34", "none", 4), x, y, s, r)

def scene_den(evening=0, night=0, t=0):
    o = f'<rect width="1080" height="1920" fill="{P["wall"]}"/>'
    o += rect(120, 230, 420, 380, _sky(evening, night), 24)
    if night > 0.3:
        o += ell(430, 330, 40, 40, "#fdf0c2", 0)
    o += path("M330 230 L330 610 M120 420 L540 420", "none", SW)
    o += rect(640, 430, 340, 22, P["wood"], 8, 6)
    o += g(prop_plant(), 710, 430, 0.7)
    o += rect(790, 350, 40, 80, "#8ecae6", 2, 5) + rect(835, 365, 34, 65, "#e76f51", 2, 5) + rect(874, 340, 44, 90, P["mustard"], 2, 5)
    o += f'<rect x="0" y="1180" width="1080" height="740" fill="{P["wood_d"]}"/>'
    return o

def scene_den_front(t=0):
    return (rect(60, 1150, 960, 60, P["wood"], 14)
            + rect(110, 1210, 40, 420, P["wood_d"], 2, 6) + rect(930, 1210, 40, 420, P["wood_d"], 2, 6))

def _banyan(base_y=1320):
    o = path(f"M380 {base_y} Q400 900 330 520 L760 520 Q690 900 720 {base_y} Z", P["trunk"])
    for x in (240, 300, 820, 880, 950, 140):
        o += path(f"M{x} 420 Q{x+15} 900 {x-5} {base_y}", "none", 9, "#7a5a40")
    for (cx, cy, r) in ((180, 330, 220), (520, 230, 280), (880, 320, 240), (350, 470, 200), (720, 470, 210), (1020, 520, 160), (40, 540, 170)):
        o += ell(cx, cy, r, r * 0.8, P["leaf"], SW)
    for (cx, cy, r) in ((420, 190, 120), (760, 260, 110), (200, 280, 90)):
        o += ell(cx, cy, r, r * 0.7, P["leaf_l"], 0)
    return o

def scene_stall(evening=0, night=0, t=0):
    o = f'<rect width="1080" height="1920" fill="{_sky(evening, night)}"/>'
    o += f'<rect x="0" y="1300" width="1080" height="620" fill="#cfa877"/>'
    o += _banyan()
    o += rect(90, 560, 900, 70, P["wood_d"], 2)
    for i in range(9):
        col = P["terra"] if i % 2 == 0 else P["cream"]
        o += f'<path d="M{90+i*100} 630 L{190+i*100} 630 L{190+i*100} 720 Q{140+i*100} 760 {90+i*100} 720 Z" fill="{col}" stroke="{INK}" stroke-width="6"/>'
    o += path("M110 720 L110 1180 M970 720 L970 1180", "none", 22, P["wood_d"])
    o += rect(320, 470, 440, 100, P["cream"], 18) + text(540, 540, "Shelly's Chai", 52, P["teal_d"])
    return o

def scene_stall_front(t=0):
    o = rect(70, 1150, 940, 70, P["wood"], 12) + rect(100, 1220, 880, 420, P["wood_d"], 2)
    for x in range(160, 980, 120):
        o += path(f"M{x} 1240 L{x} 1620", "none", 5, "#6e3f1f")
    return o

def scene_market(evening=0, night=0, t=0):
    o = f'<rect width="1080" height="1920" fill="{_sky(evening, night)}"/>'
    for (cx, cy, r) in ((150, 260, 90), (880, 200, 70)):
        o += ell(cx, cy, r * 1.6, r * 0.7, "#ffffff", 0, extra='opacity="0.8"')
    o += f'<rect x="0" y="760" width="1080" height="260" fill="{P["river"]}"/>'
    for i in range(6):
        x = (i * 190 + t * 40) % 1200 - 60
        o += path(f"M{x:.0f} {820+i%3*60} q30 -14 60 0 q30 14 60 0", "none", 6, "#ffffff", extra='opacity="0.7"')
    o += f'<rect x="0" y="1000" width="1080" height="920" fill="#d9b48a"/>'
    for i, (x, col) in enumerate(((40, P["terra"]), (380, P["teal"]), (720, P["mustard"]))):
        o += rect(x, 640, 320, 60, col, 10) + path(f"M{x+20} 700 L{x+20} 990 M{x+300} 700 L{x+300} 990", "none", 16, P["wood_d"])
        o += rect(x, 880, 320, 110, P["wood"], 10)
        for k in range(4):
            o += ell(x + 50 + k * 72, 870, 26, 22, ("#ffb703", P["red"], P["leaf_l"], "#fb8500")[k], 5)
    return o

def scene_rooftop(evening=0, night=1, t=0):
    o = f'<rect width="1080" height="1920" fill="{_sky(evening, max(night, 0.85))}"/>'
    for i in range(40):
        x, y = ((i * 0.618034) % 1) * 1080, ((i * 0.381966 + 0.13 * i * i) % 1) * 700 + 40
        tw = 0.5 + 0.5 * math.sin(t * 3 + i)
        o += ell(x, y, 3 + 2 * tw, 3 + 2 * tw, "#fdf0c2", 0, extra=f'opacity="{0.5+0.5*tw:.2f}"')
    o += ell(820, 260, 80, 80, "#fdf0c2", 0)
    o += ell(850, 240, 70, 70, _sky(0, 0.9), 0)
    for i, (x, w, h) in enumerate(((0, 180, 420), (170, 140, 300), (300, 200, 480), (490, 150, 360), (630, 220, 520), (840, 240, 380))):
        o += rect(x, 1180 - h, w, h + 10, "#2a3460", 2, 0)
        for wy in range(1180 - h + 40, 1150, 70):
            for wx in range(x + 25, x + w - 30, 55):
                if (wx + wy + i) % 3:
                    o += rect(wx, wy, 26, 34, "#ffd166", 3, 0, extra='opacity="0.8"')
    o += f'<rect x="0" y="1180" width="1080" height="740" fill="#5b4b6e"/>'
    o += path("M0 1180 L1080 1180", "none", 10)
    return o

def scene_park(evening=0, night=0, t=0):
    o = f'<rect width="1080" height="1920" fill="{_sky(evening, night)}"/>'
    o += ell(540, 1250, 900, 350, "#8cc084", SW)
    o += f'<rect x="0" y="1250" width="1080" height="670" fill="#8cc084"/>'
    for (x, s) in ((140, 1.0), (930, 0.85)):
        o += g(path("M-30 0 L-20 -300 L20 -300 L30 0 Z", P["trunk"]) + ell(0, -360, 150, 130, P["leaf"]) + ell(-40, -400, 70, 60, P["leaf_l"], 0), x, 1080, s)
    o += rect(360, 980, 360, 30, P["wood"], 8, 6) + rect(360, 1030, 360, 30, P["wood"], 8, 6)
    o += path("M390 1060 L390 1120 M690 1060 L690 1120", "none", 12)
    for i in range(7):
        x = 80 + i * 150
        o += ell(x, 1500 + (i % 2) * 120, 14, 14, ["#ffd166", "#f28482", "#ffffff"][i % 3], 4)
    return o

def scene_home(evening=0, night=0, t=0):
    o = f'<rect width="1080" height="1920" fill="#f3d9c4"/>'
    for x in range(0, 1080, 90):
        o += f'<rect x="{x}" y="0" width="45" height="1180" fill="#efcfb6"/>'
    o += rect(640, 240, 320, 300, _sky(evening, night), 20)
    o += path("M800 240 L800 540 M640 390 L960 390", "none", SW)
    o += f'<rect x="0" y="1180" width="1080" height="740" fill="#b07d62"/>'
    o += rect(80, 1000, 920, 200, P["lilac"], 40) + rect(60, 920, 960, 120, "#b89cc9", 40)
    return o

def scene_workshop(evening=0, night=0, t=0):
    """Santa's workshop at the North Pole: wooden walls, a snowy window, a fireplace and toy shelves."""
    o = f'<rect width="1080" height="1920" fill="#c98b5a"/>'
    for x in range(0, 1080, 120):
        o += path(f"M{x} 0 L{x} 1180", "none", 6, "#a86f43")
    o += rect(110, 230, 380, 360, _sky(evening, max(night, 0.5)), 24)
    o += path("M300 230 L300 590 M110 410 L490 410", "none", SW)
    o += path("M118 560 Q200 520 300 555 Q400 520 482 560 L482 582 L118 582 Z", P["snow"], 0)
    o += rect(620, 300, 360, 22, P["wood_d"], 6, 6) + rect(620, 470, 360, 22, P["wood_d"], 6, 6)
    for i, col in enumerate((P["red"], P["teal"], P["mustard"], P["lilac"])):
        o += rect(645 + i * 85, 230, 60, 70, col, 8, 5)
        o += ell(675 + i * 85, 440, 28, 28, (P["gold"], P["green"], P["red"], "#7fd1ff")[i], 5)
    o += rect(640, 820, 340, 360, "#8a8f98", 10) + rect(700, 920, 220, 260, "#3b2a24", 60, 6)
    fl = 1 + 0.12 * math.sin(t * 9)
    o += path(f"M740 1170 Q760 {1060 - 30 * fl:.0f} 800 {1000 - 40 * fl:.0f} Q830 1080 870 1040 Q890 1120 880 1170 Z", "#ff9f1c", 5)
    o += path(f"M770 1170 Q790 1100 810 {1070 - 20 * fl:.0f} Q830 1120 850 1170 Z", "#ffd166", 0)
    o += f'<rect x="0" y="1180" width="1080" height="740" fill="#8a522a"/>'
    o += path("M0 1180 L1080 1180", "none", 10)
    return o

def snow(t, n=55, ground=None):
    """Falling snow; optional snow drift along the ground line."""
    o = ""
    for i in range(n):
        x = ((i * 0.618034) % 1) * 1080 + 30 * math.sin(t * 1.3 + i)
        y = ((i * 0.381966 + t * (0.07 + 0.04 * (i % 3))) % 1) * 1960 - 30
        r = 5 + (i % 4) * 3
        o += ell(x, y, r, r, "#ffffff", 0, extra='opacity="0.92"')
    if ground:
        o += path(f"M0 {ground} Q180 {ground-30} 360 {ground-8} Q560 {ground-34} 760 {ground-6} Q920 {ground-28} 1080 {ground-10} L1080 {ground+40} L0 {ground+40} Z", P["snow"], 6)
    return o

def fairy_lights(t, y=120):
    """A string of blinking Christmas lights across the top of the frame."""
    o = path(f"M-20 {y} Q270 {y+70} 540 {y+10} Q810 {y+70} 1100 {y}", "none", 5)
    for i in range(14):
        x = -10 + i * 80
        yy = y + 40 * math.sin(math.pi * ((x % 540) / 540)) + 18
        col = (P["red"], P["gold"], "#3ddc97", "#7fd1ff")[i % 4]
        on = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(t * 3 + i * 1.9))
        o += ell(x, yy, 26, 26, col, 0, extra=f'opacity="{on * 0.35:.2f}"') + ell(x, yy, 13, 17, col, 5, extra=f'opacity="{0.5 + on / 2:.2f}"')
    return o

SCENES = {"den": scene_den, "stall": scene_stall, "market": scene_market, "rooftop": scene_rooftop,
          "park": scene_park, "home": scene_home, "workshop": scene_workshop}
SCENE_FRONT = {"den": scene_den_front, "stall": scene_stall_front}
# y of the characters' feet in each scene, and the scale they are drawn at
SCENE_BASE = {"den": (1150, 0.82), "stall": (1150, 0.82), "market": (1310, 0.95), "rooftop": (1310, 0.95),
              "park": (1310, 0.95), "home": (1290, 0.92), "workshop": (1290, 0.92)}

def tint(evening=0, night=0):
    return _tint(evening, night)
