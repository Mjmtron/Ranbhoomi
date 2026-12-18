"""Render overhead views of every floor of the built-in and historical missions into an output folder."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy"); os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
from panda3d.core import loadPrcFileData, OrthographicLens, Vec4
loadPrcFileData("", "win-size 1280 720\naudio-library-name null\nnotify-level-display error")
from direct.showbase.ShowBase import ShowBase
from sim.settings import Settings
from sim.world import World
from sim.campaign import load_campaign
from sim.player import Controls
from render.scene import SceneRenderer
from tests.test_sim import Null

out = sys.argv[1]; os.makedirs(out, exist_ok=True)
which = sys.argv[2] if len(sys.argv) > 2 else "all"
base = ShowBase(); cfg = Settings(); r = SceneRenderer(base, cfg)
r.vm_dr.setActive(False)
targets = []
if which in ("all", "builtin"):
    targets += [("mission%d" % m, m) for m in range(1, 6)]
if which in ("all", "hist"):
    camp = load_campaign(); targets += [(m["id"], camp.spec(m["id"])) for m in camp.missions]
for name, spec in targets:
    w = World(spec, cfg, Null(), "NORMAL")
    for fi, f in enumerate(w.floors):
        w.fi = fi; w.f = f
        w.player.x = w.player.ex = f.spawn[0]; w.player.y = w.player.ey = f.spawn[1]
        r.cur_floor = None
        r.update(w, 0.016, 0.0)
        for n in r.cur_geo.root.findAllMatches("**/ceiling*"):
            n.hide()
        r.vm_dr.setActive(False)
        r.fog_v = Vec4(0, 0, 0, 0)
        r.light_v = Vec4(0, 0, 1.6, 0)
        for rt in r.roots:
            rt.setShaderInput("u_fog", r.fog_v); rt.setShaderInput("u_light", r.light_v)
        lens = OrthographicLens()
        aspect = 16 / 9
        fw = max(f.w, f.h * aspect) + 2
        lens.setFilmSize(fw, fw / aspect)
        lens.setNearFar(1, 200)
        base.cam.node().setLens(lens)
        base.camera.setPos(f.w / 2, -f.h / 2, 100)
        base.camera.setHpr(0, -90, 0)
        base.setBackgroundColor(0.05, 0.05, 0.06, 1)
        for _ in range(3):
            base.graphicsEngine.renderFrame()
        base.screenshot(os.path.join(out, "%s_f%d.png" % (name, fi + 1)), defaultFilename=False)
        # restore perspective for the next update
        base.cam.node().setLens(base.camLens)
print("ok")
