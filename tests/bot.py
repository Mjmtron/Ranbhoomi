"""Simple autoplay bot used by the automated tests."""
import math
import random


def bot_controls(w, c, t):
    p, f = w.player, w.f
    best, bd = None, 99
    for e in f.enemies:
        if e.alive:
            d = math.hypot(e.x - p.x, e.y - p.y)
            if d < bd and w.los(f, p.ex, p.ey, e.x, e.y):
                best, bd = e, d
    if best:
        ang = math.atan2(best.y - p.y, best.x - p.x)
        d = (ang - p.angle + math.pi) % (2 * math.pi) - math.pi
        c.mx = max(-40, min(40, d / 0.0022))
        c.fire_held = abs(d) < 0.15
        c.fire_pressed = c.fire_held and random.random() < .3
        c.ads = random.random() < .3
        c.fwd = 1 if bd > 6 else 0
    else:
        tgt = w.find_target()
        door = w.front_door(2.0)
        if door and door.open < 0.3 and random.random() < 0.1:
            c.use_tap = True
        c.fwd = 1
        c.mx = random.uniform(-25, 25) if random.random() < .5 else 0
        if p.speed < 0.3:
            c.mx = 120
        if random.random() < 0.01:
            c.kick = True
        if random.random() < 0.01:
            c.throw = True
        if random.random() < 0.01:
            c.cycle = True
        if tgt and tgt[0] in ("stairs",) and random.random() < .2:
            c.use_tap = True
        if tgt and tgt[0] in ("hostage", "terminal", "intel"):
            c.use_down = True
            c.use_tap = tgt[0] == "intel"
    if random.random() < 0.01:
        c.reload = True
    if random.random() < 0.005:
        c.switch = random.randint(0, 5)
    if random.random() < 0.005:
        c.flashlight = True
    c.lean = random.choice((0, 0, 0, -1, 1))
    if random.random() < 0.004:
        c.prone_toggle = True
    if random.random() < 0.004:
        c.crouch_toggle = True
    if random.random() < 0.01:
        c.slide_press = True
    if random.random() < 0.02:
        c.melee = True
    if random.random() < 0.01:
        c.uniform = True
    c.sprint = random.random() < 0.3
    return c
