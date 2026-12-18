"""Procedural low-poly models built at start-up (no external files required).

Every model can be overridden by a real model file: see render/model_loader.py.
Units are metres. Y is forward, Z is up, X is right (Panda3D convention).
"""
import math

from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat, GeomVertexWriter,
                          NodePath, Point3, TransformState, Vec3)

FACE_SHADE = {"+z": 1.0, "-z": 0.42, "+x": 0.84, "-x": 0.66, "+y": 0.94, "-y": 0.72}


def _c(col):
    """Accept 0..255 or 0..1 colour tuples."""
    r, g, b = col[:3]
    if max(r, g, b) > 1.0:
        return (r / 255.0, g / 255.0, b / 255.0)
    return (r, g, b)


class Mesh:
    """Accumulates coloured, textured triangles and turns them into a GeomNode."""

    def __init__(self):
        self.verts = []
        self.tris = []

    # -- primitives ---------------------------------------------------------
    def quad(self, pts, cols, uvs=((0, 0), (1, 0), (1, 1), (0, 1))):
        base = len(self.verts)
        for p, c, uv in zip(pts, cols, uvs):
            self.verts.append((p[0], p[1], p[2], c[0], c[1], c[2], c[3] if len(c) > 3 else 1.0, uv[0], uv[1]))
        self.tris.append((base, base + 1, base + 2))
        self.tris.append((base, base + 2, base + 3))

    def box(self, center, size, color, hpr=None, pivot=None, alpha=1.0, uv=1.0):
        cx, cy, cz = center
        sx, sy, sz = size[0] / 2, size[1] / 2, size[2] / 2
        col = _c(color)
        faces = {
            "+z": [(-sx, -sy, sz), (sx, -sy, sz), (sx, sy, sz), (-sx, sy, sz)],
            "-z": [(-sx, sy, -sz), (sx, sy, -sz), (sx, -sy, -sz), (-sx, -sy, -sz)],
            "+x": [(sx, -sy, -sz), (sx, sy, -sz), (sx, sy, sz), (sx, -sy, sz)],
            "-x": [(-sx, sy, -sz), (-sx, -sy, -sz), (-sx, -sy, sz), (-sx, sy, sz)],
            "+y": [(sx, sy, -sz), (-sx, sy, -sz), (-sx, sy, sz), (sx, sy, sz)],
            "-y": [(-sx, -sy, -sz), (sx, -sy, -sz), (sx, -sy, sz), (-sx, -sy, sz)],
        }
        m = TransformState.makeHpr(Vec3(*hpr)).getMat() if hpr else None
        pv = pivot if pivot is not None else center
        for k, pts in faces.items():
            sh = FACE_SHADE[k]
            c = (col[0] * sh, col[1] * sh, col[2] * sh, alpha)
            out = []
            for (x, y, z) in pts:
                p = (cx + x, cy + y, cz + z)
                if m is not None:
                    q = m.xformPoint(Point3(p[0] - pv[0], p[1] - pv[1], p[2] - pv[2]))
                    p = (q.x + pv[0], q.y + pv[1], q.z + pv[2])
                out.append(p)
            self.quad(out, [c] * 4, ((0, 0), (uv, 0), (uv, uv), (0, uv)))

    def cyl(self, center, r, length, color, axis="y", n=10, r2=None, alpha=1.0, caps=True):
        """Cylinder (or cone frustum when r2 given) centred on `center`, along the chosen axis."""
        cx, cy, cz = center
        col = _c(color)
        r2 = r if r2 is None else r2
        h = length / 2.0

        def pt(a, rr, t):
            ca, sa = math.cos(a) * rr, math.sin(a) * rr
            if axis == "y":
                return (cx + ca, cy + t, cz + sa)
            if axis == "x":
                return (cx + t, cy + ca, cz + sa)
            return (cx + ca, cy + sa, cz + t)

        for i in range(n):
            a0, a1 = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n
            sh = 0.62 + 0.38 * (0.5 + 0.5 * math.cos((a0 + a1) / 2 - 0.9))
            c = (col[0] * sh, col[1] * sh, col[2] * sh, alpha)
            self.quad([pt(a0, r, -h), pt(a1, r, -h), pt(a1, r2, h), pt(a0, r2, h)], [c] * 4)
            if caps:
                cc = (col[0] * 0.8, col[1] * 0.8, col[2] * 0.8, alpha)
                self.quad([pt(a0, r2, h), pt(a1, r2, h), pt(a1, 0, h), pt(a0, 0, h)], [cc] * 4)

    # -- output -------------------------------------------------------------
    def build(self, name="mesh"):
        vdata = GeomVertexData(name, GeomVertexFormat.getV3c4t2(), Geom.UH_static)
        vdata.setNumRows(len(self.verts))
        vw = GeomVertexWriter(vdata, "vertex")
        cw = GeomVertexWriter(vdata, "color")
        tw = GeomVertexWriter(vdata, "texcoord")
        for v in self.verts:
            vw.addData3f(v[0], v[1], v[2])
            cw.addData4f(v[3], v[4], v[5], v[6])
            tw.addData2f(v[7], v[8])
        prim = GeomTriangles(Geom.UH_static)
        for a, b, c in self.tris:
            prim.addVertices(a, b, c)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        return node

    def np(self, name="mesh", parent=None):
        n = NodePath(self.build(name))
        n.setTwoSided(True)
        if parent is not None:
            n.reparentTo(parent)
        return n


