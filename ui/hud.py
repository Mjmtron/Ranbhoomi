"""First-person weapon view, HUD, overlays and the tactical map."""
import math

import pygame

from render.proc_assets import PAL
from sim.level import DOOR, FLOOR, T_SOLID
from sim.util import clamp, wrap_angle
from sim.weapons import EQUIP_NAMES

WEAPON_STYLE = {
    # length, barrel colour, body colour, handguard colour, mag, scope, pistol-like
    "M4": dict(L=95, body=(40, 40, 44), guard=(34, 34, 38), mag="straight", scope=False, w=1.0),
    "AK": dict(L=98, body=(44, 40, 36), guard=(120, 76, 40), mag="curved", scope=False, w=1.05),
    "MP5": dict(L=70, body=(36, 36, 40), guard=(30, 30, 34), mag="curved", scope=False, w=1.0),
    "SHOTGUN": dict(L=110, body=(50, 46, 42), guard=(110, 70, 40), mag="none", scope=False, w=1.1),
    "PISTOL": dict(L=42, body=(46, 46, 50), guard=(40, 40, 44), mag="none", scope=False, w=0.9),
    "SNIPER": dict(L=125, body=(48, 52, 40), guard=(60, 66, 48), mag="none", scope=True, w=1.0),
}
SKINC = (190, 150, 120)
GLOVE = (28, 28, 30)


