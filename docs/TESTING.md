# Testing

Run everything: `python -m unittest discover -s tests -t . -v`

| Test | What it proves |
|---|---|
| `test_sim.test_all_missions_run` | All 5 missions run with a random-input bot for N seconds without exceptions (set `RANBHOOMI_TEST_SECONDS`, default 8) |
| `test_sim.test_stealth_missions_run` | Stealth mode on missions 1, 4, 5 |
| `test_sim.test_player_pitch_is_clamped` / `test_eye_height_matches_scale` / `test_hitscan_hits_enemy_in_front` | 3D aiming maths and unit scale |
| `test_render.*` | Every mission is rendered with the 3D renderer while the bot plays; frame is not blank; model overrides fall back safely. Skipped when no OpenGL display exists |
| `test_campaign.*` | Shipped campaign passes every data rule; broken data is rejected (missing sources, disputed without note, non-fictional protagonist, bad weapon/room); unlock chain; best-rating saving; every historical mission runs with its period loadout; scripted radio; non-combat mission |
| `test_app.*` | Simultaneous run+strafe+aim+fire+lean inputs all register; HUD overlay sorts above the gun viewmodel; historical mission start and return to menu. Needs OpenGL |
| `test_render.test_model_override_loads_a_real_gltf_file` | Writes a real glTF file and loads it through the model-override system |
| `test_maps.*` | All 10 maps build and are fully reachable; no two missions share a layout/material fingerprint; broken blueprints are rejected; start area is clear; HUD map draws on every floor |
| `profile_frame.py MISSION [FRAMES]` (manual) | Per-segment CPU frame cost using the in-game monitor |
| `render_topdown.py OUT builtin|hist` (manual) | Overhead images of every floor |
| `app_hist_smoke.py` (manual) | Drives era -> mission -> briefing -> sources -> deploy and saves screenshots |
| `app_smoke.py` (manual: `python tests/app_smoke.py OUTDIR`) | Drives the real app menu -> briefing -> mission -> fire -> pause and saves screenshots |
| `render_shot.py MISSION OUT.png` | Renders one mission frame |

Headless Linux: `xvfb-run -a -s "-screen 0 1280x720x24 +extension GLX +render" python -m unittest discover -s tests -t .`

Not covered by automation: real-GPU performance, Windows behaviour, audio output, mouse feel, and real keyboards (the input test injects held keys; it cannot reproduce hardware ghosting).
