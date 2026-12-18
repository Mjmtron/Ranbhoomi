"""RANBHOOMI application: Panda3D window, input, game states, menus and HUD overlay."""
import gc
import math
import os
import random
import sys
import traceback

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")      # pygame is only used for 2D UI surfaces and audio
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
import pygame                                          # noqa: E402

from panda3d.core import (CardMaker, KeyboardButton, ModifierButtons, MouseButton, Point2, Texture, TransparencyAttrib,       # noqa: E402
                          WindowProperties, loadPrcFileData)

from core.perf import PerfMonitor  # noqa: E402
from sim.campaign import STATUS_LABEL, CampaignError, load_campaign  # noqa: E402
from sim.settings import (DIFF_ORDER, DIFFICULTY, QUALITY, SAVE_DIR, VERSION, Progress, Settings)  # noqa: E402

UIW, UIH = 960, 540
GAME_TITLE = "RANBHOOMI"
STATUS_COL = {"verified": (120, 225, 150), "fictionalised": (150, 195, 255), "disputed": (255, 160, 90)}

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
        self.mission, self.tactical_campaign, self.stealth = 1, False, False
        self.t = 0.0
        self.use_t, self.use_cross, self.c_t, self.c_cross = 0.0, False, 0.0, False
        self.controls_return = self.settings_return = "menu"
        self.show_map = False
        self.end_menu = None
        self.running = True
        self.perf = PerfMonitor()
        self.down = set()
        self.forced = set()              # lets tests inject held keys
        self.handles = self._button_handles()
        self.events = []
        self.mouse_captured = False
        self.mouse_px = (0, 0)
        self.menu_world = World(1, self.cfg, self.audio, "NORMAL")
        self.menu_world.fade = 0
        self.menu_world.player.flashlight = True
        self.menus = {}
        self.hist_mode, self.hist_mission, self.hist_era, self.brief_page = False, None, None, 0
        self.notice, self.notice_t = "", 0.0
        try:
            self.campaign = load_campaign()
        except (CampaignError, OSError, ValueError) as exc:
            print("Historical campaign unavailable:", exc)
            self.campaign = None
        self.build_menus()
        self._bind_input()
        self.audio.start_ambient()
        self.fps_text = None
        self.base.taskMgr.add(self.frame_task, "frame")
        self.base.win.setCloseRequestEvent("quit-game")
        self.base.accept("quit-game", self.quit)
        self.last_dt = 0.016
        gc.collect()
        gc.freeze()                              # long-lived startup objects are never rescanned
        gc.set_threshold(20000, 20, 50)          # far fewer collection pauses during play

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
        cm.setUvRange(Point2(0, 1), Point2(1, 0))       # pygame rows run top-down: flip here, not on the CPU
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

    @staticmethod
    def _button_handles():
        h = {}
        for c in "abcdefghijklmnopqrstuvwxyz0123456789":
            h[c] = KeyboardButton.asciiKey(c)
        h.update(space=KeyboardButton.space(), lshift=KeyboardButton.lshift(), lcontrol=KeyboardButton.lcontrol(),
                 tab=KeyboardButton.tab(), mouse1=MouseButton.one(), mouse3=MouseButton.three())
        return h

    def poll_input(self):
        """Held keys/buttons are polled every frame (more reliable than tracking press/release events when
        several keys and mouse buttons overlap). Right shift / right ctrl count as their left twins."""
        mw = self.base.mouseWatcherNode
        down = {n for n, hd in self.handles.items() if mw.isButtonDown(hd)}
        if mw.isButtonDown(KeyboardButton.rshift()):
            down.add("lshift")
        if mw.isButtonDown(KeyboardButton.rcontrol()):
            down.add("lcontrol")
        self.down = down | self.forced

    def _key_down(self, name):
        self.events.append(pygame.event.Event(pygame.KEYDOWN, key=KEYMAP[name]))

    def _key_repeat(self, name):
        if name in ("arrow_up", "arrow_down", "arrow_left", "arrow_right") and not self.mouse_captured:
            self.events.append(pygame.event.Event(pygame.KEYDOWN, key=KEYMAP[name]))

    def _key_up(self, name):
        self.events.append(pygame.event.Event(pygame.KEYUP, key=KEYMAP[name]))

    def _mouse_down(self, btn):
        self.events.append(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=btn, pos=self.mouse_px))

    def _mouse_up(self, btn):
        pass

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
            dict(label="HISTORICAL CAMPAIGN", fn=self.open_hist),
            dict(label="TACTICAL CAMPAIGN: NEW", fn=self.new_campaign),
            dict(label="TACTICAL CAMPAIGN: CONTINUE", fn=self.continue_campaign),
            dict(label="MISSION SELECT", fn=lambda: self.goto("select")),
            dict(label="STEALTH MODE", fn=lambda: self.goto("stealth_select")),
            dict(label="CONTROLS", fn=lambda: self.open_controls("menu")),
            dict(label="SETTINGS", fn=lambda: self.open_settings("menu")),
            dict(label="EXIT", fn=self.quit),
        ], "The Indian War Chronicles  -  Phase 2: Historical Campaign Framework")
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
                                                    ("select" if not self.tactical_campaign else "menu"))),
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
        self.mission, self.tactical_campaign, self.stealth = mission, campaign, stealth
        self.hist_mode = False
        self.menus["briefing"].sel = 0
        self.goto("briefing")

    def start_mission(self, mission):
        """`mission` is a built-in mission number or a historical mission spec dict."""
        self.mission = mission
        self.hist_mode = isinstance(mission, dict)
        if self.hist_mode:
            self.stealth = False
        self.cfg.save()
        self.audio.stop_all()
        self.world = self.World(mission, self.cfg, self.audio, self.cfg.difficulty, stealth=self.stealth)
        self.renderer.prebuild(self.world)
        self.play_t0 = self.t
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
        if self.hist_mode:
            return self.build_hist_end_menu()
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
        self.perf.frame()
        dt = min(0.05, max(0.0005, self.base.clock.getDt()))
        self.last_dt = dt
        self.t += dt
        self.poll_input()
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
                for i, ln in enumerate(self.perf.report_lines()):
                    self.hud.text(self.ui, ln, self.hud.f_s, (self.W - 8, 6 + i * 15), (120, 255, 150), "tr")
            self.perf.begin("upload")
            # pygame's SRCALPHA surface is BGRA in memory, which is also Panda's native RGBA layout:
            # uploading the raw buffer avoids a ~8 ms per-frame colour conversion.
            self.ui_tex.setRamImage(self.ui.get_buffer().raw)
            self.perf.end("upload")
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
        pf = self.perf
        pf.begin("sim")
        w.update(dt, ctl if not self.show_map else Controls())
        pf.end("sim")
        pf.begin("scene")
        self.renderer.update(w, dt, self.t)
        pf.end("scene")
        pf.begin("hud")
        self.hud.draw(self.ui, w, dt, show_obj_full=("tab" in self.down))
        pf.end("hud")
        if self.show_map:
            self.hud.draw_map(self.ui, w)
        if self.hist_mode:
            self.draw_title_card(w)
        if w.state != "play" and self.end_menu is None:
            self.build_end_menu()
            self.state = "end"

    def frame_menu(self, events, dt):
        st = self.state
        if st in ("pause", "end", "hist_debrief") and self.world is not None:
            self.renderer.update(self.world, 0.0, self.t)
        else:
            mw = self.menu_world
            mw.player.angle += dt * 0.12
            mw.player.pitch = 0
            self.renderer.update(mw, dt, self.t, menu=True)
        veil = pygame.Surface((self.W, self.H), pygame.SRCALPHA)
        veil.fill((0, 0, 0, 205 if st in ("hist_briefing", "hist_sources", "hist_debrief") else (150 if st != "end" else 190)))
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
                    self.goto("stealth_select" if self.stealth else ("menu" if self.tactical_campaign else "select"))
                    return
                if st == "controls":
                    self.goto(self.controls_return)
                    return
                if st == "eras":
                    self.goto("menu")
                    return
                if st == "era_missions":
                    self.goto("eras")
                    return
                if st == "hist_briefing":
                    self.open_era(self.hist_era)
                    return
                if st == "hist_sources":
                    self.goto("hist_briefing")
                    return
                if st == "hist_debrief":
                    self.goto("end")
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
        elif st == "hist_briefing":
            self.draw_hist_briefing(self.hist_mission)
        elif st == "hist_sources":
            self.draw_hist_sources(self.hist_mission)
        elif st == "hist_debrief":
            self.draw_hist_debrief(self.hist_mission)
        else:
            m.draw(self.ui, self.hud)
        if self.notice_t > 0:
            self.notice_t -= dt
            self.hud.text(self.ui, self.notice, self.hud.f_m, (self.W // 2, int(self.H * 0.95)), (255, 170, 120), "c")
        if st == "menu":
            self.hud.text(self.ui, VERSION, self.hud.f_s,
                          (self.W // 2, self.H - 24), (150, 150, 150), "c")

    # ------------------------------------------------------------------ historical campaign
    def hist_progress(self):
        return self.progress.d.setdefault("hist", {})

    def open_hist(self):
        if self.campaign is None:
            self.notice, self.notice_t = "Historical campaign data could not be loaded (see console).", 3.0
            return
        hist, camp = self.hist_progress(), self.campaign
        items = []
        for era in camp.eras:
            ms = camp.era_missions(era["id"])
            if not ms:
                continue
            items.append(dict(label=(lambda era=era, ms=ms: "%s   [%d/%d]" % (
                era["title"], sum(1 for m in ms if m["id"] in hist), len(ms))),
                fn=lambda era=era: self.open_era(era)))
        items.append(dict(label="BACK", fn=lambda: self.goto("menu")))
        self.menus["eras"] = self.Menu("HISTORICAL CAMPAIGN", items,
                                       "Verified history, clearly separated from fiction")
        self.goto("eras")

    def open_era(self, era):
        camp, hist = self.campaign, self.hist_progress()
        self.hist_era = era
        items = []
        for m in camp.era_missions(era["id"]):
            def label(m=m):
                tag = hist.get(m["id"]) and "[%s]" % hist[m["id"]] or ("[LOCKED]" if not camp.unlocked(m, hist) else "[ ]")
                return "%s   %s%s" % (m["title"], "(optional)  " if m.get("optional") else "", tag)
            items.append(dict(label=label, fn=lambda m=m: self.pick_hist_mission(m)))
        items.append(dict(label="BACK", fn=lambda: self.goto("eras")))
        self.menus["era_missions"] = self.Menu(era["title"], items, era.get("years", ""))
        self.goto("era_missions")

    def pick_hist_mission(self, m):
        camp, hist = self.campaign, self.hist_progress()
        if not camp.unlocked(m, hist):
            pre = camp.by_id[m["unlock_after"]]["title"]
            self.notice, self.notice_t = "Locked: complete %s first." % pre, 2.5
            return
        self.hist_mission = m
        self.brief_page = 0
        cfg = self.cfg
        self.menus["hist_briefing"] = self.Menu("", [
            dict(label="DEPLOY", fn=lambda: self.start_mission(self.campaign.spec(self.hist_mission["id"]))),
            dict(label="Page", kind="choice", options=["HISTORICAL RECORD", "YOUR MISSION"],
                 get=lambda: ["HISTORICAL RECORD", "YOUR MISSION"][self.brief_page],
                 set=lambda v: setattr(self, "brief_page", 0 if v == "HISTORICAL RECORD" else 1)),
            dict(label="SOURCES AND NOTES", fn=lambda: self.goto("hist_sources")),
            dict(label="Difficulty", kind="choice", options=DIFF_ORDER,
                 get=lambda: cfg.difficulty, set=lambda v: cfg.set("difficulty", v)),
            dict(label="BACK", fn=lambda: self.open_era(self.hist_era)),
        ])
        self.menus["hist_sources"] = self.Menu("", [dict(label="BACK", fn=lambda: self.goto("hist_briefing"))])
        self.goto("hist_briefing")

    def build_hist_end_menu(self):
        w, m = self.world, self.hist_mission
        items = []
        if w.state == "success":
            self.progress.record_hist(m["id"], w.rating)
            items.append(dict(label="DEBRIEF", fn=lambda: self.goto("hist_debrief")))
            nxt = self.campaign.next_mission(m, self.hist_progress())
            if nxt is not None:
                items.append(dict(label="NEXT MISSION", fn=lambda nxt=nxt: self.pick_hist_mission(nxt)))
        items.append(dict(label="RETRY MISSION", fn=lambda: self.start_mission(self.mission)))
        items.append(dict(label="MISSION LIST", fn=lambda: self.open_era(self.hist_era or self.campaign.eras[0])))
        items.append(dict(label="MAIN MENU", fn=self.to_main_menu))
        self.end_menu = self.Menu("", items)
        self.menus["hist_debrief"] = self.Menu("", [dict(label="BACK TO RESULTS", fn=lambda: self.goto("end"))])
        self.set_mouse(False)

    # -- text helpers ------------------------------------------------------------
    @staticmethod
    def wrap(font, text, width):
        lines, cur = [], ""
        for word in text.split():
            test = (cur + " " + word).strip()
            if font.size(test)[0] <= width or not cur:
                cur = test
            else:
                lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
        return lines

    def draw_status_items(self, items, x, y, width, ymax):
        """Each paragraph: a coloured status badge in a left column, wrapped text on the right."""
        h = self.hud
        col_w = 150
        for it in items:
            lines = self.wrap(h.f_s, it["text"], width - col_w)
            need = len(lines) * (h.f_s.get_height() + 1) + 7
            if y + need > ymax:
                h.text(self.ui, "...", h.f_s, (x + col_w, y), (160, 160, 160), "tl")
                break
            col = STATUS_COL[it["status"]]
            pygame.draw.rect(self.ui, col, (x, y + 1, 5, need - 9))
            h.text(self.ui, STATUS_LABEL[it["status"]], h.f_s, (x + 12, y), col, "tl", shadow=False)
            for i, ln in enumerate(lines):
                h.text(self.ui, ln, h.f_s, (x + col_w, y + i * (h.f_s.get_height() + 1)), (222, 222, 222), "tl", shadow=False)
            y += need
        return y

    def hist_header(self, m):
        h, W, H = self.hud, self.W, self.H
        h.text(self.ui, m["title"], h.f_l, (W // 2, int(H * 0.03)), (235, 235, 235), "tc")
        h.text(self.ui, "%s  -  %s" % (m["location"], m["date"]), h.f_m, (W // 2, int(H * 0.03) + h.f_l.get_height()),
               (200, 170, 90), "tc")

    def draw_hist_briefing(self, m):
        h, W, H = self.hud, self.W, self.H
        self.hist_header(m)
        x, width, y, ymax = int(W * 0.06), int(W * 0.88), int(H * 0.17), int(H * 0.70)
        if self.brief_page == 0:
            h.text(self.ui, "HISTORICAL RECORD", h.f_m, (x, y - 2), (255, 200, 80), "tl")
            self.draw_status_items(m["history"], x, y + 22, width, ymax)
        else:
            h.text(self.ui, "YOUR MISSION", h.f_m, (x, y - 2), (255, 200, 80), "tl")
            y += 22
            y = self.draw_status_items(m["scenario"], x, y, width, ymax)
            y = self.draw_status_items([dict(text="You play: " + m["protagonist"]["name"] +
                                             ". Radio dialogue in this mission is invented.", status="fictionalised")],
                                       x, y, width, ymax)
            h.text(self.ui, "OBJECTIVES", h.f_m, (x, y + 2), (255, 200, 80), "tl")
            y += 24
            for o in m["level"]["objectives"]:
                tag = "PRIMARY  " if o["primary"] else "SECONDARY"
                h.text(self.ui, "%s   %s" % (tag, o["text"]), h.f_s, (x + 12, y),
                       (255, 230, 150) if o["primary"] else (190, 190, 190), "tl", shadow=False)
                y += h.f_s.get_height() + 2
            if m.get("weapon_note"):
                y += 6
                for ln in self.wrap(h.f_s, "Equipment: " + m["weapon_note"], width):
                    h.text(self.ui, ln, h.f_s, (x + 12, y), (200, 180, 130), "tl", shadow=False)
                    y += h.f_s.get_height() + 1
        h.text(self.ui, "VERIFIED = backed by the sources   FICTIONALISED = invented for gameplay   DISPUTED = accounts differ",
               h.f_s, (W // 2, int(H * 0.70)), (150, 150, 150), "tc", shadow=False)
        self.menus["hist_briefing"].draw(self.ui, h, y0=0.76)

    def draw_hist_sources(self, m):
        h, W, H = self.hud, self.W, self.H
        self.hist_header(m)
        x, width, y = int(W * 0.06), int(W * 0.88), int(H * 0.17)
        h.text(self.ui, "SOURCES (type the address into a browser to read them)", h.f_m, (x, y), (255, 200, 80), "tl")
        y += 24
        for i, sdef in enumerate(m["sources"], 1):
            h.text(self.ui, "%d. %s" % (i, sdef["title"]), h.f_s, (x + 8, y), (230, 230, 230), "tl", shadow=False)
            y += h.f_s.get_height() + 1
            url = sdef["url"]
            while url:
                cut = len(url)
                while h.f_s.size(url[:cut])[0] > width - 30:
                    cut -= 1
                h.text(self.ui, url[:cut], h.f_s, (x + 22, y), (130, 170, 220), "tl", shadow=False)
                y += h.f_s.get_height()
                url = url[cut:]
            y += 3
        notes = [it for it in m["history"] + m["debrief"]["success"] if it.get("note")]
        if notes:
            y += 4
            h.text(self.ui, "WHY SOME FIGURES ARE MARKED DISPUTED", h.f_m, (x, y), (255, 160, 90), "tl")
            y += 22
            for it in notes:
                for ln in self.wrap(h.f_s, it["note"], width - 20):
                    h.text(self.ui, ln, h.f_s, (x + 8, y), (215, 195, 170), "tl", shadow=False)
                    y += h.f_s.get_height() + 1
                y += 3
        self.menus["hist_sources"].draw(self.ui, h, y0=0.94)

    def draw_hist_debrief(self, m):
        h, W, H = self.hud, self.W, self.H
        self.hist_header(m)
        x, width, y = int(W * 0.06), int(W * 0.88), int(H * 0.18)
        h.text(self.ui, "DEBRIEF", h.f_m, (x, y - 2), (255, 200, 80), "tl")
        self.draw_status_items(m["debrief"]["success"], x, y + 22, width, int(H * 0.78))
        self.menus["hist_debrief"].draw(self.ui, h, y0=0.9)

    def draw_title_card(self, w):
        """Cinematic introduction: date / place / status, fading in and out over the first seconds."""
        t = self.t - self.play_t0
        dur = 5.5
        if t > dur or self.hist_mission is None:
            return
        a = min(1.0, t / 0.8, (dur - t) / 1.2)
        m = self.hist_mission
        h, W, H = self.hud, self.W, self.H
        card = pygame.Surface((W, H), pygame.SRCALPHA)
        pygame.draw.rect(card, (0, 0, 0, 170), (0, int(H * 0.36), W, int(H * 0.26)))
        h.text(card, m["date"].upper(), h.f_m, (W // 2, int(H * 0.39)), (255, 200, 80), "tc")
        h.text(card, m["title"], h.f_l, (W // 2, int(H * 0.39) + h.f_m.get_height() + 4), (240, 240, 240), "tc")
        h.text(card, m["location"], h.f_m, (W // 2, int(H * 0.39) + h.f_m.get_height() + h.f_l.get_height() + 8),
               (190, 190, 190), "tc")
        h.text(card, "Historical setting. The playable scenario and its characters are fictionalised.", h.f_s,
               (W // 2, int(H * 0.58)), (150, 195, 255), "tc")
        card.set_alpha(int(255 * max(0.0, a)))
        self.ui.blit(card, (0, 0))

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
        m.draw(self.ui, h, y0=0.78 if len(m.items) <= 4 else 0.74)

    def run(self):
        try:
            self.base.run()
        finally:
            try:
                self.cfg.save()
            except Exception:
                pass
