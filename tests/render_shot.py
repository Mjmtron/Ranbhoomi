"""Render screenshots of a mission with the 3D renderer (works headless with Xvfb/Mesa)."""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from panda3d.core import loadPrcFileData
loadPrcFileData("", "win-size 1280 720\naudio-library-name null\nnotify-level-display error\nframebuffer-multisample 0\n")
from direct.showbase.ShowBase import ShowBase
from sim.world import World
from sim.settings import Settings
from sim.player import Controls
from render.scene import SceneRenderer

class Null:
    def __getattr__(s, k): return lambda *a, **kw: None

def main():
    mission = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    out = sys.argv[2] if len(sys.argv) > 2 else "/home/claude/shot.png"
    base = ShowBase()
    cfg = Settings()
    w = World(mission, cfg, Null(), "NORMAL")
    r = SceneRenderer(base, cfg)
    r.set_aspect(16 / 9)
    t = 0.0
    for i in range(30):
        c = Controls(); c.fwd = 1 if i < 12 else 0
        w.update(1 / 60, c); t += 1 / 60
        r.update(w, 1 / 60, t)
        base.graphicsEngine.renderFrame()
    base.graphicsEngine.renderFrame()
    base.screenshot(out, defaultFilename=False)
    print("saved", out, "player", round(w.player.x, 1), round(w.player.y, 1))

main()
