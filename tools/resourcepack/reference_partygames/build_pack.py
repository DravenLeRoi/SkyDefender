#!/usr/bin/env python3
"""
Construit les fichiers du pack de ressources PartyGames dans resourcepack/.

  1. Textures de la corde (gen_rope_textures.py).
  2. Modèles de la corde : à partir des exports Java de Blockbench (blockbench/rope_*.json),
     un modèle « gabarit » par pièce (textures en variables), puis un modèle enfant par thème.
  3. Définitions d'items (assets/partygames/items/...) : ce sont les identifiants que le plugin
     met dans le composant item_model (ex. partygames:rope/classique_segment).
  4. pack.mcmeta.

Le zip envoyé aux joueurs est produit par Gradle (tâche packResourcePack) au moment du build ;
--zip produit en plus un zip local pour tester le pack à la main (dossier resourcepacks du client).

Modifier un modèle : ouvrir blockbench/rope_*.bbmodel dans Blockbench, l'exporter en
« Java Block/Item » par-dessus blockbench/rope_*.json, puis relancer ce script.

Usage : python build_pack.py [--zip chemin.zip]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

import bbanim
import gen_fx_textures
import gen_music
import gen_rope_textures
import gen_lobby
import gen_sidebar
import gen_smash
import gen_dungeon
import gen_dungeon_audio
import gen_dungeon_map
import gen_dungeon_cinematique
import gen_dungeon_minimap
import gen_game_skins
import gen_loading
import gen_dungeon_hud
import gen_jumprope_hud
import gen_xp_bar
import gen_dungeon_nameplate
import gen_floor
import gen_floor_hud
import gen_floor_progress
import gen_broadcast
import gen_floor_water
import gen_vfx
import gen_sfx
import gen_smash_music
import gen_floor_music
import gen_lobby_music
import gen_portail
import gen_floor_ambience
import gen_totem_textures
import gen_forge
import gen_forge_audio
import gen_forge_hud
import gen_spleef
import gen_casse
import gen_casse_hud
import gen_toast
import gen_spleef_hud
import gen_couronne
import gen_spleef_audio
import gen_casse_audio
import gen_couronne_audio
import gen_clone

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
PACK = ROOT / "resourcepack"
BLOCKBENCH = TOOLS / "blockbench"
NS = "partygames"

# Animations Blockbench jouées par le plugin : nom du fichier JSON -> source .bbmodel
PLUGIN_ANIMATIONS = ROOT / "src" / "main" / "resources" / "animations"
ANIMATIONS = {
    "totem": BLOCKBENCH / "totem.bbmodel",
    "rope": BLOCKBENCH / "rope_anim.bbmodel",
}

# Version de format des packs de ressources de Minecraft 26.1.x (version.json du client : resource_major 84)
PACK_FORMAT = 84

# Pièces de la corde : nom -> export Blockbench
ROPE_PARTS = {
    "segment": TOOLS / "blockbench" / "rope_segment.json",
    "handle": TOOLS / "blockbench" / "rope_handle.json",
}
# Variables de texture de Blockbench ("0", "1"…) -> noms stables utilisés par les modèles enfants
TEXTURE_VARS = {"rope": "rope", "handle": "handle"}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def template_from_blockbench(export: Path) -> dict:
    """Export Blockbench -> gabarit : textures « #rope » / « #handle » au lieu de « #0 » / « #1 »."""
    model = json.loads(export.read_text(encoding="utf-8"))
    rename = {}
    for key, name in model.get("textures", {}).items():
        base = name.split("/")[-1].split(":")[-1]
        if base not in TEXTURE_VARS:
            raise ValueError(f"{export.name} : texture « {name} » inconnue (attendu : {list(TEXTURE_VARS)})")
        rename[key] = TEXTURE_VARS[base]
    for element in model["elements"]:
        element.pop("name", None)
        rot = element.get("rotation")
        if rot and rot.get("angle", 0) == 0:
            element.pop("rotation")  # rotation nulle ajoutée par Blockbench : inutile
        for face in element["faces"].values():
            face["texture"] = "#" + rename[face["texture"].lstrip("#")]
    out = {"textures": {"particle": "#rope"}, "elements": model["elements"]}
    if "display" in model:
        out["display"] = model["display"]
    return out


