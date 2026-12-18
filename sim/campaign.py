"""Historical campaign framework: data format, validation and progression.

A campaign is a JSON file (data/campaigns/*.json). Every piece of story text carries a verification status:
  verified      - supported by the mission's listed sources
  fictionalised - invented for gameplay (characters, dialogue, the playable scenario itself)
  disputed      - accounts or figures differ between sources; a `note` explains how
Validation enforces the project's historical-accuracy rules (see docs/HISTORICAL_CONTENT_POLICY.md).
"""
import json
import os
import random

from .level import MapError, ROOM_KINDS, build_floor
from .level import BRICK, CONCRETE, DRYWALL, METAL
from .weapons import EQUIP_ORDER, ORDER

STATUSES = ("verified", "fictionalised", "disputed")
STATUS_LABEL = {"verified": "VERIFIED", "fictionalised": "FICTIONALISED", "disputed": "DISPUTED / FIGURES VARY"}
OBJECTIVE_KINDS = {"kill_all", "intel", "clear_rooms", "par_time", "rescue", "no_hostage_loss", "no_civ_loss",
                   "no_alarm", "kill_commander", "hack"}
ENEMY_CODES = set("RrGHSCchmaviti")
WALLS = {"BRICK": BRICK, "CONCRETE": CONCRETE, "DRYWALL": DRYWALL, "METAL": METAL}
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "campaigns")
MAX_ITEM_CHARS = 360


class CampaignError(Exception):
    pass


def _items(m, key, errs, where, required=False):
    items = m.get(key, [])
    if required and not items:
        errs.append("%s: '%s' must not be empty" % (where, key))
    for i, it in enumerate(items):
        w = "%s %s[%d]" % (where, key, i)
        if not isinstance(it, dict) or not it.get("text", "").strip():
            errs.append("%s: needs non-empty text" % w)
            continue
        if len(it["text"]) > MAX_ITEM_CHARS:
            errs.append("%s: text longer than %d characters" % (w, MAX_ITEM_CHARS))
        if it.get("status") not in STATUSES:
            errs.append("%s: status must be one of %s" % (w, STATUSES))
        if it.get("status") == "disputed" and not it.get("note", "").strip():
            errs.append("%s: disputed items need a 'note' explaining the disagreement" % w)
    return items


