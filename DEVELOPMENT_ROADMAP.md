# Development roadmap

Status legend: DONE = implemented and exercised by tests or a playthrough in the build environment.

| Phase | Scope | Status |
|---|---|---|
| 1 | Polished single-player 3D room clearing | **DONE** (see README for limitations) |
| 2 | Campaign selection + historical mission framework | Not started. Needs mission JSON schema with `status: verified/fictionalised/disputed` and `sources` per mission |
| 3 | International weapon catalogue + customisation | Not started. Needs data-driven weapons.json, attachment slots, per-era availability |
| 4 | Friendly squad AI, enemy upgrades, rigged characters | Not started. Needs command bus in `sim/`, skeletal models |
| 5 | Networking (LAN, private, dedicated server) | Not started. Prerequisites: seeded RNG in sim, event-based sim, fixed tick |
| 6 | Co-op + team deathmatch | Not started |
| 7 | Vehicles, tanks, aircraft | Not started |
| 8 | Battle Royale | Not started |
| 9 | Optimisation, packaging, documentation | Ongoing; real-hardware profiling still to do |

## Immediate next steps (suggested)
1. You play Phase 1 on Windows and report frame rate, mouse feel and any visual problems.
2. Replace procedural weapons with CC0 models via `assets/models/manifest.json`.
3. Start Phase 2/3 together: JSON schemas first, then content.
