# Development roadmap

Status legend: DONE = implemented and exercised by tests or a playthrough in the build environment.

| Phase | Scope | Status |
|---|---|---|
| 1 | Polished single-player 3D room clearing | **DONE** (see README for limitations) |
| 2/2.1 | Campaign selection + historical mission framework | **DONE as a framework + 5 sample missions.** ~45 further missions from the brief still need research, level design and review (see content policy) |
| 3 | International weapon catalogue + customisation | Not started. Needs data-driven weapons.json, attachment slots, per-era availability |
| 4 | Friendly squad AI, enemy upgrades, rigged characters | Not started. Needs command bus in `sim/`, skeletal models |
| 5 | Networking (LAN, private, dedicated server) | Not started. Prerequisites: seeded RNG in sim, event-based sim, fixed tick |
| 6 | Co-op + team deathmatch | Not started |
| 7 | Vehicles, tanks, aircraft | Not started |
| 8 | Battle Royale | Not started |
| 9 | Optimisation, packaging, documentation | Ongoing. Done: HUD upload and hitch fixes, perf monitor (see `docs/PERFORMANCE.md`). Still to do: profiling on real Windows hardware, compiled kernels if the simulation grows |

## Immediate next steps (suggested)
1. Play Phase 1/2 on Windows and report frame rate, mouse feel, input behaviour and visual problems.
2. Review the sample campaign text and sources; decide which missions to author next (era by era).
3. Phase 3: data-driven weapon catalogue (era availability is already enforced per mission via `loadout`).
4. Replace procedural weapons with CC0 models via `assets/models/manifest.json`.