def validate(data):
    """Return a list of problems (empty list = valid)."""
    errs = []
    eras = {e["id"] for e in data.get("eras", [])}
    ids = set()
    for m in data.get("missions", []):
        mid = m.get("id", "?")
        where = "mission '%s'" % mid
        if mid in ids:
            errs.append(where + ": duplicate id")
        ids.add(mid)
        for key in ("title", "era", "date", "location", "level"):
            if not m.get(key):
                errs.append("%s: missing '%s'" % (where, key))
        if m.get("era") not in eras:
            errs.append("%s: unknown era '%s'" % (where, m.get("era")))
        hist = _items(m, "history", errs, where, required=True)
        scen = _items(m, "scenario", errs, where, required=True)
        for it in scen:
            if it.get("status") != "fictionalised":
                errs.append("%s: scenario text must be marked fictionalised" % where)
        deb = m.get("debrief", {})
        for k in ("success", "fail"):
            _items(deb, k, errs, where + " debrief", required=True)
        prot = m.get("protagonist", {})
        if prot.get("status") != "fictionalised" or not prot.get("name"):
            errs.append("%s: protagonist must be a named fictional character" % where)
        needs_src = any(it.get("status") in ("verified", "disputed")
                        for key in ("history",) for it in hist) or any(
            it.get("status") in ("verified", "disputed") for k in ("success", "fail") for it in deb.get(k, []))
        srcs = m.get("sources", [])
        if needs_src and not srcs:
            errs.append("%s: verified/disputed claims need at least one source" % where)
        for s in srcs:
            if not s.get("title") or not str(s.get("url", "")).startswith("http"):
                errs.append("%s: every source needs a title and an http(s) url" % where)
        for t_txt in m.get("radio", []):
            if not (isinstance(t_txt, list) and len(t_txt) == 2 and isinstance(t_txt[0], (int, float))):
                errs.append("%s: radio entries must be [seconds, text]" % where)
        lvl = m.get("level", {})
        for i, f in enumerate(lvl.get("floors", [])):
            if "plan" in f or "rects" in f:               # blueprint map: building it validates everything
                try:
                    build_floor(dict(f), random.Random(0))
                except (MapError, KeyError, ValueError) as exc:
                    errs.append("%s floor %d: %s" % (where, i, exc))
                continue
            for side in ("top", "bottom"):
                for room in f.get(side, []):
                    if len(room) != 3 or room[1] not in ROOM_KINDS:
                        errs.append("%s floor %d: bad room %r" % (where, i, room))
                    elif set(room[2]) - ENEMY_CODES:
                        errs.append("%s floor %d: unknown spawn codes in %r" % (where, i, room))
            if f.get("outer", "BRICK") not in WALLS:
                errs.append("%s floor %d: unknown outer wall" % (where, i))
        if not lvl.get("floors"):
            errs.append(where + ": level needs at least one floor")
        for o in lvl.get("objectives", []):
            if o.get("kind") not in OBJECTIVE_KINDS:
                errs.append("%s: unknown objective kind %r" % (where, o.get("kind")))
        cfg = m.get("cfg", {})
        for w_id in cfg.get("loadout", []):
            if w_id not in ORDER:
                errs.append("%s: unknown weapon %r in loadout" % (where, w_id))
        for k in cfg.get("equip", {}):
            if k not in EQUIP_ORDER:
                errs.append("%s: unknown equipment %r" % (where, k))
        if m.get("unlock_after") and m["unlock_after"] not in {x.get("id") for x in data["missions"]}:
            errs.append("%s: unlock_after refers to unknown mission" % where)
    return errs


def mission_spec(m):
    """Convert a campaign mission into the dict understood by sim.missions.Level."""
    lvl = m["level"]
    floors = []
    for f in lvl["floors"]:
        f = dict(f)
        if "plan" not in f and "rects" not in f:      # generated-strip layout (legacy)
            f["outer"] = WALLS[f.get("outer", "BRICK")]
            f["top"] = [tuple(r) for r in f.get("top", [])]
            f["bottom"] = [tuple(r) for r in f.get("bottom", [])]
        floors.append(f)
    cfg = dict(m.get("cfg", {}))
    cfg["radio"] = m.get("radio", [])
    return dict(id=m["id"], title=m["title"], sub="%s  -  %s" % (m["location"], m["date"]),
                brief=[it["text"] for it in m.get("scenario", [])], floors=floors,
                objectives=[dict(o) for o in lvl["objectives"]], cfg=cfg)


class Campaign:
    def __init__(self, data):
        errs = validate(data)
        if errs:
            raise CampaignError("Invalid campaign:\n  " + "\n  ".join(errs))
        self.data = data
        self.id, self.title = data["id"], data["title"]
        self.eras = data["eras"]
        self.missions = data["missions"]
        self.by_id = {m["id"]: m for m in self.missions}

    def era_missions(self, era_id):
        return [m for m in self.missions if m["era"] == era_id]

    def unlocked(self, m, hist):
        """A mission is open when it has no prerequisite or its prerequisite has been completed."""
        pre = m.get("unlock_after")
        return not pre or pre in hist

    def next_mission(self, m, hist):
        """Next unlocked, not-yet-completed non-optional mission after m (campaign order), else None."""
        seen = False
        for x in self.missions:
            if seen and not x.get("optional") and self.unlocked(x, hist):
                return x
            if x["id"] == m["id"]:
                seen = True
        return None

    def spec(self, mission_id):
        return mission_spec(self.by_id[mission_id])


def load_campaign(name="historical", directory=DATA_DIR):
    path = os.path.join(directory, name + ".json")
    with open(path, "r", encoding="utf-8") as fh:
        return Campaign(json.load(fh))
