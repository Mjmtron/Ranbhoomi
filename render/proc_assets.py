"""Procedurally generated textures, floor/ceiling maps and sprites (no external files)."""
import numpy as np
import pygame

from sim.level import FLOOR_NAMES

SHADES = 16
_rng = np.random.default_rng(5)


def _base(color, noise=8):
    a = np.empty((64, 64, 3), np.float32)
    a[:] = color
    a += _rng.normal(0, noise, (64, 64, 1)).astype(np.float32)
    return a


def _tint(a, y0, y1, x0, x1, lo=.85, hi=1.15):
    a[y0:y1, x0:x1] *= lo + (hi - lo) * _rng.random()


def t_brick():
    a = _base((132, 58, 46), 9)
    for k, y in enumerate(range(0, 64, 8)):
        off = 0 if k % 2 == 0 else 8
        for bx in range(-1, 5):
            x0, x1 = max(0, off + bx * 16), min(64, off + bx * 16 + 16)
            if x1 > x0:
                _tint(a, y, y + 8, x0, x1)
        for x in range(off, 64, 16):
            a[y:y + 8, x] = (165, 160, 152)
        a[y, :] = (165, 160, 152)
    return a


def t_concrete():
    a = _base((112, 112, 108), 8)
    for _ in range(6):
        x, y = _rng.integers(0, 56, 2)
        _tint(a, y, y + 8, x, x + 8, .8, .95)
    a[:, 31:33] *= .8
    a[31:33, :] *= .8
    return a


def t_drywall():
    a = _base((186, 176, 150), 4)
    a[56:64] = _base((96, 78, 60), 4)[56:64]
    a[0:2] *= .85
    return a


def t_tilewall():
    a = _base((190, 200, 200), 4)
    a[::16, :] = (130, 145, 145)
    a[:, ::16] = (130, 145, 145)
    return a


def t_metal():
    a = _base((82, 88, 94), 5)
    a[:, ::32] *= .6
    a[::32, :] *= .6
    for y in (6, 26, 38, 58):
        for x in (4, 28, 36, 60):
            a[y:y + 2, x:x + 2] = (150, 155, 160)
    for x in range(0, 64, 8):
        a[58:64, x:x + 4] = (190, 160, 30)
        a[58:64, x + 4:x + 8] = (30, 30, 30)
    return a


def t_door():
    a = _base((118, 76, 40), 5)
    a[:3] = a[-3:] = a[:, :3] = a[:, -3:] = (60, 40, 22)
    for (y0, y1) in ((7, 30), (34, 58)):
        a[y0:y1, 8:56] *= .86
        a[y0:y1, 8:10] *= 1.3
        a[y0:y1, 54:56] *= .7
    a[30:34, 40:46] = (210, 180, 70)
    return a


def t_window():
    rgb = _base((100, 150, 190), 6)
    alpha = np.full((64, 64), 70, np.uint8)
    fr = np.zeros((64, 64), bool)
    fr[:6] = fr[-6:] = True
    fr[:, :6] = fr[:, -6:] = True
    fr[:, 29:35] = True
    fr[29:35, :] = True
    rgb[fr] = (92, 66, 40)
    alpha[fr] = 255
    for i in range(10, 26):
        rgb[i, 40 + (i % 6):41 + (i % 6) + 2] = (190, 220, 240)
    return rgb, alpha


def t_void(night):
    if night:
        a = _base((10, 12, 28), 2)
        for _ in range(14):
            x, y = _rng.integers(0, 64, 2)
            a[y, x] = (210, 210, 230)
    else:
        a = np.empty((64, 64, 3), np.float32)
        for y in range(64):
            a[y] = (150 + y * .5, 175 + y * .4, 205)
    return a


def t_crate():
    a = _base((150, 108, 58), 7)
    for y in range(0, 64, 16):
        a[y:y + 1, :] *= .6
    a[:4] = a[-4:] = a[:, :4] = a[:, -4:] = (100, 70, 38)
    for i in range(4, 60):
        a[i, i:i + 3] = (110, 78, 42)
        a[i, 63 - i - 3:63 - i] = (110, 78, 42)
    return a


