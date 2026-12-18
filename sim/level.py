"""Tile tables, floor/room/door data structures and the procedural building generator."""
import math
import random

(FLOOR, CONCRETE, DRYWALL, BRICK, TILEWALL, METAL, WINDOW, DOOR, VOID) = 0, 1, 2, 3, 4, 5, 6, 7, 8
(CRATE, TABLE, CABINET, BED, COUNTER, SOFA, DESK, BARREL, LOCKER, SHELF) = range(10, 20)
STAIRS_UP, STAIRS_DOWN = 20, 21
(STONE, ADOBE, PLANK, SANDBAG, ROCK, TIN, PILLAR) = range(22, 29)
NT = 32

FLOOR_NAMES = ["tile", "wood", "carpet", "concrete", "kitchen", "metal", "dirt", "sand", "cobble", "grass",
               "planks", "snow"]

T_TEX = [None] * NT
T_H = [0.0] * NT
T_SOLID = [False] * NT
T_FULL = [False] * NT
T_SIGHT = [False] * NT
T_PEN = [1.0] * NT
T_MAT = ["none"] * NT


def _t(i, tex, h, pen, mat):
    T_TEX[i], T_H[i], T_PEN[i], T_MAT[i] = tex, h, pen, mat
    T_SOLID[i] = True
    T_FULL[i] = h >= 1.0
    T_SIGHT[i] = h >= 0.8


_t(CONCRETE, "concrete", 1.0, 3.0, "concrete")
_t(DRYWALL, "drywall", 1.0, 1.0, "wood")
_t(BRICK, "brick", 1.0, 3.0, "concrete")
_t(TILEWALL, "tilewall", 1.0, 1.5, "concrete")
_t(METAL, "metal", 1.0, 3.0, "metal")
_t(WINDOW, "window", 1.0, 0.2, "glass")
_t(DOOR, "door", 1.0, 1.0, "wood")
_t(VOID, "void_night", 1.0, 9.0, "concrete")
_t(CRATE, "crate", 0.5, 1.0, "wood")
_t(TABLE, "table", 0.45, 1.0, "wood")
_t(CABINET, "cabinet", 0.8, 1.0, "wood")
_t(BED, "bed", 0.35, 0.5, "wood")
_t(COUNTER, "counter", 0.5, 1.5, "metal")
_t(SOFA, "sofa", 0.4, 0.5, "wood")
_t(DESK, "desk", 0.5, 1.0, "wood")
_t(BARREL, "barrel", 0.5, 2.0, "metal")
_t(LOCKER, "locker", 0.9, 2.0, "metal")
_t(SHELF, "shelf", 0.85, 1.0, "wood")
_t(STAIRS_UP, "stairs_up", 1.0, 9.0, "concrete")
_t(STAIRS_DOWN, "stairs_down", 1.0, 9.0, "concrete")
_t(STONE, "stone", 1.0, 3.0, "concrete")
_t(ADOBE, "adobe", 1.0, 2.0, "concrete")
_t(PLANK, "plank", 1.0, 1.0, "wood")
_t(SANDBAG, "sandbag", 0.5, 2.5, "concrete")
_t(ROCK, "rock", 1.0, 9.0, "concrete")
_t(TIN, "tin", 1.0, 0.8, "metal")
_t(PILLAR, "pillar", 1.0, 3.0, "concrete")
T_SIGHT[WINDOW] = False
WALL_TYPES = dict(CONCRETE=CONCRETE, DRYWALL=DRYWALL, BRICK=BRICK, TILEWALL=TILEWALL, METAL=METAL, STONE=STONE,
                  ADOBE=ADOBE, PLANK=PLANK, ROCK=ROCK, TIN=TIN)


class Door:
    def __init__(self, x, y):
        self.x, self.y = x, y
        self.open = 0.0
        self.target = 0.0
        self.speed = 1.0
        self.destroyed = False

    def update(self, dt):
        if self.open < self.target:
            self.open = min(self.target, self.open + self.speed * dt)
        elif self.open > self.target:
            self.open = max(self.target, self.open - self.speed * dt)


class Room:
    def __init__(self, idx, name, kind, x0, y0, x1, y1, light):
        self.idx, self.name, self.kind = idx, name, kind
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.light = light
        self.cleared = False
        self.entered = False
        self.clearable = kind not in NONCLEAR_KINDS and not kind.startswith("stairs")
        self.corners = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
        self.seen = set()
        self.cx, self.cy = (x0 + x1) / 2 + 0.5, (y0 + y1) / 2 + 0.5
        self.flicker = False
        self.doors = []

    def contains(self, x, y):
        return self.x0 <= x <= self.x1 and self.y0 <= y <= self.y1


