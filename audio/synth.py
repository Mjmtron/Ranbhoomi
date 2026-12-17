"""Procedural audio: every sound is synthesised at start-up (no external assets).
Positional sounds use distance attenuation, stereo panning and wall occlusion."""
import math

import numpy as np
import pygame

SR = 22050
_rng = np.random.default_rng(11)


def _n(n):
    return _rng.uniform(-1, 1, n)


def _t(n):
    return np.arange(n) / SR


def _lp(x, k):
    return x if k <= 1 else np.convolve(x, np.ones(k) / k, mode="same")


def _hp(x, k):
    return x - _lp(x, k)


def _env(n, decay, attack=0.002):
    t = _t(n)
    return np.minimum(1, t / attack) * np.exp(-t / decay)


def _sweep(f0, f1, n):
    return np.sin(2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / SR)


def _tone(freq, dur, decay=None):
    n = int(SR * dur)
    return np.sin(2 * np.pi * freq * _t(n)) * _env(n, decay or dur * 0.5, 0.003)


def _place(buf, snd, t0, gain=1.0):
    i = int(t0 * SR)
    j = min(len(buf), i + len(snd))
    if j > i:
        buf[i:j] += snd[:j - i] * gain
    return buf


def gun(dur, decay, lp, thump, crack=1.0):
    n = int(SR * dur)
    body = _lp(_n(n), lp) * _env(n, decay)
    snap = _hp(_n(n), 3) * _env(n, decay * 0.25) * crack
    th = _sweep(thump * 2.5, thump, n) * _env(n, decay * 1.2)
    return body * 1.4 + snap * 0.5 + th * 0.9


def voice(f0s, forms, dur):
    n = int(SR * dur)
    t = _t(n)
    f0 = np.interp(t, np.linspace(0, dur, len(f0s)), f0s)
    ph = np.cumsum(f0) / SR
    pulse = np.exp(-((ph % 1.0) * 6.0))
    k = np.linspace(0, dur, len(forms))
    f1 = np.interp(t, k, [f[0] for f in forms])
    f2 = np.interp(t, k, [f[1] for f in forms])
    sig = pulse * (np.sin(2 * np.pi * np.cumsum(f1) / SR) * 0.7 +
                   np.sin(2 * np.pi * np.cumsum(f2) / SR) * 0.4)
    sig += _lp(_n(n), 4) * 0.08
    return sig * np.minimum(1, t / 0.02) * np.minimum(1, np.maximum(0, (dur - t) / 0.05))


SURF_MAP = {"tile": "tile", "kitchen": "tile", "wood": "wood", "carpet": "carpet",
            "concrete": "concrete", "metal": "metal", "dirt": "dirt"}


def foot(surf, variant):
    """Heel strike + toe tap with a surface-specific body, resonance and grit."""
    n = int(SR * 0.26)
    t = _t(n)
    r = np.random.default_rng(100 + variant * 7 + len(surf))
    nz = lambda m: r.uniform(-1, 1, m)
    out = np.zeros(n)
    k, dec, heel, ring, rf, grit = 8, .04, 1.0, 0.0, 0, 0.0
    if surf == "tile":
        k, dec, heel, ring, rf = 5, .035, 1.2, .18, 1700
    elif surf == "wood":
        k, dec, heel, ring, rf = 9, .06, .8, .35, 170 + variant * 18
    elif surf == "carpet":
        k, dec, heel, ring, rf = 20, .05, .25, 0.0, 0
    elif surf == "concrete":
        k, dec, heel, ring, rf = 7, .04, .8, .08, 900
    elif surf == "metal":
        k, dec, heel, ring, rf = 4, .03, 1.3, .55, 800 + variant * 150
    elif surf == "dirt":
        k, dec, heel, ring, rf, grit = 6, .09, .35, 0, 0, 1.0
    m = n
    heel_s = _hp(nz(m), 3) * np.exp(-t / .008) * heel
    body = _lp(nz(m), k) * np.exp(-t / dec) * 2.2
    thud = np.sin(2 * np.pi * (70 + variant * 9) * t) * np.exp(-t / .05) * .7
    out += heel_s + body + thud
    if ring and rf:
        out += np.sin(2 * np.pi * rf * t) * np.exp(-t / .07) * ring
    if grit:
        crunch = _lp(nz(m), 3) * (r.random(m) > .86) * np.exp(-t / .12) * 3
        out += crunch
    toe_t = int(SR * (0.07 + 0.01 * variant))
    toe = _lp(nz(m - toe_t), k + 3) * np.exp(-t[:m - toe_t] / (dec * .8)) * 1.1
    out[toe_t:] += toe * 0.55
    return out


