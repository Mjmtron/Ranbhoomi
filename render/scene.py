"""SceneRenderer: draws a simulation `World` with Panda3D."""
import math
import random

import numpy as np
from panda3d.core import (Camera, Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat, GeomVertexData,
                          GeomVertexFormat, NodePath, OmniBoundingVolume, PerspectiveLens, TransparencyAttrib,
                          Vec4)

from render.actors import Humanoid
from render.level_mesh import FloorGeometry
from render.models import (Mesh, build_charge, build_grenade, build_hands, build_item, build_knife, build_weapon)
from render.model_loader import ModelOverrides
from render.shaders import make_shader
from render.textures import TextureLibrary
from sim.settings import ZS
from sim.weapons import ORDER

MAXP = 640


def _lerp(a, b, t):
    return a + (b - a) * t


class ParticleBatch:
    """All billboarded particles of the scene in one dynamically rewritten Geom."""

    def __init__(self, parent, tex):
        fmt_arr = GeomVertexArrayFormat()
        fmt_arr.addColumn("vertex", 3, Geom.NT_float32, Geom.C_point)
        fmt_arr.addColumn("color", 4, Geom.NT_float32, Geom.C_color)
        fmt_arr.addColumn("texcoord", 2, Geom.NT_float32, Geom.C_texcoord)
        fmt = GeomVertexFormat()
        fmt.addArray(fmt_arr)
        fmt = GeomVertexFormat.registerFormat(fmt)
        self.vdata = GeomVertexData("particles", fmt, Geom.UH_dynamic)
        self.vdata.setNumRows(MAXP * 4)
        prim = GeomTriangles(Geom.UH_static)
        for i in range(MAXP):
            b = i * 4
            prim.addVertices(b, b + 1, b + 2)
            prim.addVertices(b, b + 2, b + 3)
        geom = Geom(self.vdata)
        geom.addPrimitive(prim)
        node = GeomNode("particles")
        node.addGeom(geom)
        node.setBounds(OmniBoundingVolume())
        node.setFinal(True)
        self.np = parent.attachNewNode(node)
        self.np.setTexture(tex)
        self.np.setTransparency(TransparencyAttrib.M_alpha)
        self.np.setDepthWrite(False)
        self.np.setTwoSided(True)
        self.np.setBin("fixed", 30)
        self.uv = np.tile(np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32), (MAXP, 1))
        self.buf = np.zeros((MAXP * 4, 9), np.float32)
        self.buf[:, 7:9] = self.uv

    def update(self, parts, right, up):
        n = min(len(parts), MAXP)
        buf = self.buf
        buf[:, 0:7] = 0.0
        if n:
            P = np.empty((n, 3), np.float32)
            S = np.empty(n, np.float32)
            C = np.empty((n, 4), np.float32)
            for i in range(n):
                p = parts[i]
                P[i] = (p.x, -p.y, p.z * ZS)
                if p.kind == "hole":
                    S[i] = 0.035
                    C[i] = (0.05, 0.05, 0.05, 0.85 if p.life > 1.0 else p.life)
                else:
                    fade = max(0.0, min(1.0, p.life / p.max * 1.6))
                    big = 1.0 + (1.0 - p.life / p.max) * (1.6 if p.kind in ("dust", "fire") else 0.2)
                    S[i] = max(0.02, p.size * 1.1 * big)
                    a = fade * (0.55 if p.kind == "dust" else 0.95)
                    C[i] = (p.color[0] / 255.0, p.color[1] / 255.0, p.color[2] / 255.0, a)
            R = np.asarray(right, np.float32)[None, :] * S[:, None]
            U = np.asarray(up, np.float32)[None, :] * S[:, None]
            corners = np.stack([P - R - U, P + R - U, P + R + U, P - R + U], axis=1)   # (n, 4, 3)
            buf[:n * 4, 0:3] = corners.reshape(-1, 3)
            buf[:n * 4, 3:7] = np.repeat(C, 4, axis=0)
        handle = self.vdata.modifyArray(0).modifyHandle()
        handle.copyDataFrom(buf.tobytes())


