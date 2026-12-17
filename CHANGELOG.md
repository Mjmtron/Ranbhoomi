# Changelog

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