# ======================================================================== weapons
SKIN = (206, 166, 132)
METAL = (38, 40, 44)
DARK = (24, 25, 28)
POLY = (30, 32, 34)
WOOD = (112, 72, 38)
TAN = (150, 130, 96)


def _rifle(m, ak=False, carbine=True, scope=False):
    """Grip at the origin, barrel along +Y."""
    body = POLY if not ak else METAL
    furn = (34, 36, 38) if not ak else WOOD
    m.box((0, 0.10, 0.035), (0.05, 0.30, 0.075), body)                      # receiver
    m.box((0, 0.17, 0.082), (0.03, 0.22, 0.016), METAL)                     # top rail / cover
    m.box((0, 0.37, 0.018), (0.055, 0.22, 0.058), furn)                     # handguard
    m.cyl((0, 0.58, 0.04), 0.011, 0.26, DARK, "y", 8)                       # barrel
    m.cyl((0, 0.73, 0.04), 0.016, 0.05, DARK, "y", 8)                       # muzzle brake
    m.box((0, 0.66, 0.075), (0.012, 0.012, 0.045), DARK)                    # front sight
    m.box((0, -0.04, 0.095), (0.012, 0.012, 0.035), DARK)                   # rear sight
    m.box((0, -0.18, 0.015), (0.045, 0.22, 0.075), furn if ak else POLY)    # stock
    m.box((0, -0.30, 0.0), (0.05, 0.03, 0.10), DARK)                        # butt pad
    m.box((0, -0.005, -0.075), (0.032, 0.045, 0.10), furn if ak else POLY)  # pistol grip
    if ak:
        m.box((0, 0.12, -0.09), (0.035, 0.07, 0.15), METAL, hpr=(0, 0, 0))    # magazine
        m.box((0, 0.145, -0.17), (0.035, 0.06, 0.07), METAL)
    else:
        m.box((0, 0.11, -0.085), (0.03, 0.065, 0.14), (26, 27, 30))
    m.box((0.0, 0.07, 0.085), (0.02, 0.04, 0.012), DARK)
    if scope:
        m.cyl((0, 0.14, 0.115), 0.026, 0.22, DARK, "y", 10)
        m.cyl((0, 0.26, 0.115), 0.034, 0.05, DARK, "y", 10)
        m.cyl((0, 0.02, 0.115), 0.030, 0.04, DARK, "y", 10)
        m.box((0, 0.1, 0.085), (0.02, 0.04, 0.03), DARK)
    return m


