"""Simple keyboard + mouse driven menu widget."""
import pygame


class Menu:
    """items: dicts with label (str or callable), kind button|slider|choice|toggle, and callbacks."""

    def __init__(self, title, items, sub=""):
        self.title, self.items, self.sub = title, items, sub
        self.sel = 0
        self.rects = []

    def label(self, it):
        lab = it["label"]() if callable(it["label"]) else it["label"]
        k = it.get("kind", "button")
        if k == "slider":
            return f"{lab}:  < {it['get']():.1f} >"
        if k == "choice":
            return f"{lab}:  < {it['get']()} >"
        if k == "toggle":
            return f"{lab}:  {'ON' if it['get']() else 'OFF'}"
        return lab

    def adjust(self, it, d, audio=None):
        k = it.get("kind", "button")
        if k == "slider":
            v = round(min(it["hi"], max(it["lo"], it["get"]() + d * it["step"])), 2)
            it["set"](v)
        elif k == "choice":
            opts = it["options"]
            i = opts.index(it["get"]()) if it["get"]() in opts else 0
            it["set"](opts[(i + d) % len(opts)])
        elif k == "toggle":
            it["set"](not it["get"]())
        else:
            return False
        if audio:
            audio.play("move", 0.5)
        return True

    def activate(self, it, audio=None):
        k = it.get("kind", "button")
        if k == "button":
            if audio:
                audio.play("click", 0.6)
            if it.get("fn"):
                it["fn"]()
        else:
            self.adjust(it, 1, audio)

    def handle(self, ev, audio=None):
        n = len(self.items)
        if ev.type == pygame.KEYDOWN:
            if ev.key in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % n
                if audio:
                    audio.play("move", 0.5)
            elif ev.key in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % n
                if audio:
                    audio.play("move", 0.5)
            elif ev.key in (pygame.K_LEFT, pygame.K_a):
                self.adjust(self.items[self.sel], -1, audio)
            elif ev.key in (pygame.K_RIGHT, pygame.K_d):
                self.adjust(self.items[self.sel], 1, audio)
            elif ev.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                self.activate(self.items[self.sel], audio)
        elif ev.type == pygame.MOUSEMOTION:
            for i, r in enumerate(self.rects):
                if r.collidepoint(ev.pos) and i != self.sel:
                    self.sel = i
        elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(ev.pos):
                    self.sel = i
                    it = self.items[i]
                    if it.get("kind", "button") in ("slider", "choice"):
                        self.adjust(it, 1 if ev.pos[0] >= r.centerx else -1, audio)
                    else:
                        self.activate(it, audio)
                    break

    def draw(self, screen, hud, y0=0.36):
        W, H = screen.get_size()
        hud.text(screen, self.title, hud.f_xl, (W // 2, int(H * 0.09)), (235, 235, 235), "tc")
        if self.sub:
            hud.text(screen, self.sub, hud.f_m, (W // 2, int(H * 0.09) + hud.f_xl.get_height()), (200, 170, 90), "tc")
        self.rects = []
        y = int(H * y0)
        step = int(min(H * 0.075, (H * 0.93 - y) / max(1, len(self.items) - 1)))
        for i, it in enumerate(self.items):
            lab = self.label(it)
            sel = i == self.sel
            col = (255, 210, 90) if sel else (200, 200, 200)
            img = hud.f_l.render(lab, True, col)
            r = img.get_rect(center=(W // 2, y))
            self.rects.append(r.inflate(160, 10))
            if sel:
                pygame.draw.rect(screen, (40, 36, 20), r.inflate(120, 12))
                pygame.draw.rect(screen, (255, 210, 90), (r.left - 70, r.centery - 2, 40, 4))
            screen.blit(img, r)
            y += step
