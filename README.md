# RANBHOOMI - The Indian War Chronicles

**Current build: Phase 2 - historical campaign framework on top of the Phase 1 3D tactical room-clearing game.**
A Python / Panda3D first-person tactical shooter. Everything in this build is playable; later phases
(weapon catalogue, squad AI, multiplayer, vehicles, Battle Royale) are *not* implemented yet
and are not shown in the menus. See `DEVELOPMENT_ROADMAP.md`.

## Install (Windows 10 / 11)
1. Install Python 3.10, 3.11 or 3.12 from python.org (tick **Add Python to PATH**).
2. Double-click `install.bat` (creates `.venv` and installs `requirements.txt`; needs internet once).
3. Double-click `launch.bat`.

Manual: `python -m venv .venv`, activate it, `pip install -r requirements.txt`, `python main.py`.
Linux/macOS work the same way (`python3 main.py`).

## Maps and performance (Phase 2.1)
Every mission now has its own hand-designed map and materials (atrium tower, garden villa, container yard, cave
tunnels and bunker, fortress; plus alleys, trenches, desert post, harbour and terminal for the historical missions):
see `docs/MAPS.md` and the overhead renders in `docs/maps/`. Performance: the main frame-time cost (a 10 ms HUD upload)
and loading hitches were removed; press **F3** in a mission for live frame times. Notes on C++ vs Python and what to do
if it still stutters on your PC: `docs/PERFORMANCE.md`.

## What is new in Phase 2: Historical Campaign
Main menu -> HISTORICAL CAMPAIGN -> era -> mission. Five sample missions (not the full list from the design brief):
Haifa 1918 (WWI), Kohima 1944 (WWII), Longewala 1971 and Operation Cactus 1988 (post-independence) and an optional
non-combat humanitarian mission, Operation Raahat 2015. Each mission has:
* a briefing with the **historical record** and **your mission**, every paragraph tagged
  VERIFIED / FICTIONALISED / DISPUTED, plus a SOURCES AND NOTES page (titles and URLs, and why figures are disputed);
* a fictional protagonist, an invented small-unit scenario inside the real event, a title-card introduction,
  radio lines, a debrief, era-appropriate loadouts (for example no flashbangs in 1918), period ceilings and
  faction uniform colours;
* progression (missions unlock in order, best ratings saved in `saves/progress.json`).
New campaigns/missions are plain JSON: see `docs/CAMPAIGN_FORMAT.md`. Rules for historical text:
`docs/HISTORICAL_CONTENT_POLICY.md`.

## What is in Phase 1
* Full 3D rendering (Panda3D, custom GLSL shader): textured rooms, baked per-room lighting, flashlight cone,
  muzzle glow, fog, smoke, particles, bullet holes, doors that swing, windows, 3D soldiers/civilians/hostages with
  walk/aim/crouch/stun/death poses, first-person weapon models with ADS, recoil, reload and knife animations.
* Five missions: Hostile Building, Hostage Rescue, Night Raid, Underground Facility, Commander Hunt;
  difficulties NORMAL / HARD / REALISM; separate Stealth mode (knife, suppressed pistol, enemy uniforms).
* Room clearing: slow/quick/kick doors, breaching charges, flashbangs, smoke, frags, hostages, civilians,
  body hiding, room-clear verification, objectives, ratings, tactical map.
* Enemy AI: patrol, guard, investigate, search, cover, flank, retreat, call allies, 5 enemy classes.
* Settings: sensitivity, volume, FOV, graphics preset (low/medium/high), difficulty, invert Y, head bob, FPS counter.
* Progress and settings are saved in `saves/`.

## Controls
In-game: Esc -> Pause -> Controls, or the CONTROLS menu entry. Summary: WASD move, mouse look, LMB fire, RMB aim,
R reload, 1-6 weapons, Shift sprint, C/Ctrl crouch (hold C = prone, sprint+C = slide), Q/E lean, F interact
(hold F for slow door / body / hostage), V kick, B breach charge, G throw, Z cycle equipment, X knife,
T flashlight, Tab objectives, M map, F3 FPS, F12 screenshot.

## Graphics presets
LOW: 45 m view distance, no blob shadows, no anti-aliasing. MEDIUM: 80 m, 2x MSAA. HIGH: 140 m, 4x MSAA, 8x
anisotropic. Anti-aliasing and fullscreen are applied the next time the game starts.

## Better models
The game runs with generated models. Real CC0 models can be dropped in; see `assets/models/README.md`.

## Tests
`run_tests.bat` or `python -m unittest discover -s tests -t . -v` (simulation tests need no window; render tests
need an OpenGL context, on headless Linux use `xvfb-run`). See `docs/TESTING.md`.

## Project layout
`sim/` game rules (no graphics imports; reusable by a future dedicated server) - `render/` Panda3D scene -
`ui/` HUD and menus (pygame surfaces shown as a texture) - `audio/` procedural sound synthesis -
`tests/` - `docs/`.

## Known limitations (honest list)
* Performance was verified only with software OpenGL in a Linux test container, not on a physical GPU or on
  Windows. Frame rate on your PC is untested; report it via F3.
* Soldier models are procedural blocks with simple pose animation, not skeletal characters.
* Audio is procedural synthesis (it runs through pygame.mixer); it was only tested with a dummy audio device here.
* Mouse capture uses Panda3D "confined" mode with re-centering; if look feels off on your system, tell me.
* Only 5 sample historical missions exist. They are fictional room-clearing scenarios set inside real events; the
  large-scale battles (armour, aircraft, mountain warfare) cannot be played until later phases. Recent and politically
  sensitive operations are deliberately not written yet (see the content policy).
* Weapons and uniforms in historical missions are stand-ins (same six modern-style models, restricted per era).
* No animated cutscenes: introductions are a title card plus radio lines and briefings.
* Multiplayer, vehicles, Battle Royale: not started (by design, per phase plan).
