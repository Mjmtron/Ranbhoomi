"""Optional replacement of the procedural models by real model files.

Put files in assets/models/ and describe them in assets/models/manifest.json, e.g.

{
  "weapons": {
    "M4": {"file": "m4.glb", "scale": 0.01, "pos": [0, 0.2, 0.02], "hpr": [0, 0, 0]}
  },
  "items": {
    "medkit": {"file": "medkit.glb", "scale": 1.0}
  }
}

Weapon models use the pistol grip as origin with the barrel pointing along +Y (Panda3D convention);
use "pos", "hpr" and "scale" to line a model up. .glb/.gltf (needs `panda3d-gltf`), .obj, .egg, .bam work.
If a file is missing or fails to load, the procedural model is used instead - the game never breaks.
"""
import json
import os

from panda3d.core import Filename, NodePath

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL_DIR = os.path.join(ROOT, "assets", "models")


class ModelOverrides:
    def __init__(self, base):
        self.base = base
        self.manifest = {}
        path = os.path.join(MODEL_DIR, "manifest.json")
        try:
            with open(path, "r", encoding="utf-8") as fh:
                self.manifest = json.load(fh)
        except (OSError, ValueError):
            self.manifest = {}
        self.gltf_ok = False
        if self.manifest:
            try:
                import gltf
                gltf.patch_loader(base.loader)
                self.gltf_ok = True
            except Exception as exc:    # panda3d-gltf missing: only non-glTF formats work
                print("glTF loader unavailable:", exc)
        self.loaded = []

    def _load(self, category, name):
        ent = self.manifest.get(category, {}).get(name)
        if not ent:
            return None
        fn = os.path.join(MODEL_DIR, ent.get("file", ""))
        if not os.path.isfile(fn):
            return None
        try:
            model = self.base.loader.loadModel(Filename.fromOsSpecific(fn))
        except Exception as exc:
            print("Could not load model %s: %s" % (fn, exc))
            return None
        holder = NodePath(category + "_" + name)
        model.reparentTo(holder)
        model.setScale(ent.get("scale", 1.0))
        model.setPos(*ent.get("pos", (0, 0, 0)))
        model.setHpr(*ent.get("hpr", (0, 0, 0)))
        self.loaded.append((category, name, fn))
        return holder

    def weapon(self, wid):
        return self._load("weapons", wid)

    def item(self, kind):
        return self._load("items", kind)
