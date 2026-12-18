"""Map tests: every built-in/historical floor builds, is fully reachable, and the maps are genuinely different."""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame                                                    # noqa: E402
from sim.campaign import load_campaign                           # noqa: E402
from sim.level import (FLOOR, MapError, OUTDOOR_KINDS, build_floor, plan_from_rects,   # noqa: E402
                       reachable_cells)
from sim.maps import BUILTIN                                     # noqa: E402
from sim.missions import Level                                   # noqa: E402
from sim.settings import Settings                                # noqa: E402
from sim.world import World                                      # noqa: E402
from tests.test_sim import Null                                  # noqa: E402


def all_levels():
    out = [("mission%d" % m, Level(m)) for m in range(1, 6)]
    camp = load_campaign()
    out += [(m["id"], Level(camp.spec(m["id"]))) for m in camp.missions]
    return out


def signature(level):
    """Shape/material fingerprint of a mission: floor sizes, room kinds, wall and floor materials."""
    sig = []
    for f in level.floors:
        kinds = sorted({r.kind for r in f.rooms})
        mats = sorted({f.tiles[y][x] for y in range(f.h) for x in range(f.w)})
        floors = sorted({f.floor_tex[y][x] for y in range(f.h) for x in range(f.w)})
        sig.append((f.w, f.h, len(f.rooms), tuple(kinds), tuple(mats), tuple(floors)))
    return tuple(sig)


class MapTests(unittest.TestCase):
    def test_every_floor_is_fully_reachable(self):
        for name, lv in all_levels():
            for f in lv.floors:
                with self.subTest(mission=name, floor=f.name):
                    start = (int(f.spawn[0]), int(f.spawn[1]))
                    ok = reachable_cells(f, start)
                    for sp in f.spawns:
                        self.assertIn((int(sp["x"]), int(sp["y"])), ok)

    def test_no_two_missions_share_a_layout(self):
        sigs = {}
        for name, lv in all_levels():
            sigs.setdefault(signature(lv), []).append(name)
        self.assertTrue(all(len(v) == 1 for v in sigs.values()), [v for v in sigs.values() if len(v) > 1])

    def test_missions_differ_in_size_and_materials(self):
        lvls = dict(all_levels())
        sizes = {(f.w, f.h) for lv in lvls.values() for f in lv.floors}
        self.assertGreaterEqual(len(sizes), 8)
        wall_sets = {tuple(sorted({f.tiles[y][x] for y in range(f.h) for x in range(f.w)}))
                     for lv in lvls.values() for f in lv.floors}
        self.assertGreaterEqual(len(wall_sets), 8)

    def test_maps_mix_indoor_and_outdoor_space(self):
        outdoor = 0
        for name, lv in all_levels():
            if any(r.kind in OUTDOOR_KINDS for f in lv.floors for r in f.rooms):
                outdoor += 1
        self.assertGreaterEqual(outdoor, 6)

    def test_builder_rejects_broken_blueprints(self):
        good = dict(name="T", rects={"A": [0, 0, 5, 5], "B": [7, 0, 12, 5]},
                    rooms={"A": {"kind": "office", "codes": ""}, "B": {"kind": "office", "codes": "R"}},
                    links=["A-B"], start=[1, 1, 0])
        build_floor(dict(good), random.Random(1))                     # sanity: the good one builds

        def broken(**changes):
            d = dict(good)
            d.update(changes)
            with self.assertRaises(MapError):
                build_floor(d, random.Random(1))
        broken(links=[])                                              # room B unreachable
        broken(links=["A-C"])                                         # unknown room
        broken(rects={"A": [0, 0, 5, 5], "B": [6, 0, 12, 5]})         # rooms touch (no wall between)
        broken(rects={"A": [0, 0, 5, 5], "B": [8, 0, 13, 5]})         # gap of 2 tiles: no door position
        broken(rooms={"A": {"kind": "castle", "codes": ""}, "B": {"kind": "office", "codes": ""}})
        broken(start=[40, 40, 0])
        with self.assertRaises(MapError):
            plan_from_rects({"A": [0, 0, 5, 5], "B": [3, 3, 8, 8]})   # overlapping rooms

    def test_start_area_is_clear_of_furniture(self):
        for name, lv in all_levels():
            for f in lv.floors:
                sx, sy = int(f.spawn[0]), int(f.spawn[1])
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        self.assertEqual(f.tiles[sy + dy][sx + dx], FLOOR, (name, f.name))

    def test_hud_map_draws_every_floor(self):
        pygame.init()
        pygame.display.set_mode((1, 1))
        from ui.hud import Hud
        hud = Hud(960, 540)
        surf = pygame.Surface((960, 540), pygame.SRCALPHA)
        camp = load_campaign()
        specs = list(range(1, 6)) + [camp.spec(m["id"]) for m in camp.missions]
        for spec in specs:
            w = World(spec, Settings(), Null(), "NORMAL")
            for fi, f in enumerate(w.floors):
                w.fi, w.f = fi, f
                hud.draw_map(surf, w)


if __name__ == "__main__":
    unittest.main()
