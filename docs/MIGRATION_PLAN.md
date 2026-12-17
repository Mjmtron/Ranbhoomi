# RANBHOOMI — Migration Plan (Step 0, no code modified yet)

## 1. What was actually inspected

| | `python-fps-shooter-main` | `room_clear_v1.2` |
|---|---|---|
| Real name | **Neon Arena** | **OPERATION: ROOM CLEAR v1.2** |
| Engine | **Ursina on Panda3D** (not Pygame) | Pygame + numpy software raycaster (320x180 internal) |
| Size | 1 file, 1,947 lines (+ a 100 KB `web_build/index.html`) | 15 modules, ~5,100 lines |
| World model | True 3D entities, 3 hand-built maps | 2D tile grid, height per tile, 2.5D rendering |
| Modes | Survival, TDM, FFA with bots | 5 missions + stealth mode, 3 difficulties |
| Tests | none | `selftest.py` headless bot (**ran here: passes**, all 5 missions + stealth) |
| Licence | MIT (LICENSE present) | none stated (your own project) |

Important correction to the brief: the brief says both are Pygame projects. Neon Arena is already Panda3D-based, so it is a useful reference for 3D weapons/HUD, but it is not a Pygame system to "reuse or rewrite".

## 2. Reuse / rewrite verdict (module by module)

Room Clear separates simulation from presentation well. Pygame references per file: `world` 0, `enemy` 0, `player` 0, `level` 0, `missions` 0, `weapons` 0, `settings` 0, `util` 0. Pygame is only in `renderer`, `hud`, `game`, `menus`, `assets`, `audio`.

| Module | Verdict | Reason |
|---|---|---|
| `world.py` (hitscan, noise, doors, grenades, objectives, disguise) | **Keep, port** | Pure logic on 2D coordinates. This is the room-clearing "soul" and must not be lost. |
| `enemy.py` (patrol/guard/investigate/cover/flank/retreat) | **Keep, extend** | Already covers most of spec section 11; add squad-command and reinforcement hooks. |
| `player.py` | **Keep, adapt** | Movement/stance/recoil is pure; feed it Panda3D input. |
| `level.py`, `missions.py` | **Keep as data + generator** | Panda3D builds wall/floor geometry from the tile grid, so the proven layouts survive. |
| `weapons.py` | **Replace with data-driven catalogue** | Six hard-coded weapons; spec needs JSON catalogue, attachments, per-era availability. |
| `renderer.py` | **Discard** | Replaced by a Panda3D scene builder. |
| `hud.py`, `menus.py`, `game.py` | **Rewrite** | Tied to Pygame surfaces/events; rebuild on Panda3D DirectGUI/OnscreenText. |
| `audio.py`, `assets.py` | **Port generators, swap backend** | Numpy synthesis is reusable; playback moves to Panda3D audio (3D positional). |
| Neon Arena `fps-shooter.py` | **Mine, do not merge** | Take ideas: procedural viewmodels, FX pooling, bot modes, settings screen. It is a single 1,947-line file on Ursina, so copying wholesale would add a second engine layer. |

Decision: **Panda3D directly (not Ursina)** for the new project. Ursina is convenient but would hide the networking/server-tick control the spec needs, and a headless dedicated server must run without a window (`window-type none`), which plain Panda3D handles cleanly.

## 3. Target architecture

```
ranbhoomi/
  main.py  launch.bat  install.bat  requirements.txt
  core/        config, save-game, event bus, logging, perf monitor
  sim/         headless simulation (ported world/enemy/player) - NO rendering imports
  data/        weapons.json, missions/*.json, eras.json, maps/
  render/      Panda3D scene builder, lighting, particles, viewmodels
  ui/          menus, HUD, settings
  audio/       procedural synthesis + 3D playback
  net/         (Phase 5) protocol, server, client, interpolation
  server/      dedicated_server.py (imports sim only)
  tests/       unit + headless bot tests (ported selftest)
docs/          README, CHANGELOG, DEVELOPMENT_ROADMAP, TESTING
```

Key rule: `sim/` never imports Panda3D or Pygame. That single decision makes the dedicated server, automated tests, and server-authoritative multiplayer possible later without rewriting gameplay.

## 4. Risks and how they are handled

1. **Sim/render coupling.** `world.py` reads some presentation state (particles, holes, `draw_ms`). Particles and decals move into `render/`; the sim emits events instead.
2. **Float determinism.** Uses unseeded global `random` (53 calls in `world`/`enemy`). Replace with an injectable seeded RNG before networking, or server and clients will diverge.
3. **2.5D to 3D.** Heights are per-tile, so walls/furniture extrude cleanly. Stairs and two-floor missions become separate level nodes first, then physical stairs later.
4. **Performance.** A tile map of this size is cheap in Panda3D if static geometry is flattened (`flattenStrong`). Target 60 FPS at medium preset.
5. **Scope.** The full brief is a multi-month, multi-person project. Phase gating below is the mitigation, not a formality.

## 5. Phase 1 definition (first working build)

Playable 3D Room Clear on Panda3D with: all five missions, the six existing weapons, doors (slow/quick/kick/breach), flashbang/smoke/frag, stealth + disguise, hostages/civilians, room-clear verification, three difficulties, settings with low/medium/high presets, save progress, ported self-test passing, README/CHANGELOG/ROADMAP.

Exit criteria: headless bot test clears every mission without exceptions; manual playthrough of mission 1 on Windows; no menu entry that does nothing (unbuilt modes are hidden or greyed with a "Phase N" label, never faked).

## 6. Later phases (unchanged from brief, with prerequisites)

| Phase | Needs from earlier work |
|---|---|
| 2 Campaign framework | `data/missions/*.json` schema with a `verification` field per mission (verified / fictionalised / disputed) |
| 3 Weapon catalogue | JSON schema: era, country, class, stats, attachment slots |
| 4 Squad AI | command bus in `sim/` |
| 5 Networking | seeded RNG, event-based sim, fixed tick |
| 6-8 Co-op, vehicles, BR | server-authoritative sim from phase 5 |

## 7. Historical content policy (applies to Phase 2+)

Every mission file carries `status: verified | fictionalised | disputed` and a `sources` list. Real events supply setting and objectives only; protagonists, dialogue and squad members are fictional and labelled so. Contested accounts (e.g. recent conflicts) are presented as disputed with both claims stated, and no invented achievements are attributed to real units or people. I will not write a mission as "factual" without a source field filled in.

## 8. Decisions I need from you before Phase 1 coding

1. **Confirm Panda3D directly** (my recommendation) rather than Ursina.
2. **Art direction for Phase 1:** procedural boxes/primitives with textures generated at startup (fast, matches both projects) vs. importing free CC0 models (better looking, more setup).
3. **Package name/location:** keep your existing folder style (`launch.bat` + `main.py`) under a new `ranbhoomi/` root.

Until you confirm, I make no changes to either original project.
