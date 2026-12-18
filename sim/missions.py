"""Campaign definitions: five missions with distinct layouts, enemy placement and objectives."""
import random
import zlib

from .level import BRICK, CONCRETE, DRYWALL, METAL, build_floor

# Room tuples: (width, kind, codes)
# codes: R guard-rifleman, r patrol-rifleman, G guard, H heavy, S sniper, C commander,
#        c civilian, h hostage, m medkit, a ammo, v armour vest, i intel, t terminal
MISSIONS = {
    1: dict(
        title="HOSTILE BUILDING", sub="Two-storey compound clearance",
        brief=["Intel confirms armed hostiles have seized a two-storey office block.",
               "Breach and clear every room, ground floor first, then move upstairs.",
               "Use doors to your advantage: listen first, choose your entry method.",
               "Recover the hostile intel from the office, then return to the entry point."],
        floors=[
            dict(name="GROUND FLOOR", dt=7, db=7, ch=3,
                 top=[(7, "office", "Ri"), (6, "storage", "Ra"), (8, "kitchen", "rm"), (6, "stairs_up", "")],
                 bottom=[(7, "bathroom", "r"), (10, "lobby", "RRa"), (7, "storage", "Ha"), (6, "office", "Rv")],
                 corridor="r", links_top=[]),
            dict(name="UPPER FLOOR", dt=7, db=7, ch=3,
                 top=[(7, "bedroom", "R"), (7, "bedroom", "Rm"), (8, "office", "GRa"), (6, "stairs_down", "")],
                 bottom=[(6, "bathroom", "m"), (10, "hall", "RRS"), (7, "bedroom", "H"), (7, "bedroom", "Rv")],
                 corridor="rr", links_top=[0]),
        ],
        objectives=[
            dict(kind="kill_all", text="Eliminate all hostiles", primary=True),
            dict(kind="intel", n=1, text="Recover hostile intel", primary=False),
            dict(kind="clear_rooms", frac=0.8, text="Clear 80% of rooms", primary=False),
            dict(kind="par_time", t=600, text="Finish within 10 minutes", primary=False),
        ],
        cfg=dict(reinforce=False, void="void_day"),
    ),
    2: dict(
        title="HOSTAGE RESCUE", sub="Locate and extract three hostages",
        brief=["Three hostages are held in separate rooms of a safehouse.",
               "Captors are alert and civilians are mixed in with them. Positive ID before you shoot.",
               "Hold [F] near a hostage to cut them free. Losing a hostage fails the mission.",
               "Grenades are dangerous to hostages. Flashbangs are your best friend."],
        floors=[
            dict(name="SAFEHOUSE", dt=7, db=7, ch=3, outer=BRICK,
                 top=[(7, "bedroom", "Rhm"), (7, "office", "Gc"), (8, "kitchen", "rrc"), (6, "bedroom", "Rh")],
                 bottom=[(7, "bathroom", "m"), (9, "hall", "GRRC"), (7, "storage", "Ra"), (7, "bedroom", "RRh")],
                 corridor="rG", links_top=[0, 1], links_bottom=[]),
        ],
        objectives=[
            dict(kind="rescue", text="Rescue all hostages", primary=True),
            dict(kind="no_hostage_loss", text="No hostage casualties", primary=True),
            dict(kind="no_civ_loss", text="No civilian casualties", primary=False),
            dict(kind="no_alarm", text="Stay undetected until first contact", primary=False),
        ],
        cfg=dict(reinforce=False, void="void_day", light_scale=0.9),
    ),
    3: dict(
        title="NIGHT RAID", sub="Enemy compound, limited visibility",
        brief=["Moonless night. The compound is lit only by a few lamps.",
               "Hostiles can spot your flashlight from far away. Use it sparingly.",
               "Snipers watch the yard. Move between cover and clear the buildings.",
               "Recover the field laptop from the command office."],
        floors=[
            dict(name="COMPOUND", style="compound", dt=7, db=7, ch=7, outer=CONCRETE, inner=CONCRETE,
                 top=[(8, "warehouse", "HRr"), (7, "barracks", "RR"), (7, "office", "Gi")],
                 bottom=[(7, "storage", "Ra"), (9, "barracks", "RRr"), (6, "office", "Rv")],
                 corridor="rrS", light_scale=0.7),
        ],
        objectives=[
            dict(kind="kill_all", text="Eliminate all hostiles", primary=True),
            dict(kind="intel", n=1, text="Recover field laptop", primary=False),
            dict(kind="no_alarm", text="Do not raise the alarm", primary=False),
            dict(kind="clear_rooms", frac=0.8, text="Clear 80% of buildings", primary=False),
        ],
        cfg=dict(reinforce=True, void="void_night"),
    ),
    4: dict(
        title="UNDERGROUND FACILITY", sub="Two-level subterranean complex",
        brief=["Intel points to a hidden facility holding stolen data servers.",
               "Power is unstable and lights flicker. Expect tight corridors and storage rooms.",
               "Descend to level B2, reach the server room, and hold [F] at the terminal to download the data.",
               "Eliminate resistance on the way."],
        floors=[
            dict(name="LEVEL B1", style="underground", dt=7, db=7, ch=3, outer=CONCRETE, inner=METAL, light_scale=0.7,
                 top=[(8, "barracks", "RRr"), (6, "storage", "Ra"), (7, "storage", "H"), (6, "stairs_down", "")],
                 bottom=[(7, "storage", "Rm"), (9, "warehouse", "RRG"), (7, "barracks", "Rv"), (6, "storage", "a")],
                 corridor="rr", links_top=[0]),
            dict(name="LEVEL B2", style="underground", dt=7, db=7, ch=3, outer=CONCRETE, inner=METAL, light_scale=0.65,
                 top=[(6, "stairs_up", ""), (8, "storage", "Ra"), (9, "server", "GRt"), (7, "barracks", "RR")],
                 bottom=[(7, "storage", "H"), (10, "hall", "RRGS"), (7, "barracks", "Rm"), (6, "storage", "R")],
                 corridor="rrH", links_top=[]),
        ],
        objectives=[
            dict(kind="hack", text="Download server data", primary=True),
            dict(kind="kill_all", text="Eliminate all hostiles", primary=False),
            dict(kind="clear_rooms", frac=0.7, text="Clear 70% of rooms", primary=False),
            dict(kind="par_time", t=720, text="Finish within 12 minutes", primary=False),
        ],
        cfg=dict(reinforce=False, void="void_night", underground=True),
    ),
    5: dict(
        title="COMMANDER HUNT", sub="Locate and eliminate the enemy commander",
        brief=["The enemy commander is hiding in a fortified mansion.",
               "He will call reinforcements the moment he spots you. Strike hard and fast.",
               "Search the upper floor. His bodyguards will not make it easy.",
               "Extract after the target is down."],
        floors=[
            dict(name="MANSION - GROUND", dt=7, db=7, ch=3, outer=BRICK,
                 top=[(8, "lobby", "RRa"), (7, "kitchen", "rG"), (9, "hall", "GRRm"), (6, "stairs_up", "")],
                 bottom=[(7, "storage", "Ha"), (9, "office", "RGi"), (8, "bedroom", "Rv"), (7, "kitchen", "r")],
                 corridor="rrG", links_top=[0, 1], links_bottom=[0]),
            dict(name="MANSION - UPPER", dt=7, db=7, ch=3, outer=BRICK,
                 top=[(7, "bedroom", "GR"), (7, "office", "Hm"), (11, "hall", "CGGH"), (6, "stairs_down", "")],
                 bottom=[(7, "bedroom", "RR"), (8, "office", "GRS"), (9, "lobby", "RRa"), (7, "bedroom", "Rm")],
                 corridor="rrG", links_top=[1]),
        ],
        objectives=[
            dict(kind="kill_commander", text="Eliminate the enemy commander", primary=True),
            dict(kind="intel", n=1, text="Recover the commander's intel", primary=False),
            dict(kind="no_alarm", text="Eliminate him before reinforcements arrive", primary=False),
            dict(kind="clear_rooms", frac=0.6, text="Clear 60% of rooms", primary=False),
        ],
        cfg=dict(reinforce=True, void="void_day", light_scale=0.85),
    ),
}


