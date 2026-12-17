"""Actors: enemy soldiers with a state-machine AI, and civilians / hostages."""
import math
import random

from .level import DOOR, FLOOR
from .util import astar, clamp, wrap_angle

ETYPES = {
    "rifleman": dict(hp=60, armor=0, speed=2.2, dmg=8, burst=3, rate=.11, acc=.55, sight=18, mag=30, label="RIFLEMAN"),
    "heavy": dict(hp=150, armor=80, speed=1.5, dmg=11, burst=5, rate=.08, acc=.45, sight=16, mag=60, label="HEAVY"),
    "sniper": dict(hp=55, armor=0, speed=1.8, dmg=38, burst=1, rate=0, acc=.9, sight=34, mag=5, label="SNIPER"),
    "guard": dict(hp=75, armor=30, speed=2.0, dmg=9, burst=3, rate=.11, acc=.55, sight=17, mag=30, label="GUARD"),
    "commander": dict(hp=110, armor=50, speed=2.1, dmg=10, burst=3, rate=.10, acc=.6, sight=20, mag=30, label="COMMANDER"),
}
RANK = {"rifleman": 1, "guard": 2, "heavy": 2, "sniper": 3, "commander": 4}
RANK_NAME = {1: "PRIVATE", 2: "SERGEANT", 3: "OFFICER", 4: "COMMANDER"}
ROOM_RANK = {"hall": 2, "server": 3}      # restricted areas: minimum uniform rank
SHOUTS_CONTACT = ["Contact!", "Intruder!", "He's here!", "Open fire!", "Enemy spotted!"]
SHOUTS_HEAR = ["What was that?", "Check it out.", "Did you hear that?", "Someone's there."]
SHOUTS_HURT = ["Argh!", "I'm hit!", "Medic!"]


class Actor:
    radius = 0.22

    def __init__(self, world, floor, x, y, hp, speed):
        self.w, self.floor = world, floor
        self.x, self.y = x, y
        self.hp = self.maxhp = hp
        self.speed = speed
        self.angle = 0.0
        self.alive = True
        self.path, self.path_goal = [], None
        self.repath_t = 0.0
        self.stuck_t = 0.0
        self.no_path = False
        self.anim = random.random() * 6
        self.moving = False
        self.h = 0.95

    def nav_ok(self, x, y):
        f = self.floor
        if x < 0 or y < 0 or x >= f.w or y >= f.h:
            return False
        t = f.tiles[y][x]
        return t == FLOOR or t == DOOR

    def move_to(self, tx, ty, speed, dt, stop=0.3):
        d = math.hypot(tx - self.x, ty - self.y)
        if d < stop:
            self.path = []
            self.moving = False
            return True
        goal = (int(tx), int(ty))
        self.repath_t -= dt
        cell = (int(self.x), int(self.y))
        if self.path_goal != goal or self.stuck_t > 0.7 or (not self.path and self.repath_t <= 0 and cell != goal):
            self.path_goal = goal
            self.repath_t = 0.8 + random.random() * 0.5
            self.stuck_t = 0.0
            p = astar(self.nav_ok, cell, goal)
            self.no_path = p is None
            self.path = p or []
        if self.no_path:
            self.moving = False
            return True
        while self.path and math.hypot(self.path[0][0] - self.x, self.path[0][1] - self.y) < 0.3:
            self.path.pop(0)
        wx, wy = (self.path[0] if self.path else (tx, ty))
        self.step(wx, wy, speed, dt)
        return False

    def step(self, wx, wy, speed, dt):
        f = self.floor
        dx, dy = wx - self.x, wy - self.y
        d = math.hypot(dx, dy)
        if d < 1e-4:
            return
        ux, uy = dx / d, dy / d
        cx, cy = int(self.x + ux * 0.75), int(self.y + uy * 0.75)
        if 0 <= cx < f.w and 0 <= cy < f.h and f.tiles[cy][cx] == DOOR:
            door = f.doors[(cx, cy)]
            if door.open < 0.9 and door.target < 0.9:
                self.w.open_door(door, "quick", who=self)
            if door.open < 0.7:
                self.moving = False
                return
        ox, oy = self.x, self.y
        self.x, self.y = f.move(self.x, self.y, ux * speed * dt, uy * speed * dt, self.radius)
        moved = math.hypot(self.x - ox, self.y - oy)
        self.stuck_t = self.stuck_t + dt if moved < speed * dt * 0.3 else 0.0
        self.moving = moved > 1e-4
        self.anim += dt * speed * 2.2
        self.turn_to(math.atan2(uy, ux), 8.0, dt)

    def turn_to(self, target, rate, dt):
        d = wrap_angle(target - self.angle)
        self.angle += clamp(d, -rate * dt, rate * dt)


