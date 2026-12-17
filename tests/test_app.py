"""Application-level tests (need an OpenGL context): input handling and draw order."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def _have_display():
    return sys.platform.startswith("win") or sys.platform == "darwin" or bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(_have_display(), "no display / OpenGL context available")
class AppTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from app import RanbhoomiApp
        cls.app = RanbhoomiApp()

    @classmethod
    def tearDownClass(cls):
        cls.app.base.destroy()

    def test_many_simultaneous_inputs_all_register(self):
        """Run + strafe + aim + fire + lean at once must all be reported together (no dropped inputs)."""
        a = self.app
        a.forced = {"w", "d", "lshift", "mouse1", "mouse3", "e"}
        a.poll_input()
        c = a.build_controls([], 0.016)
        self.assertEqual(c.fwd, 1.0)
        self.assertEqual(c.strafe, 1.0)
        self.assertTrue(c.sprint and c.fire_held and c.ads)
        self.assertEqual(c.lean, 1)
        a.forced = set()

    def test_viewmodel_draws_below_hud_overlay(self):
        """The 2D HUD (render2d, sort 10) must draw after the gun viewmodel region."""
        a = self.app
        hud_sort = a.base.cam2d.node().getDisplayRegion(0).getSort()
        world_sort = a.base.cam.node().getDisplayRegion(0).getSort()
        self.assertLess(world_sort, a.renderer.vm_dr.getSort())
        self.assertLess(a.renderer.vm_dr.getSort(), hud_sort)

    def test_historical_flow(self):
        from sim.campaign import load_campaign
        a = self.app
        camp = load_campaign()
        a.start_mission(camp.spec("haifa_1918"))
        a.hist_mission = camp.by_id["haifa_1918"]
        self.assertTrue(a.hist_mode)
        self.assertEqual(a.state, "play")
        for _ in range(5):
            a.base.taskMgr.step()
        a.to_main_menu()
        self.assertEqual(a.state, "menu")


if __name__ == "__main__":
    unittest.main()
