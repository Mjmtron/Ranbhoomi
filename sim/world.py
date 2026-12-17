"""Mission simulation: entities, hit scanning, grenades, doors, noise, objectives."""
import math
import random

from .enemy import Civilian, Enemy, ETYPES, RANK, RANK_NAME
from .level import (DOOR, FLOOR, STAIRS_DOWN, STAIRS_UP, T_H, T_MAT, T_PEN, T_SOLID, WINDOW)
from .missions import build
from .player import Player
from .settings import DIFFICULTY, ZS, focal, plane_from_fov
from .util import clamp, count_walls, grid_los, wrap_angle
from .weapons import EQUIP_ORDER, EQUIP_NAMES, ORDER, WeaponState

AVOID = ("no_hostage_loss", "no_civ_loss", "no_alarm", "par_time", "no_detect")


class Item:
    def __init__(self, kind, x, y):
        self.kind, self.x, self.y, self.used = kind, x, y, False
        self.prog = 0.0


class Particle:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "life", "max", "color", "size", "kind", "grav")

    def __init__(self, kind, x, y, z, vx, vy, vz, life, color, size, grav):
        self.kind, self.x, self.y, self.z = kind, x, y, z
        self.vx, self.vy, self.vz = vx, vy, vz
        self.life = self.max = life
        self.color, self.size, self.grav = color, size, grav


class Grenade:
    def __init__(self, kind, x, y, z, vx, vy, vz, fuse):
        self.kind, self.x, self.y, self.z = kind, x, y, z
        self.vx, self.vy, self.vz, self.fuse = vx, vy, vz, fuse


class Charge:
    def __init__(self, door, x, y):
        self.door, self.x, self.y, self.t, self.beep = door, x, y, 2.8, 0.0


class Smoke:
    def __init__(self, x, y):
        self.x, self.y, self.r, self.life = x, y, 0.5, 22.0


