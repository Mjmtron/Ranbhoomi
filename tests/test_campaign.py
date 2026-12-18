"""Historical campaign framework tests: data rules, progression, playable missions."""
import copy
import json
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

from sim.campaign import Campaign, CampaignError, load_campaign, validate   # noqa: E402
from sim.player import Controls                                              # noqa: E402
from sim.settings import Settings                                            # noqa: E402
from sim.world import World                                                  # noqa: E402
from tests.bot import bot_controls                                           # noqa: E402
from tests.test_sim import Null                                              # noqa: E402

with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "data", "campaigns", "historical.json"), encoding="utf-8") as fh:
    DATA = json.load(fh)


class DataRules(unittest.TestCase):
    def test_shipped_campaign_is_valid(self):
        self.assertEqual(validate(DATA), [])

    def test_every_mission_has_sources_and_labels(self):
        for m in DATA["missions"]:
            self.assertGreaterEqual(len(m["sources"]), 3, m["id"])
            statuses = {it["status"] for it in m["history"]}
            self.assertIn("verified", statuses, m["id"])
            self.assertEqual(m["protagonist"]["status"], "fictionalised")

    def _broken(self, fn):
        d = copy.deepcopy(DATA)
        fn(d["missions"][0])
        return validate(d)

    def test_verified_claims_need_sources(self):
        self.assertTrue(any("source" in e for e in self._broken(lambda m: m.update(sources=[]))))

    def test_disputed_needs_note(self):
        def f(m):
            m["history"][0]["status"] = "disputed"
            m["history"][0].pop("note", None)
        self.assertTrue(any("note" in e for e in self._broken(f)))

    def test_scenario_must_be_fictionalised(self):
        self.assertTrue(any("fictionalised" in e for e in
                            self._broken(lambda m: m["scenario"][0].update(status="verified"))))

    def test_protagonist_must_be_fictional(self):
        self.assertTrue(any("protagonist" in e for e in
                            self._broken(lambda m: m["protagonist"].update(status="verified"))))

    def test_bad_status_weapon_and_room_are_rejected(self):
        self.assertTrue(self._broken(lambda m: m["history"][0].update(status="probably")))
        self.assertTrue(self._broken(lambda m: m["cfg"].update(loadout=["LASER"])))
        def bad_kind(m):
            fl = m["level"]["floors"][0]
            fl["rooms"][next(iter(fl["rooms"]))]["kind"] = "castle"
        self.assertTrue(self._broken(bad_kind))

    def test_invalid_campaign_raises(self):
        d = copy.deepcopy(DATA)
        d["missions"][0]["sources"] = []
        with self.assertRaises(CampaignError):
            Campaign(d)


class Progression(unittest.TestCase):
    def setUp(self):
        self.c = load_campaign()

    def test_unlock_chain(self):
        hist = {}
        ms = {m["id"]: m for m in self.c.missions}
        self.assertTrue(self.c.unlocked(ms["haifa_1918"], hist))
        self.assertFalse(self.c.unlocked(ms["kohima_1944"], hist))
        hist["haifa_1918"] = "B"
        self.assertTrue(self.c.unlocked(ms["kohima_1944"], hist))
        self.assertIsNone(self.c.next_mission(ms["cactus_1988"], {"haifa_1918": "A", "kohima_1944": "A",
                                                                  "longewala_1971": "A", "cactus_1988": "A"}))
        self.assertEqual(self.c.next_mission(ms["haifa_1918"], hist)["id"], "kohima_1944")

    def test_optional_humanitarian_mission_is_open_from_start(self):
        m = self.c.by_id["raahat_2015"]
        self.assertTrue(m["optional"] and m["non_combat"])
        self.assertTrue(self.c.unlocked(m, {}))

    def test_progress_records_best_rating(self):
        from sim import settings
        old = settings.SAVE_DIR
        settings.SAVE_DIR = tempfile.mkdtemp()
        try:
            p = settings.Progress()
            p.record_hist("haifa_1918", "C")
            p.record_hist("haifa_1918", "A")
            p.record_hist("haifa_1918", "D")
            self.assertEqual(p.d["hist"]["haifa_1918"], "A")
            p.reset()                                   # restarting the tactical campaign keeps history
            self.assertEqual(p.d["hist"]["haifa_1918"], "A")
        finally:
            settings.SAVE_DIR = old


class Playable(unittest.TestCase):
    def test_every_historical_mission_runs_with_period_loadout(self):
        c = load_campaign()
        for m in c.missions:
            with self.subTest(mission=m["id"]):
                random.seed(3)
                w = World(c.spec(m["id"]), Settings(), Null(), "NORMAL")
                allowed = set(m["cfg"]["loadout"])
                self.assertTrue({x.id for x in w.player.ws_list} <= allowed)
                for k, v in m["cfg"]["equip"].items():
                    self.assertEqual(w.player.equip[k], v)
                for i in range(60 * 8):
                    w.update(1 / 60, bot_controls(w, Controls(), i / 60))
                    if w.state != "play":
                        break
                self.assertIn(w.state, ("play", "success", "fail"))

    def test_non_combat_mission_has_no_enemies_and_custom_labels(self):
        c = load_campaign()
        w = World(c.spec("raahat_2015"), Settings(), Null(), "NORMAL")
        self.assertEqual(w.total_enemies, 0)
        self.assertGreater(w.total_hostages, 0)
        self.assertEqual(w.hlabel, "evacuee")

    def test_scripted_radio_fires_on_time(self):
        c = load_campaign()
        w = World(c.spec("haifa_1918"), Settings(), Null(), "NORMAL")
        for _ in range(60 * 3):
            w.update(1 / 60, Controls())
        self.assertTrue(any("Dismount" in m["text"] for m in w.msgs))

    def test_builtin_missions_unchanged(self):
        w = World(1, Settings(), Null(), "NORMAL")
        self.assertEqual(len(w.player.ws_list), 6)
        self.assertEqual(w.hlabel, "hostage")


if __name__ == "__main__":
    unittest.main()
