#!/usr/bin/env python3
"""
Gardiens des donjons : modèles 3D articulés des chefs, de leurs monstres et de leurs compétences.

Chaque créature est UN .bbmodel (blockbench/guard__<id>.bbmodel) dont les groupes sont les pièces mobiles
(body, head, arm_r, leg_l...) ; le pivot du groupe est l'articulation. Le pack reçoit un modèle par pièce,
recentré sur son pivot : skydefender:guard/<id>/<pièce>. Le plugin (game/dungeons/GuardSkins) pose une
ItemDisplay par pièce sur le monstre et les anime ; il lit src/main/resources/gardiens.json, écrit ici.

Repère des formes (gardiens_formes.py) : pixels, pieds en y = 0, centré en x et z, face vers −Z, droite en +X.
Dans le .bbmodel : décalage (8, −16, 8), pour tenir dans les bornes Java −16..32 (créature de 3 blocs au plus).

  python gardiens.py            modèles du pack + aperçus (resourcepack/apercus/gardiens/) + gardiens.json
  python gardiens.py --reset    réécrit les .bbmodel depuis gardiens_formes.py (écrase les retouches)
  python gardiens.py --dump D   écrit dans D ce qu'il faut pour reconstruire chaque modèle dans Blockbench
build_pack.py l'appelle aussi (étape 4e).
"""
from __future__ import annotations

import json
import sys
import uuid
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import modelkit as mk
import paint

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"
OFFSET = (8.0, -16.0, 8.0)
VIEW = (16, 150, 0)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def bb_file(cid: str) -> Path:
    return mk.bb_path(f"guard/{cid}")


# ============================================================================================
#  Formes -> .bbmodel (groupes = pièces)
# ============================================================================================

def to_model(v):
    return [round(v[i] + OFFSET[i], 4) for i in range(3)]