def t_table():
    a = _base((132, 92, 52), 4)
    a += (np.sin(np.arange(64) * .6)[None, :, None] * 8).astype(np.float32)
    a[:4] = (175, 135, 85)
    a[48:] *= .7
    return a


def t_cabinet():
    a = _base((96, 60, 36), 4)
    a[:, 31:33] = (40, 25, 15)
    a[:3] = a[-3:] = (50, 32, 20)
    a[28:36, 26:29] = a[28:36, 35:38] = (200, 170, 70)
    return a


def t_bed():
    a = _base((52, 82, 134), 4)
    a[:20, :24] = (235, 235, 235)
    a[48:] = (80, 56, 36)
    a[20:22] *= .7
    return a


def t_counter():
    a = _base((60, 60, 66), 3)
    a[:10] = (176, 182, 188)
    a[10:12] = (110, 112, 116)
    a[:, ::21] *= .5
    a[34:38, 14:18] = a[34:38, 44:48] = (190, 190, 190)
    return a


def t_sofa():
    a = _base((126, 40, 44), 5)
    a[:20] *= .75
    a[:, ::32] *= .7
    a[44:] *= .6
    return a


def t_desk():
    a = _base((156, 124, 82), 4)
    a[:6] = (190, 160, 110)
    a[14:36, 34:60] *= .8
    a[24:27, 44:50] = (210, 190, 90)
    return a


def t_barrel():
    a = _base((46, 96, 62), 4)
    a[8:12] = a[52:56] = (80, 80, 84)
    a[:, 20:26] *= 1.3
    a[:, 50:] *= .7
    return a


def t_locker():
    a = _base((112, 122, 134), 4)
    a[:, ::16] *= .55
    for x in range(4, 64, 16):
        a[8:14, x:x + 8] = (50, 55, 62)
    a[34:38, 10:14] = (30, 30, 30)
    return a


def t_shelf():
    a = _base((100, 68, 40), 4)
    for y in range(0, 64, 16):
        a[y:y + 3] = (60, 40, 24)
        x = 4
        while x < 58:
            w = int(_rng.integers(6, 14))
            c = tuple(int(v) for v in _rng.integers(60, 220, 3))
            a[y + 4:y + 15, x:x + w] = c
            x += w + 2
    return a


def t_stairs(up):
    a = _base((90, 90, 88), 4)
    for i in range(8):
        y = i * 8
        a[y:y + 3] = (150, 150, 145)
        a[y + 3:y + 8] *= (0.7 + 0.03 * i) if up else (1.1 - 0.05 * i)
    cx = 32
    for i in range(10):
        d = i if up else 9 - i
        a[20 + i * 2:22 + i * 2, cx - d:cx + d] = (240, 210, 60)
    return a


def t_stone():
    a = _base((118, 112, 102), 7)
    y = 0
    while y < 64:
        h = int(_rng.integers(9, 17))
        x = int(_rng.integers(0, 10)) - 10
        while x < 64:
            w = int(_rng.integers(12, 26))
            _tint(a, y, min(64, y + h), max(0, x), min(64, x + w), .78, 1.18)
            a[y:min(64, y + h), max(0, x):max(0, x) + 1] = (60, 56, 50)
            x += w
        a[y, :] = (60, 56, 50)
        y += h
    return a


def t_adobe():
    a = _base((178, 148, 106), 9)
    for _ in range(9):
        x, y = _rng.integers(0, 52, 2)
        _tint(a, y, y + 12, x, x + 12, .88, 1.08)
    for _ in range(3):                                   # cracks
        x = int(_rng.integers(6, 58))
        for yy in range(int(_rng.integers(0, 30)), 64, 1):
            x = max(0, min(63, x + int(_rng.integers(-1, 2))))
            a[yy, x] *= .6
            if yy > 40:
                break
    return a


def t_plank():
    a = _base((112, 80, 50), 5)
    for x in range(0, 64, 10):
        _tint(a, 0, 64, x, x + 10, .8, 1.12)
        a[:, x] = (46, 32, 22)
    for y in (6, 30, 54):
        for x in range(4, 64, 10):
            a[y:y + 2, x:x + 2] = (40, 40, 44)
    return a


