#!/usr/bin/env python3
"""
Minerais spéciaux et Patronus (session minerais) :

  Blocs du Nether retexturés (le jeu n'a pas de Nether), 16×16, dans assets/minecraft/textures/block/ :
    nether_quartz_ore            Poudre de Cheminette : paillettes vertes qui luisent dans la pierre
    nether_gold_ore              Cristal de Patronus : éclats argent-bleu lumineux dans la pierre
    chiseled_nether_bricks       Poudre de Cheminette dans la deepslate
    cracked_nether_bricks        Cristal de Patronus dans la deepslate
    red_nether_bricks            Éclat de pierre philosophale dans la pierre
    ancient_debris_side / _top   Éclat de pierre philosophale : éclats rouge sang dans la deepslate
  Le fond est la vraie texture vanilla (stone / deepslate) lue dans le jar local si on le trouve
  (%APPDATA%/.minecraft/versions/26.1.x), sinon une pierre dessinée en code.
  Les modèles de bloc vanilla (cube_all, cube_column pour ancient_debris) et les objets-blocs
  correspondants n'ont pas besoin d'être redéfinis : ils pointent déjà vers ces textures.

  Objets plats 32×32 (item/generated) : ore/floo_fragment, ore/floo_powder, ore/patronus_crystal, ore/philosopher_shard,
    ore/philosopher_stone, ore/happy_memory.

  Patronus 3D (ItemDisplay, transform NONE ou FIXED, échelle 1 ≈ 1 bloc) : patronus/stag, otter, cat, hare,
    wolf, swan. Pattes au point de l'entité (y = 8 du modèle), centrés en x et z, tête vers -z du modèle.
    Matériaux « spectraux » (argent-bleu, haut clair, bas bleuté, liseré blanc), light_emission 15,
    shade false.

  Police skydefender:loading : barre de chargement dans le titre d'une barre de boss blanche (invisible).
    U+E900 cadre (W = 182, hauteur 12, ascent 10), U+E901..U+E928 remplissage k/40, U+E930 espace −(W+1).

  Sons ores.moonstone (fragment de Cheminette absorbé, nom gardé), ores.patronus_summon, ores.patronus_fade, ores.philosopher_revive, ores.generated
    (fusionnés dans sounds.json et les sous-titres, le reste est gardé).

Utilisation seule : python minerais.py [--reset]   (--reset : réécrit les .bbmodel des Patronus depuis ce fichier)
Aperçus : resourcepack/apercus/minerais/. build_pack.py l'appelle aussi (étape 4c, après reliques).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import icons as I
import modelkit as mk
import models as sm
import paint
from synth import (SR, bell, crystal, curve, env_ad, formant_voice, lowpass, master, mix, n_of, noise, reverb,
                   shimmer, sine, whoosh)

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def lerp(a, b, t):
    return tuple(max(0, min(255, round(x + (y - x) * t))) for x, y in zip(a[:3], b[:3]))


# ============================================================================================
#  1. Textures de blocs (16×16)
# ============================================================================================

def _vanilla_block(name: str) -> Image.Image | None:
    """Texture vanilla depuis le jar local (comme les aperçus de lobby_menu.py), None si absent."""
    import os
    import zipfile
    base = Path(os.environ.get("APPDATA", "")) / ".minecraft" / "versions"
    for v in ("26.1.2", "26.1.1", "26.1", "26.2"):
        jar = base / v / f"{v}.jar"
        if jar.exists():
            try:
                with zipfile.ZipFile(jar) as z, z.open(f"assets/minecraft/textures/block/{name}.png") as f:
                    return Image.open(f).convert("RGBA").crop((0, 0, 16, 16))
            except KeyError:
                continue
    return None


def _procedural_stone(dark: bool) -> Image.Image:
    """Pierre (ou deepslate) dessinée en code si le jar n'est pas là : taches douces, quelques creux."""
    img = Image.new("RGBA", (16, 16))
    px = img.load()
    for y in range(16):
        for x in range(16):
            n = paint._h(7 if dark else 3, x // 2 + (y // 3) * 5, y // 2) % 100
            m = paint._h(11, x, y) % 100
            if dark:  # deepslate : stries horizontales sombres
                v = 78 + (n - 50) * 0.22 + (-12 if (y * 5 + x // 4) % 7 == 0 else 0) + (m - 50) * 0.08
                c = (int(v), int(v), int(v + 6))
            else:
                v = 125 + (n - 50) * 0.32 + (m - 50) * 0.12 + (-22 if m > 95 else 0)
                c = (int(v), int(v), int(v))
            px[x, y] = c + (255,)
    return img


def stone_base() -> Image.Image:
    return _vanilla_block("stone") or _procedural_stone(False)


def deepslate_base() -> Image.Image:
    return _vanilla_block("deepslate") or _procedural_stone(True)


# Cartes 16×16 des gemmes. Lettres : . fond, d contour sombre, b/m/l/h teintes (sombre → reflet),
# p reflet secondaire (nacre lilas, braise), g halo de lueur (fond éclairci, teinté).
FLOO_MAP = [
    "................",
    "..d.......g.....",
    ".dld.....gdd....",
    "..dmd...gdhld...",
    "...d.....dmbd...",
    "..........dd..p.",
    ".....gd.........",
    "....gdhld.......",
    "....dlmmbd...d..",
    ".....dbbd...dld.",
    "......dd.....d..",
    ".p.........gd...",
    "..dd......gdhd..",
    ".dhld......dmbd.",
    "..dbd.......dd..",
    "...d............",
]
MOONSTONE_MAP = [
    "................",
    "..ddd......gg...",
    ".dlhld....gddg..",
    ".dmlmpd..gdhld..",
    ".dbmmpd..gdmpd..",
    "..dbbd....gddg..",
    "...dd.....g.....",
    "......gddd......",
    ".....gdhllpd....",
    ".....gdlmmpd....",
    "......dbmmbd....",
    ".......ddddg....",
    ".gg.........ddd.",
    "gddg.......dhlpd",
    "gdhdg......dbmbd",
    ".gdd........ddd.",
]
PATRONUS_MAP = [
    "............g...",
    "...........gdg..",
    "..g.......gdhdg.",
    ".gdg......dlhd..",
    ".dhd.....gdlbd..",
    ".dld.....dmlbd..",
    ".dmbd....dmbd...",
    "..dbd.....dd....",
    "...d............",
    ".......g......g.",
    "......gdg....gdg",
    "......dhdg...dhd",
    ".....gdlbd...dld",
    ".....dmlbd..gdbd",
    "......dmbd...dd.",
    ".......dd.......",
]
PHILOSOPHER_MAP = [
    "................",
    "...d.......dd...",
    "..dhd.....dlhd..",
    "..dlmd...dmlbd..",
    ".dmlbd...dbmd...",
    ".dbmd.....dd....",
    "..dd............",
    ".......dd.......",
    "......dhld......",
    ".....dlmhbd.....",
    ".....dmlmbd...d.",
    "......dbbd...dhd",
    ".......dd....dmd",
    "..dd.........dbd",
    ".dlhd.........d.",
    ".dbmd...........",
]

ORE_COLORS = {
    # Poudre de Cheminette : paillettes vert émeraude, cœur presque blanc, grains de suie, halo vert
    "floo": {"d": (18, 66, 36), "b": (34, 140, 66), "m": (64, 206, 98), "l": (150, 246, 168),
             "h": (232, 255, 236), "p": (54, 52, 48), "g": ((80, 230, 120), 0.30)},
    # Pierre de lune : nacre blanche, bleu pâle, reflet lilas
    "moonstone": {"d": (70, 78, 98), "b": (146, 176, 214), "m": (196, 214, 236), "l": (228, 238, 250),
                  "h": (255, 255, 255), "p": (214, 202, 240), "g": ((200, 220, 255), 0.22)},
    # Cristal de Patronus : argent bleuté, halo lumineux
    "patronus": {"d": (52, 64, 96), "b": (112, 146, 206), "m": (164, 194, 236), "l": (214, 232, 255),
                 "h": (255, 255, 255), "p": (190, 214, 255), "g": ((170, 205, 255), 0.38)},
    # Pierre philosophale : rouge sang, grenat, braise
    "philosopher": {"d": (34, 6, 10), "b": (104, 12, 26), "m": (156, 22, 36), "l": (212, 54, 62),
                    "h": (255, 150, 140), "p": (232, 90, 70), "g": ((200, 40, 40), 0.25)},
}


def ore_texture(base: Image.Image, rows: list[str], colors: dict) -> Image.Image:
    img = base.copy()
    px = img.load()
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch == "g":
                tint, k = colors["g"]
                px[x, y] = lerp(px[x, y], tint, k) + (255,)
            else:
                px[x, y] = colors[ch] + (255,)
    return img


def build_blocks(pack: Path, previews: Path | None) -> list[str]:
    out = pack / "assets" / "minecraft" / "textures" / "block"
    out.mkdir(parents=True, exist_ok=True)
    stone, deep = stone_base(), deepslate_base()
    tex = {
        "nether_quartz_ore": ore_texture(stone, FLOO_MAP, ORE_COLORS["floo"]),
        "nether_gold_ore": ore_texture(stone, PATRONUS_MAP, ORE_COLORS["patronus"]),
        "ancient_debris_side": ore_texture(deep, PHILOSOPHER_MAP, ORE_COLORS["philosopher"]),
        "ancient_debris_top": ore_texture(deep, PHILOSOPHER_MAP, ORE_COLORS["philosopher"]),
        "chiseled_nether_bricks": ore_texture(deep, FLOO_MAP, ORE_COLORS["floo"]),
        "cracked_nether_bricks": ore_texture(deep, PATRONUS_MAP, ORE_COLORS["patronus"]),
        "red_nether_bricks": ore_texture(stone, PHILOSOPHER_MAP, ORE_COLORS["philosopher"]),
    }
    for name, img in tex.items():
        img.save(out / f"{name}.png")
    if previews is not None:
        # chaque minerai agrandi, puis posé en 3×3 au milieu de pierre / deepslate (raccords, lisibilité)
        S = 8
        cols = [("nether_quartz_ore", stone), ("chiseled_nether_bricks", deep), ("nether_gold_ore", stone),
                ("cracked_nether_bricks", deep), ("red_nether_bricks", stone), ("ancient_debris_side", deep)]
        sheet = Image.new("RGBA", (len(cols) * (16 * S + 16 * 5 + 30) + 10, 16 * 5 + 16 * S // 2 + 40),
                          (32, 34, 48, 255))
        x = 10
        for name, bg in cols:
            sheet.alpha_composite(tex[name].resize((16 * S, 16 * S), Image.NEAREST), (x, 10))
            wall = Image.new("RGBA", (16 * 5, 16 * 5))
            for j in range(5):
                for i in range(5):
                    t = tex[name] if 1 <= i <= 3 and 1 <= j <= 3 and (i + j) % 2 == 0 else bg
                    wall.alpha_composite(t, (i * 16, j * 16))
            sheet.alpha_composite(wall.resize((16 * 5 * 2, 16 * 5 * 2), Image.NEAREST)
                                  .resize((16 * 5, 16 * 5), Image.NEAREST), (x + 16 * S + 10, 10))
            ImageDraw.Draw(sheet).text((x, 16 * S + 16), name, fill=(220, 220, 230))
            x += 16 * S + 16 * 5 + 30
        sheet.save(previews / "blocs.png")
    return [f"minecraft:block/{n}" for n in tex]


# ============================================================================================
#  2. Objets plats 32×32
# ============================================================================================

def _sparkle(c: I.Canvas, x, y, r, col="#f4f8ff"):
    c.star(x, y, r, r * 0.3, col, points=4)


def icon_floo_fragment() -> Image.Image:
    """Petit tas de poudre verte scintillante, trois paillettes qui brillent."""
    c = I.Canvas()
    c.ellipse(16, 23.5, 11.5, 4.6, "#1f7a3c")           # base du tas
    c.poly([(5, 23), (11, 15), (16, 11.5), (21, 15), (27, 23)], "#2fae56")
    c.poly([(9, 22), (13, 16), (16, 13.5), (19, 16), (23, 22)], "#4fd877")
    c.ellipse(14.5, 16.5, 2.6, 1.6, "#a6f5ba")           # reflet
    for (x, y) in ((10, 20.5), (19.5, 19), (15.5, 21.5), (22.5, 21.5), (12.5, 18)):
        c.circle(x, y, 0.75, "#e8ffec")
    _sparkle(c, 8, 9, 2.8, "#c8ffd4")
    _sparkle(c, 25.5, 8, 2.2, "#7cf0a0")
    _sparkle(c, 27, 16.5, 1.8)
    return c.reduce(outline="#0d3a1c")


def icon_floo_powder() -> Image.Image:
    """Pot de terre à couvercle, rempli de poudre verte qui déborde et fume en vert."""
    c = I.Canvas()
    c.ellipse(16, 26.5, 9, 2.6, "#6b4a2e")               # pied du pot
    c.poly([(8, 13), (24, 13), (25.5, 20), (23, 26.5), (9, 26.5), (6.5, 20)], "#9a6a3f")
    c.poly([(9.5, 14), (13, 14), (11.5, 25.5), (9.6, 25.5), (8, 20)], "#b98652")   # lumière sur la panse
    c.rect(9.5, 19, 22.5, 20.4, "#5a3b22")                 # cordelette
    c.ellipse(16, 13, 8.6, 2.6, "#3a2716")                 # col
    c.ellipse(16, 12.2, 7.4, 2.2, "#3dcc66")               # poudre
    c.ellipse(14.6, 11.6, 3.2, 1.0, "#a6f5ba")
    c.circle(11, 9, 2.2, "#5fe08a")                        # volutes vertes
    c.circle(15, 6.5, 2.8, "#4fd877")
    c.circle(20, 4.5, 2.0, "#7cf0a0")
    _sparkle(c, 25.5, 8.5, 2.4, "#c8ffd4")
    _sparkle(c, 6, 15, 1.8, "#7cf0a0")
    return c.reduce(outline="#2a1a0c")


def icon_moonstone() -> Image.Image:
    """Galet nacré bleu-blanc, reflets lilas et bleus, lueur autour."""
    c = I.Canvas()
    c.ellipse(16, 17.5, 10.5, 8.5, "#92b0d6")
    c.ellipse(15.2, 16.6, 9.2, 7.2, "#c4d6ec")
    c.ellipse(19.5, 20.5, 5.5, 3.6, "#d6caf0")          # nacre lilas, en bas à droite
    c.ellipse(14.0, 15.2, 6.6, 4.6, "#e4eefa")
    c.ellipse(11.8, 13.2, 3.2, 2.0, "#ffffff")          # reflet
    c.circle(20.6, 13.4, 1.1, "#ffffff")
    c.arc(16, 17.5, 9.6, 30, 150, 1.0, "#7aa0d4")      # ombre bleue du bas
    _sparkle(c, 5.5, 7, 3.0)
    _sparkle(c, 27, 8.5, 2.4, "#b4d4ff")
    _sparkle(c, 26.5, 27, 2.6)
    return c.reduce(outline="#2e3a60")


def icon_patronus_crystal() -> Image.Image:
    """Éclat de cristal argent-bleu, en biais, avec un petit cristal au pied."""
    c = I.Canvas()
    # grand prisme vertical (tourné ensuite)
    c.poly([(16, 2.5), (21.5, 9), (21.5, 25), (16, 29.5), (10.5, 25), (10.5, 9)], "#a4c2ec")
    c.poly([(16, 2.5), (10.5, 9), (10.5, 25), (13.6, 27.5), (13.6, 8)], "#7092ce")     # face gauche (ombre)
    c.poly([(16, 2.5), (13.6, 8), (13.6, 27.5), (16, 29.5), (18.4, 27.5), (18.4, 8)], "#d6e8ff")  # arête claire
    c.line([(16, 5), (16, 26)], 1.0, "#ffffff")
    c.img = c.img.rotate(-28, resample=Image.NEAREST, center=(16 * I.SS, 17 * I.SS))
    # petit cristal au pied, à gauche
    c.poly([(7.5, 17), (10.5, 21), (10.5, 28), (7.5, 30), (4.5, 28), (4.5, 21)], "#a4c2ec")
    c.poly([(7.5, 17), (4.5, 21), (4.5, 28), (7.5, 30)], "#7092ce")
    c.line([(7.6, 19.5), (7.6, 27.5)], 0.9, "#ffffff")
    _sparkle(c, 26.5, 26, 2.6)
    _sparkle(c, 6, 6, 2.4, "#b4d4ff")
    return c.reduce(outline="#232c52")


def icon_philosopher_shard() -> Image.Image:
    """Éclat rouge sang taillé en biais : arête claire, face d'ombre grenat, petit éclat détaché."""
    c = I.Canvas()
    ridge = [(8.0, 28.0), (23.5, 3.5)]
    c.poly([(6.5, 27.5), (9.5, 17.5), (15.0, 9.5), (23.5, 3.5), (25.0, 7.0), (21.5, 15.0), (17.5, 22.5),
            (11.5, 29.5)], "#9c1624")
    c.poly([(6.5, 27.5), (9.5, 17.5), (15.0, 9.5), (23.5, 3.5), ridge[0]], "#680c1a")      # face d'ombre
    c.poly([ridge[0], (23.5, 3.5), (25.0, 7.0), (21.5, 15.0), (17.5, 22.5), (11.5, 29.5)], "#c42834")
    c.poly([(23.5, 3.5), (25.0, 7.0), (21.5, 15.0), (17.0, 15.5)], "#e2505a")          # haut éclairé
    c.line([(9.0, 26.0), (22.6, 5.0)], 0.9, "#ff968c")                                   # arête
    c.poly([(21.5, 22.0), (26.5, 21.0), (27.0, 26.5), (22.5, 28.0)], "#b8202e")           # éclat détaché
    c.poly([(21.5, 22.0), (26.5, 21.0), (24.5, 24.0)], "#e2505a")
    _sparkle(c, 27, 13, 2.2, "#ffb46e")
    return c.reduce(outline="#22060a")


def icon_philosopher_stone() -> Image.Image:
    """Pierre rouge taillée (brillant octogonal vu de face), lueur dorée."""
    c = I.Canvas()
    cx, cy = 16, 17
    R, r = 11.5, 6.0
    outer = [(cx + R * math.cos(math.radians(22.5 + 45 * i)), cy + R * math.sin(math.radians(22.5 + 45 * i)))
             for i in range(8)]
    inner = [(cx + r * math.cos(math.radians(45 * i)), cy + r * math.sin(math.radians(45 * i))) for i in range(8)]
    c.circle(cx, cy, R + 0.6, "#5a0a14")
    c.poly(outer, "#8c1220")
    shades = ["#b81e2c", "#6a0c1a", "#d4363e", "#8c1220", "#a01626", "#5a0a14", "#e2505a", "#7a1020"]
    for i in range(8):
        a, b = outer[i], outer[(i + 1) % 8]
        m = inner[(i + 1) % 8]
        c.poly([a, b, m], shades[i])
        c.poly([a, m, inner[i]], shades[(i + 3) % 8])
    c.poly(inner, "#c42834")                         # table
    c.poly([inner[4], inner[5], inner[6], (cx, cy)], "#e2505a")
    c.ellipse(12.6, 12.4, 2.6, 1.6, "#ffd0c8")       # reflet
    c.circle(19.5, 21.5, 0.9, "#ff968c")
    _sparkle(c, 4.5, 5, 2.8, "#fff0a0")
    _sparkle(c, 28, 28, 2.4, "#ffb46e")
    return c.reduce(outline="#22060a")


def icon_happy_memory() -> Image.Image:
    """Petite fiole bouchée pleine d'une lumière argentée qui tourbillonne."""
    c = I.Canvas()
    c.rect(13, 3, 19, 7.5, I.WOOD3)                  # bouchon
    c.rect(13, 3, 15, 7.5, I.WOOD4)
    c.rect(12, 7, 20, 9, "#c3c5c8")                  # col
    c.rect(13.5, 9, 18.5, 12.5, "#9fb8dc")
    c.circle(16, 20.5, 9.0, "#9fb8dc")              # verre
    c.circle(16, 20.5, 7.6, "#7f9cd0")              # lumière, fond
    # tourbillon : arcs argentés qui s'enroulent
    c.arc(16, 20.5, 5.8, 200, 470, 1.4, "#e4eefa")
    c.arc(16, 20.5, 3.2, 20, 290, 1.3, "#ffffff")
    c.circle(16, 20.5, 1.2, "#ffffff")
    c.arc(16, 20.5, 7.2, 300, 360, 1.0, "#c4d6ec")
    c.ellipse(11.5, 16, 1.4, 2.4, "#ffffff")        # reflet du verre
    _sparkle(c, 26.5, 8, 2.6)
    _sparkle(c, 5.5, 12, 2.0, "#b4d4ff")
    return c.reduce(outline="#1a2048")


ITEMS = {
    "ore/floo_fragment": icon_floo_fragment,
    "ore/floo_powder": icon_floo_powder,
    "ore/patronus_crystal": icon_patronus_crystal,
    "ore/philosopher_shard": icon_philosopher_shard,
    "ore/philosopher_stone": icon_philosopher_stone,
    "ore/happy_memory": icon_happy_memory,
}


def build_items(pack: Path, previews: Path | None) -> list[str]:
    ids, sheet = [], []
    for rel, fn in ITEMS.items():
        img = fn()
        tex = pack / "assets" / NS / "textures" / "item" / f"{rel}.png"
        tex.parent.mkdir(parents=True, exist_ok=True)
        img.save(tex)
        write_json(pack / "assets" / NS / "models" / "item" / f"{rel}.json",
                   {"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/{rel}"}})
        write_json(pack / "assets" / NS / "items" / f"{rel}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:item/{rel}"}})
        ids.append(f"{NS}:{rel}")
        sheet.append((rel.split("/")[-1], img))
    if previews is not None:
        I.contact_sheet(sheet, cols=5).save(previews / "objets.png")
    return ids


# ============================================================================================
#  3. Patronus 3D
# ============================================================================================

# Matériaux spectraux : motif « glow » (light_emission 15 dans le .bbmodel, rendu sans ombrage dans
# les aperçus), mais peints par paint_spectral (pas par le motif glow de paint.py).
SPECTRAL = {
    "pt_body": "#b6d2f4", "pt_light": "#dceaff", "pt_deep": "#86a8de", "pt_rim": "#f6fbff", "pt_eye": "#4a6cb8",
}
sm.PALETTE.update({k: (v, "glow") for k, v in SPECTRAL.items()})
WHITE = (255, 255, 255)
SPIRIT_BLUE = (112, 150, 222)


def paint_spectral(px, ox, oy, w, h, mat, face, seed):
    """
    Face « Patronus » : haut clair, bas qui bleuit, voiles en diagonale, étincelles, liseré blanc
    (2 px sur les grandes faces) : les volumes se lisent sans ombrage, l'ensemble paraît lumineux.
    """
    base = paint.hexrgb(SPECTRAL[mat])
    eye = mat == "pt_eye"
    vertical = face not in ("up", "down")
    rim = 0 if eye or w < 3 or h < 3 else (2 if min(w, h) >= 14 else 1)
    for y in range(h):
        for x in range(w):
            if vertical:
                t = y / max(1, h - 1)
                c = paint.shade(base, 18 - 30 * t)
                c = lerp(c, SPIRIT_BLUE, 0.42 * t)
            else:
                c = paint.shade(base, 22 if face == "up" else -26)
                if face == "down":
                    c = lerp(c, SPIRIT_BLUE, 0.3)
            if not eye:
                wisp = math.sin((x * 0.9 + y * 0.55 + seed * 1.7) * 0.7) + 0.6 * math.sin((x - y) * 0.45 + seed)
                if wisp > 1.25:
                    c = lerp(c, WHITE, 0.22)
                elif wisp < -1.35:
                    c = lerp(c, SPIRIT_BLUE, 0.18)
                n = paint._h(seed, x, y)
                if n > 990:
                    c = WHITE
                elif n > 975:
                    c = lerp(c, WHITE, 0.45)
                if rim and (x < rim or y < rim or x >= w - rim or y >= h - rim):
                    c = lerp(c, WHITE, 0.62 if (x < rim or y < rim) else 0.4)
            px[ox + x, oy + y] = c + (255,)


class spectral_paint:
    """Branche paint_spectral dans paint.layout le temps d'un `with` (les autres matériaux ne changent pas)."""

    def __enter__(self):
        self.orig = paint.paint_face

        def wrapped(px, ox, oy, w, h, mat, face, seed):
            if mat in SPECTRAL:
                return paint_spectral(px, ox, oy, w, h, mat, face, seed)
            return self.orig(px, ox, oy, w, h, mat, face, seed)
        paint.paint_face = wrapped

    def __exit__(self, *exc):
        paint.paint_face = self.orig


box = sm.box


def mirror(c: dict) -> dict:
    """Symétrique par rapport au plan x = 8 (rotation autour de y ou z : angle opposé)."""
    f, t = c["from"], c["to"]
    rot = None
    if c["rot"]:
        axis, ang, org = c["rot"]
        rot = (axis, ang if axis == "x" else -ang, [16 - org[0], org[1], org[2]])
    name = c["name"]
    name = name[:-2] + "_d" if name.endswith("_g") else name + "_d"
    return box((16 - t[0], f[1], f[2]), (16 - f[0], t[1], t[2]), c["mat"], rot=rot, name=name)


def pair(f, t, mat, rot=None, name="x"):
    """Un cube à gauche (x < 8) et son symétrique à droite."""
    c = box(f, t, mat, rot=rot, name=f"{name}_g")
    return [c, mirror(c)]


def finish(cubes: list[dict], height: float | None = None, length: float | None = None) -> list[dict]:
    """
    Met l'animal à l'échelle (hauteur ou longueur visée, en pixels), le centre en x et z sur 8 et pose
    ses pattes en y = 8 : à l'échelle 1 dans une ItemDisplay (NONE/FIXED), les pattes tombent sur l'entité.
    """
    pts = mk.all_corners(cubes)
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    s = height / (hi[1] - lo[1]) if height else length / (hi[2] - lo[2])
    cx, cz = (lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2

    def tr(p):
        return [round((p[0] - cx) * s + 8, 4), round((p[1] - lo[1]) * s + 8, 4), round((p[2] - cz) * s + 8, 4)]
    out = []
    for c in cubes:
        rot = None
        if c["rot"]:
            axis, ang, org = c["rot"]
            rot = (axis, ang, tr(org))
        out.append(box(tr(c["from"]), tr(c["to"]), c["mat"], rot=rot, name=c["name"]))
    for p in mk.all_corners(out):
        assert all(-16 <= v <= 32 for v in p), f"Patronus hors des bornes Java : {p}"
    return out


def leg(x0, z0, top, w=1.3, mat="pt_body", hoof="pt_deep", name="patte"):
    return [box((x0, 1, z0), (x0 + w, top, z0 + w), mat, name=name),
            box((x0 - 0.1, 0, z0 - 0.2), (x0 + w + 0.1, 1, z0 + w + 0.1), hoof, name=name + "_sabot")]


def stag_cubes() -> list[dict]:
    """Cerf : haut sur pattes, encolure dressée, grands bois à andouillers (liseré blanc)."""
    c = []
    for x0 in (5.6, 9.1):
        c += leg(x0, 3.0, 9.0, 1.3, name=f"patte_av_{x0}")
        c += leg(x0, 11.6, 9.0, 1.3, name=f"patte_ar_{x0}")
    c += pair((5.0, 6.0, 10.8), (6.9, 10.5, 13.6), "pt_body", name="cuisse")
    c += [
        box((5.0, 8.0, 2.5), (11.0, 13.5, 13.5), "pt_body", name="corps"),
        box((5.3, 7.4, 1.4), (10.7, 14.0, 4.6), "pt_light", name="poitrail"),
        box((5.2, 8.6, 11.4), (10.8, 13.9, 14.2), "pt_body", name="croupe"),
        box((6.0, 13.5, 3.0), (10.0, 14.1, 13.0), "pt_light", name="echine"),
        box((7.2, 11.8, 14.0), (8.8, 13.8, 15.2), "pt_rim", name="queue"),
        box((6.5, 12.0, 1.0), (9.5, 19.4, 4.0), "pt_light", rot=("x", -22.5, [8, 12.5, 2.5]), name="encolure"),
        box((6.4, 17.6, -1.8), (9.6, 20.6, 1.8), "pt_light", name="tete"),
        box((6.9, 17.6, -4.6), (9.1, 19.8, -1.8), "pt_light", name="museau"),
        box((7.3, 18.8, -5.0), (8.7, 19.8, -4.6), "pt_deep", name="truffe"),
    ]
    c += pair((6.15, 19.1, -1.3), (6.4, 19.8, -0.5), "pt_eye", name="oeil")
    c += pair((4.3, 19.6, 0.4), (6.4, 20.4, 1.4), "pt_body", rot=("z", -22.5, [6.4, 20.0, 0.9]), name="oreille")
    # bois : merrain en deux tronçons penchés vers l'extérieur, andouillers
    c += pair((6.6, 20.4, 0.2), (7.4, 24.8, 1.0), "pt_rim", rot=("z", 22.5, [7.0, 20.4, 0.6]), name="merrain_1")
    c += pair((5.0, 24.0, 0.2), (5.8, 28.6, 1.0), "pt_rim", rot=("z", 22.5, [5.4, 24.0, 0.6]), name="merrain_2")
    c += pair((5.8, 21.8, -2.2), (6.6, 22.6, 0.4), "pt_rim", name="andouiller_avant")
    c += pair((4.2, 25.8, -1.8), (5.0, 26.6, 0.4), "pt_rim", name="andouiller_milieu")
    c += pair((2.4, 25.2, 0.2), (4.8, 26.0, 1.0), "pt_rim", name="andouiller_cote")
    c += pair((3.3, 27.6, 0.2), (4.1, 29.8, 1.0), "pt_rim", rot=("z", -22.5, [3.7, 27.6, 0.6]), name="epois")
    return finish(c, height=22.4)


def wolf_cubes() -> list[dict]:
    """Loup : collerette épaisse, oreilles pointues, queue basse en panache."""
    c = []
    for x0 in (5.4, 9.0):
        c += leg(x0, 2.4, 6.6, 1.6, name=f"patte_av_{x0}")
        c += leg(x0, 11.6, 6.6, 1.6, name=f"patte_ar_{x0}")
    c += pair((5.0, 4.4, 10.8), (7.0, 9.4, 14.0), "pt_body", name="cuisse")
    c += [
        box((5.7, 5.8, 5.0), (10.3, 10.0, 11.4), "pt_body", name="taille"),
        box((5.3, 5.4, 10.6), (10.7, 10.4, 14.2), "pt_body", name="hanches"),
        box((4.8, 4.8, 0.4), (11.2, 11.8, 5.6), "pt_light", name="collerette"),
        box((6.2, 10.0, 5.6), (9.8, 10.6, 13.6), "pt_light", name="echine"),
        box((5.6, 8.4, -3.0), (10.4, 12.6, 1.2), "pt_light", name="tete"),
        box((6.6, 8.6, -6.2), (9.4, 10.6, -3.0), "pt_light", name="museau"),
        box((6.8, 8.2, -5.6), (9.2, 8.8, -3.0), "pt_body", name="machoire"),
        box((7.2, 9.8, -6.6), (8.8, 10.8, -6.2), "pt_deep", name="truffe"),
        box((7.2, 8.4, 13.2), (8.8, 10.2, 17.6), "pt_body", rot=("x", 22.5, [8, 9.4, 13.4]), name="queue"),
        box((7.4, 8.6, 17.4), (8.6, 9.9, 19.0), "pt_rim", rot=("x", 22.5, [8, 9.4, 13.4]), name="queue_bout"),
    ]
    c += pair((6.2, 11.0, -3.15), (7.1, 11.7, -3.0), "pt_eye", name="oeil")
    c += pair((5.8, 12.6, -1.0), (7.2, 14.8, 0.2), "pt_body", name="oreille")
    c += pair((6.1, 14.8, -0.7), (6.9, 15.5, -0.1), "pt_rim", name="oreille_pointe")
    return finish(c, length=17.0)


def cat_cubes() -> list[dict]:
    """Chat : silhouette fine, oreilles en triangle, moustaches, queue dressée qui s'enroule."""
    c = []
    for x0 in (6.0, 9.0):
        c += leg(x0, 3.5, 5.0, 1.0, name=f"patte_av_{x0}")
        c += leg(x0, 10.5, 5.0, 1.0, name=f"patte_ar_{x0}")
    c += [
        box((5.8, 4.5, 3.0), (10.2, 8.3, 12.0), "pt_body", name="corps"),
        box((6.4, 8.3, 3.5), (9.6, 8.7, 11.5), "pt_light", name="echine"),
        box((6.0, 4.2, 2.4), (10.0, 8.0, 4.0), "pt_light", name="poitrail"),
        box((5.6, 7.0, -0.8), (10.4, 10.8, 3.0), "pt_light", name="tete"),
        box((6.9, 7.2, -1.8), (9.1, 8.8, -0.8), "pt_light", name="museau"),
        box((7.6, 8.2, -2.0), (8.4, 8.8, -1.8), "pt_deep", name="truffe"),
        box((7.4, 7.0, 11.6), (8.6, 8.2, 14.6), "pt_body", rot=("x", -22.5, [8, 7.6, 11.8]), name="queue_1"),
        box((7.4, 8.4, 13.6), (8.6, 13.0, 14.8), "pt_body", name="queue_2"),
        box((7.4, 13.0, 13.6), (8.6, 14.2, 14.8), "pt_rim", name="queue_3"),
        box((7.4, 13.4, 12.4), (8.6, 14.6, 13.6), "pt_rim", name="queue_bout"),
    ]
    c += pair((6.5, 9.0, -0.95), (7.3, 9.7, -0.8), "pt_eye", name="oeil")
    c += pair((6.0, 10.0, 0.4), (7.6, 11.6, 1.4), "pt_body", rot=("z", 45, [6.8, 10.8, 0.9]), name="oreille")
    c += pair((4.4, 8.0, -1.5), (6.9, 8.2, -1.3), "pt_rim", name="moustache")
    return finish(c, length=14.0)


def hare_cubes() -> list[dict]:
    """Lièvre : assis, gros arrière-train, longues oreilles couchées vers l'arrière, queue en pompon."""
    c = [
        box((5.4, 0.0, 8.0), (10.6, 5.2, 13.0), "pt_body", name="arriere_train"),
        box((5.8, 1.5, 4.4), (10.2, 7.0, 11.4), "pt_body", name="corps"),
        box((6.2, 3.0, 3.2), (9.8, 8.4, 6.0), "pt_light", name="poitrail"),
        box((6.0, 7.4, 1.6), (10.0, 11.0, 5.4), "pt_light", name="tete"),
        box((6.9, 7.7, 0.6), (9.1, 9.6, 1.6), "pt_light", name="museau"),
        box((7.5, 9.0, 0.4), (8.5, 9.6, 0.6), "pt_deep", name="truffe"),
        box((7.0, 3.4, 12.8), (9.0, 5.6, 14.2), "pt_rim", name="queue"),
    ]
    c += pair((5.1, 0.0, 6.2), (6.8, 1.0, 11.0), "pt_deep", name="patte_arriere")
    c += pair((6.4, 0.0, 3.6), (7.4, 4.0, 4.6), "pt_body", name="patte_avant")
    c += pair((6.2, 0.0, 3.2), (7.6, 0.6, 4.6), "pt_deep", name="patte_avant_bout")
    c += pair((5.85, 9.2, 2.2), (6.0, 10.1, 3.1), "pt_eye", name="oeil")
    c += pair((6.4, 10.6, 3.6), (7.6, 17.6, 4.4), "pt_body", rot=("x", 22.5, [7.0, 10.6, 4.0]), name="oreille")
    c += pair((6.6, 11.6, 3.45), (7.4, 17.2, 3.6), "pt_rim", rot=("x", 22.5, [7.0, 10.6, 4.0]), name="oreille_dedans")
    return finish(c, height=15.0)


def otter_cubes() -> list[dict]:
    """Loutre : corps long et bas, petite tête ronde, moustaches, queue épaisse qui s'affine."""
    c = []
    for x0, z0 in ((5.8, 2.4), (9.0, 2.4), (5.6, 10.0), (9.2, 10.0)):
        c += leg(x0, z0, 2.6, 1.2, name=f"patte_{x0}_{z0}")
    c += [
        box((5.6, 1.8, 1.5), (10.4, 6.0, 12.0), "pt_body", name="corps"),
        box((6.0, 1.5, 2.0), (10.0, 2.4, 11.0), "pt_light", name="ventre"),
        box((6.2, 6.0, 2.5), (9.8, 6.4, 11.0), "pt_light", name="echine"),
        box((5.8, 1.8, 10.0), (10.2, 5.4, 13.6), "pt_body", name="hanches"),
        box((6.0, 4.0, -2.6), (10.0, 7.6, 1.8), "pt_light", name="tete"),
        box((6.6, 4.2, -4.2), (9.4, 6.4, -2.6), "pt_light", name="museau"),
        box((7.3, 5.6, -4.5), (8.7, 6.5, -4.2), "pt_deep", name="truffe"),
        box((6.4, 2.4, 13.4), (9.6, 4.8, 17.2), "pt_body", name="queue_1"),
        box((6.9, 2.2, 17.0), (9.1, 4.2, 20.2), "pt_body", rot=("x", 22.5, [8, 3.6, 17.0]), name="queue_2"),
        box((7.3, 2.4, 20.0), (8.7, 3.8, 22.6), "pt_rim", rot=("x", 22.5, [8, 3.6, 17.0]), name="queue_bout"),
    ]
    c += pair((6.4, 6.3, -2.75), (7.2, 6.9, -2.6), "pt_eye", name="oeil")
    c += pair((5.5, 6.8, -0.6), (6.3, 7.6, 0.4), "pt_body", name="oreille")
    c += pair((4.4, 5.1, -3.9), (6.6, 5.25, -3.75), "pt_rim", name="moustache")
    return finish(c, length=19.0)


def swan_cubes() -> list[dict]:
    """Cygne : corps en barque, ailes un peu levées, cou en S, bec sombre."""
    c = [
        box((4.8, 1.6, 2.0), (11.2, 7.0, 13.0), "pt_body", name="corps"),
        box((5.4, 0.0, 3.0), (10.6, 1.8, 12.0), "pt_deep", name="dessous"),
        box((5.4, 2.4, 0.6), (10.6, 7.0, 2.6), "pt_light", name="poitrail"),
        box((6.0, 5.0, 12.4), (10.0, 8.4, 15.4), "pt_light", rot=("x", -22.5, [8, 6.0, 12.4]), name="queue"),
        box((7.1, 5.6, 1.0), (8.9, 11.2, 2.8), "pt_light", rot=("x", 22.5, [8, 5.6, 1.9]), name="cou_bas"),
        box((7.25, 10.4, 2.7), (8.75, 15.6, 4.2), "pt_light", rot=("x", -22.5, [8, 10.4, 3.5]), name="cou_haut"),
        box((6.8, 14.6, -0.6), (9.2, 16.8, 2.8), "pt_light", name="tete"),
        box((7.3, 14.9, -3.2), (8.7, 16.0, -0.6), "pt_deep", name="bec"),
        box((7.4, 15.8, -1.2), (8.6, 16.5, -0.4), "pt_eye", name="bec_bosse"),
    ]
    c += pair((6.65, 15.6, 0.0), (6.8, 16.2, 0.6), "pt_eye", name="oeil")
    c += pair((4.1, 3.2, 3.2), (5.3, 8.2, 12.6), "pt_light", name="aile")
    c += pair((4.0, 8.0, 3.6), (5.4, 8.8, 12.4), "pt_rim", name="aile_bord")
    c += pair((4.3, 6.0, 10.0), (5.5, 9.4, 16.0), "pt_light", rot=("x", -22.5, [4.9, 6.0, 10.0]), name="aile_plumes")
    c += pair((4.2, 9.2, 10.4), (5.6, 9.9, 16.2), "pt_rim", rot=("x", -22.5, [4.9, 6.0, 10.0]), name="aile_pointe")
    return finish(c, height=16.0)


PATRONUS = {
    "stag": ("cerf", stag_cubes),
    "otter": ("loutre", otter_cubes),
    "cat": ("chat", cat_cubes),
    "hare": ("lièvre", hare_cubes),
    "wolf": ("loup", wolf_cubes),
    "swan": ("cygne", swan_cubes),
}
PREVIEW_VIEWS = [("trois-quarts", (18, 145, 0)), ("profil", (0, 90, 0)), ("face", (8, 180, 0)), ("dessus", (60, 150, 0))]


def patronus_display(cubes) -> dict:
    d = mk.display_for({"kind": "puppet"}, cubes)       # fixed = identité (comme NONE)
    d["gui"] = mk.fit(cubes, PREVIEW_VIEWS[0][1], 15.5)  # icône : de trois-quarts, tête vers la gauche
    return d


def build_patronus(pack: Path, previews: Path | None, reset: bool = False) -> list[str]:
    ids, tiles = [], []
    for key, (label, fn) in PATRONUS.items():
        mid = f"patronus/{key}"
        bb = mk.bb_path(mid)
        if reset or not bb.exists():
            cubes = fn()
            spec = {"kind": "puppet", "cubes": cubes, "density": 4}
            with spectral_paint():
                mk.write_bbmodel(mid, spec, patronus_display(cubes))
        model = mk.load_bbmodel(bb)
        tex_path = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
        tex_path.parent.mkdir(parents=True, exist_ok=True)
        model["texture"].save(tex_path)
        jm = mk.java_model(model, f"{NS}:item/{mid}")
        for el in jm["elements"]:
            el["shade"] = False
        write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json", jm)
        write_json(pack / "assets" / NS / "items" / f"{mid}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})
        ids.append(f"{NS}:{mid}")
        if previews is not None:
            preview_patronus(label, model, previews / f"patronus_{key}.png")
            tiles.append((label, mk.render_model(model, PREVIEW_VIEWS[0][1], 300)))
    if previews is not None:
        font = ImageFont.truetype("arial.ttf", 16)
        sheet = Image.new("RGBA", (300 * 3, 330 * 2), (24, 28, 44, 255))
        d = ImageDraw.Draw(sheet)
        for i, (label, img) in enumerate(tiles):
            x, y = (i % 3) * 300, (i // 3) * 330
            sheet.alpha_composite(img, (x, y))
            d.text((x + 150, y + 312), label, fill=(220, 230, 250), font=font, anchor="mm")
        sheet.save(previews / "patronus.png")
    return ids


def preview_patronus(label: str, model: dict, out: Path) -> None:
    S = 300
    font = ImageFont.truetype("arial.ttf", 16)
    sheet = Image.new("RGBA", (S * len(PREVIEW_VIEWS), S + 30), (24, 28, 44, 255))
    d = ImageDraw.Draw(sheet)
    for i, (name, rot) in enumerate(PREVIEW_VIEWS):
        sheet.alpha_composite(mk.render_model(model, rot, S - 20), (i * S + 10, 10))
        d.text((i * S + S // 2, S + 12), f"{label} : {name}", fill=(220, 230, 250), font=font, anchor="mm")
    sheet.save(out)


# ============================================================================================
#  4. Barre de chargement (police skydefender:loading, titre d'une barre de boss)
# ============================================================================================

LOAD_W, LOAD_H, LOAD_ASCENT = 182, 12, 10
LOAD_FRAME, LOAD_FILL0, LOAD_BACK = 0xE900, 0xE900, 0xE930   # remplissage k : U+E900 + k, k = 1..40
LOAD_STEPS = 40
FILL_X0, FILL_X1, FILL_Y0, FILL_Y1 = 3, 179, 3, 9           # zone intérieure : x 3..178, y 3..8 (176 × 6)


def loading_frame() -> Image.Image:
    """Cadre façon menus du lobby : contour nuit, liseré doré (reflet en haut), creux bleu nuit étoilé."""
    W, H = LOAD_W, LOAD_H
    img = Image.new("RGBA", (W, H))
    px = img.load()
    night0, night1, night2, night3 = (rgb(h) for h in (I.NIGHT0, I.NIGHT1, I.NIGHT2, I.NIGHT3))
    g0, g1, g2, g3 = (rgb(h) for h in (I.GOLD0, I.GOLD1, I.GOLD2, I.GOLD3))

    def inside(x, y, inset):
        """Rectangle à coins coupés (2 px), rétréci de `inset`."""
        x0, y0, x1, y1 = inset, inset, W - 1 - inset, H - 1 - inset
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            return False
        cut = 2 if inset == 0 else 1
        dx = min(x - x0, x1 - x)
        dy = min(y - y0, y1 - y)
        return dx + dy >= cut
    for y in range(H):
        for x in range(W):
            if not inside(x, y, 0):
                continue
            if not inside(x, y, 1):
                c = night0                                         # contour
            elif not inside(x, y, 2):
                c = g3 if y <= 1 else g1 if y >= H - 2 else g2      # liseré doré
                if x in (1, W - 2):
                    c = g1
            elif not inside(x, y, 3) and (x < FILL_X0 or x >= FILL_X1 or y < FILL_Y0 or y >= FILL_Y1):
                c = g0 if y >= H - 3 else night0                    # ombre intérieure
            else:
                t = (y - FILL_Y0) / max(1, FILL_Y1 - FILL_Y0 - 1)
                c = lerp(night2, night1, t)
                n = paint._h(41, x, y)
                if n > 975:
                    c = night3
                elif n > 960:
                    c = lerp(c, night3, 0.5)
            px[x, y] = c + (255,)
    # repères dorés au quart, à la moitié et aux trois quarts du liseré du bas
    for k in (1, 2, 3):
        x = FILL_X0 + round((FILL_X1 - FILL_X0) * k / 4) - 1
        px[x, H - 2] = g3 + (255,)
        px[x, H - 3] = g2 + (255,)
    # petites gemmes aux deux bouts
    for x in (4, W - 5):
        px[x, 1] = rgb(I.ICE2) + (255,)
    return img


FILL_ROWS = [(240, 248, 255), (206, 228, 255), (176, 208, 250), (146, 184, 240), (118, 158, 226), (94, 132, 210)]


def loading_fill(k: int) -> Image.Image:
    """
    Remplissage k/40 : argent-bleu, dégradé vertical, voiles en diagonale, bord avant blanc.
    Pixel d'alpha 1 dans la dernière colonne : le jeu calcule la largeur d'un glyphe d'après sa dernière
    colonne non vide ; ainsi chaque glyphe avance de W + 1 comme le cadre (titre centré qui ne bouge pas).
    """
    img = Image.new("RGBA", (LOAD_W, LOAD_H))
    px = img.load()
    width = round((FILL_X1 - FILL_X0) * k / LOAD_STEPS)
    for x in range(FILL_X0, FILL_X0 + width):
        u = (x - FILL_X0) / (FILL_X1 - FILL_X0 - 1)
        for y in range(FILL_Y0, FILL_Y1):
            c = FILL_ROWS[y - FILL_Y0]
            c = lerp(c, (130, 170, 235), 0.18 * (1 - u))            # plus bleu au départ, plus argent ensuite
            if (x - 2 * y) % 11 in (0, 1):
                c = lerp(c, (255, 255, 255), 0.35)                   # voiles
            if paint._h(77, x, y) > 985:
                c = (255, 255, 255)
            lead = FILL_X0 + width - 1 - x
            if lead == 0:
                c = (255, 255, 255)
            elif lead == 1:
                c = lerp(c, (255, 255, 255), 0.55)
            px[x, y] = c + (255,)
    px[LOAD_W - 1, LOAD_H // 2] = (0, 0, 0, 1)
    return img


def build_loading(pack: Path, previews: Path | None) -> str:
    tex = pack / "assets" / NS / "textures" / "font" / "loading"
    tex.mkdir(parents=True, exist_ok=True)
    for f in tex.glob("*.png"):
        f.unlink()
    providers = [{"type": "space", "advances": {chr(LOAD_BACK): -(LOAD_W + 1)}}]
    frame = loading_frame()
    frame.save(tex / "frame.png")
    providers.append({"type": "bitmap", "file": f"{NS}:font/loading/frame.png", "height": LOAD_H,
                      "ascent": LOAD_ASCENT, "chars": [chr(LOAD_FRAME)]})
    fills = {}
    for k in range(1, LOAD_STEPS + 1):
        fills[k] = loading_fill(k)
        fills[k].save(tex / f"fill_{k:02d}.png")
        providers.append({"type": "bitmap", "file": f"{NS}:font/loading/fill_{k:02d}.png", "height": LOAD_H,
                          "ascent": LOAD_ASCENT, "chars": [chr(LOAD_FILL0 + k)]})
    write_json(pack / "assets" / NS / "font" / "loading.json", {"providers": providers})
    if previews is not None:
        # trois états sur un ciel, avec la ligne de texte de la barre de boss du dessus (approx.)
        sky = (118, 168, 222, 255)
        H = 3 * 30 + 10
        can = Image.new("RGBA", (LOAD_W + 20, H), sky)
        d = ImageDraw.Draw(can)
        for i, k in enumerate((0, 13, 40)):
            y0 = 5 + i * 30                     # y du titre de la barre de boss du dessus
            d.text((10 + LOAD_W // 2, y0 + 3), f"Génération des minerais {k * 100 // 40} %", fill=(255, 255, 255),
                   anchor="mm", font=ImageFont.truetype("arial.ttf", 9))
            ty = y0 + 19                        # titre de notre barre (19 px plus bas)
            top = ty + 7 - LOAD_ASCENT
            can.alpha_composite(frame, (10, top))
            if k:
                can.alpha_composite(fills[k], (10, top))
        can.resize((can.width * 4, can.height * 4), Image.NEAREST).save(previews / "chargement.png")
    return f"police {NS}:loading"


# ============================================================================================
#  5. Sons
# ============================================================================================

def s_moonstone(rng):
    """Pierre de lune absorbée : souffle qui rentre, tintement cristallin, deux notes claires."""
    inhale = whoosh(0.35, 5000, 2000, 700, 0.75, 0.8, rng) * 0.5
    ting = crystal(2350, 1.0) * 0.6
    notes = mix((0.45, bell(1318.5, 1.1, 0.5)), (0.35, bell(1975.5, 0.9, 0.4)), offsets=[0.0, 0.07])
    return master(reverb(mix(inhale, ting, notes, (0.25, shimmer(0.5, 4000, 9000, 26, rng, 3)),
                             offsets=[0, 0.28, 0.3, 0.32]), 1.3, 0.35), sat=1.2)


def s_patronus_summon(rng):
    """Spero Patronum : souffle lumineux qui jaillit, accord majeur argenté, étincelles."""
    dur = 2.0
    burst = whoosh(1.0, 300, 3600, 1800, 0.32, 1.0, rng) * 0.7
    f = curve(dur, [(0, 440), (dur, 466)], log=True)
    voice = formant_voice(f, [(750, 0.4, 1.0), (1200, 0.4, 0.5), (2800, 0.5, 0.25)]) \
        * curve(dur, [(0, 0), (0.35, 0.6), (dur, 0)])
    pad = sum(sine(x, dur) for x in (440.0, 554.37, 659.25, 880.0)) * curve(dur, [(0, 0), (0.25, 0.32), (dur, 0)])
    return master(reverb(mix(burst, (0.5, voice), pad, (0.6, bell(1760.0, 1.4, 0.6)),
                             (0.45, shimmer(1.6, 3200, 9500, 40, rng, 1.4)),
                             offsets=[0, 0.12, 0.15, 0.22, 0.25]), 2.0, 0.45), sat=1.2)


def s_patronus_fade(rng):
    """Le Patronus se dissipe : accord qui descend et s'efface dans l'air, dernières étincelles."""
    dur = 1.5
    pad = sum(sine(curve(dur, [(0, x), (dur, x * 0.75)], log=True), dur) for x in (880.0, 1108.7, 1318.5)) \
        * curve(dur, [(0, 0.3), (dur, 0)]) ** 1.4
    air = lowpass(noise(dur, rng), 2500) * curve(dur, [(0, 0), (0.2, 0.25), (dur, 0)])
    return master(reverb(mix(pad, air, (0.4, shimmer(1.1, 2500, 6000, 24, rng, 2.5))), 1.8, 0.5),
                  sat=1.1, peak_db=-3)


def s_philosopher_revive(rng):
    """Pierre philosophale : battement de cœur, accord chaud qui monte, cloche dorée."""
    beat = np.zeros(n_of(0.6))
    for t0 in (0.0, 0.24):
        i = n_of(t0)
        th = np.sin(2 * np.pi * 58 * np.arange(n_of(0.15)) / SR) * env_ad(0.15, 0.005, 25)
        beat[i:i + len(th)] += th
    dur = 2.2
    warm = sum(sine(x, dur) * (0.9 if x < 200 else 0.6) for x in (130.81, 196.0, 261.63, 329.63, 392.0)) \
        * curve(dur, [(0, 0), (1.0, 0.35), (dur, 0)])
    rise = whoosh(1.2, 200, 1800, 900, 0.8, 1.0, rng) * 0.35
    bells = mix(*[(0.4, bell(f, 1.8, 0.5)) for f in (523.25, 659.25, 783.99)], offsets=[0, 0.05, 0.1])
    return master(reverb(mix((0.8, beat), warm, rise, bells, offsets=[0, 0.3, 0.3, 1.3]), 1.9, 0.4), sat=1.4)


def s_generated(rng):
    """Fin de génération : carillon court, quatre notes qui montent."""
    notes = [(0.5, bell(f, 1.0, 0.6)) for f in (783.99, 987.77, 1174.66, 1567.98)]
    return master(reverb(mix(*notes, offsets=[0, 0.09, 0.18, 0.3]), 1.2, 0.3), sat=1.2, peak_db=-2)


SOUNDS = {
    "ores.moonstone": (s_moonstone, "Fragment de Cheminette absorbé", "Floo powder fragment absorbed"),
    "ores.patronus_summon": (s_patronus_summon, "Spero Patronum", "Spero Patronum"),
    "ores.patronus_fade": (s_patronus_fade, "Le Patronus se dissipe", "Patronus fades"),
    "ores.philosopher_revive": (s_philosopher_revive, "Ramené à la vie par la pierre philosophale",
                                "Revived by the Philosopher's Stone"),
    "ores.generated": (s_generated, "Minerais générés", "Ores generated"),
}


def write_ogg(path: Path, audio: np.ndarray) -> None:
    import soundfile as sf
    data = (audio * 0.8).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(path, "w", SR, 1, format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(data), 4096):
            f.write(data[i:i + 4096])


def _merge_json(path: Path, add: dict) -> None:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data.update(add)
    write_json(path, data)


def build_sounds(pack: Path, previews: Path | None) -> list[str]:
    events, fr, en = {}, {}, {}
    for sid, (fn, sub_fr, sub_en) in SOUNDS.items():
        group, name = sid.split(".", 1)
        seed = sum(ord(ch) * (i + 1) for i, ch in enumerate(sid)) * 101
        audio = fn(np.random.default_rng(seed))
        write_ogg(pack / "assets" / NS / "sounds" / group / f"{name}_1.ogg", audio)
        if previews is not None:
            write_ogg(previews / f"{sid}.ogg", audio)
        key = f"subtitles.{NS}.{sid}"
        events[sid] = {"sounds": [{"name": f"{NS}:{group}/{name}_1"}], "subtitle": key}
        fr[key], en[key] = sub_fr, sub_en
    _merge_json(pack / "assets" / NS / "sounds.json", events)
    _merge_json(pack / "assets" / NS / "lang" / "fr_fr.json", fr)
    _merge_json(pack / "assets" / NS / "lang" / "en_us.json", en)
    return [f"{NS}:{s}" for s in SOUNDS]


# ============================================================================================

def build(pack: Path, previews: Path | None = None, reset: bool = False) -> list[str]:
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
    return (build_blocks(pack, previews) + build_items(pack, previews) + build_patronus(pack, previews, reset)
            + [build_loading(pack, previews)] + build_sounds(pack, previews))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pack = ROOT / "resourcepack"
    print(", ".join(build(pack, pack / "apercus" / "minerais", "--reset" in sys.argv)))