def _build_gun(wid):
    m = Mesh()
    info = dict(muzzle=(0, 0.78, 0.04), hip=(0.17, 0.50, -0.15), ads=(0.0, 0.38, -0.102), sight=0.097)
    if wid == "M4":
        _rifle(m)
    elif wid == "AK":
        _rifle(m, ak=True)
        m.cyl((0, 0.52, 0.065), 0.009, 0.2, METAL, "y", 6)           # gas tube
    elif wid == "MP5":
        m.box((0, 0.08, 0.035), (0.05, 0.26, 0.07), POLY)
        m.box((0, 0.28, 0.025), (0.052, 0.14, 0.06), POLY)
        m.cyl((0, 0.42, 0.04), 0.012, 0.18, DARK, "y", 8)
        m.box((0, -0.12, 0.02), (0.02, 0.2, 0.03), DARK)
        m.box((0, -0.24, 0.0), (0.045, 0.05, 0.09), POLY)
        m.box((0, -0.005, -0.07), (0.03, 0.045, 0.10), POLY)
        m.box((0, 0.10, -0.12), (0.03, 0.045, 0.19), POLY)
        m.box((0, 0.46, 0.07), (0.012, 0.012, 0.035), DARK)
        m.box((0, 0.0, 0.085), (0.02, 0.03, 0.02), DARK)
        info.update(muzzle=(0, 0.52, 0.04), sight=0.092, ads=(0.0, 0.38, -0.097))
    elif wid == "SHOTGUN":
        m.box((0, 0.05, 0.03), (0.055, 0.26, 0.075), METAL)
        m.cyl((0, 0.44, 0.045), 0.016, 0.62, DARK, "y", 10)
        m.cyl((0, 0.42, 0.012), 0.020, 0.30, DARK, "y", 10)           # magazine tube
        m.box((0, 0.36, -0.015), (0.06, 0.2, 0.05), WOOD)             # pump
        m.box((0, -0.15, 0.0), (0.05, 0.28, 0.085), WOOD)
        m.box((0, -0.005, -0.07), (0.035, 0.045, 0.1), WOOD)
        m.box((0, 0.74, 0.075), (0.012, 0.012, 0.03), DARK)
        info.update(muzzle=(0, 0.76, 0.045), sight=0.075, ads=(0.0, 0.38, -0.080))
    elif wid == "PISTOL":
        m.box((0, 0.06, 0.03), (0.032, 0.20, 0.04), METAL)            # slide
        m.box((0, 0.03, -0.005), (0.03, 0.16, 0.03), DARK)            # frame
        m.box((0, -0.03, -0.07), (0.03, 0.045, 0.12), POLY, hpr=(0, -10, 0))
        m.cyl((0, 0.17, 0.03), 0.009, 0.05, DARK, "y", 8)
        m.box((0, 0.15, 0.056), (0.008, 0.012, 0.012), DARK)
        m.box((0, -0.03, 0.056), (0.016, 0.012, 0.012), DARK)
        info.update(muzzle=(0, 0.2, 0.03), hip=(0.14, 0.44, -0.11), ads=(0.0, 0.36, -0.061), sight=0.056)
    elif wid == "SNIPER":
        m.box((0, 0.05, 0.03), (0.05, 0.30, 0.075), (46, 52, 40))
        m.cyl((0, 0.55, 0.04), 0.014, 0.62, DARK, "y", 10)
        m.cyl((0, 0.88, 0.04), 0.02, 0.06, DARK, "y", 10)
        m.box((0, 0.35, 0.0), (0.05, 0.3, 0.05), (46, 52, 40))
        m.box((0, -0.19, 0.0), (0.05, 0.3, 0.09), (46, 52, 40))
        m.box((0, -0.005, -0.075), (0.032, 0.045, 0.10), (46, 52, 40))
        m.box((0, 0.1, -0.07), (0.03, 0.05, 0.10), DARK)
        m.cyl((0, 0.10, 0.108), 0.028, 0.30, DARK, "y", 12)          # scope tube
        m.cyl((0, 0.27, 0.108), 0.04, 0.08, DARK, "y", 12)
        m.cyl((0, -0.06, 0.108), 0.034, 0.06, DARK, "y", 12)
        m.box((0, 0.05, 0.075), (0.02, 0.04, 0.03), DARK)
        m.box((0, 0.2, 0.075), (0.02, 0.04, 0.03), DARK)
        m.cyl((0.04, 0.35, -0.04), 0.006, 0.2, DARK, "z", 6)         # bipod leg
        info.update(muzzle=(0, 0.92, 0.04), sight=0.108, ads=(0.0, 0.38, -0.113))
    return m, info