def build() -> list[str]:
    """Écrit les fichiers du pack. Retourne les identifiants item_model créés."""
    gen_rope_textures.main_into(PACK)
    item_ids = []
    models = PACK / "assets" / NS / "models" / "item" / "rope"
    items = PACK / "assets" / NS / "items" / "rope"
    for part, export in ROPE_PARTS.items():
        write_json(models / f"{part}.json", template_from_blockbench(export))
        for theme in gen_rope_textures.THEMES:
            textures = {"rope": f"{NS}:item/rope/{theme}"}
            if part == "handle":
                textures["handle"] = f"{NS}:item/rope/{theme}_handle"
            write_json(models / f"{theme}_{part}.json",
                       {"parent": f"{NS}:item/rope/{part}", "textures": textures})
            write_json(items / f"{theme}_{part}.json",
                       {"model": {"type": "minecraft:model", "model": f"{NS}:item/rope/{theme}_{part}"}})
            item_ids.append(f"{NS}:rope/{theme}_{part}")

    # ---- Totem : un modèle par os (gabarit + un enfant par thème), animations pour le plugin
    gen_totem_textures.main_into(PACK)
    totem = bbanim.load(BLOCKBENCH / "totem.bbmodel")
    totem_models = PACK / "assets" / NS / "models" / "item" / "totem"
    totem_items = PACK / "assets" / NS / "items" / "totem"
    for bone, model in bbanim.bone_models(totem, "totem").items():
        write_json(totem_models / f"{bone}.json", model)
        for theme in gen_totem_textures.THEMES:
            write_json(totem_models / f"{theme}_{bone}.json",
                       {"parent": f"{NS}:item/totem/{bone}",
                        "textures": {"totem": f"{NS}:item/totem/{theme}"}})
            write_json(totem_items / f"{theme}_{bone}.json",
                       {"model": {"type": "minecraft:model", "model": f"{NS}:item/totem/{theme}_{bone}"}})
            item_ids.append(f"{NS}:totem/{theme}_{bone}")

    # ---- Particules personnalisées : objet 2D par thème, affiché par la particule ITEM
    gen_fx_textures.main_into(PACK)
    for theme in gen_fx_textures.THEMES:
        write_json(PACK / "assets" / NS / "models" / "item" / "fx" / f"{theme}.json",
                   {"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/fx/{theme}"}})
        write_json(PACK / "assets" / NS / "items" / "fx" / f"{theme}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:item/fx/{theme}"}})
        item_ids.append(f"{NS}:fx/{theme}")

    # ---- Musiques d'ambiance du Jump Rope : une boucle par thème (streamée par le client)
    durations = gen_music.main_into(PACK)
    sounds = {}
    for theme in durations:
        sounds[f"music.jumprope.{theme}"] = {
            "sounds": [{"name": f"{NS}:music/jumprope/{theme}", "stream": True}],
            "subtitle": f"subtitles.{NS}.music.jumprope",
        }
    # ---- Bruitages du Smash Bros (gen_sfx.py), dans le même sounds.json
    # ---- Musiques de combat du Smash Bros : thème de map × intensité (gen_smash_music.py)
    smash_durations = gen_smash_music.main_into(PACK)
    for key in smash_durations:
        sounds[f"music.smash.{key}"] = {
            "sounds": [{"name": f"{NS}:music/smash/{key}", "stream": True}],
            "subtitle": f"subtitles.{NS}.music.jumprope",
        }
    write_json(ROOT / "src" / "main" / "resources" / "music" / "smash.json", smash_durations)
    # ---- Musiques du Floor : une par map × intensité (gen_floor_music.py)
    floor_durations = gen_floor_music.main_into(PACK)
    for key in floor_durations:
        sounds[f"music.floor.{key}"] = {
            "sounds": [{"name": f"{NS}:music/floor/{key}", "stream": True}],
            "subtitle": f"subtitles.{NS}.music.jumprope",
        }
    write_json(ROOT / "src" / "main" / "resources" / "music" / "floor.json", floor_durations)
    # ---- Musique du lobby : feu de camp à l'harmonica, version jour / nuit (gen_lobby_music.py)
    lobby_durations = gen_lobby_music.main_into(PACK)
    for key in lobby_durations:
        sounds[f"music.lobby.{key}"] = {
            "sounds": [{"name": f"{NS}:music/lobby/{key}", "stream": True}],
            "subtitle": f"subtitles.{NS}.music.jumprope",
        }
    write_json(ROOT / "src" / "main" / "resources" / "music" / "lobby.json", lobby_durations)
    # ---- Lobby : départ par le portail (voiles, écran de chargement, bruitages, gen_portail.py)
    portail_events, portail_fr, portail_en = gen_portail.build(PACK)
    sounds.update(portail_events)
    sfx_events, sfx_fr, sfx_en = gen_sfx.build(PACK, TOOLS / "previews" / "sfx_demo.ogg")
    sounds.update(sfx_events)
    sfx_fr.update(portail_fr)
    sfx_en.update(portail_en)
    # ---- Floor : voile d'eau (gen_floor_ambience.py)
    gen_floor_ambience.build(PACK)
    # ---- Dungeon : animation de chargement (police partygames:chargement + sons, gen_loading.py)
    gen_dungeon_hud.build(PACK)  # barre d'action du Dungeon (police partygames:dungeon_hud)
    gen_jumprope_hud.build(PACK)  # barre d'action de la Corde à Sauter (police partygames:jumprope_hud)
    gen_floor_hud.build(PACK)  # barre d'action et titres du Floor (polices partygames:floor_hud et floor_title)
    gen_floor_progress.build(PACK)  # barre de progression et classement du Floor (police partygames:floor_progress)
    gen_broadcast.build(PACK)  # cadre « en direct » du lobby pendant un broadcast vocal (police partygames:broadcast)
    gen_xp_bar.build(PACK)  # barre d'XP orange-jaune (sprites hud/experience_bar_*)
    gen_dungeon_nameplate.build(PACK)  # étiquettes des monstres (police partygames:dungeon_nameplate)
    load_events, load_fr, load_en = gen_loading.build(PACK)
    sounds.update(load_events)
    sfx_fr.update(load_fr)
    sfx_en.update(load_en)
    # ---- Dungeon : ambiances, pièges, mécanismes, monstres, musiques de la crypte (gen_dungeon_audio.py)
    crypt_events, crypt_fr, crypt_en, crypt_music = gen_dungeon_audio.build(
        PACK, TOOLS / "previews" / "dungeon_audio_demo.ogg")
    sounds.update(crypt_events)
    sfx_fr.update(crypt_fr)
    sfx_en.update(crypt_en)
    write_json(ROOT / "src" / "main" / "resources" / "music" / "dungeon.json", crypt_music)
    # ---- Forge en folie : bruitages (gen_forge_audio.py)
    forge_events, forge_fr, forge_en = gen_forge_audio.build(PACK, TOOLS / "previews" / "forge" / "sons")
    sounds.update(forge_events)
    sfx_fr.update(forge_fr)
    sfx_en.update(forge_en)
    # ---- Spleef : bruitages et musiques, plus les musiques de Forge en folie (gen_spleef_audio.py)
    spleef_events, spleef_fr, spleef_en, spleef_music, forge_music = gen_spleef_audio.build(
        PACK, TOOLS / "previews" / "spleef" / "sons")
    sounds.update(spleef_events)
    sfx_fr.update(spleef_fr)
    sfx_en.update(spleef_en)
    write_json(ROOT / "src" / "main" / "resources" / "music" / "spleef.json", spleef_music)
    write_json(ROOT / "src" / "main" / "resources" / "music" / "forge.json", forge_music)
    # ---- Le Grand Casse : bruitages et musiques (gen_casse_audio.py)
    casse_events, casse_fr, casse_en, casse_music = gen_casse_audio.build(
        PACK, TOOLS / "previews" / "casse" / "sons")
    sounds.update(casse_events)
    sfx_fr.update(casse_fr)
    sfx_en.update(casse_en)
    write_json(ROOT / "src" / "main" / "resources" / "music" / "casse.json", casse_music)
    # ---- La Couronne : bruitages et musiques (gen_couronne_audio.py)
    couronne_events, couronne_fr, couronne_en, couronne_music = gen_couronne_audio.build(
        PACK, TOOLS / "previews" / "couronne" / "sons")
    sounds.update(couronne_events)
    sfx_fr.update(couronne_fr)
    sfx_en.update(couronne_en)
    write_json(ROOT / "src" / "main" / "resources" / "music" / "couronne.json", couronne_music)
    write_json(PACK / "assets" / NS / "sounds.json", sounds)
    write_json(PACK / "assets" / NS / "lang" / "fr_fr.json",
               {f"subtitles.{NS}.music.jumprope": "Musique d'ambiance", **sfx_fr})
    write_json(PACK / "assets" / NS / "lang" / "en_us.json",
               {f"subtitles.{NS}.music.jumprope": "Ambient music", **sfx_en})
    # Durée exacte de chaque boucle : le plugin la relance pile à la fin
    write_json(ROOT / "src" / "main" / "resources" / "music" / "jumprope.json",
               {theme: round(sec, 3) for theme, sec in durations.items()})

    # ---- Smash Bros : armes et objets 3D, HUD, menu de sélection, infobulles (gen_smash.py)
    item_ids += gen_smash.build(PACK)
    # ---- Dungeon Escape : coiffes, armes, sorts, monstres animés (gen_dungeon.py)
    item_ids += gen_dungeon.build(PACK)
    # ---- Dungeon Escape : icones de la carte et police de la legende (gen_dungeon_map.py)
    gen_dungeon_map.build(PACK)
    # ---- Dungeon Escape : voile de la cinematique du monte-charge (gen_dungeon_cinematique.py)
    gen_dungeon_cinematique.build(PACK)
    # ---- Dungeon Escape : mini-carte en haut a droite (police, barre de boss invisible, shader)
    gen_dungeon_minimap.build(PACK)
    # ---- Habillage de l'interface par mini-jeu : mini-packs gamepacks/<id>/ (gen_game_skins.py)
    gen_game_skins.build()
    # ---- Sidebar : logo, panneau, icônes (police partygames:sidebar, gen_sidebar.py)
    gen_sidebar.build(PACK)
    # ---- Lobby : fonds des menus, icônes des boutons, drapeaux d'équipe 3D (gen_lobby.py)
    gen_lobby.build(PACK)
    # ---- VFX : sprites animés, fil, voiles d'écran (gen_vfx.py)
    item_ids += gen_vfx.build(PACK)
    # ---- The Floor Is Water : flèche-guide du parcours, item Guide (gen_floor.py)
    item_ids += gen_floor.build(PACK)
    # ---- The Floor Is Water : reflets animés sur la marée (gen_floor_water.py)
    item_ids += gen_floor_water.build(PACK)
    # ---- Forge en folie : objets, postes, créatures (gen_forge.py), puis tickets de commande en haut
    #      à droite (police partygames:forge_hud + règle du shader, gen_forge_hud.py : après la mini-carte)
    item_ids += gen_forge.build(PACK)
    gen_forge_hud.build(PACK)
    # ---- Spleef : pelles, compétences, bonus, bordures 3D, voiles d'écran (gen_spleef.py)
    item_ids += gen_spleef.build(PACK)
    # ---- Le Grand Casse : œuvres, vitrines, estrades, cloche, caisses, gadgets, gardien (gen_casse.py)
    item_ids += gen_casse.build(PACK)
    gen_casse_hud.build(PACK)  # barre d'action du Casse (police partygames:casse_hud)
    gen_toast.build(PACK)  # plaques de barre d'action communes (police partygames:toast)
    gen_spleef_hud.build(PACK)  # barre d'action du Spleef (police partygames:spleef_hud)
    # ---- La Couronne : socles, trônes et grille, boîtes mystère, bonus, banane, filet, pièce (gen_couronne.py)
    item_ids += gen_couronne.build(PACK)
    # ---- Lobby : clone animé au skin d'un joueur (membres + shader core/entity, gen_clone.py)
    item_ids += gen_clone.build(PACK)

    # Keyframes (totem, corde) : embarquées dans le plugin, pas dans le pack
    for name, source in ANIMATIONS.items():
        write_json(PLUGIN_ANIMATIONS / f"{name}.json", bbanim.animation_data(bbanim.load(source)))

    write_json(PACK / "pack.mcmeta", {
        "pack": {
            "description": "§6PartyGames §7- textures du serveur",
            "min_format": PACK_FORMAT,
            "max_format": PACK_FORMAT,
        }
    })
    return item_ids


def make_zip(target: Path) -> str:
    """Zip reproductible (ordre et dates fixes) ; retourne son SHA-1."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in PACK.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(f.relative_to(PACK).as_posix(), date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())
    return hashlib.sha1(target.read_bytes()).hexdigest()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Construit le pack de ressources PartyGames.")
    p.add_argument("--zip", type=Path, help="Écrit aussi un zip du pack (test manuel)")
    args = p.parse_args()

    ids = build()
    print(f"Pack écrit dans {PACK} ({len(ids)} items) :")
    for i in ids:
        print("  ", i)
    if args.zip:
        sha1 = make_zip(args.zip)
        print(f"Zip : {args.zip}  sha1={sha1}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