class SceneRenderer:
    def __init__(self, base, cfg):
        self.base, self.cfg = base, cfg
        self.lib = TextureLibrary()
        self.shader = make_shader()
        self.roots = []
        self.main_root = base.render
        self._setup_root(base.render)
        self.dyn = base.render.attachNewNode("dynamic")
        self.floor_geo = {}
        self.cur_floor = None
        self.cur_geo = None
        self.actors = {}
        self.item_nodes = {}
        self.gren_nodes = {}
        self.charge_nodes = {}
        self.smoke_nodes = {}
        self.t = 0.0
        self._puff_geom = None
        self.light_v = Vec4(0, 0, 1.15, 0)
        self.fog_v = Vec4(0.02, 0.025, 0.04, 0.03)
        self.misc_v = Vec4(0, 0, 0, 0)
        self.smoke_amt = 0.0
        self.particles = ParticleBatch(self.dyn, self.lib.puff)
        self.overrides = ModelOverrides(base)
        base.disableMouse()
        base.camLens.setNearFar(0.04, 140)
        self._setup_viewmodel()
        self._apply_uniforms()
        self.item_proto = {}

    # ------------------------------------------------------------------ setup
    def _setup_root(self, root):
        root.setShader(self.shader)
        root.setTexture(self.lib.white)
        self.roots.append(root)

    def _apply_uniforms(self):
        for r in self.roots:
            r.setShaderInput("u_light", self.light_v)
            r.setShaderInput("u_fog", self.fog_v)
            r.setShaderInput("u_misc", self.misc_v)

    def _setup_viewmodel(self):
        base = self.base
        self.vm_root = NodePath("vm_root")
        self._setup_root(self.vm_root)
        cam = Camera("vm_cam")
        lens = PerspectiveLens()
        lens.setNearFar(0.02, 6.0)
        lens.setFov(62)
        cam.setLens(lens)
        self.vm_lens = lens
        self.vm_cam = self.vm_root.attachNewNode(cam)
        dr = base.win.makeDisplayRegion()
        dr.setSort(5)       # above the world (0), below the 2D HUD overlay (render2d = 10)
        dr.setClearDepthActive(True)
        dr.setCamera(self.vm_cam)
        self.vm_dr = dr
        self.guns = {}
        self.gun_info = {}
        for wid in ORDER:
            node = self.overrides.weapon(wid)
            if node is None:
                node, info = build_weapon(wid)
            else:
                _, info = build_weapon(wid)
            hands = build_hands(two_hand=(wid != "PISTOL"))
            hands.reparentTo(node)
            node.reparentTo(self.vm_root)
            node.hide()
            self.guns[wid] = node
            self.gun_info[wid] = info
            fm = Mesh()
            fm.quad([(-0.5, 0, -0.5), (0.5, 0, -0.5), (0.5, 0, 0.5), (-0.5, 0, 0.5)], [(1, 0.92, 0.6, 1)] * 4)
            flash = fm.np("muzzle", node)
            flash.setTexture(self.lib.flash)
            flash.setTransparency(TransparencyAttrib.M_alpha)
            flash.setPos(*info["muzzle"])
            flash.setScale(0.22)
            flash.setBillboardPointEye()
            flash.hide()
            node.setPythonTag("flash", flash)
        self.knife = build_knife()
        build_hands(two_hand=False).reparentTo(self.knife)
        self.knife.reparentTo(self.vm_root)
        self.knife.hide()
        self.vm_hidden = False

    def set_aspect(self, aspect):
        self.vm_lens.setAspectRatio(aspect)

    # ------------------------------------------------------------------ floors
    def prebuild(self, w):
        """Build every floor's geometry and every actor model up front (at mission load) so that taking stairs or
        meeting a new enemy type never causes a frame hitch during play."""
        for f in w.floors:
            if id(f) not in self.floor_geo:
                self.floor_geo[id(f)] = FloorGeometry(f, self.lib)
        style = w.level.cfg.get("enemy_style")
        from render.models import humanoid_geoms
        for kind in ("rifleman", "heavy", "sniper", "guard", "commander"):
            humanoid_geoms(kind, style)
        for kind in ("civilian", "hostage"):
            humanoid_geoms(kind, None)
        for kind in ("medkit", "ammo", "vest", "intel", "terminal"):
            build_item(kind)

    def _enter_floor(self, f, w):
        self.cur_floor = f
        key = id(f)
        geo = self.floor_geo.get(key)
        if geo is None:
            geo = self.floor_geo[key] = FloorGeometry(f, self.lib)
        if self.cur_geo is not None:
            self.cur_geo.root.detachNode()
        geo.root.reparentTo(self.base.render)
        self.cur_geo = geo
        for d in list(self.actors.values()):
            d.destroy()
        self.actors.clear()
        for d in list(self.item_nodes.values()):
            d.removeNode()
        self.item_nodes.clear()
        for d in list(self.gren_nodes.values()):
            d.removeNode()
        self.gren_nodes.clear()
        for d in list(self.charge_nodes.values()):
            d[0].removeNode()
        self.charge_nodes.clear()
        for d in list(self.smoke_nodes.values()):
            d[0].removeNode()
        self.smoke_nodes.clear()
        night = f.void_tex == "void_night"
        indoors_dark = not any(not o for row in f.outdoor for o in row[:1]) and False
        if night:
            self.fog_v = Vec4(0.012, 0.016, 0.03, 0.040)
        else:
            self.fog_v = Vec4(0.50, 0.57, 0.66, 0.018)
        self.base.setBackgroundColor(self.fog_v[0], self.fog_v[1], self.fog_v[2], 1)
        self._apply_uniforms()
        # upload geometry/textures/shaders to the GPU now instead of stuttering on the first visible frame
        self.base.render.prepareScene(self.base.win.getGsg())

    # ------------------------------------------------------------------ frame
    def update(self, w, dt, t, menu=False):
        self.t = t
        f = w.f
        if f is not self.cur_floor:
            self._enter_floor(f, w)
        p = w.player
        self._camera(w, p, dt, t)
        self._doors(f)
        self._actors(w, f, dt)
        self._items(f, t)
        self._projectiles(f, t)
        self._smokes(f, t, dt)
        cam = self.base.camera
        q = cam.getQuat(self.base.render)
        self.particles.update(f.particles, q.getRight(), q.getUp())
        self._lights(w, p, f, dt)
        if not menu:
            self._viewmodel(w, p, dt, t)
        else:
            self.vm_dr.setActive(False)

    def _camera(self, w, p, dt, t):
        cam = self.base.camera
        sh = w.shake
        jx = random.uniform(-1, 1) * sh * 0.012
        jz = random.uniform(-1, 1) * sh * 0.012
        cam.setPos(p.ex + jx, -p.ey, p.eye * ZS + jz)
        h = -math.degrees(p.angle) - 90.0
        pitch = math.degrees(math.atan(p.pitch + p.kick))
        roll = p.lean * 7.0
        cam.setHpr(h + random.uniform(-1, 1) * sh * 0.8, pitch + random.uniform(-1, 1) * sh * 0.8, roll)
        plane = math.tan(math.radians(self.cfg.fov) * 0.5) / p.zoom
        fov = math.degrees(2 * math.atan(plane))
        if abs(self.base.camLens.getHfov() - fov) > 0.02:
            self.base.camLens.setFov(fov)

    def _doors(self, f):
        if self.cur_geo is None:
            return
        for d in self.cur_geo.doors:
            door = d["door"]
            gone = door.destroyed or (door.x, door.y) not in f.doors
            if gone:
                d["pivot"].hide()
                continue
            d["pivot"].show()
            d["pivot"].setH(d["base_h"] + door.open * 100.0)

    def _light_at(self, f, x, y):
        ix, iy = int(x), int(y)
        if 0 <= ix < f.w and 0 <= iy < f.h:
            return f.light[iy][ix]
        return 0.2

    def _actors(self, w, f, dt):
        live = set()
        style = w.level.cfg.get("enemy_style")
        for e in f.enemies:
            key = id(e)
            live.add(key)
            h = self.actors.get(key)
            if h is None:
                h = self.actors[key] = Humanoid(e.etype, self.lib, self.dyn, style)
            h.update(e, self._light_at(f, e.x, e.y), dt, True)
        for c in f.civs:
            key = id(c)
            live.add(key)
            h = self.actors.get(key)
            if h is None:
                h = self.actors[key] = Humanoid("hostage" if c.hostage else "civilian", self.lib, self.dyn)
            h.update(c, self._light_at(f, c.x, c.y), dt, False)
        for key in list(self.actors):
            if key not in live:
                self.actors.pop(key).destroy()

    def _items(self, f, t):
        live = set()
        for it in f.items:
            key = id(it)
            live.add(key)
            n = self.item_nodes.get(key)
            if n is None:
                n = self.overrides.item(it.kind) or build_item(it.kind)
                n.reparentTo(self.dyn)
                n.setPos(it.x, -it.y, 0.0)
                n.setH(random.uniform(0, 360))
                self.item_nodes[key] = n
            if it.used:
                n.hide()
            else:
                n.show()
                L = self._light_at(f, it.x, it.y)
                v = max(0.35, min(1.2, 0.3 + L))
                n.setColorScale(v, v, v, 1)
                if it.kind in ("medkit", "ammo", "vest"):
                    n.setZ(0.04 + 0.025 * math.sin(t * 2.0 + it.x))
                    n.setH(n.getH() + 0.4)
        for key in list(self.item_nodes):
            if key not in live:
                self.item_nodes.pop(key).removeNode()

    def _projectiles(self, f, t):
        live = set()
        for g in f.projectiles:
            key = id(g)
            live.add(key)
            n = self.gren_nodes.get(key)
            if n is None:
                n = build_grenade(g.kind)
                n.reparentTo(self.dyn)
                self.gren_nodes[key] = n
            n.setPos(g.x, -g.y, max(0.04, g.z * ZS))
            n.setHpr(t * 400 % 360, t * 250 % 360, 0)
        for key in list(self.gren_nodes):
            if key not in live:
                self.gren_nodes.pop(key).removeNode()
        livec = set()
        for c in f.charges:
            key = id(c)
            livec.add(key)
            ent = self.charge_nodes.get(key)
            if ent is None:
                n, led = build_charge()
                n.reparentTo(self.dyn)
                n.setPos(c.x, -c.y, 1.0)
                ent = self.charge_nodes[key] = (n, led)
            on = (int(c.t * 6) % 2) == 0
            if on:
                ent[1].show()
            else:
                ent[1].hide()
        for key in list(self.charge_nodes):
            if key not in livec:
                self.charge_nodes.pop(key)[0].removeNode()

    def _smokes(self, f, t, dt):
        live = set()
        for s in f.smokes:
            key = id(s)
            live.add(key)
            ent = self.smoke_nodes.get(key)
            if ent is None:
                root = self.dyn.attachNewNode("smoke")
                cards = []
                rnd = random.Random(key)
                if self._puff_geom is None:
                    m = Mesh()
                    m.quad([(-0.5, 0, -0.5), (0.5, 0, -0.5), (0.5, 0, 0.5), (-0.5, 0, 0.5)], [(1, 1, 1, 1)] * 4)
                    self._puff_geom = m.build("puff")
                for i in range(12):
                    c = root.attachNewNode(self._puff_geom)
                    c.setTexture(self.lib.puff)
                    c.setTransparency(TransparencyAttrib.M_alpha)
                    c.setDepthWrite(False)
                    c.setBillboardPointEye()
                    off = (rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0.0, 1.0))
                    cards.append((c, off, rnd.uniform(0.9, 1.4)))
                ent = self.smoke_nodes[key] = (root, cards)
            root, cards = ent
            root.setPos(s.x, -s.y, 0.0)
            fade = max(0.0, min(1.0, s.life / 4.0))
            for c, off, sz in cards:
                c.setPos(off[0] * s.r * 0.6, off[1] * s.r * 0.6, 0.3 + off[2] * 1.9)
                c.setScale(max(0.2, s.r * 1.25 * sz))
                c.setColorScale(0.68, 0.70, 0.72, 0.5 * fade)
        for key in list(self.smoke_nodes):
            if key not in live:
                self.smoke_nodes.pop(key)[0].removeNode()

    # ------------------------------------------------------------------ lighting
    def _lights(self, w, p, f, dt):
        flash = 1.0 if p.flashlight else 0.0
        muzzle = min(1.0, p.muzzle_t / 0.05) if p.muzzle_t > 0 else 0.0
        mult = 1.18
        room = f.room_at(p.x, p.y)
        if room is not None and room.flicker:
            a = math.sin(self.t * 7.3 + room.idx * 2) * math.sin(self.t * 3.1 + room.idx)
            mult *= 0.18 if a > 0.8 else (0.82 + 0.18 * math.sin(self.t * 20 + room.idx))
        target = 0.78 if w.in_smoke else 0.0
        self.smoke_amt += (target - self.smoke_amt) * min(1.0, dt * 4)
        self.light_v = Vec4(flash, muzzle, mult, self.smoke_amt)
        for r in self.roots:
            r.setShaderInput("u_light", self.light_v)

    # ------------------------------------------------------------------ viewmodel
    def _viewmodel(self, w, p, dt, t):
        self.vm_dr.setActive(True)
        wid = p.ws.id
        ads = p.ads_t
        scoped = wid == "SNIPER" and ads > 0.6
        for k, n in self.guns.items():
            if k != wid or not p.alive or scoped or p.knife_t > 0:
                n.hide()
        self.knife.hide()
        if not p.alive or scoped:
            return
        if p.knife_t > 0:
            k = 1.0 - min(1.0, p.knife_t / 0.35)
            self.knife.show()
            self.knife.setPos(0.18 - 0.30 * math.sin(k * math.pi), 0.35 + 0.25 * math.sin(k * math.pi), -0.2 + 0.12 * k)
            self.knife.setHpr(-20 + 70 * k, 10 - 40 * math.sin(k * math.pi), -30)
            self.knife.setScale(0.8)
            return
        node = self.guns[wid]
        info = self.gun_info[wid]
        node.show()
        hip, adsp = info["hip"], info["ads"]
        pos = [_lerp(hip[i], adsp[i], ads) for i in range(3)]
        sp = min(1.0, p.speed / 3.0) * (1.0 - ads * 0.7)
        bx = math.sin(p.bob_t * 0.5) * 0.012 * sp
        bz = abs(math.sin(p.bob_t * 0.5)) * 0.012 * sp
        pos[0] += bx
        pos[2] += bz
        pos[1] -= p.kickback * 0.07
        pos[2] += p.kickback * 0.012
        h = p.lean * -2.0
        pitch = p.recoil * 0.6 * (1.0 - ads * 0.5)
        roll = 0.0
        if p.sprint:
            pos[0] += 0.07
            pos[2] -= 0.06
            h, pitch, roll = 18, -6, -14
        if p.reload_t > 0:
            r = p.reload_t / max(0.1, p.ws.data["reload"])
            dip = math.sin(min(1.0, r) * math.pi)
            pos[2] -= 0.16 * dip
            pos[0] += 0.03 * dip
            pitch -= 26 * dip
            roll += 20 * dip
        if p.switch_t > 0:
            s = 1.0 - p.switch_t / 0.55
            pos[2] -= 0.28 * math.sin(max(0.0, min(1.0, s)) * math.pi)
        if p.prone > 0.5 or p.slide_t > 0:
            pos[2] -= 0.02
        node.setPos(*pos)
        node.setHpr(h, pitch, roll)
        node.setScale(0.72)
        fl = node.getPythonTag("flash")
        if p.muzzle_t > 0.015 and not p.ws.supp:
            fl.show()
            fl.setScale(0.14 + random.random() * 0.12)
        else:
            fl.hide()
        L = self._light_at(w.f, p.x, p.y)
        v = max(0.55, min(1.1, 0.45 + L))
        node.setColorScale(v, v, v, 1)

    def hide_all(self):
        self.vm_dr.setActive(False)