def build_weapon(wid):
    """Returns (NodePath, info). The origin is the pistol grip."""
    mesh, info = _build_gun(wid)
    root = NodePath("gun_" + wid)
    mesh.np("body", root)
    return root, info


def build_knife():
    m = Mesh()
    m.box((0, 0.10, 0), (0.012, 0.20, 0.03), (176, 180, 186))
    m.box((0, 0.22, 0.004), (0.008, 0.06, 0.02), (190, 194, 200), hpr=(0, 0, 0))
    m.box((0, -0.04, 0), (0.026, 0.11, 0.032), (30, 30, 32))
    m.box((0, 0.0, 0), (0.014, 0.012, 0.07), (60, 60, 64))
    root = NodePath("knife")
    m.np("knife", root)
    return root


def build_hands(two_hand=True):
    """First-person arms/gloves relative to the weapon grip origin."""
    m = Mesh()
    glove, sleeve = (30, 32, 34), (78, 86, 64)
    m.box((0.0, -0.02, -0.075), (0.052, 0.07, 0.08), glove)                        # right hand on grip
    m.box((0.05, -0.26, -0.20), (0.075, 0.42, 0.08), sleeve, hpr=(0, 22, -8))      # right forearm
    if two_hand:
        m.box((-0.005, 0.33, -0.012), (0.07, 0.10, 0.06), glove)                   # left hand on handguard
        m.box((-0.10, 0.04, -0.17), (0.075, 0.55, 0.075), sleeve, hpr=(-8, 18, 14))  # left forearm
    root = NodePath("hands")
    m.np("hands", root)
    return root


# ======================================================================== humanoids
HEAD_Z = 1.64


def _hat(m, kind, col):
    if kind == "helmet":
        m.box((0, 0, HEAD_Z + 0.10), (0.27, 0.30, 0.13), col)
        m.box((0, 0.0, HEAD_Z + 0.05), (0.29, 0.32, 0.04), tuple(c * 0.8 for c in col))
    elif kind == "visor":
        m.box((0, 0, HEAD_Z + 0.09), (0.28, 0.31, 0.16), col)
        m.box((0, 0.145, HEAD_Z + 0.02), (0.22, 0.03, 0.07), (160, 40, 40))
    elif kind == "boonie":
        m.cyl((0, 0, HEAD_Z + 0.10), 0.19, 0.03, col, "z", 12)
        m.cyl((0, 0, HEAD_Z + 0.13), 0.12, 0.06, col, "z", 12)
    elif kind == "cap":
        m.box((0, -0.01, HEAD_Z + 0.10), (0.25, 0.27, 0.08), col)
        m.box((0, 0.16, HEAD_Z + 0.07), (0.20, 0.09, 0.02), tuple(c * 0.7 for c in col))
    elif kind == "beret":
        m.cyl((0.02, -0.01, HEAD_Z + 0.11), 0.16, 0.05, col, "z", 12)
    else:  # hair
        m.box((0, -0.01, HEAD_Z + 0.095), (0.23, 0.25, 0.08), col)


_HUMANOID_CACHE = {}


