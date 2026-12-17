"""Render a screenshot of each historical mission (headless OK with xvfb)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from panda3d.core import loadPrcFileData
loadPrcFileData("", "win-size 640 360\naudio-library-name null\nnotify-level-display error")
from direct.showbase.ShowBase import ShowBase
from sim.campaign import load_campaign
from sim.world import World
from sim.settings import Settings
from sim.player import Controls
from render.scene import SceneRenderer
from tests.test_sim import Null
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
base = ShowBase(); cfg = Settings(); camp = load_campaign()
r = SceneRenderer(base, cfg); r.set_aspect(16/9)
for m in camp.missions:
    w = World(camp.spec(m["id"]), cfg, Null(), "NORMAL")
    t = 0
    for i in range(50):
        c = Controls(); c.fwd = 1 if i < 25 else 0
        w.update(1/60, c); t += 1/60; r.update(w, 1/60, t)
        base.graphicsEngine.renderFrame()
    base.graphicsEngine.renderFrame()
    base.screenshot(os.path.join(out, m["id"] + ".png"), defaultFilename=False)
print("ok")
