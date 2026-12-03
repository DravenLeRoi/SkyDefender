"""
Pont vers Blockbench (serveur MCP) : le plugin MCP ne sait pas ouvrir un fichier, on reconstruit donc
le modèle dans un projet Blockbench (texture + cubes + UV), on le retouche, puis on relit le projet
(ressource blockbench://project/<uuid>.bbmodel) pour l'enregistrer dans blockbench/<id>.bbmodel.

  python bb_bridge.py dump <id> <dossier>     -> <dossier>/<id>.png + <dossier>/<id>.json (cubes, UV en 0..16)
  python bb_bridge.py save <id> <fichier.bbmodel relu>   -> remplace blockbench/<id>.bbmodel (vérifié)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import modelkit as mk


def dump(mid: str, out: Path) -> None:
    model = mk.load_bbmodel(mk.bb_path(mid))
    tex = model["texture"]
    out.mkdir(parents=True, exist_ok=True)
    safe = mid.replace("/", "__")
    tex.save(out / f"{safe}.png")
    w, h = tex.size
    cubes = []
    for c, uv in zip(model["cubes"], model["uvs"]):
        rot = [0, 0, 0]
        origin = [(c["from"][i] + c["to"][i]) / 2 for i in range(3)]
        if c["rot"]:
            axis, angle, org = c["rot"]
            rot["xyz".index(axis)] = angle
            origin = list(org)
        cubes.append({
            "name": c["name"], "from": c["from"], "to": c["to"], "origin": origin, "rotation": rot,
            "light_emission": c["light"],
            "faces": [{"face": f, "uv": [round(u[0] * 16 / w, 4), round(u[1] * 16 / h, 4),
                                         round(u[2] * 16 / w, 4), round(u[3] * 16 / h, 4)]} for f, u in uv.items()],
        })
    (out / f"{safe}.json").write_text(json.dumps({"texture": str(out / f"{safe}.png"), "cubes": cubes,
                                                  "display": model["display"]}, ensure_ascii=False), encoding="utf-8")
    print(out / f"{safe}.json")


def save(mid: str, src: Path) -> None:
    bb = json.loads(src.read_text(encoding="utf-8"))
    # contrôle : le modèle relu se charge comme les autres (texture incluse, rotations permises)
    tmp = src.with_suffix(".check.bbmodel")
    tmp.write_text(json.dumps(bb), encoding="utf-8")
    m = mk.load_bbmodel(tmp)
    tmp.unlink()
    dst = mk.bb_path(mid)
    dst.write_text(json.dumps(bb, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{dst} : {len(m['cubes'])} cubes, texture {m['texture'].size}")


if __name__ == "__main__":
    cmd, mid, arg = sys.argv[1:4]
    (dump if cmd == "dump" else save)(mid, Path(arg))
