#!/usr/bin/env python3
"""
Construit le pack de ressources SkyDefender dans resourcepack/ (tout est régénéré).
  1. Modèles 3D (gen_models.py, fx.py) : baguette, cadre du menu radial, effets des sorts.
  2. Icônes 2D (icons.py) : sorts (avec cadre 3D dans le menu radial), sorts verrouillés, menus.
  2b. Polices (hud.py) : minecraft:custom (mêmes caractères que l'enum Ressources), skydefender:hud
     (barre d'action), skydefender:gui (fonds de menus).
  3. Définitions d'items (assets/skydefender/items/...) : ce sont les identifiants que le plugin
     met dans le composant item_model (ex. skydefender:spell/accio).
  4. Bruitages (gen_sfx.py) : sounds.json et sous-titres (lang).
  5. pack.mcmeta et pack.png.
Les fichiers non générés de resourcepack/ (BRAINSTORM.md, CONTRAT.md, apercus/) sont conservés
et exclus du zip.
Utilisation : python build_pack.py [--zip chemin.zip]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image

import chat
import end_menu
import extras
import fx
import fx_sorts
import gardiens
import gen_models
import gen_music
import gen_sfx
import hud
import icons
import inventaire
import lobby_menu
import lobby_models
import meubles
import donjons
import maraudeur
import minerais
import reliques
import sidebar

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
PACK = ROOT / "resourcepack"
PREVIEWS = PACK / "apercus"
NS = "skydefender"
PACK_FORMAT = 84            # Minecraft 26.1.x (même valeur que PartyGames)
NOT_IN_ZIP = ("apercus/", "BRAINSTORM.md", "CONTRAT.md")


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def model(ref: str) -> dict:
    return {"type": "minecraft:model", "model": ref}


def flat_item(rel: str, img: Image.Image) -> str:
    """Icône plate : texture + modèle item/generated + définition d'item. Retourne l'identifiant."""
    tex = PACK / "assets" / NS / "textures" / "item" / f"{rel}.png"
    tex.parent.mkdir(parents=True, exist_ok=True)
    img.save(tex)
    write_json(PACK / "assets" / NS / "models" / "item" / f"{rel}.json",
               {"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/{rel}"}})
    write_json(PACK / "assets" / NS / "items" / f"{rel}.json", {"model": model(f"{NS}:item/{rel}")})
    return f"{NS}:{rel}"


def spell_item(sid: str) -> dict:
    """
    Icône d'un sort. Partout : l'icône plate. Dans une ItemDisplay (contexte « none », le menu
    radial) : l'icône dans un cadre octogonal 3D, doré et à gemmes lumineuses quand le plugin
    lève custom_model_data.flags[0] (sort survolé).
    """
    icon = model(f"{NS}:item/spell/{sid}")
    framed = {"type": "minecraft:composite", "models": [
        {"type": "minecraft:condition", "property": "minecraft:custom_model_data", "index": 0,
         "on_true": model(f"{NS}:item/radial/frame_selected"), "on_false": model(f"{NS}:item/radial/frame")},
        icon]}
    return {"model": {"type": "minecraft:select", "property": "minecraft:display_context",
                      "cases": [{"when": "none", "model": framed}], "fallback": icon}}


def wand_item() -> dict:
    """
    Baguette : pointe lumineuse (wand_ready) tant que l'objet n'est pas en recharge, pointe éteinte
    (wand) pendant la recharge vanilla de son groupe (composant use_cooldown, Player#setCooldown).
    Seul Expelliarmus pose une recharge vanilla (joueur désarmé) : sinon la pointe reste allumée.
    """
    return {"model": {"type": "minecraft:range_dispatch", "property": "minecraft:cooldown",
                      "entries": [{"threshold": 0.0001, "model": model(f"{NS}:item/wand")}],
                      "fallback": model(f"{NS}:item/wand_ready")}}


def clean() -> None:
    shutil.rmtree(PACK / "assets", ignore_errors=True)
    for f in ("pack.mcmeta", "pack.png"):
        (PACK / f).unlink(missing_ok=True)


def pack_icon() -> Image.Image:
    """pack.png : le grimoire sur un médaillon, agrandi sans lissage."""
    base = icons.medallion("DEFENSIVE").reduce()
    book = icons.Canvas()
    icons.menu_spellbook(book)
    sym = book.reduce().resize((24, 24), Image.NEAREST)
    base.alpha_composite(sym, (4, 4))
    return base.resize((128, 128), Image.NEAREST)


def build() -> dict[str, list[str]]:
    clean()
    ids: dict[str, list[str]] = {"wand": [], "spell": [], "spell_locked": [], "menu": [], "fx": []}

    # 1. modèles 3D
    gen_models.build(PACK, PREVIEWS)
    write_json(PACK / "assets" / NS / "items" / "wand.json", wand_item())
    write_json(PACK / "assets" / NS / "items" / "wand_unlit.json", {"model": model(f"{NS}:item/wand")})
    write_json(PACK / "assets" / NS / "items" / "wand_lit.json", {"model": model(f"{NS}:item/wand_ready")})
    ids["wand"] = [f"{NS}:wand", f"{NS}:wand_unlit", f"{NS}:wand_lit"]
    fx.build(PACK, PREVIEWS)
    FX_SIMPLE = ("boule_du_phenix", "avada_kedavra", "imobulus", "protego_maxima", "episkey", "ventus", "fulgur",
                 "lumos", "apparition", "celeritas", "switch", "portus_instantum", "accio")
    for mid in (f"fx/{m}" for m in FX_SIMPLE):
        write_json(PACK / "assets" / NS / "items" / f"{mid}.json", {"model": model(f"{NS}:item/{mid}")})
    write_json(PACK / "assets" / NS / "items" / "fx" / "umbra_porta.json", {"model": {
        "type": "minecraft:composite",
        "models": [model(f"{NS}:item/fx/umbra_porta_cadre"), model(f"{NS}:item/fx/umbra_porta_voile")]}})
    write_json(PACK / "assets" / NS / "items" / "flag.json", {"model": model(f"{NS}:item/flag")})
    ids["flag"] = [f"{NS}:flag"]
    # 3b. lobby (session menus du lobby) : objets 3D de la hotbar, fonds des menus, lobby_gui.json
    ids["lobby"] = []
    for mid in lobby_models.build(PACK, PREVIEWS):
        write_json(PACK / "assets" / NS / "items" / f"{mid}.json", {"model": model(f"{NS}:item/{mid}")})
        ids["lobby"].append(f"{NS}:{mid}")
    lm = lobby_menu.build(PACK, PREVIEWS / "lobby")
    ids["lobby"] += [f"police {NS}:lobby", f"polices {NS}:lobby_row0..6"] + [f"fond {m}" for m in lm["menus"]] + [f"calque {o}" for o in lm["overlays"]]
    # 3c. objets 3D de décoration (meubles.py) : modèles, définitions d'items, src/main/resources/furniture.json
    ids["furniture"] = [f"{NS}:{mid}" for mid in meubles.build(PACK, PREVIEWS)]
    ids["fx"] = [f"{NS}:fx/{m}" for m in FX_SIMPLE + ("umbra_porta",)]
    # 3a. effets ajoutés par la refonte des sorts (fx_sorts.py) : explosions, aperçus de visée, rafales, gâteau
    ids["fx"] += [f"{NS}:{m}" for m in fx_sorts.build(PACK, PREVIEWS / "sorts")]
    # 3e. bordure circulaire (panneau de bouclier) et écran de réapparition (session audit)
    ids["extras"] = extras.build(PACK, PREVIEWS / "extras")
    # 3g. habillage des messages du chat (police skydefender:chat, classe Java Msg)
    ids["extras"] += chat.build(PACK, PREVIEWS / "chat")
    # 3h. écran de fin de partie (session écran de fin) : tableau des scores, annonce, médailles, end_gui.json
    ids["end"] = end_menu.build(PACK, PREVIEWS / "fin")
    # 3d. sidebar et badges d'équipe (session menus du lobby) : police skydefender:sidebar, sidebar.json
    sb = sidebar.build(PACK, PREVIEWS / "sidebar")
    ids["sidebar"] = [f"police {NS}:sidebar ({sb['glyphs']} glyphes)"] if sb else []
    # 3f. Carte du Maraudeur en haut à gauche (police skydefender:maraudeur + shader de texte, maraudeur.py)
    ids["maraudeur"] = maraudeur.build(PACK, PREVIEWS / "maraudeur")

    # 2-3. icônes
    sheet = []
    for sid in icons.SPELLS:
        img = icons.spell_icon(sid)
        ids["spell"].append(flat_item(f"spell/{sid}", img))
        write_json(PACK / "assets" / NS / "items" / "spell" / f"{sid}.json", spell_item(sid))
        lk = icons.locked(img)
        ids["spell_locked"].append(flat_item(f"spell/{sid}_locked", lk))
        sheet.append((sid, img))
    for sid in icons.SPELLS:
        sheet.append((sid[:12] + " (v.)", icons.locked(icons.spell_icon(sid))))
    for mid in icons.MENU_ICONS:
        img = icons.menu_icon(mid)
        ids["menu"].append(flat_item(f"menu/{mid}", img))
        sheet.append((mid, img))
    write_json(PACK / "assets" / NS / "items" / "menu" / "invisible.json", {"model": {"type": "minecraft:empty"}})
    ids["menu"].append(f"{NS}:menu/invisible")
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    icons.contact_sheet(sheet, cols=8).save(PREVIEWS / "icones.png")

    # 2b. polices
    font_tex = PACK / "assets" / NS / "textures" / "font"
    write_json(PACK / "assets" / "minecraft" / "font" / "custom.json", hud.custom_font(font_tex / "custom"))
    write_json(PACK / "assets" / NS / "font" / "hud.json", hud.hud_font(font_tex / "hud"))
    write_json(PACK / "assets" / NS / "font" / "hud_label.json", hud.hud_label_font(font_tex / "hud"))
    write_json(PACK / "assets" / NS / "font" / "gui.json", hud.gui_font(font_tex / "gui"))
    write_json(PACK / "assets" / "minecraft" / "font" / "anton.json", hud.anton_font(font_tex))
    ids["font"] = ["minecraft:custom", "minecraft:anton", f"{NS}:hud", f"{NS}:hud_label", f"{NS}:gui"]
    hud_previews()
    radial_preview()

    # 4. sons
    events, fr, en = gen_sfx.build(PACK, PREVIEWS / "sons")
    mev, mfr, men, durations = gen_music.build(PACK, PREVIEWS / "sons")
    events.update(mev)
    fr.update(mfr)
    en.update(men)
    write_json(PREVIEWS / "durees_musiques.json", durations)
    write_json(PACK / "assets" / NS / "sounds.json", events)
    write_json(PACK / "assets" / NS / "lang" / "fr_fr.json", fr)
    write_json(PACK / "assets" / NS / "lang" / "en_us.json", en)
    # 4b. Reliques de la Mort (reliques.py) : modèles, cape portée, halo au sol ; ses sons se fusionnent
    # dans sounds.json et les sous-titres qui viennent d'être écrits
    ids["reliques"] = reliques.build(PACK, PREVIEWS / "reliques")
    # 4c. Minerais spéciaux et Patronus (minerais.py) : textures des minerais du Nether, objets, Patronus 3D,
    # police skydefender:loading ; ses sons ores.* se fusionnent aussi dans sounds.json
    ids["minerais"] = minerais.build(PACK, PREVIEWS / "minerais")
    # 4d. Donjons (donjons.py) : barre de vie du gardien du trésor, police skydefender:boss
    ids["donjons"] = donjons.build(PACK, PREVIEWS / "donjons")
    # 4e. Gardiens des donjons (gardiens.py) : chefs, monstres et compétences en pièces articulées, gardiens.json
    ids["gardiens"] = gardiens.build(PACK, PREVIEWS / "gardiens")
    ids["sound"] = [f"{NS}:{e}" for e in events] + [i for i in ids["reliques"] + ids["minerais"]
                                                    if "relic." in i or "ores." in i]

    # 4f. Peintures : les images de l'ancien pack remplacent les tableaux de Minecraft (même nom de fichier que
    # la variante d'origine, la taille en pixels n'a pas d'importance : l'image est étirée sur le tableau)
    paintings = PACK / "assets" / "minecraft" / "textures" / "painting"
    paintings.mkdir(parents=True, exist_ok=True)
    for src in sorted((TOOLS / "sources" / "peintures").glob("*.png")):
        shutil.copyfile(src, paintings / src.name)

    # 4g. Barre d'action et fond de l'inventaire du joueur (inventaire.py) : textures du jeu remplacées
    inventaire.build(PACK, PREVIEWS)

    # 5. métadonnées
    write_json(PACK / "pack.mcmeta", {"pack": {
        "description": "§bSkyDefender §7- sorts, baguettes et sons",
        "min_format": PACK_FORMAT, "max_format": PACK_FORMAT}})
    pack_icon().save(PACK / "pack.png")
    return ids


def hud_previews() -> None:
    """Aperçus de l'interface : glyphes de la police, menus dessinés posés sur un coffre."""
    font_tex = PACK / "assets" / NS / "textures" / "font"
    glyphs = [Image.open(p) for p in sorted((font_tex / "custom").glob("*.png")) if p.stem not in ("logo", "teams")]
    glyphs += [Image.open(font_tex / "hud" / f"gauge_{k}.png") for k in (0, 3, 7, 10)]
    glyphs.append(Image.open(font_tex / "hud" / "gauge_ready.png"))
    W = max(g.width for g in glyphs) + 8
    H = sum(g.height + 4 for g in glyphs) + 4
    sheet = Image.new("RGBA", (W, H), (60, 60, 72, 255))
    y = 4
    for g in glyphs:
        sheet.alpha_composite(g, (4, y))
        y += g.height + 4
    logo = Image.open(font_tex / "custom" / "logo.png")
    out = Image.new("RGBA", (W * 4 + logo.width * 2 + 20, max(H * 4, logo.height * 2)), (60, 60, 72, 255))
    out.alpha_composite(sheet.resize((W * 4, H * 4), Image.NEAREST), (0, 0))
    out.alpha_composite(logo.resize((logo.width * 2, logo.height * 2), Image.NEAREST), (W * 4 + 10, 0))
    out.save(PREVIEWS / "hud.png")
    anton = Image.open(font_tex / "anton.png")
    bg = Image.new("RGBA", anton.size, (120, 30, 30, 255))
    bg.alpha_composite(anton)
    bg.resize((anton.width * 4, anton.height * 4), Image.NEAREST).save(PREVIEWS / "police_anton.png")
    sp = {sid: icons.spell_icon(sid) for sid in icons.SPELLS}
    sl = list(sp.values())
    menus = [
        hud.chest_preview(hud.teams_background(), {}, 6, ""),
        hud.chest_preview(hud.spellbook_background(), {i: sl[i] for i in range(len(sl))}, 6, ""),
        hud.chest_preview(hud.favorites_background(), {10: sl[3], 12: sl[5], **{27 + i: sl[i] for i in range(len(sl))}}, 6, ""),
        hud.chest_preview(hud.unlock_background(), {4: sl[0], 13: icons.menu_icon("xp_cost"), 18: icons.menu_icon("back"),
                                                    22: icons.menu_icon("unlock")}, 3, ""),
    ]
    W = sum(m.width for m in menus) + 10 * (len(menus) - 1)
    out = Image.new("RGBA", (W, max(m.height for m in menus)), (40, 40, 48, 255))
    x = 0
    for m in menus:
        out.alpha_composite(m, (x, 0))
        x += m.width + 10
    out.save(PREVIEWS / "menus.png")


def radial_preview() -> None:
    """Menu radial : icônes de sorts dans leur cadre 3D (normal, puis survolé), vues de face et de biais."""
    import modelkit
    import paint
    tiles = []
    for frame_id in ("radial/frame", "radial/frame_selected"):
        frame = modelkit.load_bbmodel(modelkit.bb_path(frame_id))
        for sid in ("boule_du_phenix", "protego_maxima", "umbra_porta"):
            icon = icons.spell_icon(sid)
            tex = frame["texture"]
            atlas = Image.new("RGBA", (tex.width + 32, max(tex.height, 32)))
            atlas.paste(tex, (0, 0))
            atlas.paste(icon, (tex.width, 0))
            cubes = list(frame["cubes"]) + [{"from": [0, 0, 7.5], "to": [16, 16, 8.5], "rot": None, "light": 0}]
            uvs = list(frame["uvs"]) + [{"south": [tex.width, 0, tex.width + 32, 32]}]
            for rot in ((0, 0, 0), (10, 30, 0)):
                tiles.append(paint.render(cubes, atlas, uvs, rot, 200))
    sheet = Image.new("RGBA", (200 * 6, 200 * 2), (32, 34, 48, 255))
    for i, t in enumerate(tiles):
        sheet.alpha_composite(t, ((i % 6) * 200, (i // 6) * 200))
    sheet.save(PREVIEWS / "menu_radial.png")


def make_zip(target: Path) -> str:
    """Zip reproductible (ordre et dates fixes), sans les aperçus ni la doc ; retourne son SHA-1."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(p for p in PACK.rglob("*") if p.is_file()):
            rel = f.relative_to(PACK).as_posix()
            if rel.startswith(NOT_IN_ZIP):
                continue
            info = zipfile.ZipInfo(rel, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())
    return hashlib.sha1(target.read_bytes()).hexdigest()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Construit le pack de ressources SkyDefender.")
    p.add_argument("--zip", type=Path, help="Écrit aussi un zip du pack (test manuel)")
    args = p.parse_args()
    ids = build()
    print(f"Pack écrit dans {PACK} :")
    for k, v in ids.items():
        print(f"  {k} ({len(v)}) : {', '.join(v)}")
    if args.zip:
        print(f"Zip : {args.zip}  sha1={make_zip(args.zip)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