class Enemy(Actor):
    def __init__(self, world, floor, etype, x, y, role, wps, room, face):
        et = ETYPES[etype]
        super().__init__(world, floor, x, y, et["hp"], et["speed"])
        self.etype, self.et, self.armor = etype, et, et["armor"]
        self.role, self.wps, self.wp_i, self.room = role, wps, 0, room
        self.home = (x, y)
        self.angle = face
        self.state = "patrol" if (role == "patrol" and wps) else "guard"
        self.awareness = 0.0
        self.sees = False
        self.sense_t = random.random() * 0.2
        self.last_seen = None
        self.lost_t = 0.0
        self.mag, self.reload_t, self.burst, self.shot_cd, self.react_t = et["mag"], 0.0, 0, 0.6, 0.0
        self.crouched = False
        self.cover, self.cover_t, self.peek_t = None, 0.0, 1.0
        self.stun = 0.0
        self.hit_t = 0.0
        self.flash_t = 0.0
        self.inv_target, self.inv_wait, self.search_t, self.wait_t = None, 0.0, 0.0, 0.0
        self.voice_cd = 0.0
        self.flank_target, self.retreat_t, self.aim_t = None, 0.0, 0.0
        self.look_t, self.look_off = 0.0, 0.0
        self.under_fire = 0.0
        self.coord_t = 3.0
        self.search_pts = 0
        self.faceang = face
        self.sus = 0.0               # suspicion while the player wears a disguise
        self.stripped = False        # uniform already taken
        self.hidden = False          # body hidden away
        self.found = False           # body discovered by someone
        self.silent = False          # killed silently (knife)
        self.body_t = random.random() * 0.5

    # ------------------------------------------------------------ helpers
    @property
    def height(self):
        return 0.6 if self.crouched else 0.95

    def say(self, text, snd="v_shout1"):
        if self.voice_cd > 0:
            return
        self.voice_cd = 3.0
        self.w.speech(self, text, snd)

    def check_sight(self):
        w = self.w
        p = w.player
        dx, dy = p.ex - self.x, p.ey - self.y
        d = math.hypot(dx, dy)
        detect = self.et["sight"] * clamp(w.vis, 0.3, 1.3)
        if d > max(detect, 2.5):
            return False
        fov = 2.1 if self.state in ("combat", "flank", "retreat") else 1.15
        if abs(wrap_angle(math.atan2(dy, dx) - self.angle)) > fov:
            return False
        return w.los(self.floor, self.x, self.y, p.ex, p.ey)

    def set_state(self, s):
        self.state = s
        self.path = []
        self.path_goal = None

    # ------------------------------------------------------------ damage
    def take_hit(self, dmg, zone, src="player"):
        if not self.alive:
            return False, False
        head = zone == "head"
        if head:
            dmg *= 1.6 if self.etype == "heavy" else 2.6
        elif self.armor > 0:
            absorbed = min(self.armor, dmg * 0.6)
            self.armor -= absorbed
            dmg -= absorbed
        if zone == "legs":
            dmg *= 0.75
        self.hp -= dmg
        self.hit_t = 0.18
        self.under_fire = 3.0
        if self.hp <= 0:
            self.die(head)
            return True, head
        self.w.audio.play("flesh", 0.7, pos=(self.x, self.y))
        if self.voice_cd <= 0 and random.random() < .5:
            self.voice_cd = 1.5
            self.w.audio.play("v_hurt", 0.8, pos=(self.x, self.y))
        if self.state in ("patrol", "guard", "investigate", "search"):
            p = self.w.player
            self.last_seen = (p.x, p.y)
            self.set_state("combat")
            self.react_t = 0.25
            self.awareness = 1.5
            self.w.alert_allies(self, p.x, p.y, 14)
        elif self.hp < self.maxhp * 0.25 and self.etype not in ("sniper", "heavy") and self.state != "retreat":
            self.set_state("retreat")
            self.retreat_t = 5.0
            self.say("Fall back!", "v_shout3")
        return False, False

    def die(self, head=False):
        self.alive = False
        self.hp = 0
        self.w.on_enemy_killed(self, head)

    def stun_for(self, t):
        self.stun = max(self.stun, t)
        self.flash_t = self.stun
        self.path = []

    # ------------------------------------------------------------ update
    def update(self, dt):
        if not self.alive:
            return
        w = self.w
        p = w.player
        self.voice_cd -= dt
        self.hit_t -= dt
        self.under_fire = max(0, self.under_fire - dt)
        if self.stun > 0:
            self.stun -= dt
            self.moving = False
            if self.stun <= 0 and self.state in ("patrol", "guard"):
                self.state = "investigate"
                self.inv_target = (p.x, p.y)
            elif self.stun <= 0:
                self.set_state("combat")
                self.last_seen = (p.x, p.y)
            return
        self.sense_t -= dt
        if self.sense_t <= 0:
            self.sense_t = 0.1
            self.sees = self.check_sight()
        react = w.diff["react"]
        disg = p.disguise is not None and w.cover_blown_t <= 0
        self.body_t -= dt
        if self.body_t <= 0:
            self.body_t = 0.5
            for b in self.floor.enemies:
                if (not b.alive and not b.hidden and not b.found
                        and math.hypot(b.x - self.x, b.y - self.y) < 10
                        and abs(wrap_angle(math.atan2(b.y - self.y, b.x - self.x) - self.angle)) < 1.3
                        and w.los(self.floor, self.x, self.y, b.x, b.y)):
                    w.body_found(self, b)
                    break
        if self.sees and disg and self.state not in ("combat", "flank", "retreat"):
            self.disguise_check(dt)
            self.lost_t = 0.0
            self.awareness = max(0.0, self.awareness - 0.3 * dt)
        elif self.sees:
            d = math.hypot(p.x - self.x, p.y - self.y)
            rate = (0.9 + (1 - min(d / 20, 1)) * 1.6) * react
            if self.state in ("combat", "flank", "retreat"):
                rate *= 3
            self.awareness = min(1.5, self.awareness + rate * dt)
            self.last_seen = (p.ex, p.ey)
            self.lost_t = 0.0
            if self.awareness >= 1.0 and self.state not in ("combat", "retreat", "flank"):
                self.spot()
            elif self.awareness >= 0.45 and self.state in ("patrol", "guard", "search"):
                self.set_state("investigate")
                self.inv_target = self.last_seen
                self.inv_wait = 0.2
        else:
            self.awareness = max(0.0, self.awareness - 0.18 * dt)
            self.lost_t += dt
            self.sus = max(0.0, self.sus - 0.25 * dt)
        getattr(self, "st_" + self.state)(dt)
        self.anim += dt * (2 if self.moving else 0)

    def disguise_check(self, dt):
        """Player wears an enemy uniform: only odd behaviour, restricted areas or
        higher-ranked / same-faction scrutiny at close range raise suspicion."""
        w = self.w
        p = w.player
        d = math.hypot(p.x - self.x, p.y - self.y)
        rank_me = p.disguise["rank"]
        rank_en = RANK[self.etype]
        rate = 0.0
        room = self.floor.room_at(p.x, p.y)
        req = ROOM_RANK.get(room.kind, 0) if room else 0
        if req > rank_me:
            rate += 0.55
        if p.sprint or p.slide_t > 0:
            rate += 0.4
        if p.ads_t > 0.5 or p.muzzle_t > 0 or p.knife_t > 0:
            rate += 1.8
        if p.crouch > 0.6 or p.prone > 0.4:
            rate += 0.3
        if d < 2.8:
            rate += (0.10 + (rank_en - rank_me) * 0.10) if rank_en >= rank_me else 0.04
        if rate <= 0:
            self.sus = max(0.0, self.sus - 0.35 * dt)
            return
        before = self.sus
        self.sus += rate * dt
        if self.sus > 0.35:
            self.turn_to(math.atan2(p.y - self.y, p.x - self.x), 4, dt)
            if before <= 0.35:
                self.say("Hey, you there!" if req <= rank_me else "You can't be in here!", "v_shout3")
        if self.sus >= 1.0:
            self.say("Impostor!", "v_shout1")
            self.spot()
            w.expose(self)

    def spot(self):
        w = self.w
        self.set_state("combat")
        self.react_t = 0.55 / w.diff["react"] + random.random() * 0.25
        self.say(random.choice(SHOUTS_CONTACT), random.choice(["v_shout1", "v_shout2"]))
        w.alert_allies(self, w.player.x, w.player.y, 15)
        if self.etype == "commander":
            self.say("All units, contact!", "v_cmd")
            w.raise_alarm(self)

    def on_noise(self, x, y, kind, loud):
        if self.state in ("combat", "flank", "retreat") or self.stun > 0 or not self.alive:
            return
        self.awareness = max(self.awareness, 0.4)
        self.inv_target = (x, y)
        self.inv_wait = (0.3 + random.random() * 0.5) / self.w.diff["react"]
        if self.state != "investigate":
            self.set_state("investigate")
            self.say(random.choice(SHOUTS_HEAR), "v_shout3")
        self.search_t = 6.0 if kind == "gunshot" else 3.0

    def on_ally_alert(self, x, y, direct):
        if self.state in ("combat", "flank", "retreat") or self.stun > 0:
            return
        self.last_seen = (x, y)
        if direct and self.w.diff["coord"]:
            self.set_state("combat")
            self.react_t = 0.4
            self.awareness = 1.2
        else:
            self.inv_target = (x, y)
            self.inv_wait = 0.3
            self.set_state("investigate")
            self.search_t = 6.0
            self.awareness = max(self.awareness, 0.6)

    # ------------------------------------------------------------ states
    def st_guard(self, dt):
        self.look_t -= dt
        if self.look_t <= 0:
            self.look_t = 2.5 + random.random() * 2.5
            self.look_off = (random.random() - 0.5) * 1.4
        d = math.hypot(self.home[0] - self.x, self.home[1] - self.y)
        if d > 0.5:
            self.move_to(self.home[0], self.home[1], self.speed * 0.7, dt)
        else:
            self.moving = False
            self.turn_to(self.faceang + self.look_off, 1.2, dt)

    def st_patrol(self, dt):
        if not self.wps:
            return self.st_guard(dt)
        if self.wait_t > 0:
            self.wait_t -= dt
            self.moving = False
            return
        tx, ty = self.wps[self.wp_i]
        if self.move_to(tx, ty, self.speed * 0.55, dt):
            self.wp_i = (self.wp_i + 1) % len(self.wps)
            self.wait_t = 0.8 + random.random() * 1.5

    def st_investigate(self, dt):
        if self.inv_wait > 0:
            self.inv_wait -= dt
            if self.inv_target:
                self.turn_to(math.atan2(self.inv_target[1] - self.y, self.inv_target[0] - self.x), 5, dt)
            return
        tx, ty = self.inv_target or self.home
        if self.move_to(tx, ty, self.speed * 0.9, dt, 0.5):
            self.search_t -= dt
            self.angle += dt * 1.4
            if self.search_t <= 0:
                self.set_state("patrol" if self.wps else "guard")
        else:
            self.search_t = max(self.search_t, 3.0)

    def st_search(self, dt):
        self.search_t -= dt
        if self.search_t <= 0:
            self.awareness = 0.0
            self.set_state("patrol" if self.wps else "guard")
            return
        if self.inv_target is None or self.move_to(self.inv_target[0], self.inv_target[1], self.speed * 0.9, dt, 0.5):
            f = self.floor
            for _ in range(10):
                tx = self.x + random.uniform(-6, 6)
                ty = self.y + random.uniform(-6, 6)
                if self.nav_ok(int(tx), int(ty)):
                    self.inv_target = (tx, ty)
                    break

    def st_retreat(self, dt):
        p = self.w.player
        self.retreat_t -= dt
        if self.path == [] or self.path_goal is None:
            best, bd = None, 0
            for _ in range(14):
                tx = self.x + random.uniform(-9, 9)
                ty = self.y + random.uniform(-9, 9)
                if self.nav_ok(int(tx), int(ty)):
                    d = math.hypot(tx - p.x, ty - p.y)
                    if d > bd:
                        best, bd = (tx, ty), d
            if best:
                self.move_to(best[0], best[1], self.speed * 1.2, dt)
        else:
            self.move_to(self.path_goal[0] + .5, self.path_goal[1] + .5, self.speed * 1.2, dt)
        if self.retreat_t <= 0:
            self.set_state("combat")
            self.react_t = 0.3

    def st_flank(self, dt):
        if self.sees and self.w.dist_to_player(self) < 10:
            self.set_state("combat")
            return
        if self.flank_target is None or self.move_to(self.flank_target[0], self.flank_target[1], self.speed * 1.15, dt, 0.5):
            self.set_state("combat")

    def st_combat(self, dt):
        w = self.w
        p = w.player
        if self.etype == "sniper":
            return self.sniper(dt)
        if self.sees:
            self.turn_to(math.atan2(p.ey - self.y, p.ex - self.x), 9, dt)
            if self.react_t > 0:
                self.react_t -= dt
                return
            if self.coord_t > 0:
                self.coord_t -= dt
            elif self.etype == "commander" or (w.diff["coord"] and random.random() < .3):
                self.coord_t = 5.0
                w.coordinate(self)
            d = w.dist_to_player(self)
            moving = False
            if w.diff["cover"] or self.under_fire > 0:
                r = self.cover_logic(dt)
                moving = r == "move"
                if r == "in" and self.crouched:
                    return
            if not moving:
                self.try_shoot(dt)
                pref = 7.0
                if self.etype == "heavy":
                    pref = 5.0
                if self.cover is None or math.hypot(self.cover[0] - self.x, self.cover[1] - self.y) > .5:
                    if d > pref + 2:
                        self.move_to(p.x, p.y, self.speed * 0.8, dt, pref)
                    elif d < 3.0:
                        a = math.atan2(self.y - p.y, self.x - p.x)
                        self.step(self.x + math.cos(a), self.y + math.sin(a), self.speed * 0.6, dt)
                    else:
                        a = math.atan2(p.y - self.y, p.x - self.x) + math.pi / 2 * (1 if int(self.anim) % 2 else -1)
                        self.step(self.x + math.cos(a), self.y + math.sin(a), self.speed * 0.35, dt)
                        self.turn_to(math.atan2(p.ey - self.y, p.ex - self.x), 9, dt)
            if self.hp < self.maxhp * 0.25 and self.etype not in ("sniper", "heavy", "guard") and random.random() < dt:
                self.set_state("retreat")
                self.retreat_t = 5.0
                self.say("Fall back!", "v_shout3")
        else:
            self.crouched = False
            if self.reload_t > 0:
                self.reload_t -= dt
                if self.reload_t <= 0:
                    self.mag = self.et["mag"]
            ls = self.last_seen or (p.x, p.y)
            if self.lost_t > 3 and w.diff["coord"] and random.random() < dt * .4 and self.etype not in ("guard",):
                tgt = w.flank_point(self)
                if tgt:
                    self.flank_target = tgt
                    self.set_state("flank")
                    return
            if self.move_to(ls[0], ls[1], self.speed, dt, 0.6) or self.lost_t > 6:
                self.set_state("search")
                self.inv_target = ls
                self.search_t = 12.0

    def sniper(self, dt):
        p = self.w.player
        self.shot_cd -= dt
        if self.sees:
            self.turn_to(math.atan2(p.ey - self.y, p.ex - self.x), 6, dt)
            self.aim_t += dt
            self.w.sniper_aiming.add(self)
            if self.aim_t >= 1.4 / self.w.diff["react"] ** .5 and self.shot_cd <= 0:
                self.aim_t = 0
                self.shot_cd = 2.8
                self.w.enemy_shoot(self)
        else:
            self.aim_t = max(0, self.aim_t - dt)
            if self.lost_t > 5:
                self.awareness = 0
                self.set_state("guard")

    def try_shoot(self, dt):
        et = self.et
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                self.mag = et["mag"]
            return
        if self.mag <= 0:
            self.reload_t = 2.6
            self.say("Reloading!", "v_shout3")
            self.w.audio.play("reload", 0.7, pos=(self.x, self.y))
            return
        self.shot_cd -= dt
        if self.shot_cd > 0:
            return
        if self.burst <= 0:
            self.burst = et["burst"]
        self.burst -= 1
        self.mag -= 1
        self.flash_t = 0.07
        self.w.enemy_shoot(self)
        if self.burst > 0:
            self.shot_cd = et["rate"]
        else:
            self.shot_cd = (0.55 + random.random() * 0.9) / (0.5 + 0.5 * self.w.diff["react"])

    def cover_logic(self, dt):
        self.cover_t -= dt
        if self.cover is None or self.cover_t <= 0:
            self.cover = self.w.find_cover(self)
            self.cover_t = 4 + random.random() * 2
            self.peek_t = 0.5
        if not self.cover:
            self.crouched = False
            return None
        cx, cy = self.cover
        if math.hypot(cx - self.x, cy - self.y) > 0.35:
            self.crouched = False
            self.move_to(cx, cy, self.speed * 1.2, dt, 0.3)
            return "move"
        self.peek_t -= dt
        if self.peek_t <= 0:
            self.crouched = not self.crouched
            self.peek_t = random.uniform(1.0, 2.0)
        return "in"


class Civilian(Actor):
    def __init__(self, world, floor, x, y, hostage, room):
        super().__init__(world, floor, x, y, 30, 2.4)
        self.hostage = hostage
        self.room = room
        self.state = "kneel" if hostage else "cower"
        self.freed = False
        self.free_prog = 0.0
        self.h = 0.6 if hostage else 0.95

    @property
    def height(self):
        return self.h

    def take_hit(self, dmg, zone, src="player"):
        if not self.alive:
            return False, False
        self.hp -= dmg * (2 if zone == "head" else 1)
        if self.hp <= 0:
            self.alive = False
            self.w.on_civ_killed(self)
            return True, False
        return False, False

    def free(self):
        self.freed = True
        self.state = "follow"
        self.h = 0.95

    def update(self, dt):
        if not self.alive:
            return
        if self.state == "follow":
            p = self.w.player
            d = math.hypot(p.x - self.x, p.y - self.y)
            if d > 2.2:
                self.move_to(p.x, p.y, self.speed, dt, 1.8)
            else:
                self.moving = False