def _style_key(style):
    return tuple(sorted((k, tuple(v) if isinstance(v, (list, tuple)) else v) for k, v in (style or {}).items()))


def humanoid_geoms(kind, style=None):
    """GeomNodes for each body part, built once per (kind, style) and instanced by every actor of that look."""
    key = (kind, _style_key(style))
    g = _HUMANOID_CACHE.get(key)
    if g is None:
        m = build_humanoid_meshes(kind, style)
        g = {"soldier": m["soldier"]}
        for part in ("torso", "arm", "leg", "gun"):
            g[part] = m[part].build(part)
        _HUMANOID_CACHE[key] = g
    return g


def build_humanoid_meshes(kind, style=None):
    """Return dict of Mesh objects with each limb built around its joint pivot.
    `style` optionally overrides the palette (uni, pants, helmet, vest, hat) - used for faction/era looks."""
    from render.proc_assets import PAL
    p = dict(PAL[kind])
    if style:
        for k, v in style.items():
            if k in ("helmet", "hat") and kind in ("commander", "heavy", "sniper"):
                continue            # keep the headgear that identifies special classes
            p[k] = tuple(v) if isinstance(v, (list, tuple)) else v
    uni, vest, pants, hat_col = p["uni"], p["vest"], p["pants"], p["helmet"]
    boots = (30, 26, 24)
    soldier = kind not in ("civilian", "hostage")

    torso = Mesh()
    torso.box((0, 0, 1.18), (0.40, 0.22, 0.58), uni)
    torso.box((0, 0, 0.92), (0.38, 0.22, 0.12), pants)
    if soldier:
        torso.box((0, 0.015, 1.22), (0.42, 0.25, 0.40), vest)
        for sx in (-0.09, 0.0, 0.09):
            torso.box((sx, 0.14, 1.10), (0.07, 0.04, 0.10), tuple(c * 0.7 for c in vest))
        if kind == "heavy":
            torso.box((0, 0, 1.38), (0.52, 0.28, 0.16), vest)
            torso.box((0, 0.0, 1.20), (0.46, 0.27, 0.34), tuple(min(255, c + 12) for c in vest))
        if kind == "commander":
            torso.box((0.14, 0.13, 1.36), (0.05, 0.02, 0.05), (210, 170, 40))
    torso.box((0, 0, 1.51), (0.10, 0.10, 0.06), SKIN)                                    # neck
    torso.box((0, 0, HEAD_Z), (0.20, 0.22, 0.23), SKIN)                                   # head
    torso.box((0, 0.10, HEAD_Z + 0.02), (0.15, 0.04, 0.03), (40, 30, 28))                 # brow shadow
    torso.box((-0.045, 0.111, HEAD_Z - 0.01), (0.03, 0.01, 0.03), (20, 20, 24))           # eyes
    torso.box((0.045, 0.111, HEAD_Z - 0.01), (0.03, 0.01, 0.03), (20, 20, 24))
    if kind == "hostage":
        torso.box((0, 0.105, HEAD_Z + 0.01), (0.21, 0.03, 0.06), (14, 14, 16))            # blindfold
    _hat(torso, p["hat"], hat_col)
    if kind == "sniper":
        torso.box((0, -0.15, 1.2), (0.3, 0.1, 0.45), (70, 88, 52))                          # camo cloak

    def limb(w, d, h, col, hand=True, sleeve_col=None):
        m = Mesh()
        m.box((0, 0, -h / 2), (w, d, h), col)
        if hand:
            m.box((0, 0, -h - 0.03), (w * 0.9, d * 0.9, 0.08), SKIN if not soldier else (30, 32, 34))
        return m

    arm = limb(0.10, 0.11, 0.52, uni)
    leg = Mesh()
    leg.box((0, 0, -0.43), (0.16, 0.17, 0.86), pants)
    leg.box((0, 0.035, -0.86), (0.17, 0.26, 0.09), boots)
    if soldier:
        leg.box((0, 0.09, -0.3), (0.17, 0.05, 0.17), tuple(c * 0.85 for c in pants))
    gun = Mesh()
    if soldier:
        _rifle(gun, ak=(kind in ("guard", "rifleman")), scope=(kind == "sniper"))
    return dict(torso=torso, arm=arm, leg=leg, gun=gun, soldier=soldier)