def write_creature(cid: str, shape: dict) -> Path:
    """shape : {"parts": {nom: {"pivot": (x, y, z), "cubes": [...]}}, "density": n}."""
    cubes, owner = [], []
    for pname, part in shape["parts"].items():
        for i, c in enumerate(part["cubes"]):
            rot = None
            if c.get("rot"):
                axis, ang, org = c["rot"]
                rot = (axis, ang, to_model(org))
            cubes.append({"from": to_model(c["from"]), "to": to_model(c["to"]), "mat": c["mat"], "rot": rot,
                          "name": c.get("name") or f"{pname}_{i}",
                          **({"faces": c["faces"]} if c.get("faces") else {})})
            owner.append(pname)
    for p in mk.all_corners(cubes):
        assert all(-16 <= v <= 32 for v in p), f"{cid} : cube hors des bornes Java ({p})"
    spec = {"kind": "puppet", "cubes": cubes, "density": shape.get("density", 2), "max_width": 256}
    path = mk.write_bbmodel(f"guard/{cid}", spec, mk.puppet_display(cubes), folder="item/guard")
    bb = json.loads(path.read_text(encoding="utf-8"))
    groups = []
    for pname, part in shape["parts"].items():
        groups.append({"name": pname, "origin": to_model(part["pivot"]), "rotation": [0, 0, 0], "color": 0,
                       "export": True, "isOpen": False, "locked": False, "visibility": True, "autouv": 0,
                       "uuid": str(uuid.uuid4()),
                       "children": [e["uuid"] for e, o in zip(bb["elements"], owner) if o == pname]})
    bb["outliner"] = groups
    path.write_text(json.dumps(bb, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def load_creature(path: Path) -> dict:
    """Relit le .bbmodel (écrit ici ou enregistré par Blockbench) : cubes, UV, texture, pièce de chaque cube."""
    bb = json.loads(path.read_text(encoding="utf-8"))
    model = mk.load_bbmodel(path)
    ids = [e["uuid"] for e in bb["elements"] if e.get("type", "cube") == "cube" and e.get("export") is not False]
    info = {g["uuid"]: g for g in bb.get("groups", [])}          # Blockbench 5 range les groupes à part
    owner, pivots = {}, {}

    def walk(node, top):
        if isinstance(node, str):
            if top:
                owner[node] = top
            return
        data = {**info.get(node.get("uuid"), {}), **node}
        name = top or data.get("name")
        if not top:
            pivots[name] = [data["origin"][i] - OFFSET[i] for i in range(3)]
        for child in node.get("children", []):
            walk(child, name)

    for node in bb["outliner"]:
        walk(node, None)
    missing = [i for i in ids if i not in owner]
    if missing:
        raise ValueError(f"{path.name} : {len(missing)} cube(s) hors de tout groupe")
    model["owner"] = [owner[i] for i in ids]
    model["pivots"] = pivots
    return model


def part_model(model: dict, part: str) -> dict:
    """Modèle Java d'une pièce, recentré : son pivot tombe au centre (8, 8, 8)."""
    px, py, pz = (model["pivots"][part][i] + OFFSET[i] for i in range(3))
    d = (8 - px, 8 - py, 8 - pz)
    cubes, uvs = [], []
    for c, uv, o in zip(model["cubes"], model["uvs"], model["owner"]):
        if o != part:
            continue
        n = dict(c, **{"from": [c["from"][i] + d[i] for i in range(3)], "to": [c["to"][i] + d[i] for i in range(3)]})
        if c["rot"]:
            n["rot"] = (c["rot"][0], c["rot"][1], [c["rot"][2][i] + d[i] for i in range(3)])
        cubes.append(n)
        uvs.append(uv)
    for p in mk.all_corners(cubes):
        if not all(-16 <= v <= 32 for v in p):
            raise ValueError(f"pièce {part} : cube à plus de 24 px de son pivot ({p})")
    fixed = {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}
    return {"cubes": cubes, "uvs": uvs, "texture": model["texture"], "display": {"fixed": fixed}}


# ============================================================================================
#  Pack, données du plugin, aperçus
# ============================================================================================

def build(pack: Path, previews: Path | None = None, reset: bool = False) -> list[str]:
    import gardiens_formes as gf
    ids, renders = [], {}
    creatures = {}
    # Les yeux lumineux des araignées se dessinent même sur une araignée invisible : ils dépasseraient du modèle 3D.
    # Texture vide (toutes les araignées du jeu perdent la lueur de leurs yeux, ceux de leur texture de base restent).
    eyes = pack / "assets" / "minecraft" / "textures" / "entity" / "spider" / "spider_eyes.png"
    eyes.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (64, 32), (0, 0, 0, 0)).save(eyes)
    for cid, shape in gf.CREATURES.items():
        bb = bb_file(cid)
        if reset or not bb.exists():
            write_creature(cid, shape)
        model = load_creature(bb)
        tex = pack / "assets" / NS / "textures" / "item" / "guard" / f"{cid}.png"
        tex.parent.mkdir(parents=True, exist_ok=True)
        model["texture"].save(tex)
        parts = {}
        for part in model["pivots"]:
            if part not in model["owner"]:
                continue
            mid = f"guard/{cid}/{part}"
            jm = mk.java_model(part_model(model, part), f"{NS}:item/guard/{cid}")
            if shape.get("unshaded"):
                for el in jm["elements"]:
                    el["shade"] = False
            write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json", jm)
            write_json(pack / "assets" / NS / "items" / f"{mid}.json",
                       {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})
            meta = shape["parts"].get(part, {})
            entry = {"pivot": [round(v, 3) for v in model["pivots"][part]]}
            for key in ("parent", "rest"):
                if meta.get(key):
                    entry[key] = meta[key]
            parts[part] = entry
            ids.append(f"{NS}:{mid}")
        top = max(p[1] for p in mk.all_corners(model["cubes"])) - OFFSET[1]
        creatures[cid] = {"scale": shape.get("scale", 1.0), "height": round(top / 16, 3), "parts": parts}
        if previews is not None:
            renders[cid] = mk.render_model(model, VIEW, 300)
    write_json(ROOT / "src" / "main" / "resources" / "gardiens.json",
               {"_": "Écrit par tools/resourcepack/gardiens.py : ne pas modifier à la main.",
                "creatures": creatures, "donjons": gf.DUNGEONS})
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
        sheets(gf, renders, previews)
    return ids


def sheets(gf, renders: dict, out: Path) -> None:
    """Une planche par donjon (chef, monstres, compétences) et une planche d'ensemble des chefs."""
    font = ImageFont.truetype("arial.ttf", 15)
    big = ImageFont.truetype("arialbd.ttf", 20)
    S = 300

    def sheet(title, tiles, path, cols):
        rows = (len(tiles) + cols - 1) // cols
        img = Image.new("RGBA", (S * cols, 40 + (S + 26) * rows), (26, 24, 36, 255))
        d = ImageDraw.Draw(img)
        d.text((12, 10), title, fill=(255, 224, 138), font=big)
        for i, (label, cid) in enumerate(tiles):
            x, y = (i % cols) * S, 40 + (i // cols) * (S + 26)
            img.alpha_composite(renders[cid], (x, y))
            d.text((x + S // 2, y + S + 10), label, fill=(226, 222, 240), font=font, anchor="mm")
        img.save(path)

    chiefs = []
    for key, dg in gf.DUNGEONS.items():
        tiles = [(dg["nom"] + " (chef)", dg["chef"])]
        tiles += [(f"{kind.lower()} : {cid}", cid) for kind, cid in dg["monstres"].items()]
        tiles += [(f"{s['nom']} ({s['type']})", s["modele"]) for s in dg["competences"]]
        sheet(key.replace("_", " "), tiles, out / f"{key}.png", 3)
        chiefs.append((f"{dg['nom']}", dg["chef"]))
    sheet("Chefs des donjons", chiefs, out / "chefs.png", 5)
    sheet("Marques au sol", [(m, m) for m in gf.MARKERS], out / "marques.png", len(gf.MARKERS))


def dump(out: Path) -> None:
    """Pour le pont Blockbench : par créature, la texture et les cubes (UV en 0..16) rangés par groupe."""
    import gardiens_formes as gf
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for cid in gf.CREATURES:
        bb = json.loads(bb_file(cid).read_text(encoding="utf-8"))
        (out / f"{cid}.json").write_text(json.dumps(bb), encoding="utf-8")
        names.append(cid)
    (out / "index.json").write_text(json.dumps(names), encoding="utf-8")
    print(f"{len(names)} modèles dans {out}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if "--dump" in sys.argv:
        dump(Path(sys.argv[sys.argv.index("--dump") + 1]))
    else:
        done = build(ROOT / "resourcepack", ROOT / "resourcepack" / "apercus" / "gardiens", "--reset" in sys.argv)
        print(f"{len(done)} pièces de gardiens")
