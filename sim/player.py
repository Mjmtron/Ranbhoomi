"""Player state: first-person movement, stance, weapons, recoil and damage."""
import math
import random

from .settings import DIFFICULTY, ZS, focal, plane_from_fov
from .util import clamp, lerp
from .weapons import EQUIP_ORDER, EQUIP_START, ORDER, WEAPONS, WeaponState


PITCH_MAX = 3.7   # tan(75 degrees)


class Controls:
    """Per-frame input snapshot filled in by the game loop."""

    def __init__(self):
        self.mx = self.my = 0.0
        self.fwd = self.strafe = 0.0
        self.lean = 0
        self.sprint = self.crouch_held = self.fire_held = self.ads = self.use_down = False
        self.crouch_toggle = self.jump = self.fire_pressed = self.reload = False
        self.flashlight = self.use_tap = self.use_hold_cross = self.kick = self.breach = False
        self.throw = self.cycle = False
        self.prone_toggle = self.slide_press = self.melee = self.uniform = self.slide_by_c = False
        self.switch = None
        self.wheel = 0


class Player:
    radius = 0.25

    def __init__(self, x, y, angle, diff):
        self.x, self.y, self.angle = x, y, angle
        self.ex, self.ey = x, y
        self.pitch = 0.0
        self.kick = 0.0
        self.health = 100.0
        self.armor = 40.0
        self.alive = True
        self.crouch = 0.0
        self.crouching = False
        self.jump_z = self.jump_v = 0.0
        self.lean = 0.0
        self.vx = self.vy = 0.0
        self.speed = 0.0
        self.sprint = False
        self.ws_list = [WeaponState(w, diff["ammo"]) for w in ORDER]
        self.cur = 0
        self.want = None
        self.switch_t = 0.0
        self.equip = dict(EQUIP_START)
        if diff["ammo"] < 0.8:
            self.equip = {k: max(1, v - 1) for k, v in EQUIP_START.items()}
        self.sel = "flash"
        self.flashlight = True
        self.ads_t = 0.0
        self.zoom = 1.0
        self.recoil = 0.0
        self.fire_cd = 0.0
        self.reload_t = 0.0
        self.bob_t = 0.0
        self.step_acc = 0.0
        self.hit_dirs = []
        self.flash_t = 0.0
        self.flash_max = 1.0
        self.regen_t = 0.0
        self.muzzle_t = 0.0
        self.eye = 0.82
        self.sway = 0.0
        self.kickback = 0.0
        self.prone_state = False
        self.prone = 0.0
        self.slide_t = self.slide_cd = 0.0
        self.slide_dir = (0.0, 0.0)
        self.ignore_tap = False
        self.speed_mem = 0.0
        self.foot_side = 1
        self.disguise = None          # dict(etype, rank, label) while wearing an enemy uniform
        self.melee_cd = 0.0
        self.knife_t = 0.0

    @property
    def ws(self):
        return self.ws_list[self.cur]

    @property
    def eye_height(self):
        return self.eye

    # ------------------------------------------------------------------ damage
    def hurt(self, w, dmg, sx, sy):
        if not self.alive:
            return
        ab = min(self.armor, dmg * 0.5)
        self.armor -= ab
        dmg -= ab
        self.health -= dmg
        w.stats["dmg_taken"] += dmg + ab
        self.regen_t = 0.0
        self.hit_dirs.append([math.atan2(sy - self.y, sx - self.x), 1.0])
        w.shake = min(1.0, w.shake + 0.35)
        w.audio.play("v_hurt", 0.35)
        if self.health <= 0:
            self.health = 0
            self.alive = False

    # ------------------------------------------------------------------ update
    def update(self, w, ctl, dt):
        f = w.f
        cfg = w.cfg
        diff = w.diff
        ws = self.ws
        wp = ws.data
        if not self.alive:
            return
        can_ads = (ctl.ads and self.reload_t <= 0 and self.switch_t <= 0 and not self.sprint)
        self.ads_t += ((1.0 if can_ads else 0.0) - self.ads_t) * min(1.0, dt * 9)
        self.zoom = lerp(1.0, wp["zoom"], self.ads_t)
        K = focal(plane_from_fov(cfg.fov) / self.zoom)
        sens = 0.0022 * cfg.sens / (1 + (self.zoom - 1) * 0.8)
        self.angle += ctl.mx * sens
        # pitch is stored as tan(world pitch angle); ZS converts it to simulation height slope
        self.pitch -= ctl.my * sens * (-1 if cfg.invert_y else 1)
        self.pitch = clamp(self.pitch, -PITCH_MAX, PITCH_MAX)
        # stance: tap C / Ctrl crouch, hold C prone, sprint + crouch = slide
        if ctl.prone_toggle:
            self.prone_state = not self.prone_state
            self.crouching = False
            w.audio.play("cloth", 0.5)
        if ctl.slide_press and self.slide_t <= 0 and self.slide_cd <= 0 and self.speed_mem > 3.6 \
                and not self.prone_state and self.jump_z <= 0:
            n = math.hypot(self.vx, self.vy) or 1.0
            self.slide_dir = (self.vx / n, self.vy / n)
            self.slide_t, self.slide_cd = 0.9, 1.5
            self.crouching = True
            self.ignore_tap = ctl.slide_by_c
            w.audio.play("slide", 0.9)
            w.noise(self.x, self.y, 6, "step", src_player=True)
        if ctl.crouch_toggle:
            if self.ignore_tap:
                self.ignore_tap = False
            elif self.prone_state:
                self.prone_state = False
                w.audio.play("cloth", 0.4)
            else:
                self.crouching = not self.crouching
                w.audio.play("cloth", 0.3)
        self.slide_cd = max(0.0, self.slide_cd - dt)
        sliding = self.slide_t > 0
        want_c = 1.0 if ((self.crouching or ctl.crouch_held or sliding) and not self.prone_state) else 0.0
        self.crouch += (want_c - self.crouch) * min(1.0, dt * (14 if sliding else 10))
        want_p = 1.0 if self.prone_state else 0.0
        self.prone += (want_p - self.prone) * min(1.0, dt * 5)
        self.sprint = bool(ctl.sprint and ctl.fwd > 0 and self.crouch < 0.3 and self.prone < 0.2
                           and self.ads_t < 0.2 and not ctl.fire_held and not sliding)
        base = 2.8
        if self.sprint:
            base = 4.8
        elif self.prone > 0.5:
            base = 0.9
        elif self.crouch > 0.5:
            base = 1.5
        if self.ads_t > 0.5:
            base *= 0.6
        ca, sa = math.cos(self.angle), math.sin(self.angle)
        if sliding:
            self.slide_t -= dt
            sp = 1.6 + 5.4 * max(0.0, self.slide_t / 0.9) ** 1.3
            self.vx, self.vy = self.slide_dir[0] * sp, self.slide_dir[1] * sp
        else:
            wx = ctl.fwd * ca + ctl.strafe * -sa
            wy = ctl.fwd * sa + ctl.strafe * ca
            n = math.hypot(wx, wy)
            if n > 1:
                wx, wy = wx / n, wy / n
            k = min(1.0, dt * 12)
            self.vx += (wx * base - self.vx) * k
            self.vy += (wy * base - self.vy) * k
        self.x, self.y = f.move(self.x, self.y, self.vx * dt, self.vy * dt, self.radius)
        self.speed = math.hypot(self.vx, self.vy)
        self.speed_mem = self.speed if self.sprint or sliding else self.speed * 0.9
        # jump
        if ctl.jump and self.jump_z <= 0 and self.crouch < 0.3 and self.prone < 0.3 and not sliding:
            self.jump_v = 2.4
            w.audio.play("cloth", 0.5)
        if self.jump_v != 0 or self.jump_z > 0:
            self.jump_z += self.jump_v * dt
            self.jump_v -= 9.0 * dt
            if self.jump_z <= 0:
                self.jump_z = self.jump_v = 0.0
                w.audio.foot(w.surface_at(self.x, self.y), 0.8)
                w.noise(self.x, self.y, 7, "step", src_player=True)
        # lean
        tl = 0.0 if self.sprint else float(ctl.lean)
        self.lean += (tl - self.lean) * min(1.0, dt * 9)
        off = self.lean * 0.3
        rx, ry = -sa, ca
        for o in (off, off * 0.6, off * 0.3, 0.0):
            tx, ty = self.x + rx * o, self.y + ry * o
            if not f._hit(tx, ty, 0.12):
                self.ex, self.ey = tx, ty
                break
        # head bob / eye
        moving = self.speed > 0.4 and self.jump_z == 0 and not sliding
        if moving:
            self.bob_t += dt * self.speed * 2.6
        bob = math.sin(self.bob_t) * 0.012 * min(1, self.speed / 3) if cfg.head_bob else 0.0
        self.eye = 0.82 - 0.22 * self.crouch - 0.50 * self.prone + self.jump_z + bob
        # footsteps + noise (surface dependent)
        if moving:
            self.step_acc += self.speed * dt
            stride = 1.7 if self.sprint else (0.55 if self.prone > 0.5 else 0.9 if self.crouch > 0.5 else 1.25)
            if self.step_acc > stride:
                self.step_acc = 0
                self.foot_side = -self.foot_side
                vol = 1.0 if self.sprint else 0.1 if self.prone > 0.5 else 0.22 if self.crouch > 0.5 else 0.6
                w.audio.foot(w.surface_at(self.x, self.y), vol, pan=self.foot_side * 0.15)
                if self.sprint:
                    w.audio.play("rustle", 0.45)
                rad = 10 if self.sprint else (0.8 if self.prone > 0.5 else 1.8 if self.crouch > 0.5 else 5)
                w.noise(self.x, self.y, rad, "step", src_player=True)
        # timers
        self.muzzle_t = max(0, self.muzzle_t - dt)
        self.melee_cd = max(0, self.melee_cd - dt)
        self.knife_t = max(0, self.knife_t - dt)
        self.recoil = max(0, self.recoil - dt * 3.5)
        self.kick *= max(0.0, 1 - dt * 7)
        self.kickback = max(0, self.kickback - dt * 6)
        self.fire_cd = max(0, self.fire_cd - dt)
        self.flash_t = max(0, self.flash_t - dt)
        for d in self.hit_dirs:
            d[1] -= dt * 1.3
        self.hit_dirs = [d for d in self.hit_dirs if d[1] > 0]
        # regen
        self.regen_t += dt
        if self.health < diff["regen_cap"] and self.regen_t > diff["regen_delay"]:
            self.health = min(diff["regen_cap"], self.health + 5 * dt)
        if ctl.flashlight:
            self.flashlight = not self.flashlight
            w.audio.play("click", 0.5)
        self.weapon_update(w, ctl, dt)

    # ------------------------------------------------------------------ weapons
    def weapon_update(self, w, ctl, dt):
        ws = self.ws
        wp = ws.data
        # switching
        tgt = ctl.switch
        if ctl.wheel:
            tgt = (self.cur + ctl.wheel) % len(self.ws_list)
        if tgt is not None and tgt != self.cur and self.switch_t <= 0 and 0 <= tgt < len(self.ws_list):
            self.want = tgt
            self.switch_t = 0.55
            self.reload_t = 0
            w.audio.play("pump", 0.3)
        if self.switch_t > 0:
            self.switch_t -= dt
            if self.want is not None and self.switch_t < 0.28:
                self.cur, self.want = self.want, None
                self.ads_t = 0
            return
        # reload
        if ctl.reload and self.reload_t <= 0 and ws.mag < wp["mag"] and ws.reserve > 0:
            self.start_reload(w)
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                if wp.get("per_shell"):
                    ws.mag += 1
                    ws.reserve -= 1
                    w.audio.play("shell", 0.6)
                    if ws.mag < wp["mag"] and ws.reserve > 0:
                        self.reload_t = wp["reload"]
                else:
                    need = min(wp["mag"] - ws.mag, ws.reserve)
                    ws.mag += need
                    ws.reserve -= need
        # fire
        wants = ctl.fire_held if wp["auto"] else ctl.fire_pressed
        if wants and self.fire_cd <= 0:
            if self.reload_t > 0 and not (wp.get("per_shell") and ws.mag > 0):
                return
            if ws.mag > 0:
                self.reload_t = 0
                self.fire(w)
            else:
                w.audio.play("dry", 0.6)
                self.fire_cd = 0.3
                if ws.reserve > 0:
                    self.start_reload(w)

    def start_reload(self, w):
        wp = self.ws.data
        self.reload_t = wp["reload"]
        w.audio.play("pump" if wp.get("per_shell") else "reload", 0.6)

    def fire(self, w):
        ws = self.ws
        wp = ws.data
        ws.mag -= 1
        self.fire_cd = 60.0 / wp["rpm"]
        base = lerp(wp["hip"], wp["ads"], self.ads_t)
        mv = 1 + min(1.0, self.speed / 3) * 0.9
        if self.crouch > 0.5:
            mv *= 0.75
        if self.prone > 0.5:
            mv *= 0.6
        if self.jump_z > 0 or self.slide_t > 0:
            mv *= 2.0
        spread = base * mv * (1 + self.recoil * 0.2)
        K = focal(plane_from_fov(w.cfg.fov) / self.zoom)
        slope = (self.pitch + self.kick) / ZS
        w.stats["shots"] += 1
        hit_any = False
        for _ in range(wp["pellets"]):
            a = self.angle + random.gauss(0, spread)
            s = slope + random.gauss(0, spread)
            if w.hitscan(self.ex, self.ey, self.eye, a, s, wp["dmg"], wp["pen"], wp["range"], "player", wp):
                hit_any = True
        if hit_any:
            w.stats["hits"] += 1
        rec = wp["recoil"] * (0.6 if self.ads_t > 0.5 else 1.0)
        self.recoil = min(6, self.recoil + wp["recoil"])
        self.kick += rec * 0.016
        self.pitch = clamp(self.pitch + rec * 0.0015, -PITCH_MAX, PITCH_MAX)
        self.angle += random.gauss(0, 0.0025 * rec)
        self.kickback = min(1.0, self.kickback + 0.4 + rec * 0.1)
        self.muzzle_t = 0.06
        w.shake = min(1.0, w.shake + 0.05 * rec)
        if ws.supp:
            w.audio.play("sup", 1.0)
            w.noise(self.x, self.y, 4, "gunshot", src_player=True)
            self.muzzle_t = 0.02
        else:
            w.audio.play(wp["snd"], 1.0)
            w.noise(self.x, self.y, wp["noise"], "gunshot", src_player=True)