# ======================================================================== props / items
_ITEM_CACHE = {}


def build_item(kind):
    """Item model (geometry cached per kind and instanced)."""
    node = _ITEM_CACHE.get(kind)
    if node is None:
        node = _ITEM_CACHE[kind] = _build_item_node(kind)
    root = NodePath("item_" + kind)
    root.attachNewNode(node).setTwoSided(True)
    return root


def _build_item_node(kind):
    m = Mesh()
    if kind == "medkit":
        m.box((0, 0, 0.09), (0.34, 0.22, 0.18), (232, 232, 232))
        m.box((0, 0.111, 0.09), (0.18, 0.01, 0.05), (200, 28, 28))
        m.box((0, 0.112, 0.09), (0.05, 0.01, 0.15), (200, 28, 28))
        m.box((0, 0, 0.19), (0.12, 0.04, 0.03), (150, 150, 150))
    elif kind == "ammo":
        m.box((0, 0, 0.10), (0.36, 0.20, 0.20), (84, 92, 50))
        m.box((0, 0.101, 0.12), (0.26, 0.01, 0.03), (205, 175, 62))
        m.box((0, 0.101, 0.06), (0.26, 0.01, 0.03), (205, 175, 62))
        m.box((0, 0, 0.205), (0.1, 0.05, 0.02), (60, 66, 36))
    elif kind == "vest":
        m.box((0, 0, 0.12), (0.32, 0.12, 0.24), (40, 48, 60))
        m.box((0, 0.062, 0.14), (0.22, 0.01, 0.10), (84, 94, 114))
    elif kind == "intel":
        m.box((0, 0, 0.05), (0.32, 0.24, 0.07), (28, 30, 34))
        m.box((0, -0.12, 0.17), (0.32, 0.03, 0.22), (28, 30, 34), hpr=(0, -15, 0))
        m.box((0, -0.105, 0.17), (0.28, 0.012, 0.18), (110, 190, 250), hpr=(0, -15, 0))
    elif kind == "terminal":
        m.box((0, 0, 0.45), (0.5, 0.4, 0.9), (30, 32, 36))
        m.box((0, 0.201, 0.62), (0.40, 0.01, 0.34), (40, 205, 96))
        m.box((0, 0.201, 0.30), (0.40, 0.01, 0.12), (20, 22, 26))
        for i in range(4):
            m.box((-0.12 + i * 0.08, 0.205, 0.34), (0.04, 0.01, 0.04), (70, 120, 220))
    return m.build("item")


def build_grenade(kind):
    col = {"flash": (225, 225, 150), "smoke": (150, 155, 160), "frag": (70, 84, 58)}[kind]
    m = Mesh()
    m.cyl((0, 0, 0.0), 0.04, 0.10, col, "z", 10)
    m.box((0, 0, 0.065), (0.03, 0.03, 0.03), (60, 60, 60))
    m.box((0.03, 0, 0.07), (0.04, 0.01, 0.01), (180, 180, 180))
    root = NodePath("gren_" + kind)
    m.np("g", root)
    return root


def build_charge():
    m = Mesh()
    m.box((0, 0, 0), (0.22, 0.08, 0.16), (70, 70, 58))
    m.box((0, 0.045, 0.02), (0.16, 0.01, 0.03), (230, 200, 40))
    root = NodePath("charge")
    m.np("c", root)
    led = Mesh()
    led.box((0.07, 0.05, -0.03), (0.03, 0.02, 0.03), (255, 40, 40))
    ln = led.np("led", root)
    return root, ln
