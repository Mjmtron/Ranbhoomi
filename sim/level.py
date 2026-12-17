"""Tile tables, floor/room/door data structures and the procedural building generator."""
import math
import random

(FLOOR, CONCRETE, DRYWALL, BRICK, TILEWALL, METAL, WINDOW, DOOR, VOID) = 0, 1, 2, 3, 4, 5, 6, 7, 8
(CRATE, TABLE, CABINET, BED, COUNTER, SOFA, DESK, BARREL, LOCKER, SHELF) = range(10, 20)
STAIRS_UP, STAIRS_DOWN = 20, 21
NT = 24

FLOOR_NAMES = ["tile", "wood", "carpet", "concrete", "kitchen", "metal", "dirt"]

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
T_SIGHT[WINDOW] = False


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
        self.clearable = kind not in ("corridor", "yard") and not kind.startswith("stairs")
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
}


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
    entries = []
    for d in room.doors:
        for n in ((d[0] + 1, d[1]), (d[0] - 1, d[1]), (d[0], d[1] + 1), (d[0], d[1] - 1)):
            if room.contains(*n):
                entries.append(n)
    if room.kind == "corridor":
        entries = [(room.x0, (room.y0 + room.y1) // 2)]
    for tile, count in info["furn"]:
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
                if room.kind == "corridor" and not near_wall:
                    continue
                f.tiles[y][x] = tile
                if _connected(f, room, entries):
                    break
                f.tiles[y][x] = FLOOR
    return entries


def build_floor(spec, rng):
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


def _populate(f, strips, corr, spec, rng, reserved):
    used = set()

    def place(room, code):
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

    for built in strips:
        for r, codes, *_ in built:
            for ch in codes:
                place(r, ch)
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
