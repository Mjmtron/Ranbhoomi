"""Drives the real application through menu -> briefing -> mission and captures screenshots."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ["SDL_AUDIODRIVER"] = "dummy"
from app import RanbhoomiApp

OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/smoke"
os.makedirs(OUT, exist_ok=True)
app = RanbhoomiApp()
b = app.base

def step(n=3):
    for _ in range(n):
        b.taskMgr.step()

def press(name, hold=1):
    app._key_down(name); step(hold); app._key_up(name); step(1)

def shot(name):
    step(2); b.screenshot(os.path.join(OUT, name + ".png"), defaultFilename=False)

step(5); shot("1_menu")
press("enter")                       # NEW CAMPAIGN
step(3); shot("2_briefing")
press("enter")                       # DEPLOY
assert app.state == "play", app.state
step(10)
for k in ("w",):
    app.forced.add(k)
step(60)
app.forced.discard("w")
shot("3_play")
app._mouse_down(1); step(5); shot("4_fire"); app._mouse_up(1)
press("escape"); assert app.state == "pause"; shot("5_pause")
press("escape"); assert app.state == "play"
press("tab")
step(5); print("frames ok; state", app.state, "hp", app.world.player.health, "shots", app.world.stats["shots"])