def t_sandbag():
    a = _base((150, 134, 96), 6)
    for k, y in enumerate(range(0, 64, 16)):
        off = 0 if k % 2 == 0 else 14
        for x in range(off - 28, 64, 28):
            x0, x1 = max(0, x), min(64, x + 28)
            if x1 > x0:
                _tint(a, y, y + 16, x0, x1, .82, 1.12)
                a[y + 15, x0:x1] = (70, 60, 42)
                a[y:y + 16, x0:x0 + 1] = (70, 60, 42)
    return a


def t_rock():
    a = _base((78, 72, 66), 10)
    for _ in range(14):
        x, y = _rng.integers(0, 52, 2)
        _tint(a, y, y + 14, x, x + 14, .65, 1.25)
    return a


def t_tin():
    a = _base((132, 138, 142), 4)
    for x in range(0, 64, 8):
        a[:, x:x + 4] *= 1.14
        a[:, x + 4:x + 8] *= .84
    for _ in range(5):                                   # rust streaks
        x = int(_rng.integers(0, 60))
        a[int(_rng.integers(0, 20)):, x:x + 2] *= np.array([1.05, .78, .6], np.float32)
    return a


def t_pillar():
    a = _base((120, 120, 116), 5)
    a[:, :5] *= .72
    a[:, -5:] *= .72
    a[:, 5:8] *= 1.1
    a[:6, :] *= .8
    return a


def build_textures():
    T = {
        "brick": t_brick(), "concrete": t_concrete(), "drywall": t_drywall(), "tilewall": t_tilewall(),
        "metal": t_metal(), "door": t_door(), "window": t_window(), "void_night": t_void(True),
        "void_day": t_void(False), "crate": t_crate(), "table": t_table(), "cabinet": t_cabinet(),
        "bed": t_bed(), "counter": t_counter(), "sofa": t_sofa(), "desk": t_desk(), "barrel": t_barrel(),
        "locker": t_locker(), "shelf": t_shelf(), "stairs_up": t_stairs(True), "stairs_down": t_stairs(False),
        "stone": t_stone(), "adobe": t_adobe(), "plank": t_plank(), "sandbag": t_sandbag(), "rock": t_rock(),
        "tin": t_tin(), "pillar": t_pillar(),
    }
    return T


class TexLib:
    """Pre-shaded 1-pixel-wide texture columns: cols[tex][level][x]."""

    def __init__(self):
        self.names, self.index, self.cols = [], {}, []
        for name, val in build_textures().items():
            rgb, alpha = val if isinstance(val, tuple) else (val, None)
            levels = []
            for lvl in range(SHADES):
                f = 0.03 + 0.97 * (lvl / (SHADES - 1))
                arr = np.clip(rgb * f, 0, 255).astype(np.uint8)
                if alpha is None:
                    s = pygame.image.frombuffer(arr.tobytes(), (64, 64), "RGB").convert()
                else:
                    s = pygame.image.frombuffer(np.dstack((arr, alpha)).tobytes(), (64, 64), "RGBA").convert_alpha()
                levels.append([s.subsurface((x, 0, 1, 64)).copy() for x in range(64)])
            self.index[name] = len(self.names)
            self.names.append(name)
            self.cols.append(levels)


