"""Headless simulation tests (no window needed): every mission plus stealth mode with the autoplay bot."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from sim.player import Controls          # noqa: E402
from sim.settings import DIFF_ORDER, Settings, ZS   # noqa: E402
from sim.world import World              # noqa: E402
from tests.bot import bot_controls       # noqa: E402

SECS = float(os.environ.get("RANBHOOMI_TEST_SECONDS", "8"))


class Null:
    """Silent audio stand-in."""
    occlusion = None

    def __getattr__(self, k):
        return lambda *a, **kw: None


class SimTests(unittest.TestCase):
    def run_mission(self, m, diff, stealth=False):
        random.seed(m * 7 + (1 if stealth else 0))
        w = World(m, Settings(), Null(), diff, stealth=stealth)
        for i in range(int(SECS * 60)):
            w.update(1 / 60, bot_controls(w, Controls(), i / 60))
            if w.state != "play":
                break
        return w

    def test_all_missions_run(self):
        for m in range(1, 6):
            with self.subTest(mission=m):
                w = self.run_mission(m, DIFF_ORDER[m % 3])
                self.assertIn(w.state, ("play", "success", "fail"))
                self.assertGreater(w.total_enemies, 0)

    def test_stealth_missions_run(self):
        for m in (1, 4, 5):
            with self.subTest(mission=m):
                w = self.run_mission(m, "NORMAL", stealth=True)
                self.assertIn(w.state, ("play", "success", "fail"))

    def test_player_pitch_is_clamped(self):
        w = World(1, Settings(), Null(), "NORMAL")
        c = Controls()
        c.my = -100000
        w.update(1 / 60, c)
        from sim.player import PITCH_MAX
        self.assertLessEqual(w.player.pitch, PITCH_MAX + 1e-9)

    def test_eye_height_matches_scale(self):
        w = World(1, Settings(), Null(), "NORMAL")
        w.update(1 / 60, Controls())
        self.assertAlmostEqual(w.player.eye * ZS, 1.5, delta=0.1)

    def test_hitscan_hits_enemy_in_front(self):
        w = World(1, Settings(), Null(), "NORMAL")
        e = w.f.enemies[0]
        import math
        p = w.player
        p.x = p.ex = e.x - 2.0
        p.y = p.ey = e.y
        e.angle = math.pi
        hp0 = e.hp + e.armor
        w.hitscan(p.ex, p.ey, 0.5, 0.0, 0.0, 30, 1, 30, "player", None)
        self.assertLess(e.hp + e.armor, hp0)


if __name__ == "__main__":
    unittest.main()
