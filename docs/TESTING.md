# Testing

Run everything: `python -m unittest discover -s tests -t . -v`

| Test | What it proves |
|---|---|
| `test_sim.test_all_missions_run` | All 5 missions run with a random-input bot for N seconds without exceptions (set `RANBHOOMI_TEST_SECONDS`, default 8) |
| `test_sim.test_stealth_missions_run` | Stealth mode on missions 1, 4, 5 |
| `test_sim.test_player_pitch_is_clamped` / `test_eye_height_matches_scale` / `test_hitscan_hits_enemy_in_front` | 3D aiming maths and unit scale |
| `test_render.*` | Every mission is rendered with the 3D renderer while the bot plays; frame is not blank; model overrides fall back safely. Skipped when no OpenGL display exists |
| `app_smoke.py` (manual: `python tests/app_smoke.py OUTDIR`) | Drives the real app menu -> briefing -> mission -> fire -> pause and saves screenshots |
| `render_shot.py MISSION OUT.png` | Renders one mission frame |

Headless Linux: `xvfb-run -a -s "-screen 0 1280x720x24 +extension GLX +render" python -m unittest discover -s tests -t .`

Not covered by automation: real-GPU performance, Windows behaviour, audio output, mouse feel.
