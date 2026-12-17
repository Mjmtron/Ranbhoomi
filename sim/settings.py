"""Global constants, difficulty tables, settings and campaign progress persistence."""
import json
import math
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVE_DIR = os.path.join(BASE_DIR, "saves")

RW, RH = 320, 180          # internal render resolution (scaled up to the window)
TARGET_FPS = 60
VERSION = "RANBHOOMI Phase 1"
ZS = 1.85                   # world height (m) per simulation height unit (1 tile = 1 m)
WALL_M = 2.7                # rendered height of full walls in metres

DIFF_ORDER = ["NORMAL", "HARD", "REALISM"]
DIFFICULTY = {
    "NORMAL": dict(react=1.0, acc=0.50, dmg=1.0, hear=1.0, cover=False, coord=False,
                   ammo=1.0, hud=True, regen_cap=100, regen_delay=7.0, medkits=1.0,
                   desc="Moderate enemy awareness and damage."),
    "HARD": dict(react=1.5, acc=0.65, dmg=1.3, hear=1.2, cover=True, coord=True,
                 ammo=0.8, hud=True, regen_cap=60, regen_delay=9.0, medkits=0.8,
                 desc="Enemies react faster, coordinate and use cover."),
    "REALISM": dict(react=1.9, acc=0.85, dmg=1.7, hear=1.35, cover=True, coord=True,
                    ammo=0.5, hud=False, regen_cap=0, regen_delay=99.0, medkits=0.4,
                    desc="Limited ammo, deadly enemies, minimal HUD, no health recovery."),
}

DEFAULTS = dict(sens=1.0, volume=0.8, difficulty="NORMAL", fullscreen=False,
                win_w=1280, win_h=720, fov=75, invert_y=False, head_bob=True, stealth=False,
                quality="medium", show_fps=False)
QUALITY = {
    "low": dict(far=45, msaa=0, aniso=1, shadows=False, label="LOW"),
    "medium": dict(far=80, msaa=2, aniso=4, shadows=True, label="MEDIUM"),
    "high": dict(far=140, msaa=4, aniso=8, shadows=True, label="HIGH"),
}


def focal(plane):
    """Pixels per world unit at distance 1 for a given camera plane length."""
    return RW * 0.5 / plane


def plane_from_fov(fov_deg):
    return math.tan(math.radians(fov_deg) * 0.5)


def _path(name):
    os.makedirs(SAVE_DIR, exist_ok=True)
    return os.path.join(SAVE_DIR, name)


def load_json(name, default):
    try:
        with open(_path(name), "r", encoding="utf-8") as fh:
            data = json.load(fh)
        out = dict(default)
        out.update(data)
        return out
    except (OSError, ValueError):
        return dict(default)


def save_json(name, data):
    try:
        with open(_path(name), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)
    except OSError:
        pass


class Settings:
    def __init__(self):
        self.d = load_json("settings.json", DEFAULTS)

    def __getattr__(self, k):
        d = self.__dict__.get("d")
        if d is not None and k in d:
            return d[k]
        raise AttributeError(k)

    def set(self, k, v):
        self.d[k] = v

    def save(self):
        save_json("settings.json", self.d)


class Progress:
    """Campaign progress: furthest mission reached and best ratings."""

    def __init__(self):
        self.d = load_json("progress.json", dict(next=1, best={}, hist={}))

    @property
    def next_mission(self):
        return int(self.d.get("next", 1))

    def reset(self):
        hist = self.d.get("hist", {})
        self.d = dict(next=1, best={}, hist=hist)      # restarting the Room Clear campaign keeps historical progress
        self.save()

    def record_hist(self, mission_id, rating):
        order = "DCBAS"
        hist = self.d.setdefault("hist", {})
        if mission_id not in hist or order.index(rating) > order.index(hist[mission_id]):
            hist[mission_id] = rating
        self.save()

    def record(self, mission, rating, success):
        order = "DCBAS"
        if success:
            best = self.d["best"].get(str(mission), "-")
            if best == "-" or order.index(rating) > order.index(best):
                self.d["best"][str(mission)] = rating
            self.d["next"] = max(self.next_mission, min(5, mission + 1))
        self.save()

    def save(self):
        save_json("progress.json", self.d)
