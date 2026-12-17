# Optional real models

The game ships with procedurally generated models and runs without any files here.
To use better models, download CC0 / permissively licensed files, put them in this folder and list them in
`manifest.json`:

```json
{
  "weapons": { "M4": { "file": "m4.glb", "scale": 1.0, "pos": [0, 0.1, 0], "hpr": [0, 0, 0] } },
  "items":   { "medkit": { "file": "medkit.glb", "scale": 0.5 } }
}
```

Weapon models: origin at the pistol grip, barrel along +Y, up is +Z. Adjust `pos`, `hpr` and `scale` until it
lines up (run the game, start a mission, look at the gun). Weapon ids: M4, AK, MP5, SHOTGUN, PISTOL, SNIPER.
Item kinds: medkit, ammo, vest, intel, terminal. glTF/GLB needs `panda3d-gltf` (in requirements.txt).

Good CC0 sources (download them yourself; they were not reachable from the build environment):
Quaternius "Ultimate Guns Pack" (opengameart.org / quaternius.com), Kenney (kenney.nl),
Poly Pizza (poly.pizza, filter CC0). Record every file you add in `assets/credits/CREDITS.md`.

Not supported yet: replacing soldier/civilian models (they need a rigged, animated skeleton - planned for Phase 4).
