"""Frame cost profiler using the in-game PerfMonitor. Usage: python tests/profile_frame.py [mission|campaign_id] [frames]"""
import os, sys, random
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ["SDL_AUDIODRIVER"] = "dummy"
from app import RanbhoomiApp
from sim.player import Controls
from tests.bot import bot_controls
target = sys.argv[1] if len(sys.argv) > 1 else "1"
frames = int(sys.argv[2]) if len(sys.argv) > 2 else 400
app = RanbhoomiApp(); b = app.base
app.perf.window = 10000
if target.isdigit():
    app.start_mission(int(target))
else:
    from sim.campaign import load_campaign
    c = load_campaign(); app.hist_mission = c.by_id[target]; app.start_mission(c.spec(target))
random.seed(1)
app.build_controls = lambda ev, dt: bot_controls(app.world, Controls(), app.t)
for i in range(frames):
    b.taskMgr.step()
    if app.state != "play": app.start_mission(app.mission)
print("target", target)
for ln in app.perf.report_lines(): print(ln)
