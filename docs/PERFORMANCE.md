# Performance notes and the C++ question

## What was measured (CPU side, per frame, Phase 2 build)
Measured with the in-game monitor (`F3`) and `tests/profile_frame.py` while a bot played; test machine had software
OpenGL only, so GPU time is *not* represented.

| Segment | Before | After | Note |
|---|---|---|---|
| Game simulation (AI, bullets, doors) | 0.3-0.5 ms | 0.3-0.5 ms | even on the biggest open maps |
| 3D scene update (actors, particles, doors) | ~1 ms | ~0.9 ms | |
| HUD drawing (pygame) | ~0.9 ms | ~0.8 ms | |
| **HUD upload to the GPU** | **10.7 ms** | **1.6 ms** | was a per-frame colour conversion; now a raw buffer upload |
| Hitches (first use of a floor / enemy type) | 25-44 ms | ~2.5 ms | geometry now built at mission load |

A typical scene is ~120 draw calls and ~10,000 triangles, which is very light for any GPU made in the last decade.
The Python part of a frame is now roughly 4 ms, i.e. headroom for 200+ FPS before the GPU is considered.

## Is C++ the answer?
Not for the game as it stands. The measurements show the slow part was an avoidable data-conversion step, not the
language. Panda3D itself (rendering, culling, audio, collision) is already C++. Rewriting the whole game in C++ would
cost months and remove none of the measured bottlenecks.

Recommended path (scales to multiplayer, vehicles and Battle Royale):
1. **Stay Python + Panda3D**, keep profiling with `F3` / `tests/profile_frame.py`; fix what the numbers show.
2. **Keep `sim/` free of graphics imports** (already true). That is what allows the dedicated server and any compiled
   replacement later.
3. **Compile only proven hot spots**, when a profile shows the simulation above roughly 6-8 ms per frame (likely with
   50-100 Battle Royale players or many vehicles): line-of-sight, hitscan and path-finding kernels via Cython or a
   C++ extension (pybind11). The Python call sites do not change.
4. **Dedicated server:** start in Python (30-50 players fit a 20-30 Hz tick comfortably if the kernels above are
   compiled); consider C++/Rust for the server only if profiling the real server shows it is the limit.
5. **Optional later:** replace the pygame HUD overlay with native Panda3D UI to remove the 1.6 ms upload entirely.

## If you still see frame drops on your PC
Press F3 in a mission and note "frame / p95 / worst" and the segment lines, then try, in this order:
* Settings -> Graphics -> LOW (turns off anti-aliasing and shortens view distance; restart for anti-aliasing).
* Make sure the game runs on the discrete GPU (Windows Settings -> Graphics) and the power plan is not "Power saver".
* If `frame` is high but every segment is small, the GPU/driver (or v-sync) is the limit, not Python.
Send me those numbers and I can target the real cause.
