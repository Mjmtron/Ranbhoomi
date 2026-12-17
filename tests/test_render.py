"""3D renderer tests. Need an OpenGL context (use xvfb-run on a headless Linux box); skipped otherwise."""
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")


def _have_display():
    return sys.platform.startswith("win") or sys.platform == "darwin" or bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(_have_display(), "no display / OpenGL context available")
class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from panda3d.core import loadPrcFileData
        loadPrcFileData("", "win-size 640 360\naudio-library-name null\nnotify-level-display error")
        from direct.showbase.ShowBase import ShowBase
        from sim.settings import Settings
        from render.scene import SceneRenderer
        cls.base = ShowBase()
        cls.cfg = Settings()
        cls.r = SceneRenderer(cls.base, cls.cfg)

    @classmethod
    def tearDownClass(cls):
        cls.base.destroy()

    def test_every_mission_renders_while_played(self):
        from sim.player import Controls
        from sim.world import World
        from tests.bot import bot_controls
        from tests.test_sim import Null
        for m in range(1, 6):
            with self.subTest(mission=m):
                random.seed(m)
                w = World(m, self.cfg, Null(), "NORMAL")
                for i in range(240):
                    w.update(1 / 60, bot_controls(w, Controls(), i / 60))
                    self.r.update(w, 1 / 60, i / 60)
                    if i % 4 == 0:
                        self.base.graphicsEngine.renderFrame()
                    if w.state != "play":
                        break

    def test_screenshot_not_blank(self):
        from sim.world import World
        from tests.test_sim import Null
        w = World(1, self.cfg, Null(), "NORMAL")
        self.r.update(w, 1 / 60, 0.0)
        for _ in range(3):
            self.base.graphicsEngine.renderFrame()
        from panda3d.core import PNMImage
        img = PNMImage()
        self.assertTrue(self.base.win.getScreenshot(img))
        vals = {(int(img.getRed(x, y) * 255) // 16) for x in range(0, img.getXSize(), 20)
                for y in range(0, img.getYSize(), 20)}
        self.assertGreater(len(vals), 3)

    def test_model_override_missing_file_falls_back(self):
        self.assertIsNone(self.r.overrides.weapon("M4"))

    def test_model_override_loads_a_real_gltf_file(self):
        """Write a minimal glTF triangle, point the manifest at it and check it loads as geometry."""
        import base64
        import json
        import struct
        import tempfile
        from render.model_loader import ModelOverrides
        buf = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
        gltf = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"mesh": 0}],
                "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
                "buffers": [{"uri": "data:application/octet-stream;base64," + base64.b64encode(buf).decode(),
                             "byteLength": len(buf)}],
                "bufferViews": [{"buffer": 0, "byteLength": len(buf)}],
                "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                               "min": [0, 0, 0], "max": [1, 1, 0]}]}
        d = tempfile.mkdtemp()
        with open(os.path.join(d, "tri.gltf"), "w") as fh:
            json.dump(gltf, fh)
        with open(os.path.join(d, "manifest.json"), "w") as fh:
            json.dump({"weapons": {"M4": {"file": "tri.gltf", "scale": 2.0}}}, fh)
        node = ModelOverrides(self.base, d).weapon("M4")
        self.assertIsNotNone(node)
        self.assertGreater(node.findAllMatches("**/+GeomNode").getNumPaths(), 0)


if __name__ == "__main__":
    unittest.main()