def _build():
    S = {}
    for surf in ("tile", "wood", "carpet", "concrete", "metal", "dirt"):
        for v in range(3):
            S[f"foot_{surf}_{v}"] = foot(surf, v)
    n = int(SR * .18)
    S["rustle"] = _hp(_n(n), 3) * _lp(_n(n), 3) * np.sin(np.pi * np.linspace(0, 1, n)) * 3
    n = int(SR * .85)
    t = _t(n)
    S["slide"] = (_hp(_n(n), 6) * _lp(_n(n), 2) * np.exp(-t / .35) * 2.2 +
                  _lp(_n(n), 25) * np.exp(-t / .3) * 1.2)
    n = int(SR * .22)
    S["knife"] = _hp(_n(n), 4) * np.sin(np.pi * np.linspace(0, 1, n)) ** 2 * .9
    n = int(SR * .2)
    S["stab"] = _lp(_n(n), 5) * _env(n, .05) * 2 + _tone(300, .2, .05) * .4
    n = int(SR * .3)
    S["sup"] = _lp(_n(n), 6) * _env(n, .03) * .9 + _hp(_n(n), 5) * _env(n, .01) * .3
    n = int(SR * .25)
    S["cloth"] = _lp(_n(n), 12) * np.sin(np.pi * np.linspace(0, 1, n)) * 1.4
    S["m4"] = gun(0.35, .07, 3, 90)
    S["ak"] = gun(0.40, .09, 4, 70, 1.2)
    S["mp5"] = gun(0.25, .05, 2, 110, .8)
    S["shotgun"] = gun(0.65, .14, 5, 60, 1.1)
    S["pistol"] = gun(0.30, .06, 2, 130, 1.0)
    S["sniper"] = gun(1.1, .25, 6, 50, 1.5)
    S["dry"] = _hp(_n(int(SR * .05)), 2) * _env(int(SR * .05), .01)
    n = int(SR * 1.3)
    b = np.zeros(n)
    _place(b, _hp(_n(int(SR * .05)), 3) * _env(int(SR * .05), .012), 0.0, 1.0)
    _place(b, _lp(_n(int(SR * .08)), 5) * _env(int(SR * .08), .03), 0.55, 1.3)
    _place(b, _hp(_n(int(SR * .05)), 3) * _env(int(SR * .05), .015), 0.85, 1.2)
    _place(b, _lp(_n(int(SR * .08)), 3) * _env(int(SR * .08), .03), 1.1, 1.0)
    S["reload"] = b
    n = int(SR * .7)
    b = np.zeros(n)
    _place(b, _hp(_n(int(SR * .06)), 3) * _env(int(SR * .06), .02), 0.0, 1.3)
    _place(b, _lp(_n(int(SR * .08)), 3) * _env(int(SR * .08), .03), 0.3, 1.3)
    S["pump"] = b
    S["shell"] = _hp(_n(int(SR * .09)), 3) * _env(int(SR * .09), .025) + _tone(2400, .09, .03) * .3
    S["step"] = _lp(_n(int(SR * .14)), 14) * _env(int(SR * .14), .04) * 2.2
    S["step2"] = _lp(_n(int(SR * .14)), 10) * _env(int(SR * .14), .05) * 2.0
    n = int(SR * 1.0)
    t = _t(n)
    S["creak"] = (_sweep(160, 240, n) * (0.5 + 0.5 * np.sin(2 * np.pi * 14 * t)) * .35 +
                  _lp(_n(n), 6) * .25) * np.sin(np.pi * np.minimum(1, t / 1.0)) ** .6
    n = int(SR * .35)
    S["door_fast"] = (_sweep(200, 300, n) * .3 + _lp(_n(n), 6) * .3) * np.sin(np.pi * np.linspace(0, 1, n))
    n = int(SR * .6)
    S["kick"] = (gun(.6, .08, 8, 70, 1.0) * 1.1 + _hp(_n(n), 4) * _env(n, .05) * .6)
    n = int(SR * 2.0)
    S["explosion"] = (_lp(_n(n), 30) * _env(n, .4, .004) * 1.8 + _sweep(90, 28, n) * _env(n, .5) * 1.4 +
                      _hp(_n(n), 5) * _env(n, .08) * .6)
    n = int(SR * 2.0)
    S["flashbang"] = (gun(.4, .05, 2, 200, 2.0)[:n].tolist() + [0] * max(0, n - int(SR * .4)))
    S["flashbang"] = np.array(S["flashbang"])
    S["flashbang"][:] += np.sin(2 * np.pi * 3400 * _t(n)) * np.exp(-_t(n) / 1.0) * .25
    n = int(SR * .3)
    S["ricochet"] = _sweep(3000, 900, n) * _env(n, .08) * .6 + _hp(_n(n), 4) * _env(n, .03) * .5
    S["impact"] = _lp(_n(int(SR * .14)), 8) * _env(int(SR * .14), .04) * 2.0
    S["flesh"] = _lp(_n(int(SR * .15)), 6) * _env(int(SR * .15), .045) * 2.2
    S["whiz"] = _hp(_n(int(SR * .2)), 5) * np.sin(np.pi * np.linspace(0, 1, int(SR * .2))) * .5
    S["hit"] = _tone(1600, .05, .02)
    S["kill"] = np.concatenate([_tone(900, .08, .03), _tone(1300, .1, .04)])
    S["beep"] = _tone(1000, .09, .05)
    S["beep_hi"] = _tone(1900, .09, .05)
    n = int(SR * .22)
    sq = _hp(_n(n), 2) * _env(n, .05) * .6
    S["radio"] = sq
    S["pickup"] = np.concatenate([_tone(700, .07), _tone(1000, .09)])
    S["heal"] = np.concatenate([_tone(500, .1), _tone(700, .1), _tone(900, .14)])
    S["click"] = _tone(1200, .03, .01)
    S["move"] = _tone(800, .025, .01) * .7
    S["clear"] = np.concatenate([_tone(800, .08), _tone(1200, .08), _tone(1600, .16)])
    S["fail"] = np.concatenate([_tone(400, .2), _tone(300, .3)])
    # voices
    S["v_shout1"] = voice([170, 210, 160], [(700, 1200), (500, 1800), (600, 1000)], .55)
    S["v_shout2"] = voice([150, 190, 150], [(450, 1900), (750, 1100), (500, 900)], .5)
    S["v_shout3"] = voice([180, 140], [(800, 1300), (400, 800)], .4)
    S["v_hurt"] = voice([140, 100], [(700, 1100), (500, 900)], .25)
    S["v_die"] = voice([160, 90], [(600, 1100), (450, 800)], .6)
    S["v_cmd"] = voice([110, 130, 95], [(500, 1500), (700, 1000), (450, 850)], .7)
    n = int(SR * 4.0)
    t = _t(n)
    S["ambient"] = (np.sin(2 * np.pi * 50 * t) * .10 + np.sin(2 * np.pi * 100 * t) * .05 +
                    _lp(_n(n), 60) * .35 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.5 * t))) * 0.8
    n = int(SR * 1.6)
    t = _t(n)
    S["amb_creak"] = _sweep(80, 130, n) * np.sin(np.pi * t / 1.6) ** 2 * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * t)) * .4
    S["fire"] = _lp(_n(int(SR * 1.0)), 18) * _env(int(SR * 1.0), .6) * 1.5
    return S


