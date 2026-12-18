"""3D humanoid actors. Poses are derived from the simulation state; no skeletal assets required."""
import math

from panda3d.core import NodePath, TransparencyAttrib

from render.models import Mesh, humanoid_geoms
from sim.settings import ZS


_SHARED = {}


def _shadow_geom():
    if "shadow" not in _SHARED:
        m = Mesh()
        m.quad([(-0.45, -0.45, 0.015), (0.45, -0.45, 0.015), (0.45, 0.45, 0.015), (-0.45, 0.45, 0.015)],
               [(1, 1, 1, 1)] * 4)
        _SHARED["shadow"] = m.build("shadow")
    return _SHARED["shadow"]


def _flash_geom():
    if "flash" not in _SHARED:
        m = Mesh()
        m.quad([(-0.3, 0, -0.3), (0.3, 0, -0.3), (0.3, 0, 0.3), (-0.3, 0, 0.3)], [(1, 0.9, 0.5, 1)] * 4)
        _SHARED["flash"] = m.build("flash")
    return _SHARED["flash"]


def _lerp(a, b, t):
    return a + (b - a) * t


class Humanoid:
    HIP_Z = 0.9

    def __init__(self, kind, lib, parent, style=None):
        self.kind = kind
        mesh = humanoid_geoms(kind, style)
        self.soldier = mesh["soldier"]
        self.root = parent.attachNewNode("actor_" + kind)
        # blob shadow stays on the ground and does not rotate with the body
        self.shadow = self.root.attachNewNode(_shadow_geom())
        self.shadow.setTexture(lib.shadow)
        self.shadow.setTransparency(TransparencyAttrib.M_alpha)
        self.shadow.setDepthWrite(False)
        self.shadow.setLightOff()
        self.fall = self.root.attachNewNode("fall")             # pivot at the hips
        self.fall.setZ(self.HIP_Z)
        self.body = self.fall.attachNewNode("body")
        self.body.setZ(-self.HIP_Z)
        self.root.setTwoSided(True)
        self.body.attachNewNode(mesh["torso"])
        self.lleg = self.body.attachNewNode("lleg")
        self.lleg.setPos(-0.10, 0, self.HIP_Z)
        self.lleg.attachNewNode(mesh["leg"])
        self.rleg = self.body.attachNewNode("rleg")
        self.rleg.setPos(0.10, 0, self.HIP_Z)
        self.rleg.attachNewNode(mesh["leg"])
        self.larm = self.body.attachNewNode("larm")
        self.larm.setPos(-0.27, 0, 1.45)
        self.larm.attachNewNode(mesh["arm"])
        self.rarm = self.body.attachNewNode("rarm")
        self.rarm.setPos(0.27, 0, 1.45)
        self.rarm.attachNewNode(mesh["arm"])
        self.gun = None
        self.flash = None
        if self.soldier:
            self.gun = self.body.attachNewNode("gun")
            self.gun.attachNewNode(mesh["gun"])
            self.gun.setPos(0.12, 0.15, 1.2)
            self.flash = self.gun.attachNewNode(_flash_geom())
            self.flash.setTexture(lib.flash)
            self.flash.setTransparency(TransparencyAttrib.M_alpha)
            self.flash.setPos(0, 0.8, 0.04)
            self.flash.setBillboardPointEye()
            self.flash.setLightOff()
            self.flash.hide()
        self.phase = 0.0
        self.fall_t = 0.0
        self.was_alive = True
        self.crouch_s = 1.0

    # ------------------------------------------------------------------ update
    def update(self, a, light, dt, is_enemy):
        if getattr(a, "hidden", False):
            self.root.hide()
            return
        self.root.show()
        self.root.setPos(a.x, -a.y, 0)
        self.root.setH(-math.degrees(a.angle) - 90.0)
        v = max(0.28, min(1.15, 0.22 + light * 1.0))
        r, g, b = v, v, v
        if a.alive and getattr(a, "hit_t", 0) > 0:
            r, g, b = v * 1.7, v * 0.55, v * 0.55
        elif a.alive and getattr(a, "stun", 0) > 0:
            r, g, b = v * 1.3, v * 1.3, v * 1.5
        self.root.setColorScale(r, g, b, 1)

        if not a.alive:
            if self.was_alive:
                self.fall_t = 0.0
                self.was_alive = False
            self.fall_t = min(1.0, self.fall_t + dt * 2.6)
            e = 1 - (1 - self.fall_t) ** 2
            self.fall.setP(-90 * e)
            self.fall.setZ(_lerp(self.HIP_Z, 0.13, e))
            self.fall.setSz(1.0)
            self.shadow.setScale(1.2)
            if self.flash:
                self.flash.hide()
            return
        self.was_alive = True
        self.fall.setP(0)
        state = getattr(a, "state", "")
        moving = bool(getattr(a, "moving", False))
        speed = getattr(a, "speed", 2.0)
        if moving:
            self.phase += dt * (2.2 + speed * 2.0)
        sw = math.sin(self.phase) if moving else 0.0
        crouched = bool(getattr(a, "crouched", False))
        kneel = state == "kneel"
        cower = state == "cower"
        target_s = 0.64 if (crouched or kneel or cower) else 1.0
        self.crouch_s = _lerp(self.crouch_s, target_s, min(1.0, dt * 10))
        self.fall.setSz(self.crouch_s)
        self.fall.setZ(self.HIP_Z * self.crouch_s if self.crouch_s < 1 else self.HIP_Z)
        self.lleg.setP(sw * 38)
        self.rleg.setP(-sw * 38)
        stunned = getattr(a, "stun", 0) > 0
        aim = state in ("combat", "flank") and self.soldier
        if stunned:
            self.larm.setP(150)
            self.rarm.setP(150)
            self.body.setP(8)
            ax = 0
        elif kneel:
            self.larm.setP(55)
            self.rarm.setP(55)
            self.larm.setR(-8)
            self.rarm.setR(8)
            self.body.setP(10)
        elif cower:
            self.larm.setP(160)
            self.rarm.setP(160)
            self.body.setP(12)
        elif self.soldier:
            self.body.setP(0)
            if aim:
                self.rarm.setP(78)
                self.larm.setP(84)
                self.larm.setR(10)
                self.gun.setP(0)
                self.gun.setPos(0.10, 0.12, 1.30)
            else:
                self.rarm.setP(42 + sw * 6)
                self.larm.setP(48 - sw * 6)
                self.larm.setR(8)
                self.gun.setP(-24)
                self.gun.setPos(0.12, 0.10, 1.12)
            self.rarm.setR(-6)
        else:
            self.body.setP(0)
            self.larm.setP(-sw * 32)
            self.rarm.setP(sw * 32)
            self.larm.setR(0)
            self.rarm.setR(0)
        if self.flash is not None:
            ft = getattr(a, "flash_t", 0)
            if 0 < ft <= 0.09 and not stunned:
                self.flash.show()
                self.flash.setScale(0.8 + 0.4 * math.sin(self.phase * 40))
            else:
                self.flash.hide()
        self.shadow.setScale(1.0)

    def destroy(self):
        self.root.removeNode()