class Hud:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.f_s = pygame.font.Font(None, max(16, H // 40))
        self.f_m = pygame.font.Font(None, max(20, H // 28))
        self.f_l = pygame.font.Font(None, max(32, H // 14))
        self.f_xl = pygame.font.Font(None, max(48, H // 8))
        self.vignette = self._vignette()
        self.t = 0.0
        self.show_weapon_sprite = False     # the 3D viewmodel replaces the 2D weapon art

    def _vignette(self):
        W, H = self.W, self.H
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        for i in range(24):
            a = int(200 * (1 - i / 24) ** 2.2)
            pygame.draw.rect(s, (200, 0, 0, a), (i * 5, i * 3, W - i * 10, H - i * 6), 6)
        return s

    def text(self, screen, s, font, pos, color=(235, 235, 235), anchor="tl", shadow=True):
        img = font.render(s, True, color)
        r = img.get_rect()
        setattr(r, {"tl": "topleft", "tc": "midtop", "tr": "topright", "bl": "bottomleft", "bc": "midbottom",
                    "br": "bottomright", "c": "center", "ml": "midleft"}[anchor], pos)
        if shadow:
            screen.blit(font.render(s, True, (0, 0, 0)), r.move(2, 2))
        screen.blit(img, r)
        return r

    # ------------------------------------------------------------------ weapon
    def draw_weapon(self, screen, w):
        p = w.player
        W, H = self.W, self.H
        wid = p.ws.id
        st = WEAPON_STYLE[wid]
        ads = p.ads_t
        if wid == "SNIPER" and ads > 0.6:
            return
        u = H / 100.0
        hipx, hipy = W * 0.70, H * 1.0
        adsx, ady = W * 0.5, H * 1.03
        x = hipx + (adsx - hipx) * ads
        y = hipy + (ady - hipy) * ads
        bob = math.sin(p.bob_t) if p.speed > 0.4 else 0.0
        sc = 1.0 - ads * 0.18
        x += bob * u * 0.9 * (1 - ads * 0.8) + p.lean * -u * 3
        y += abs(math.cos(p.bob_t)) * u * 0.9 * (1 - ads * 0.8) * min(1, p.speed / 3)
        if p.sprint:
            x -= u * 8
            y += u * 8
        if p.slide_t > 0:
            x += u * 6
            y += u * 6
        y += p.kickback * u * 5
        if p.knife_t > 0:
            y += math.sin(math.pi * (1 - p.knife_t / 0.28)) * u * 30
        if p.switch_t > 0:
            y += math.sin(math.pi * (1 - p.switch_t / 0.55)) * u * 45
        elif p.reload_t > 0 and not p.ws.data.get("per_shell"):
            frac = 1 - p.reload_t / p.ws.data["reload"]
            y += math.sin(math.pi * frac) * u * 28
            x += math.sin(math.pi * frac) * u * 6
        k = u * sc * 0.72
        bl = st["L"]
        # orient the weapon so the barrel axis points exactly at the crosshair
        tx, ty = W / 2.0, H / 2.0 - p.kick * (H / 180.0) * 0.6
        dxv, dyv = tx - x, ty - y
        dist = math.hypot(dxv, dyv)
        theta = math.atan2(dxv, -dyv)
        ct, sn = math.cos(theta), math.sin(theta)
        tip_frac = 0.60 * (1 - ads) + 0.96 * ads
        ls = tip_frac * dist / (bl * k)
        wf = 1.9 * k * min(1.0, max(0.55, ls))

        def P(px, py):
            lx, ly = px * wf, py * k * ls
            return (int(x + lx * ct - ly * sn), int(y + lx * sn + ly * ct))

        D = pygame.draw
        hand = GLOVE
        if p.disguise:
            hand = PAL[p.disguise["etype"]]["uni"]
        if p.knife_t > 0:
            self._knife(screen, p, hand)
            return
        if st["mag"] == "straight":
            D.polygon(screen, (28, 28, 30), [P(-3, -10), P(4, -10), P(5, 8), P(-2, 8)])
        elif st["mag"] == "curved":
            D.polygon(screen, (28, 28, 30), [P(-3, -12), P(4, -12), P(8, 8), P(1, 10)])
        D.polygon(screen, st["body"], [P(-5, 3), P(6, 3), P(4.5, -bl * 0.42), P(-4, -bl * 0.42)])
        D.polygon(screen, st["guard"], [P(-4, -bl * 0.4), P(4, -bl * 0.4), P(3, -bl * 0.72), P(-3, -bl * 0.72)])
        D.polygon(screen, (22, 22, 24), [P(-1.2, -bl * 0.7), P(1.2, -bl * 0.7), P(.9, -bl), P(-.9, -bl)])
        D.polygon(screen, (60, 60, 64), [P(-4.5, 3), P(-2.2, 3), P(-1.7, -bl * 0.42), P(-3.4, -bl * 0.42)])
        if wid == "SHOTGUN":
            D.polygon(screen, (110, 70, 40), [P(-4.5, -bl * 0.45), P(4.5, -bl * 0.45), P(4, -bl * 0.6), P(-4, -bl * 0.6)])
        if p.ws.supp:
            D.polygon(screen, (30, 30, 34), [P(-2.6, -bl * 0.62), P(2.6, -bl * 0.62), P(2.6, -bl * 1.0), P(-2.6, -bl * 1.0)])
        if st["scope"]:
            D.polygon(screen, (20, 20, 22), [P(-3, -bl * 0.3), P(3, -bl * 0.3), P(3, -bl * 0.6), P(-3, -bl * 0.6)])
            sx0, sy0 = P(0, -bl * 0.31)
            D.circle(screen, (50, 90, 130), (sx0, sy0), max(2, int(k * 2)))
        fx, fy = P(0, -bl)
        D.rect(screen, (10, 10, 10), (fx - 1, fy - int(k * 1.5), 3, int(k * 3)))
        # hands (sleeves take the colour of the stolen uniform)
        if wid == "PISTOL":
            hx, hy = P(-3, -6)
            D.ellipse(screen, hand, pygame.Rect(hx - int(8 * k), hy - int(8 * k), int(16 * k), int(18 * k)))
            hx, hy = P(0, -16)
            D.ellipse(screen, SKINC, pygame.Rect(hx - int(4 * k), hy - int(3 * k), int(8 * k), int(7 * k)))
        else:
            hx, hy = P(-2, -bl * 0.55)
            D.ellipse(screen, hand, pygame.Rect(hx - int(9 * k), hy - int(11 * k), int(18 * k), int(22 * k)))
            hx, hy = P(0, -4)
            D.ellipse(screen, hand, pygame.Rect(hx - int(8 * k), hy - int(11 * k), int(16 * k), int(22 * k)))
        if p.muzzle_t > 0:
            mx, my = fx, fy
            r = int(k * (9 if wid in ("SHOTGUN", "SNIPER") else 6))
            if p.ws.supp:
                r = int(r * 0.35)
            pts = []
            for i in range(10):
                a = i * math.pi / 5
                rr = r * (1.0 if i % 2 == 0 else 0.45)
                pts.append((mx + math.cos(a) * rr * 1.2, my + math.sin(a) * rr))
            D.polygon(screen, (255, 235, 150), pts)
            D.circle(screen, (255, 255, 230), (int(mx), int(my)), max(1, int(r * 0.4)))
            if ads < 0.9 and not p.ws.supp:       # tracer toward the point of aim
                ex, ey = mx + (tx - mx) * 0.45, my + (ty - my) * 0.45
                D.line(screen, (255, 240, 170), (mx, my), (int(ex), int(ey)), 2)

    def _knife(self, screen, p, hand):
        W, H = self.W, self.H
        frac = 1 - p.knife_t / 0.28
        x = W * (0.82 - 0.5 * frac)
        y = H * (0.95 - 0.45 * math.sin(math.pi * frac * 0.9))
        ang = math.radians(-70 + 60 * frac)
        L = H * 0.32
        ex, ey = x + math.sin(ang) * L, y - math.cos(ang) * L
        pygame.draw.line(screen, (190, 195, 205), (x, y), (ex, ey), max(4, H // 90))
        pygame.draw.line(screen, (240, 240, 250), (x + 2, y), (ex + 2, ey), 1)
        pygame.draw.line(screen, (30, 28, 26), (x, y), (x - math.sin(ang) * H * 0.07, y + math.cos(ang) * H * 0.07),
                         max(6, H // 60))
        pygame.draw.circle(screen, hand, (int(x), int(y + H * 0.02)), int(H * 0.05))

    def draw_scope(self, screen, w):
        p = w.player
        if p.ws.id != "SNIPER" or p.ads_t < 0.6:
            return
        W, H = self.W, self.H
        a = int(255 * clamp((p.ads_t - 0.6) / 0.3, 0, 1))
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 0, a))
        pygame.draw.circle(s, (0, 0, 0, 0), (W // 2, H // 2), int(H * 0.46))
        screen.blit(s, (0, 0))
        pygame.draw.circle(screen, (0, 0, 0), (W // 2, H // 2), int(H * 0.46), 4)
        pygame.draw.line(screen, (0, 0, 0), (W // 2 - H * .45, H // 2), (W // 2 + H * .45, H // 2), 2)
        pygame.draw.line(screen, (0, 0, 0), (W // 2, H // 2 - H * .45), (W // 2, H // 2 + H * .45), 2)
        pygame.draw.circle(screen, (200, 20, 20), (W // 2, H // 2), 3)

    # ------------------------------------------------------------------ main HUD
    def draw(self, screen, w, dt, show_obj_full=False):
        self.t += dt
        p = w.player
        W, H = self.W, self.H
        diff = w.diff
        cx, cy = W // 2, H // 2
        if self.show_weapon_sprite:
            self.draw_weapon(screen, w)
        self.draw_scope(screen, w)
        # smoke tint
        if w.in_smoke:
            s = pygame.Surface((W, H), pygame.SRCALPHA)
            s.fill((150, 150, 155, 90))
            screen.blit(s, (0, 0))
        # low health vignette
        if p.health < 45:
            self.vignette.set_alpha(int(255 * (1 - p.health / 45) * (0.7 + 0.3 * math.sin(self.t * 6))))
            screen.blit(self.vignette, (0, 0))
        # crosshair
        if p.ads_t < 0.5 or p.ws.id != "SNIPER":
            spread = (6 + p.recoil * 4 + p.speed * 2.5) * (1 - p.ads_t * 0.7) * H / 720
            col = (255, 255, 255) if w.hit_marker <= 0 else ((255, 60, 60) if w.kill_marker > 0 else (255, 230, 120))
            if p.ads_t < 0.8 or p.ws.id == "PISTOL":
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    a = (cx + dx * (spread + 3), cy + dy * (spread + 3))
                    b = (cx + dx * (spread + 11), cy + dy * (spread + 11))
                    pygame.draw.line(screen, (0, 0, 0), (a[0] + 1, a[1] + 1), (b[0] + 1, b[1] + 1), 3)
                    pygame.draw.line(screen, col, a, b, 2)
            pygame.draw.circle(screen, col, (cx, cy), 2)
            if w.hit_marker > 0:
                r = 12
                for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                    pygame.draw.line(screen, col, (cx + sx * 6, cy + sy * 6), (cx + sx * r, cy + sy * r), 2)
        # damage indicators
        for ang, life in p.hit_dirs:
            rel = wrap_angle(ang - p.angle)
            R = H * 0.22
            px, py = cx + math.sin(rel) * R, cy - math.cos(rel) * R
            s = pygame.Surface((90, 90), pygame.SRCALPHA)
            pygame.draw.polygon(s, (220, 20, 20, int(220 * clamp(life, 0, 1))),
                                [(45 + math.sin(rel) * 40, 45 - math.cos(rel) * 40),
                                 (45 + math.sin(rel + 2.6) * 18, 45 - math.cos(rel + 2.6) * 18),
                                 (45 + math.sin(rel - 2.6) * 18, 45 - math.cos(rel - 2.6) * 18)])
            screen.blit(s, (px - 45, py - 45))
        # enemy alert indicators
        if diff["hud"]:
            for e in w.f.enemies:
                if not e.alive:
                    continue
                if e.state in ("combat", "flank") or e.awareness > 0.35 or e.state == "investigate":
                    rel = wrap_angle(math.atan2(e.y - p.y, e.x - p.x) - p.angle)
                    if abs(rel) < 0.35 and e.sees:
                        pass
                    R = H * 0.34
                    px, py = cx + math.sin(rel) * R, cy - math.cos(rel) * R * 0.9
                    hot = e.state in ("combat", "flank")
                    col = (255, 60, 60) if hot else (255, 210, 60)
                    self.text(screen, "!" if hot else "?", self.f_m, (px, py), col, "c")
        for e in w.f.enemies:
            if e.alive and e.sus > 0.25:
                rel = wrap_angle(math.atan2(e.y - p.y, e.x - p.x) - p.angle)
                R = H * 0.30
                px, py = cx + math.sin(rel) * R, cy - math.cos(rel) * R * 0.9
                self.text(screen, "?" if e.sus < 0.7 else "??", self.f_l, (px, py), (255, 150, 40), "c")
        # stance / disguise
        stance = "SLIDE" if p.slide_t > 0 else "PRONE" if p.prone > 0.5 else "CROUCH" if p.crouch > 0.5 else ""
        if stance:
            self.text(screen, stance, self.f_s, (W * 0.03, H * 0.95 - 58), (200, 220, 255), "tl")
        if p.disguise:
            from sim.enemy import RANK_NAME
            rk = p.disguise["rank"]
            bad = w.cover_blown_t > 0
            col = (255, 150, 90) if bad else (120, 255, 170)
            msg = f"DISGUISE: {p.disguise['label']}  {'*' * rk}  RANK {rk} ({RANK_NAME[rk]})"
            self.text(screen, msg, self.f_s, (W * 0.03, H * 0.62), col, "tl")
            self.text(screen, "COMPROMISED - enemies on alert" if bad else "[U] remove uniform", self.f_s,
                      (W * 0.03, H * 0.62 + H * 0.03), col, "tl")
        elif w.stealth:
            self.text(screen, "NO DISGUISE - knife [X], take uniforms with [F]", self.f_s, (W * 0.03, H * 0.62),
                      (200, 200, 200), "tl")
        # sniper warning
        if w.sniper_prev:
            if int(self.t * 6) % 2 == 0:
                self.text(screen, "SNIPER LOCKED ON - TAKE COVER", self.f_m, (cx, H * 0.2), (255, 60, 60), "c")
        # compass
        self.draw_compass(screen, w)
        # status bottom-left
        bx, by = W * 0.03, H * 0.95
        if diff["hud"]:
            pygame.draw.rect(screen, (0, 0, 0), (bx - 2, by - 46, 224, 40))
            pygame.draw.rect(screen, (50, 15, 15), (bx, by - 44, 220, 16))
            pygame.draw.rect(screen, (190, 40, 40) if p.health > 30 else (255, 80, 40),
                             (bx, by - 44, 220 * p.health / 100, 16))
            pygame.draw.rect(screen, (15, 25, 45), (bx, by - 24, 220, 14))
            pygame.draw.rect(screen, (70, 130, 210), (bx, by - 24, 220 * p.armor / 100, 14))
            self.text(screen, f"HP {int(p.health)}", self.f_s, (bx + 6, by - 44), (255, 255, 255))
            self.text(screen, f"ARMOR {int(p.armor)}", self.f_s, (bx + 6, by - 24), (255, 255, 255))
        else:
            st = "WOUNDED" if p.health < 60 else "CRITICAL" if p.health < 30 else ""
            if st:
                self.text(screen, st, self.f_m, (bx, by - 20), (255, 90, 90))
        # ammo bottom-right
        ws = p.ws
        wp = ws.data
        ar = W * 0.97
        ay = H * 0.95
        if diff["hud"]:
            col = (255, 255, 255) if ws.mag > wp["mag"] * 0.25 else (255, 100, 80)
            self.text(screen, f"{ws.mag}", self.f_xl, (ar - 100, ay - 20), col, "br")
            self.text(screen, f"/ {ws.reserve}", self.f_l, (ar, ay - 20), (190, 190, 190), "br")
        else:
            fill = ws.mag / wp["mag"]
            lab = "EMPTY" if ws.mag == 0 else "LOW" if fill < .3 else "HALF" if fill < .7 else "FULL"
            self.text(screen, lab, self.f_l, (ar, ay - 20), (230, 230, 230), "br")
        self.text(screen, wp["name"] + (" [SUPPRESSED]" if ws.supp else ""), self.f_m, (ar, ay + 2), (210, 210, 210), "br")
        eq = " ".join(f"{EQUIP_NAMES[k][:5]}:{v}" if k != p.sel else f"[{EQUIP_NAMES[k][:5]}:{v}]"
                      for k, v in p.equip.items())
        self.text(screen, eq + "  (Z cycle, G throw)", self.f_s, (ar, ay - 70), (200, 200, 160), "br")
        if p.reload_t > 0:
            self.text(screen, "RELOADING", self.f_m, (cx, cy + H * 0.12), (255, 220, 120), "c")
        elif diff["hud"] and ws.mag == 0:
            self.text(screen, "RELOAD [R]", self.f_m, (cx, cy + H * 0.12), (255, 100, 80), "c")
        if p.flashlight:
            self.text(screen, "LIGHT", self.f_s, (ar, ay - 90), (255, 240, 150), "br")
        # objectives
        self.draw_objectives(screen, w, show_obj_full)
        # prompt
        if w.prompt:
            self.text(screen, w.prompt, self.f_m, (cx, H * 0.72), (255, 255, 255), "c")
            if w.hold_prog is not None and w.hold_prog > 0:
                pygame.draw.rect(screen, (0, 0, 0), (cx - 82, H * 0.75 - 2, 164, 14))
                pygame.draw.rect(screen, (80, 220, 120), (cx - 80, H * 0.75, 160 * min(1, w.hold_prog), 10))
        # messages and subtitles
        y = H * 0.82
        for m in w.msgs[-4:]:
            self.text(screen, m["text"], self.f_m, (cx, y), m["color"], "c")
            y += H * 0.035
        y = H * 0.9
        for s in w.subs[-2:]:
            self.text(screen, f'{s["who"]}: {s["text"]}', self.f_s, (cx, y), (255, 150, 150), "c")
            y += H * 0.03
        # extraction hint
        if w.extract_ready:
            if w.fi != 0:
                msg = "RETURN TO THE GROUND FLOOR"
            else:
                sx, sy, _ = w.floors[0].spawn
                rel = wrap_angle(math.atan2(sy - p.y, sx - p.x) - p.angle)
                dist = math.hypot(sx - p.x, sy - p.y)
                arrow = "^" if abs(rel) < 0.5 else (">" if rel > 0 and rel < 2.5 else "<" if rel < 0 and rel > -2.5 else "v")
                msg = f"EXTRACTION {arrow} {int(dist)}m"
            self.text(screen, msg, self.f_m, (cx, H * 0.09), (120, 255, 150), "c")
        # flash blind
        if p.flash_t > 0:
            a = int(255 * clamp(p.flash_t / max(0.1, min(p.flash_max, 2.0)), 0, 1))
            s = pygame.Surface((W, H))
            s.fill((255, 255, 255))
            s.set_alpha(a)
            screen.blit(s, (0, 0))
        if w.fade > 0:
            s = pygame.Surface((W, H))
            s.set_alpha(int(255 * w.fade))
            screen.blit(s, (0, 0))

    def draw_compass(self, screen, w):
        p = w.player
        W, H = self.W, self.H
        heading = (math.degrees(p.angle) + 90) % 360
        cx, y = W // 2, int(H * 0.03)
        span = 100.0
        pw = W * 0.26
        for d in range(-60, 61, 5):
            deg = (round(heading / 5) * 5 + d) % 360
            off = (((deg - heading) + 180) % 360 - 180)
            if abs(off) > span / 2 * 1.0:
                continue
            x = cx + off / span * pw * 2
            card = {0: "N", 90: "E", 180: "S", 270: "W"}.get(int(deg))
            alpha = 1 - abs(off) / (span / 2)
            c = int(60 + 170 * alpha)
            if card:
                self.text(screen, card, self.f_m, (x, y), (c, c, c), "tc")
            elif int(deg) % 15 == 0:
                pygame.draw.line(screen, (c, c, c), (x, y + 4), (x, y + 14), 2)
        pygame.draw.polygon(screen, (255, 200, 60), [(cx - 5, y + 30), (cx + 5, y + 30), (cx, y + 22)])

    def draw_objectives(self, screen, w, full):
        W, H = self.W, self.H
        x, y = int(W * 0.02), int(H * 0.04)
        diff = w.diff
        objs = w.level.objectives
        if not diff["hud"] and not full:
            return
        self.text(screen, w.level.title, self.f_s, (x, y), (255, 200, 80))
        y += H * 0.035
        for o in objs:
            if not full and not o["primary"] and diff["hud"] and not o["done"] and not o["failed"]:
                if not full:
                    continue
            mark = "[X]" if o["done"] and not (o["kind"] in ("no_alarm", "no_civ_loss", "no_hostage_loss", "par_time")) \
                else "[!]" if o["failed"] else "[ ]"
            col = (120, 255, 150) if o["done"] and not o["failed"] else (255, 110, 100) if o["failed"] else (230, 230, 230)
            if o["kind"] in ("no_alarm", "no_civ_loss", "no_hostage_loss", "par_time") and not o["failed"]:
                mark, col = "[-]", (200, 200, 150)
            pr = o["progress"]
            txt = f"{mark} {o['text']}" + (f"  {pr}" if pr else "")
            self.text(screen, txt, self.f_s, (x, y), col)
            y += H * 0.03
        if diff["hud"]:
            total = max(1, w.total_enemies)
            frac = 1 - w.hostile_alive() / total
            pygame.draw.rect(screen, (0, 0, 0), (x - 2, y + 2, 164, 10))
            pygame.draw.rect(screen, (200, 170, 60), (x, y + 4, 160 * frac, 6))

    # ------------------------------------------------------------------ tactical map
    def draw_map(self, screen, w):
        f = w.f
        p = w.player
        W, H = self.W, self.H
        s = pygame.Surface((W, H), pygame.SRCALPHA)
        s.fill((0, 0, 0, 200))
        screen.blit(s, (0, 0))
        cell = int(min((W * 0.8) / f.w, (H * 0.75) / f.h))
        ox, oy = (W - cell * f.w) // 2, (H - cell * f.h) // 2 + 20
        for (x, y) in f.explored:
            t = f.tiles[y][x]
            if t == FLOOR:
                col = (60, 66, 72)
                r = f.room_at(x + .5, y + .5)
                if r and r.cleared:
                    col = (45, 90, 60)
            elif t == DOOR:
                col = (190, 140, 60)
            elif T_SOLID[t]:
                col = (150, 150, 155)
            else:
                col = (90, 90, 95)
            pygame.draw.rect(screen, col, (ox + x * cell, oy + y * cell, cell, cell))
        for c in f.civs:
            if c.alive and c.freed:
                pygame.draw.circle(screen, (90, 200, 255), (ox + int(c.x * cell), oy + int(c.y * cell)), 3)
        px, py = ox + p.x * cell, oy + p.y * cell
        pygame.draw.polygon(screen, (80, 255, 120), [
            (px + math.cos(p.angle) * 7, py + math.sin(p.angle) * 7),
            (px + math.cos(p.angle + 2.5) * 5, py + math.sin(p.angle + 2.5) * 5),
            (px + math.cos(p.angle - 2.5) * 5, py + math.sin(p.angle - 2.5) * 5)])
        sx, sy, _ = w.floors[0].spawn
        if w.fi == 0:
            pygame.draw.circle(screen, (255, 220, 80), (ox + int(sx * cell), oy + int(sy * cell)), 4, 1)
        self.text(screen, f"TACTICAL MAP - {f.name}    [M] close", self.f_m, (W // 2, int(H * 0.04)), (255, 255, 255), "tc")
        self.text(screen, "Green = cleared room   Orange = door   Yellow ring = extraction", self.f_s,
                  (W // 2, H - 30), (200, 200, 200), "c")
