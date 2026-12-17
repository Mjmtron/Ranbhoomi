"""RANBHOOMI application: Panda3D window, input, game states, menus and HUD overlay."""
import math
import os
import random
import sys
import traceback

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")      # pygame is only used for 2D UI surfaces and audio
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame                                          # noqa: E402

from panda3d.core import (CardMaker, ModifierButtons, Texture, TransparencyAttrib,       # noqa: E402
                          WindowProperties, loadPrcFileData)

from sim.settings import (DIFF_ORDER, DIFFICULTY, QUALITY, SAVE_DIR, VERSION, Progress, Settings)  # noqa: E402

UIW, UIH = 960, 540
GAME_TITLE = "RANBHOOMI"

KEYMAP = {
    "arrow_up": pygame.K_UP, "arrow_down": pygame.K_DOWN, "arrow_left": pygame.K_LEFT,
    "arrow_right": pygame.K_RIGHT, "enter": pygame.K_RETURN, "space": pygame.K_SPACE,
    "escape": pygame.K_ESCAPE, "tab": pygame.K_TAB, "f11": pygame.K_F11, "lshift": pygame.K_LSHIFT,
    "lcontrol": pygame.K_LCTRL, "f3": pygame.K_F3, "f12": pygame.K_F12,
}
for _c in "abcdefghijklmnopqrstuvwxyz":
    KEYMAP[_c] = getattr(pygame, "K_" + _c)
for _d in "0123456789":
    KEYMAP[_d] = getattr(pygame, "K_" + _d)


def configure_panda(cfg, headless=False):
    q = QUALITY.get(cfg.quality, QUALITY["medium"])
    lines = [
        "window-title %s %s" % (GAME_TITLE, VERSION),
        "win-size %d %d" % (cfg.win_w, cfg.win_h),
        "fullscreen %s" % ("true" if cfg.fullscreen else "false"),
        "audio-library-name null",
        "sync-video true",
        "notify-level-display error",
        "framebuffer-multisample %d" % (1 if q["msaa"] else 0),
        "multisamples %d" % q["msaa"],
        "textures-power-2 none",
        "gl-check-errors false",
    ]
    loadPrcFileData("", "\n".join(lines))