class Floor:
    def __init__(self, w, h, name, style):
        self.w, self.h, self.name, self.style = w, h, name, style
        self.tiles = [[CONCRETE] * w for _ in range(h)]
        self.light = [[0.2] * w for _ in range(h)]
        self.floor_tex = [["concrete"] * w for _ in range(h)]
        self.outdoor = [[False] * w for _ in range(h)]
        self.room_of = [[-1] * w for _ in range(h)]
        self.rooms = []
        self.doors = {}
        self.stairs = {}          # (x,y) -> ('up'|'down', arrival_cell)
        self.spawns = []
        self.spawn = (3.5, 3.5, 0.0)
        # runtime entity containers (filled by World)
        self.enemies, self.civs, self.items = [], [], []
        self.projectiles, self.charges, self.particles, self.smokes = [], [], [], []
        self.explored = set()
        self.void_tex = "void_night"

    def solid(self, x, y):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return True
        t = self.tiles[y][x]
        if t == DOOR:
            return self.doors[(x, y)].open < 0.7
        return T_SOLID[t]

    def sight_blocked(self, x, y):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return True
        t = self.tiles[y][x]
        if t == DOOR:
            return self.doors[(x, y)].open < 0.85
        return T_SIGHT[t]

    def _hit(self, x, y, r):
        s = self.solid
        return (s(int(x - r), int(y - r)) or s(int(x + r), int(y - r)) or
                s(int(x - r), int(y + r)) or s(int(x + r), int(y + r)))

    def move(self, x, y, dx, dy, r):
        nx = x + dx
        if not self._hit(nx, y, r):
            x = nx
        ny = y + dy
        if not self._hit(x, ny, r):
            y = ny
        return x, y

    def room_at(self, x, y):
        ix, iy = int(x), int(y)
        if 0 <= ix < self.w and 0 <= iy < self.h:
            i = self.room_of[iy][ix]
            if i >= 0:
                return self.rooms[i]
        return None

    def lamp(self, x, y, r, amt):
        for yy in range(max(0, int(y - r)), min(self.h, int(y + r) + 1)):
            for xx in range(max(0, int(x - r)), min(self.w, int(x + r) + 1)):
                if self.tiles[yy][xx] != FLOOR:
                    continue
                d = math.hypot(xx + .5 - x, yy + .5 - y)
                if d < r:
                    self.light[yy][xx] = min(1.0, self.light[yy][xx] + amt * (1 - d / r))


WALL_NEED = {COUNTER, CABINET, SHELF, BED, LOCKER, SOFA, DESK}
ROOM_KINDS = {
    "lobby": dict(light=.55, floor="tile", win=True, furn=[(SOFA, 3), (TABLE, 2), (CRATE, 2), (CABINET, 2), (DESK, 1)]),
    "office": dict(light=.62, floor="carpet", win=True, furn=[(DESK, 3), (CABINET, 2), (SHELF, 2), (TABLE, 1)]),
    "bedroom": dict(light=.32, floor="wood", win=True, furn=[(BED, 2), (CABINET, 2), (TABLE, 1), (CRATE, 1)]),
    "kitchen": dict(light=.72, floor="kitchen", win=True, furn=[(COUNTER, 5), (TABLE, 2), (CABINET, 1)]),
    "storage": dict(light=.22, floor="concrete", win=False, furn=[(CRATE, 6), (SHELF, 3), (BARREL, 3)]),
    "bathroom": dict(light=.55, floor="kitchen", win=False, furn=[(COUNTER, 2)], wall=TILEWALL),
    "hall": dict(light=.45, floor="wood", win=True, furn=[(TABLE, 4), (SOFA, 3), (CRATE, 2), (CABINET, 2), (CONCRETE, 2)]),
    "stairs_up": dict(light=.3, floor="concrete", win=False, furn=[]),
    "stairs_down": dict(light=.3, floor="concrete", win=False, furn=[]),
    "server": dict(light=.3, floor="metal", win=False, furn=[(LOCKER, 5), (CABINET, 2)]),
    "barracks": dict(light=.38, floor="concrete", win=False, furn=[(BED, 5), (LOCKER, 3), (TABLE, 1)]),
    "warehouse": dict(light=.2, floor="concrete", win=False, furn=[(CRATE, 10), (BARREL, 4), (SHELF, 3)]),
    "corridor": dict(light=.3, floor="tile", win=False, furn=[(CRATE, 3), (BARREL, 1), (CABINET, 1)]),
    "yard": dict(light=.08, floor="dirt", win=False, furn=[(CRATE, 14), (BARREL, 6)]),
    # --- Phase 2b: kinds that give maps a distinct character
    "atrium": dict(light=.55, floor="tile", win=True, furn=[(PILLAR, 6), (SOFA, 3), (TABLE, 2), (CRATE, 2)]),
    "hangar": dict(light=.30, floor="concrete", win=False, ceil="tin", wall=TIN,
                   furn=[(CRATE, 12), (BARREL, 6), (PILLAR, 4)]),
    "mess": dict(light=.5, floor="wood", win=True, furn=[(TABLE, 6), (COUNTER, 2), (SOFA, 1)]),
    "armoury": dict(light=.32, floor="concrete", win=False, furn=[(LOCKER, 6), (SHELF, 3), (CRATE, 3)]),
    "cell": dict(light=.2, floor="concrete", win=False, wall=CONCRETE, furn=[(BED, 1)]),
    "cave": dict(light=.14, floor="dirt", win=False, ceil="rock", wall=ROCK, furn=[(CRATE, 3), (BARREL, 2)]),
    "tunnel": dict(light=.16, floor="concrete", win=False, ceil="rock", wall=CONCRETE,
                   furn=[(CRATE, 2), (BARREL, 1)]),
    "bunker": dict(light=.26, floor="concrete", win=False, wall=CONCRETE,
                   furn=[(CRATE, 4), (LOCKER, 2), (SANDBAG, 3)]),
    "courtyard": dict(light=.14, floor="cobble", win=False, furn=[(CRATE, 5), (BARREL, 3), (SANDBAG, 4)]),
    "desert": dict(light=.10, floor="sand", win=False, furn=[(SANDBAG, 10), (CRATE, 4), (BARREL, 3)]),
    "garden": dict(light=.12, floor="grass", win=False, furn=[(BARREL, 2), (CRATE, 3), (SANDBAG, 2)]),
    "quay": dict(light=.12, floor="planks", win=False, furn=[(CRATE, 8), (BARREL, 5)]),
    "alley": dict(light=.10, floor="cobble", win=False, furn=[(CRATE, 3), (BARREL, 2)]),
    "trench": dict(light=.10, floor="dirt", win=False, furn=[(SANDBAG, 5), (CRATE, 2)]),
}
OUTDOOR_KINDS = {"yard", "courtyard", "desert", "garden", "quay", "alley", "trench"}
LINEAR_KINDS = {"corridor", "tunnel", "alley", "trench"}
NONCLEAR_KINDS = OUTDOOR_KINDS | LINEAR_KINDS


