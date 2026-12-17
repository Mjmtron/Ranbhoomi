"""Drives the real app through the historical campaign screens and starts a mission."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
os.environ["SDL_AUDIODRIVER"] = "dummy"
from app import RanbhoomiApp
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/histsmoke"
os.makedirs(OUT, exist_ok=True)
app = RanbhoomiApp(); b = app.base
def step(n=3):
    for _ in range(n): b.taskMgr.step()
def press(name):
    app._key_down(name); step(1); app._key_up(name); step(2)
def shot(name):
    step(2); b.screenshot(os.path.join(OUT, name + ".png"), defaultFilename=False)
step(5)
press("enter"); assert app.state == "eras", app.state; shot("1_eras")
press("enter"); assert app.state == "era_missions", app.state; shot("2_missions")
press("enter"); assert app.state == "hist_briefing", app.state; shot("3_brief_history")
press("arrow_down"); press("arrow_right"); shot("4_brief_mission")
press("arrow_down"); press("enter"); assert app.state == "hist_sources"; shot("5_sources")
press("escape"); assert app.state == "hist_briefing"
press("arrow_up"); press("arrow_up"); press("enter")            # DEPLOY
assert app.state == "play" and app.hist_mode, app.state
step(40); shot("6_titlecard")
w = app.world
assert w.level.id == "haifa_1918"
assert [x.id for x in w.player.ws_list] == ["SHOTGUN", "PISTOL", "SNIPER"], [x.id for x in w.player.ws_list]
step(200); shot("7_play")
print("historical flow ok; radio msgs:", [m["text"][:30] for m in w.msgs])