class RanbhoomiApp:
    """Created after `configure_panda`; owns ShowBase, the renderer, UI and the game state machine."""

    def __init__(self):
        from direct.showbase.ShowBase import ShowBase
        self.cfg = Settings()
        configure_panda(self.cfg)
        pygame.mixer.pre_init(22050, -16, 2, 512)
        pygame.init()
        pygame.display.set_mode((1, 1))
        self.base = ShowBase()
        self.base.setBackgroundColor(0.02, 0.02, 0.03, 1)
        self.base.mouseWatcherNode.setModifierButtons(ModifierButtons())
        self.base.buttonThrottles = []
        self.win = self.base.win
        self.progress = Progress()
        self.W, self.H = UIW, UIH
        from audio.synth import Audio
        from render.scene import SceneRenderer
        from sim.world import World
        from ui.hud import Hud
        from ui.menus import Menu
        self.World, self.Menu = World, Menu
        self.audio = Audio(self.cfg.volume)
        self.renderer = SceneRenderer(self.base, self.cfg)
        self.renderer.set_aspect(self.win.getXSize() / max(1, self.win.getYSize()))
        self.apply_quality()
        self.hud = Hud(self.W, self.H)
        self.ui = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        self._make_overlay()
        self.state = "menu"
        self.world = None
        self.mission, self.campaign, self.stealth = 1, False, False
        self.t = 0.0
        self.use_t, self.use_cross, self.c_t, self.c_cross = 0.0, False, 0.0, False
        self.controls_return = self.settings_return = "menu"
        self.show_map = False
        self.end_menu = None
        self.running = True
        self.down = set()
        self.events = []
        self.mouse_captured = False
        self.mouse_px = (0, 0)
        self.menu_world = World(1, self.cfg, self.audio, "NORMAL")
        self.menu_world.fade = 0
        self.menu_world.player.flashlight = True
        self.menus = {}
        self.build_menus()
        self._bind_input()
        self.audio.start_ambient()
        self.fps_text = None
        self.base.taskMgr.add(self.frame_task, "frame")
        self.base.win.setCloseRequestEvent("quit-game")
        self.base.accept("quit-game", self.quit)
        self.last_dt = 0.016

    # ------------------------------------------------------------------ setup
    def apply_quality(self):
        q = QUALITY.get(self.cfg.quality, QUALITY["medium"])
        self.base.camLens.setNearFar(0.04, q["far"])
        for tex in self.renderer.lib.tex.values():
            tex.setAnisotropicDegree(q["aniso"])
        self.renderer.shadows = q["shadows"]

    def _make_overlay(self):
        self.ui_tex = Texture("ui")
        self.ui_tex.setup2dTexture(self.W, self.H, Texture.T_unsigned_byte, Texture.F_rgba)
        self.ui_tex.setMinfilter(Texture.FT_linear)
        self.ui_tex.setMagfilter(Texture.FT_linear)
        cm = CardMaker("ui")
        cm.setFrame(-1, 1, -1, 1)
        self.ui_card = self.base.render2d.attachNewNode(cm.generate())
        self.ui_card.setTexture(self.ui_tex)
        self.ui_card.setTransparency(TransparencyAttrib.M_alpha)
        self.ui_card.setShaderOff()
        self.ui_card.setBin("fixed", 100)

    def _bind_input(self):
        b = self.base
        for pname in list(KEYMAP):
            b.accept(pname, self._key_down, [pname])
            b.accept(pname + "-up", self._key_up, [pname])
            b.accept(pname + "-repeat", self._key_repeat, [pname])
        b.accept("mouse1", self._mouse_down, [1])
        b.accept("mouse1-up", self._mouse_up, [1])
        b.accept("mouse3", self._mouse_down, [3])
        b.accept("mouse3-up", self._mouse_up, [3])
        b.accept("wheel_up", self._wheel, [1])
        b.accept("wheel_down", self._wheel, [-1])

    def _key_down(self, name):
        self.down.add(name)
        self.events.append(pygame.event.Event(pygame.KEYDOWN, key=KEYMAP[name]))

    def _key_repeat(self, name):
        if name in ("arrow_up", "arrow_down", "arrow_left", "arrow_right") and not self.mouse_captured:
            self.events.append(pygame.event.Event(pygame.KEYDOWN, key=KEYMAP[name]))

    def _key_up(self, name):
        self.down.discard(name)
        self.events.append(pygame.event.Event(pygame.KEYUP, key=KEYMAP[name]))

    def _mouse_down(self, btn):
        self.down.add("mouse%d" % btn)
        self.events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=btn, pos=self.mouse_px))

    def _mouse_up(self, btn):
        self.down.discard("mouse%d" % btn)

    def _wheel(self, d):
        self.events.append(pygame.event.Event(pygame.MOUSEWHEEL, y=d))

    def set_mouse(self, capture):
        props = WindowProperties()
        props.setCursorHidden(capture)
        props.setMouseMode(WindowProperties.M_confined if capture else WindowProperties.M_absolute)
        self.win.requestProperties(props)
        self.mouse_captured = capture
        if capture:
            self._recenter()

    def _recenter(self):
        cx, cy = self.win.getXSize() // 2, self.win.getYSize() // 2
        self.win.movePointer(0, cx, cy)

    # ------------------------------------------------------------------ menus
    def build_menus(self):
        from sim.missions import MISSIONS
        self.MISSIONS = MISSIONS
        Menu, cfg = self.Menu, self.cfg
        m = {}
        m["menu"] = Menu("RANBHOOMI", [
            dict(label="NEW CAMPAIGN", fn=self.new_campaign),
            dict(label="CONTINUE", fn=self.continue_campaign),
            dict(label="TACTICAL ROOM CLEARING", fn=lambda: self.goto("select")),
            dict(label="STEALTH MODE", fn=lambda: self.goto("stealth_select")),
            dict(label="CONTROLS", fn=lambda: self.open_controls("menu")),
            dict(label="SETTINGS", fn=lambda: self.open_settings("menu")),
            dict(label="EXIT", fn=self.quit),
        ], "The Indian War Chronicles  -  Phase 1: Tactical Room Clearing")
        st_items = [dict(label=(lambda i=i: f"{i}. {MISSIONS[i]['title']}   "
                                f"[{self.progress.d['best'].get('S' + str(i), '-')}]"),
                         fn=lambda i=i: self.open_briefing(i, False, True)) for i in MISSIONS]
        st_items.append(dict(label="BACK", fn=lambda: self.goto("menu")))
        m["stealth_select"] = Menu("STEALTH MODE", st_items,
                                   "Knife + suppressed pistol. Steal enemy uniforms and infiltrate.")
        m["controls"] = Menu("CONTROLS", [dict(label="BACK", fn=lambda: self.goto(self.controls_return))])
        items = [dict(label="Mode", kind="choice", options=["NORMAL", "STEALTH"],
                      get=lambda: "STEALTH" if cfg.stealth else "NORMAL",
                      set=lambda v: cfg.set("stealth", v == "STEALTH"))]
        for i in MISSIONS:
            items.append(dict(label=(lambda i=i: f"{i}. {MISSIONS[i]['title']}   "
                                     f"[{self.progress.d['best'].get(('S' if cfg.stealth else '') + str(i), '-')}]"),
                              fn=lambda i=i: self.open_briefing(i, False)))
        items.append(dict(label="BACK", fn=lambda: self.goto("menu")))
        m["select"] = Menu("MISSION SELECT", items, "Best ratings shown in brackets")
        m["settings"] = Menu("SETTINGS", [
            dict(label="Mouse sensitivity", kind="slider", lo=0.2, hi=3.0, step=0.1,
                 get=lambda: cfg.sens, set=lambda v: cfg.set("sens", v)),
            dict(label="Master volume", kind="slider", lo=0.0, hi=1.0, step=0.1,
                 get=lambda: cfg.volume, set=self._set_volume),
            dict(label="Field of view", kind="slider", lo=60, hi=100, step=5,
                 get=lambda: cfg.fov, set=lambda v: cfg.set("fov", int(v))),
            dict(label="Graphics (anti-aliasing: restart)", kind="choice", options=list(QUALITY),
                 get=lambda: cfg.quality, set=self._set_quality),
            dict(label="Difficulty", kind="choice", options=DIFF_ORDER,
                 get=lambda: cfg.difficulty, set=lambda v: cfg.set("difficulty", v)),
            dict(label="Stealth mode (knife + disguise)", kind="toggle", get=lambda: cfg.stealth,
                 set=lambda v: cfg.set("stealth", bool(v))),
            dict(label="Invert Y axis", kind="toggle", get=lambda: cfg.invert_y, set=lambda v: cfg.set("invert_y", v)),
            dict(label="Head bob", kind="toggle", get=lambda: cfg.head_bob, set=lambda v: cfg.set("head_bob", v)),
            dict(label="Show FPS", kind="toggle", get=lambda: cfg.show_fps, set=lambda v: cfg.set("show_fps", bool(v))),
            dict(label="Fullscreen (applies on restart)", kind="toggle", get=lambda: cfg.fullscreen,
                 set=lambda v: cfg.set("fullscreen", bool(v))),
            dict(label="BACK", fn=self.close_settings),
        ], "Changes are saved automatically")
        m["pause"] = Menu("PAUSED", [
            dict(label="RESUME", fn=self.resume),
            dict(label="RESTART MISSION", fn=lambda: self.start_mission(self.mission)),
            dict(label="CONTROLS", fn=lambda: self.open_controls("pause")),
            dict(label="SETTINGS", fn=lambda: self.open_settings("pause")),
            dict(label="RETURN TO MAIN MENU", fn=self.to_main_menu),
        ])
        m["briefing"] = Menu("", [
            dict(label="DEPLOY", fn=lambda: self.start_mission(self.mission)),
            dict(label="Difficulty", kind="choice", options=DIFF_ORDER,
                 get=lambda: cfg.difficulty, set=lambda v: cfg.set("difficulty", v)),
            dict(label="BACK", fn=lambda: self.goto("stealth_select" if self.stealth else
                                                    ("select" if not self.campaign else "menu"))),
        ])
        self.menus = m

    def _set_volume(self, v):
        self.cfg.set("volume", v)
        self.audio.set_volume(v)

    def _set_quality(self, v):
        self.cfg.set("quality", v)
        self.apply_quality()

    def goto(self, st):
        self.state = st
        self.set_mouse(False)

    def open_settings(self, ret):
        self.settings_return = ret
        self.menus["settings"].sel = 0
        self.goto("settings")

    def close_settings(self):
        self.cfg.save()
        self.goto(self.settings_return)

    def open_controls(self, ret):
        self.controls_return = ret
        self.goto("controls")

    def new_campaign(self):
        self.progress.reset()
        self.open_briefing(1, True)

    def continue_campaign(self):
        self.open_briefing(self.progress.next_mission, True)

    def open_briefing(self, mission, campaign, stealth=None):
        if stealth is None:
            stealth = bool(self.cfg.stealth)
        self.mission, self.campaign, self.stealth = mission, campaign, stealth
        self.menus["briefing"].sel = 0
        self.goto("briefing")

    def start_mission(self, mission):
        self.mission = mission
        self.cfg.save()
        self.audio.stop_all()
        self.world = self.World(mission, self.cfg, self.audio, self.cfg.difficulty, stealth=self.stealth)
        self.audio.start_ambient()
        self.state = "play"
        self.set_mouse(True)
        self.show_map = False
        self.use_t = 0
        self.end_menu = None
        self.events.clear()

    def resume(self):
        self.state = "play"
        self.set_mouse(True)
        self.events.clear()

    def to_main_menu(self):
        self.audio.stop_all()
        self.audio.start_ambient()
        self.world = None
        self.goto("menu")

    def quit(self):
        try:
            self.cfg.save()
        finally:
            self.running = False
            self.base.userExit()

    def build_end_menu(self):
        w = self.world
        items = []
        if w.state == "success":
            if self.stealth:
                best = self.progress.d["best"]
                key = f"S{self.mission}"
                if best.get(key, "-") == "-" or "DCBAS".index(w.rating) > "DCBAS".index(best[key]):
                    best[key] = w.rating
                self.progress.save()
            else:
                self.progress.record(self.mission, w.rating, True)
            if self.mission < 5:
                nxt = self.mission + 1
                items.append(dict(label="NEXT MISSION",
                                  fn=lambda: self.open_briefing(nxt, not self.stealth, self.stealth)))
        items.append(dict(label="RETRY MISSION", fn=lambda: self.start_mission(self.mission)))
        items.append(dict(label="MAIN MENU", fn=self.to_main_menu))
        self.end_menu = self.Menu("", items)
        self.set_mouse(False)

    # ------------------------------------------------------------------ input -> controls
    def build_controls(self, events, dt):
        from sim.player import Controls
        c = Controls()
        d = self.down
        c.fwd = float("w" in d) - float("s" in d)
        c.strafe = float("d" in d) - float("a" in d)
        c.sprint = "lshift" in d
        c.crouch_held = "lcontrol" in d
        c.lean = int("e" in d) - int("q" in d)
        c.fire_held, c.ads = "mouse1" in d, "mouse3" in d
        c.use_down = "f" in d
        if self.mouse_captured and self.win.getProperties().getForeground():
            cx, cy = self.win.getXSize() // 2, self.win.getYSize() // 2
            ptr = self.win.getPointer(0)
            if ptr.getInWindow():
                scale = 1280.0 / max(1, self.win.getXSize())
                c.mx = (ptr.getX() - cx) * scale
                c.my = (ptr.getY() - cy) * scale
            self._recenter()
        for ev in events:
            if ev.type == pygame.KEYDOWN:
                k = ev.key
                if k == pygame.K_c:
                    self.c_t, self.c_cross = 0.0, False
                    c.slide_press = True
                    c.slide_by_c = True
                elif k == pygame.K_LCTRL:
                    c.slide_press = True
                elif k == pygame.K_x:
                    c.melee = True
                elif k == pygame.K_u:
                    c.uniform = True
                elif k == pygame.K_SPACE:
                    c.jump = True
                elif k == pygame.K_r:
                    c.reload = True
                elif pygame.K_1 <= k <= pygame.K_6:
                    c.switch = k - pygame.K_1
                elif k == pygame.K_t:
                    c.flashlight = True
                elif k == pygame.K_g:
                    c.throw = True
                elif k == pygame.K_z:
                    c.cycle = True
                elif k == pygame.K_v:
                    c.kick = True
                elif k == pygame.K_b:
                    c.breach = True
                elif k == pygame.K_f:
                    self.use_t = 0.0
                    self.use_cross = False
            elif ev.type == pygame.KEYUP and ev.key == pygame.K_f:
                if not self.use_cross and self.use_t < 0.35:
                    c.use_tap = True
            elif ev.type == pygame.KEYUP and ev.key == pygame.K_c:
                if not self.c_cross:
                    c.crouch_toggle = True
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                c.fire_pressed = True
            elif ev.type == pygame.MOUSEWHEEL:
                c.wheel = -1 if ev.y > 0 else 1
        if "c" in d:
            self.c_t += dt
            if self.c_t >= 0.45 and not self.c_cross:
                self.c_cross = True
                c.prone_toggle = True
        if c.use_down:
            self.use_t += dt
            if self.use_t >= 0.35 and not self.use_cross:
                self.use_cross = True
                c.use_hold_cross = True
        return c

    # ------------------------------------------------------------------ main task
    def frame_task(self, task):
        from direct.task import Task
        if not self.running:
            return Task.done
        dt = min(0.05, max(0.0005, self.base.clock.getDt()))
        self.last_dt = dt
        self.t += dt
        events, self.events = self.events, []
        try:
            for ev in events:
                if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F12:
                    self.base.screenshot(os.path.join(SAVE_DIR, "screenshot.png"), defaultFilename=False)
                elif ev.type == pygame.KEYDOWN and ev.key == pygame.K_F3:
                    self.cfg.set("show_fps", not self.cfg.show_fps)
            self._update_mouse_pos(events)
            self.ui.fill((0, 0, 0, 0))
            if self.state == "play":
                self.frame_play(events, dt)
            else:
                self.frame_menu(events, dt)
            if self.cfg.show_fps:
                fps = self.base.clock.getAverageFrameRate()
                self.hud.text(self.ui, "%d FPS" % fps, self.hud.f_s, (self.W - 8, 6), (120, 255, 150), "tr")
            data = pygame.image.tobytes(self.ui, "RGBA", True)
            self.ui_tex.setRamImageAs(data, "RGBA")
        except Exception:
            os.makedirs(SAVE_DIR, exist_ok=True)
            with open(os.path.join(SAVE_DIR, "crash.log"), "w") as fh:
                fh.write(traceback.format_exc())
            traceback.print_exc()
            self.running = False
            self.base.userExit()
            return Task.done
        return Task.cont

    def _update_mouse_pos(self, events):
        mw = self.base.mouseWatcherNode
        if mw.hasMouse() and not self.mouse_captured:
            m = mw.getMouse()
            pos = (int((m.getX() + 1) * 0.5 * self.W), int((1 - m.getY()) * 0.5 * self.H))
            if pos != self.mouse_px:
                self.mouse_px = pos
                events.append(pygame.event.Event(pygame.MOUSEMOTION, pos=pos))

    def frame_play(self, events, dt):
        w = self.world
        for ev in events:
            if ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_p) and w.state == "play":
                    self.menus["pause"].sel = 0
                    self.goto("pause")
                    self.renderer.update(w, 0.0, self.t)
                    return
                if ev.key == pygame.K_m and w.diff_name != "REALISM":
                    self.show_map = not self.show_map
        from sim.player import Controls
        ctl = self.build_controls(events, dt)
        w.update(dt, ctl if not self.show_map else Controls())
        self.renderer.update(w, dt, self.t)
        self.hud.draw(self.ui, w, dt, show_obj_full=("tab" in self.down))
        if self.show_map:
            self.hud.draw_map(self.ui, w)
        if w.state != "play" and self.end_menu is None:
            self.build_end_menu()
            self.state = "end"

    def frame_menu(self, events, dt):
        st = self.state
        if st in ("pause", "end") and self.world is not None:
            self.renderer.update(self.world, 0.0, self.t)
        else:
            mw = self.menu_world
            mw.player.angle += dt * 0.12
            mw.player.pitch = 0
            self.renderer.update(mw, dt, self.t, menu=True)
        veil = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 150 if st != "end" else 190))
        self.ui.blit(veil, (0, 0))
        m = self.end_menu if st == "end" else self.menus[st]
        for ev in events:
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE:
                if st == "pause":
                    self.resume()
                    return
                if st == "settings":
                    self.close_settings()
                    return
                if st in ("select", "stealth_select"):
                    self.goto("menu")
                    return
                if st == "briefing":
                    self.goto("stealth_select" if self.stealth else ("menu" if self.campaign else "select"))
                    return
                if st == "controls":
                    self.goto(self.controls_return)
                    return
            if ev.type == pygame.KEYDOWN and ev.key == pygame.K_F11:
                continue
            m.handle(ev, self.audio)
            if self.state != st:
                return
        if st == "controls":
            self.draw_controls(m)
        elif st == "briefing":
            self.draw_briefing(m)
        elif st == "end":
            self.draw_end(m)
        else:
            m.draw(self.ui, self.hud)
        if st == "menu":
            self.hud.text(self.ui, VERSION, self.hud.f_s,
                          (self.W // 2, self.H - 24), (150, 150, 150), "c")

    # ------------------------------------------------------------------ screens (ported from Room Clear)
    CONTROLS = [
        ("MOVEMENT", None),
        ("W A S D", "Move"), ("Mouse", "Look"), ("Left Shift", "Sprint"),
        ("C (tap) / Left Ctrl", "Crouch"), ("C (hold)", "Go prone / stand up"),
        ("Sprint + C / Ctrl", "SLIDE"), ("Space", "Jump"), ("Q / E", "Lean left / right"),
        ("COMBAT", None),
        ("Left mouse", "Fire"), ("Right mouse", "Aim down sights"), ("R", "Reload"),
        ("1-6 / Wheel", "Switch weapon"), ("T", "Flashlight"),
        ("X", "Knife (silent takedown)"), ("Z / G", "Cycle / throw equipment"),
        ("TACTICAL", None),
        ("F", "Interact: open door, pick up, stairs"), ("Hold F", "Slow door / hide body / free hostage"),
        ("V", "Kick door"), ("B", "Place breaching charge"),
        ("F on a corpse", "Take uniform (disguise + rank)"), ("U", "Remove uniform"),
        ("SYSTEM", None),
        ("Tab", "Objectives"), ("M", "Tactical map"), ("Esc / P", "Pause"), ("F3 / F12", "FPS / screenshot"),
    ]

    def draw_controls(self, m):
        h, W, H = self.hud, self.W, self.H
        col_x = (int(W * 0.07), int(W * 0.54))
        split = next(i for i, (k, v) in enumerate(self.CONTROLS) if k == "TACTICAL")
        y0 = int(H * 0.24)
        step = int(H * 0.034)
        row = 0
        for i, (k, v) in enumerate(self.CONTROLS):
            if i == split:
                row = 0
            col = 1 if i >= split else 0
            x, y = col_x[col], y0 + row * step
            row += 1
            if v is None:
                h.text(self.ui, k, h.f_m, (x, y + 2), (255, 200, 80), "tl")
            else:
                h.text(self.ui, k, h.f_s, (x + 12, y), (255, 255, 255), "tl")
                h.text(self.ui, v, h.f_s, (x + int(W * 0.17), y), (190, 200, 210), "tl")
        m.draw(self.ui, h, y0=0.93)

    def draw_briefing(self, m):
        h, W, H = self.hud, self.W, self.H
        lv = self.MISSIONS[self.mission]
        h.text(self.ui, f"{'STEALTH ' if self.stealth else ''}MISSION {self.mission}: {lv['title']}", h.f_xl,
               (W // 2, int(H * 0.06)), (235, 235, 235), "tc")
        h.text(self.ui, lv["sub"], h.f_m, (W // 2, int(H * 0.06) + h.f_xl.get_height()), (200, 170, 90), "tc")
        y = int(H * 0.22)
        for line in lv["brief"]:
            h.text(self.ui, line, h.f_s, (W // 2, y), (215, 215, 215), "c")
            y += int(H * 0.04)
        y += int(H * 0.02)
        h.text(self.ui, "OBJECTIVES", h.f_m, (W // 2, y), (255, 200, 80), "c")
        y += int(H * 0.045)
        for o in lv["objectives"]:
            tag = "PRIMARY  " if o["primary"] else "SECONDARY"
            col = (255, 230, 150) if o["primary"] else (190, 190, 190)
            h.text(self.ui, f"{tag}   {o['text']}", h.f_s, (W // 2, y), col, "c")
            y += int(H * 0.035)
        if self.stealth:
            h.text(self.ui, "STEALTH OPERATION: knife [X] + suppressed pistol. Take uniforms from the fallen [F] "
                   "and walk among them.", h.f_s, (W // 2, int(H * 0.64)), (255, 210, 120), "c")
        d = DIFFICULTY[self.cfg.difficulty]["desc"]
        h.text(self.ui, d, h.f_s, (W // 2, int(H * 0.70)), (150, 200, 150), "c")
        m.draw(self.ui, h, y0=0.76)

    def draw_end(self, m):
        w, h, W, H = self.world, self.hud, self.W, self.H
        ok = w.state == "success"
        h.text(self.ui, "MISSION SUCCESS" if ok else "MISSION FAILED", h.f_xl, (W // 2, int(H * 0.05)),
               (120, 255, 150) if ok else (255, 90, 80), "tc")
        if not ok:
            h.text(self.ui, w.fail_reason, h.f_m, (W // 2, int(H * 0.05) + h.f_xl.get_height()), (230, 200, 200), "tc")
        st = w.stats
        acc = int(100 * st["hits"] / st["shots"]) if st["shots"] else 0
        mins, secs = divmod(int(w.time), 60)
        rows = [("Enemies eliminated", f"{st['kills']} / {w.total_enemies}"), ("Headshots", st["head"]),
                ("Accuracy", f"{acc}%"), ("Hostages rescued", f"{st['hostages_saved']} / {w.total_hostages}"),
                ("Civilian casualties", st["civ_killed"]), ("Rooms cleared", f"{st['rooms']} / {w.clearable}"),
                ("Damage taken", int(st["dmg_taken"])), ("Time", f"{mins}:{secs:02d}")]
        y = int(H * 0.2)
        for k, v in rows:
            h.text(self.ui, k, h.f_m, (W * 0.3, y), (210, 210, 210), "tl")
            h.text(self.ui, str(v), h.f_m, (W * 0.7, y), (255, 255, 255), "tr")
            y += int(H * 0.05)
        y += int(H * 0.01)
        for o in w.level.objectives:
            good = o["done"] and not o["failed"]
            tag = "[X]" if good else "[ ]"
            h.text(self.ui, f"{tag} {'PRIMARY' if o['primary'] else 'SECONDARY'}: {o['text']}", h.f_s,
                   (W * 0.3, y), (120, 255, 150) if good else (200, 140, 140), "tl")
            y += int(H * 0.034)
        if ok:
            h.text(self.ui, f"RATING  {w.rating}", h.f_xl, (W * 0.5, int(H * 0.69)), (255, 210, 90), "c")
        m.draw(self.ui, h, y0=0.78)

    def run(self):
        try:
            self.base.run()
        finally:
            try:
                self.cfg.save()
            except Exception:
                pass