def _free(f, x, y):
    return 0 <= x < f.w and 0 <= y < f.h and f.tiles[y][x] == FLOOR


def _connected(f, room, entries):
    cells = [(x, y) for y in range(room.y0, room.y1 + 1) for x in range(room.x0, room.x1 + 1)
             if f.tiles[y][x] == FLOOR]
    if not cells:
        return True
    cs = set(cells)
    st = [e for e in entries if e in cs]
    if not st:
        return False
    seen = set(st)
    while st:
        x, y = st.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in cs and n not in seen:
                seen.add(n)
                st.append(n)
    return len(seen) == len(cs)


def _furnish(f, room, rng, reserved):
    info = ROOM_KINDS[room.kind]
    furn = getattr(room, "furn_override", None)
    if furn is None:
        furn = info["furn"]
    entries = []
    for d in room.doors:
        for n in ((d[0] + 1, d[1]), (d[0] - 1, d[1]), (d[0], d[1] + 1), (d[0], d[1] - 1)):
            if room.contains(*n):
                entries.append(n)
    if room.kind in LINEAR_KINDS:
        entries = [(room.x0, (room.y0 + room.y1) // 2)]
    for tile, count in furn:
        for _ in range(count):
            for _try in range(40):
                x = rng.randint(room.x0, room.x1)
                y = rng.randint(room.y0, room.y1)
                if (x, y) in reserved or not _free(f, x, y):
                    continue
                near_wall = any(not _free(f, x + a, y + b) and not (room.contains(x + a, y + b))
                                for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
                if tile in WALL_NEED and not near_wall:
                    continue
                if room.kind in LINEAR_KINDS and not near_wall:
                    continue
                f.tiles[y][x] = tile
                if _connected(f, room, entries):
                    break
                f.tiles[y][x] = FLOOR
    return entries


def build_floor(spec, rng):
    if "plan" in spec or "rects" in spec:
        return build_blueprint(spec, rng)
    dt, db, ch = spec["dt"], spec["db"], spec["ch"]
    style = spec.get("style", "building")
    top = [list(r) for r in spec["top"]]
    bot = [list(r) for r in spec["bottom"]]

    def total(rs):
        return sum(r[0] for r in rs) + len(rs) - 1
    inner = max(total(top), total(bot))
    top[-1][0] += inner - total(top)
    bot[-1][0] += inner - total(bot)
    W, H = inner + 4, dt + ch + db + 6
    f = Floor(W, H, spec["name"], style)
    outer = spec.get("outer", BRICK)
    inner_w = spec.get("inner", DRYWALL)
    lscale = spec.get("light_scale", 1.0)
    f.void_tex = spec.get("void", "void_night")
    for y in range(H):
        for x in range(W):
            f.tiles[y][x] = inner_w
            if x in (1, W - 2) or y in (1, H - 2):
                f.tiles[y][x] = outer
            if x in (0, W - 1) or y in (0, H - 1):
                f.tiles[y][x] = VOID
    cy0, cy1 = 3 + dt, 2 + dt + ch
    kind_c = "yard" if style == "compound" else "corridor"

    def carve(room):
        info = ROOM_KINDS[room.kind]
        for y in range(room.y0, room.y1 + 1):
            for x in range(room.x0, room.x1 + 1):
                f.tiles[y][x] = FLOOR
                f.light[y][x] = min(1.0, room.light)
                f.floor_tex[y][x] = info["floor"]
                f.room_of[y][x] = room.idx
                f.outdoor[y][x] = room.kind == "yard"

    corr = Room(0, "Yard" if style == "compound" else "Corridor", kind_c, 2, cy0, 1 + inner, cy1,
                ROOM_KINDS[kind_c]["light"] * lscale)
    f.rooms.append(corr)
    carve(corr)
    strips = []
    for side, rooms_def, ry0, ry1 in (("top", top, 2, 1 + dt), ("bottom", bot, cy1 + 2, cy1 + 1 + db)):
        x = 2
        built = []
        for i, (w, kind, codes) in enumerate(rooms_def):
            info = ROOM_KINDS[kind]
            r = Room(len(f.rooms), f"{kind.replace('_', ' ').title()} {len(f.rooms)}", kind,
                     x, ry0, x + w - 1, ry1, info["light"] * lscale)
            if info.get("wall"):
                for yy in range(ry0 - 1, ry1 + 2):
                    for xx in range(x - 1, x + w + 1):
                        if f.tiles[yy][xx] in (DRYWALL,):
                            f.tiles[yy][xx] = info["wall"]
            f.rooms.append(r)
            carve(r)
            door_y = (1 + dt + 1) if side == "top" else (cy1 + 1)
            dx = x + w // 2
            f.tiles[door_y][dx] = DOOR
            f.doors[(dx, door_y)] = Door(dx, door_y)
            r.doors.append((dx, door_y))
            corr.doors.append((dx, door_y))
            # windows
            if info["win"] and style != "underground":
                wy = 1 if side == "top" else H - 2
                for xx in range(x, x + w):
                    if (xx - x) % 3 == 1:
                        f.tiles[wy][xx] = WINDOW
            built.append((r, codes, w, ry0, ry1, side))
            x += w + 1
        strips.append(built)
    # links between neighbouring rooms
    for side, key in (("top", "links_top"), ("bottom", "links_bottom")):
        built = strips[0] if side == "top" else strips[1]
        for i in spec.get(key, []):
            if i + 1 < len(built):
                r = built[i][0]
                lx = r.x1 + 1
                ly = r.y0 + (r.y1 - r.y0) // 2
                f.tiles[ly][lx] = DOOR
                f.doors[(lx, ly)] = Door(lx, ly)
                r.doors.append((lx, ly))
                built[i + 1][0].doors.append((lx, ly))
    reserved = set()
    for (dx, dy) in list(f.doors):
        for a in range(-1, 2):
            for b in (-1, 0, 1):
                reserved.add((dx + a, dy + b))
    # stairs
    stair_cells = {}
    for built in strips:
        for r, codes, w, ry0, ry1, side in built:
            if r.kind.startswith("stairs"):
                sx = r.x0 + w // 2
                sy = r.y0 if side == "top" else r.y1
                ay = sy + 1 if side == "top" else sy - 1
                f.tiles[sy][sx] = STAIRS_UP if r.kind == "stairs_up" else STAIRS_DOWN
                f.stairs[(sx, sy)] = ("up" if r.kind == "stairs_up" else "down", (sx, ay))
                stair_cells[r.kind] = (sx + .5, ay + .5)
                for a in range(-1, 2):
                    for b in (0, 1, -1):
                        reserved.add((sx + a, ay + b))
    # furniture + lighting
    for r in f.rooms:
        _furnish(f, r, rng, reserved)
        if r.kind not in ("corridor", "yard"):
            f.lamp(r.cx, r.cy, 3.5, 0.22 * lscale)
        if style == "underground" and r.kind in ("storage", "warehouse", "barracks", "corridor") and rng.random() < .6:
            r.flicker = True
    for x in range(4, 2 + inner, 8 if style != "compound" else 11):
        cyc = (cy0 + cy1) / 2 + .5
        if style == "compound":
            f.lamp(x + .5, cyc, 5.0, 0.5)
        else:
            f.lamp(x + .5, cyc, 3.6, 0.28 * lscale)
    f.spawn = (3.5, (cy0 + cy1) / 2 + .5, 0.0)
    f.stair_cells = stair_cells
    _populate(f, strips, corr, spec, rng, reserved)
    return f


def _free_cells(f, room, reserved, used):
    out = []
    for y in range(room.y0, room.y1 + 1):
        for x in range(room.x0, room.x1 + 1):
            if f.tiles[y][x] == FLOOR and (x, y) not in reserved and (x, y) not in used:
                out.append((x, y))
    return out


ETYPE = {"R": "rifleman", "r": "rifleman", "G": "guard", "H": "heavy", "S": "sniper", "C": "commander"}


def _place(f, room, code, rng, reserved, used):
    """Put one spawn (enemy / civilian / hostage / item) inside `room` according to its code letter."""
    cells = _free_cells(f, room, reserved, used)
    if not cells:
        return
    door = room.doors[0] if room.doors else (room.cx, room.cy)
    if code == "S":
        cells.sort(key=lambda c: -math.hypot(c[0] - door[0], c[1] - door[1]))
        c = cells[0]
    else:
        far = [c for c in cells if math.hypot(c[0] - door[0], c[1] - door[1]) >= 2.5] or cells
        c = rng.choice(far)
    used.add(c)
    x, y = c[0] + .5, c[1] + .5
    face = math.atan2(door[1] + .5 - y, door[0] + .5 - x)
    if code in ETYPE:
        wps = []
        role = "guard"
        if code == "r":
            role = "patrol"
            pts = _free_cells(f, room, reserved, set())
            rng.shuffle(pts)
            wps = [(p[0] + .5, p[1] + .5) for p in pts[:3]] + [(door[0] + .5, door[1] + .5 + (1 if door[1] < room.cy else -1))]
            wps = [(x, y)] + wps
        f.spawns.append(dict(type="enemy", etype=ETYPE[code], x=x, y=y, role=role, wps=wps,
                             room=room.idx, face=face))
    elif code == "c":
        f.spawns.append(dict(type="civ", x=x, y=y, hostage=False, room=room.idx))
    elif code == "h":
        f.spawns.append(dict(type="civ", x=x, y=y, hostage=True, room=room.idx))
    elif code in "mavit":
        kind = dict(m="medkit", a="ammo", v="vest", i="intel", t="terminal")[code]
        f.spawns.append(dict(type="item", kind=kind, x=x, y=y, room=room.idx))
        if code in "it":
            used.add(c)


def _populate(f, strips, corr, spec, rng, reserved):
    used = set()

    for built in strips:
        for r, codes, *_ in built:
            for ch in codes:
                _place(f, r, ch, rng, reserved, used)
    # corridor / yard
    ccodes = spec.get("corridor", "")
    cy = (corr.y0 + corr.y1) // 2
    for ch in ccodes:
        if ch == "S":
            cells = [(x, y) for y in range(corr.y0, corr.y1 + 1) for x in range(corr.x1 - 12, corr.x1 + 1)
                     if f.tiles[y][x] == FLOOR]
            c = rng.choice(cells)
            f.spawns.append(dict(type="enemy", etype="sniper", x=c[0] + .5, y=c[1] + .5, role="guard",
                                 wps=[], room=0, face=math.pi))
            continue
        x = rng.randint(corr.x0 + 8, corr.x1 - 3)
        a = (corr.x0 + 6 + .5, cy + .5)
        b = (corr.x1 - 2 + .5, cy + .5 + rng.choice((-1, 0, 1)))
        etype = "heavy" if ch == "H" else "guard" if ch == "G" else "rifleman"
        f.spawns.append(dict(type="enemy", etype=etype, x=x + .5, y=cy + .5, role="patrol",
                             wps=[(x + .5, cy + .5), b, a], room=0, face=0.0))


# ====================================================================== blueprint maps
class MapError(ValueError):
    pass


def _wall(v, default):
    if v is None:
        return default
    if isinstance(v, str):
        if v not in WALL_TYPES:
            raise MapError("unknown wall type %r" % v)
        return WALL_TYPES[v]
    return v


def _parse_link(text):
    """'A-B', 'A-B:open', 'A-B:open3', 'A-B#2' -> (a, b, mode, width, index)."""
    index = None
    if "#" in text:
        text, k = text.split("#")
        index = int(k)
    mode, width = "door", 2
    if ":" in text:
        text, m = text.split(":")
        if m.startswith("open"):
            mode = "open"
            if m[4:]:
                width = int(m[4:])
        elif m != "door":
            raise MapError("unknown link mode %r" % m)
    a, b = text.split("-")
    return a, b, mode, width, index


def _link_candidates(A, B):
    """Wall tiles lying exactly between two rooms that are separated by a single wall tile."""
    out = []
    for L, R in ((A, B), (B, A)):
        if L.x1 + 2 == R.x0:
            lo, hi = max(L.y0, R.y0), min(L.y1, R.y1)
            out += [(L.x1 + 1, y, "v") for y in range(lo, hi + 1)]
        if L.y1 + 2 == R.y0:
            lo, hi = max(L.x0, R.x0), min(L.x1, R.x1)
            out += [(x, L.y1 + 1, "h") for x in range(lo, hi + 1)]
    return out


def plan_from_rects(rects):
    """{letter: [col0,row0,col1,row1]} (inclusive) -> list of plan strings sized to fit."""
    w = max(r[2] for r in rects.values()) + 1
    h = max(r[3] for r in rects.values()) + 1
    grid = [[" "] * w for _ in range(h)]
    for ch, (c0, r0, c1, r1) in rects.items():
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                if grid[r][c] != " ":
                    raise MapError("rooms %s and %s overlap at col %d row %d" % (grid[r][c], ch, c, r))
                grid[r][c] = ch
    return ["".join(row) for row in grid]


FURN_NAMES = dict(CRATE=CRATE, TABLE=TABLE, CABINET=CABINET, BED=BED, COUNTER=COUNTER, SOFA=SOFA, DESK=DESK,
                  BARREL=BARREL, LOCKER=LOCKER, SHELF=SHELF, SANDBAG=SANDBAG, PILLAR=PILLAR)


def reachable_cells(f, start):
    """Tiles a player can walk to from `start` (doors count as passable)."""
    seen = {start}
    st = [start]
    while st:
        x, y = st.pop()
        for n in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if n in seen or not (0 <= n[0] < f.w and 0 <= n[1] < f.h):
                continue
            if f.tiles[n[1]][n[0]] in (FLOOR, DOOR):
                seen.add(n)
                st.append(n)
    return seen


def build_blueprint(spec, rng):
    """Build a Floor from an ASCII plan. Letters are room interiors, anything else is solid wall mass.

    spec: name, plan[list of str], rooms{letter: {kind, codes, name?, wall?, light?}}, links[list of 'A-B[:open[N]][#k]'],
          start[col,row,degrees], stairs[{room, dir, at[col,row], arrive[col,row]}], lamps[[col,row,radius,amount]],
          outer/inner wall types, void, light_scale, flicker (list of room kinds).
    """
    idmap = {}
    if spec.get("plan"):
        plan = spec["plan"]
    else:
        import string
        ids = list(spec["rects"])
        pool = [c for c in string.ascii_letters if c not in ids]
        for k in ids:                                   # room ids may be any length: map them to plan letters
            idmap[k] = k if len(k) == 1 else pool.pop(0)
        plan = plan_from_rects({idmap[k]: v for k, v in spec["rects"].items()})
    ph, pw = len(plan), len(plan[0])
    if any(len(r) != pw for r in plan):
        raise MapError("%s: plan rows must all have the same length" % spec.get("name"))
    W, H = pw + 4, ph + 4
    f = Floor(W, H, spec["name"], spec.get("style", "building"))
    outer = _wall(spec.get("outer"), BRICK)
    mass = _wall(spec.get("inner"), DRYWALL)
    lscale = spec.get("light_scale", 1.0)
    f.void_tex = spec.get("void", "void_night")
    day = f.void_tex == "void_day"
    for y in range(H):
        for x in range(W):
            f.tiles[y][x] = mass
            if x in (1, W - 2) or y in (1, H - 2):
                f.tiles[y][x] = outer
            if x in (0, W - 1) or y in (0, H - 1):
                f.tiles[y][x] = VOID
    # --- parse the plan
    cells = {}
    for r, row in enumerate(plan):
        for c, ch in enumerate(row):
            if ch.isalpha():
                cells.setdefault(ch, []).append((c, r))
    defs = {idmap.get(k, k): v for k, v in spec["rooms"].items()}
    for ch in cells:
        if ch not in defs:
            raise MapError("%s: plan letter %r has no entry in rooms" % (spec["name"], ch))
    for ch in defs:
        if ch not in cells:
            raise MapError("%s: room %r is not drawn on the plan" % (spec["name"], ch))
    for ch, lst in cells.items():
        cs = [c for c, _ in lst]
        rs = [r for _, r in lst]
        if (max(cs) - min(cs) + 1) * (max(rs) - min(rs) + 1) != len(lst):
            raise MapError("%s: room %r is not a solid rectangle" % (spec["name"], ch))
    for r in range(ph):
        for c in range(pw):
            a = plan[r][c]
            if not a.isalpha():
                continue
            for dc, dr in ((1, 0), (0, 1)):
                if c + dc < pw and r + dr < ph:
                    b = plan[r + dr][c + dc]
                    if b.isalpha() and b != a:
                        raise MapError("%s: rooms %s and %s touch at col %d row %d (leave a wall between them)"
                                       % (spec["name"], a, b, c, r))

    def carve(room, info):
        for y in range(room.y0, room.y1 + 1):
            for x in range(room.x0, room.x1 + 1):
                f.tiles[y][x] = FLOOR
                f.light[y][x] = min(1.0, room.light)
                f.floor_tex[y][x] = room.floor_name
                f.room_of[y][x] = room.idx
                f.outdoor[y][x] = room.kind in OUTDOOR_KINDS

    rooms = {}
    for ch, d in defs.items():
        kind = d["kind"]
        if kind not in ROOM_KINDS:
            raise MapError("%s: unknown room kind %r" % (spec["name"], kind))
        info = ROOM_KINDS[kind]
        cs = [c for c, _ in cells[ch]]
        rs = [r for _, r in cells[ch]]
        x0, x1, y0, y1 = min(cs) + 2, max(cs) + 2, min(rs) + 2, max(rs) + 2
        light = d.get("light", info["light"]) * lscale
        if kind in OUTDOOR_KINDS and day:
            light = max(light, 0.8)
        room = Room(len(f.rooms), d.get("name", "%s %d" % (kind.replace("_", " ").title(), len(f.rooms))),
                    kind, x0, y0, x1, y1, light)
        room.furn_override = [(FURN_NAMES[n], int(c)) for n, c in d["furn"]] if "furn" in d else None
        room.floor_name = d.get("floor", info["floor"])
        wall = _wall(d.get("wall"), info.get("wall"))
        if wall is not None:
            for yy in range(y0 - 1, y1 + 2):
                for xx in range(x0 - 1, x1 + 2):
                    if f.tiles[yy][xx] == mass:
                        f.tiles[yy][xx] = wall
        f.rooms.append(room)
        rooms[ch] = (room, d.get("codes", ""))
        carve(room, info)
    # --- links (doors and openings)
    for text in spec.get("links", []):
        a, b, mode, width, index = _parse_link(text)
        a, b = idmap.get(a, a), idmap.get(b, b)
        if a not in rooms or b not in rooms:
            raise MapError("%s: link %r names an unknown room" % (spec["name"], text))
        A, B = rooms[a][0], rooms[b][0]
        cands = _link_candidates(A, B)
        if not cands:
            raise MapError("%s: rooms %s and %s are not separated by exactly one wall tile" % (spec["name"], a, b))
        k = index if index is not None else len(cands) // 2
        if k >= len(cands):
            raise MapError("%s: link %r index out of range (%d candidates)" % (spec["name"], text, len(cands)))
        if mode == "door":
            x, y, _ = cands[k]
            f.tiles[y][x] = DOOR
            f.doors[(x, y)] = Door(x, y)
            A.doors.append((x, y))
            B.doors.append((x, y))
        else:
            start = max(0, min(k - (width - 1) // 2, len(cands) - width))
            for x, y, _ in cands[start:start + width]:
                f.tiles[y][x] = FLOOR
                f.light[y][x] = min(1.0, max(A.light, B.light))
                f.floor_tex[y][x] = A.floor_name
                f.room_of[y][x] = A.idx
                f.outdoor[y][x] = A.kind in OUTDOOR_KINDS and B.kind in OUTDOOR_KINDS
    # --- windows on the outer ring
    for room, _ in rooms.values():
        if not ROOM_KINDS[room.kind]["win"] or spec.get("style") == "underground":
            continue
        edges = []
        if room.y0 == 2:
            edges.append((1, room.x0, room.x1, "y"))
        if room.y1 == H - 3:
            edges.append((H - 2, room.x0, room.x1, "y"))
        if room.x0 == 2:
            edges.append((1, room.y0, room.y1, "x"))
        if room.x1 == W - 3:
            edges.append((W - 2, room.y0, room.y1, "x"))
        for fixed, lo, hi, axis in edges:
            for v in range(lo, hi + 1):
                if (v - lo) % 3 == 1:
                    if axis == "y":
                        f.tiles[fixed][v] = WINDOW
                    else:
                        f.tiles[v][fixed] = WINDOW
    # --- stairs
    reserved = set()
    for (dx, dy) in list(f.doors):
        for a in range(-1, 2):
            for b in (-1, 0, 1):
                reserved.add((dx + a, dy + b))
    stair_cells = {}
    for st in spec.get("stairs", []):
        room = rooms[idmap.get(st["room"], st["room"])][0]
        sx, sy = st["at"][0] + 2, st["at"][1] + 2
        ax, ay = st["arrive"][0] + 2, st["arrive"][1] + 2
        if not (room.contains(sx, sy) and room.contains(ax, ay)) or abs(sx - ax) + abs(sy - ay) != 1:
            raise MapError("%s: stairs in room %s need 'at' and 'arrive' to be adjacent tiles inside it"
                           % (spec["name"], st["room"]))
        up = st["dir"] == "up"
        f.tiles[sy][sx] = STAIRS_UP if up else STAIRS_DOWN
        f.stairs[(sx, sy)] = ("up" if up else "down", (ax, ay))
        stair_cells["stairs_up" if up else "stairs_down"] = (ax + .5, ay + .5)
        for a in range(-1, 2):
            for b in (-1, 0, 1):
                reserved.add((ax + a, ay + b))
    sc, sr, deg = spec["start"]
    if not (0 <= sc < pw and 0 <= sr < ph):
        raise MapError("%s: start position (%d,%d) is outside the plan" % (spec["name"], sc, sr))
    for a in range(-2, 3):
        for b in range(-2, 3):
            reserved.add((sc + 2 + a, sr + 2 + b))
    # --- furniture, lighting
    flick = set(spec.get("flicker", []))
    for room, _ in rooms.values():
        _furnish(f, room, rng, reserved)
        if room.kind in OUTDOOR_KINDS or room.kind in LINEAR_KINDS:
            if room.kind in LINEAR_KINDS and not room.kind in OUTDOOR_KINDS:
                for x in range(room.x0 + 2, room.x1, 7):
                    f.lamp(x + .5, room.cy, 3.2, 0.2 * lscale)
        else:
            w, h = room.x1 - room.x0 + 1, room.y1 - room.y0 + 1
            if w * h <= 60:
                f.lamp(room.cx, room.cy, 3.5, 0.22 * lscale)
            else:
                for yy in range(room.y0 + 2, room.y1, 6):
                    for xx in range(room.x0 + 3, room.x1, 6):
                        f.lamp(xx + .5, yy + .5, 4.0, 0.22 * lscale)
        if room.kind in flick and rng.random() < .6:
            room.flicker = True
    for c, r, rad, amt in spec.get("lamps", []):
        f.lamp(c + 2.5, r + 2.5, rad, amt)
    f.spawn = (sc + 2.5, sr + 2.5, math.radians(deg))
    if f.tiles[sr + 2][sc + 2] != FLOOR:
        raise MapError("%s: start position is not on a floor tile" % spec["name"])
    f.stair_cells = stair_cells
    used = set()
    for room, codes in rooms.values():
        for ch in codes:
            _place(f, room, ch, rng, reserved, used)
    ok = reachable_cells(f, (sc + 2, sr + 2))
    for sp in f.spawns:
        if (int(sp["x"]), int(sp["y"])) not in ok:
            raise MapError("%s: a %s spawn at (%d,%d) cannot be reached from the start" %
                           (spec["name"], sp["type"], int(sp["x"]) - 2, int(sp["y"]) - 2))
    for (x, y), (_, (ax, ay)) in f.stairs.items():
        if (ax, ay) not in ok:
            raise MapError("%s: stairs at (%d,%d) cannot be reached from the start" % (spec["name"], x - 2, y - 2))
    for room, _ in rooms.values():
        if not any((x, y) in ok for y in range(room.y0, room.y1 + 1) for x in range(room.x0, room.x1 + 1)):
            raise MapError("%s: room %s is not connected to the start" % (spec["name"], room.name))
    return f


def dump_floor(f):
    """ASCII picture of a floor for debugging and documentation."""
    rows = []
    marks = {}
    for sp in f.spawns:
        c = (int(sp["x"]), int(sp["y"]))
        marks[c] = ("E" if sp["type"] == "enemy" else "h" if sp.get("hostage") else "c" if sp["type"] == "civ" else "i")
    marks[(int(f.spawn[0]), int(f.spawn[1]))] = "@"
    for y in range(f.h):
        row = ""
        for x in range(f.w):
            t = f.tiles[y][x]
            if (x, y) in marks:
                row += marks[(x, y)]
            elif t == FLOOR:
                row += ","if f.outdoor[y][x] else "."
            elif t == DOOR:
                row += "+"
            elif t == WINDOW:
                row += "w"
            elif t in (STAIRS_UP, STAIRS_DOWN):
                row += "<" if t == STAIRS_UP else ">"
            elif t == VOID:
                row += " "
            elif T_FULL[t]:
                row += "#"
            else:
                row += "o"
        rows.append(row)
    return "\n".join(rows)