class Audio:
    def __init__(self, volume=0.8):
        self.ok = False
        self.master = volume
        self.snd = {}
        self.listener = (0.0, 0.0, 0.0)
        self.occlusion = None
        self.amb_ch = None
        try:
            pygame.mixer.pre_init(SR, -16, 2, 512)
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 2, 512)
            pygame.mixer.set_num_channels(40)
            raw = _build()
            for k, v in raw.items():
                v = np.nan_to_num(v)
                m = max(1e-6, float(np.max(np.abs(v))))
                arr = (np.clip(v / m, -1, 1) * 30000).astype(np.int16)
                st = np.column_stack((arr, arr))
                self.snd[k] = pygame.mixer.Sound(buffer=st.tobytes())
            self.ok = True
        except Exception as exc:  # no audio device: the game still runs silently
            print("Audio disabled:", exc)

    def set_volume(self, v):
        self.master = v
        if self.amb_ch:
            self.amb_ch.set_volume(0.25 * v)

    def set_listener(self, x, y, ang):
        self.listener = (x, y, ang)

    def foot(self, surf, vol=1.0, pos=None, pan=0.0, maxd=18.0):
        surf = SURF_MAP.get(surf, "concrete")
        return self.play(f"foot_{surf}_{np.random.randint(0, 3)}", vol, pos=pos, pan=pan, maxd=maxd)

    def play(self, name, vol=1.0, pos=None, maxd=28.0, pan=0.0):
        if not self.ok or name not in self.snd:
            return None
        l = vol * self.master * (1.0 - max(0.0, pan))
        r = vol * self.master * (1.0 + min(0.0, pan))
        if pos is not None:
            lx, ly, la = self.listener
            dx, dy = pos[0] - lx, pos[1] - ly
            d = math.hypot(dx, dy)
            if d > maxd:
                return None
            att = (1.0 - d / maxd) ** 1.6
            if self.occlusion:
                att *= self.occlusion(pos[0], pos[1], lx, ly)
            if d > 0.05:
                pan = (dx * -math.sin(la) + dy * math.cos(la)) / d
            else:
                pan = 0.0
            ang = (pan + 1.0) * math.pi / 4
            l = vol * self.master * att * math.cos(ang) * 1.4
            r = vol * self.master * att * math.sin(ang) * 1.4
        if l < 0.01 and r < 0.01:
            return None
        ch = self.snd[name].play()
        if ch:
            ch.set_volume(min(1, l), min(1, r))
        return ch

    def start_ambient(self):
        if self.ok and (self.amb_ch is None or not self.amb_ch.get_busy()):
            self.amb_ch = self.snd["ambient"].play(loops=-1)
            if self.amb_ch:
                self.amb_ch.set_volume(0.25 * self.master)

    def stop_ambient(self):
        if self.ok and self.amb_ch:
            self.amb_ch.stop()
            self.amb_ch = None

    def stop_all(self):
        if self.ok:
            pygame.mixer.stop()
            self.amb_ch = None
