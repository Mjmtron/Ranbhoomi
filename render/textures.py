"""Panda3D textures built from the procedural generators in proc_assets (no image files needed)."""
import numpy as np
from panda3d.core import SamplerState, Texture

from render.proc_assets import CEIL, CEIL_ROCK, CEIL_TIN, FLOOR_STACK, build_textures
from sim.level import FLOOR_NAMES


def _make(rgb, alpha=None, name="tex", repeat=True, smooth=True):
    """rgb: (h, w, 3) float/uint8 array, alpha: optional (h, w) uint8."""
    arr = np.clip(rgb, 0, 255).astype(np.uint8)
    h, w = arr.shape[:2]
    tex = Texture(name)
    if alpha is None:
        data = np.ascontiguousarray(arr[::-1])        # Panda stores the bottom row first
        tex.setup2dTexture(w, h, Texture.T_unsigned_byte, Texture.F_rgb)
        tex.setRamImageAs(data.tobytes(), "RGB")
    else:
        data = np.ascontiguousarray(np.dstack((arr, alpha.astype(np.uint8)))[::-1])
        tex.setup2dTexture(w, h, Texture.T_unsigned_byte, Texture.F_rgba)
        tex.setRamImageAs(data.tobytes(), "RGBA")
    if repeat:
        tex.setWrapU(SamplerState.WM_repeat)
        tex.setWrapV(SamplerState.WM_repeat)
    else:
        tex.setWrapU(SamplerState.WM_clamp)
        tex.setWrapV(SamplerState.WM_clamp)
    tex.setMagfilter(SamplerState.FT_nearest if not smooth else SamplerState.FT_linear)
    tex.setMinfilter(SamplerState.FT_linear_mipmap_linear)
    tex.setAnisotropicDegree(4)
    return tex


def _radial(size, power, rgb=(255, 255, 255), peak=255):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    c = (size - 1) / 2.0
    d = np.sqrt((xx - c) ** 2 + (yy - c) ** 2) / c
    a = np.clip(1.0 - d, 0, 1) ** power * peak
    rgbarr = np.zeros((size, size, 3), np.float32)
    rgbarr[:] = rgb
    return rgbarr, a


def _plaster_ceiling():
    """Period ceiling: cream lime plaster with dark timber beams (no modern light panels)."""
    rng = np.random.RandomState(7)
    img = np.zeros((64, 64, 3), np.float32)
    img[:] = (190, 180, 158)
    img += rng.normal(0, 5, (64, 64, 1))
    img[0:6, :] = (84, 58, 36) + rng.normal(0, 4, (6, 64, 1))      # beam
    img[6:8, :] *= 0.8                                              # beam shadow
    img[:, 62:64] *= 0.92
    return img


class TextureLibrary:
    """All textures used by the 3D renderer, keyed by name."""

    def __init__(self):
        self.tex = {}
        for name, val in build_textures().items():
            rgb, alpha = val if isinstance(val, tuple) else (val, None)
            self.tex[name] = _make(rgb, alpha, name, smooth=False)
        for i, name in enumerate(FLOOR_NAMES):
            self.tex["floor:" + name] = _make(FLOOR_STACK[i], None, "floor_" + name, smooth=False)
        self.tex["ceiling"] = _make(CEIL, None, "ceiling", smooth=False)
        self.tex["ceiling_tin"] = _make(CEIL_TIN, None, "ceiling_tin", smooth=False)
        self.tex["ceiling_rock"] = _make(CEIL_ROCK, None, "ceiling_rock", smooth=False)
        self.tex["ceiling_plain"] = _make(_plaster_ceiling(), None, "ceiling_plain", smooth=False)
        white = np.full((4, 4, 3), 255, np.uint8)
        self.white = _make(white, None, "white")
        rgb, a = _radial(64, 0.9)
        self.puff = _make(rgb, a, "puff", repeat=False)
        rgb, a = _radial(64, 1.6, rgb=(255, 230, 160))
        self.flash = _make(rgb, a, "flash", repeat=False)
        rgb, a = _radial(32, 0.7, rgb=(0, 0, 0), peak=170)
        self.shadow = _make(rgb, a, "shadow", repeat=False)

    def get(self, name):
        return self.tex[name]