class Level:
    def __init__(self, mid):
        """`mid` is a built-in mission number or a full mission spec dict (used by the historical campaign)."""
        if isinstance(mid, dict):
            m = mid
            self.id = m.get("id", "custom")
            self.seed = zlib.crc32(str(self.id).encode("utf-8"))
            self.world_seed = self.seed
        else:
            m = MISSIONS[mid]
            self.id = mid
            self.seed = mid * 101 + 7
            self.world_seed = mid
        self.title, self.sub, self.brief = m["title"], m.get("sub", ""), m.get("brief", [])
        self.cfg = m["cfg"]
        rng = random.Random(self.seed)
        self.floors = []
        for i, spec in enumerate(m["floors"]):
            spec = dict(spec)
            spec.setdefault("void", self.cfg.get("void", "void_night"))
            spec.setdefault("light_scale", self.cfg.get("light_scale", 1.0))
            fl = build_floor(spec, rng)
            fl.theme = self.cfg.get("theme", "modern")
            self.floors.append(fl)
        self.objectives = []
        for o in m["objectives"]:
            d = dict(o)
            d.update(done=False, failed=False, progress="")
            self.objectives.append(d)


def build(mid):
    return Level(mid)


# Replace the original generated layouts by the hand-designed blueprint maps (objectives/config are unchanged).
from .maps import BUILTIN as _BUILTIN   # noqa: E402

for _k, _v in _BUILTIN.items():
    MISSIONS[_k]["floors"] = _v["floors"]
    MISSIONS[_k]["sub"] = _v["sub"]
