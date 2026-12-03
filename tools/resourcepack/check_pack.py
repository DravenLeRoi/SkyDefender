#!/usr/bin/env python3
"""
Vérifie le pack SkyDefender sans lancer Minecraft (on ne peut pas tester en jeu de notre côté) :
  - tous les .json se lisent ;
  - chaque définition d'item pointe vers des modèles qui existent (ou vanilla minecraft:) ;
  - chaque modèle pointe vers des textures qui existent, ses cubes tiennent dans -16..32,
    ses rotations sont permises, ses positions d'affichage respectent les bornes Java ;
  - chaque texture animée a une hauteur multiple de sa largeur ;
  - chaque son de sounds.json a son .ogg.
Utilisation : python check_pack.py   (code de sortie 1 en cas d'erreur)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

PACK = Path(__file__).resolve().parents[2] / "resourcepack"
errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


def split(ref: str) -> tuple[str, str]:
    ns, _, path = ref.partition(":")
    return (ns, path) if path else ("minecraft", ns)


def model_file(ref: str) -> Path:
    ns, p = split(ref)
    return PACK / "assets" / ns / "models" / f"{p}.json"


def tex_file(ref: str) -> Path:
    ns, p = split(ref)
    return PACK / "assets" / ns / "textures" / f"{p}.png"


def walk_item_model(node, where: str, refs: list[str]) -> None:
    if isinstance(node, dict):
        if node.get("type") == "minecraft:model":
            refs.append(node["model"])
        for v in node.values():
            walk_item_model(v, where, refs)
    elif isinstance(node, list):
        for v in node:
            walk_item_model(v, where, refs)


def check_model(path: Path) -> None:
    data = json.loads(path.read_text(encoding="utf-8"))
    for key, ref in data.get("textures", {}).items():
        if ref.startswith("#"):
            continue
        if split(ref)[0] != "minecraft" and not tex_file(ref).exists():
            err(f"{path.relative_to(PACK)} : texture {ref} introuvable")
    for i, el in enumerate(data.get("elements", [])):
        for v in el["from"] + el["to"]:
            if not -16 <= v <= 32:
                err(f"{path.relative_to(PACK)} : cube {i} hors de -16..32 ({v})")
        rot = el.get("rotation")
        if rot and rot["angle"] not in (-45, -22.5, 0, 22.5, 45):
            err(f"{path.relative_to(PACK)} : cube {i}, angle {rot['angle']} interdit")
    for ctx, d in data.get("display", {}).items():
        if any(abs(t) > 80 for t in d.get("translation", [])):
            err(f"{path.relative_to(PACK)} : {ctx}, translation hors de ±80")
        if any(s > 4 for s in d.get("scale", [])):
            err(f"{path.relative_to(PACK)} : {ctx}, échelle > 4")


def main() -> int:
    jsons = list(PACK.rglob("*.json")) + list(PACK.rglob("*.mcmeta"))
    for f in jsons:
        if "apercus" in f.parts:
            continue
        try:
            json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001
            err(f"{f.relative_to(PACK)} : JSON invalide ({e})")
    items = list((PACK / "assets").glob("*/items/**/*.json"))
    for f in items:
        refs: list[str] = []
        walk_item_model(json.loads(f.read_text(encoding="utf-8")), str(f), refs)
        for r in refs:
            if split(r)[0] != "minecraft" and not model_file(r).exists():
                err(f"{f.relative_to(PACK)} : modèle {r} introuvable")
    for f in (PACK / "assets").glob("*/models/**/*.json"):
        check_model(f)
    for f in (PACK / "assets").glob("*/textures/**/*.png"):
        im = Image.open(f)
        if f.with_suffix(".png.mcmeta").exists() and im.height % im.width:
            err(f"{f.relative_to(PACK)} : texture animée {im.size}, hauteur non multiple de la largeur")
    for sj in (PACK / "assets").glob("*/sounds.json"):
        for ev, d in json.loads(sj.read_text(encoding="utf-8")).items():
            for s in d["sounds"]:
                ns, p = split(s["name"] if isinstance(s, dict) else s)
                if not (PACK / "assets" / ns / "sounds" / f"{p}.ogg").exists():
                    err(f"sounds.json : {ev} -> {ns}:{p}.ogg introuvable")
    for ff in (PACK / "assets").glob("*/font/*.json"):
        chars = {}
        for prov in json.loads(ff.read_text(encoding="utf-8"))["providers"]:
            if prov["type"] == "bitmap":
                ns, p = split(prov["file"])
                f = PACK / "assets" / ns / "textures" / p
                if not f.exists():
                    err(f"{ff.relative_to(PACK)} : {prov['file']} introuvable")
                    continue
                im = Image.open(f)
                rows = prov["chars"]
                if im.width > 256 * len(rows[0]) or im.height > 256 * len(rows):
                    err(f"{ff.relative_to(PACK)} : glyphe {prov['file']} plus grand que 256 px")
                if prov.get("ascent", 0) > prov.get("height", 8):
                    err(f"{ff.relative_to(PACK)} : {prov['file']}, ascent > height (refusé par le jeu)")
                keys = [c for r in rows for c in r]
            else:
                keys = list(prov.get("advances", {}))
            for k in keys:
                if k == "\u0000":
                    continue
                if k in chars:
                    err(f"{ff.relative_to(PACK)} : caractère U+{ord(k):04X} défini deux fois")
                chars[k] = True
    mc = json.loads((PACK / "pack.mcmeta").read_text(encoding="utf-8"))
    print(f"{len(items)} définitions d'items, {len(jsons)} fichiers JSON, pack_format {mc['pack'].get('min_format')}")
    for e in errors:
        print("ERREUR", e)
    print("OK" if not errors else f"{len(errors)} erreur(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
