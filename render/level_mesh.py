"""Turns a simulation `Floor` tile grid into Panda3D geometry with baked light."""
from panda3d.core import NodePath, TransparencyAttrib

from render.models import Mesh
from sim.level import (DOOR, FLOOR, ROOM_KINDS, STAIRS_DOWN, STAIRS_UP, T_FULL, T_H, T_SOLID, T_TEX, VOID,
                       WINDOW)
from sim.settings import WALL_M, ZS

DOOR_H = 2.1
DOOR_W = 0.94


def _shade(light, k=1.0):
    v = min(1.0, 0.10 + 1.0 * light) * k
    return (v, v, v, 1.0)


class FloorGeometry:
    """Static level mesh plus animated door nodes for one floor."""

    def __init__(self, f, lib):
        self.f, self.lib = f, lib
        self.root = NodePath("floor_" + f.name)
        self.ceil_key = "ceiling_plain" if getattr(f, "theme", "modern") == "period" else "ceiling"
        self.doors = []                 # list of dict(door, pivot, axis)
        self.meshes = {}
        self._build()

    # -- helpers --------------------------------------------------------------
    def _mesh(self, key):
        m = self.meshes.get(key)
        if m is None:
            m = self.meshes[key] = Mesh()
        return m

    def _tile(self, x, y):
        f = self.f
        if 0 <= x < f.w and 0 <= y < f.h:
            return f.tiles[y][x]
        return VOID

    def _is_open(self, t):
        return t == FLOOR or t == DOOR

    def _height(self, t):
        if self._is_open(t):
            return 0.0
        if T_FULL[t]:
            return WALL_M
        return T_H[t] * ZS

    def _light(self, x, y):
        f = self.f
        if 0 <= x < f.w and 0 <= y < f.h:
            return f.light[y][x]
        return 0.2

    def _corner_light(self, cx, cy):
        total, n = 0.0, 0
        for dx, dy in ((-1, -1), (0, -1), (-1, 0), (0, 0)):
            t = self._tile(cx + dx, cy + dy)
            if self._is_open(t):
                total += self._light(cx + dx, cy + dy)
                n += 1
        if n == 0:
            return 0.2
        return total / n

    # -- build ------------------------------------------------------------------
    def _build(self):
        f = self.f
        for y in range(f.h):
            for x in range(f.w):
                t = f.tiles[y][x]
                if self._is_open(t):
                    self._floor_cell(x, y, t)
                elif T_SOLID[t]:
                    if T_FULL[t]:
                        self._wall_block(x, y, t)
                    else:
                        self._floor_under(x, y)
                        self._low_block(x, y, t)
        for (x, y), door in f.doors.items():
            self._door(x, y, door)
        for key, mesh in self.meshes.items():
            if not mesh.verts:
                continue
            n = mesh.np(key, self.root)
            n.setTexture(self.lib.get(key))
            if key == "window":
                n.setTransparency(TransparencyAttrib.M_alpha)
                n.setDepthWrite(False)
                n.setBin("transparent", 20)
        self.root.setTwoSided(True)

    def _ceil_key(self, x, y):
        """Per-room ceiling look (tin roof, cave rock) falling back to the floor's theme."""
        ri = self.f.room_of[y][x]
        if ri >= 0:
            c = ROOM_KINDS[self.f.rooms[ri].kind].get("ceil")
            if c:
                return "ceiling_" + c
        return self.ceil_key

    def _floor_cell(self, x, y, t):
        f = self.f
        name = f.floor_tex[y][x]
        fm = self._mesh("floor:" + name)
        c = [_shade(self._corner_light(x, y)), _shade(self._corner_light(x + 1, y)),
             _shade(self._corner_light(x + 1, y + 1)), _shade(self._corner_light(x, y + 1))]
        fm.quad([(x, -y, 0), (x + 1, -y, 0), (x + 1, -(y + 1), 0), (x, -(y + 1), 0)], c)
        if not f.outdoor[y][x]:
            cm = self._mesh(self._ceil_key(x, y))
            cc = [_shade(l, 0.78) for l in (self._corner_light(x, y), self._corner_light(x + 1, y),
                                            self._corner_light(x + 1, y + 1), self._corner_light(x, y + 1))]
            cm.quad([(x, -y, WALL_M), (x + 1, -y, WALL_M), (x + 1, -(y + 1), WALL_M), (x, -(y + 1), WALL_M)], cc)
        if t == DOOR:
            # lintel above the doorway
            hm = self._mesh("drywall")
            hm.box((x + 0.5, -(y + 0.5), (DOOR_H + WALL_M) / 2), (1.0, 1.0, WALL_M - DOOR_H),
                   _shade(self._light(x, y))[:3])

    def _floor_under(self, x, y):
        name = self.f.floor_tex[y][x]
        L = self._light(x, y)
        self._mesh("floor:" + name).quad([(x, -y, 0), (x + 1, -y, 0), (x + 1, -(y + 1), 0), (x, -(y + 1), 0)],
                                          [_shade(L)] * 4)
        if not self.f.outdoor[y][x]:
            self._mesh(self._ceil_key(x, y)).quad([(x, -y, WALL_M), (x + 1, -y, WALL_M), (x + 1, -(y + 1), WALL_M),
                                        (x, -(y + 1), WALL_M)], [_shade(L, 0.78)] * 4)

    def _wall_block(self, x, y, t):
        tex = T_TEX[t]
        if t == WINDOW:
            key = "window"
        else:
            key = tex
        m = self._mesh(key)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = x + dx, y + dy
            nt = self._tile(nx, ny)
            nh = self._height(nt)
            if nh >= WALL_M - 1e-3:
                continue
            L = max(self._light(nx, ny), 0.0)
            z0, z1 = nh, WALL_M
            if dx == -1:
                pts = [(x, -(y + 1), z0), (x, -y, z0), (x, -y, z1), (x, -(y + 1), z1)]
            elif dx == 1:
                pts = [(x + 1, -y, z0), (x + 1, -(y + 1), z0), (x + 1, -(y + 1), z1), (x + 1, -y, z1)]
            elif dy == -1:
                pts = [(x, -y, z0), (x + 1, -y, z0), (x + 1, -y, z1), (x, -y, z1)]
            else:
                pts = [(x + 1, -(y + 1), z0), (x, -(y + 1), z0), (x, -(y + 1), z1), (x + 1, -(y + 1), z1)]
            bottom = _shade(L, 0.72)
            top = _shade(L, 1.0)
            vmax = (z1 - z0) / 1.5
            vmin = z0 / 1.5
            m.quad(pts, [bottom, bottom, top, top], ((0, vmin), (1, vmin), (1, vmax), (0, vmax)))

    def _low_block(self, x, y, t):
        tex = T_TEX[t]
        h = T_H[t] * ZS
        L = 0.0
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            L = max(L, self._light(x + dx, y + dy))
        L = max(L, self._light(x, y))
        m = self._mesh(tex)
        shade = _shade(L)[:3]
        inset = 0.04
        if t in (STAIRS_UP, STAIRS_DOWN):
            inset = 0.0
        m.box((x + 0.5, -(y + 0.5), h / 2), (1.0 - 2 * inset, 1.0 - 2 * inset, h), shade)

    # -- doors -------------------------------------------------------------------
    def _door(self, x, y, door):
        def solid_wall(tx, ty):
            return not self._is_open(self._tile(tx, ty))

        axis = "x" if (solid_wall(x - 1, y) and solid_wall(x + 1, y)) else "y"
        pivot = NodePath("door_%d_%d" % (x, y))
        pivot.reparentTo(self.root)
        m = Mesh()
        L = _shade(self._light(x, y))[:3]
        m.box((DOOR_W / 2, 0, DOOR_H / 2), (DOOR_W, 0.06, DOOR_H), L)
        m.box((DOOR_W - 0.09, 0.045, 1.0), (0.04, 0.04, 0.04), (0.8, 0.75, 0.2))
        m.box((DOOR_W - 0.09, -0.045, 1.0), (0.04, 0.04, 0.04), (0.8, 0.75, 0.2))
        panel = m.np("panel", pivot)
        panel.setTexture(self.lib.get("door"))
        if axis == "x":
            pivot.setPos(x + 0.03, -(y + 0.5), 0)
            base_h = 0.0
        else:
            pivot.setPos(x + 0.5, -(y + 0.03), 0)
            base_h = -90.0
        pivot.setH(base_h)
        self.doors.append(dict(door=door, pivot=pivot, base_h=base_h, axis=axis, x=x, y=y))
