# Changelog

## Phase 2.1 (maps and performance)
### Added
- Blueprint map format (rect rooms, links, openings, stairs, lamps, per-room materials) with strict validation and a
  reachability check; 10 hand-designed maps (5 built-in missions, 5 historical) replacing the shared generated layout.
- Materials: stone, adobe, plank, sandbag, rock, tin, pillar walls; sand, cobble, grass, planks, snow floors; tin and
  rock ceilings; 14 new room kinds (atrium, hangar, cave, tunnel, bunker, courtyard, desert, garden, quay, alley, trench ...).
- In-game performance monitor (F3: FPS, frame p95/worst, per-segment ms), `tests/profile_frame.py`,
  `tests/render_topdown.py` (overhead map images), `tools/make_campaign.py` (campaign data generator).
- Tests: `tests/test_maps.py` (reachability, distinct layouts/materials, rejection of broken plans, HUD map on every floor).
### Fixed / improved
- HUD overlay upload 10.7 ms -> 1.6 ms per frame (raw buffer, UV flip instead of CPU flip/convert).
- Frame hitches 25-44 ms -> ~2.5 ms: actor/item geometry cached and instanced, all floors built at mission load,
  GPU pre-upload, garbage collection tuned.
- Out-of-range map start now reports a clear error instead of crashing.
### Changed
- Built-in missions keep their objectives, enemies and equipment but play on new maps.
- Historical scenario texts updated to match the new (invented) layouts and say so.

## Phase 2 (historical campaign framework)
### Added
- Campaign data format with strict validation (`sim/campaign.py`): VERIFIED / FICTIONALISED / DISPUTED paragraph
  labels, mandatory sources for verified or disputed claims, fictional protagonists only, disputed notes required.
- Historical Campaign menus (eras, missions with lock/rating state), briefing pages, sources and notes page,
  debrief, cinematic title card, scripted radio lines, per-era weapon loadouts and equipment, period ceilings,
  faction uniform colours, custom hostage wording for evacuation missions, history progress saved separately.
- Sample campaign `data/campaigns/historical.json`: Haifa 1918, Kohima 1944, Longewala 1971, Operation Cactus 1988,
  Operation Raahat 2015 (optional, non-combat). Facts checked against listed sources.
- Docs: `docs/CAMPAIGN_FORMAT.md`, `docs/HISTORICAL_CONTENT_POLICY.md`. Tests: `tests/test_campaign.py`, `tests/test_app.py`.
### Fixed
- First-person weapon was drawn over the HUD text; the viewmodel region now sorts below the 2D overlay.
- Dropped inputs when holding several keys and mouse buttons (for example sprint + move + aim + fire): held keys are now
  polled every frame instead of tracked from press/release events. Hardware keyboard ghosting (some keyboards cannot
  report certain key combinations at all) cannot be fixed in software.
- Model override loader failed with current `panda3d-gltf` (no `patch_loader`); now uses the auto-registered plugin and is
  covered by a test that loads a real glTF file.

## Phase 1 (first build)
### Added
- New project `ranbhoomi/` on Panda3D; simulation separated from rendering (`sim/` has no graphics imports).
- 3D renderer: level geometry from the tile maps, baked light, GLSL shader (flashlight, muzzle glow, fog, smoke),
  animated doors, windows, procedural soldiers/civilians/hostages, items, grenades, charges, billboard particles,
  first-person viewmodels for all six weapons plus knife.
- Game flow ported from Room Clear v1.2: menus, briefings, pause, end screens, progress saving, stealth mode.
- Graphics presets, FPS counter, screenshot key, optional model override system.
- Automated tests (simulation bot over all missions + stealth, pitch/eye/hitscan unit tests, render tests).
### Changed from Room Clear v1.2
- Real 3D look-around: pitch is now stored as tan(angle) and aiming uses true 3D slopes; player eye height and
  recoil retuned for the 3D scale (1 tile = 1 m, 1.85 m per simulation height unit).
- 2D weapon sprites replaced by 3D viewmodels.
### Not changed
- All mission, AI, objective and equipment logic is the original, verified by the ported bot test.