# ---------------------------------------------------------------- floors / ceilings
def _floor_arrays():
    out = []
    for name in FLOOR_NAMES:
        if name == "tile":
            a = _base((150, 150, 146), 4)
            a[::32, :] *= .8
            a[:, ::32] *= .8
            for y in range(0, 64, 32):
                for x in range(0, 64, 32):
                    if (x // 32 + y // 32) % 2:
                        a[y:y + 32, x:x + 32] *= .88
        elif name == "wood":
            a = _base((122, 84, 52), 4)
            for x in range(0, 64, 8):
                _tint(a, 0, 64, x, x + 8, .8, 1.1)
                a[:, x] *= .6
        elif name == "carpet":
            a = _base((72, 52, 64), 10)
        elif name == "concrete":
            a = _base((96, 96, 92), 8)
        elif name == "kitchen":
            a = _base((205, 205, 198), 3)
            a[::8, :] = (150, 150, 146)
            a[:, ::8] = (150, 150, 146)
        elif name == "metal":
            a = _base((62, 66, 72), 4)
            a[::4, :] *= .6
            a[:, ::16] *= .5
        elif name == "sand":
            a = _base((198, 174, 122), 6)
            for y in range(0, 64, 6):
                a[y, :] *= .93
            for _ in range(6):
                x, y = _rng.integers(0, 52, 2)
                _tint(a, y, y + 10, x, x + 12, .92, 1.06)
        elif name == "cobble":
            a = _base((108, 102, 96), 6)
            for y in range(0, 64, 16):
                for x in range((y // 16 % 2) * 8, 64, 16):
                    _tint(a, y, y + 16, x, x + 16, .8, 1.15)
                    a[y, x:x + 16] = (60, 56, 52)
                    a[y:y + 16, x] = (60, 56, 52)
        elif name == "grass":
            a = _base((58, 92, 46), 10)
            for _ in range(60):
                x, y = _rng.integers(0, 62, 2)
                a[y:y + 3, x] = (86, 126, 60)
        elif name == "planks":
            a = _base((96, 70, 44), 4)
            for y in range(0, 64, 10):
                _tint(a, y, y + 10, 0, 64, .82, 1.1)
                a[y, :] = (40, 28, 18)
            for x in (12, 40):
                a[:, x] *= .7
        elif name == "snow":
            a = _base((226, 230, 238), 4)
            for _ in range(10):
                x, y = _rng.integers(0, 56, 2)
                _tint(a, y, y + 8, x, x + 8, .93, 1.0)
        else:
            a = _base((84, 68, 48), 14)
            for _ in range(8):
                x, y = _rng.integers(0, 56, 2)
                _tint(a, y, y + 8, x, x + 8, .7, 1.0)
        out.append(a)
    return np.stack(out)


def _ceiling():
    a = _base((84, 84, 88), 3)
    a[::32, :] *= .6
    a[:, ::32] *= .6
    a[12:20, 12:52] = (200, 200, 190)
    return a


def _ceiling_tin():
    a = _base((96, 100, 104), 3)
    for x in range(0, 64, 8):
        a[:, x:x + 4] *= 1.18
        a[:, x + 4:x + 8] *= .8
    a[28:36, :] *= .7                                     # purlin
    return a


def _ceiling_rock():
    a = _base((52, 48, 44), 8)
    for _ in range(12):
        x, y = _rng.integers(0, 52, 2)
        _tint(a, y, y + 14, x, x + 14, .6, 1.3)
    return a


def _sky(night):
    if night:
        a = _base((8, 10, 24), 1.5)
        for _ in range(30):
            x, y = _rng.integers(0, 64, 2)
            a[y, x] = (220, 220, 240)
    else:
        a = _base((135, 165, 205), 3)
    return a


FLOOR_STACK = _floor_arrays()
CEIL = _ceiling()
CEIL_TIN = _ceiling_tin()
CEIL_ROCK = _ceiling_rock()
SKY = {True: _sky(True), False: _sky(False)}


# ---------------------------------------------------------------- sprites
PAL = {
    "rifleman": dict(uni=(84, 92, 62), vest=(52, 58, 46), pants=(70, 76, 54), helmet=(62, 72, 52), hat="helmet"),
    "heavy": dict(uni=(66, 66, 76), vest=(34, 34, 40), pants=(50, 50, 58), helmet=(22, 22, 28), hat="visor"),
    "sniper": dict(uni=(74, 90, 56), vest=(60, 76, 48), pants=(66, 82, 52), helmet=(84, 100, 58), hat="boonie"),
    "guard": dict(uni=(62, 78, 108), vest=(44, 52, 70), pants=(48, 56, 78), helmet=(40, 48, 66), hat="cap"),
    "commander": dict(uni=(34, 32, 34), vest=(28, 26, 30), pants=(30, 30, 34), helmet=(150, 30, 32), hat="beret"),
    "civilian": dict(uni=(196, 196, 208), vest=(196, 196, 208), pants=(60, 72, 112), helmet=(80, 52, 30), hat="hair"),
    "hostage": dict(uni=(226, 226, 230), vest=(226, 226, 230), pants=(90, 92, 98), helmet=(60, 40, 28), hat="hair"),
}
SKIN = (206, 166, 132)


def _person(kind, pose):
    p = PAL[kind]
    S = pygame.Surface((48, 96), pygame.SRCALPHA)
    cx = 24
    big = kind == "heavy"
    armed = kind not in ("civilian", "hostage")
    ls, rs = {"walk0": (-4, 4), "walk1": (4, -4)}.get(pose, (0, 0))
    lw = 9 if big else 7
    tw = 28 if big else 21
    D = pygame.draw
    D.polygon(S, p["pants"], [(cx - lw - 1, 52), (cx - 1, 52), (cx - 1 + ls, 88), (cx - lw - 1 + ls, 88)])
    D.polygon(S, p["pants"], [(cx + 1, 52), (cx + lw + 1, 52), (cx + lw + 1 + rs, 88), (cx + 1 + rs, 88)])
    D.rect(S, (24, 22, 20), (cx - lw - 2 + ls, 86, lw + 2, 8))
    D.rect(S, (24, 22, 20), (cx + rs + 1, 86, lw + 2, 8))
    D.rect(S, p["uni"], (cx - tw // 2, 22, tw, 32))
    D.rect(S, p["vest"], (cx - tw // 2 + 2, 24, tw - 4, 22))
    D.rect(S, (30, 28, 24), (cx - tw // 2, 50, tw, 4))
    if armed:
        D.line(S, (24, 24, 26), (cx - 18 if kind == "sniper" else cx - 13, 50), (cx + (18 if kind == "sniper" else 13), 32), 4)
        D.line(S, p["uni"], (cx - tw // 2 + 1, 28), (cx - 3, 44), 5)
        D.line(S, p["uni"], (cx + tw // 2 - 1, 28), (cx + 8, 36), 5)
    elif pose == "stun" or kind == "civilian":
        D.line(S, p["uni"], (cx - tw // 2, 26), (cx - 12, 8), 5)
        D.line(S, p["uni"], (cx + tw // 2, 26), (cx + 12, 8), 5)
    else:
        D.line(S, p["uni"], (cx - tw // 2, 26), (cx - 4, 46), 5)
        D.line(S, p["uni"], (cx + tw // 2, 26), (cx + 4, 46), 5)
    if pose == "stun" and armed:
        D.line(S, p["uni"], (cx - tw // 2, 26), (cx - 5, 14), 5)
        D.line(S, p["uni"], (cx + tw // 2, 26), (cx + 5, 14), 5)
    D.circle(S, SKIN, (cx, 14), 7)
    hat = p["hat"]
    if hat == "helmet":
        D.ellipse(S, p["helmet"], (cx - 8, 5, 16, 11))
    elif hat == "visor":
        D.ellipse(S, p["helmet"], (cx - 9, 4, 18, 14))
        D.rect(S, (180, 30, 30), (cx - 6, 12, 12, 2))
    elif hat == "boonie":
        D.ellipse(S, p["helmet"], (cx - 11, 8, 22, 6))
        D.ellipse(S, p["helmet"], (cx - 7, 3, 14, 9))
        for i in range(6):
            D.circle(S, (50, 70, 40), (cx - 10 + i * 4, 18 + (i % 2) * 3), 3)
    elif hat == "cap":
        D.ellipse(S, p["helmet"], (cx - 8, 5, 16, 8))
        D.rect(S, p["helmet"], (cx - 9, 11, 18, 2))
    elif hat == "beret":
        D.ellipse(S, p["helmet"], (cx - 10, 4, 20, 8))
        D.rect(S, (210, 180, 60), (cx + 4, 8, 3, 3))
        D.rect(S, (170, 40, 40), (cx - tw // 2, 22, 5, 3))
        D.rect(S, (210, 180, 60), (cx + tw // 2 - 5, 22, 5, 3))
    else:
        D.ellipse(S, p["helmet"], (cx - 8, 5, 16, 9))
    D.rect(S, (30, 24, 20), (cx - 4, 14, 2, 2))
    D.rect(S, (30, 24, 20), (cx + 2, 14, 2, 2))
    if pose == "shoot" and armed:
        gx = cx - (18 if kind == "sniper" else 14)
        D.polygon(S, (255, 230, 120), [(gx, 50), (gx - 7, 45), (gx - 3, 50), (gx - 8, 55)])
        D.circle(S, (255, 255, 200), (gx, 50), 3)
    if pose == "hit":
        S.fill((110, 40, 40, 0), special_flags=pygame.BLEND_RGB_ADD)
    return S


def make_sprite(kind, pose):
    if pose == "dead":
        p = PAL[kind]
        S = pygame.Surface((48, 96), pygame.SRCALPHA)
        pygame.draw.rect(S, p["uni"], (6, 80, 34, 10))
        pygame.draw.rect(S, p["pants"], (30, 82, 16, 8))
        pygame.draw.circle(S, SKIN, (6, 85), 5)
        pygame.draw.rect(S, (60, 10, 10), (14, 88, 14, 3))
        return S
    if pose in ("crouch", "kneel"):
        full = _person(kind, "idle")
        S = pygame.Surface((48, 96), pygame.SRCALPHA)
        S.blit(pygame.transform.scale(full, (48, 58)), (0, 38))
        if kind == "hostage":
            pygame.draw.rect(S, (150, 120, 60), (18, 70, 12, 3))
        return S
    return _person(kind, pose)


class Sprites:
    def __init__(self):
        self.cache = {}
        self.items = self._items()
        self.puff = self._puff()

    def get(self, kind, pose):
        k = (kind, pose)
        s = self.cache.get(k)
        if s is None:
            s = self.cache[k] = make_sprite(kind, pose)
        return s

    def _puff(self):
        S = pygame.Surface((64, 64), pygame.SRCALPHA)
        for r in range(32, 0, -1):
            a = int(60 * (1 - r / 32) ** 0.7)
            pygame.draw.circle(S, (190, 190, 195, a), (32, 32), r)
        return S

    def _items(self):
        D = pygame.draw
        out = {}
        s = pygame.Surface((24, 20), pygame.SRCALPHA)
        D.rect(s, (235, 235, 235), (0, 2, 24, 18))
        D.rect(s, (200, 30, 30), (9, 4, 6, 14))
        D.rect(s, (200, 30, 30), (4, 9, 16, 4))
        out["medkit"] = s
        s = pygame.Surface((24, 16), pygame.SRCALPHA)
        D.rect(s, (84, 92, 50), (0, 0, 24, 16))
        D.rect(s, (200, 170, 60), (3, 4, 18, 3))
        D.rect(s, (200, 170, 60), (3, 9, 18, 3))
        out["ammo"] = s
        s = pygame.Surface((24, 28), pygame.SRCALPHA)
        D.rect(s, (40, 48, 60), (2, 0, 20, 28))
        D.rect(s, (80, 90, 110), (6, 4, 12, 6))
        out["vest"] = s
        s = pygame.Surface((26, 18), pygame.SRCALPHA)
        D.rect(s, (30, 32, 36), (0, 10, 26, 8))
        D.rect(s, (40, 60, 90), (3, 0, 20, 11))
        D.rect(s, (120, 200, 255), (5, 2, 16, 7))
        out["intel"] = s
        s = pygame.Surface((32, 56), pygame.SRCALPHA)
        D.rect(s, (30, 32, 36), (2, 30, 28, 26))
        D.rect(s, (20, 22, 26), (0, 0, 32, 30))
        D.rect(s, (40, 200, 90), (3, 3, 26, 24))
        for i in range(4):
            D.line(s, (10, 90, 40), (5, 7 + i * 5), (24 - i * 3, 7 + i * 5), 2)
        out["terminal"] = s
        for k, c in (("g_flash", (225, 225, 150)), ("g_smoke", (150, 155, 160)), ("g_frag", (70, 84, 58))):
            s = pygame.Surface((12, 12), pygame.SRCALPHA)
            D.circle(s, c, (6, 7), 5)
            D.rect(s, (50, 50, 50), (4, 0, 4, 3))
            out[k] = s
        s = pygame.Surface((18, 12), pygame.SRCALPHA)
        D.rect(s, (70, 70, 60), (0, 0, 18, 12))
        D.rect(s, (230, 200, 40), (2, 2, 14, 3))
        D.circle(s, (255, 40, 40), (14, 8), 2)
        out["charge"] = s
        s = pygame.Surface((8, 8), pygame.SRCALPHA)
        D.circle(s, (255, 255, 255), (4, 4), 4)
        out["dot"] = s
        return out
