"""Crayon / hand-drawn look, applied to a rendered art frame (numpy only, no AI).

- wobble: lines and edges are slightly irregular (fixed, never moves: no flicker)
- wax grain: diagonal streaky noise lets paper show through the colour, like crayon on paper
- rough outlines: dark lines get broken and thickened a little
- paper: warm off-white tint and fibre texture over everything
"""
import numpy as np
from scipy import ndimage

H, W = 1920, 1080
_cache = {}


def _noise(seed, shape, sigma):
    r = np.random.default_rng(seed)
    n = ndimage.gaussian_filter(r.standard_normal(shape).astype(np.float32), sigma)
    return n / (n.std() + 1e-6)


def _static():
    if "grain" not in _cache:
        r = np.random.default_rng(7)
        g = r.random((H, W)).astype(np.float32)
        # streaks along ~30 degrees: blur along a rotated axis
        g = ndimage.rotate(g, 30, reshape=False, mode="wrap")
        g = ndimage.uniform_filter1d(g, 9, axis=1)
        g = ndimage.rotate(g, -30, reshape=False, mode="wrap")
        g = (g - g.mean()) / (g.std() + 1e-6)
        fibre = _noise(11, (H, W), 1.2) * 0.6 + _noise(12, (H, W), 6) * 0.4
        _cache["grain"] = g
        _cache["fibre"] = fibre
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _cache["grid"] = (yy, xx)
    return _cache["grain"], _cache["fibre"], _cache["grid"]


def crayon(rgb, frame=0, boil_every=0, wobble=2.4, strength=1.0):
    """rgb: HxWx3 uint8 array. Returns uint8 array in the crayon style.

    boil_every=0 keeps the lines still (easy on the eyes). A value like 4 makes them
    re-wobble every few frames (classic 'line boil'), which can feel jittery.
    """
    grain, fibre, (yy, xx) = _static()
    seed = 1000 + (frame // boil_every if boil_every else 0)
    key = ("warp", seed, wobble, strength)
    if key not in _cache:
        dx = _noise(seed, (H // 8, W // 8), 2.5)
        dy = _noise(seed + 1, (H // 8, W // 8), 2.5)
        _cache[key] = (ndimage.zoom(dx, 8, order=1)[:H, :W] * wobble * strength,
                       ndimage.zoom(dy, 8, order=1)[:H, :W] * wobble * strength)
    dx, dy = _cache[key]
    img = rgb.astype(np.float32) / 255.0
    out = np.empty_like(img)
    for c in range(3):
        out[..., c] = ndimage.map_coordinates(img[..., c], [yy + dy, xx + dx], order=1, mode="nearest")

    lum = out.mean(axis=2)
    dark = np.clip((0.35 - lum) / 0.25, 0, 1)            # outline pixels
    paper = np.array([0.98, 0.96, 0.90], np.float32)

    # wax grain: lighter where grain is high (paper peeks through), only on coloured fills
    fill = 1.0 - dark
    peek = np.clip(grain * 0.18 + 0.02, 0, 0.35) * fill * strength
    out = out * (1 - peek[..., None]) + paper * peek[..., None]
    # slight colour variation inside fills
    out *= (1.0 + grain[..., None] * 0.045 * strength * fill[..., None])

    # rough, broken outlines
    if ("rough", seed) not in _cache:
        _cache[("rough", seed)] = _noise(seed + 7, (H, W), 0.8)
    rough = _cache[("rough", seed)]
    out = out * (1 - dark[..., None] * np.clip(rough * 0.12, 0, 0.25)[..., None])
    thick = ndimage.grey_erosion(out, size=(2, 2, 1))
    out = np.where(dark[..., None] > 0.5, np.minimum(out, thick), out)

    # paper tint + fibre over everything
    out = out * (0.94 + 0.06 * paper) + fibre[..., None] * 0.018 * strength
    return (np.clip(out, 0, 1) * 255).astype(np.uint8)