class World:
    def __init__(self, mission, cfg, audio, diff_name, stealth=False):
        self.cfg, self.audio, self.mission = cfg, audio, mission
        self.stealth = stealth
        self.cover_blown_t = 0.0
        self.detected = False
        self.diff_name = diff_name
        self.diff = DIFFICULTY[diff_name]
        self.level = build(mission)
        lcfg = self.level.cfg
        self.hlabel = lcfg.get("hostage_label", "hostage")
        self.hverb = lcfg.get("hostage_verb", "Free")
        self.script = sorted((float(t), str(txt)) for t, txt in lcfg.get("radio", []))
        self.floors = self.level.floors
        self.fi = 0
        self.f = self.floors[0]
        sx, sy, sa = self.f.spawn
        self.player = Player(sx, sy, sa, self.diff)
        self.time = 0.0
        self.state = "play"
        self.fail_reason = ""
        self.stats = dict(shots=0, hits=0, kills=0, head=0, dmg_taken=0.0, civ_killed=0,
                          hostages_saved=0, hostages_lost=0, rooms=0, intel=0, knife=0)
        self.msgs = []
        self.subs = []
        self.alarm = False
        self.alarm_t = 0.0
        self.reinf_done = False
        self.sniper_aiming = set()
        self.sniper_prev = set()
        self.vis = 0.5
        self.hit_marker = 0.0
        self.kill_marker = 0.0
        self.shake = 0.0
        self.prompt = ""
        self.hold_prog = None
        self.hold_target = None
        self.hacked = False
        self.extract_ready = False
        self.fade = 1.0
        self.obj_t = 0.0
        self.explore_t = 0.0
        self.amb_t = 8.0
        self.in_smoke = False
        self.score = 0
        self.rating = "D"
        self.total_hostages = 0
        rng = random.Random(self.level.world_seed)
        for fl in self.floors:
            fl.enemies, fl.civs, fl.items = [], [], []
            for sp in fl.spawns:
                t = sp["type"]
                if t == "enemy":
                    fl.enemies.append(Enemy(self, fl, sp["etype"], sp["x"], sp["y"], sp["role"],
                                            sp["wps"], sp["room"], sp["face"]))
                elif t == "civ":
                    fl.civs.append(Civilian(self, fl, sp["x"], sp["y"], sp["hostage"], sp["room"]))
                    if sp["hostage"]:
                        self.total_hostages += 1
                elif t == "item":
                    if sp["kind"] in ("medkit", "ammo") and rng.random() > self.diff["medkits"]:
                        continue
                    fl.items.append(Item(sp["kind"], sp["x"], sp["y"]))
        self.total_enemies = sum(len(fl.enemies) for fl in self.floors)
        self.clearable = sum(1 for fl in self.floors for r in fl.rooms if r.clearable)
        audio.occlusion = self._occlusion
        if stealth:
            pw = WeaponState("PISTOL", self.diff["ammo"])
            pw.supp = True
            pw.reserve = int(36 * max(0.6, self.diff["ammo"]))
            pl = self.player
            pl.ws_list, pl.cur = [pw], 0
            pl.equip = dict(flash=0, smoke=1, frag=0, breach=0)
            pl.sel = "smoke"
            pl.armor = 20
            n = max(1, self.total_enemies // 2)
            self.level.objectives.append(dict(kind="silent_kills", n=n, text=f"Knife takedowns ({n})", primary=False,
                                              done=False, failed=False, progress=""))
            self.level.objectives.append(dict(kind="no_detect", text="Remain undetected", primary=False,
                                              done=False, failed=False, progress=""))
            self.radio("Command: Stealth op. Knife [X], strip uniforms [F] from the fallen. Stay quiet.")
        else:
            pl = self.player
            lo = self.level.cfg.get("loadout")
            if lo:
                pl.ws_list = [WeaponState(wid, self.diff["ammo"]) for wid in ORDER if wid in lo]
                pl.cur = 0
            eq = self.level.cfg.get("equip")
            if eq is not None:
                pl.equip = {k: int(eq.get(k, 0)) for k in EQUIP_ORDER}
                pl.sel = next((k for k in EQUIP_ORDER if pl.equip[k] > 0), EQUIP_ORDER[0])
            if not self.script:
                self.radio("Command: Team, you are cleared to enter. Good hunting.")

    # ------------------------------------------------------------------ utility
    def _occlusion(self, x1, y1, x2, y2):
        n = count_walls(self.f.solid, x1, y1, x2, y2)
        return max(0.08, 0.5 ** n)

    @property
    def plane(self):
        return plane_from_fov(self.cfg.fov) / self.player.zoom

    @property
    def K(self):
        return focal(self.plane)

    def msg(self, text, color=(230, 230, 230), t=4.0):
        self.msgs.append(dict(text=text, color=color, t=t))
        self.msgs = self.msgs[-5:]

    def radio(self, text):
        self.audio.play("radio", 0.5)
        self.msg(text, (140, 210, 255), 5.0)

    def speech(self, e, text, snd):
        self.audio.play(snd, 0.9, pos=(e.x, e.y))
        if math.hypot(e.x - self.player.x, e.y - self.player.y) < 20:
            self.subs.append(dict(who=e.et["label"], text=text, t=2.5))
            self.subs = self.subs[-3:]

    def dist_to_player(self, e):
        return math.hypot(self.player.x - e.x, self.player.y - e.y)

    def los(self, floor, x0, y0, x1, y1):
        if not grid_los(floor.sight_blocked, x0, y0, x1, y1):
            return False
        for s in floor.smokes:
            if s.r < 0.8:
                continue
            dx, dy = x1 - x0, y1 - y0
            l2 = dx * dx + dy * dy or 1e-6
            t = clamp(((s.x - x0) * dx + (s.y - y0) * dy) / l2, 0, 1)
            if math.hypot(x0 + dx * t - s.x, y0 + dy * t - s.y) < s.r * 0.85:
                return False
        return True

    def hostile_alive(self):
        return sum(1 for fl in self.floors for e in fl.enemies if e.alive)

    # ------------------------------------------------------------------ noise & alerts
    def noise(self, x, y, radius, kind, src_player=False):
        if src_player and kind in ("step", "door") and self.player.disguise and self.cover_blown_t <= 0:
            return                      # enemies think a comrade is walking about
        f = self.f
        hear = self.diff["hear"]
        for e in f.enemies:
            if not e.alive:
                continue
            d = math.hypot(e.x - x, e.y - y)
            if d > radius * hear:
                continue
            eff = d + count_walls(f.solid, x, y, e.x, e.y) * 2.5
            if eff < radius * hear:
                e.on_noise(x, y, kind, clamp(1 - eff / radius, 0, 1))

    def alert_allies(self, src, x, y, radius):
        for e in self.f.enemies:
            if e is src or not e.alive:
                continue
            d = math.hypot(e.x - src.x, e.y - src.y)
            if d < radius:
                e.on_ally_alert(x, y, d < 10)

    def raise_alarm(self, src):
        if self.alarm:
            return
        self.alarm = True
        self.alarm_t = 0.0
        self.msg("ALARM RAISED!", (255, 90, 70), 4)
        for e in self.f.enemies:
            if e.alive and e is not src:
                e.on_ally_alert(self.player.x, self.player.y, True)

    def coordinate(self, cmd):
        n = 0
        for e in self.f.enemies:
            if e is cmd or not e.alive or e.etype in ("sniper",) or e.state == "flank":
                continue
            if math.hypot(e.x - cmd.x, e.y - cmd.y) < 20 and n < 2:
                tgt = self.flank_point(e)
                if tgt:
                    e.flank_target = tgt
                    e.set_state("flank")
                    n += 1
        if n:
            cmd.say("Flank him!", "v_cmd")

    def flank_point(self, e):
        p = self.player
        base = math.atan2(e.y - p.y, e.x - p.x)
        for _ in range(8):
            a = base + random.choice((-1, 1)) * random.uniform(1.0, 1.7)
            r = random.uniform(5, 8)
            tx, ty = p.x + math.cos(a) * r, p.y + math.sin(a) * r
            if e.nav_ok(int(tx), int(ty)):
                return (int(tx) + .5, int(ty) + .5)
        return None

    def find_cover(self, e):
        f, p = self.f, self.player
        ex, ey = int(e.x), int(e.y)
        best, bs = None, 1e9
        for cy in range(ey - 7, ey + 8):
            for cx in range(ex - 7, ex + 8):
                if not (0 <= cx < f.w and 0 <= cy < f.h) or f.tiles[cy][cx] != FLOOR:
                    continue
                px, py = cx + .5, cy + .5
                if math.hypot(px - p.x, py - p.y) < 3.0:
                    continue
                dpx, dpy = p.x - px, p.y - py
                dl = math.hypot(dpx, dpy) or 1
                ok = False
                for ax, ay in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    t = f.tiles[cy + ay][cx + ax] if 0 <= cx + ax < f.w and 0 <= cy + ay < f.h else 1
                    if T_SOLID[t] and 0.3 <= T_H[t] < 0.8 and t != DOOR and t != WINDOW:
                        if (ax * dpx + ay * dpy) / dl > 0.6:
                            ok = True
                            break
                if not ok:
                    continue
                s = math.hypot(px - e.x, py - e.y) + random.random()
                if s < bs:
                    best, bs = (px, py), s
        if best:
            return best
        for cy in range(ey - 5, ey + 6):
            for cx in range(ex - 5, ex + 6):
                if 0 <= cx < f.w and 0 <= cy < f.h and f.tiles[cy][cx] == FLOOR:
                    if not grid_los(f.sight_blocked, p.x, p.y, cx + .5, cy + .5):
                        s = math.hypot(cx + .5 - e.x, cy + .5 - e.y)
                        if s < bs:
                            best, bs = (cx + .5, cy + .5), s
        return best

    def surface_at(self, x, y):
        f = self.f
        ix, iy = int(x), int(y)
        if 0 <= ix < f.w and 0 <= iy < f.h:
            return f.floor_tex[iy][ix]
        return "concrete"

    def stairs_forward(self, typ):
        under = self.level.cfg.get("underground", False)
        return (typ == "down") if under else (typ == "up")

    # ------------------------------------------------------------------ doors
    def open_door(self, door, mode, who=None):
        f = self.f
        x, y = door.x + .5, door.y + .5
        pos = (x, y)
        player = who is None
        if mode == "close":
            door.target, door.speed = 0.0, 2.0
            self.audio.play("door_fast", 0.5, pos=pos)
            return
        if mode == "slow":
            door.target, door.speed = 1.0, 0.55
            self.audio.play("creak", 0.55, pos=pos, maxd=14)
            if player:
                self.noise(x, y, 2.0, "door", True)
        elif mode == "quick":
            door.target, door.speed = 1.0, 2.2
            self.audio.play("door_fast", 0.8, pos=pos)
            if player:
                self.noise(x, y, 8.0, "door", True)
        elif mode == "kick":
            door.target, door.speed = 1.0, 6.0
            self.audio.play("kick", 1.0, pos=pos)
            self.noise(x, y, 18.0, "kick", True)
            self.shake = min(1, self.shake + 0.3)
            for e in f.enemies:
                if e.alive and math.hypot(e.x - x, e.y - y) < 1.9:
                    e.stun_for(1.3)
                    e.hit_t = 0.2
                    self.fx_burst("dust", e.x, e.y, 0.5, 6)

    # ------------------------------------------------------------------ particles
    def fx_burst(self, kind, x, y, z, n, spread=1.0):
        f = self.f
        if len(f.particles) > 520:
            del f.particles[:60]
        for _ in range(n):
            a = random.random() * 6.283
            sp = random.random() * spread
            vx, vy = math.cos(a) * sp, math.sin(a) * sp
            if kind == "spark":
                f.particles.append(Particle(kind, x, y, z, vx * 2, vy * 2, random.uniform(0, 1.6), random.uniform(.2, .4),
                                            (255, 210, 110), 0.025, 7))
            elif kind == "dust":
                g = random.randint(130, 170)
                f.particles.append(Particle(kind, x, y, z, vx * .5, vy * .5, random.uniform(.2, .8), random.uniform(.5, 1.0),
                                            (g, g - 8, g - 16), 0.09, -0.2))
            elif kind == "blood":
                f.particles.append(Particle(kind, x, y, z, vx, vy, random.uniform(.2, 1.2), random.uniform(.3, .6),
                                            (120, 15, 15), 0.03, 6))
            elif kind == "debris":
                f.particles.append(Particle(kind, x, y, z, vx * 3, vy * 3, random.uniform(1, 3.5), random.uniform(.6, 1.2),
                                            (110, 80, 50), 0.05, 9))
            elif kind == "fire":
                f.particles.append(Particle(kind, x, y, z, vx * 2, vy * 2, random.uniform(0, 1.5), random.uniform(.2, .5),
                                            (255, random.randint(120, 200), 40), 0.25, -1))

    def add_hole(self, x, y, z):
        f = self.f
        f.particles.append(Particle("hole", x, y, z, 0, 0, 0, 60, (15, 15, 15), 0.03, 0))
        holes = [p for p in f.particles if p.kind == "hole"]
        if len(holes) > 140:
            f.particles.remove(holes[0])

    def update_particles(self, dt):
        f = self.f
        keep = []
        for p in f.particles:
            p.life -= dt
            if p.life <= 0:
                continue
            if p.kind != "hole" and p.kind != "puff":
                p.x += p.vx * dt
                p.y += p.vy * dt
                p.z += p.vz * dt
                p.vz -= p.grav * dt
                if p.z < 0 and p.grav > 0:
                    p.z = 0
                    p.vz = -p.vz * 0.3
                    p.vx *= .5
                    p.vy *= .5
            elif p.kind == "puff":
                p.x += p.vx * dt
                p.y += p.vy * dt
            keep.append(p)
        f.particles = keep

    # ------------------------------------------------------------------ hit scan
    def hitscan(self, x, y, z, ang, slope, dmg, power, rng, src="player", wp=None):
        f = self.f
        dx, dy = math.cos(ang), math.sin(ang)
        mx, my = int(x), int(y)
        ddx = abs(1 / dx) if dx else 1e9
        ddy = abs(1 / dy) if dy else 1e9
        if dx < 0:
            sx, sdx = -1, (x - mx) * ddx
        else:
            sx, sdx = 1, (mx + 1 - x) * ddx
        if dy < 0:
            sy, sdy = -1, (y - my) * ddy
        else:
            sy, sdy = 1, (my + 1 - y) * ddy
        pw, mult, mults = power, 1.0, []
        stop_t, impact = rng, None
        while True:
            if sdx < sdy:
                t = sdx
                sdx += ddx
                mx += sx
            else:
                t = sdy
                sdy += ddy
                my += sy
            if t >= rng:
                break
            if not (0 <= mx < f.w and 0 <= my < f.h):
                stop_t = t
                break
            tile = f.tiles[my][mx]
            if tile == FLOOR:
                continue
            if tile == DOOR and f.doors[(mx, my)].open >= 0.7:
                continue
            if tile == WINDOW:
                continue
            zt = z + slope * t
            hgt = T_H[tile]
            if hgt < 1.0 and zt > hgt:
                continue
            cost = T_PEN[tile]
            if pw >= cost:
                pw -= cost
                mult *= 0.55
                mults.append((t, mult))
                self.fx_burst("debris", x + dx * t, y + dy * t, clamp(zt, .05, .95), 2, .3)
                continue
            stop_t, impact = t, (tile, mx, my)
            break
        floor_hit = False
        if slope < -1e-6:
            tf = z / -slope
            if tf < stop_t:
                stop_t, floor_hit, impact = tf, True, None
        hits = []
        targets = f.enemies + f.civs
        for a in targets:
            if not a.alive:
                continue
            rx, ry = a.x - x, a.y - y
            tp = rx * dx + ry * dy
            if tp < 0.1 or tp > stop_t:
                continue
            lat = abs(rx * dy - ry * dx)
            if lat > 0.24:
                continue
            za = z + slope * tp
            h = a.height
            if za < 0 or za > h:
                continue
            frac = za / h
            zone = "head" if (frac > 0.80 and lat < 0.15) else "legs" if frac < 0.4 else "torso"
            hits.append((tp, a, zone))
        hits.sort(key=lambda h: h[0])
        hit_any = False
        for k, (tp, a, zone) in enumerate(hits[:3]):
            m = 1.0
            for tt, mm in mults:
                if tt < tp:
                    m = mm
            if wp and wp["pellets"] > 1:
                fall = clamp(1.3 - tp / 14, 0.15, 1.0)
            else:
                fall = clamp(1.2 - tp / max(rng, 1), 0.5, 1.0)
            d = dmg * m * fall * (0.6 ** k)
            killed, head = a.take_hit(d, zone, src)
            hit_any = True
            self.fx_burst("blood", a.x, a.y, a.height * .6, 2 if not killed else 5, .8)
            if src == "player":
                self.hit_marker = 0.18
                if killed:
                    self.kill_marker = 0.4
                    self.audio.play("kill", 0.6)
                else:
                    self.audio.play("hit", 0.5)
        if impact or floor_hit:
            ix, iy = x + dx * stop_t, y + dy * stop_t
            iz = clamp(z + slope * stop_t, 0.02, 0.98)
            mat = T_MAT[impact[0]] if impact else "concrete"
            self.fx_burst("dust", ix - dx * .05, iy - dy * .05, iz, 2, .4)
            if mat in ("concrete", "metal"):
                self.fx_burst("spark", ix - dx * .05, iy - dy * .05, iz, 3, .6)
                if random.random() < .3:
                    self.audio.play("ricochet", 0.5, pos=(ix, iy))
            else:
                self.audio.play("impact", 0.35, pos=(ix, iy))
            if impact:
                self.add_hole(ix - dx * .03, iy - dy * .03, iz)
        return hit_any

    def enemy_shoot(self, e):
        p = self.player
        et = e.et
        d = math.hypot(p.x - e.x, p.y - e.y)
        snd = "sniper" if e.etype == "sniper" else ("m4" if e.etype == "heavy" else "ak")
        self.audio.play(snd, 0.85, pos=(e.x, e.y), maxd=40)
        e.flash_t = max(e.flash_t, 0.07)
        pr = et["acc"] * (self.diff["acc"] / 0.5) * clamp(1.15 - d / (et["sight"] * 0.9), 0.12, 1.0)
        if p.speed > 1.0:
            pr *= 0.75
        if p.sprint:
            pr *= 0.8
        if p.crouch > 0.5:
            pr *= 0.8
        if p.prone > 0.5:
            pr *= 0.55
        if e.stun > 0:
            pr *= 0.2
        if e.etype == "sniper":
            pr = min(0.95, 0.9 * (0.6 if p.speed > 1.0 else 1.0))
        pr = clamp(pr, 0.03, 0.95)
        if not self.los(e.floor, e.x, e.y, p.ex, p.ey):
            pr = 0.0
        if random.random() < pr:
            dmg = et["dmg"] * self.diff["dmg"]
            if random.random() < 0.08:
                dmg *= 2
            p.hurt(self, dmg, e.x, e.y)
        else:
            if random.random() < .6:
                a = random.random() * 6.283
                self.audio.play("whiz", 0.5, pos=(p.x + math.cos(a) * 1.5, p.y + math.sin(a) * 1.5))
            if random.random() < .3:
                self.shake = min(1, self.shake + 0.1)
                a = math.atan2(p.y - e.y, p.x - e.x) + random.uniform(-.2, .2)
                self.fx_burst("spark", p.x + math.cos(a) * d * .1 + math.cos(a) * 2, p.y + math.sin(a) * 2, .4, 2, .5)

    # ------------------------------------------------------------------ events
    def on_enemy_killed(self, e, head):
        st = self.stats
        st["kills"] += 1
        if head:
            st["head"] += 1
        if not e.silent:
            self.audio.play("v_die", 0.9, pos=(e.x, e.y))
        if self.alerted_any():
            e.found = True
        if random.random() < 0.45 and self.f is e.floor:
            e.floor.items.append(Item("ammo", e.x, e.y)) if not e.silent else None
        if e.etype == "commander":
            self.radio("Command: Target eliminated!")

    def on_civ_killed(self, c):
        if c.hostage:
            self.stats["hostages_lost"] += 1
            self.msg(self.hlabel.upper() + " KILLED", (255, 80, 60), 5)
            self.finish(False, "A %s was killed." % self.hlabel)
        else:
            self.stats["civ_killed"] += 1
            self.msg("CIVILIAN CASUALTY", (255, 80, 60), 5)
            if self.stats["civ_killed"] >= 2:
                self.finish(False, "Too many civilian casualties.")

    # ------------------------------------------------------------------ grenades & charges
    def throw(self):
        p = self.player
        k = p.sel
        if p.equip.get(k, 0) <= 0:
            self.msg("Out of " + EQUIP_NAMES[k].lower(), (255, 200, 100), 2)
            return
        if k == "breach":
            return self.place_charge()
        p.equip[k] -= 1
        sp = 8.0
        vz = 2.0 + (p.pitch / ZS) * 10
        self.f.projectiles.append(Grenade(k, p.ex + math.cos(p.angle) * .4, p.ey + math.sin(p.angle) * .4,
                                          p.eye - .1, math.cos(p.angle) * sp, math.sin(p.angle) * sp, vz,
                                          {"flash": 1.8, "frag": 2.3, "smoke": 1.2}[k]))
        self.audio.play("pump", 0.5)

    def front_door(self, reach=1.8):
        p = self.player
        f = self.f
        dx, dy = math.cos(p.angle), math.sin(p.angle)
        t = 0.4
        while t <= reach:
            cx, cy = int(p.x + dx * t), int(p.y + dy * t)
            if 0 <= cx < f.w and 0 <= cy < f.h:
                tile = f.tiles[cy][cx]
                if tile == DOOR:
                    return f.doors[(cx, cy)]
                if T_SOLID[tile]:
                    return None
            t += 0.25
        return None

    def place_charge(self):
        d = self.front_door(1.9)
        p = self.player
        if not d or d.open > 0.3:
            self.msg("Aim at a closed door to place a charge", (255, 200, 100), 2)
            return
        if p.equip["breach"] <= 0:
            return
        if any(c.door is d for c in self.f.charges):
            return
        p.equip["breach"] -= 1
        self.f.charges.append(Charge(d, d.x + .5, d.y + .5))
        self.audio.play("beep", 0.8)
        self.msg("Charge placed - get back!", (255, 200, 100), 3)

    def blast(self, x, y, R, dmg, stun=0.0):
        f, p = self.f, self.player
        for a in f.enemies + f.civs:
            if not a.alive:
                continue
            d = math.hypot(a.x - x, a.y - y)
            if d > R:
                continue
            los = grid_los(f.solid, x, y, a.x, a.y)
            m = (1 - d / R)
            if not los:
                m *= 0.25 if d < R * 0.5 else 0.0
            if m <= 0:
                continue
            if dmg:
                a.take_hit(dmg * m, "torso", "blast")
            if stun and isinstance(a, Enemy) and a.alive:
                a.stun_for(stun * (0.4 + m))
        d = math.hypot(p.x - x, p.y - y)
        if d < R and dmg:
            los = grid_los(f.solid, x, y, p.x, p.y)
            m = (1 - d / R) * (1 if los else 0.25)
            if m > 0:
                p.hurt(self, dmg * m * 0.8, x, y)

    def explode(self, g):
        f, p = self.f, self.player
        x, y = g.x, g.y
        if g.kind == "frag":
            self.audio.play("explosion", 1.0, pos=(x, y), maxd=45)
            self.fx_burst("fire", x, y, .3, 14, 1.5)
            self.fx_burst("debris", x, y, .3, 16, 1.5)
            self.fx_burst("dust", x, y, .3, 14, 2.0)
            self.shake = min(1, self.shake + 0.7 * clamp(1 - math.hypot(p.x - x, p.y - y) / 14, 0, 1))
            self.blast(x, y, 4.5, 170)
            self.noise(x, y, 30, "explosion")
        elif g.kind == "flash":
            self.audio.play("flashbang", 1.0, pos=(x, y), maxd=45)
            self.fx_burst("spark", x, y, .4, 12, 2)
            self.blast(x, y, 7.0, 0, stun=6.0)
            d = math.hypot(p.x - x, p.y - y)
            if d < 7.5 and (grid_los(f.solid, x, y, p.x, p.y) or d < 2):
                facing = math.cos(math.atan2(y - p.y, x - p.x) - p.angle)
                inten = (1 - d / 7.5) ** .7 * (1.0 if facing > 0.2 else 0.45)
                p.flash_t = max(p.flash_t, 5.0 * inten)
                p.flash_max = max(p.flash_t, 0.1)
            self.noise(x, y, 25, "explosion")
        elif g.kind == "smoke":
            self.audio.play("impact", 0.7, pos=(x, y))
            f.smokes.append(Smoke(x, y))

    def explode_charge(self, c):
        f, p = self.f, self.player
        d = c.door
        f.tiles[d.y][d.x] = FLOOR
        d.destroyed = True
        f.doors.pop((d.x, d.y), None)
        self.audio.play("explosion", 1.0, pos=(c.x, c.y), maxd=45)
        self.fx_burst("fire", c.x, c.y, .5, 10, 1.4)
        self.fx_burst("debris", c.x, c.y, .5, 18, 1.6)
        self.fx_burst("dust", c.x, c.y, .5, 16, 2.0)
        self.shake = min(1, self.shake + 0.6)
        self.blast(c.x, c.y, 3.6, 90, stun=3.5)
        self.noise(c.x, c.y, 35, "explosion")

    def update_grenades(self, dt):
        f = self.f
        for g in f.projectiles[:]:
            nx = g.x + g.vx * dt
            if f.solid(int(nx), int(g.y)):
                g.vx = -g.vx * 0.5
            else:
                g.x = nx
            ny = g.y + g.vy * dt
            if f.solid(int(g.x), int(ny)):
                g.vy = -g.vy * 0.5
            else:
                g.y = ny
            g.vz -= 9 * dt
            g.z += g.vz * dt
            if g.z <= 0.05:
                g.z = 0.05
                g.vz = -g.vz * 0.4 if abs(g.vz) > 0.7 else 0
                g.vx *= 0.6
                g.vy *= 0.6
            g.fuse -= dt
            if g.fuse <= 0:
                f.projectiles.remove(g)
                self.explode(g)
        for c in f.charges[:]:
            c.t -= dt
            c.beep -= dt
            if c.beep <= 0:
                c.beep = 0.5
                self.audio.play("beep_hi", 0.5, pos=(c.x, c.y))
            if c.t <= 0:
                f.charges.remove(c)
                self.explode_charge(c)
        for s in f.smokes[:]:
            s.life -= dt
            s.r = min(3.0, s.r + dt * 1.2) if s.life > 3 else s.r * (1 - dt * 0.4)
            if random.random() < dt * 14 and s.life > 3:
                a = random.random() * 6.283
                r = random.random() * s.r
                f.particles.append(Particle("puff", s.x + math.cos(a) * r, s.y + math.sin(a) * r, random.uniform(.15, .8),
                                     random.uniform(-.1, .1), random.uniform(-.1, .1), 0, random.uniform(5, 9),
                                     (190, 190, 195), random.uniform(.9, 1.5), 0))
            if s.life <= 0:
                f.smokes.remove(s)

    # ------------------------------------------------------------------ interaction
    def find_target(self):
        p, f = self.player, self.f
        best, bd = None, 9
        for c in f.civs:
            if c.alive and c.hostage and not c.freed:
                d = math.hypot(c.x - p.x, c.y - p.y)
                if d < 1.6 and d < bd:
                    best, bd = ("hostage", c), d
        for it in f.items:
            if it.used or it.kind not in ("intel", "terminal"):
                continue
            d = math.hypot(it.x - p.x, it.y - p.y)
            if d < 1.4 and d < bd:
                best, bd = (it.kind, it), d
        for e in f.enemies:
            if not e.alive and not e.hidden:
                d = math.hypot(e.x - p.x, e.y - p.y)
                if d < 1.3 and d < bd:
                    best, bd = ("corpse", e), d
        if best:
            return best
        for (sx, sy) in f.stairs:
            if math.hypot(sx + .5 - p.x, sy + .5 - p.y) < 1.9:
                return ("stairs", (sx, sy))
        dx, dy = math.cos(p.angle), math.sin(p.angle)
        t = 0.4
        while t <= 1.9:
            cx, cy = int(p.x + dx * t), int(p.y + dy * t)
            if 0 <= cx < f.w and 0 <= cy < f.h:
                tile = f.tiles[cy][cx]
                if tile == DOOR:
                    return ("door", f.doors[(cx, cy)])
                if tile in (STAIRS_UP, STAIRS_DOWN):
                    return ("stairs", (cx, cy))
                if T_SOLID[tile]:
                    break
            t += 0.25
        return None

    def handle_interaction(self, ctl, dt):
        tgt = self.find_target()
        self.prompt = ""
        self.hold_prog = None
        p = self.player
        if not tgt:
            self.hold_target = None
            return
        kind, obj = tgt
        if kind == "door":
            if obj.open < 0.3:
                self.prompt = "[F] Quick open   [hold F] Slow open   [V] Kick   [B] Breach"
                if ctl.use_tap:
                    self.open_door(obj, "quick")
                elif ctl.use_hold_cross:
                    self.open_door(obj, "slow")
            else:
                self.prompt = "[F] Close door"
                if ctl.use_tap:
                    self.open_door(obj, "close")
            if ctl.kick and obj.open < 0.3:
                self.open_door(obj, "kick")
            if ctl.breach:
                self.place_charge()
        elif kind == "stairs":
            typ = self.f.stairs[obj][0]
            self.prompt = "[F] Climb stairs" if typ == "up" else "[F] Descend stairs"
            if ctl.use_tap or ctl.use_hold_cross:
                self.change_floor(typ)
        elif kind == "corpse":
            can = not obj.stripped
            rk = RANK[obj.etype]
            self.prompt = ((f"[F] Take uniform: {obj.et['label']} (rank {rk})   " if can else "")
                           + "[hold F] Hide body")
            if ctl.use_tap and can:
                self.take_uniform(obj)
            elif ctl.use_hold_cross:
                obj.hidden = True
                self.audio.play("cloth", 0.6)
                self.msg("Body hidden", (200, 200, 200), 2)
        elif kind == "intel":
            self.prompt = "[F] Collect intel"
            if ctl.use_tap:
                obj.used = True
                self.stats["intel"] += 1
                self.audio.play("pickup", 0.8)
                self.msg("Intel collected", (120, 255, 150))
        else:
            need = 2.0 if kind == "hostage" else 5.0
            self.prompt = "[hold F] " + ("%s %s" % (self.hverb, self.hlabel) if kind == "hostage" else "Download data")
            if self.hold_target is not obj:
                self.hold_target = obj
                self.hold_prog = 0.0
                obj_prog = 0.0
            if ctl.use_down:
                prog = getattr(obj, "free_prog", None) if kind == "hostage" else obj.prog
                prog = (prog or 0.0) + dt / need
                if kind == "hostage":
                    obj.free_prog = prog
                else:
                    obj.prog = prog
                self.hold_prog = prog
                if prog >= 1.0:
                    if kind == "hostage":
                        obj.free()
                        self.stats["hostages_saved"] += 1
                        self.audio.play("clear", 0.8)
                        self.radio("%s secure. Keep moving." % self.hlabel.capitalize())
                    else:
                        obj.used = True
                        self.hacked = True
                        self.audio.play("clear", 0.8)
                        self.radio("Command: Data transfer complete.")
            else:
                if kind == "hostage":
                    obj.free_prog = 0.0
                else:
                    obj.prog = 0.0
                self.hold_prog = 0.0

    def change_floor(self, typ):
        fwd = self.stairs_forward(typ)
        ti = self.fi + (1 if fwd else -1)
        if ti < 0 or ti >= len(self.floors):
            self.msg("These stairs lead nowhere", (255, 200, 100), 2)
            return
        old = self.f
        new = self.floors[ti]
        pick = None
        for (sx, sy), (t2, arr) in new.stairs.items():
            if self.stairs_forward(t2) != fwd:
                pick = (sx, sy, arr)
                break
        if pick is None and new.stairs:
            (sx, sy), (t2, arr) = next(iter(new.stairs.items()))
            pick = (sx, sy, arr)
        if pick is None:
            self.msg("The stairs are blocked", (255, 200, 100), 2)
            return
        sx, sy, arr = pick
        p = self.player
        p.x, p.y = arr[0] + .5, arr[1] + .5
        p.angle = math.atan2(arr[1] - sy, arr[0] - sx)
        p.ex, p.ey = p.x, p.y
        p.vx = p.vy = 0.0
        self.fi, self.f = ti, new
        self.fade = 1.0
        self.audio.foot("concrete", 0.8)
        self.msg(new.name, (255, 255, 255), 3)
        for c in old.civs[:]:
            if c.alive and c.state == "follow":
                old.civs.remove(c)
                c.floor = new
                c.x, c.y = p.x + .5, p.y
                c.path = []
                new.civs.append(c)

    # ------------------------------------------------------------------ stealth: knife, uniforms, bodies
    def take_uniform(self, e):
        p = self.player
        rk = RANK[e.etype]
        p.disguise = dict(etype=e.etype, rank=rk, label=e.et["label"])
        e.stripped = True
        self.audio.play("cloth", 0.8)
        self.msg(f"Disguised as {e.et['label']} - rank {rk} ({RANK_NAME[rk]})", (255, 220, 120), 4)
        if self.cover_blown_t > 0:
            self.msg("Enemies are on alert - disguise won't work yet", (255, 150, 100), 3)

    def expose(self, src):
        p = self.player
        if p.disguise is None:
            return
        p.disguise = None
        self.msg("COVER BLOWN!", (255, 90, 70), 4)
        self.detected = True
        self.alert_allies(src, p.x, p.y, 16)

    def body_found(self, finder, body):
        body.found = True
        finder.say("Man down!", "v_shout2")
        self.msg("Body discovered!", (255, 150, 100), 3)
        for e in self.f.enemies:
            if e.alive and e is not finder and math.hypot(e.x - body.x, e.y - body.y) < 22:
                e.on_ally_alert(body.x, body.y, False)
        finder.inv_target = (body.x, body.y)
        finder.inv_wait = 0.1
        if finder.state in ("patrol", "guard", "search"):
            finder.set_state("investigate")
        finder.search_t = 8.0
        if self.player.disguise:
            self.cover_blown_t = max(self.cover_blown_t, 20.0)
            self.msg("Disguise compromised for a while", (255, 150, 100), 3)

    def melee(self):
        p, f = self.player, self.f
        if p.melee_cd > 0 or not p.alive:
            return
        p.melee_cd, p.knife_t = 0.75, 0.28
        self.audio.play("knife", 0.7)
        best, bd = None, 1.6
        for e in f.enemies:
            if not e.alive or e.hidden:
                continue
            d = math.hypot(e.x - p.x, e.y - p.y)
            if d < bd and abs(wrap_angle(math.atan2(e.y - p.y, e.x - p.x) - p.angle)) < 0.8:
                best, bd = e, d
        if best is None:
            return
        e = best
        behind = abs(wrap_angle(math.atan2(p.y - e.y, p.x - e.x) - e.angle)) > 1.8
        unaware = e.state in ("patrol", "guard", "investigate", "search") and e.awareness < 0.9
        fooled = p.disguise is not None and self.cover_blown_t <= 0 and e.sus < 0.95
        if e.stun > 0 or (unaware and (behind or fooled)):
            e.silent = True
            e.take_hit(9999, "torso", "knife")
            self.stats["knife"] += 1
            self.audio.play("stab", 0.6, pos=(e.x, e.y))
            self.msg("Silent takedown", (200, 255, 200), 2)
            self.fx_burst("blood", e.x, e.y, .5, 3, .5)
            for o in f.enemies:
                if o is e or not o.alive or o.hidden or o.stun > 0:
                    continue
                if math.hypot(o.x - e.x, o.y - e.y) < 14 and \
                        abs(wrap_angle(math.atan2(e.y - o.y, e.x - o.x) - o.angle)) < 1.2 and \
                        self.los(f, o.x, o.y, e.x, e.y):
                    self.msg("Takedown witnessed!", (255, 120, 100), 3)
                    o.awareness = 1.0
                    o.spot()
                    self.expose(o)
                    break
        else:
            self.audio.play("stab", 0.6, pos=(e.x, e.y))
            self.noise(p.x, p.y, 6, "kick", True)
            killed, _ = e.take_hit(55, "torso", "knife")
            if killed:
                self.stats["knife"] += 1
            self.hit_marker = 0.18

    # ------------------------------------------------------------------ rooms & objectives
    def track_rooms(self, dt):
        f, p = self.f, self.player
        room = f.room_at(p.x, p.y)
        if room is None or not room.clearable or room.cleared:
            return
        room.entered = True
        for (cx, cy) in room.corners:
            if (cx, cy) in room.seen:
                continue
            if math.hypot(cx + .5 - p.x, cy + .5 - p.y) < 11 and grid_los(f.sight_blocked, p.ex, p.ey, cx + .5, cy + .5):
                room.seen.add((cx, cy))
        if len(room.seen) >= 4:
            alive = any(e.alive and e.room == room.idx for e in f.enemies)
            if not alive:
                room.cleared = True
                self.stats["rooms"] += 1
                self.audio.play("clear", 0.6)
                self.radio(f"Room clear: {room.name}.")

    def eval_objectives(self):
        st = self.stats
        done_primary = True
        for o in self.level.objectives:
            k = o["kind"]
            if k == "kill_all":
                alive = self.hostile_alive()
                o["done"] = alive == 0
                o["progress"] = f"{self.total_enemies - alive}/{self.total_enemies}"
            elif k == "rescue":
                o["done"] = st["hostages_saved"] >= self.total_hostages
                o["progress"] = f"{st['hostages_saved']}/{self.total_hostages}"
            elif k == "kill_commander":
                cmds = [e for fl in self.floors for e in fl.enemies if e.etype == "commander"]
                o["done"] = all(not c.alive for c in cmds)
            elif k == "intel":
                o["done"] = st["intel"] >= o["n"]
                o["progress"] = f"{st['intel']}/{o['n']}"
            elif k == "hack":
                o["done"] = self.hacked
            elif k == "clear_rooms":
                o["progress"] = f"{st['rooms']}/{self.clearable}"
                o["done"] = self.clearable > 0 and st["rooms"] / self.clearable >= o["frac"]
            elif k == "no_hostage_loss":
                o["failed"] = st["hostages_lost"] > 0
            elif k == "no_civ_loss":
                o["failed"] = st["civ_killed"] > 0
            elif k == "no_alarm":
                o["failed"] = self.alarm or (self.mission == 2 and self.alerted_any())
            elif k == "par_time":
                o["failed"] = self.time > o["t"]
            elif k == "no_detect":
                o["failed"] = self.detected
            elif k == "silent_kills":
                o["done"] = st["knife"] >= o["n"]
                o["progress"] = f"{st['knife']}/{o['n']}"
        for o in self.level.objectives:
            if o["kind"] in AVOID:
                o["done"] = not o["failed"]
        prim = [o for o in self.level.objectives if o["primary"] and o["kind"] not in AVOID]
        prim_av = [o for o in self.level.objectives if o["primary"] and o["kind"] in AVOID]
        if any(o["failed"] for o in prim_av):
            self.finish(False, "A primary objective was failed.")
            return
        if prim and all(o["done"] for o in prim) and not self.extract_ready:
            self.extract_ready = True
            self.radio("Command: Objectives complete. Return to extraction point.")
            self.audio.play("clear", 0.8)

    def alerted_any(self):
        return any(e.alive and e.state in ("combat", "flank", "retreat") for fl in self.floors for e in fl.enemies)

    def check_extraction(self):
        if not self.extract_ready or self.fi != 0:
            return
        sx, sy, _ = self.floors[0].spawn
        if math.hypot(self.player.x - sx, self.player.y - sy) < 2.8:
            self.finish(True, "")

    def finish(self, success, reason):
        if self.state != "play":
            return
        self.eval_objectives_final()
        self.state = "success" if success else "fail"
        self.fail_reason = reason
        self.audio.play("clear" if success else "fail", 1.0)
        st = self.stats
        acc = st["hits"] / st["shots"] if st["shots"] else 0
        sec = sum(1 for o in self.level.objectives if not o["primary"] and o["done"])
        rooms = st["rooms"] / self.clearable if self.clearable else 1
        par = 240 * len(self.floors) + 120
        tb = clamp((par * 1.5 - self.time) / par, 0, 1) * 10
        score = (40 + sec * 10 + acc * 15 + (st["head"] / max(1, st["kills"])) * 5 + rooms * 15 + tb
                 - min(20, st["dmg_taken"] / 8) - st["civ_killed"] * 25)
        self.score = int(clamp(score, 0, 100))
        self.rating = "S" if self.score >= 85 else "A" if self.score >= 68 else "B" if self.score >= 50 else \
            "C" if self.score >= 32 else "D"

    def eval_objectives_final(self):
        self.eval_objectives_quiet()

    def eval_objectives_quiet(self):
        saved = self.extract_ready
        try:
            self.extract_ready = True  # suppress radio spam
            self.eval_objectives()
        finally:
            self.extract_ready = saved

    # ------------------------------------------------------------------ main update
    def update(self, dt, ctl):
        p, f = self.player, self.f
        self.fade = max(0, self.fade - dt * 1.6)
        self.shake = max(0, self.shake - dt * 2.5)
        self.hit_marker = max(0, self.hit_marker - dt)
        self.kill_marker = max(0, self.kill_marker - dt)
        for m in self.msgs:
            m["t"] -= dt
        self.msgs = [m for m in self.msgs if m["t"] > 0]
        for s in self.subs:
            s["t"] -= dt
        self.subs = [s for s in self.subs if s["t"] > 0]
        if self.state != "play":
            self.update_particles(dt)
            return
        while self.script and self.time >= self.script[0][0]:
            self.radio(self.script.pop(0)[1])
        self.time += dt
        self.sniper_prev = self.sniper_aiming
        self.sniper_aiming = set()
        p.update(self, ctl, dt)
        self.audio.set_listener(p.ex, p.ey, p.angle)
        # visibility
        ix, iy = int(p.x), int(p.y)
        L = f.light[iy][ix]
        vis = 0.2 + L * 1.1
        if p.flashlight:
            vis += 0.55
        if p.muzzle_t > 0:
            vis += 0.6
        if p.crouch > 0.5:
            vis -= 0.2
        if p.prone > 0.5:
            vis -= 0.3
        if p.sprint:
            vis += 0.25
        self.in_smoke = any(math.hypot(s.x - p.x, s.y - p.y) < s.r * 0.8 for s in f.smokes)
        self.vis = clamp(vis * (0.25 if self.in_smoke else 1.0), 0.15, 1.6)
        self.handle_interaction(ctl, dt)
        if ctl.melee:
            self.melee()
        if ctl.uniform and p.disguise:
            p.disguise = None
            self.audio.play("cloth", 0.7)
            self.msg("Uniform removed", (220, 220, 220), 2)
        if self.cover_blown_t > 0:
            self.cover_blown_t -= dt
            if self.cover_blown_t <= 0 and p.disguise and not self.alerted_any():
                self.msg("Things have calmed down - disguise works again", (160, 255, 180), 3)
        if self.alerted_any():
            self.detected = True
        if ctl.cycle:
            i = EQUIP_ORDER.index(p.sel)
            p.sel = EQUIP_ORDER[(i + 1) % len(EQUIP_ORDER)]
            self.audio.play("click", 0.4)
        if ctl.throw:
            self.throw()
        for d in f.doors.values():
            d.update(dt)
        for e in f.enemies:
            e.update(dt)
            if e.alive and e.moving and e.state in ("patrol", "investigate", "search", "combat", "flank"):
                e.anim_step = getattr(e, "anim_step", 0) + dt * e.speed
                if e.anim_step > 1.6:
                    e.anim_step = 0
                    self.audio.foot(self.surface_at(e.x, e.y), 0.55, pos=(e.x, e.y), maxd=15)
        for c in f.civs:
            c.update(dt)
        self.update_grenades(dt)
        self.update_particles(dt)
        # pickups
        for it in f.items:
            if it.used or it.kind in ("intel", "terminal"):
                continue
            if math.hypot(it.x - p.x, it.y - p.y) < 0.7:
                if it.kind == "medkit" and p.health < 100:
                    p.health = min(100, p.health + 50)
                    it.used = True
                    self.audio.play("heal", 0.8)
                    self.msg("Medkit used", (120, 255, 150), 2)
                elif it.kind == "vest" and p.armor < 100:
                    p.armor = 100
                    it.used = True
                    self.audio.play("pickup", 0.8)
                    self.msg("Armour restored", (120, 200, 255), 2)
                elif it.kind == "ammo":
                    for ws in p.ws_list:
                        ws.reserve += int(ws.data["mag"] * 0.5 * self.diff["ammo"] + 1)
                    p.equip["flash"] = min(4, p.equip["flash"] + (1 if random.random() < .3 else 0))
                    it.used = True
                    self.audio.play("pickup", 0.8)
                    self.msg("Ammunition collected", (255, 220, 120), 2)
        f.items = [i for i in f.items if not i.used or i.kind in ("intel", "terminal")]
        # explored cells
        self.explore_t -= dt
        if self.explore_t <= 0:
            self.explore_t = 0.3
            for yy in range(iy - 4, iy + 5):
                for xx in range(ix - 4, ix + 5):
                    if 0 <= xx < f.w and 0 <= yy < f.h and math.hypot(xx - p.x, yy - p.y) < 4.5:
                        if grid_los(f.sight_blocked, p.x, p.y, xx + .5, yy + .5):
                            f.explored.add((xx, yy))
            self.track_rooms(dt)
        self.obj_t -= dt
        if self.obj_t <= 0:
            self.obj_t = 0.4
            self.eval_objectives()
        self.check_extraction()
        # reinforcements
        if self.alarm and self.level.cfg.get("reinforce") and not self.reinf_done:
            self.alarm_t += dt
            if self.alarm_t > 12:
                self.reinf_done = True
                self.spawn_reinforcements()
        # ambient creaks
        self.amb_t -= dt
        if self.amb_t <= 0:
            self.amb_t = random.uniform(10, 22)
            a = random.random() * 6.283
            self.audio.play("amb_creak", 0.35, pos=(p.x + math.cos(a) * 8, p.y + math.sin(a) * 8))
        if not p.alive:
            self.finish(False, "You were killed in action.")

    def spawn_reinforcements(self):
        f, p = self.f, self.player
        cells = [(x, y) for y in range(f.h) for x in range(f.w)
                 if f.tiles[y][x] == FLOOR and math.hypot(x - p.x, y - p.y) > 12]
        if not cells:
            return
        self.radio("Command: Enemy reinforcements arriving!")
        for _ in range(3):
            c = random.choice(cells)
            e = Enemy(self, f, "rifleman", c[0] + .5, c[1] + .5, "guard", [], 0, 0.0)
            e.state = "combat"
            e.last_seen = (p.x, p.y)
            e.awareness = 1.2
            e.react_t = 0.5
            f.enemies.append(e)
            self.total_enemies += 1
