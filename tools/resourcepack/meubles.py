#!/usr/bin/env python3
"""
Meubles et objets 3D de décoration (panel « Objets 3D » du mode édition du lobby, plugin `Furniture/`).

Chaque meuble est un modèle en cubes peint par matériau (même chaîne que lobby_models.py) :
  blockbench/furniture__<id>.bbmodel       créé s'il n'existe pas, puis il fait foi (retouche Blockbench)
  assets/skydefender/models/item/furniture/<id>.json + textures/item/furniture/<id>.png
  assets/skydefender/items/furniture/<id>.json     -> item_model « skydefender:furniture/<id> »
  src/main/resources/furniture.json        catalogue lu par le plugin (nom, catégorie, zones de clic,
                                           sièges, cases solides, lumière, type de pose)
  resourcepack/apercus/furniture/          une planche par meuble + planche d'ensemble « catalogue.png »

Repère d'un meuble (unités de modèle, 16 = un bloc) :
  - la case d'origine est le cube 0..16 ; le sol est y = 0 ; le modèle peut déborder (-16..32) ;
  - la FACE AVANT regarde vers -z (le nord de Blockbench) ; un meuble mural a le dos collé en z = 16 ;
    un meuble suspendu est accroché en y = 16.
Dans furniture.json, tout est converti en blocs par rapport au point d'ancrage (centre de la case
d'origine, au sol) : x = (mx - 8) / 16, y = my / 16, z = (mz - 8) / 16, toujours dans les axes du modèle.

Utilisation : python meubles.py [--reset]   (--reset : réécrit les .bbmodel depuis ce fichier)
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import gen_models
import modelkit as mk
import models as sm

B = sm.box

sm.PALETTE.update({
    "oak": ("#8a5a34", "wood"), "oak_dark": ("#5e3a20", "wood"), "oak_light": ("#b07a46", "wood"),
    "ebony": ("#3a2418", "wood"),
    "stone": ("#8c8f96", "stone"), "stone_dark": ("#5c5f68", "stone"), "stone_light": ("#b4b6bc", "stone"),
    "polished_andesite": ("#848685", "block:polished_andesite"),
    "iron": ("#5a5d66", "metal"), "iron_dark": ("#33353c", "metal"), "copper": ("#b5683a", "metal"),
    "c_red": ("#a32a22", "cloth"), "c_red_dark": ("#6e1a12", "cloth"),
    "c_green": ("#2f7a4a", "cloth"), "c_green_dark": ("#1c4a2c", "cloth"),
    "c_blue": ("#2c5fa8", "cloth"), "c_blue_dark": ("#1a3866", "cloth"),
    "c_yellow": ("#e0b040", "cloth"), "c_black": ("#24222a", "cloth"),
    "c_purple": ("#5b2f86", "cloth"), "c_cream": ("#e8dcc0", "cloth"), "c_white": ("#f4f8ff", "cloth"),
    "parchment": ("#e9d9a8", "bone"), "wax": ("#f3e6c4", "bone"),
    "leaf": ("#2f6b34", "cloth"), "leaf_dark": ("#1d4a26", "cloth"), "leaf_light": ("#4f9a44", "cloth"),
    "black": ("#1c1a22", "flat"), "canvas": ("#3b2f3f", "flat"), "skin": ("#e2b48c", "flat"),
    "glass": ("#a8ecff", "crystal"), "mirror": ("#c9e6f2", "crystal"),
    "potion_red": ("#ff6b5a", "glow"), "potion_blue": ("#6d93dc", "glow"), "potion_violet": ("#b97cf0", "glow"),
    "sand": ("#ffd75a", "glow"),
    "c_yellow_dark": ("#a87a20", "cloth"), "pumpkin": ("#d8721c", "cloth"), "pumpkin_dark": ("#a8500f", "cloth"),
    "water": ("#4f9fe0", "crystal"), "smoke": ("#d8dce6", "cloth"), "hair_red": ("#b8502a", "cloth"),
    "sky": ("#7fb4e8", "flat"), "hill": ("#3f8a48", "flat"),
    # maison, boutiques, extérieur, donjons
    "hay": ("#d8b450", "cloth"), "hay_dark": ("#a8842c", "cloth"), "rope": ("#b8996a", "cloth"),
    "wicker": ("#c69a56", "wood"), "wicker_dark": ("#94682e", "wood"), "ham": ("#c0605a", "cloth"),
    "pink": ("#f08ab8", "cloth"), "turquoise": ("#3cc8c0", "cloth"), "lime": ("#9be04a", "cloth"),
    "web": ("#e8eaf0", "cloth"), "web_dark": ("#b4b8c6", "cloth"), "egg": ("#e6e4cc", "bone"),
    "terracotta": ("#b8643c", "stone"), "terracotta_dark": ("#8a4628", "stone"),
    "rust": ("#8a4b32", "metal"), "rust_dark": ("#5c2f20", "metal"), "moss": ("#5d7a3a", "cloth"),
    "emerald_glow": ("#4dff7a", "glow"), "dirt": ("#4a3524", "stone"),
    "owl": ("#8a6238", "cloth"), "owl_dark": ("#5e3f22", "cloth"),
})


# ============================================================================================
#  Briques
# ============================================================================================

def legs4(x0, x1, z0, z1, y0, y1, t, mat, name="pied"):
    """Quatre pieds de section t aux coins du rectangle (x0..x1, z0..z1)."""
    return [B((x, y0, z), (x + t, y1, z + t), mat, name=f"{name}_{i}")
            for i, (x, z) in enumerate([(x0, z0), (x1 - t, z0), (x0, z1 - t), (x1 - t, z1 - t)])]


def octo(cx, cz, r, y0, y1, mat, name):
    """Volume « rond » : un pavé carré et le même tourné de 45° (un peu moins haut : pas de faces confondues)."""
    return [B((cx - r, y0, cz - r), (cx + r, y1, cz + r), mat, name=name),
            B((cx - r, y0 + 0.06, cz - r), (cx + r, y1 - 0.06, cz + r), mat,
              rot=("y", 45, [cx, (y0 + y1) / 2, cz]), name=name + "_45")]


def candle(cx, cz, y0, h=4.0, r=0.6, name="bougie"):
    """Bougie de cire et sa flamme."""
    return [B((cx - r, y0, cz - r), (cx + r, y0 + h, cz + r), "wax", name=name),
            B((cx - 0.12, y0 + h, cz - 0.12), (cx + 0.12, y0 + h + 0.5, cz + 0.12), "black", name=name + "_meche"),
            B((cx - 0.45, y0 + h + 0.4, cz - 0.45), (cx + 0.45, y0 + h + 1.5, cz + 0.45), "fire", name=name + "_flamme"),
            B((cx - 0.25, y0 + h + 1.3, cz - 0.25), (cx + 0.25, y0 + h + 2.2, cz + 0.25), "fire_core", name=name + "_pointe")]


BOOK_MATS = ["c_red", "c_blue", "c_green", "c_purple", "leather", "c_red_dark", "c_blue_dark", "c_cream", "c_green_dark"]


def books_row(x0, x1, y, z0, z1, seed):
    """Rangée de livres debout, de largeurs, hauteurs et couleurs variées."""
    out, x, i = [], x0, 0
    while x < x1 - 0.9:
        n = sm_hash(seed, i)
        w = min(1.0 + (n % 3) * 0.5, x1 - x)
        h = 4.2 + (n // 7 % 4) * 0.5
        dz = (n // 31 % 3) * 0.4
        out.append(B((x, y, z0 + dz), (x + w - 0.1, y + h, z1), BOOK_MATS[(n // 3) % len(BOOK_MATS)], name=f"livre_{seed}_{i}"))
        x += w
        i += 1
    return out


def sm_hash(*v) -> int:
    x = 17
    for n in v:
        x = (x * 1000003 + int(n) * 2654435761 + 97) & 0xFFFFFFFF
        x ^= x >> 13
        x = (x * 1274126177) & 0xFFFFFFFF
    return x % 1000


def flame(cx, cz, y, s=1.0, name="feu"):
    return [B((cx - 1.6 * s, y, cz - 1.6 * s), (cx + 1.6 * s, y + 2.4 * s, cz + 1.6 * s), "ember", name=name + "_base"),
            B((cx - 1.2 * s, y + 1.6 * s, cz - 1.2 * s), (cx + 1.2 * s, y + 4.6 * s, cz + 1.2 * s), "fire", name=name),
            B((cx - 0.7 * s, y + 3.8 * s, cz - 0.7 * s), (cx + 0.7 * s, y + 6.4 * s, cz + 0.7 * s), "fire_core", name=name + "_coeur"),
            B((cx - 0.35 * s, y + 6.0 * s, cz - 0.35 * s), (cx + 0.35 * s, y + 7.6 * s, cz + 0.35 * s), "fire_white", name=name + "_pointe")]


FIRE_MATS = {"fire", "fire_core", "fire_white"}


def unlit(cubes):
    """Le même objet éteint : plus de flammes ni de fumée, les braises deviennent du charbon."""
    out = []
    for c in cubes:
        if c["mat"] in FIRE_MATS or c["name"].startswith("fumee"):
            continue
        out.append(dict(c, mat="black") if c["mat"] == "ember" else c)
    return out


def shift(cubes, dx=0.0, dy=0.0, dz=0.0):
    """Les mêmes cubes déplacés (pivots de rotation compris)."""
    d = (dx, dy, dz)
    out = []
    for c in cubes:
        n = dict(c, **{"from": [c["from"][i] + d[i] for i in range(3)], "to": [c["to"][i] + d[i] for i in range(3)]})
        if c.get("rot"):
            a, ang, o = c["rot"]
            n["rot"] = (a, ang, [o[i] + d[i] for i in range(3)])
        out.append(n)
    return out


# ============================================================================================
#  Sièges
# ============================================================================================

def chaise(back=19.0, mat="oak", cushion=None, finial=None):
    c = legs4(3, 13, 3, 13, 0, 7, 1.5, mat)
    c += [B((2.5, 7, 2.5), (13.5, 8.5, 13.5), mat, name="assise"),
          B((3, 8.5, 11.5), (4.5, back, 13), mat, name="montant_g"),
          B((11.5, 8.5, 11.5), (13, back, 13), mat, name="montant_d"),
          B((4.5, back - 3.2, 11.8), (11.5, back - 0.6, 12.7), mat, name="traverse_haute"),
          B((4.5, 11.5, 11.8), (11.5, 13, 12.7), mat, name="traverse_basse"),
          B((3.6, 2.5, 3.5), (4.4, 3.5, 12.5), mat, name="barreau_g"),
          B((11.6, 2.5, 3.5), (12.4, 3.5, 12.5), mat, name="barreau_d")]
    if cushion:
        c += [B((3.2, 8.5, 3.2), (12.8, 9.4, 11.4), cushion, name="coussin"),
              B((4.5, 13, 11.6), (11.5, back - 3.2, 12.2), cushion, name="dossier_tissu")]
    if finial:
        c += [B((2.8, back, 11.3), (4.7, back + 1.4, 13.2), finial, name="pommeau_g"),
              B((11.3, back, 11.3), (13.2, back + 1.4, 13.2), finial, name="pommeau_d")]
    return c


def tabouret():
    c = legs4(4, 12, 4, 12, 0, 8, 1.3, "oak_dark")
    c += octo(8, 8, 4.6, 8, 9.6, "oak", "assise")
    c += [B((5.3, 3, 4.4), (10.7, 3.8, 5.0), "oak_dark", name="barreau_av"),
          B((5.3, 3, 11.0), (10.7, 3.8, 11.6), "oak_dark", name="barreau_ar"),
          B((4.4, 4.2, 5.3), (5.0, 5.0, 10.7), "oak_dark", name="barreau_g"),
          B((11.0, 4.2, 5.3), (11.6, 5.0, 10.7), "oak_dark", name="barreau_d")]
    return c


def banc(x0, x1, mat="oak", stone=False):
    if stone:
        c = [B((x0 + 0.5, 6.5, 3), (x1 - 0.5, 9, 13), "stone_light", name="dalle"),
             B((x0 + 2, 0, 4), (x0 + 5.5, 6.5, 12), "stone", name="pied_g"),
             B((x1 - 5.5, 0, 4), (x1 - 2, 6.5, 12), "stone", name="pied_d"),
             B((x0 + 1.5, 0, 3.5), (x0 + 6, 1.2, 12.5), "stone_dark", name="socle_g"),
             B((x1 - 6, 0, 3.5), (x1 - 1.5, 1.2, 12.5), "stone_dark", name="socle_d")]
        return c
    c = [B((x0 + 0.5, 7, 3), (x1 - 0.5, 9, 13), mat, name="assise"),
         B((x0 + 2.5, 0, 4), (x0 + 4.5, 7, 12), "oak_dark", name="pied_g"),
         B((x1 - 4.5, 0, 4), (x1 - 2.5, 7, 12), "oak_dark", name="pied_d"),
         B((x0 + 4.5, 3, 7.3), (x1 - 4.5, 4.4, 8.7), "oak_dark", name="entretoise")]
    if x1 - x0 > 40:
        c.append(B((7, 0, 4), (9, 7, 12), "oak_dark", name="pied_m"))
    return c


def banc_dossier():
    c = banc(0, 32)
    c += [B((1, 9, 11.6), (2.6, 20, 13), "oak_dark", name="montant_g"), B((29.4, 9, 11.6), (31, 20, 13), "oak_dark", name="montant_d"),
          B((15.2, 9, 11.6), (16.8, 20, 13), "oak_dark", name="montant_m"),
          B((2.6, 17, 11.9), (29.4, 19.4, 12.7), "oak", name="traverse_haute"), B((2.6, 12, 11.9), (29.4, 14.4, 12.7), "oak", name="traverse_basse"),
          B((0.6, 20, 11.2), (31.4, 21.2, 13.4), "oak", name="lisse")]
    return c


def fauteuil(x0=1.0, x1=15.0, cloth="c_red", dark="c_red_dark"):
    c = legs4(x0 + 0.3, x1 - 0.3, 2.3, 14.7, 0, 2, 1.6, "ebony")
    c += [B((x0, 2, 2), (x1, 6.5, 15), dark, name="caisse"),
          B((x0 + 2.6, 6.5, 2.2), (x1 - 2.6, 8.8, 12), cloth, name="coussin"),
          B((x0, 6.5, 2), (x0 + 2.5, 13, 12.2), cloth, name="accoudoir_g"),
          B((x1 - 2.5, 6.5, 2), (x1, 13, 12.2), cloth, name="accoudoir_d"),
          B((x0 - 0.3, 13, 1.7), (x0 + 2.8, 14.2, 12.4), dark, name="manchette_g"),
          B((x1 - 2.8, 13, 1.7), (x1 + 0.3, 14.2, 12.4), dark, name="manchette_d"),
          B((x0, 6.5, 12.2), (x1, 21, 15), cloth, name="dossier"),
          B((x0 + 0.6, 21, 12.4), (x1 - 0.6, 22.2, 14.8), dark, name="dossier_haut")]
    n = max(2, round((x1 - x0) / 5))
    for i in range(n):                                        # boutons de capiton dorés
        x = x0 + 2.5 + (x1 - x0 - 5) * i / (n - 1)
        c.append(B((x - 0.4, 16, 11.9), (x + 0.4, 16.8, 12.2), "gold", name=f"bouton_{i}"))
    return c


def trone():
    c = [B((1, 0, 2), (15, 2, 15), "stone_dark", name="estrade"),
         B((2, 2, 3), (14, 8, 14.5), "stone", name="siege"),
         B((3.2, 8, 3.4), (12.8, 9.6, 11.5), "c_purple", name="coussin"),
         B((1.5, 8, 3), (3.5, 14, 12), "stone", name="accoudoir_g"),
         B((12.5, 8, 3), (14.5, 14, 12), "stone", name="accoudoir_d"),
         B((1.2, 14, 2.6), (3.8, 15.4, 5.4), "gold", name="pomme_g"),
         B((12.2, 14, 2.6), (14.8, 15.4, 5.4), "gold", name="pomme_d"),
         B((2, 8, 12), (14, 27, 14.5), "stone", name="dossier"),
         B((3.4, 10, 11.6), (12.6, 24, 12), "c_purple", name="dossier_tissu"),
         B((1.4, 27, 11.6), (14.6, 28.6, 14.9), "gold", name="corniche"),
         B((6.4, 28.6, 12.2), (9.6, 31.6, 14.2), "gold", name="fleuron"),
         B((7.2, 29.3, 11.9), (8.8, 30.9, 12.2), "crystal_violet", name="gemme"),
         B((1.6, 28.6, 12.4), (3.6, 30.4, 14.2), "gold_dark", name="pointe_g"),
         B((12.4, 28.6, 12.4), (14.4, 30.4, 14.2), "gold_dark", name="pointe_d")]
    return c


def pouf(cloth="c_purple"):
    c = octo(8, 8, 5, 0.6, 5.6, cloth, "coussin")
    c += [B((3.4, 0, 3.4), (12.6, 0.6, 12.6), "ebony", name="socle"),
          B((2.9, 2.6, 2.9), (13.1, 3.6, 13.1), "gold", name="galon"),
          B((7.2, 5.6, 7.2), (8.8, 6.2, 8.8), "gold", name="bouton")]
    return c


# ============================================================================================
#  Tables
# ============================================================================================

def table(x0, x1, mat="oak", runner=None):
    c = [B((x0, 14, 0), (x1, 16, 16), mat, name="plateau")]
    c += legs4(x0 + 1, x1 - 1, 1, 15, 0, 14, 2, "oak_dark")
    c += [B((x0 + 3, 11.5, 1.6), (x1 - 3, 13.6, 2.4), "oak_dark", name="ceinture_av"),
          B((x0 + 3, 11.5, 13.6), (x1 - 3, 13.6, 14.4), "oak_dark", name="ceinture_ar"),
          B((x0 + 1.6, 11.5, 3), (x0 + 2.4, 13.6, 13), "oak_dark", name="ceinture_g"),
          B((x1 - 2.4, 11.5, 3), (x1 - 1.6, 13.6, 13), "oak_dark", name="ceinture_d")]
    if x1 - x0 > 40:
        c += [B((7, 0, 1), (9, 14, 3), "oak_dark", name="pied_m_av"), B((7, 0, 13), (9, 14, 15), "oak_dark", name="pied_m_ar")]
    if runner:
        c += [B((x0 + 0.5, 16, 5), (x1 - 0.5, 16.25, 11), runner, name="chemin"),
              B((x0 + 2, 16.25, 5.6), (x1 - 2, 16.35, 6.2), "gold", name="galon_av"),
              B((x0 + 2, 16.25, 9.8), (x1 - 2, 16.35, 10.4), "gold", name="galon_ar")]
    return c


def couvert(x, z, i):
    return [B((x - 1.6, 16, z - 1.6), (x + 1.6, 16.3, z + 1.6), "silver", name=f"assiette_{i}"),
            B((x + 2.2, 16, z - 0.5), (x + 3.2, 17.8, z + 0.5), "gold", name=f"gobelet_{i}")]


def table_dressee():
    """Table de banquet garnie : couverts, rôti, pain, coupe de fruits et deux bougies."""
    c = table(-16, 32, runner="c_red")
    for i, x in enumerate((-10, 6, 22)):
        c += couvert(x, 2.6, i) + couvert(x, 13.4, i + 3)
    c += [B((3.5, 16.35, 5.8), (12.5, 16.9, 10.2), "silver_dark", name="plat"),
          B((5, 16.9, 6.4), (11, 19.2, 9.6), "leather", name="roti"), B((11, 17.4, 7.5), (12.6, 18.2, 8.5), "bone", name="os"),
          B((-12, 16.35, 6.4), (-7, 18, 9.6), "oak_light", name="pain"), B((-11, 18, 6.9), (-8, 18.5, 9.1), "oak", name="croute"),
          B((19.5, 16.35, 6), (24.5, 17.6, 10), "gold_dark", name="coupe_fruits"),
          B((20, 17.6, 6.5), (21.8, 19, 8.3), "potion_red", name="pomme_1"), B((22, 17.6, 7.6), (23.8, 19, 9.4), "leaf_light", name="pomme_2"),
          B((20.6, 17.6, 8.4), (22, 18.8, 9.8), "sand", name="poire"),
          B((-4, 16.35, 7), (-2, 16.9, 9), "gold_dark", name="coupelle_g"), B((15, 16.35, 7), (17, 16.9, 9), "gold_dark", name="coupelle_d")]
    c += candle(-3, 8, 16.9, 3.6, 0.5, "bougie_g") + candle(16, 8, 16.9, 3.6, 0.5, "bougie_d")
    return c


def table_potions():
    """Paillasse de potions : fioles, mortier, grimoire ouvert, parchemin, bougie."""
    c = table(0, 32, "oak_dark")
    c += fiole(4, 5, 16, "potion_red", name="fiole_1") + fiole(7.5, 4.5, 16, "potion_blue", 0.8, "fiole_2") + fiole(27, 11, 16, "soul_green", 1.1, "fiole_3")
    c += octo(14, 8, 2.2, 16, 18.4, "stone", "mortier")
    c += [B((13.6, 18, 7.6), (14.4, 21.5, 8.4), "stone_light", rot=("z", -22.5, [14, 18, 8]), name="pilon"),
          B((19, 16, 4), (25, 16.5, 12), "leather", name="grimoire"),
          B((19.3, 16.5, 4.3), (21.9, 16.8, 11.7), "parchment", name="page_g"), B((22.1, 16.5, 4.3), (24.7, 16.8, 11.7), "parchment", name="page_d"),
          B((3, 16, 10), (9, 16.2, 14), "parchment", name="parchemin"), B((28, 16, 3), (30, 16.5, 5), "gold_dark", name="coupelle")]
    c += candle(29, 4, 16.5, 3, 0.5)
    return c


def table_ronde():
    c = octo(8, 8, 8, 14, 16, "oak", "plateau")
    c += octo(8, 8, 1.6, 2, 14, "oak_dark", "fut")
    c += [B((2, 0, 6.8), (14, 2, 9.2), "oak_dark", name="patin_x"),
          B((6.8, 0.05, 2), (9.2, 1.95, 14), "oak_dark", name="patin_z"),
          B((6.2, 12.4, 6.2), (9.8, 14, 9.8), "oak_dark", name="console")]
    return c


def table_basse():
    c = [B((0.5, 6, 2), (15.5, 7.6, 14), "oak", name="plateau"),
         B((2.5, 2.4, 4), (13.5, 3.2, 12), "oak_dark", name="tablette")]
    c += legs4(1.2, 14.8, 2.7, 13.3, 0, 6, 1.6, "oak_dark")
    c += [B((4, 7.6, 5), (8.5, 8.5, 8), "c_blue", name="livre"),
          B((4.3, 7.75, 5.25), (8.5, 8.35, 7.75), "parchment", name="pages")]
    return c


def bureau():
    c = [B((0, 14, 1), (32, 16, 15), "oak", name="plateau"),
         B((1, 0, 2), (11, 14, 14), "oak_dark", name="caisson"),
         B((2, 9.6, 1.6), (10, 13, 2), "oak", name="tiroir_1"), B((2, 5.4, 1.6), (10, 8.8, 2), "oak", name="tiroir_2"),
         B((2, 1.2, 1.6), (10, 4.6, 2), "oak", name="tiroir_3"),
         B((5.4, 10.9, 1.2), (6.6, 11.7, 1.6), "gold", name="bouton_1"), B((5.4, 6.7, 1.2), (6.6, 7.5, 1.6), "gold", name="bouton_2"),
         B((5.4, 2.5, 1.2), (6.6, 3.3, 1.6), "gold", name="bouton_3"),
         B((28.5, 0, 2), (30.5, 14, 4), "oak_dark", name="pied_av"), B((28.5, 0, 12), (30.5, 14, 14), "oak_dark", name="pied_ar"),
         B((11, 9, 12.6), (28.5, 13.6, 13.4), "oak_dark", name="fond"),
         # dessus : parchemin, encrier et plume, pile de livres
         B((14, 16, 4.5), (21, 16.2, 10.5), "parchment", name="parchemin"),
         B((23, 16, 5), (25, 17.6, 7), "black", name="encrier"),
         B((23.7, 17.6, 5.7), (24.3, 22.5, 6.3), "c_white", rot=("z", -22.5, [24, 17.6, 6]), name="plume"),
         B((3, 16, 5), (8.5, 17.1, 12), "c_red", name="livre_1"),
         B((3.4, 17.1, 5.4), (8.3, 18.1, 11.6), "c_green", name="livre_2"),
         B((26.5, 16, 10), (28.5, 16.6, 12), "gold_dark", name="coupelle")]
    c += candle(27.5, 11, 16.6, 3.2, 0.5)
    return c


def lutrin():
    c = [B((3.5, 0, 3.5), (12.5, 1.5, 12.5), "oak_dark", name="socle")]
    c += octo(8, 8, 1.4, 1.5, 16, "oak", "fut")
    c += [B((2, 16.5, 3.5), (14, 17.8, 12.5), "oak_dark", rot=("x", -22.5, [8, 17, 8]), name="pupitre"),
          B((3, 17.8, 4.5), (7.9, 18.5, 11.5), "parchment", rot=("x", -22.5, [8, 17, 8]), name="page_g"),
          B((8.1, 17.8, 4.5), (13, 18.5, 11.5), "parchment", rot=("x", -22.5, [8, 17, 8]), name="page_d"),
          B((2.7, 17.6, 4.2), (13.3, 17.85, 11.8), "c_red_dark", rot=("x", -22.5, [8, 17, 8]), name="couverture"),
          B((2, 17.8, 3.2), (14, 18.9, 3.9), "oak_dark", rot=("x", -22.5, [8, 17, 8]), name="rebord")]
    return c


def chevet():
    c = [B((3, 1.5, 4), (13, 11, 14), "oak_dark", name="caisse"),
         B((2.5, 11, 3.5), (13.5, 12.2, 14.5), "oak", name="dessus"),
         B((4, 6.6, 3.6), (12, 10.2, 4), "oak", name="tiroir"), B((4, 2.4, 3.6), (12, 5.8, 4), "oak", name="porte"),
         B((7.4, 8, 3.2), (8.6, 8.8, 3.6), "gold", name="bouton_1"), B((10.4, 3.8, 3.2), (11.2, 4.6, 3.6), "gold", name="bouton_2")]
    c += legs4(3.2, 12.8, 4.2, 13.8, 0, 1.5, 1.4, "ebony")
    c += [B((9.2, 12.2, 8.5), (11.8, 12.7, 11.1), "gold_dark", name="coupelle")]
    c += candle(10.5, 9.8, 12.7, 3.0, 0.5)
    c += [B((4, 12.2, 6), (8, 13.2, 11), "c_blue_dark", name="livre")]
    return c


# ============================================================================================
#  Rangement
# ============================================================================================

def armoire():
    c = [B((0.5, 1.5, 5), (15.5, 29.5, 16), "oak_dark", name="caisse"),
         B((0, 29.5, 4.2), (16, 31.5, 16), "oak", name="corniche"),
         B((0, 0, 4.5), (16, 1.5, 16), "ebony", name="plinthe"),
         B((1.3, 3, 4.5), (7.7, 28, 5), "oak", name="porte_g"), B((8.3, 3, 4.5), (14.7, 28, 5), "oak", name="porte_d"),
         B((2.4, 17, 4.2), (6.6, 26.6, 4.5), "oak_light", name="panneau_g_haut"), B((9.4, 17, 4.2), (13.6, 26.6, 4.5), "oak_light", name="panneau_d_haut"),
         B((2.4, 4.4, 4.2), (6.6, 15, 4.5), "oak_light", name="panneau_g_bas"), B((9.4, 4.4, 4.2), (13.6, 15, 4.5), "oak_light", name="panneau_d_bas"),
         B((6.7, 14.6, 3.9), (7.4, 17.4, 4.5), "gold", name="poignee_g"), B((8.6, 14.6, 3.9), (9.3, 17.4, 4.5), "gold", name="poignee_d"),
         B((6.6, 31.5, 8), (9.4, 32, 12), "gold_dark", name="fronton")]
    return c


def armoire_ouverte():
    """Portes battantes ouvertes vers l'avant, robes pendues à la tringle, chapeau et bottes en bas."""
    c = [B((0.5, 1.5, 5), (15.5, 29.5, 16), "oak_dark", name="caisse"),
         B((0, 29.5, 4.2), (16, 31.5, 16), "oak", name="corniche"),
         B((0, 0, 4.5), (16, 1.5, 16), "ebony", name="plinthe"),
         B((1.3, 3, 4.6), (14.7, 28, 5), "black", name="interieur"),
         B((0.8, 3, -1.4), (1.3, 28, 4.6), "oak", name="porte_g"), B((14.7, 3, -1.4), (15.2, 28, 4.6), "oak", name="porte_d"),
         B((1.3, 17, -0.4), (1.6, 26.6, 3.6), "oak_light", name="panneau_g_haut"), B((14.4, 17, -0.4), (14.7, 26.6, 3.6), "oak_light", name="panneau_d_haut"),
         B((1.3, 4.4, -0.4), (1.6, 15, 3.6), "oak_light", name="panneau_g_bas"), B((14.4, 4.4, -0.4), (14.7, 15, 3.6), "oak_light", name="panneau_d_bas"),
         B((0.2, 14.6, -1.1), (0.8, 17.4, -0.4), "gold", name="poignee_g"), B((15.2, 14.6, -1.1), (15.8, 17.4, -0.4), "gold", name="poignee_d"),
         B((6.6, 31.5, 8), (9.4, 32, 12), "gold_dark", name="fronton"),
         B((1.6, 24, 3.7), (14.4, 24.6, 4.3), "iron", name="tringle"),
         B((2.6, 9, 3.4), (5.6, 24, 4.6), "c_black", name="robe_1"), B((6.4, 11, 3.4), (9.4, 24, 4.6), "c_purple", name="robe_2"),
         B((10.2, 8, 3.4), (13.4, 24, 4.6), "c_red_dark", name="robe_3"),
         B((1.6, 7.2, 3.2), (14.4, 8, 4.6), "oak", name="tablette"),
         B((3, 3, 3), (7, 4, 4.6), "leather", name="bottes"), B((9.5, 3, 3.2), (12.5, 4.4, 4.6), "black", name="chapeau_bord"),
         B((10.2, 4.4, 3.5), (11.8, 6.6, 4.6), "black", name="chapeau")]
    return c


def bibliotheque(h=32.0):
    top = h - 1.5
    c = [B((0, 0, 6), (1.2, top, 16), "oak_dark", name="montant_g"), B((14.8, 0, 6), (16, top, 16), "oak_dark", name="montant_d"),
         B((1.2, 0, 15), (14.8, top, 16), "ebony", name="fond"),
         B((0, top, 5.5), (16, h, 16), "oak", name="dessus"),
         B((1.2, 0, 6.2), (14.8, 1.4, 15), "oak_dark", name="plinthe")]
    n = round((top - 1.4) / 7.3)
    step = (top - 1.4) / n
    for i in range(n):
        y = 1.4 + i * step
        if i:
            c.append(B((1.2, y - 0.9, 6.3), (14.8, y, 15), "oak", name=f"tablette_{i}"))
        c += books_row(1.5, 14.6 - (3 if i % 2 else 0), y, 8.2, 14.6, 11 + i + int(h))
        if i % 2:                                              # un livre couché en bout de rangée
            c.append(B((11.8, y, 8.4), (14.6, y + 1.1, 14.4), BOOK_MATS[(i * 3) % len(BOOK_MATS)], name=f"couche_{i}"))
            c.append(B((12.0, y + 1.1, 8.8), (14.5, y + 2.0, 14.2), BOOK_MATS[(i * 5 + 2) % len(BOOK_MATS)], name=f"couche2_{i}"))
    return c


def commode(opened=False):
    c = [B((0.5, 1.5, 4), (15.5, 13, 16), "oak_dark", name="caisse"),
         B((0, 13, 3.4), (16, 14.4, 16), "oak", name="dessus")]
    c += legs4(0.8, 15.2, 4.3, 15.7, 0, 1.5, 1.6, "ebony")
    for i, y in enumerate((2.3, 6.0, 9.7)):
        if opened and i == 2:                                   # tiroir du haut tiré, linge dedans
            c += [B((1.6, y + 0.2, 0.4), (14.4, y + 2.7, 4), "oak_dark", name="tiroir_caisse"),
                  B((1.4, y, 0), (14.6, y + 2.9, 0.4), "oak", name="tiroir_2"),
                  B((4, y + 1.1, -0.4), (5, y + 1.9, 0), "gold", name="bouton_g_2"), B((11, y + 1.1, -0.4), (12, y + 1.9, 0), "gold", name="bouton_d_2"),
                  B((2.2, y + 2.7, 0.8), (8, y + 3.1, 3.8), "c_white", name="linge_1"), B((8.4, y + 2.7, 0.8), (13.8, y + 3.0, 3.8), "c_blue", name="linge_2")]
            continue
        c += [B((1.4, y, 3.6), (14.6, y + 2.9, 4), "oak", name=f"tiroir_{i}"),
              B((4, y + 1.1, 3.2), (5, y + 1.9, 3.6), "gold", name=f"bouton_g_{i}"),
              B((11, y + 1.1, 3.2), (12, y + 1.9, 3.6), "gold", name=f"bouton_d_{i}")]
    return c


def malle(open_gold=False, trim="iron_dark", opened=False):
    """open_gold : coffre ouvert plein d'or ; opened : malle ouverte sur des affaires de sorcier ; sinon fermée."""
    c = [B((1, 0, 3.5), (15, 8, 12.5), "oak_dark", name="caisse"),
         B((0.7, 0, 3.2), (2.2, 8.2, 12.8), trim, name="ferrure_g"), B((13.8, 0, 3.2), (15.3, 8.2, 12.8), trim, name="ferrure_d"),
         B((7, 3.4, 2.9), (9, 6.4, 3.5), "gold", name="serrure")]
    if opened:
        c += [B((1, 8, 12.5), (15, 17, 14.6), "oak", name="couvercle_ouvert"),
              B((0.7, 8.2, 12.3), (2.2, 17.2, 14.9), trim, name="ferrure_couv_g"),
              B((13.8, 8.2, 12.3), (15.3, 17.2, 14.9), trim, name="ferrure_couv_d"),
              B((2.2, 7, 4.2), (13.8, 8.4, 11.8), "c_black", name="robes"),
              B((3, 8.4, 5), (8, 9.4, 9), "c_red", name="livre"), B((3.3, 8.55, 5.3), (8.2, 9.25, 8.7), "parchment", name="pages"),
              B((9, 8.4, 9), (12.6, 9, 11.4), "parchment", name="parchemins"),
              B((3, 8.4, 10), (8.4, 8.9, 10.5), "wood_light", name="baguette"),
              B((9.6, 8.4, 5.4), (11.6, 10.8, 7.4), "glass", name="fiole"), B((10, 8.45, 5.8), (11.2, 9.8, 7), "potion_violet", name="fiole_liquide")]
    elif not open_gold:
        c += [B((1, 8, 3.5), (15, 10.4, 12.5), "oak", name="couvercle"),
              B((2, 10.4, 4.5), (14, 11.4, 11.5), "oak", name="bombe"),
              B((0.7, 8.2, 3.2), (2.2, 10.7, 12.8), trim, name="ferrure_couv_g"),
              B((13.8, 8.2, 3.2), (15.3, 10.7, 12.8), trim, name="ferrure_couv_d"),
              B((0.4, 4, 6.5), (0.7, 5.2, 9.5), "leather", name="poignee_g"), B((15.3, 4, 6.5), (15.6, 5.2, 9.5), "leather", name="poignee_d")]
    else:
        c += [B((1, 8, 12.5), (15, 17, 14.6), "oak", name="couvercle_ouvert"),
              B((0.7, 8.2, 12.3), (2.2, 17.2, 14.9), "iron_dark", name="ferrure_couv_g"),
              B((13.8, 8.2, 12.3), (15.3, 17.2, 14.9), "iron_dark", name="ferrure_couv_d"),
              B((2.2, 7, 4.2), (13.8, 8.6, 11.8), "gold", name="or"),
              B((4, 8.6, 5.5), (9, 9.6, 10), "gold", name="or_tas"),
              B((9.5, 8.6, 6.5), (12.5, 9.3, 9.5), "gold_dark", name="or_tas_2"),
              B((5.2, 9.6, 6.6), (6.8, 11.2, 8.2), "crystal_violet", rot=("y", 45, [6, 10, 7.4]), name="gemme"),
              B((10, 9.3, 7), (11.4, 10.6, 8.4), "ice", name="gemme_2"),
              B((7.4, 9.6, 8.2), (8.6, 10.2, 9.4), "core_gold", name="eclat")]
    return c


def tonneau():
    c = octo(8, 8, 5.6, 0.5, 15.5, "oak", "douves")
    c += octo(8, 8, 5.0, 0, 16, "oak_dark", "fonds")
    for i, y in enumerate((2.2, 7.2, 12.2)):
        c += octo(8, 8, 5.9, y, y + 1.4, "iron_dark", f"cercle_{i}")
    c += [B((7.2, 16, 7.2), (8.8, 16.7, 8.8), "oak_light", name="bonde")]
    return c


def tonneau_couche():
    c = [B((2.6, 3.5, 1), (13.4, 14.3, 15), "oak", name="douves"),
         B((2.6, 3.56, 1.06), (13.4, 14.24, 14.94), "oak", rot=("z", 45, [8, 8.9, 8]), name="douves_45"),
         B((3.2, 4.1, 0.5), (12.8, 13.7, 15.5), "oak_dark", name="fonds"),
         B((3.2, 4.16, 0.56), (12.8, 13.64, 15.44), "oak_dark", rot=("z", 45, [8, 8.9, 8]), name="fonds_45")]
    for i, z in enumerate((2.6, 7.3, 12.0)):
        c += [B((2.3, 3.2, z), (13.7, 14.6, z + 1.4), "iron_dark", name=f"cercle_{i}"),
              B((2.3, 3.26, z + 0.05), (13.7, 14.54, z + 1.35), "iron_dark", rot=("z", 45, [8, 8.9, 8]), name=f"cercle_{i}_45")]
    c += [B((1, 0, 2), (15, 1.6, 4.4), "oak_dark", name="chantier_av"), B((1, 0, 11.6), (15, 1.6, 14), "oak_dark", name="chantier_ar"),
          B((1, 1.6, 2.2), (3.4, 4.6, 4.2), "oak_dark", name="cale_av_g"), B((12.6, 1.6, 2.2), (15, 4.6, 4.2), "oak_dark", name="cale_av_d"),
          B((1, 1.6, 11.8), (3.4, 4.6, 13.8), "oak_dark", name="cale_ar_g"), B((12.6, 1.6, 11.8), (15, 4.6, 13.8), "oak_dark", name="cale_ar_d"),
          B((7.3, 5.2, -0.6), (8.7, 6.6, 0.5), "copper", name="robinet"), B((7.6, 3.9, -0.5), (8.4, 5.2, 0.1), "copper", name="bec")]
    return c


def caisse():
    c = [B((1.6, 0.6, 1.6), (14.4, 14.4, 14.4), "oak_light", name="planches")]
    for i, (x, z) in enumerate([(1, 1), (13.4, 1), (1, 13.4), (13.4, 13.4)]):
        c.append(B((x, 0, z), (x + 1.6, 15, z + 1.6), "oak_dark", name=f"montant_{i}"))
    for i, y in enumerate((0, 13.4)):
        c += [B((2.6, y, 1), (13.4, y + 1.6, 2.2), "oak_dark", name=f"cadre_av_{i}"), B((2.6, y, 13.8), (13.4, y + 1.6, 15), "oak_dark", name=f"cadre_ar_{i}"),
              B((1, y + 0.04, 2.6), (2.2, y + 1.56, 13.4), "oak_dark", name=f"cadre_g_{i}"), B((13.8, y + 0.04, 2.6), (15, y + 1.56, 13.4), "oak_dark", name=f"cadre_d_{i}")]
    c += [B((7.2, 2.2, 1.2), (8.8, 12.8, 1.6), "oak_dark", rot=("z", 45, [8, 7.5, 1.4]), name="croix_av"),
          B((2.2, 14.4, 2.2), (13.8, 14.8, 13.8), "oak", name="couvercle")]
    return c


def fiole(cx, cz, y, liquid, s=1.0, name="fiole"):
    return [B((cx - 1.1 * s, y, cz - 1.1 * s), (cx + 1.1 * s, y + 2.2 * s, cz + 1.1 * s), liquid, name=name + "_liquide"),
            B((cx - 1.3 * s, y + 2.2 * s, cz - 1.3 * s), (cx + 1.3 * s, y + 2.9 * s, cz + 1.3 * s), "glass", name=name + "_verre"),
            B((cx - 0.5 * s, y + 2.9 * s, cz - 0.5 * s), (cx + 0.5 * s, y + 4.4 * s, cz + 0.5 * s), "glass", name=name + "_col"),
            B((cx - 0.6 * s, y + 4.4 * s, cz - 0.6 * s), (cx + 0.6 * s, y + 5.1 * s, cz + 0.6 * s), "oak_light", name=name + "_bouchon")]


def etagere_murale():
    c = [B((0, 7, 9), (16, 8.4, 16), "oak", name="planche"),
         B((1.5, 2.5, 14.6), (3, 7, 16), "oak_dark", name="equerre_g"), B((13, 2.5, 14.6), (14.5, 7, 16), "oak_dark", name="equerre_d"),
         B((1.6, 5.4, 10.5), (2.9, 7, 14.6), "oak_dark", name="console_g"), B((13.1, 5.4, 10.5), (14.4, 7, 14.6), "oak_dark", name="console_d")]
    c += fiole(2.6, 12, 8.4, "potion_red", name="fiole_1") + fiole(5.8, 12.6, 8.4, "soul_green", 0.85, "fiole_2")
    c += [B((8, 8.4, 10.5), (9.3, 13.4, 15), "c_blue", name="livre_1"), B((9.4, 8.4, 10.8), (10.6, 12.8, 15), "leather", name="livre_2"),
          B((10.7, 8.4, 10.4), (12.2, 13.8, 15), "c_purple", name="livre_3")]
    c += fiole(13.9, 12.2, 8.4, "potion_violet", 0.9, "fiole_3")
    return c


def vaisselier():
    c = [B((0.5, 1.5, 5), (15.5, 13, 16), "oak_dark", name="bas"), B((0, 13, 4.2), (16, 14.4, 16), "oak", name="plan"),
         B((0, 0, 4.6), (16, 1.5, 16), "ebony", name="plinthe"),
         B((1.4, 3, 4.6), (7.6, 12, 5), "oak", name="porte_g"), B((8.4, 3, 4.6), (14.6, 12, 5), "oak", name="porte_d"),
         B((6.6, 7, 4.2), (7.3, 8.6, 4.6), "gold", name="bouton_g"), B((8.7, 7, 4.2), (9.4, 8.6, 4.6), "gold", name="bouton_d"),
         B((0.5, 14.4, 14.8), (15.5, 30, 16), "oak_dark", name="fond"),
         B((0.5, 14.4, 9), (1.7, 30, 14.8), "oak_dark", name="joue_g"), B((14.3, 14.4, 9), (15.5, 30, 14.8), "oak_dark", name="joue_d"),
         B((1.7, 21.4, 9.4), (14.3, 22.4, 14.8), "oak", name="tablette"), B((0, 30, 8.2), (16, 31.6, 16), "oak", name="corniche"),
         B((3, 14.4, 10), (4.4, 16.6, 11.4), "gold", name="gobelet_1"), B((11.4, 22.4, 10), (12.8, 24.6, 11.4), "gold_dark", name="gobelet_2")]
    for i, x in enumerate((4, 8, 12)):
        c += [B((x - 1.6, 22.4, 13.6), (x + 1.6, 25.6, 14.2), "silver", name=f"assiette_haut_{i}"),
              B((x - 1.6, 14.4, 13.6), (x + 1.6, 17.6, 14.2), "c_cream", name=f"assiette_bas_{i}")]
    c += octo(9, 11, 1.4, 14.4, 18, "copper", "pichet")
    return c


def ratelier_armes():
    c = [B((1, 0, 11), (15, 1.5, 16), "oak_dark", name="base"),
         B((1, 1.5, 13.5), (2.6, 24, 15.5), "oak_dark", name="montant_g"), B((13.4, 1.5, 13.5), (15, 24, 15.5), "oak_dark", name="montant_d"),
         B((2.6, 8, 13.9), (13.4, 9.6, 15.1), "oak", name="lisse_basse"), B((2.6, 20, 13.9), (13.4, 21.6, 15.1), "oak", name="lisse_haute")]
    for i, x in enumerate((4.5, 8, 11.5)):
        c += [B((x - 0.5, 1.5, 12.6), (x + 0.5, 17, 13.2), "silver", name=f"lame_{i}"),
              B((x - 1.6, 17, 12.4), (x + 1.6, 17.9, 13.4), "gold", name=f"garde_{i}"),
              B((x - 0.45, 17.9, 12.6), (x + 0.45, 21.5, 13.2), "leather", name=f"fusee_{i}"),
              B((x - 0.7, 21.5, 12.5), (x + 0.7, 22.6, 13.3), "gold_dark", name=f"pommeau_{i}")]
    return c


def sacs():
    c = octo(5.5, 9.5, 3.6, 0, 8, "c_cream", "sac_1")
    c += [B((4.3, 8, 8.3), (6.7, 9.6, 10.7), "c_cream", name="col_1"), B((4, 7.6, 8), (7, 8.2, 11), "leather", name="lien_1")]
    c += octo(11, 6, 3.2, 0, 6.6, "parchment", "sac_2")
    c += [B((10, 6.6, 5), (12, 8, 7), "parchment", name="col_2"), B((9.7, 6.3, 4.7), (12.3, 6.9, 7.3), "leather", name="lien_2"),
          B((1, 0, 0.5), (7, 3.4, 4.5), "c_cream", name="sac_couche"), B((7, 0.6, 1.4), (8.6, 2.8, 3.6), "c_cream", name="col_3"),
          B((6.7, 0.4, 1.2), (7.3, 3, 3.8), "leather", name="lien_3")]
    return c


def etagere_potions():
    top = 30.5
    c = [B((0, 0, 6), (1.2, top, 16), "oak_dark", name="montant_g"), B((14.8, 0, 6), (16, top, 16), "oak_dark", name="montant_d"),
         B((1.2, 0, 15), (14.8, top, 16), "ebony", name="fond"), B((0, top, 5.5), (16, 32, 16), "oak", name="dessus"),
         B((1.2, 0, 6.2), (14.8, 1.4, 15), "oak_dark", name="plinthe")]
    liquids = ["potion_red", "soul_green", "potion_blue", "potion_violet", "sand"]
    for i in range(4):
        y = 1.4 + i * 7.3
        if i:
            c.append(B((1.2, y - 0.9, 6.3), (14.8, y, 15), "oak", name=f"tablette_{i}"))
        for j, x in enumerate((3.6, 8, 12.4)):
            c += fiole(x, 11.5 - (j % 2), y, liquids[(i * 2 + j) % 5], 0.8 + ((i + j) % 3) * 0.12, f"fiole_{i}_{j}")
    return c


def vitrine():
    c = [B((1, 0, 1), (15, 6, 15), "ebony", name="socle"), B((0.5, 6, 0.5), (15.5, 7, 15.5), "gold_dark", name="moulure"),
         B((2, 7, 2), (14, 25, 14), "glass", name="verre"),
         B((1, 25, 1), (15, 27, 15), "ebony", name="chapeau"), B((6.5, 27, 6.5), (9.5, 28.4, 9.5), "gold", name="fleuron"),
         B((4, 7.05, 4), (12, 8.4, 12), "c_purple", name="coussin")]
    for i, (x, z) in enumerate([(1.4, 1.4), (13.6, 1.4), (1.4, 13.6), (13.6, 13.6)]):
        c.append(B((x, 7, z), (x + 1, 25, z + 1), "gold", name=f"montant_{i}"))
    c += [B((6.4, 8.4, 6.4), (9.6, 9.4, 9.6), "gold_dark", name="pied_coupe"), B((7.3, 9.4, 7.3), (8.7, 13, 8.7), "gold", name="tige_coupe")]
    c += octo(8, 8, 2.6, 13, 18, "gold", "coupe")
    c += [B((7.2, 14.6, 5.2), (8.8, 16.2, 5.5), "crystal_violet", name="gemme")]
    return c


# ============================================================================================
#  Lits
# ============================================================================================

def lit(baldaquin=False, cloth="c_red", dark="c_red_dark"):
    """Lit d'une case de large, deux de long : la tête est au fond (+z), le pied vers l'avant (z = -15)."""
    z0, z1 = -15.0, 16.0
    c = [B((1, 3, z0 + 1), (15, 6, z1 - 1.5), "oak_dark", name="cadre"),
         B((1.6, 6, z0 + 1.5), (14.4, 8.6, z1 - 1.8), "c_cream", name="matelas"),
         B((1.3, 6.2, z0 + 1.2), (14.7, 9.0, 5), cloth, name="couverture"),
         B((1.2, 6.2, 5), (14.8, 9.2, 6.6), dark, name="rabat"),
         B((3, 8.6, 9.2), (13, 10.4, 13.6), "c_white", name="oreiller"),
         B((0.5, 0, z1 - 1.5), (15.5, 16, z1), "oak", name="tete"),
         B((0.5, 0, z0), (15.5, 9.5, z0 + 1.2), "oak", name="pied_de_lit"),
         B((2.5, 9.6, z1 - 1.9), (13.5, 14.6, z1 - 1.5), "oak_light", name="panneau_tete")]
    if baldaquin:
        for i, (x, z) in enumerate([(0, z0 - 0.3), (14.2, z0 - 0.3), (0, z1 - 1.5), (14.2, z1 - 1.5)]):
            c.append(B((x, 0, z), (x + 1.8, 29, z + 1.8), "ebony", name=f"colonne_{i}"))
            c.append(B((x - 0.2, 29, z - 0.2), (x + 2.0, 30, z + 2.0), "gold", name=f"chapiteau_{i}"))
        c += [B((-0.4, 30, z0 - 0.7), (16.4, 31.6, z1 + 0.7), dark, name="ciel"),
              B((-0.2, 26.5, z0 - 0.6), (16.2, 30, z0 - 0.2), cloth, name="lambrequin_av"),
              B((-0.3, 26.5, z0 - 0.2), (0.1, 30, z1 + 0.3), cloth, name="lambrequin_g"),
              B((15.9, 26.5, z0 - 0.2), (16.3, 30, z1 + 0.3), cloth, name="lambrequin_d"),
              B((-0.25, 9, 9), (0.15, 26.5, z1 - 1.6), cloth, name="rideau_g"),
              B((15.85, 9, 9), (16.25, 26.5, z1 - 1.6), cloth, name="rideau_d"),
              B((-0.3, 14, 8.6), (0.2, 15.2, 9.6), "gold", name="embrasse_g"), B((15.8, 14, 8.6), (16.3, 15.2, 9.6), "gold", name="embrasse_d")]
    else:
        c += legs4(0.6, 15.4, z0 + 0.1, z1 - 1.6, 0, 3, 1.6, "oak_dark", "patin")
    return c


# ============================================================================================
#  Lumières
# ============================================================================================

def bougeoir():
    c = octo(8, 8, 2.6, 0, 0.8, "gold_dark", "coupelle")
    c += [B((7.2, 0.8, 7.2), (8.8, 2.2, 8.8), "gold", name="douille"),
          B((10.4, 0.6, 7.5), (12.2, 1.4, 8.5), "gold", name="anse")]
    c += candle(8, 8, 2.2, 5.0, 0.7)
    return c


def chandelier():
    c = octo(8, 8, 3.6, 0, 1.4, "iron_dark", "pied")
    c += [B((7.1, 1.4, 7.1), (8.9, 3, 8.9), "iron", name="noeud_bas"),
          B((7.4, 3, 7.4), (8.6, 20, 8.6), "iron_dark", name="tige"),
          B((7, 11, 7), (9, 12.4, 9), "gold", name="bague"),
          B((2.5, 19.2, 7.5), (13.5, 20.2, 8.5), "iron", name="bras"),
          B((7.5, 19.25, 4), (8.5, 20.15, 12), "iron", name="bras_z"),
          B((1.8, 20.2, 6.8), (4.2, 21, 9.2), "gold_dark", name="coupelle_g"), B((11.8, 20.2, 6.8), (14.2, 21, 9.2), "gold_dark", name="coupelle_d"),
          B((6.8, 20.2, 6.8), (9.2, 22, 9.2), "gold_dark", name="coupelle_m")]
    c += candle(3, 8, 21, 4.0, 0.6, "bougie_g") + candle(13, 8, 21, 4.0, 0.6, "bougie_d") + candle(8, 8, 22, 5.0, 0.7, "bougie_m")
    return c


def lustre():
    """Suspendu sous la case : chaîne de y = 16 à 9, couronne de fer -3..19, huit bougies."""
    c = [B((7.5, 9, 7.5), (8.5, 16, 8.5), "iron_dark", name="chaine"),
         B((7, 15.2, 7), (9, 16, 9), "iron", name="rosace"),
         B((6.6, 7.4, 6.6), (9.4, 9, 9.4), "gold", name="moyeu"),
         B((-3, 5.4, 7.4), (19, 6.6, 8.6), "iron_dark", name="rayon_x"), B((7.4, 5.45, -3), (8.6, 6.55, 19), "iron_dark", name="rayon_z"),
         B((7.3, 6.6, 7.3), (8.7, 7.4, 8.7), "iron", name="tige"),
         B((-3.6, 4.6, -3.6), (19.6, 6, -2.2), "iron", name="couronne_n"), B((-3.6, 4.6, 18.2), (19.6, 6, 19.6), "iron", name="couronne_s"),
         B((-3.6, 4.65, -2.2), (-2.2, 5.95, 18.2), "iron", name="couronne_o"), B((18.2, 4.65, -2.2), (19.6, 5.95, 18.2), "iron", name="couronne_e")]
    pts = [(-2.9, -2.9), (8, -2.9), (18.9, -2.9), (-2.9, 8), (18.9, 8), (-2.9, 18.9), (8, 18.9), (18.9, 18.9)]
    for i, (x, z) in enumerate(pts):
        c.append(B((x - 1.1, 6, z - 1.1), (x + 1.1, 6.6, z + 1.1), "gold_dark", name=f"coupelle_{i}"))
        c += candle(x, z, 6.6, 3.4, 0.6, f"bougie_{i}")
    c += [B((7.2, 3.4, 7.2), (8.8, 5.4, 8.8), "gold", name="pendentif"), B((7.6, 2.2, 7.6), (8.4, 3.4, 8.4), "crystal_blue", name="cristal")]
    return c


def applique():
    c = [B((5.6, 3, 15.2), (10.4, 12, 16), "iron_dark", name="platine"),
         B((7.3, 5, 11), (8.7, 6.4, 15.2), "iron", name="bras"),
         B((6.4, 6.4, 9.6), (9.6, 7.4, 12.8), "iron", name="coupe"),
         B((7.2, 7.4, 10.4), (8.8, 12.4, 12), "oak_dark", name="torche"),
         B((6.9, 11.4, 10.1), (9.1, 12.8, 12.3), "iron_dark", name="collier")]
    c += flame(8, 11.2, 12.8, 0.8)
    return c


def lanterne():
    c = [B((4.6, 0, 4.6), (11.4, 1.4, 11.4), "iron_dark", name="socle"),
         B((5.6, 1.4, 5.6), (10.4, 10, 10.4), "glass", name="verre"),
         B((6.7, 2.4, 6.7), (9.3, 8, 9.3), "fire_core", name="lumiere"),
         B((4.6, 10, 4.6), (11.4, 11.2, 11.4), "iron_dark", name="chapeau"),
         B((5.8, 11.2, 5.8), (10.2, 12.4, 10.2), "iron", name="chapeau_2"),
         B((7.2, 12.4, 7.2), (8.8, 13.4, 8.8), "iron", name="bouton"),
         B((6.6, 13.4, 7.6), (9.4, 15.6, 8.4), "iron_dark", name="anneau"),
         B((7.4, 13.9, 7.5), (8.6, 14.9, 8.5), "black", name="anneau_jour")]
    for i, (x, z) in enumerate([(5.2, 5.2), (10, 5.2), (5.2, 10), (10, 10)]):
        c.append(B((x, 1.4, z), (x + 0.8, 10, z + 0.8), "iron_dark", name=f"montant_{i}"))
    return c


def brasero():
    c = [B((3.2, 0, 3.2), (4.6, 9, 4.6), "iron_dark", rot=("z", -22.5, [3.9, 0, 3.9]), name="pied_1"),
         B((11.4, 0, 3.2), (12.8, 9, 4.6), "iron_dark", rot=("z", 22.5, [12.1, 0, 3.9]), name="pied_2"),
         B((3.2, 0, 11.4), (4.6, 9, 12.8), "iron_dark", rot=("z", -22.5, [3.9, 0, 12.1]), name="pied_3"),
         B((11.4, 0, 11.4), (12.8, 9, 12.8), "iron_dark", rot=("z", 22.5, [12.1, 0, 12.1]), name="pied_4"),
         B((5, 4, 5), (11, 5, 11), "iron", name="entretoise")]
    c += octo(8, 8, 4.4, 8.4, 10, "iron_dark", "fond")
    c += octo(8, 8, 5.6, 10, 12.6, "iron", "vasque")
    c += [B((4, 12.6, 4), (12, 13.4, 12), "ember", name="braises"),
          B((3.0, 11.2, 3.0), (13.0, 12.0, 13.0), "gold_dark", name="lisere")]
    c += flame(6.4, 6.6, 13.2, 0.9, "feu_1") + flame(9.6, 9.2, 13.2, 1.15, "feu_2") + flame(9.8, 5.8, 13.2, 0.7, "feu_3")
    return c


def bougies_flottantes():
    c = []
    for i, (x, y, z, h) in enumerate([(3, 6, 4, 5), (12, 10, 5, 6), (7.5, 16, 8, 5), (3.5, 21, 12, 6), (12.5, 25, 12.5, 4.5),
                                      (8, 3, 13, 4), (13.5, 18, 2.5, 4)]):
        c += candle(x, z, y, h, 0.65, f"bougie_{i}")
    return c


def cheminee(stone="stone", dark="stone_dark", light="stone_light"):
    """Deux cases de large (x 0..32), dos au mur : jambages de pierre, manteau, bûches et feu."""
    c = [B((0, 0, 4), (6, 20, 16), stone, name="jambage_g"), B((26, 0, 4), (32, 20, 16), stone, name="jambage_d"),
         B((0, 0, 3.4), (6.6, 2, 16), dark, name="base_g"), B((25.4, 0, 3.4), (32, 2, 16), dark, name="base_d"),
         B((6, 0, 14), (26, 20, 16), "black", name="contrecoeur"),
         B((6, 0, 5), (26, 1, 14), dark, name="atre"),
         B((0, 20, 4), (32, 23, 16), stone, name="linteau"),
         B((0, 23, 2.6), (32, 25, 16), light, name="manteau"),
         B((2, 25, 6), (30, 32, 16), stone, name="hotte"),
         B((13.5, 20.4, 3.6), (18.5, 22.6, 4), "gold", name="ecusson"),
         # bûches et feu
         B((9, 1, 7.5), (23, 3.4, 9.9), "oak_dark", name="buche_1"), B((10, 1, 10.5), (22, 3.2, 12.7), "ebony", name="buche_2"),
         B((11, 3.3, 8.6), (21, 5.4, 10.8), "oak", name="buche_3"),
         B((8, 1, 6), (9, 4, 13), "iron_dark", name="chenet_g"), B((23, 1, 6), (24, 4, 13), "iron_dark", name="chenet_d"),
         # dessus du manteau
         B((4, 25, 5), (6.4, 25.5, 7.4), "gold_dark", name="coupelle_g"), B((25.6, 25, 5), (28, 25.5, 7.4), "gold_dark", name="coupelle_d")]
    c += flame(13, 9.6, 5.2, 1.3, "feu_1") + flame(18.5, 9.8, 5.2, 1.6, "feu_2") + flame(16, 11.5, 3.4, 1.0, "feu_3")
    c += candle(5.2, 6.2, 25.5, 3.2, 0.5, "bougie_g") + candle(26.8, 6.2, 25.5, 3.2, 0.5, "bougie_d")
    return c


def green_flame(cx, cz, y, s=1.0, name="feu"):
    """Flamme verte de la poudre de Cheminette."""
    return [B((cx - 1.6 * s, y, cz - 1.6 * s), (cx + 1.6 * s, y + 2.4 * s, cz + 1.6 * s), "bone_green_dark", name=name + "_base"),
            B((cx - 1.2 * s, y + 1.6 * s, cz - 1.2 * s), (cx + 1.2 * s, y + 4.6 * s, cz + 1.2 * s), "emerald_glow", name=name),
            B((cx - 0.7 * s, y + 3.8 * s, cz - 0.7 * s), (cx + 0.7 * s, y + 6.4 * s, cz + 0.7 * s), "bone_green", name=name + "_coeur"),
            B((cx - 0.35 * s, y + 6.0 * s, cz - 0.35 * s), (cx + 0.35 * s, y + 7.6 * s, cz + 0.35 * s), "soul_green", name=name + "_pointe")]


def cheminette():
    """
    Cheminée du réseau de poudre de Cheminette, à poser contre un mur : trois cases de large (x -16..32, la case
    d'origine est celle du milieu), deux de haut, dos en z = 16. Andésite polie comme celle de l'île (vraie texture du
    bloc, à la densité du jeu) : jambages à socle, âtre voûté et bûches aux flammes vertes, pare-feu de fer, manteau
    avec deux pots de fleurs et le pot de poudre de Cheminette, hotte qui rentre dans le mur.
    """
    pa = "polished_andesite"
    c = [  # socle et sole qui avance dans la pièce
        B((-15, 0, -2.5), (31, 1.4, 4), "stone_dark", name="sole"),
        B((-16, 0, 2), (-7, 3, 16), "stone_dark", name="socle_g"), B((23, 0, 2), (32, 3, 16), "stone_dark", name="socle_d"),
        # jambages, chapiteaux
        B((-15.5, 3, 3), (-7.5, 21, 16), pa, name="jambage_g"), B((23.5, 3, 3), (31.5, 21, 16), pa, name="jambage_d"),
        B((-16, 21, 2), (-7, 23, 16), "stone_light", name="chapiteau_g"), B((23, 21, 2), (32, 23, 16), "stone_light", name="chapiteau_d"),
        # linteau voûté au-dessus de l'âtre
        B((-7.5, 18, 3.5), (23.5, 23, 16), pa, name="linteau"),
        B((-7.5, 15, 3.5), (-4.5, 18, 16), pa, name="voute_g"), B((20.5, 15, 3.5), (23.5, 18, 16), pa, name="voute_d"),
        B((-4.5, 16.8, 3.5), (-2, 18, 16), pa, name="voute_g2"), B((18, 16.8, 3.5), (20.5, 18, 16), pa, name="voute_d2"),
        B((6, 18.6, 3.1), (10, 22.4, 3.5), "emerald_glow", name="clef"),
        # foyer : contrecœur noirci, parois, braises
        B((-7.5, 1.4, 14.5), (23.5, 18, 16), "black", name="contrecoeur"),
        B((-7.5, 1.4, 4), (-6.6, 15, 14.5), "stone_dark", name="paroi_g"), B((22.6, 1.4, 4), (23.5, 15, 14.5), "stone_dark", name="paroi_d"),
        B((-6.6, 1.4, 4), (22.6, 1.8, 14.5), "dirt", name="cendres"),
        B((-3, 1.8, 7), (19, 2.3, 13), "bone_green_dark", name="braises"),
        # chenets, bûches
        B((-4, 1.8, 5), (-3, 5.5, 13), "iron_dark", name="chenet_g"), B((19, 1.8, 5), (20, 5.5, 13), "iron_dark", name="chenet_d"),
        B((-3, 2.3, 7), (19, 4.6, 9.4), "oak_dark", name="buche_1"), B((-2, 2.3, 10), (18, 4.4, 12.4), "ebony", name="buche_2"),
        B((0, 4.5, 8.2), (16, 6.6, 10.6), "oak", name="buche_3"),
        # pare-feu de fer, bas, devant l'âtre
        B((-5.5, 1.4, 1.2), (21.5, 2.2, 2), "iron_dark", name="pare_feu_bas"), B((-5.5, 6.4, 1.2), (21.5, 7.2, 2), "iron_dark", name="pare_feu_haut"),
        # manteau, moulure, hotte
        B((-14, 23, 1), (30, 24.4, 16), pa, name="moulure"),
        B((-16, 24.4, -1.5), (32, 26.6, 16), "stone_light", name="manteau")  # -16..32 : au-delà, le jeu refuse le modèle,
        B((-11, 26.6, 7), (27, 32, 16), pa, name="hotte"),
        B((-11.5, 31, 6.5), (27.5, 32, 16), "stone_light", name="hotte_corniche"),
        B((5, 27.5, 6.6), (11, 30.5, 7), "gold_dark", name="ecusson"), B((6.5, 28.3, 6.2), (9.5, 29.7, 6.6), "emerald_glow", name="ecusson_pierre"),
    ]
    for i, x in enumerate((-4, 0, 4, 8, 12, 16, 20)):
        c.append(B((x - 0.4, 2.2, 1.3), (x + 0.4, 6.4, 1.9), "iron", name=f"pare_feu_{i}"))
    c += green_flame(3, 9.6, 4.6, 1.3, "feu_1") + green_flame(10, 9.8, 4.4, 1.6, "feu_2") + green_flame(15.5, 10.5, 4.0, 1.0, "feu_3")
    # sur le manteau : pots de fleurs et pot de poudre
    c += [B((-14, 26.6, 0.5), (-10, 29.6, 4.5), "terracotta", name="pot_g"), B((-13.6, 29.6, 0.9), (-10.4, 30.2, 4.1), "dirt", name="terre_g"),
          B((-12.4, 30.2, 2.1), (-11.6, 31.6, 2.9), "leaf", name="tige_g"), B((-13.4, 31.4, 1.1), (-10.6, 32, 3.9), "c_blue", name="fleur_g"),
          B((26, 26.6, 0.5), (30, 29.6, 4.5), "terracotta", name="pot_d"), B((26.4, 29.6, 0.9), (29.6, 30.2, 4.1), "dirt", name="terre_d"),
          B((27.6, 30.2, 2.1), (28.4, 31.6, 2.9), "leaf", name="tige_d"), B((26.6, 31.4, 1.1), (29.4, 32, 3.9), "c_red", name="fleur_d")]
    c += octo(8, 3.2, 2.2, 26.6, 30, "copper", "pot_poudre")
    c += [B((6.2, 30, 1.4), (9.8, 30.6, 5), "emerald_glow", name="poudre"),
          B((6.6, 30.6, 1.8), (9.4, 31.4, 4.6), "bone_green", name="poudre_tas")]
    return c


def cheminette_ile():
    """
    Garniture de la cheminée de descente de l'île, sur mesure pour sa niche d'andésite polie : trois cases de
    large (x -16..32, la case d'origine est celle du milieu), deux de haut, une de profondeur. Vraie texture du bloc, à la densité du jeu.
    """
    pa = "polished_andesite"
    return [B((-16, 0, 0), (-12, 32, 16), pa, name="jambage_g"), B((28, 0, 0), (32, 32, 16), pa, name="jambage_d"),
            B((-12, 29, 0), (28, 32, 16), pa, name="linteau"),
            B((-12, 0, 15), (28, 29, 16), "black", name="contrecoeur"),
            B((-1, 0, 6), (17, 2.6, 8.6), "oak_dark", name="buche_1"), B((0, 0, 9.4), (16, 2.4, 11.8), "ebony", name="buche_2"),
            B((1, 2.4, 7.4), (15, 4.6, 9.8), "oak", name="buche_3"),
            B((-4, 0, 4), (-3, 4, 13), "iron_dark", name="chenet_g"), B((19, 0, 4), (20, 4, 13), "iron_dark", name="chenet_d")]


def torchere():
    c = octo(8, 8, 4, 0, 1.4, "iron_dark", "pied")
    c += [B((7.2, 1.4, 7.2), (8.8, 20, 8.8), "iron_dark", name="hampe"), B((6.8, 9, 6.8), (9.2, 10.4, 9.2), "gold", name="bague"),
          B((6.4, 2.4, 6.4), (9.6, 3.6, 9.6), "iron", name="noeud")]
    c += octo(8, 8, 3.4, 20, 22.4, "iron", "coupe")
    c += [B((5.2, 22.4, 5.2), (10.8, 23.2, 10.8), "ember", name="braises")]
    c += flame(8, 8, 23, 1.05)
    return c


def citrouille():
    c = octo(8, 8, 5.5, 0.4, 9, "pumpkin", "chair")
    c += [B((7.4, 0, 2.2), (8.6, 9.3, 13.8), "pumpkin_dark", name="cote_z"), B((2.2, 0.02, 7.4), (13.8, 9.28, 8.6), "pumpkin_dark", name="cote_x"),
          B((7.2, 9, 7.2), (8.8, 11, 8.8), "leaf_dark", name="queue"), B((8.4, 10.4, 7.5), (10.4, 11.2, 8.5), "leaf", name="feuille"),
          # visage : fond noir, lueur par-dessus (retirée quand la citrouille est éteinte)
          B((4.6, 5.2, 2.36), (7.2, 7.5, 2.5), "black", name="oeil_g_fond"), B((8.8, 5.2, 2.36), (11.4, 7.5, 2.5), "black", name="oeil_d_fond"),
          B((4.4, 2.2, 2.36), (11.6, 4.1, 2.5), "black", name="bouche_fond"),
          B((4.9, 5.5, 2.24), (6.9, 7.2, 2.36), "fire", name="oeil_g"), B((9.1, 5.5, 2.24), (11.1, 7.2, 2.36), "fire", name="oeil_d"),
          B((4.8, 2.5, 2.24), (11.2, 3.8, 2.36), "fire", name="bouche"),
          B((7.5, 4.3, 2.24), (8.5, 5.1, 2.36), "fire_core", name="nez")]
    return c


def candelabre_mural():
    c = [B((6, 3, 15.2), (10, 11, 16), "gold_dark", name="platine"),
         B((7.4, 5, 10.5), (8.6, 6.2, 15.2), "gold", name="bras"), B((3.5, 5, 10.2), (12.5, 6.2, 11.4), "gold", name="traverse")]
    for i, x in enumerate((4, 8, 12)):
        h = 2 if x == 8 else 0
        c += [B((x - 0.5, 6.2, 10.3), (x + 0.5, 7 + h, 11.3), "gold", name=f"tige_{i}"),
              B((x - 1.1, 7 + h, 9.7), (x + 1.1, 7.7 + h, 11.9), "gold_dark", name=f"coupelle_{i}")]
        c += candle(x, 10.8, 7.7 + h, 3.6, 0.55, f"bougie_{i}")
    return c


# ============================================================================================
#  Magie
# ============================================================================================

def chaudron():
    c = legs4(3.2, 12.8, 3.2, 12.8, 0, 2.4, 1.8, "iron_dark")
    c += octo(8, 8, 5.4, 2, 10, "iron_dark", "panse")
    c += octo(8, 8, 6.0, 4, 8.4, "iron", "ventre")
    c += octo(8, 8, 5.8, 10, 11.2, "iron", "bord")
    c += [B((3.6, 10.6, 3.6), (12.4, 11.0, 12.4), "soul_green", name="potion"),
          B((5, 11.0, 6), (6.4, 12.0, 7.4), "soul_green", name="bulle_1"), B((9.4, 11.0, 8.6), (10.4, 11.7, 9.6), "soul_green", name="bulle_2"),
          B((7.6, 11.0, 4.6), (8.4, 11.5, 5.4), "bone_green", name="bulle_3"),
          B((1.4, 8, 7.2), (2.6, 9.6, 8.8), "iron", name="anse_g"), B((13.4, 8, 7.2), (14.6, 9.6, 8.8), "iron", name="anse_d"),
          B((9.6, 10, 9.4), (10.4, 17, 10.2), "oak", rot=("z", -22.5, [10, 10, 9.8]), name="louche")]
    return c


def chaudron_fumant():
    """Grand chaudron sur son feu de bûches, potion qui fume."""
    c = shift(chaudron(), dy=4)
    c += [B((2.5, 0, 6.8), (13.5, 2.2, 9.2), "oak_dark", name="buche_x"), B((6.8, 0.04, 2.5), (9.2, 2.16, 13.5), "ebony", name="buche_z"),
          B((4, 0, 4), (12, 0.8, 12), "ember", name="braises")]
    c += flame(3.4, 3.6, 0.6, 0.6, "feu_1") + flame(12.6, 12.2, 0.6, 0.7, "feu_2") + flame(12.4, 3.8, 0.6, 0.55, "feu_3") + flame(3.6, 12.4, 0.6, 0.6, "feu_4")
    c += [B((6, 17.5, 6.5), (8.6, 20, 9.1), "smoke", name="fumee_1"), B((8, 21, 6), (10.2, 23.2, 8.2), "smoke", name="fumee_2"),
          B((6.2, 24.4, 7.4), (7.8, 26, 9), "smoke", name="fumee_3"), B((8.4, 27.4, 6.8), (9.6, 28.6, 8), "smoke", name="fumee_4")]
    return c


def pensine():
    c = octo(8, 8, 3.4, 0, 1.6, "stone_dark", "pied")
    c += octo(8, 8, 1.7, 1.6, 9, "stone", "fut")
    c += octo(8, 8, 6.4, 9, 13, "stone", "vasque")
    c += octo(8, 8, 4.4, 7.6, 9, "stone_dark", "col")
    c += [B((2.6, 12.7, 2.6), (13.4, 13.2, 13.4), "ice_glow", name="souvenirs"),
          B((5, 13.2, 6), (6.4, 14.4, 7.4), "light_white", name="volute_1"), B((9.4, 13.2, 8.8), (10.4, 15.2, 9.8), "light_white", name="volute_2"),
          B((7.4, 14.6, 5.2), (8.2, 16.4, 6), "light_white", name="volute_3")]
    for i, (x, z) in enumerate([(7.4, 1.5), (7.4, 14.0), (1.5, 7.4), (14.0, 7.4)]):
        c.append(B((x, 10.4, z), (x + 1.2 if i < 2 else x + 0.5, 11.8, z + 0.5 if i < 2 else z + 1.2), "core_blue", name=f"rune_{i}"))
    return c


def crane():
    c = [B((3, 0, 4), (13, 1.6, 12), "c_purple", name="livre"), B((3.3, 0.25, 4.3), (13.2, 1.35, 11.7), "parchment", name="pages"),
         B((5, 3, 5), (11, 8.4, 11), "bone", name="crane"), B((5.8, 1.6, 5), (10.2, 3, 9), "bone", name="machoire"),
         B((5.8, 5, 4.86), (7.4, 6.8, 5), "black", name="orbite_g"), B((8.6, 5, 4.86), (10.2, 6.8, 5), "black", name="orbite_d"),
         B((7.5, 3.6, 4.86), (8.5, 4.8, 5), "black", name="nez"),
         B((6, 2, 4.86), (10, 2.9, 5), "black", name="dents"),
         B((6.6, 2, 4.8), (7.2, 2.9, 4.9), "bone", name="dent_1"), B((7.7, 2, 4.8), (8.3, 2.9, 4.9), "bone", name="dent_2"), B((8.8, 2, 4.8), (9.4, 2.9, 4.9), "bone", name="dent_3"),
         B((6.4, 8.4, 6.4), (9.6, 8.8, 9.6), "wax", name="coulure")]
    c += candle(8, 8, 8.8, 2.6, 0.6)
    return c


def mandragore():
    c = octo(8, 8, 3.6, 0, 5.4, "copper", "pot")
    c += octo(8, 8, 4.2, 5.4, 6.6, "copper", "rebord")
    c += [B((4.6, 6.2, 4.6), (11.4, 6.8, 11.4), "ebony", name="terre"),
          B((6.2, 6.8, 6.2), (9.8, 10.4, 9.8), "wood_pale", name="tete"),
          B((6.6, 8.4, 6.06), (7.5, 9.3, 6.2), "black", name="oeil_g"), B((8.5, 8.4, 6.06), (9.4, 9.3, 6.2), "black", name="oeil_d"),
          B((7.1, 7.2, 6.06), (8.9, 8, 6.2), "black", name="bouche"),
          B((5, 7.4, 7.4), (6.2, 8.2, 8.6), "wood_pale", name="bras_g"), B((9.8, 7.4, 7.4), (11, 8.2, 8.6), "wood_pale", name="bras_d"),
          B((7.4, 10.4, 7.4), (8.6, 12, 8.6), "leaf_dark", name="tige"),
          B((4.4, 11.6, 7.2), (11.6, 12.6, 8.8), "leaf", rot=("z", 22.5, [8, 12, 8]), name="feuille_1"),
          B((4.4, 11.6, 7.2), (11.6, 12.6, 8.8), "leaf_light", rot=("z", -22.5, [8, 12, 8]), name="feuille_2"),
          B((7.2, 11.8, 4.4), (8.8, 12.8, 11.6), "leaf", rot=("x", 22.5, [8, 12.3, 8]), name="feuille_3"),
          B((7.3, 12.6, 7.3), (8.7, 15, 8.7), "leaf_light", name="touffe")]
    return c


def vif_dor():
    c = octo(8, 8, 3.2, 0, 1.4, "ebony", "socle")
    c += [B((7.5, 1.4, 7.5), (8.5, 7.4, 8.5), "gold_dark", name="tige"), B((6.4, 1.4, 6.4), (9.6, 2.2, 9.6), "gold", name="bague")]
    c += octo(8, 8, 1.7, 7.4, 10.8, "gold", "vif")
    c += [B((6.1, 8.7, 6.1), (9.9, 9.5, 9.9), "gold_dark", name="ceinture"),
          B((1.6, 9.2, 7.6), (6.4, 10.6, 8.4), "feather", rot=("z", -22.5, [6.4, 9.6, 8]), name="aile_g"),
          B((9.6, 9.2, 7.6), (14.4, 10.6, 8.4), "feather", rot=("z", 22.5, [9.6, 9.6, 8]), name="aile_d"),
          B((2.2, 10.2, 7.7), (5.4, 10.9, 8.3), "silver", rot=("z", -22.5, [6.4, 9.6, 8]), name="nervure_g"),
          B((10.6, 10.2, 7.7), (13.8, 10.9, 8.3), "silver", rot=("z", 22.5, [9.6, 9.6, 8]), name="nervure_d")]
    return c


def perchoir_phenix():
    c = octo(8, 8, 3.8, 0, 1.4, "gold_dark", "pied")
    c += [B((7.3, 1.4, 7.3), (8.7, 17, 8.7), "gold", name="tige"), B((6.8, 8, 6.8), (9.2, 9.2, 9.2), "gold_dark", name="noeud"),
          B((2.5, 17, 7.3), (13.5, 18.2, 8.7), "gold", name="barre"),
          B((1.8, 16.4, 6.8), (2.8, 18.8, 9.2), "gold_dark", name="embout_g"), B((13.2, 16.4, 6.8), (14.2, 18.8, 9.2), "gold_dark", name="embout_d"),
          # phénix
          B((6.2, 18.2, 6.4), (9.8, 23.6, 10.2), "c_red", name="corps"), B((6.8, 19, 6.1), (9.2, 22.4, 6.4), "gold", name="poitrail"),
          B((6.6, 23.2, 5.6), (9.4, 26.2, 8.6), "c_red", name="tete"),
          B((7.4, 24, 4.2), (8.6, 24.9, 5.6), "gold", name="bec"),
          B((6.9, 25, 5.46), (7.5, 25.6, 5.6), "black", name="oeil_g"), B((8.5, 25, 5.46), (9.1, 25.6, 5.6), "black", name="oeil_d"),
          B((7.5, 26.2, 6.4), (8.5, 28.4, 8.8), "gold", rot=("x", -22.5, [8, 26.2, 7.6]), name="huppe"),
          B((5.5, 18.8, 6.8), (6.2, 23, 10.8), "c_red_dark", name="aile_g"), B((9.8, 18.8, 6.8), (10.5, 23, 10.8), "c_red_dark", name="aile_d"),
          B((6.8, 12, 9.6), (9.2, 19.4, 10.6), "c_red_dark", rot=("x", 22.5, [8, 19, 10]), name="queue"),
          B((7.3, 9.6, 9.8), (8.7, 14, 10.5), "gold", rot=("x", 22.5, [8, 19, 10]), name="queue_or"),
          B((6.9, 17.6, 7.2), (7.6, 18.2, 8.2), "gold_dark", name="serre_g"), B((8.4, 17.6, 7.2), (9.1, 18.2, 8.2), "gold_dark", name="serre_d")]
    return c


def harpe():
    c = [B((3, 0, 5), (13, 1.6, 12), "gold_dark", name="socle"),
         B((3.6, 1.6, 10), (5.6, 27, 11.6), "gold", name="colonne"),
         B((3.2, 27, 9.6), (6, 29, 12), "gold_dark", name="chapiteau"),
         B((4, 25.4, 10.2), (14, 27.2, 11.4), "gold", rot=("z", -22.5, [4.6, 26.4, 10.8]), name="console"),
         B((10.6, 1.6, 9.8), (12.8, 21, 11.8), "oak", rot=("z", 22.5, [11.7, 1.6, 10.8]), name="caisse"),
         B((2.9, 13, 9.7), (6.3, 14.2, 11.9), "gold_dark", name="bague")]
    for i in range(6):
        x = 6.4 + i * 0.75
        c.append(B((x, 3.4 + i * 2.6, 10.6), (x + 0.2, 25.6 - i * 0.55, 10.9), "c_white", name=f"corde_{i}"))
    return c


def globe():
    c = octo(8, 8, 3.6, 0, 1.2, "oak_dark", "pied")
    c += [B((7.2, 1.2, 7.2), (8.8, 5, 8.8), "oak", name="fut"),
          B((2.4, 4.6, 7.5), (13.6, 5.5, 8.5), "gold_dark", name="berceau"),
          B((2.4, 5.5, 7.5), (3.3, 12, 8.5), "gold_dark", name="arc_g"), B((12.7, 5.5, 7.5), (13.6, 12, 8.5), "gold_dark", name="arc_d")]
    c += octo(8, 8, 3.9, 6.2, 14, "c_blue", "sphere")
    c += [B((3.6, 7.6, 7.2), (12.4, 12.6, 8.8), "c_blue_dark", name="sphere_x"),
          B((7.2, 7.65, 3.6), (8.8, 12.55, 12.4), "c_blue_dark", name="sphere_z"),
          B((5, 9, 3.9), (8, 12, 4.1), "leaf", name="continent_1"), B((9, 7.4, 3.9), (11, 9.4, 4.1), "leaf", name="continent_2"),
          B((6, 8, 11.9), (10, 11.5, 12.1), "leaf_light", name="continent_3"),
          B((2.8, 9.7, 2.8), (13.2, 10.5, 13.2), "gold", name="equateur"),
          B((7.5, 14, 7.5), (8.5, 15.4, 8.5), "gold", name="axe")]
    return c


def telescope():
    c = [B((7.2, 0, 2.6), (8.8, 13, 4.2), "oak_dark", rot=("x", -22.5, [8, 13, 3.4]), name="pied_av"),
         B((3, 0, 10.4), (4.6, 13, 12), "oak_dark", rot=("z", -22.5, [3.8, 13, 11.2]), name="pied_g"),
         B((11.4, 0, 10.4), (13, 13, 12), "oak_dark", rot=("z", 22.5, [12.2, 13, 11.2]), name="pied_d"),
         B((6.4, 12.4, 6.4), (9.6, 14.4, 9.6), "gold_dark", name="rotule"),
         B((6.6, 14.4, -3), (9.4, 17.2, 13), "copper", rot=("x", 22.5, [8, 15.8, 8]), name="tube"),
         B((6.2, 14, -5), (9.8, 17.6, -3), "gold", rot=("x", 22.5, [8, 15.8, 8]), name="objectif"),
         B((6.9, 14.7, -5.3), (9.1, 16.9, -5), "glass", rot=("x", 22.5, [8, 15.8, 8]), name="lentille"),
         B((6.3, 14.1, 3), (9.7, 17.5, 4.4), "gold", rot=("x", 22.5, [8, 15.8, 8]), name="bague"),
         B((7.1, 14.9, 13), (8.9, 16.7, 16.5), "gold_dark", rot=("x", 22.5, [8, 15.8, 8]), name="oculaire")]
    return c


def sablier():
    c = octo(8, 8, 4.4, 0, 1.4, "gold_dark", "base") + octo(8, 8, 4.4, 18.6, 20, "gold_dark", "chapeau")
    for i, (x, z) in enumerate([(4.2, 4.2), (10.8, 4.2), (4.2, 10.8), (10.8, 10.8)]):
        c.append(B((x, 1.4, z), (x + 1, 18.6, z + 1), "gold", name=f"colonne_{i}"))
    c += [B((5.4, 1.4, 5.4), (10.6, 8, 10.6), "glass", name="ampoule_bas"),
          B((5.4, 12, 5.4), (10.6, 18.6, 10.6), "glass", name="ampoule_haut"),
          B((7, 8, 7), (9, 12, 9), "glass", name="col"),
          B((6, 1.5, 6), (10, 5, 10), "sand", name="sable_bas"), B((6.4, 12.1, 6.4), (9.6, 14.4, 9.6), "sand", name="sable_haut"),
          B((7.7, 5, 7.7), (8.3, 12.1, 8.3), "sand", name="filet")]
    return c


def boule_cristal():
    c = octo(8, 8, 3.8, 0, 1.2, "ebony", "pied")
    c += [B((6.4, 1.2, 6.4), (9.6, 3.4, 9.6), "gold_dark", name="col"),
          B((4.4, 3.4, 4.4), (11.6, 4.4, 11.6), "gold", name="griffes")]
    c += octo(8, 8, 3.7, 4.6, 12, "glass", "boule")
    c += [B((3.9, 6, 6.2), (12.1, 10.6, 9.8), "glass", name="boule_x"), B((6.2, 6.05, 3.9), (9.8, 10.55, 12.1), "glass", name="boule_z"),
          B((6.6, 6.8, 6.6), (9.4, 9.8, 9.4), "shadow_glow", name="brume")]
    return c


def pile_livres():
    c = [B((3, 0, 4), (12, 2, 12.5), "c_red", name="livre_1"), B((3.3, 0.3, 4.3), (12.2, 1.7, 12.2), "parchment", name="pages_1"),
         B((4, 2, 4.5), (12.5, 3.6, 12), "c_blue", rot=("y", 22.5, [8, 2.8, 8]), name="livre_2"),
         B((3.5, 3.6, 5), (11.5, 5.4, 12), "c_green", name="livre_3"), B((3.8, 3.9, 5.3), (11.7, 5.1, 11.7), "parchment", name="pages_3"),
         B((4.5, 5.4, 5.2), (11, 6.8, 11.2), "leather", rot=("y", -22.5, [8, 6.1, 8]), name="livre_4"),
         B((5, 6.8, 5.6), (11, 8, 10.8), "c_purple", name="livre_5"),
         B((7.2, 8, 7.4), (8.8, 8.2, 9), "gold", name="fermoir")]
    return c


def fioles():
    c = [B((2, 0, 4), (14, 0.8, 12), "oak_dark", name="plateau"),
         B((2, 0.8, 11.2), (14, 6, 12), "oak_dark", name="ratelier"),
         B((2, 6, 10.4), (14, 6.8, 12.4), "oak", name="tablette")]
    c += fiole(4, 7, 0.8, "potion_red", 1.0, "fiole_1") + fiole(8, 6.4, 0.8, "soul_green", 1.2, "fiole_2")
    c += fiole(12, 7.2, 0.8, "potion_blue", 0.9, "fiole_3") + fiole(5.5, 11.4, 6.8, "potion_violet", 0.75, "fiole_4")
    c += fiole(10.5, 11.4, 6.8, "sand", 0.75, "fiole_5")
    return c


def choixpeau():
    c = octo(8, 8, 6.4, 0, 1.2, "leather", "bord")
    c += [B((4, 1.2, 4), (12, 5, 12), "leather", name="calotte"),
          B((4.6, 5, 4.8), (11.4, 8.5, 11.4), "leather", rot=("z", -22.5, [8, 5, 8]), name="cone_1"),
          B((6.4, 8, 5.6), (11.6, 11.6, 10.4), "leather", rot=("z", -22.5, [9, 8, 8]), name="cone_2"),
          B((9.4, 10.6, 6.4), (13.2, 13.4, 9.6), "leather", rot=("z", -45, [11, 11, 8]), name="cone_3"),
          B((12.2, 11.4, 7), (15, 13, 9), "wood_dark", name="pointe"),
          B((3.9, 1.2, 3.9), (12.1, 2.4, 12.1), "wood_dark", name="ruban"),
          B((5.4, 3.6, 3.7), (6.8, 4.6, 4), "black", name="oeil_g"), B((9.2, 3.6, 3.7), (10.6, 4.6, 4), "black", name="oeil_d"),
          B((5.6, 2.5, 3.7), (10.4, 3.1, 4), "black", name="bouche")]
    return c


def coupe():
    c = [B((4, 0, 4), (12, 2.4, 12), "ebony", name="socle"), B((5, 0.6, 3.7), (11, 1.8, 4), "gold", name="plaque"),
         B((6, 2.4, 6), (10, 3.6, 10), "gold_dark", name="pied"), B((7.1, 3.6, 7.1), (8.9, 8, 8.9), "gold", name="tige"),
         B((6.4, 5.4, 6.4), (9.6, 6.6, 9.6), "gold_dark", name="noeud")]
    c += octo(8, 8, 3.4, 8, 13.6, "gold", "vasque")
    c += [B((4.2, 13.6, 4.2), (11.8, 14.4, 11.8), "gold_dark", name="levre"),
          B((2.4, 9.4, 7.3), (4.6, 12.6, 8.7), "gold", name="anse_g"), B((11.4, 9.4, 7.3), (13.6, 12.6, 8.7), "gold", name="anse_d"),
          B((3.1, 10.2, 7.25), (4.6, 11.8, 8.75), "black", name="jour_g"), B((11.4, 10.2, 7.25), (12.9, 11.8, 8.75), "black", name="jour_d"),
          B((7.2, 9.6, 4.3), (8.8, 11.2, 4.7), "crystal_blue", name="gemme")]
    return c


def armure():
    c = [B((3.5, 0, 4.5), (12.5, 1.4, 12.5), "stone_dark", name="socle"),
         B((4.6, 1.4, 6.2), (7.4, 3, 10.4), "silver_dark", name="soleret_g"), B((8.6, 1.4, 6.2), (11.4, 3, 10.4), "silver_dark", name="soleret_d"),
         B((5, 3, 7), (7.2, 11.4, 9.6), "silver", name="jambe_g"), B((8.8, 3, 7), (11, 11.4, 9.6), "silver", name="jambe_d"),
         B((4.7, 6.6, 6.7), (7.5, 8, 9.9), "silver_dark", name="genou_g"), B((8.5, 6.6, 6.7), (11.3, 8, 9.9), "silver_dark", name="genou_d"),
         B((4.6, 11.4, 6.6), (11.4, 13.6, 10), "silver_dark", name="tassettes"),
         B((4.2, 13.6, 6.2), (11.8, 21.6, 10.4), "silver", name="plastron"),
         B((7.4, 14.4, 5.9), (8.6, 20.8, 6.2), "gold", name="arete"),
         B((1.8, 19.4, 6.4), (4.2, 22, 10.2), "silver_dark", name="epauliere_g"), B((11.8, 19.4, 6.4), (14.2, 22, 10.2), "silver_dark", name="epauliere_d"),
         B((2.2, 12.4, 7.1), (4, 19.4, 9.5), "silver", name="bras_g"), B((12, 12.4, 7.1), (13.8, 19.4, 9.5), "silver", name="bras_d"),
         B((1.9, 10.6, 6.8), (4.3, 12.4, 9.8), "silver_dark", name="gantelet_g"), B((11.7, 10.6, 6.8), (14.1, 12.4, 9.8), "silver_dark", name="gantelet_d"),
         B((6.6, 21.6, 7.2), (9.4, 22.6, 9.4), "silver_dark", name="gorgerin"),
         B((5.6, 22.6, 5.9), (10.4, 27.6, 10.6), "silver", name="heaume"),
         B((5.9, 24.4, 5.6), (10.1, 25.2, 5.9), "black", name="visiere"),
         B((7.6, 22.9, 5.5), (8.4, 24.4, 5.9), "silver_dark", name="nasal"),
         B((7.4, 27.6, 6.4), (8.6, 30.4, 10.8), "c_red", name="plumet"),
         # épée tenue pointe en bas devant l'armure
         B((7.5, 1.4, 5), (8.5, 12.4, 5.6), "silver", name="lame"), B((5.8, 12.4, 4.8), (10.2, 13.2, 5.8), "gold", name="garde"),
         B((7.5, 13.2, 5), (8.5, 15.6, 5.6), "leather", name="fusee"), B((7.2, 15.6, 4.8), (8.8, 16.6, 5.8), "gold", name="pommeau")]
    return c


def echiquier():
    c = octo(8, 8, 1.5, 1.4, 11.6, "oak_dark", "fut")
    c += [B((4, 0, 4), (12, 1.4, 12), "oak_dark", name="pied"),
          B((1.6, 11.6, 1.6), (14.4, 13, 14.4), "ebony", name="plateau")]
    for i in range(4):
        for j in range(4):
            c.append(B((2 + i * 3, 13, 2 + j * 3), (5 + i * 3, 13.2, 5 + j * 3), "c_cream" if (i + j) % 2 else "black", name=f"case_{i}_{j}"))
    pieces = [(3.5, 3.5, "bone", 2.6), (9.5, 3.5, "bone", 3.6), (12.5, 6.5, "bone", 2.2), (6.5, 6.5, "bone", 1.8),
              (3.5, 12.5, "void", 3.6), (9.5, 12.5, "void", 2.6), (6.5, 9.5, "void", 1.8), (12.5, 9.5, "void", 2.2)]
    for i, (x, z, m, h) in enumerate(pieces):
        c += [B((x - 0.9, 13.2, z - 0.9), (x + 0.9, 13.8, z + 0.9), m, name=f"piece_{i}_base"),
              B((x - 0.6, 13.8, z - 0.6), (x + 0.6, 13.2 + h, z + 0.6), m, name=f"piece_{i}"),
              B((x - 0.8, 13.2 + h, z - 0.8), (x + 0.8, 13.9 + h, z + 0.8), m, name=f"piece_{i}_tete")]
    return c


def balai():
    """Balai volant posé contre le mur du fond (manche incliné)."""
    r = ("x", 22.5, [8, 0, 13])
    c = [B((7.3, 9, 12.3), (8.7, 31, 13.7), "oak", rot=r, name="manche"),
         B((6.8, 8, 11.8), (9.2, 10, 14.2), "gold_dark", rot=r, name="virole"),
         B((6.2, 0.5, 11.2), (9.8, 8, 14.8), "wood_pale", rot=r, name="brindilles"),
         B((5.4, 1.5, 10.4), (10.6, 6.5, 15.6), "wood_light", rot=r, name="brindilles_larges"),
         B((6.5, 5.2, 11.5), (9.5, 6, 14.5), "leather", rot=r, name="lien"),
         B((7.1, 20, 12.1), (8.9, 21, 13.9), "gold", rot=r, name="bague"),
         B((7, 14, 10.6), (9, 14.8, 12.3), "iron", rot=r, name="repose_pied")]
    return c


def cage_hibou():
    c = octo(8, 8, 5.2, 0, 1.2, "gold_dark", "fond") + octo(8, 8, 5.2, 14, 15, "gold_dark", "dome")
    c += [B((5.6, 15, 5.6), (10.4, 16.4, 10.4), "gold", name="dome_2"),
          B((6.8, 16.4, 7.5), (9.2, 18.6, 8.5), "gold", name="anneau"), B((7.5, 16.9, 7.4), (8.5, 17.9, 8.6), "black", name="anneau_jour")]
    for i in range(12):                                         # barreaux
        a = i * math.pi / 6
        x, z = 8 + 4.8 * math.cos(a), 8 + 4.8 * math.sin(a)
        c.append(B((x - 0.3, 1.2, z - 0.3), (x + 0.3, 14, z + 0.3), "gold", name=f"barreau_{i}"))
    c += [B((4, 3.4, 7.6), (12, 4.2, 8.4), "oak_dark", name="perchoir"),
          # chouette blanche
          B((6.2, 4.2, 6.6), (9.8, 9.4, 9.6), "feather", name="corps"), B((6, 8.6, 6.3), (10, 11.8, 9.6), "feather", name="tete"),
          B((6.6, 9.8, 6.0), (7.6, 10.8, 6.3), "sand", name="oeil_g"), B((8.4, 9.8, 6.0), (9.4, 10.8, 6.3), "sand", name="oeil_d"),
          B((7.7, 9.2, 5.8), (8.3, 9.9, 6.3), "gold_dark", name="bec"),
          B((5.6, 4.6, 7), (6.2, 8.6, 9.4), "silver", name="aile_g"), B((9.8, 4.6, 7), (10.4, 8.6, 9.4), "silver", name="aile_d")]
    return c


def miroir():
    c = [B((1, 0, 10), (15, 2, 15), "gold_dark", name="pied"),
         B((2, 2, 11.4), (14, 29, 13.6), "gold", name="cadre"),
         B((3.4, 3.6, 11.1), (12.6, 27.4, 11.4), "mirror", name="glace"),
         B((1.4, 29, 11), (14.6, 30.6, 14), "gold_dark", name="fronton"),
         B((6, 30.6, 11.4), (10, 32, 13.6), "gold", name="fleuron"),
         B((0.8, 2, 11.2), (2, 26, 13.8), "gold_dark", name="colonne_g"), B((14, 2, 11.2), (15.2, 26, 13.8), "gold_dark", name="colonne_d"),
         B((3.6, 22, 10.9), (5.4, 26.6, 11.1), "c_white", rot=("z", -22.5, [4.5, 24.3, 11]), name="reflet")]
    return c


def horloge():
    c = [B((3, 0, 6), (13, 3, 15), "ebony", name="socle"),
         B((4, 3, 7), (12, 20, 14.5), "oak_dark", name="gaine"),
         B((5.4, 5, 6.7), (10.6, 18.4, 7), "glass", name="vitre"),
         B((7.6, 8, 6.9), (8.4, 15.5, 7.3), "gold", name="balancier"), B((6.8, 6, 6.8), (9.2, 8.4, 7.4), "gold", name="lentille"),
         B((3, 20, 6), (13, 29, 15), "oak", name="tete"),
         B((4.4, 21.2, 5.7), (11.6, 28, 6), "c_cream", name="cadran"),
         B((7.7, 24.4, 5.4), (8.3, 27.4, 5.7), "black", name="aiguille_min"), B((8.1, 24.2, 5.4), (10.2, 24.8, 5.7), "black", name="aiguille_h"),
         B((7.5, 24.1, 5.3), (8.5, 25.1, 5.6), "gold", name="axe"),
         B((2.4, 29, 5.4), (13.6, 30.4, 15.4), "ebony", name="corniche"),
         B((6.6, 30.4, 9), (9.4, 32, 12), "gold_dark", name="fleuron")]
    return c


def plante():
    c = octo(8, 8, 3.6, 0, 5.4, "copper", "pot")
    c += octo(8, 8, 4.2, 5.4, 6.6, "copper", "rebord")
    c += [B((4.6, 6.2, 4.6), (11.4, 6.8, 11.4), "ebony", name="terre"),
          B((7.4, 6.8, 7.4), (8.6, 13, 8.6), "leaf_dark", name="tige"),
          B((5, 11, 7.4), (11, 12, 8.6), "leaf", rot=("z", 22.5, [8, 11.5, 8]), name="feuille_1"),
          B((5, 9, 7.4), (11, 10, 8.6), "leaf_light", rot=("z", -22.5, [8, 9.5, 8]), name="feuille_2"),
          B((7.4, 12.6, 4.6), (8.6, 13.6, 11.4), "leaf", rot=("x", 22.5, [8, 13.1, 8]), name="feuille_3"),
          B((7.4, 8, 4.8), (8.6, 9, 11.2), "leaf_dark", rot=("x", -22.5, [8, 8.5, 8]), name="feuille_4"),
          B((6.4, 13, 6.4), (9.6, 16.4, 9.6), "leaf_light", name="touffe"),
          B((5.6, 15, 7.2), (10.4, 18.4, 8.8), "leaf", name="touffe_2"),
          B((7.2, 15.04, 5.6), (8.8, 18.36, 10.4), "leaf", name="touffe_3"),
          B((7.4, 18.4, 7.4), (8.6, 20, 8.6), "c_purple", name="fleur")]
    return c


# ============================================================================================
#  Décor
# ============================================================================================

def banniere(cloth, dark, emblem, trim="gold"):
    """Bannière murale : barre en haut de la case (y = 14..15), étoffe qui pend sur deux cases."""
    zf, zb = 14.6, 15.4
    c = [B((0.6, 13.6, 14.3), (15.4, 14.8, 15.7), "oak_dark", name="barre"),
         B((0, 13.3, 14), (1, 15.1, 16), trim, name="embout_g"), B((15, 13.3, 14), (16, 15.1, 16), trim, name="embout_d"),
         B((2, -9, zf), (14, 13.6, zb), cloth, name="etoffe"),
         B((2, -13, zf), (6, -9, zb), cloth, name="queue_g"), B((10, -13, zf), (14, -9, zb), cloth, name="queue_d"),
         B((6, -11, zf), (10, -9, zb), cloth, name="queue_m"),
         B((1.7, 10.6, zf - 0.2), (14.3, 13.6, zb + 0.2), dark, name="lisere_haut"),
         B((1.6, -13, zf - 0.15), (2.4, 10.6, zb + 0.15), trim, name="galon_g"), B((13.6, -13, zf - 0.15), (14.4, 10.6, zb + 0.15), trim, name="galon_d"),
         # écu
         B((4.6, -1, zf - 0.4), (11.4, 7, zf), trim, name="ecu"), B((5.6, -3, zf - 0.4), (10.4, -1, zf), trim, name="ecu_pointe"),
         B((5.4, 0, zf - 0.6), (10.6, 6.2, zf - 0.4), dark, name="ecu_champ"),
         B((6.6, 1.2, zf - 0.8), (9.4, 5, zf - 0.6), emblem, name="embleme"),
         B((7.4, 0.2, zf - 0.75), (8.6, 1.2, zf - 0.6), emblem, name="embleme_pied")]
    return c


def tapis(cloth, dark, trim="gold"):
    """Tapis de 2 × 2 cases centré sur la case d'origine."""
    c = [B((-6.5, 0, -6.5), (22.5, 0.5, 22.5), cloth, name="fond"),
         B((-8, 0, -8), (24, 0.45, -6.5), dark, name="bord_n"), B((-8, 0, 22.5), (24, 0.45, 24), dark, name="bord_s"),
         B((-8, 0.02, -6.5), (-6.5, 0.43, 22.5), dark, name="bord_o"), B((22.5, 0.02, -6.5), (24, 0.43, 22.5), dark, name="bord_e"),
         B((-4.5, 0.5, -4.5), (20.5, 0.62, -3.5), trim, name="filet_n"), B((-4.5, 0.5, 19.5), (20.5, 0.62, 20.5), trim, name="filet_s"),
         B((-4.5, 0.5, -3.5), (-3.5, 0.61, 19.5), trim, name="filet_o"), B((19.5, 0.5, -3.5), (20.5, 0.61, 19.5), trim, name="filet_e"),
         B((4, 0.5, 4), (12, 0.62, 12), dark, rot=("y", 45, [8, 0.56, 8]), name="medaillon"),
         B((6, 0.62, 6), (10, 0.72, 10), trim, name="coeur")]
    return c


def tableau(robe="c_purple", sorciere=False):
    if sorciere:
        return tableau_dame(robe)
    c = [B((1, 1, 15), (15, 17, 16), "gold_dark", name="cadre"),
         B((0.4, 0.4, 14.6), (15.6, 2, 15.6), "gold", name="moulure_bas"), B((0.4, 16, 14.6), (15.6, 17.6, 15.6), "gold", name="moulure_haut"),
         B((0.4, 2, 14.62), (2, 16, 15.58), "gold", name="moulure_g"), B((14, 2, 14.62), (15.6, 16, 15.58), "gold", name="moulure_d"),
         B((2, 2, 14.8), (14, 16, 15), "canvas", name="toile"),
         # portrait : buste, visage, chapeau pointu
         B((4.6, 2, 14.6), (11.4, 7, 14.8), "c_purple", name="buste"),
         B((6.4, 7, 14.6), (9.6, 10.6, 14.8), "skin", name="visage"),
         B((5.4, 10.6, 14.6), (10.6, 11.4, 14.8), "black", name="bord_chapeau"),
         B((6.4, 11.4, 14.6), (9.6, 13, 14.8), "black", name="chapeau"), B((7.2, 13, 14.6), (8.8, 14.6, 14.8), "black", name="chapeau_pointe"),
         B((6.6, 5.6, 14.4), (9.4, 7.4, 14.6), "silver", name="barbe"),
         B((6.4, 0, 14.5), (9.6, 0.9, 15.2), "gold_dark", name="cartouche")]
    return c


def cadre(x0, x1, y0, y1):
    """Cadre doré d'un tableau mural, toile en retrait."""
    return [B((x0 + 0.6, y0 + 0.6, 15), (x1 - 0.6, y1 - 0.6, 16), "gold_dark", name="cadre"),
            B((x0, y0, 14.6), (x1, y0 + 1.6, 15.6), "gold", name="moulure_bas"), B((x0, y1 - 1.6, 14.6), (x1, y1, 15.6), "gold", name="moulure_haut"),
            B((x0, y0 + 1.6, 14.62), (x0 + 1.6, y1 - 1.6, 15.58), "gold", name="moulure_g"), B((x1 - 1.6, y0 + 1.6, 14.62), (x1, y1 - 1.6, 15.58), "gold", name="moulure_d")]


def tableau_dame(robe="c_green"):
    c = cadre(0.4, 15.6, 0.4, 17.6)
    c += [B((2, 2, 14.8), (14, 16, 15), "canvas", name="toile"),
          B((4.6, 2, 14.6), (11.4, 7.4, 14.8), robe, name="buste"), B((7, 6.6, 14.5), (9, 7.6, 14.6), "gold", name="broche"),
          B((6.4, 7.4, 14.6), (9.6, 11, 14.8), "skin", name="visage"),
          B((5.6, 5, 14.5), (6.6, 11.6, 14.6), "hair_red", name="cheveux_g"), B((9.4, 5, 14.5), (10.4, 11.6, 14.6), "hair_red", name="cheveux_d"),
          B((6.2, 10.6, 14.5), (9.8, 11.8, 14.6), "hair_red", name="frange"),
          B((5, 11.8, 14.6), (11, 12.5, 14.8), "black", name="bord_chapeau"),
          B((6.4, 12.5, 14.6), (9.6, 13.8, 14.8), "black", name="chapeau"), B((7.6, 13.8, 14.6), (9.4, 15.2, 14.8), "black", name="chapeau_pointe"),
          B((6.4, 0, 14.5), (9.6, 0.9, 15.2), "gold_dark", name="cartouche")]
    return c


def paysage():
    """Grand tableau de deux cases : le château sur sa colline, soleil couchant."""
    c = cadre(0.4, 31.6, 1.4, 17.6)
    c += [B((2, 3, 14.8), (30, 16, 15), "sky", name="ciel"),
          B((2, 3, 14.6), (30, 6.4, 14.8), "hill", name="prairie"), B((4, 6.4, 14.6), (17, 8.4, 14.8), "hill", name="colline"),
          B((7, 8.4, 14.6), (14, 9.6, 14.8), "hill", name="colline_haut"),
          B((22.6, 11, 14.6), (26, 14.4, 14.8), "sand", name="soleil"),
          B((8, 9.6, 14.5), (13, 12.4, 14.6), "stone_light", name="chateau"), B((8, 12.4, 14.5), (9.2, 14.4, 14.6), "stone_light", name="tour_g"),
          B((11.8, 12.4, 14.5), (13, 13.6, 14.6), "stone_light", name="tour_d"), B((10, 12.4, 14.5), (11, 15.2, 14.6), "stone", name="donjon"),
          B((8, 14.4, 14.5), (9.2, 15, 14.6), "c_red", name="toit_g"), B((10, 15.2, 14.5), (11, 15.8, 14.6), "c_red", name="toit_donjon"),
          B((18, 3, 14.5), (30, 4.4, 14.6), "water", name="lac"), B((20, 4.4, 14.5), (27, 5, 14.6), "water", name="lac_haut"),
          B((4, 13, 14.6), (7, 13.8, 14.8), "c_white", name="nuage_1"), B((16, 14, 14.6), (20, 14.8, 14.8), "c_white", name="nuage_2")]
    return c


def tapisserie():
    """Tapisserie de deux cases de large, qui pend sur près de deux cases : château sous la lune."""
    zf, zb = 14.8, 15.5
    c = [B((0.4, 13.8, 14.4), (31.6, 15, 15.8), "oak_dark", name="barre"),
         B((-0.2, 13.4, 14), (0.8, 15.4, 16), "gold", name="embout_g"), B((31, 13.4, 14), (32, 15.4, 16), "gold", name="embout_d"),
         B((1.5, -12, zf), (30.5, 13.8, zb), "c_blue_dark", name="etoffe"),
         B((1.3, -12.3, zf - 0.15), (30.7, -10.6, zb + 0.1), "gold", name="galon_bas"), B((1.3, 11.6, zf - 0.15), (30.7, 13.2, zb + 0.1), "gold", name="galon_haut"),
         B((1.3, -10.6, zf - 0.14), (2.6, 11.6, zb + 0.08), "gold", name="galon_g"), B((29.4, -10.6, zf - 0.14), (30.7, 11.6, zb + 0.08), "gold", name="galon_d"),
         B((4, -9, zf - 0.3), (28, -5, zf), "c_green_dark", name="collines"), B((8, -5, zf - 0.3), (22, -3, zf), "c_green_dark", name="colline_haut"),
         B((11, -3, zf - 0.45), (21, 3, zf - 0.3), "stone_light", name="chateau"),
         B((11, 3, zf - 0.45), (13, 7, zf - 0.3), "stone_light", name="tour_g"), B((19, 3, zf - 0.45), (21, 5.6, zf - 0.3), "stone_light", name="tour_d"),
         B((15, 3, zf - 0.45), (17, 8.6, zf - 0.3), "stone", name="donjon"),
         B((15.4, -3, zf - 0.55), (16.6, -0.6, zf - 0.45), "black", name="porte"),
         B((12.6, 0, zf - 0.55), (13.4, 1.2, zf - 0.45), "sand", name="fenetre_1"), B((18.6, 0, zf - 0.55), (19.4, 1.2, zf - 0.45), "sand", name="fenetre_2"),
         B((15.6, 5.4, zf - 0.55), (16.4, 6.6, zf - 0.45), "sand", name="fenetre_3"),
         B((23, 6, zf - 0.3), (26.4, 9.4, zf), "c_cream", name="lune"),
         B((5, 7, zf - 0.3), (5.8, 7.8, zf), "c_cream", name="etoile_1"), B((8, 3, zf - 0.3), (8.8, 3.8, zf), "c_cream", name="etoile_2"),
         B((26, 1, zf - 0.3), (26.8, 1.8, zf), "c_cream", name="etoile_3"), B((4.6, -1, zf - 0.3), (5.4, -0.2, zf), "c_cream", name="etoile_4")]
    return c


def trophee_cerf():
    c = [B((4, 2, 15), (12, 12, 16), "oak_dark", name="ecusson"), B((5, 0.6, 15), (11, 2, 16), "oak_dark", name="ecusson_bas"),
         B((6.4, 5, 11), (9.6, 9.4, 15), "leather", name="cou"),
         B((6, 7, 6.6), (10, 11, 11.4), "leather", name="tete"), B((6.6, 6.6, 4), (9.4, 9.2, 6.6), "leather", name="museau"),
         B((6.9, 8.2, 3.7), (9.1, 9.3, 4), "black", name="truffe"),
         B((5.86, 9.4, 8), (6, 10.2, 8.8), "black", name="oeil_g"), B((10, 9.4, 8), (10.14, 10.2, 8.8), "black", name="oeil_d"),
         B((4.2, 10.2, 10), (6, 11.4, 11), "leather", name="oreille_g"), B((10, 10.2, 10), (11.8, 11.4, 11), "leather", name="oreille_d"),
         # bois
         B((6, 11, 9.4), (6.9, 17, 10.3), "bone", rot=("z", 22.5, [6.4, 11, 9.8]), name="bois_g"),
         B((9.1, 11, 9.4), (10, 17, 10.3), "bone", rot=("z", -22.5, [9.6, 11, 9.8]), name="bois_d"),
         B((1.4, 14.6, 9.5), (4.6, 15.4, 10.2), "bone", name="andouiller_g_1"), B((1.4, 15.4, 9.5), (2.2, 18, 10.2), "bone", name="andouiller_g_2"),
         B((11.4, 14.6, 9.5), (14.6, 15.4, 10.2), "bone", name="andouiller_d_1"), B((13.8, 15.4, 9.5), (14.6, 18, 10.2), "bone", name="andouiller_d_2"),
         B((3.4, 16.6, 9.5), (4.2, 19.6, 10.2), "bone", name="pointe_g"), B((11.8, 16.6, 9.5), (12.6, 19.6, 10.2), "bone", name="pointe_d")]
    return c


def statue():
    """Sorcier de pierre sur son socle, bâton à la main."""
    c = [B((2.5, 0, 2.5), (13.5, 2, 13.5), "stone_dark", name="socle"), B((3.5, 2, 3.5), (12.5, 5, 12.5), "stone", name="piedestal"),
         B((4.6, 5, 5.4), (11.4, 12, 11), "stone_light", name="robe_bas"), B((5.2, 12, 5.8), (10.8, 20, 10.6), "stone_light", name="torse"),
         B((3.6, 13, 6.6), (5.2, 19.6, 9.8), "stone_light", name="bras_g"), B((10.8, 15, 5), (12.4, 19.6, 9.8), "stone_light", name="bras_d"),
         B((10.9, 14.4, 3.8), (12.3, 16, 5.4), "stone", name="main"),
         B((6.2, 20, 6.2), (9.8, 24, 9.8), "stone_light", name="tete"), B((6.6, 17.6, 5.5), (9.4, 21, 6.2), "stone", name="barbe"),
         B((5.2, 24, 5.2), (10.8, 24.8, 10.8), "stone", name="bord_chapeau"),
         B((6.2, 24.8, 6.2), (9.8, 27.4, 9.8), "stone", name="chapeau"), B((7, 27.4, 7), (9, 29.6, 9), "stone", name="chapeau_haut"),
         B((7.6, 29.6, 7.8), (8.6, 31.4, 8.8), "stone", name="chapeau_pointe"),
         B((11.2, 5, 4.2), (12, 26, 5), "stone_dark", name="baton"), B((10.8, 26, 3.8), (12.4, 27.6, 5.4), "crystal_blue", name="cristal")]
    return c


def gargouille():
    c = [B((3, 0, 4), (13, 2.4, 13), "stone_dark", name="base"),
         B((5, 2.4, 6.4), (11, 9, 12.4), "stone", name="corps"), B((4.6, 2.4, 4.6), (6.6, 6, 7), "stone", name="patte_g"),
         B((9.4, 2.4, 4.6), (11.4, 6, 7), "stone", name="patte_d"),
         B((5.4, 8, 3.4), (10.6, 12.6, 8), "stone", name="tete"), B((6.4, 8.2, 2.2), (9.6, 10, 3.4), "stone_dark", name="gueule"),
         B((6.2, 10.6, 3.26), (7.2, 11.6, 3.4), "potion_red", name="oeil_g"), B((8.8, 10.6, 3.26), (9.8, 11.6, 3.4), "potion_red", name="oeil_d"),
         B((5.4, 12.6, 5.4), (6.4, 14.8, 6.4), "stone_dark", name="corne_g"), B((9.6, 12.6, 5.4), (10.6, 14.8, 6.4), "stone_dark", name="corne_d"),
         B((0.6, 6, 9.4), (5.2, 15, 10.4), "stone_dark", rot=("z", 22.5, [5, 8, 10]), name="aile_g"),
         B((10.8, 6, 9.4), (15.4, 15, 10.4), "stone_dark", rot=("z", -22.5, [11, 8, 10]), name="aile_d"),
         B((7.4, 2.4, 12.4), (8.6, 4, 15.4), "stone", name="queue")]
    return c


def fontaine():
    """Fontaine de pierre : bassin large d'une case et demie, vasque haute, eau qui retombe."""
    c = octo(8, 8, 11, 0, 5, "stone", "bassin")
    c += octo(8, 8, 11.6, 5, 6.2, "stone_light", "margelle")
    c += octo(8, 8, 9.6, 5.2, 6.4, "water", "eau")
    c += octo(8, 8, 2, 6.2, 15, "stone", "fut")
    c += octo(8, 8, 5.2, 15, 17, "stone_light", "vasque")
    c += octo(8, 8, 4.2, 16.4, 17.3, "water", "eau_haute")
    c += [B((7.3, 17, 7.3), (8.7, 20.6, 8.7), "stone", name="jet_pierre"), B((7.5, 20.6, 7.5), (8.5, 22.4, 8.5), "ice_glow", name="jet"),
          B((2.4, 6.4, 7.6), (3.1, 16.6, 8.4), "ice_glow", name="chute_o"), B((12.9, 6.4, 7.6), (13.6, 16.6, 8.4), "ice_glow", name="chute_e"),
          B((7.6, 6.4, 2.4), (8.4, 16.6, 3.1), "ice_glow", name="chute_n"), B((7.6, 6.4, 12.9), (8.4, 16.6, 13.6), "ice_glow", name="chute_s")]
    return c


def colonne():
    c = [B((1.5, 0, 1.5), (14.5, 2.4, 14.5), "stone_dark", name="base"), B((2.6, 2.4, 2.6), (13.4, 4, 13.4), "stone", name="tore")]
    c += octo(8, 8, 4.4, 4, 27.6, "stone_light", "fut")
    c += [B((2.6, 27.6, 2.6), (13.4, 29.4, 13.4), "stone", name="astragale"), B((1.5, 29.4, 1.5), (14.5, 32, 14.5), "stone_dark", name="chapiteau")]
    return c


def rambarde():
    """Balustrade de pierre d'une case, le long de l'axe x."""
    c = [B((0, 0, 5.6), (16, 2, 10.4), "stone_dark", name="lisse_basse"), B((0, 12.6, 5.2), (16, 15, 10.8), "stone", name="main_courante")]
    for i, x in enumerate((2.6, 8, 13.4)):
        c += octo(x, 8, 1.4, 2, 12.6, "stone_light", f"balustre_{i}")
        c.append(B((x - 1.8, 5.6, 6.2), (x + 1.8, 8.4, 9.8), "stone_light", name=f"panse_{i}"))
    return c


def vase():
    c = octo(8, 8, 2.6, 0, 1.2, "c_blue_dark", "pied")
    c += octo(8, 8, 4, 1.2, 8, "c_blue", "panse")
    c += octo(8, 8, 2.4, 8, 11.6, "c_blue", "col")
    c += octo(8, 8, 3, 11.6, 12.6, "gold", "levre")
    c += [B((3.8, 4, 3.8), (12.2, 5, 12.2), "gold", name="filet"),
          B((7.5, 12.6, 7.5), (8.5, 18, 8.5), "leaf_dark", name="tige_1"),
          B((6, 12.6, 8.6), (6.8, 16.4, 9.4), "leaf_dark", rot=("z", 22.5, [6.4, 12.6, 9]), name="tige_2"),
          B((9.4, 12.6, 6.4), (10.2, 15.6, 7.2), "leaf_dark", rot=("z", -22.5, [9.8, 12.6, 6.8]), name="tige_3"),
          B((6.8, 18, 6.8), (9.2, 20.2, 9.2), "potion_red", name="fleur_1"), B((3.6, 15.6, 7.8), (5.8, 17.6, 10), "sand", name="fleur_2"),
          B((10.4, 14.8, 5.8), (12.4, 16.8, 7.8), "potion_violet", name="fleur_3")]
    return c


def rideaux(cloth="c_red", dark="c_red_dark"):
    """Paire de rideaux muraux sur deux cases de haut, retenus par des embrasses."""
    c = [B((-0.6, 29.4, 14.4), (16.6, 30.6, 15.6), "gold_dark", name="tringle"),
         B((-1.2, 29, 14), (-0.2, 31, 16), "gold", name="embout_g"), B((16.2, 29, 14), (17.2, 31, 16), "gold", name="embout_d"),
         B((0, 26.4, 14.2), (16, 29.4, 15.8), dark, name="cantonniere"),
         B((0, 12, 14.5), (5, 26.4, 15.7), cloth, name="pan_g_haut"), B((11, 12, 14.5), (16, 26.4, 15.7), cloth, name="pan_d_haut"),
         B((0, 0, 14.5), (3.4, 12, 15.7), cloth, name="pan_g_bas"), B((12.6, 0, 14.5), (16, 12, 15.7), cloth, name="pan_d_bas"),
         B((-0.2, 11.4, 14.3), (3.8, 12.8, 15.9), "gold", name="embrasse_g"), B((12.2, 11.4, 14.3), (16.2, 12.8, 15.9), "gold", name="embrasse_d"),
         B((0, 0, 14.4), (3.4, 0.8, 15.8), dark, name="ourlet_g"), B((12.6, 0, 14.4), (16, 0.8, 15.8), dark, name="ourlet_d")]
    return c


def paravent():
    c = []
    for i, (x0, ang) in enumerate([(0.2, 22.5), (5.4, 0), (10.6, -22.5)]):
        x1 = x0 + 5.2
        r = ("y", ang, [(x0 + x1) / 2, 13, 8]) if ang else None
        c += [B((x0, 0, 7.5), (x1, 26, 8.5), "oak_dark", rot=r, name=f"cadre_{i}"),
              B((x0 + 0.7, 2, 7.35), (x1 - 0.7, 24, 8.65), "c_cream", rot=r, name=f"toile_{i}"),
              B((x0 + 1.4, 14, 7.25), (x1 - 1.4, 20, 8.75), "c_red_dark", rot=r, name=f"motif_{i}")]
    return c


def sapin():
    c = octo(8, 8, 1.4, 0, 5, "wood_dark", "tronc")
    c += [B((4.5, 0, 4.5), (11.5, 1.2, 11.5), "c_red_dark", name="jupe")]
    tiers = [(7.4, 4, 10, "leaf_dark"), (6.2, 9.4, 15, "leaf"), (5.0, 14.4, 20, "leaf_dark"), (3.8, 19.4, 24.6, "leaf"), (2.4, 24, 28.4, "leaf_light")]
    for i, (r, y0, y1, m) in enumerate(tiers):
        c += octo(8, 8, r, y0, y1, m, f"etage_{i}")
    balls = [(1.2, 6, 8, "potion_red"), (14.8, 7, 8, "sand"), (8, 6.4, 1.2, "potion_blue"), (8, 7.4, 14.8, "potion_red"),
             (2.6, 11.6, 8, "sand"), (13.4, 12, 8, "potion_blue"), (8, 11, 2.6, "potion_red"), (8, 12.4, 13.4, "sand"),
             (3.8, 16.6, 8, "potion_blue"), (12.2, 17, 8, "potion_red"), (8, 16, 3.8, "sand"), (8, 21.4, 4.8, "potion_red")]
    for i, (x, y, z, m) in enumerate(balls):
        c.append(B((x - 0.8, y - 0.8, z - 0.8), (x + 0.8, y + 0.8, z + 0.8), m, name=f"boule_{i}"))
    c += [B((7.2, 28.4, 7.2), (8.8, 29.4, 8.8), "gold", name="cime"),
          B((6.4, 29.2, 7.5), (9.6, 32, 8.5), "core_gold", name="etoile"),
          B((6.4, 29.2, 7.55), (9.6, 32, 8.45), "core_gold", rot=("z", 45, [8, 30.6, 8]), name="etoile_45")]
    return c


def cadeau(x0, z0, w, h, d, paper, ribbon, name):
    x1, z1 = x0 + w, z0 + d
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    return [B((x0, 0, z0), (x1, h, z1), paper, name=name),
            B((cx - 0.5, -0.0, z0 - 0.12), (cx + 0.5, h + 0.12, z1 + 0.12), ribbon, name=name + "_ruban_x"),
            B((x0 - 0.12, 0.02, cz - 0.5), (x1 + 0.12, h + 0.1, cz + 0.5), ribbon, name=name + "_ruban_z"),
            B((cx - 1.4, h + 0.12, cz - 0.5), (cx + 1.4, h + 1.2, cz + 0.5), ribbon, name=name + "_noeud")]


def cadeaux():
    c = cadeau(1, 6, 7, 6, 7, "c_red", "gold", "cadeau_1")
    c += cadeau(8.6, 7.4, 6, 4, 6, "c_green", "c_white", "cadeau_2")
    c += cadeau(5, 0.6, 5, 3.4, 5, "c_blue", "sand", "cadeau_3")
    c += cadeau(11, 1.6, 3.6, 5, 3.6, "c_purple", "gold", "cadeau_4")
    return c


def bouclier_mural():
    c = [B((3, 5, 14.8), (13, 15, 16), "c_red", name="ecu"), B((4, 2.6, 14.8), (12, 5, 16), "c_red", name="ecu_bas"),
         B((5.6, 1, 14.8), (10.4, 2.6, 16), "c_red", name="ecu_pointe"),
         B((2.6, 14.4, 14.6), (13.4, 15.6, 16), "gold", name="chef"),
         B((7.3, 2, 14.5), (8.7, 14.4, 14.8), "gold", name="pal"), B((3.4, 8.4, 14.52), (12.6, 9.8, 14.78), "gold", name="fasce"),
         B((7, 8.1, 14.2), (9, 10.1, 14.5), "gold_dark", name="umbo"),
         # deux épées croisées derrière l'écu
         B((7.5, -3, 15.3), (8.5, 21, 15.9), "silver", rot=("z", 45, [8, 9, 15.6]), name="epee_1"),
         B((7.5, -3, 15.35), (8.5, 21, 15.85), "silver", rot=("z", -45, [8, 9, 15.6]), name="epee_2"),
         B((6, 18.4, 15.2), (10, 19.4, 16), "gold", rot=("z", 45, [8, 9, 15.6]), name="garde_1"),
         B((6, 18.4, 15.25), (10, 19.4, 15.95), "gold", rot=("z", -45, [8, 9, 15.6]), name="garde_2")]
    return c


# ============================================================================================
#  Briques des décors de village, d'extérieur et de donjon
# ============================================================================================

def bocal(cx, cz, y, mat, r=1.6, h=4.6, name="bocal", lid="oak_light", mix=None):
    """Bocal plein (bonbons, conserves) : contenu coloré, épaule de verre, couvercle. mix : bonbons d'autres couleurs."""
    c = [B((cx - r, y, cz - r), (cx + r, y + h * 0.72, cz + r), mat, name=name + "_contenu"),
         B((cx - r - 0.15, y + h * 0.72, cz - r - 0.15), (cx + r + 0.15, y + h, cz + r + 0.15), "glass", name=name + "_verre"),
         B((cx - r * 0.75, y + h, cz - r * 0.75), (cx + r * 0.75, y + h + 0.7, cz + r * 0.75), lid, name=name + "_couvercle")]
    if mix:
        s = r * 0.42
        for i, (dx, dy) in enumerate(((-0.6, 0.12), (0.25, 0.3), (-0.2, 0.5))):
            c.append(B((cx + dx * r, y + dy * h, cz - r - 0.12), (cx + dx * r + s, y + dy * h + s, cz - r), mix[i % len(mix)],
                       name=f"{name}_bonbon_{i}"))
    return c


def rayonnage(top=30.5, levels=4, wood="oak_dark", shelf="oak"):
    """Étagère d'une case, dos au mur : rend les cubes du bâti et la hauteur de chaque tablette."""
    c = [B((0, 0, 6), (1.2, top, 16), wood, name="montant_g"), B((14.8, 0, 6), (16, top, 16), wood, name="montant_d"),
         B((1.2, 0, 15), (14.8, top, 16), "ebony", name="fond"), B((0, top, 5.5), (16, top + 1.5, 16), shelf, name="dessus"),
         B((1.2, 0, 6.2), (14.8, 1.4, 15), wood, name="plinthe")]
    step = (top - 1.4) / levels
    ys = [1.4 + i * step for i in range(levels)]
    for i, y in enumerate(ys[1:], 1):
        c.append(B((1.2, y - 0.9, 6.3), (14.8, y, 15), shelf, name=f"tablette_{i}"))
    return c, ys


def roue_x(x0, x1, cy, cz, R, mat="oak_dark", name="roue"):
    """Roue dans un plan (y, z), épaisse de x0 à x1, de rayon R : un carré, le même tourné de 45°, et le moyeu."""
    h = R / math.sqrt(2)
    return [B((x0, cy - h, cz - h), (x1, cy + h, cz + h), mat, name=name),
            B((x0 + 0.05, cy - h, cz - h), (x1 - 0.05, cy + h, cz + h), mat, rot=("x", 45, [(x0 + x1) / 2, cy, cz]), name=name + "_45"),
            B((x0 - 0.3, cy - 0.8, cz - 0.8), (x1 + 0.3, cy + 0.8, cz + 0.8), "iron_dark", name=name + "_moyeu")]


def roue_z(z0, z1, cx, cy, R, mat="oak_dark", name="roue", rayons=None):
    """La même roue dans un plan (x, y), épaisse de z0 à z1. rayons : matériau de huit rayons apparents sur les deux faces."""
    h = R / math.sqrt(2)
    c = [B((cx - h, cy - h, z0), (cx + h, cy + h, z1), mat, name=name),
         B((cx - h, cy - h, z0 + 0.05), (cx + h, cy + h, z1 - 0.05), mat, rot=("z", 45, [cx, cy, (z0 + z1) / 2]), name=name + "_45"),
         B((cx - 0.8, cy - 0.8, z0 - 0.3), (cx + 0.8, cy + 0.8, z1 + 0.3), "iron_dark", name=name + "_moyeu")]
    if rayons:
        c += [B((cx - 0.45, cy - h + 0.3, z0 - 0.12), (cx + 0.45, cy + h - 0.3, z1 + 0.12), rayons, name=name + "_rayon_v"),
              B((cx - h + 0.3, cy - 0.45, z0 - 0.1), (cx + h - 0.3, cy + 0.45, z1 + 0.1), rayons, name=name + "_rayon_h"),
              B((cx - 0.45, cy - h + 0.3, z0 - 0.08), (cx + 0.45, cy + h - 0.3, z1 + 0.08), rayons, rot=("z", 45, [cx, cy, (z0 + z1) / 2]), name=name + "_rayon_a"),
              B((cx - 0.45, cy - h + 0.3, z0 - 0.06), (cx + 0.45, cy + h - 0.3, z1 + 0.06), rayons, rot=("z", -45, [cx, cy, (z0 + z1) / 2]), name=name + "_rayon_b")]
    return c


def chaine(cx, cz, y_top, n, mat="iron_dark", name="chaine"):
    """Chaîne qui pend : n maillons alternés à partir de y_top. Le bas est à y_top - 2.5 * (n - 1) - 3."""
    out = []
    for i in range(n):
        a, b = (0.9, 0.35) if i % 2 == 0 else (0.35, 0.9)
        y = y_top - 2.5 * i
        out.append(B((cx - a, y - 3, cz - b), (cx + a, y, cz + b), mat, name=f"{name}_{i}"))
    return out


def valise(x0, y0, z0, w, h, d, mat, name, strap="leather", rot=None):
    """Valise ou malle couchée : caisse, deux sangles qui en font le tour, poignée devant."""
    x1, y1, z1 = x0 + w, y0 + h, z0 + d
    cx = (x0 + x1) / 2
    return [B((x0, y0, z0), (x1, y1, z1), mat, rot=rot, name=name),
            B((x0 + w * 0.2 - 0.5, y0 + 0.02, z0 - 0.15), (x0 + w * 0.2 + 0.5, y1 + 0.15, z1 + 0.15), strap, rot=rot, name=name + "_sangle_g"),
            B((x1 - w * 0.2 - 0.5, y0 + 0.02, z0 - 0.15), (x1 - w * 0.2 + 0.5, y1 + 0.15, z1 + 0.15), strap, rot=rot, name=name + "_sangle_d"),
            B((cx - 1.3, y0 + h * 0.5 - 0.5, z0 - 0.6), (cx + 1.3, y0 + h * 0.5 + 0.5, z0), "gold_dark", rot=rot, name=name + "_poignee")]


def os_long(x0, z0, l, name, rot=None, y=0.0):
    """Os long couché le long de x, avec ses deux têtes."""
    return [B((x0, y + 0.2, z0), (x0 + l, y + 1.1, z0 + 0.9), "bone", rot=rot, name=name),
            B((x0 - 0.6, y, z0 - 0.4), (x0 + 0.6, y + 1.4, z0 + 1.3), "bone", rot=rot, name=name + "_a"),
            B((x0 + l - 0.6, y, z0 - 0.4), (x0 + l + 0.6, y + 1.4, z0 + 1.3), "bone", rot=rot, name=name + "_b")]


def tete_de_mort(x0, y0, z0, s=1.0, name="crane", rot=None):
    """Crâne qui regarde vers -z : boîte crânienne, mâchoire, orbites, nez et dents."""
    w = 5 * s
    return [B((x0, y0 + 1.6 * s, z0), (x0 + w, y0 + 6 * s, z0 + 5.4 * s), "bone", rot=rot, name=name),
            B((x0 + 0.7 * s, y0, z0), (x0 + w - 0.7 * s, y0 + 1.6 * s, z0 + 3.6 * s), "bone", rot=rot, name=name + "_machoire"),
            B((x0 + 0.7 * s, y0 + 3 * s, z0 - 0.14), (x0 + 2.1 * s, y0 + 4.6 * s, z0), "black", rot=rot, name=name + "_orbite_g"),
            B((x0 + w - 2.1 * s, y0 + 3 * s, z0 - 0.14), (x0 + w - 0.7 * s, y0 + 4.6 * s, z0), "black", rot=rot, name=name + "_orbite_d"),
            B((x0 + w / 2 - 0.4 * s, y0 + 1.9 * s, z0 - 0.14), (x0 + w / 2 + 0.4 * s, y0 + 2.9 * s, z0), "black", rot=rot, name=name + "_nez"),
            B((x0 + 1.1 * s, y0 + 0.5 * s, z0 - 0.14), (x0 + w - 1.1 * s, y0 + 1.2 * s, z0), "black", rot=rot, name=name + "_dents")]


# ============================================================================================
#  Maison et boutiques
# ============================================================================================

def fourneau():
    """Cuisinière en fonte : foyer rougeoyant derrière sa grille, marmite et bouilloire, tuyau contre le mur."""
    c = legs4(1.4, 14.6, 3.4, 15.2, 0, 2, 2, "iron_dark")
    c += [B((1, 2, 3), (15, 12, 15.5), "iron_dark", name="corps"),
          B((0.4, 12, 2.4), (15.6, 13.4, 16), "iron", name="plaque"),
          B((2.2, 3.6, 2.8), (9, 9.6, 3), "black", name="foyer"),
          B((2.7, 4.1, 2.6), (8.5, 6.4, 2.8), "ember", name="braises"),
          B((3.3, 6.4, 2.6), (5, 8.2, 2.8), "fire", name="flamme_1"), B((5.6, 6.4, 2.6), (7.9, 9, 2.8), "fire_core", name="flamme_2"),
          B((1.8, 9.6, 2.5), (9.4, 10.3, 3), "iron", name="grille_haut"), B((1.8, 2.9, 2.5), (9.4, 3.6, 3), "iron", name="grille_bas"),
          B((10.6, 3.4, 2.6), (14.2, 10, 3), "iron", name="porte_four"), B((11.2, 8.6, 2.2), (13.6, 9.2, 2.6), "gold_dark", name="poignee"),
          B((10.2, 13.4, 4.4), (14.2, 13.7, 8.4), "iron_dark", name="rond"),
          B((10.9, 13.7, 5.1), (13.5, 16.2, 7.7), "iron", name="bouilloire"), B((11.6, 16.2, 5.8), (12.8, 16.9, 7), "iron_dark", name="bouilloire_couvercle"),
          B((9.7, 14.8, 6), (10.9, 15.6, 6.8), "iron", name="bec"),
          B((10, 13.4, 10.8), (13.6, 32, 14.4), "iron_dark", name="tuyau"), B((9.6, 22, 10.4), (14, 23.2, 14.8), "iron", name="collier")]
    for i, x in enumerate((3.6, 5.4, 7.2)):
        c.append(B((x, 3.6, 2.4), (x + 0.5, 9.6, 2.6), "iron", name=f"barreau_{i}"))
    c += octo(5.4, 8.6, 3.2, 13.4, 18, "copper", "marmite") + octo(5.4, 8.6, 3.6, 18, 18.9, "copper", "marmite_bord")
    c += [B((2.9, 18.6, 6.1), (7.9, 19.1, 11.1), "pumpkin", name="soupe"),
          B((6.9, 18.9, 8), (7.7, 23, 8.8), "oak", rot=("z", -22.5, [7.3, 18.9, 8.4]), name="louche")]
    return c


def plan_travail():
    """Plan de travail de cuisine garni : planche et miche entamée, couteau, bol de baies, fromage, cruche, rouleau."""
    c = [B((0.5, 1.5, 2), (31.5, 13.6, 16), "oak_dark", name="meuble"), B((0, 13.6, 1), (32, 15.4, 16), "oak_light", name="plan"),
         B((1, 0, 2.6), (31, 1.5, 16), "ebony", name="plinthe")]
    for i, x in enumerate((1.6, 11.7, 21.8)):
        c += [B((x, 2.6, 1.6), (x + 8.6, 8.8, 2), "oak", name=f"porte_{i}"), B((x, 9.6, 1.6), (x + 8.6, 12.8, 2), "oak", name=f"tiroir_{i}"),
              B((x + 3.7, 10.8, 1.2), (x + 4.9, 11.6, 1.6), "gold", name=f"bouton_tiroir_{i}"),
              B((x + 7, 5.2, 1.2), (x + 7.8, 6.4, 1.6), "gold", name=f"bouton_porte_{i}")]
    c += [B((2.5, 15.4, 4), (12.5, 16.1, 11), "oak", name="planche"),
          B((3.6, 16.1, 5.4), (9, 18.6, 9.2), "oak_light", name="miche"), B((4.2, 18.6, 6), (8.4, 19, 8.6), "oak", name="croute"),
          B((9, 16.1, 5.8), (9.8, 18.2, 8.8), "c_cream", name="mie"),
          B((10.6, 16.1, 4.8), (11.2, 16.3, 8.4), "silver", name="lame"), B((10.4, 16.1, 8.4), (11.4, 16.7, 10.6), "ebony", name="manche"),
          B((21.5, 15.4, 3.6), (25.5, 17.2, 6.6), "c_yellow", name="fromage"), B((22.3, 17.2, 4.2), (24.7, 17.5, 6), "c_yellow_dark", name="fromage_croute"),
          B((19.5, 15.4, 11.2), (28, 16.6, 12.4), "wood_pale", name="rouleau"), B((18.4, 15.7, 11.5), (19.5, 16.3, 12.1), "oak_dark", name="rouleau_g"),
          B((28, 15.7, 11.5), (29.1, 16.3, 12.1), "oak_dark", name="rouleau_d"),
          B((13.6, 15.4, 11), (17, 16.2, 11.9), "pumpkin", name="carotte_1"), B((13.2, 15.4, 12.4), (16.4, 16.2, 13.3), "pumpkin", name="carotte_2"),
          B((17, 15.5, 11.1), (18.2, 16.1, 11.8), "leaf", name="fane_1"), B((16.4, 15.5, 12.5), (17.6, 16.1, 13.2), "leaf", name="fane_2"),
          B((14.6, 17.2, 4.6), (18.4, 17.7, 8.4), "potion_red", name="baies"),
          B((27.6, 19, 5.1), (29.4, 20.4, 6.9), "copper", name="cruche_col"), B((30.4, 16.6, 5.6), (31, 19, 6.4), "copper", name="cruche_anse")]
    c += octo(16.5, 6.5, 2.5, 15.4, 17.4, "c_cream", "bol") + octo(28.5, 6, 1.9, 15.4, 19, "copper", "cruche")
    return c


def garde_manger():
    """Étagère à provisions : cagette de pommes et sac, fromages, bocaux, miche et jambon pendu."""
    c, (y0, y1, y2, y3) = rayonnage()
    c += [B((1.8, y0, 7.6), (8, y0 + 4.2, 14), "oak_light", name="cagette"), B((1.6, y0 + 2.8, 7.4), (8.2, y0 + 3.5, 14.2), "oak_dark", name="cagette_latte"),
          B((2.4, y0 + 4.2, 8.2), (4.6, y0 + 5.4, 10.4), "potion_red", name="pomme_1"), B((5, y0 + 4.2, 9), (7.2, y0 + 5.2, 11.2), "leaf_light", name="pomme_2"),
          B((2.8, y0 + 4.2, 11.2), (5, y0 + 5.3, 13.4), "potion_red", name="pomme_3"),
          B((10.5, y0 + 4.6, 10.1), (12.3, y0 + 5.8, 11.9), "c_cream", name="sac_col"), B((10.2, y0 + 4.3, 9.8), (12.6, y0 + 4.9, 12.2), "rope", name="sac_lien"),
          B((10, y1, 8.4), (13.8, y1 + 2.4, 12), "c_yellow", name="part_fromage"),
          B((2, y3, 8), (7.6, y3 + 2.8, 13), "oak_light", name="miche"), B((2.8, y3 + 2.8, 8.8), (6.8, y3 + 3.3, 12.2), "oak", name="croute"),
          B((9.6, y3 + 1.2, 8.6), (13.4, y3 + 5.6, 12.2), "ham", name="jambon"), B((10.3, y3 + 0.4, 9.3), (12.7, y3 + 1.2, 11.5), "c_cream", name="jambon_gras"),
          B((11, y3 + 5.6, 9.9), (12, y3 + 6.3, 10.9), "bone", name="jambon_os"), B((11.3, y3 + 6.3, 10.2), (11.7, 30.5, 10.6), "rope", name="ficelle")]
    c += octo(11.4, 11, 2.4, y0, y0 + 4.6, "c_cream", "sac")
    c += octo(5.2, 10.8, 3, y1, y1 + 2.6, "c_yellow", "meule") + octo(5.2, 10.8, 2.2, y1 + 2.6, y1 + 4.6, "c_yellow_dark", "meule_haut")
    c += bocal(3.8, 10.5, y2, "potion_red", 1.6, 4.8, "bocal_1") + bocal(8, 11.5, y2, "leaf_light", 1.7, 5.2, "bocal_2", "c_red")
    c += bocal(12.2, 10.5, y2, "pumpkin", 1.6, 4.4, "bocal_3")
    return c


def baquet():
    """Baquet de lessive : cuve de bois cerclée pleine d'eau, planche à laver, linge."""
    r = ("x", 22.5, [8, 4, 10.2])
    c = octo(8, 8, 6.2, 0, 7, "oak", "cuve")
    c += octo(8, 8, 6.5, 1.2, 2.3, "iron_dark", "cercle_bas") + octo(8, 8, 6.5, 4.8, 5.9, "iron_dark", "cercle_haut")
    c += octo(8, 8, 5.2, 6.4, 7.25, "water", "eau")
    c += [B((0.9, 7, 6.9), (2.3, 9.6, 9.1), "oak", name="oreille_g"), B((13.7, 7, 6.9), (15.1, 9.6, 9.1), "oak", name="oreille_d"),
          B((0.8, 7.9, 7.5), (2.4, 8.9, 8.5), "black", name="jour_g"), B((13.6, 7.9, 7.5), (15.2, 8.9, 8.5), "black", name="jour_d"),
          B((4.8, 4, 9.6), (11.2, 16, 10.8), "oak_light", rot=r, name="planche"),
          B((5.6, 7.4, 9.4), (10.4, 13.4, 9.6), "silver", rot=r, name="tole"),
          B((4.6, 14.4, 9.3), (11.4, 15.2, 9.6), "oak_dark", rot=r, name="traverse"),
          B((3.2, 7.25, 3.6), (7.4, 7.9, 6.6), "c_white", name="linge"),
          B((9.4, 7, 1.4), (12.6, 7.6, 4.4), "c_blue", name="linge_bord"), B((9.4, 3.4, 1), (12.6, 7.6, 1.4), "c_blue", name="linge_pend")]
    return c


def seau():
    """Seau de bois cerclé, plein d'eau."""
    c = octo(8, 8, 3, 0, 6.6, "oak", "douves")
    c += octo(8, 8, 3.25, 1, 1.9, "iron_dark", "cercle_bas") + octo(8, 8, 3.25, 4.6, 5.5, "iron_dark", "cercle_haut")
    c += octo(8, 8, 2.3, 6, 6.85, "water", "eau")
    c += [B((4.3, 5.6, 7.5), (4.9, 10.4, 8.5), "iron_dark", name="anse_g"), B((11.1, 5.6, 7.5), (11.7, 10.4, 8.5), "iron_dark", name="anse_d"),
          B((4.3, 10.4, 7.5), (11.7, 11, 8.5), "iron_dark", name="anse"), B((6.6, 10.1, 7.2), (9.4, 11.3, 8.8), "oak_light", name="poignee")]
    return c


def baignoire():
    """Baignoire-cuve de deux cases : douves de bois cerclées de cuivre, pieds griffus, dosseret, robinet et mousse."""
    c = [B((1, 2, 2.6), (31, 10, 13.4), "oak", name="cuve"), B((0.4, 10, 2), (31.6, 11.2, 14), "copper", name="rebord"),
         B((2.2, 10.6, 3.8), (26.6, 11.45, 12.2), "water", name="eau"),
         B((26.6, 11.2, 2.6), (31, 16, 13.4), "oak", name="dosseret"), B((26.2, 16, 2.2), (31.4, 17, 13.8), "copper", name="dosseret_rebord"),
         B((1.6, 11.2, 7.2), (3, 14.4, 8.8), "gold", name="robinet"), B((3, 13.4, 7.5), (5.6, 14.2, 8.5), "gold", name="bec"),
         B((1.2, 14.4, 6.4), (3.4, 15, 9.6), "gold_dark", name="croisillon"),
         B((8, 11.45, 5), (12, 12.4, 8.4), "c_white", name="mousse_1"), B((11, 11.45, 8.4), (14.6, 12, 11), "c_white", name="mousse_2"),
         B((17, 11.45, 5.4), (20, 12.2, 8), "c_white", name="mousse_3"), B((9.4, 12.4, 5.8), (11, 13, 7.2), "c_white", name="mousse_4"),
         B((21, 11.45, 8.6), (23.4, 11.9, 10.8), "c_white", name="mousse_5")]
    for i, x in enumerate((5.4, 14.4, 23.4)):
        c.append(B((x, 1.9, 2.3), (x + 1.4, 10, 13.7), "copper", name=f"cercle_{i}"))
    c += legs4(2, 30, 3.2, 12.8, 0, 2, 2.4, "gold_dark", "griffe")
    return c


def porte_manteau():
    """Portemanteau sur pied : cape noire, écharpe rayée, chapeau pointu coiffant le mât."""
    c = octo(8, 8, 3.6, 0, 1.4, "oak_dark", "pied")
    c += [B((7.2, 1.4, 7.2), (8.8, 27, 8.8), "oak", name="mat"), B((6.6, 2.4, 6.6), (9.4, 3.6, 9.4), "oak_dark", name="noeud"),
          B((3.6, 23.6, 7.5), (12.4, 24.6, 8.5), "oak_dark", name="patere_x"), B((7.5, 23.65, 3.6), (8.5, 24.55, 12.4), "oak_dark", name="patere_z"),
          B((11.8, 24.6, 7.4), (12.8, 26, 8.6), "gold", name="crochet_d"), B((7.4, 24.55, 3.2), (8.6, 26, 4.2), "gold", name="crochet_av"),
          B((7.4, 24.55, 11.8), (8.6, 26, 12.8), "gold", name="crochet_ar"),
          B((9.4, 6, 5.6), (13, 24.4, 10.4), "c_black", name="cape"), B((9.2, 22.4, 5.4), (13.2, 24.8, 10.6), "c_purple", name="col"),
          B((13, 7, 6.2), (13.3, 22, 9.8), "c_purple", name="doublure"), B((10.6, 21, 5.3), (11.8, 22.2, 5.6), "gold", name="fermoir"),
          B((3, 11, 7), (4.6, 25.2, 9), "c_red", name="echarpe"), B((2.9, 9.4, 6.9), (4.7, 11, 9.1), "gold", name="echarpe_frange"),
          B((5.6, 27.8, 5.6), (10.4, 29.6, 10.4), "c_black", name="chapeau"), B((6.6, 29.6, 6.6), (9.4, 31, 9.4), "c_black", name="chapeau_haut"),
          B((7.4, 31, 7.4), (8.6, 32, 8.6), "c_black", name="chapeau_pointe"), B((5.5, 27.8, 5.5), (10.5, 28.5, 10.5), "c_purple", name="ruban")]
    for i, y in enumerate((13.5, 17.5, 21.5)):
        c.append(B((2.9, y, 6.9), (4.7, y + 1.6, 9.1), "gold", name=f"echarpe_raie_{i}"))
    c += octo(8, 8, 3.6, 27, 27.8, "c_black", "chapeau_bord")
    return c


def panier():
    """Panier d'osier à anse, pommes et pain sur un torchon."""
    return [B((3, 0, 4.4), (13, 5.2, 11.6), "wicker", name="corbeille"),
            B((2.7, 1.1, 4.1), (13.3, 1.9, 11.9), "wicker_dark", name="tresse_1"), B((2.7, 3, 4.1), (13.3, 3.8, 11.9), "wicker_dark", name="tresse_2"),
            B((2.5, 5.2, 3.9), (13.5, 6, 12.1), "wicker_dark", name="bord"),
            B((7.3, 6, 3.9), (8.7, 11, 4.7), "wicker", name="anse_av"), B((7.3, 6, 11.3), (8.7, 11, 12.1), "wicker", name="anse_ar"),
            B((7.3, 11, 3.9), (8.7, 11.8, 12.1), "wicker", name="anse"),
            B((3.4, 5.6, 5), (12.6, 6.3, 11), "c_white", name="torchon"),
            B((3.8, 6.3, 5.4), (6.4, 8.6, 8), "potion_red", name="pomme_1"), B((4.8, 6.3, 8.2), (7, 8.2, 10.4), "leaf_light", name="pomme_2"),
            B((6.6, 6.3, 5.2), (8.4, 7.9, 7), "potion_red", name="pomme_3"), B((4.9, 8.6, 6.5), (5.3, 9.3, 6.9), "leaf_dark", name="queue"),
            B((9.2, 6.3, 5.4), (12.2, 8.3, 10.6), "oak_light", name="pain"), B((9.7, 8.3, 6), (11.7, 8.7, 10), "oak", name="croute")]


def comptoir():
    """Comptoir de boutique de deux cases : balance à plateaux, caisse enregistreuse, quelques pièces."""
    c = [B((0.5, 1.4, 3.4), (31.5, 13.6, 13), "oak_dark", name="caisse"), B((0, 13.6, 2), (32, 15.2, 14), "oak", name="plateau"),
         B((0, 0, 3), (32, 1.4, 13.2), "ebony", name="plinthe")]
    for i, x in enumerate((1.6, 11.7, 21.8)):
        c += [B((x, 2.6, 3), (x + 8.6, 12.4, 3.4), "oak", name=f"panneau_{i}"), B((x + 1.4, 4, 2.7), (x + 7.2, 11, 3), "oak_light", name=f"caisson_{i}")]
    c += [  # balance
          B((4.5, 15.2, 6.5), (9.5, 16, 9.5), "gold_dark", name="balance_socle"), B((6.6, 16, 7.6), (7.4, 20.4, 8.4), "gold", name="balance_colonne"),
          B((2.5, 20.4, 7.7), (11.5, 21, 8.3), "gold", name="fleau"), B((6.5, 21, 7.5), (7.5, 21.8, 8.5), "gold_dark", name="balance_pommeau"),
          B((2.9, 18, 7.9), (3.1, 20.4, 8.1), "gold_dark", name="fil_g"), B((1.4, 17.4, 6.4), (4.6, 18, 9.6), "gold_dark", name="plateau_g"),
          B((10.9, 17.2, 7.9), (11.1, 20.4, 8.1), "gold_dark", name="fil_d"), B((9.4, 16.6, 6.4), (12.6, 17.2, 9.6), "gold_dark", name="plateau_d"),
          B((2.2, 18, 7.2), (3.8, 19, 8.8), "c_cream", name="sachet"),
          B((10.2, 17.2, 7.2), (11.4, 18.4, 8.4), "iron_dark", name="poids_1"), B((11.4, 17.2, 7.9), (12.2, 17.9, 8.7), "iron_dark", name="poids_2"),
          # caisse enregistreuse
          B((20.5, 15.2, 5), (28, 18.6, 11.5), "copper", name="caisse_enr"), B((21.2, 18.6, 7.6), (27.3, 22, 11.4), "copper", name="caisse_haut"),
          B((21.8, 18.6, 5.6), (26.7, 19, 7.4), "c_cream", name="touches"), B((22, 19.6, 7.3), (26.5, 21.2, 7.6), "c_cream", name="affichage"),
          B((21, 15.6, 4.6), (27.5, 17.2, 5), "gold_dark", name="tiroir_caisse"), B((23.8, 16.1, 4.3), (24.7, 16.7, 4.6), "gold", name="tiroir_bouton"),
          B((28, 17, 8), (29.4, 17.8, 8.8), "iron", name="manivelle"), B((29.4, 17, 8), (30, 20, 8.8), "iron", name="manivelle_bras"),
          B((29.1, 20, 7.7), (30.3, 21.2, 9.1), "ebony", name="manivelle_pommeau"),
          B((14, 15.2, 5), (15.6, 15.6, 6.6), "gold", name="piece"), B((16, 15.2, 6.4), (17.4, 16.4, 7.8), "gold", name="pile_pieces")]
    return c


CANDIES = ["potion_red", "c_yellow", "lime", "pink", "c_blue", "pumpkin", "potion_violet", "turquoise", "c_white"]


def presentoir_bonbons():
    """Étagère de confiserie : bandeau rayé, trois rangs de bocaux multicolores, gros bocaux et boîte en bas."""
    c, ys = rayonnage()
    for i in range(4):                                         # bandeau rayé sous la corniche
        c.append(B((i * 4, 28.4, 5.6), (i * 4 + 4, 30.5, 6), "c_red" if i % 2 == 0 else "c_white", name=f"bandeau_{i}"))
    for i, y in enumerate(ys[1:]):
        for j, x in enumerate((3.6, 8, 12.4)):
            c += bocal(x, 11.4 - (j % 2) * 0.8, y, CANDIES[(i * 3 + j * 2) % len(CANDIES)], 1.55, 4.2 + ((i + j) % 3) * 0.5, f"bocal_{i}_{j}",
                       "c_red" if (i + j) % 2 else "gold_dark")
    y = ys[0]
    c += bocal(4.4, 10.6, y, "pink", 2.2, 5.4, "gros_bocal_1", "gold_dark", mix=["c_white", "potion_red"])
    c += bocal(11.4, 10.8, y, "lime", 2.0, 4.8, "gros_bocal_2", "c_red", mix=["c_yellow", "turquoise"])
    c += [B((7, y, 7), (9, y + 3.6, 7.6), "c_white", name="sucette_baton"), B((6.4, y + 3.6, 6.8), (9.6, y + 5.6, 7.8), "potion_red", name="sucette")]
    return c


def bocaux_bonbons():
    """Trois bocaux de bonbons à poser sur un comptoir."""
    c = bocal(4.4, 9.4, 0, "potion_red", 2.4, 8.4, "bocal_1", "gold_dark", mix=["c_white", "pink"])
    c += bocal(11.2, 10, 0, "lime", 2.3, 7, "bocal_2", "c_red", mix=["c_yellow", "turquoise"])
    c += bocal(8, 4.2, 0, "c_yellow", 2.0, 5.4, "bocal_3", "c_purple", mix=["pumpkin", "potion_violet"])
    c += [B((3.8, 9.1, 8.8), (5, 9.7, 10), "gold", name="bouton_1"), B((10.6, 7.7, 9.4), (11.8, 8.3, 10.6), "gold", name="bouton_2"),
          B((7.4, 6.1, 3.6), (8.6, 6.7, 4.8), "gold", name="bouton_3"),
          B((12.6, 0, 3), (14.2, 1.2, 4.6), "pink", name="bonbon_1"), B((13.6, 0, 5.4), (15, 1, 6.8), "turquoise", name="bonbon_2")]
    return c


def fusee(cx, cz, y, h, mat, name):
    """Fusée de feu d'artifice debout sur sa baguette."""
    return [B((cx - 0.15, y, cz - 0.15), (cx + 0.15, y + 1.4, cz + 0.15), "oak_light", name=name + "_baguette"),
            B((cx - 0.8, y + 1.4, cz - 0.8), (cx + 0.8, y + h, cz + 0.8), mat, name=name),
            B((cx - 0.5, y + h, cz - 0.5), (cx + 0.5, y + h + 1, cz + 0.5), "gold", name=name + "_coiffe")]


def etagere_farces():
    """Étagère de farces et attrapes : boîte à surprises, fusées, diable à ressort, bombabouses, philtre, baguettes farceuses."""
    c, (y0, y1, y2, y3) = rayonnage()
    c += [B((2, y0, 8), (8, y0 + 4.8, 14), "c_purple", name="boite_surprise"), B((1.9, y0 + 1.9, 7.9), (8.1, y0 + 2.9, 14.1), "gold", name="boite_ruban"),
          B((4.2, y0 + 3.2, 7.76), (5.8, y0 + 4.4, 7.9), "sand", name="boite_etoile"),
          # diable à ressort
          B((2.2, y1, 8.6), (6.8, y1 + 2.4, 13.2), "c_blue", name="diable_boite"), B((2.2, y1 + 2.4, 13.2), (6.8, y1 + 5.6, 13.7), "c_blue_dark", name="diable_couvercle"),
          B((4, y1 + 2.4, 10.4), (5, y1 + 3.6, 11.4), "silver", name="diable_ressort"),
          B((3.3, y1 + 3.6, 9.7), (5.7, y1 + 5.4, 12.1), "c_red", name="diable_tete"),
          B((3.8, y1 + 4.4, 9.56), (4.3, y1 + 4.9, 9.7), "c_white", name="diable_oeil_g"), B((4.7, y1 + 4.4, 9.56), (5.2, y1 + 4.9, 9.7), "c_white", name="diable_oeil_d"),
          B((3.9, y1 + 5.4, 10.3), (5.1, y1 + 6.2, 11.5), "c_yellow", name="diable_chapeau"),
          B((8.4, y1, 8.6), (13.6, y1 + 2.2, 13.4), "pumpkin", name="boite_1"), B((9.2, y1 + 2.2, 9.2), (13, y1 + 4.2, 12.8), "lime", name="boite_2"),
          B((10.6, y1 + 2.2, 9.06), (11.6, y1 + 4.2, 9.2), "c_white", name="boite_2_ruban"),
          # bombabouses et boîte jaune
          B((2.4, y2, 9), (4.8, y2 + 2.4, 11.4), "c_black", name="bombe_1"), B((5.2, y2, 10.6), (7.2, y2 + 2, 12.6), "c_black", name="bombe_2"),
          B((3.4, y2 + 2.4, 10), (3.8, y2 + 3.2, 10.4), "sand", name="meche_1"), B((6, y2 + 2, 11.4), (6.4, y2 + 2.7, 11.8), "sand", name="meche_2"),
          B((12.2, y2, 8.4), (14.2, y2 + 3.4, 12), "c_yellow", name="boite_jaune"), B((12.6, y2 + 1, 8.26), (13.8, y2 + 2.4, 8.4), "c_red", name="boite_jaune_motif"),
          # pot de baguettes farceuses
          B((2.4, y3, 9), (6, y3 + 2.2, 12.6), "oak_dark", name="pot"),
          B((3, y3 + 2.2, 9.8), (3.4, y3 + 5, 10.2), "wood_pale", name="baguette_1"), B((4.2, y3 + 2.2, 11), (4.6, y3 + 5.6, 11.4), "wood_pale", name="baguette_2"),
          B((5, y3 + 2.2, 9.8), (5.4, y3 + 4.6, 10.2), "wood_pale", name="baguette_3"),
          B((3.9, y3 + 5.6, 10.7), (4.9, y3 + 6.4, 11.7), "sand", name="etoile"),
          B((7.4, y3, 9), (10, y3 + 3, 13), "c_green", name="boite_verte"), B((7.3, y3 + 1.1, 8.9), (10.1, y3 + 1.9, 13.1), "c_white", name="boite_verte_ruban")]
    c += fusee(10, 10, y0, 4.6, "c_red", "fusee_1") + fusee(12.4, 11.6, y0, 4, "c_blue", "fusee_2") + fusee(12.2, 8.8, y0, 3.6, "c_green", "fusee_3")
    c += fusee(12.4, 10.6, y3, 4.8, "c_purple", "fusee_4")
    c += bocal(9.8, 10.6, y2, "pink", 1.6, 4.8, "philtre", "gold")
    return c


def chope(cx, cz, name, side=1):
    """Chope de bois cerclée, mousse qui déborde ; side : côté de l'anse (+1 vers +x, -1 vers -x)."""
    c = octo(cx, cz, 2.1, 0, 5, "oak", name)
    c += octo(cx, cz, 2.3, 0.6, 1.3, "iron_dark", name + "_cercle_bas") + octo(cx, cz, 2.3, 3.7, 4.4, "iron_dark", name + "_cercle_haut")
    c += octo(cx, cz, 1.9, 4.6, 5.9, "c_white", name + "_mousse")
    xa, xb = (cx + 2.1, cx + 3.9) if side > 0 else (cx - 3.9, cx - 2.1)
    xc, xd = (cx + 2.1, cx + 3.2) if side > 0 else (cx - 3.2, cx - 2.1)
    c += [B((cx - 1.2, 5.9, cz - 1), (cx + 0.8, 6.6, cz + 1), "c_white", name=name + "_mousse_haut"),
          B((cx - 1, 3, cz - 2.5), (cx + 0.2, 5.6, cz - 2.1), "c_white", name=name + "_coulure"),
          B((xa, 1.2, cz - 0.5), (xb, 4.3, cz + 0.5), "oak_dark", name=name + "_anse"),
          B((xc, 1.9, cz - 0.55), (xd, 3.7, cz + 0.55), "black", name=name + "_anse_jour")]
    return c


def chopes():
    """Deux chopes de Bièraubeurre mousseuses."""
    return chope(5.2, 6.4, "chope_1", -1) + chope(10.8, 10, "chope_2", 1)


def fut_biere():
    """Fût couché sur un chevalet en croix, robinet de cuivre et chope dessous."""
    c = shift([k for k in tonneau_couche() if not k["name"].startswith(("chantier", "cale", "robinet", "bec"))], dy=4.6)
    for i, z in enumerate((4.4, 10)):
        c += [B((7.2, -1.5, z), (8.8, 13.5, z + 1.6), "oak_dark", rot=("z", 45, [8, 6, z + 0.8]), name=f"croix_{i}_a"),
              B((7.2, -1.5, z + 0.05), (8.8, 13.5, z + 1.55), "oak_dark", rot=("z", -45, [8, 6, z + 0.8]), name=f"croix_{i}_b")]
    c += [B((7.2, 5.2, 6), (8.8, 6.8, 10), "oak_dark", name="entretoise"),
          B((2, 0, 3.6), (3.8, 1.5, 12.4), "oak_dark", name="patin_g"), B((12.2, 0, 3.6), (14, 1.5, 12.4), "oak_dark", name="patin_d"),
          B((7.3, 9.8, -0.7), (8.7, 11.2, 0.5), "copper", name="robinet"), B((7.6, 8.4, -0.6), (8.4, 9.8, 0.1), "copper", name="bec"),
          B((7.7, 11.2, -0.5), (8.3, 12.4, 0.1), "gold_dark", name="clef"),
          B((7.2, 19.2, 7.2), (8.8, 19.9, 8.8), "oak_light", name="bonde"),
          B((6.6, 0, -2), (9.4, 3.4, 0.8), "oak", name="chope"), B((6.9, 3.4, -1.7), (9.1, 4, 0.5), "c_white", name="chope_mousse"),
          B((9.4, 0.8, -1.1), (10.6, 2.8, -0.1), "oak_dark", name="chope_anse")]
    return c


def etabli_forgeron():
    """Établi de forge de deux cases : étau, marteau, pinces, fer rougi, petite enclume, outils pendus au panneau."""
    c = [B((0, 12, 1), (32, 15, 15), "oak", name="plateau"), B((3, 3, 3), (29, 4.4, 13), "oak_dark", name="tablette"),
         B((0, 15, 14), (32, 25, 15), "oak_dark", name="panneau")]
    c += legs4(1, 31, 2, 14, 0, 12, 3, "oak_dark")
    c += [B((2.5, 15, 1.4), (7.5, 16, 6), "iron_dark", name="etau_base"), B((3.4, 16, 3.6), (6.6, 19.6, 5.2), "iron", name="mors_fixe"),
          B((3.4, 16, 1.6), (6.6, 19.6, 2.8), "iron", name="mors_mobile"), B((4.6, 17, 0), (5.4, 17.8, 3.6), "silver_dark", name="vis"),
          B((2.6, 17.1, 0.1), (7.4, 17.7, 0.7), "iron_dark", name="levier"),
          B((11, 15, 4), (15, 17.2, 6.4), "iron", name="marteau"), B((12.4, 15.5, 6.4), (13.6, 16.7, 13), "oak_light", name="marteau_manche"),
          B((18, 15, 3), (18.9, 15.7, 12.5), "iron_dark", rot=("y", 22.5, [18.5, 15.3, 6]), name="pince_1"),
          B((18.1, 15.05, 3), (19, 15.65, 12.5), "iron_dark", rot=("y", -22.5, [18.5, 15.3, 6]), name="pince_2"),
          B((22.4, 15, 2.5), (23.8, 16, 8), "iron_dark", name="fer"), B((22.4, 15, 8), (23.8, 16, 12.4), "fire", name="fer_rougi"),
          B((22.5, 15.1, 12.4), (23.7, 15.9, 13.4), "fire_core", name="fer_pointe"),
          B((26.5, 15, 3.5), (30.5, 16.2, 9.5), "iron_dark", name="enclume_pied"), B((27.3, 16.2, 4.3), (29.7, 18, 8.7), "iron_dark", name="enclume_taille"),
          B((26, 18, 2.5), (31, 20.4, 10.5), "iron", name="enclume"), B((27.4, 18.6, 0.8), (29.6, 19.8, 2.5), "iron", name="bigorne"),
          # outils pendus
          B((4, 18, 13.6), (5, 22, 14), "iron", name="fer_cheval_g"), B((8, 18, 13.6), (9, 22, 14), "iron", name="fer_cheval_d"),
          B((4, 22, 13.6), (9, 23, 14), "iron", name="fer_cheval"),
          B((14, 16.5, 13.5), (15, 22, 14), "oak_light", name="masse_manche"), B((12.8, 22, 13.2), (16.2, 23.8, 14), "iron_dark", name="masse"),
          B((20, 16.4, 13.6), (20.6, 23.6, 14), "iron", name="tenaille_g"), B((21.2, 16.4, 13.6), (21.8, 23.6, 14), "iron", name="tenaille_d"),
          B((19.8, 20, 13.4), (22, 20.8, 13.6), "gold_dark", name="tenaille_rivet")]
    return c


def soufflet():
    """Grand soufflet de forge sur son bâti : tuyère de fer vers +x, plateau du dessus levé."""
    p = [12.4, 9, 8]
    r = ("z", -22.5, p)
    return [B((0.5, 0, 3.6), (15, 1.6, 5.2), "oak_dark", name="patin_av"), B((0.5, 0, 10.8), (15, 1.6, 12.4), "oak_dark", name="patin_ar"),
            B((2.6, 1.6, 3.8), (4.2, 8, 5.2), "oak_dark", name="pied_av_g"), B((10.4, 1.6, 3.8), (12, 8, 5.2), "oak_dark", name="pied_av_d"),
            B((2.6, 1.6, 10.8), (4.2, 8, 12.2), "oak_dark", name="pied_ar_g"), B((10.4, 1.6, 10.8), (12, 8, 12.2), "oak_dark", name="pied_ar_d"),
            B((2.2, 5, 5.2), (12.4, 8, 10.8), "oak_dark", name="traverse"),
            B((0.4, 8, 4.6), (12.4, 9, 11.4), "oak", name="plateau_bas"),
            B((1.4, 9, 5.2), (12.4, 10.6, 10.8), "leather", name="cuir_bas"),
            B((0.8, 5.5, 5.3), (12.2, 12.4, 10.7), "leather", rot=r, name="cuir_haut"),
            B((0.4, 12.4, 4.6), (12.4, 13.4, 11.4), "oak", rot=r, name="plateau_haut"),
            B((-1.8, 12.5, 7.2), (0.4, 13.3, 8.8), "oak_dark", rot=r, name="poignee"),
            B((1.4, 13.4, 5.2), (2.2, 13.7, 6), "gold", rot=r, name="clou_1"), B((1.4, 13.4, 10), (2.2, 13.7, 10.8), "gold", rot=r, name="clou_2"),
            B((10.2, 13.4, 5.2), (11, 13.7, 6), "gold", rot=r, name="clou_3"), B((10.2, 13.4, 10), (11, 13.7, 10.8), "gold", rot=r, name="clou_4"),
            B((12.4, 8.2, 6.8), (14.6, 10.4, 9.2), "iron_dark", name="tuyere"), B((14.6, 8.7, 7.3), (17.6, 9.9, 8.7), "iron", name="buse")]


def casiers_poste():
    """Meuble à casiers de la poste : douze casiers de lettres et de colis, portes en bas."""
    top = 30.5
    c = [B((0, 0, 6), (1.2, top, 16), "oak_dark", name="montant_g"), B((14.8, 0, 6), (16, top, 16), "oak_dark", name="montant_d"),
         B((1.2, 0, 15), (14.8, top, 16), "ebony", name="fond"), B((0, top, 5.5), (16, 32, 16), "oak", name="dessus"),
         B((1.2, 0, 6.4), (14.8, 9, 15), "oak_dark", name="bas"),
         B((2, 1.4, 6), (7.6, 8, 6.4), "oak", name="porte_g"), B((8.4, 1.4, 6), (14, 8, 6.4), "oak", name="porte_d"),
         B((6.4, 4.2, 5.6), (7.1, 5.4, 6), "gold", name="bouton_g"), B((8.9, 4.2, 5.6), (9.6, 5.4, 6), "gold", name="bouton_d"),
         B((5.3, 9.8, 6.6), (5.9, top, 15), "oak", name="cloison_1"), B((10.1, 9.8, 6.6), (10.7, top, 15), "oak", name="cloison_2")]
    cols = [(1.2, 5.3), (5.9, 10.1), (10.7, 14.8)]
    pattern = [1, 2, 3, 2, 3, 1, 3, 1, 2, 1, 0, 2]              # 0 vide, 1 pile de lettres, 2 lettres debout, 3 colis
    for r, y in enumerate((9, 14.4, 19.8, 25.2)):
        c.append(B((1.2, y, 6.3), (14.8, y + 0.8, 15), "oak", name=f"tablette_{r}"))
        yb = y + 0.8
        for k, (xa, xb) in enumerate(cols):
            kind, n = pattern[r * 3 + k], f"{r}_{k}"
            if kind == 1:
                c += [B((xa + 0.4, yb, 5.6), (xb - 0.4, yb + 1.2, 13), "parchment", name=f"lettres_{n}"),
                      B((xa + 0.8, yb + 1.2, 5.9), (xb - 0.6, yb + 1.9, 13), "c_white", name=f"lettre_{n}"),
                      B((xa + 1.6, yb + 1.3, 5.76), (xa + 2.4, yb + 1.8, 5.9), "c_red", name=f"sceau_{n}")]
            elif kind == 2:
                for j in range(3):
                    c.append(B((xa + 0.5 + j * 1.1, yb, 5.7 + j * 0.3), (xa + 1.1 + j * 1.1, yb + 3.2 + (j % 2) * 0.6, 13),
                               ("c_white", "parchment", "c_cream")[j], name=f"pli_{n}_{j}"))
            elif kind == 3:
                c += [B((xa + 0.5, yb, 6.2), (xb - 0.5, yb + 3.2, 13), "oak_light", name=f"colis_{n}"),
                      B((xa + 1.7, yb + 0.02, 6.05), (xa + 2.3, yb + 3.35, 13.1), "rope", name=f"ficelle_{n}")]
    return c


def sac_postal():
    """Sacs de courrier : un sac debout plein de lettres, un sac couché d'où le courrier s'échappe."""
    c = octo(5.4, 10.2, 3.8, 0, 9, "c_cream", "sac") + octo(5.4, 10.2, 3.95, 5, 6.2, "c_red", "sac_bande")
    c += octo(5.4, 10.2, 3.2, 9, 9.8, "parchment", "sac_ouverture")
    c += [B((3.4, 9.4, 8.8), (6.6, 13, 9.3), "c_white", rot=("z", 22.5, [5, 9.4, 9]), name="lettre_1"),
          B((4.6, 9.4, 10.2), (8, 13.6, 10.7), "parchment", rot=("z", -22.5, [6.3, 9.4, 10.4]), name="lettre_2"),
          B((3.6, 9.4, 11.6), (6.4, 12.4, 12.1), "c_cream", name="lettre_3"),
          B((5.9, 11.2, 10.06), (6.7, 12, 10.2), "c_red", rot=("z", -22.5, [6.3, 9.4, 10.4]), name="sceau_2"),
          # sac couché
          B((9.6, 1, 2), (14.4, 5.8, 9.4), "c_cream", name="sac_couche"),
          B((9.6, 1, 2.05), (14.4, 5.8, 9.35), "c_cream", rot=("z", 45, [12, 3.4, 5.7]), name="sac_couche_45"),
          B((9.45, 0.85, 5), (14.55, 5.95, 6.2), "c_red", name="sac_couche_bande"),
          B((9.45, 0.85, 5.05), (14.55, 5.95, 6.15), "c_red", rot=("z", 45, [12, 3.4, 5.6]), name="sac_couche_bande_45"),
          B((10.6, 1.9, 0.8), (13.4, 4.9, 2), "c_cream", name="sac_couche_col"), B((10.4, 1.7, 1.3), (13.6, 5.1, 1.7), "rope", name="sac_couche_lien"),
          B((9.4, 0, -2.6), (12.6, 0.3, 0.4), "c_white", rot=("y", 22.5, [11, 0.15, -1]), name="lettre_sol_1"),
          B((11.6, 0.05, -1.8), (15, 0.33, 0.8), "parchment", rot=("y", -22.5, [13.3, 0.2, -0.5]), name="lettre_sol_2"),
          B((6, 0, 1.4), (8.6, 0.28, 3.8), "c_cream", name="lettre_sol_3"), B((7, 0.28, 2.3), (7.7, 0.42, 3), "c_red", name="sceau_3"),
          B((1, 0, 2.6), (5, 3, 5.8), "oak_light", name="colis"), B((2.7, 0.02, 2.45), (3.3, 3.15, 5.95), "rope", name="colis_ficelle")]
    return c


def perchoir_hiboux():
    """Perchoir en T, une chouette brune posée dessus, mangeoire au bout de la barre."""
    c = octo(8, 8, 3.8, 0, 1.4, "oak_dark", "pied")
    c += [B((7.2, 1.4, 7.2), (8.8, 19, 8.8), "oak", name="mat"), B((6.6, 2.2, 6.6), (9.4, 3.4, 9.4), "oak_dark", name="noeud"),
          B((1.5, 19, 7.2), (14.5, 20.4, 8.8), "oak_dark", name="barre"),
          B((1, 18.6, 6.9), (2, 20.8, 9.1), "oak", name="embout_g"), B((14, 18.6, 6.9), (15, 20.8, 9.1), "oak", name="embout_d"),
          B((3.2, 20.4, 6.2), (7.2, 26, 10), "owl", name="corps"), B((3.9, 21, 5.9), (6.5, 24.6, 6.2), "c_cream", name="ventre"),
          B((3, 25.2, 5.8), (7.4, 29, 10.2), "owl", name="tete"),
          B((3.5, 26.4, 5.5), (4.9, 27.8, 5.8), "sand", name="oeil_g"), B((5.5, 26.4, 5.5), (6.9, 27.8, 5.8), "sand", name="oeil_d"),
          B((3.9, 26.8, 5.36), (4.5, 27.4, 5.5), "black", name="pupille_g"), B((5.9, 26.8, 5.36), (6.5, 27.4, 5.5), "black", name="pupille_d"),
          B((4.9, 25.8, 5.3), (5.5, 26.6, 5.8), "gold_dark", name="bec"),
          B((3, 29, 6.4), (4, 30, 7.6), "owl_dark", name="aigrette_g"), B((6.4, 29, 6.4), (7.4, 30, 7.6), "owl_dark", name="aigrette_d"),
          B((2.6, 20.8, 6.8), (3.2, 25.4, 10.4), "owl_dark", name="aile_g"), B((7.2, 20.8, 6.8), (7.8, 25.4, 10.4), "owl_dark", name="aile_d"),
          B((4.2, 17.6, 9.2), (6.2, 20.6, 10.3), "owl_dark", name="queue"),
          B((3.8, 19.8, 6.7), (4.6, 20.5, 7.2), "gold_dark", name="serre_g"), B((5.8, 19.8, 6.7), (6.6, 20.5, 7.2), "gold_dark", name="serre_d"),
          B((10.5, 20.4, 6.6), (13.5, 21.6, 9.4), "copper", name="mangeoire"), B((11, 21.4, 7.1), (13, 21.8, 8.9), "hay", name="graines")]
    return c


def banquette_train():
    """Banquette de compartiment de deux places : velours rouge capitonné, têtières blanches, filet à bagages."""
    c = [B((0.5, 0, 2.5), (31.5, 5, 15.5), "oak_dark", name="caisse"),
         B((1.4, 5, 2), (30.6, 8.4, 12.4), "c_red", name="assise"),
         B((1.4, 5, 12.4), (30.6, 25, 15.5), "c_red", name="dossier"),
         B((0.2, 25, 12), (31.8, 26.6, 16), "oak_dark", name="corniche"),
         B((0, 0, 1.6), (1.4, 13, 15.8), "oak", name="joue_g"), B((30.6, 0, 1.6), (32, 13, 15.8), "oak", name="joue_d"),
         B((0, 13, 1.4), (1.9, 14.2, 12.6), "oak_dark", name="accoudoir_g"), B((30.1, 13, 1.4), (32, 14.2, 12.6), "oak_dark", name="accoudoir_d"),
         B((15.3, 8.4, 2.4), (16.7, 12.6, 12.4), "oak", name="accoudoir_m"),
         B((4, 19.6, 12.1), (12, 24.4, 12.4), "c_white", name="tetiere_g"), B((20, 19.6, 12.1), (28, 24.4, 12.4), "c_white", name="tetiere_d"),
         B((1.4, 5.6, 1.7), (30.6, 6.6, 2), "gold", name="galon"),
         # filet à bagages et valise
         B((1, 29, 9), (31, 29.6, 16), "gold_dark", name="filet"), B((1.4, 26.6, 14.8), (2.4, 29, 16), "gold_dark", name="console_g"),
         B((29.6, 26.6, 14.8), (30.6, 29, 16), "gold_dark", name="console_d"),
         B((4, 29.6, 9.6), (13, 31.8, 15.4), "leather", name="valise"), B((5.6, 29.62, 9.45), (6.6, 32, 15.55), "oak_dark", name="valise_sangle")]
    for i, x in enumerate((4.5, 8, 11.5, 20.5, 24, 27.5)):
        c.append(B((x - 0.4, 15, 12.1), (x + 0.4, 15.8, 12.4), "gold", name=f"bouton_{i}"))
    return c


def valises():
    """Pile de bagages : malle de voyage, deux valises de travers, carton à chapeau."""
    c = valise(1, 0, 3, 14, 7, 10, "oak_dark", "malle", "iron_dark")
    c += valise(2.6, 7.15, 4, 10.4, 3.6, 8, "c_red_dark", "valise_1", rot=("y", 22.5, [7.8, 9, 8]))
    c += valise(4.5, 10.9, 5.4, 7, 3, 5.6, "c_green_dark", "valise_2", rot=("y", -22.5, [8, 12.4, 8.2]))
    c += octo(8, 8.2, 2.2, 14.05, 16.6, "c_cream", "carton") + octo(8, 8.2, 2.4, 16.6, 17.4, "c_blue", "carton_couvercle")
    c += [B((7, 3, 2.56), (9, 5.4, 2.85), "gold", name="malle_serrure"),
          B((1.6, 1, 2.86), (3.4, 2.6, 3), "c_yellow", name="etiquette_1"), B((11.6, 4.4, 2.86), (13.2, 5.8, 3), "c_white", name="etiquette_2")]
    return c


def cage_voyage(cx, cz, y, r=3.2, h=8.4, name="cage"):
    """Petite cage de voyage carrée avec sa chouette blanche."""
    c = [B((cx - r, y, cz - r), (cx + r, y + 0.7, cz + r), "gold_dark", name=name + "_fond"),
         B((cx - r, y + h, cz - r), (cx + r, y + h + 0.7, cz + r), "gold_dark", name=name + "_toit"),
         B((cx - r + 1, y + h + 0.7, cz - r + 1), (cx + r - 1, y + h + 1.5, cz + r - 1), "gold", name=name + "_dome"),
         B((cx - 0.9, y + h + 1.5, cz - 0.4), (cx + 0.9, y + h + 3, cz + 0.4), "gold", name=name + "_anneau"),
         B((cx - 0.4, y + h + 1.9, cz - 0.45), (cx + 0.4, y + h + 2.6, cz + 0.45), "black", name=name + "_anneau_jour"),
         B((cx - 1.6, y + 1.6, cz - 1.2), (cx + 1.6, y + 5.2, cz + 1.6), "feather", name=name + "_chouette"),
         B((cx - 1.8, y + 4.6, cz - 1.5), (cx + 1.8, y + 7.2, cz + 1.7), "feather", name=name + "_chouette_tete"),
         B((cx - 1.3, y + 5.6, cz - 1.7), (cx - 0.4, y + 6.5, cz - 1.5), "sand", name=name + "_oeil_g"),
         B((cx + 0.4, y + 5.6, cz - 1.7), (cx + 1.3, y + 6.5, cz - 1.5), "sand", name=name + "_oeil_d"),
         B((cx - 0.3, y + 5, cz - 1.9), (cx + 0.3, y + 5.7, cz - 1.5), "gold_dark", name=name + "_bec"),
         B((cx - r + 0.4, y + 1, cz - 0.4), (cx + r - 0.4, y + 1.6, cz + 0.4), "oak_dark", name=name + "_perchoir")]
    k = 0
    for a in (-r + 0.1, -r / 3, r / 3 - 0.4, r - 0.5):
        for x, z in ((cx + a, cz - r + 0.1), (cx + a, cz + r - 0.5), (cx - r + 0.1, cz + a), (cx + r - 0.5, cz + a)):
            if k not in (2, 12, 14, 15):                       # les quatre coins ne sont posés qu'une fois
                c.append(B((x, y + 0.7, z), (x + 0.4, y + h, z + 0.4), "gold", name=f"{name}_barreau_{k}"))
            k += 1
    return c


def chariot_bagages():
    """Chariot à bagages de gare : malle, valise debout derrière, cage à chouette posée sur la malle."""
    c = [B((1, 3.4, -1), (15, 4.6, 15), "oak", name="plateau"), B((0.6, 2.6, -1.4), (15.4, 3.4, 15.4), "iron_dark", name="chassis"),
         B((1, 4.6, 14), (2, 17, 15), "iron", name="montant_g"), B((14, 4.6, 14), (15, 17, 15), "iron", name="montant_d"),
         B((0.6, 17, 13.8), (15.4, 18.2, 15.2), "iron_dark", name="poignee"),
         B((1, 4.6, -1), (15, 5.6, -0.2), "iron", name="butoir"),
         B((7, 7.4, 0.06), (9, 9.4, 0.35), "gold", name="malle_serrure")]
    for i, (x, z) in enumerate(((-0.4, 1.4), (15.2, 1.4), (-0.4, 12.6), (15.2, 12.6))):
        c += roue_x(x, x + 1.2, 1.9, z, 1.9, "iron_dark", f"roue_{i}")[:2]
    c += valise(2, 4.6, 0.5, 12, 6.4, 9, "oak_dark", "malle", "iron_dark")
    c += valise(2.6, 4.6, 10.2, 10.8, 8.4, 3.4, "c_green_dark", "valise")
    c += cage_voyage(8, 5, 11.15, 3.1, 8)
    return c


# ============================================================================================
#  Extérieur
# ============================================================================================

def charrette():
    """Charrette à bras de deux cases, chargée de foin : deux grandes roues, béquille et brancards vers +x."""
    c = [B((2, 8, 2.5), (25, 9.4, 13.5), "oak", name="plancher"),
         B((2, 9.4, 2.5), (25, 13.4, 3.5), "oak_dark", name="ridelle_av"), B((2, 9.4, 12.5), (25, 13.4, 13.5), "oak_dark", name="ridelle_ar"),
         B((2, 9.4, 3.5), (3, 13.4, 12.5), "oak_dark", name="ridelle_g"),
         B((12.6, 6.4, 0.8), (14.4, 7.6, 15.2), "iron_dark", name="essieu"),
         B((12.4, 7.6, 3), (14.6, 8, 13), "oak_dark", name="palier"),
         B((22.6, 0, 7), (24, 8, 9), "oak_dark", name="bequille"),
         B((25, 8, 2.5), (32, 9.2, 3.7), "oak_dark", name="brancard_av"), B((25, 8, 12.3), (32, 9.2, 13.5), "oak_dark", name="brancard_ar"),
         B((30.4, 8.1, 3.7), (31.6, 9.1, 12.3), "oak", name="barre"),
         B((3, 9.4, 3.5), (24.9, 15, 12.5), "hay", name="foin"), B((4, 15, 4.4), (23, 17.6, 11.6), "hay", name="foin_2"),
         B((7, 17.6, 5.4), (19, 19.4, 10.6), "hay_dark", name="foin_3"),
         B((8, 10.6, 2.2), (11, 13.8, 2.5), "hay", name="brin_1"), B((17, 11.4, 2.2), (19.4, 13.8, 2.5), "hay_dark", name="brin_2"),
         B((5, 13.4, 2.1), (7, 15.6, 3.5), "hay", name="brin_3"),
         B((20, 14, 7.4), (20.8, 27, 8.2), "oak_light", rot=("z", -22.5, [20.4, 14, 7.8]), name="fourche")]
    c += roue_z(0.6, 2.1, 13.5, 7, 7, name="roue_av", rayons="oak_light") + roue_z(13.9, 15.4, 13.5, 7, 7, name="roue_ar", rayons="oak_light")
    return c


def brouette():
    """Brouette : roue à l'avant (-z), bras vers l'arrière, chargée de terre, d'une citrouille et d'une pelle."""
    c = roue_x(7.1, 8.9, 3.2, 0.2, 3.2, "oak_dark", "roue")
    c += [B((5.9, 2.6, -0.9), (6.5, 5, 5.4), "oak_dark", name="fourche_g"), B((9.5, 2.6, -0.9), (10.1, 5, 5.4), "oak_dark", name="fourche_d"),
          B((3, 5, 4), (13, 6, 14), "oak_dark", name="fond"),
          B((2.4, 6, 3.4), (3.4, 10, 14.6), "oak", name="flanc_g"), B((12.6, 6, 3.4), (13.6, 10, 14.6), "oak", name="flanc_d"),
          B((3.4, 6, 3.4), (12.6, 10, 4.4), "oak", name="flanc_av"), B((3.4, 6, 13.6), (12.6, 10, 14.6), "oak", name="flanc_ar"),
          B((3.4, 6, 4.4), (12.6, 9.4, 13.6), "dirt", name="terre"), B((5.4, 9.4, 7.6), (11.4, 10.6, 12.6), "dirt", name="terre_tas"),
          B((3.6, 0, 11.4), (4.8, 5, 12.6), "oak_dark", name="pied_g"), B((11.2, 0, 11.4), (12.4, 5, 12.6), "oak_dark", name="pied_d"),
          B((2.6, 6.6, 14.6), (3.8, 7.8, 21), "oak_dark", name="bras_g"), B((12.2, 6.6, 14.6), (13.4, 7.8, 21), "oak_dark", name="bras_d"),
          B((4.2, 9.4, 4.8), (7.8, 12.4, 8.4), "pumpkin", name="citrouille"), B((5.6, 12.4, 6.2), (6.4, 13.2, 7), "leaf_dark", name="citrouille_queue"),
          B((9.4, 9, 10.2), (10.4, 20, 11.2), "oak_light", rot=("x", -22.5, [9.9, 10, 10.7]), name="pelle"),
          B((8.8, 19.6, 10.1), (11, 20.6, 11.3), "oak_dark", rot=("x", -22.5, [9.9, 10, 10.7]), name="pelle_poignee")]
    return c


def puits():
    """Puits de pierre : margelle ronde, toit de tuiles à deux pans, treuil à manivelle, seau au bout de sa corde."""
    c = octo(8, 8, 6.6, 0, 9, "stone", "margelle") + octo(8, 8, 7.1, 9, 10.4, "stone_light", "couronne")
    c += octo(8, 8, 4.8, 9.6, 10.6, "black", "trou")
    c += [B((-0.6, 10.4, 7), (1.2, 28, 9), "oak_dark", name="poteau_g"), B((14.8, 10.4, 7), (16.6, 28, 9), "oak_dark", name="poteau_d"),
          B((-2.5, 25.9, 0.3), (18.5, 26.7, 9.3), "c_red_dark", rot=("x", -45, [8, 26.3, 4.8]), name="toit_av"),
          B((-2.5, 25.9, 6.7), (18.5, 26.7, 15.7), "c_red_dark", rot=("x", 45, [8, 26.3, 11.2]), name="toit_ar"),
          B((-2.8, 29, 7.2), (18.8, 30.2, 8.8), "oak_dark", name="faitage"),
          B((1.2, 19, 7.3), (14.8, 20.4, 8.7), "oak", name="treuil"), B((6.4, 18.7, 7), (9.6, 20.7, 9), "rope", name="corde_enroulee"),
          B((16.6, 19.3, 7.6), (17.8, 20.1, 8.4), "iron", name="manivelle"), B((17.2, 16.5, 7.62), (17.8, 19.3, 8.38), "iron", name="manivelle_bras"),
          B((7.7, 14.6, 7.7), (8.3, 18.7, 8.3), "rope", name="corde"),
          B((7.6, 14, 6.2), (8.4, 14.6, 9.8), "iron_dark", name="seau_anse")]
    c += octo(8, 8, 2, 10.6, 14, "oak", "seau") + octo(8, 8, 2.2, 12.4, 13.2, "iron_dark", "seau_cercle")
    return c


def panneau():
    """Poteau indicateur : deux flèches de bois qui pointent en sens opposés."""
    return [B((7.2, 0, 7.2), (8.8, 29, 8.8), "oak_dark", name="poteau"), B((6.8, 29, 6.8), (9.2, 30.2, 9.2), "oak", name="chapeau"),
            B((5.4, 0, 5.6), (10.6, 1.6, 10.4), "stone", name="pierres"), B((4.2, 0, 6.6), (5.4, 1, 9), "stone_dark", name="pierre_g"),
            B((10.6, 0, 7.4), (12, 1.2, 9.6), "stone_light", name="pierre_d"),
            B((4, 22.6, 6.4), (17, 26.4, 7.2), "oak_light", name="fleche_haut"),
            B((16.1, 23.2, 6.42), (18.7, 25.8, 7.18), "oak_light", rot=("z", 45, [17.4, 24.5, 6.8]), name="pointe_haut"),
            B((6, 25, 6.3), (15, 25.5, 6.4), "ebony", name="texte_haut_1"), B((6, 23.6, 6.3), (13, 24.1, 6.4), "ebony", name="texte_haut_2"),
            B((-1, 16, 6.2), (12, 19.8, 7), "oak", name="fleche_bas"),
            B((-2.7, 16.6, 6.22), (-0.1, 19.2, 6.98), "oak", rot=("z", 45, [-1.4, 17.9, 6.6]), name="pointe_bas"),
            B((1, 18.3, 6.1), (10, 18.8, 6.2), "ebony", name="texte_bas_1"), B((2.4, 17, 6.1), (9, 17.5, 6.2), "ebony", name="texte_bas_2"),
            B((7.6, 24, 6), (8.4, 24.8, 6.3), "iron_dark", name="clou_haut"), B((7.6, 17.6, 5.8), (8.4, 18.4, 6.1), "iron_dark", name="clou_bas")]


def botte(x0, y0, z0, w, h, d, name, mat="hay", rot=None):
    """Botte de foin liée de deux cordes."""
    x1, y1, z1 = x0 + w, y0 + h, z0 + d
    return [B((x0, y0, z0), (x1, y1, z1), mat, rot=rot, name=name),
            B((x0 + w * 0.25 - 0.4, y0 + 0.02, z0 - 0.15), (x0 + w * 0.25 + 0.4, y1 + 0.15, z1 + 0.15), "rope", rot=rot, name=name + "_lien_g"),
            B((x1 - w * 0.25 - 0.4, y0 + 0.02, z0 - 0.15), (x1 - w * 0.25 + 0.4, y1 + 0.15, z1 + 0.15), "rope", rot=rot, name=name + "_lien_d")]


def botte_foin():
    """Deux bottes de foin empilées, la seconde de travers, brins épars."""
    c = botte(0.6, 0, 1.5, 14.8, 7.6, 13, "botte_1") + botte(1.8, 7.75, 3, 12.4, 6.8, 10, "botte_2", "hay_dark", ("y", 22.5, [8, 11, 8]))
    c += [B((1, 0, -0.6), (5, 0.5, 1.5), "hay_dark", name="brins_1"), B((11, 0, 14.5), (15.6, 0.6, 16.4), "hay", name="brins_2"),
          B((3, 7.6, 2), (5, 8.6, 2.9), "hay", name="brins_3"), B((12.4, 14.55, 6), (13.4, 16, 7), "hay", name="epi")]
    return c


def epouvantail():
    """Épouvantail : tête de toile et chapeau, chemise rapiécée bourrée de paille, corbeau sur le bras."""
    return [B((7.3, 0, 7.3), (8.7, 20, 8.7), "oak_dark", name="pieu"), B((0.5, 18.4, 7.5), (15.5, 19.6, 8.5), "oak_dark", name="traverse"),
            B((4.6, 9.6, 6.4), (11.4, 20.4, 9.6), "c_red_dark", name="chemise"),
            B((1.6, 17.6, 6.9), (4.6, 20.6, 9.1), "c_red_dark", name="manche_g"), B((11.4, 17.6, 6.9), (14.4, 20.6, 9.1), "c_red_dark", name="manche_d"),
            B((-0.6, 18, 7.2), (1.6, 20, 8.8), "hay", name="main_g"), B((14.4, 18, 7.2), (16.6, 20, 8.8), "hay", name="main_d"),
            B((5, 7.6, 6.8), (11, 9.6, 9.2), "hay", name="paille_taille"), B((4.4, 12, 6.2), (11.6, 13, 9.8), "rope", name="ceinture"),
            B((6, 14.4, 6.25), (7.6, 16, 6.4), "c_blue", name="piece_1"), B((8.8, 10.2, 6.25), (10.2, 11.6, 6.4), "c_yellow", name="piece_2"),
            B((5.6, 20.4, 5.6), (10.4, 25.4, 10.4), "c_cream", name="tete"),
            B((6.4, 23, 5.46), (7.3, 23.9, 5.6), "black", name="oeil_g"), B((8.7, 23, 5.46), (9.6, 23.9, 5.6), "black", name="oeil_d"),
            B((7.6, 22.1, 5.3), (8.4, 22.9, 5.6), "pumpkin", name="nez"), B((6.4, 21.2, 5.46), (9.6, 21.6, 5.6), "black", name="bouche"),
            B((5.2, 20, 5.2), (10.8, 20.8, 10.8), "rope", name="cou"),
            B((3.4, 25.4, 3.6), (12.6, 26.2, 12.4), "leather", name="chapeau_bord"),
            B((5.6, 26.2, 5.6), (10.4, 28.8, 10.4), "leather", name="chapeau"), B((6.8, 28.8, 6.8), (9.2, 30.4, 9.2), "leather", name="chapeau_haut"),
            B((5.5, 26.2, 5.5), (10.5, 27, 10.5), "c_red", name="ruban"),
            B((4.4, 23.4, 6.6), (5.6, 25.4, 9.4), "hay", name="cheveux_g"), B((10.4, 23.4, 6.6), (11.6, 25.4, 9.4), "hay", name="cheveux_d"),
            B((12, 20.6, 7), (14, 22.4, 9.8), "black", name="corbeau"), B((12.2, 22.4, 6.4), (13.8, 23.8, 8), "black", name="corbeau_tete"),
            B((12.7, 22.8, 5.6), (13.3, 23.3, 6.4), "gold_dark", name="corbeau_bec"), B((12.4, 20.9, 9.8), (13.6, 21.5, 11.4), "black", name="corbeau_queue")]


def tente():
    """Petite tente de toile en A, large de deux cases : entrée vers -z, faîtière sur deux mâts, couchage à l'intérieur."""
    s = 9.2                                                    # demi-longueur d'un pan, incliné à 45°
    c = [B((9.5 - s, 6.1, -3), (9.5 + s, 6.9, 19), "c_cream", rot=("z", 45, [9.5, 6.5, 8]), name="pan_g"),
         B((22.5 - s, 6.1, -3), (22.5 + s, 6.9, 19), "c_cream", rot=("z", -45, [22.5, 6.5, 8]), name="pan_d"),
         B((15.3, 12.4, -4), (16.7, 13.8, 20), "oak_dark", name="faitiere"),
         B((15.4, 0, -3.6), (16.6, 12.4, -2.4), "oak_dark", name="mat_av"), B((15.4, 0, 18.4), (16.6, 12.4, 19.6), "oak_dark", name="mat_ar"),
         B((4.5, 0, 17.4), (27.5, 3, 18), "parchment", name="fond_1"), B((7.5, 3, 17.4), (24.5, 6, 18), "parchment", name="fond_2"),
         B((10.5, 6, 17.4), (21.5, 9, 18), "parchment", name="fond_3"), B((13.5, 9, 17.4), (18.5, 12, 18), "parchment", name="fond_4"),
         B((4.5, 0, -2), (10, 3, -1.4), "parchment", name="rabat_g_1"), B((7.5, 3, -2), (12, 6, -1.4), "parchment", name="rabat_g_2"),
         B((10.5, 6, -2), (14, 9, -1.4), "parchment", name="rabat_g_3"),
         B((22, 0, -2), (27.5, 3, -1.4), "parchment", name="rabat_d_1"), B((20, 3, -2), (24.5, 6, -1.4), "parchment", name="rabat_d_2"),
         B((18, 6, -2), (21.5, 9, -1.4), "parchment", name="rabat_d_3"), B((13.5, 9, -2), (18.5, 12, -1.4), "parchment", name="rabat_haut"),
         B((9, 0, 0), (23, 0.5, 16.6), "c_red_dark", name="tapis_sol"),
         B((10, 0.5, 2), (15.4, 2.2, 13), "c_green", name="couchage"), B((10.6, 2.2, 10), (14.8, 3.2, 12.6), "c_white", name="oreiller"),
         B((18, 0.5, 9), (21.6, 3.4, 12.6), "leather", name="sac")]
    for i, (x, z) in enumerate(((0.8, -0.5), (30.2, -0.5), (0.8, 15.5), (30.2, 15.5))):
        c.append(B((x, 0, z), (x + 1, 2.4, z + 1), "oak_dark", name=f"piquet_{i}"))
    return c


def sac_couchage():
    """Couchage de camp, une case de large et deux de long : duvet matelassé, oreiller au fond, rouleau au pied."""
    z0 = -15.0
    c = [B((1.5, 0, z0), (14.5, 0.6, 15.5), "leather", name="tapis"),
         B((2.4, 0.6, -10.4), (13.6, 3, 8), "c_green", name="duvet"), B((2.2, 0.6, 8), (13.8, 3.4, 9.6), "c_green_dark", name="rabat"),
         B((3.4, 0.6, 9.8), (12.6, 2.8, 14.6), "c_white", name="oreiller"),
         B((2.2, 0.8, z0 + 0.6), (13.8, 4.4, z0 + 4.2), "c_green_dark", name="rouleau"),
         B((2.25, 0.8, z0 + 0.6), (13.75, 4.4, z0 + 4.2), "c_green_dark", rot=("x", 45, [8, 2.6, z0 + 2.4]), name="rouleau_45"),
         B((4.4, 0.02, z0 - 0.3), (5.4, 5.3, z0 + 5.1), "rope", name="sangle_g"), B((10.6, 0.02, z0 - 0.3), (11.6, 5.3, z0 + 5.1), "rope", name="sangle_d")]
    for i, z in enumerate((-7, -3.2, 0.6, 4.4)):
        c.append(B((2.3, 0.62, z), (13.7, 3.12, z + 0.5), "c_green_dark", name=f"couture_{i}"))
    return c


def feu_camp():
    """Feu de camp : cercle de pierres, quatre bûches dressées en faisceau, braises et flammes."""
    c = []
    stones = [(8, 1.4, 2.2, "stone"), (12.6, 3.2, 1.9, "stone_dark"), (14.6, 8, 2.1, "stone_light"), (12.8, 12.6, 2.0, "stone"),
              (8, 14.6, 2.2, "stone_dark"), (3.4, 12.8, 1.9, "stone_light"), (1.4, 8, 2.1, "stone"), (3.2, 3.4, 2.0, "stone_dark")]
    for i, (x, z, r, m) in enumerate(stones):
        c.append(B((x - r, 0, z - r), (x + r, r * 1.3, z + r), m, name=f"pierre_{i}"))
    c += [B((4.2, 0, 4.2), (11.8, 0.9, 11.8), "ember", name="braises"),
          B((3.4, 0, 7.2), (5, 10, 8.8), "oak_dark", rot=("z", -22.5, [4.2, 0, 8]), name="buche_o"),
          B((11, 0, 7.3), (12.6, 10, 8.9), "ebony", rot=("z", 22.5, [11.8, 0, 8.1]), name="buche_e"),
          B((7.2, 0, 3.4), (8.8, 10, 5), "oak", rot=("x", 22.5, [8, 0, 4.2]), name="buche_n"),
          B((7.1, 0, 11), (8.7, 10, 12.6), "oak_dark", rot=("x", -22.5, [7.9, 0, 11.8]), name="buche_s")]
    c += flame(8, 8, 0.9, 1.5, "feu_1") + flame(5.8, 6.2, 0.9, 0.8, "feu_2") + flame(10.2, 9.6, 0.9, 0.9, "feu_3") + flame(9.8, 5.8, 0.9, 0.6, "feu_4")
    return c


def abreuvoir():
    """Auge de bois de deux cases, pleine d'eau, sur trois pieds."""
    return [B((1, 3, 4.2), (31, 4.4, 11.8), "oak_dark", name="fond"),
            B((1, 3, 3), (31, 10, 4.2), "oak", name="flanc_av"), B((1, 3, 11.8), (31, 10, 13), "oak", name="flanc_ar"),
            B((1, 4.4, 4.2), (2.2, 10, 11.8), "oak", name="bout_g"), B((29.8, 4.4, 4.2), (31, 10, 11.8), "oak", name="bout_d"),
            B((2.2, 4.4, 4.2), (29.8, 9.2, 11.8), "water", name="eau"),
            B((3, 0, 2.2), (5.4, 3, 13.8), "oak_dark", name="pied_g"), B((26.6, 0, 2.2), (29, 3, 13.8), "oak_dark", name="pied_d"),
            B((14.8, 0, 2.6), (17.2, 3, 13.4), "oak_dark", name="pied_m"),
            B((3.2, 3, 2.6), (5.2, 10.4, 3), "iron_dark", name="ferrure_av_g"), B((26.8, 3, 2.6), (28.8, 10.4, 3), "iron_dark", name="ferrure_av_d"),
            B((3.2, 3, 13), (5.2, 10.4, 13.4), "iron_dark", name="ferrure_ar_g"), B((26.8, 3, 13), (28.8, 10.4, 13.4), "iron_dark", name="ferrure_ar_d"),
            B((15, 3, 2.6), (17, 10.4, 3), "iron_dark", name="ferrure_av_m"), B((15, 3, 13), (17, 10.4, 13.4), "iron_dark", name="ferrure_ar_m")]


def barque():
    """Barque à rames, une case de large et trois de long : proue pointue vers -z, bancs, rames rangées à bord."""
    return [B((3, 0, -8), (13, 1.4, 27), "oak_dark", name="fond"), B((5.6, 0, -11.5), (10.4, 1.4, -8), "oak_dark", name="fond_proue"),
            B((1.6, 0.6, -8), (3, 6.6, 27), "oak", name="bord_g"), B((13, 0.6, -8), (14.4, 6.6, 27), "oak", name="bord_d"),
            B((1.6, 0.6, 27), (14.4, 6.6, 28.4), "oak", name="tableau"),
            B((1.2, 6.6, -8), (3.2, 7.4, 28.6), "oak_dark", name="plat_bord_g"), B((12.8, 6.6, -8), (14.8, 7.4, 28.6), "oak_dark", name="plat_bord_d"),
            B((1.6, 0.62, -16), (3, 6.58, -8), "oak", rot=("y", -45, [2.3, 3.6, -8]), name="proue_g"),
            B((13, 0.64, -16), (14.4, 6.56, -8), "oak", rot=("y", 45, [13.7, 3.6, -8]), name="proue_d"),
            B((7.2, 0.6, -15), (8.8, 8.2, -13), "oak_dark", name="etrave"),
            B((3, 4.2, 0), (13, 5.2, 3.4), "oak_light", name="banc_av"), B((3, 4.2, 14), (13, 5.2, 17.4), "oak_light", name="banc_ar"),
            B((3, 4.2, 23.6), (13, 5.2, 27), "oak_light", name="banc_poupe"),
            B((4.2, 5.2, -4), (5, 6, 20), "oak_light", name="rame_g"), B((3.6, 5.3, 20), (5.6, 5.9, 25.6), "oak", name="pale_g"),
            B((11, 5.2, -4), (11.8, 6, 20), "oak_light", name="rame_d"), B((10.4, 5.3, 20), (12.4, 5.9, 25.6), "oak", name="pale_d"),
            B((1.4, 4.4, -8), (1.6, 5.4, 28), "c_blue", name="liston_g"), B((14.4, 4.4, -8), (14.6, 5.4, 28), "c_blue", name="liston_d"),
            B((6.4, 1.4, 7), (9.6, 2.4, 10.2), "rope", name="cordage"), B((7, 2.4, 7.6), (9, 3.2, 9.6), "rope", name="cordage_haut"),
            B((1.7, 7.4, 8), (2.7, 8.6, 8.6), "iron_dark", name="tolet_g"), B((13.3, 7.4, 8), (14.3, 8.6, 8.6), "iron_dark", name="tolet_d")]


def filet_peche():
    """Séchoir de pêcheur de deux cases : filet tendu sous une perche, flotteurs, trois poissons pendus."""
    c = [B((1.4, 0, 7.2), (3, 27, 8.8), "oak_dark", name="poteau_g"), B((29, 0, 7.2), (30.6, 27, 8.8), "oak_dark", name="poteau_d"),
         B((0.4, 0, 5), (4, 1.2, 11), "oak_dark", name="pied_g"), B((28, 0, 5), (31.6, 1.2, 11), "oak_dark", name="pied_d"),
         B((0.6, 25, 7.4), (31.4, 26.4, 8.6), "oak", name="perche")]
    for i in range(7):
        x = 5 + i * 3.6
        c.append(B((x, 7, 7.75), (x + 0.45, 25, 8.25), "rope", name=f"maille_v_{i}"))
    for j, y in enumerate((8, 12, 16, 20)):
        c.append(B((4, y, 7.8), (28, y + 0.45, 8.2), "rope", name=f"maille_h_{j}"))
    for i, x in enumerate((6.8, 14, 21.2)):
        c.append(B((x - 0.9, 5.6, 7.3), (x + 0.9, 7.2, 8.7), "c_red", name=f"flotteur_{i}"))
    for i, (x, y) in enumerate(((9.4, 15), (16.6, 12.6), (23.8, 16))):
        c += [B((x - 1.3, y, 6.6), (x + 1.3, y + 4.6, 7.4), "silver", name=f"poisson_{i}"),
              B((x - 0.9, y - 1.5, 6.65), (x + 0.9, y, 7.35), "silver", name=f"poisson_tete_{i}"),
              B((x - 0.5, y + 4.6, 6.75), (x + 0.5, y + 5.6, 7.25), "silver_dark", name=f"poisson_pedoncule_{i}"),
              B((x - 1.5, y + 5.6, 6.8), (x + 1.5, y + 7, 7.2), "silver_dark", name=f"poisson_queue_{i}"),
              B((x - 0.6, y - 0.9, 6.5), (x - 0.1, y - 0.4, 6.65), "black", name=f"poisson_oeil_{i}"),
              B((x - 0.15, y + 7, 6.9), (x + 0.15, 25, 7.2), "rope", name=f"ficelle_{i}")]
    return c


def casier(x0, y0, z0, w, h, d, name, rot=None):
    """Casier à crustacés : cage de lattes sur un fond sombre."""
    x1, y1, z1 = x0 + w, y0 + h, z0 + d
    c = [B((x0 + 0.4, y0 + 0.4, z0 + 0.4), (x1 - 0.4, y1 - 0.4, z1 - 0.4), "ebony", rot=rot, name=name + "_ombre"),
         B((x0, y0, z0), (x1, y0 + 0.8, z1), "oak_dark", rot=rot, name=name + "_cadre_bas"),
         B((x0, y1 - 0.8, z0), (x1, y1, z1), "oak_dark", rot=rot, name=name + "_cadre_haut")]
    n = max(3, round(w / 2.2))
    for i in range(n):
        x = x0 + (w - 0.8) * i / (n - 1)
        c.append(B((x, y0 + 0.8, z0 + 0.02), (x + 0.8, y1 - 0.8, z1 - 0.02), "oak_light", rot=rot, name=f"{name}_latte_{i}"))
    c.append(B((x0 + 0.05, y0 + h / 2 - 0.4, z0 + 0.04), (x1 - 0.05, y0 + h / 2 + 0.4, z1 - 0.04), "oak_light", rot=rot, name=name + "_latte_h"))
    return c


def casier_peche():
    """Deux casiers à crustacés empilés, seau de poissons, bouée et cordage."""
    c = casier(1, 0, 6, 9.5, 5.6, 8.6, "casier_1") + casier(2, 5.6, 7, 7.6, 5, 7, "casier_2", ("y", 22.5, [5.8, 8, 10.5]))
    c += octo(11.6, 4, 2.6, 0, 6, "oak", "seau") + octo(11.6, 4, 2.8, 1, 1.8, "iron_dark", "seau_cercle_bas") + octo(11.6, 4, 2.8, 4.2, 5, "iron_dark", "seau_cercle_haut")
    c += [B((10.2, 6, 2.8), (11.4, 8.6, 3.6), "silver", name="poisson_1"), B((9.9, 8.6, 3), (11.7, 9.6, 3.4), "silver_dark", name="queue_1"),
          B((11.8, 6, 4), (13, 7.8, 4.8), "silver_dark", name="poisson_2"), B((11.5, 7.8, 4.2), (13.3, 8.8, 4.6), "silver_dark", name="queue_2"),
          B((2.4, 0, 1.4), (5.6, 3, 4.6), "c_red", name="bouee"), B((2.3, 1.1, 1.3), (5.7, 1.9, 4.7), "c_white", name="bouee_bande"),
          B((3.7, 3, 2.7), (4.3, 4.2, 3.3), "rope", name="bouee_anneau"),
          B((5.7, 0, 2.2), (8.6, 0.6, 2.8), "rope", name="cordage_1"), B((6.4, 0, 3.6), (7, 0.55, 6), "rope", name="cordage_2")]
    return c


def etendoir():
    """Fil à linge de deux cases entre deux piquets : chemise, pantalon, robe de sorcier, chaussette, panier de linge."""
    c = [B((1, 0, 7.2), (2.6, 28, 8.8), "oak_dark", name="piquet_g"), B((29.4, 0, 7.2), (31, 28, 8.8), "oak_dark", name="piquet_d"),
         B((2.6, 25, 7.8), (29.4, 25.4, 8.2), "rope", name="fil"),
         B((4.5, 15, 7.6), (10.5, 25.2, 8.4), "c_white", name="chemise"),
         B((3.2, 20.6, 7.65), (4.5, 25.2, 8.35), "c_white", name="manche_g"), B((10.5, 20.6, 7.65), (11.8, 25.2, 8.35), "c_white", name="manche_d"),
         B((13, 21.6, 7.6), (18, 25.2, 8.4), "c_blue", name="pantalon"),
         B((13, 12, 7.62), (15.2, 21.6, 8.38), "c_blue", name="jambe_g"), B((15.8, 12, 7.62), (18, 21.6, 8.38), "c_blue", name="jambe_d"),
         B((20, 10, 7.6), (26, 25.2, 8.4), "c_black", name="robe"), B((19.4, 10, 7.64), (20, 15, 8.36), "c_black", name="robe_pan_g"),
         B((26, 10, 7.64), (26.6, 15, 8.36), "c_black", name="robe_pan_d"), B((19.3, 8.8, 7.5), (26.7, 10, 8.5), "c_purple", name="robe_ourlet"),
         B((27.2, 20, 7.6), (28.6, 25.2, 8.4), "c_red", name="chaussette"), B((27.2, 18.8, 7.62), (29.2, 20, 8.38), "c_red", name="chaussette_pied"),
         B((12.5, 0, 1.6), (20.5, 4, 6.4), "wicker", name="panier"), B((12.2, 4, 1.3), (20.8, 4.8, 6.7), "wicker_dark", name="panier_bord"),
         B((13.2, 4.4, 2.2), (19.8, 5.6, 5.8), "c_cream", name="panier_linge")]
    for i, x in enumerate((5.4, 9, 14, 16.6, 21.4, 24.2, 27.6)):
        c.append(B((x, 24.4, 7.4), (x + 0.6, 26, 8.6), "oak_light", name=f"pince_{i}"))
    return c


def niche_chien():
    """Niche de bois au toit rouge à deux pans, entrée vers -z, os et gamelle devant."""
    return [B((1.5, 0, 2), (14.5, 9, 15), "oak", name="murs"), B((0.8, 0, 1.4), (15.2, 1, 15.6), "oak_dark", name="plancher"),
            B((3.2, 9, 2), (12.8, 11.2, 15), "oak", name="pignon_1"), B((5.2, 11.2, 2), (10.8, 13.2, 15), "oak", name="pignon_2"),
            B((7, 13.2, 2), (9, 14.6, 15), "oak", name="pignon_3"),
            B((3.95 - 6, 11.35, 0.8), (3.95 + 6, 12.25, 16.2), "c_red_dark", rot=("z", 45, [3.95, 11.8, 8.5]), name="toit_g"),
            B((12.05 - 6, 11.35, 0.8), (12.05 + 6, 12.25, 16.2), "c_red_dark", rot=("z", -45, [12.05, 11.8, 8.5]), name="toit_d"),
            B((7.2, 15.4, 0.6), (8.8, 16.6, 16.4), "oak_dark", name="faitage"),
            B((5, 1, 1.86), (11, 6.4, 2), "black", name="entree"), B((6, 6.4, 1.86), (10, 7.6, 2), "black", name="entree_haut"),
            B((5.6, 8.2, 1.7), (10.4, 9.6, 2), "gold_dark", name="plaque"),
            B((11.6, 0, -1.6), (15, 0.9, -0.6), "bone", name="os"), B((11.2, 0, -1.9), (12, 1.1, -0.3), "bone", name="os_a"),
            B((14.6, 0, -1.9), (15.4, 1.1, -0.3), "bone", name="os_b"),
            B((2, 0, -2.6), (5.6, 1.4, 1), "copper", name="gamelle"), B((2.5, 1.2, -2.1), (5.1, 1.5, 0.5), "water", name="gamelle_eau")]


def citrouille_geante():
    """Énorme citrouille de concours, plus large que sa case : sillons sombres, grosse queue, feuille et vrille."""
    c = octo(8, 8, 6.8, 0, 2, "pumpkin", "bas") + octo(8, 8, 8.4, 2, 11, "pumpkin", "chair") + octo(8, 8, 7, 11, 13.4, "pumpkin", "haut")
    c += octo(8, 8, 4.4, 13.4, 14.4, "pumpkin_dark", "collet")
    k = 0
    for sx in (-1, 1):                                         # un sillon dans chacun des huit creux de l'étoile
        for sz in (-1, 1):
            for a, b in ((8.4, 3.48), (3.48, 8.4)):
                x, z = 8 + sx * a, 8 + sz * b
                c.append(B((x - 0.45, 1.6, z - 0.45), (x + 0.45, 11.4, z + 0.45), "pumpkin_dark", name=f"sillon_{k}"))
                k += 1
    c += [B((7.2, 14.4, 7.2), (8.8, 18, 8.8), "leaf_dark", name="queue"), B((8.8, 16.8, 7.3), (11.8, 18.4, 8.7), "leaf_dark", name="queue_coude"),
          B((10, 13.5, 2.6), (15, 14.1, 7), "leaf", rot=("y", 22.5, [12.5, 13.8, 4.8]), name="feuille"),
          B((2.6, 13.45, 9.8), (6.6, 13.95, 10.4), "leaf_light", name="vrille"), B((2.6, 13.95, 9.8), (3.2, 15.4, 10.4), "leaf_light", name="vrille_bout")]
    return c


def pierre_tombale():
    """Stèle arrondie moussue, croix gravée, tertre de terre et quelques fleurs."""
    return [B((2, 0, 9.4), (14, 1.8, 15.4), "stone_dark", name="socle"),
            B((3, 1.8, 10.6), (13, 13, 13.8), "stone", name="stele"), B((4.2, 13, 10.6), (11.8, 14.8, 13.8), "stone", name="stele_haut"),
            B((5.8, 14.8, 10.6), (10.2, 16, 13.8), "stone", name="stele_cime"),
            B((7.4, 8, 10.46), (8.6, 14, 10.6), "stone_dark", name="croix"), B((5.8, 11, 10.48), (10.2, 12.2, 10.6), "stone_dark", name="croix_bras"),
            B((4.4, 5.4, 10.48), (11.6, 6, 10.6), "stone_dark", name="ligne_1"), B((5.2, 3.8, 10.48), (10.8, 4.4, 10.6), "stone_dark", name="ligne_2"),
            B((2.8, 1.8, 10.4), (5.6, 4.6, 12), "moss", name="mousse_1"), B((10.6, 11.4, 10.4), (13.2, 13.2, 14), "moss", name="mousse_2"),
            B((4.3, 14.8, 10.5), (5.8, 15.3, 13.9), "moss", name="mousse_3"),
            B((3.4, 0, 0.5), (12.6, 1, 9.4), "dirt", name="tertre"), B((4.6, 1, 1.8), (11.4, 1.7, 8.6), "dirt", name="tertre_haut"),
            B((5, 1.7, 6.6), (5.6, 4, 7.2), "leaf_dark", name="tige_1"), B((4.5, 4, 6.1), (6.1, 5.4, 7.7), "c_white", name="fleur_1"),
            B((9.6, 1.7, 5), (10.2, 3.4, 5.6), "leaf_dark", name="tige_2"), B((9.1, 3.4, 4.5), (10.7, 4.8, 6.1), "potion_violet", name="fleur_2"),
            B((1, 0, 10), (1.8, 3, 10.8), "leaf", name="herbe_1"), B((14.2, 0, 11.6), (15, 3.6, 12.4), "leaf_light", name="herbe_2"),
            B((12.8, 0, 7.4), (13.5, 2.4, 8.1), "leaf", name="herbe_3")]


def croix_tombe():
    """Croix celtique de pierre sur son socle à degrés, anneau autour de la croisée, mousse au pied."""
    c = [B((2.5, 0, 4.5), (13.5, 1.8, 12.5), "stone_dark", name="socle"), B((4, 1.8, 5.6), (12, 3.6, 11.4), "stone", name="socle_haut"),
         B((6.5, 3.6, 7), (9.5, 27, 10), "stone_light", name="fut"), B((2.4, 17.5, 7.1), (13.6, 20.5, 9.9), "stone_light", name="bras"),
         B((6.1, 27, 6.6), (9.9, 28.2, 10.4), "stone", name="coiffe"),
         B((7, 18, 6.8), (9, 20, 7), "stone_dark", name="bossage"),
         B((2.3, 1, 4.3), (6, 1.95, 7), "moss", name="mousse_1"), B((6.4, 3.6, 6.8), (8.4, 7, 7), "moss", name="mousse_2"),
         B((10.6, 1.8, 9), (12.2, 3.8, 11.6), "moss", name="mousse_3")]
    for i, (x, y, a) in enumerate(((5.7, 21.3, 45), (10.3, 21.3, -45), (5.7, 16.7, -45), (10.3, 16.7, 45))):
        c.append(B((x - 3.25, y - 0.5, 7.6), (x + 3.25, y + 0.5, 9.4), "stone", rot=("z", a, [x, y, 8.5]), name=f"anneau_{i}"))
    return c


def cercueil():
    """Cercueil de bois fermé, une case de large et deux de long : épaules larges, pied étroit vers -z, croix dorée."""
    segs = [(-14.5, -5, 4.4, 11.6), (-5, 3, 3.2, 12.8), (3, 10, 2, 14), (10, 15, 3.6, 12.4)]
    c = []
    for i, (za, zb, xa, xb) in enumerate(segs):
        c += [B((xa, 0, za), (xb, 5.6, zb), "oak_dark", name=f"caisse_{i}"),
              B((xa + 0.5, 5.6, za + (0.5 if i == 0 else 0)), (xb - 0.5, 6.8, zb - (0.5 if i == 3 else 0)), "oak", name=f"couvercle_{i}")]
    c += [B((7.3, 6.8, -6), (8.7, 7.1, 11), "gold", name="croix"), B((5, 6.8, 5.4), (11, 7.08, 6.8), "gold", name="croix_bras"),
          B((1.5, 2.6, 4.6), (2, 3.4, 8.4), "iron_dark", name="poignee_g"), B((14, 2.6, 4.6), (14.5, 3.4, 8.4), "iron_dark", name="poignee_d"),
          B((3.9, 2.6, -12), (4.4, 3.4, -8), "iron_dark", name="poignee_pied_g"), B((11.6, 2.6, -12), (12.1, 3.4, -8), "iron_dark", name="poignee_pied_d")]
    return c


def tas_buches():
    """Tas de bûches de deux cases, rangées en trois rangs entre deux piquets, hache plantée dessus."""
    c = [B((0, 0, 7), (1, 15.5, 9), "oak_dark", name="piquet_g"), B((31, 0, 7), (32, 15.5, 9), "oak_dark", name="piquet_d")]
    mats = ["oak_dark", "oak", "ebony"]
    k = 0
    for x0, n, y in ((1, 6, 0), (3.5, 5, 4.8), (6, 4, 9.6)):
        for i in range(n):
            x, za = x0 + i * 5, 2 + (sm_hash(7, k) % 4) * 0.25
            c += [B((x + 0.15, y, za), (x + 4.85, y + 4.8, 14.6 - (sm_hash(9, k) % 3) * 0.3), mats[(k * 2 + i) % 3], name=f"buche_{k}"),
                  B((x + 0.9, y + 0.8, za - 0.2), (x + 4.1, y + 4, za), "wood_pale", name=f"coupe_{k}")]
            k += 1
    c += [B((15.2, 13.4, 6.5), (16, 18, 9.5), "iron", name="hache"),
          B((15.1, 17, 7.6), (16.1, 18, 17), "oak_light", rot=("x", -22.5, [15.6, 17.5, 8]), name="hache_manche")]
    return c


def etal_marche():
    """Étal de marché de deux cases : auvent rayé rouge et blanc, trois cagettes de légumes et de fruits."""
    r = ("x", -22.5, [16, 27.4, 16])
    c = [B((0.5, 10, 2), (31.5, 11.6, 14), "oak", name="plateau"), B((2.2, 7.4, 2.6), (29.8, 10, 3.2), "oak_dark", name="ceinture"),
         B((0.6, 0, 1.6), (2.2, 21.6, 3.2), "oak_dark", name="poteau_av_g"), B((29.8, 0, 1.6), (31.4, 21.6, 3.2), "oak_dark", name="poteau_av_d"),
         B((0.6, 0, 13), (2.2, 26.2, 14.6), "oak_dark", name="poteau_ar_g"), B((29.8, 0, 13), (31.4, 26.2, 14.6), "oak_dark", name="poteau_ar_d"),
         B((0, 18, -1.1), (32, 20.3, -0.7), "c_red_dark", name="lambrequin")]
    for i in range(8):
        c.append(B((i * 4, 27, -2), (i * 4 + 4, 27.8, 16), "c_red" if i % 2 == 0 else "c_white", rot=r, name=f"auvent_{i}"))
    crates = [(2.8, "pumpkin", [("pumpkin", 0.6, 1, 3, 1.8), ("pumpkin_dark", 4, 3.4, 2.8, 1.5), ("pumpkin", 0.9, 4.4, 2.4, 1.3)]),
              (12, "leaf", [("leaf_light", 0.6, 0.8, 3.2, 1.9), ("leaf_light", 4.2, 3.6, 3, 1.7), ("lime", 4.6, 0.6, 2.2, 1.2)]),
              (21.2, "c_red", [("potion_red", 0.7, 3.8, 2.2, 1.5), ("c_yellow", 3.4, 0.9, 2.2, 1.4), ("potion_red", 5, 4, 2.2, 1.6)])]
    for i, (x, base, items) in enumerate(crates):
        c += [B((x, 11.6, 4), (x + 8, 14, 12), "oak_light", name=f"cagette_{i}"),
              B((x - 0.15, 12.4, 3.85), (x + 8.15, 13, 12.15), "oak_dark", name=f"cagette_latte_{i}"),
              B((x + 0.6, 14, 4.6), (x + 7.4, 14.6, 11.4), base, name=f"etalage_{i}")]
        for j, (m, dx, dz, s, h) in enumerate(items):
            c.append(B((x + dx, 14.6, 4 + dz), (x + dx + s, 14.6 + h, 4 + dz + s), m, name=f"legume_{i}_{j}"))
    return c


def caisse_simple(x0, y0, z0, s, h, name, mat="oak_light", rot=None):
    """Petite caisse à montants d'angle."""
    x1, y1, z1 = x0 + s, y0 + h, z0 + s
    c = [B((x0 + 0.4, y0 + 0.02, z0 + 0.4), (x1 - 0.4, y1 - 0.3, z1 - 0.4), mat, rot=rot, name=name),
         B((x0 + 1, y1 - 0.3, z0 + 1), (x1 - 1, y1 + 0.1, z1 - 1), "oak", rot=rot, name=name + "_couvercle")]
    for i, (x, z) in enumerate(((x0, z0), (x1 - 1.2, z0), (x0, z1 - 1.2), (x1 - 1.2, z1 - 1.2))):
        c.append(B((x, y0, z), (x + 1.2, y1, z + 1.2), "oak_dark", rot=rot, name=f"{name}_montant_{i}"))
    c += [B((x0 + 1.2, y1 - 1.2, z0 + 0.1), (x1 - 1.2, y1 - 0.05, z0 + 0.4), "oak_dark", rot=rot, name=name + "_lisse_haute"),
          B((x0 + 1.2, y0 + 0.05, z0 + 0.1), (x1 - 1.2, y0 + 1.2, z0 + 0.4), "oak_dark", rot=rot, name=name + "_lisse_basse")]
    return c


def caisses_pile():
    """Pile de trois caisses et un tonnelet, haute de près de deux cases."""
    c = caisse()
    c += caisse_simple(1.4, 15, 5.4, 9, 8.6, "caisse_2", "oak")
    c += caisse_simple(2.8, 23.7, 6.6, 6.4, 6, "caisse_3", "oak_light", ("y", 22.5, [6, 26.5, 9.8]))
    c += octo(12.2, 3.6, 2.4, 15.2, 21.4, "oak", "tonnelet") + octo(12.2, 3.6, 2.1, 15, 21.6, "oak_dark", "tonnelet_fonds")
    c += octo(12.2, 3.6, 2.6, 16.2, 17, "iron_dark", "tonnelet_cercle_bas") + octo(12.2, 3.6, 2.6, 19.6, 20.4, "iron_dark", "tonnelet_cercle_haut")
    return c


# ============================================================================================
#  Donjons
# ============================================================================================

def ossements():
    """Tas d'os : crâne de travers, cage thoracique, os longs épars."""
    c = tete_de_mort(8.2, 0, 4.6, 0.9, "crane", ("y", -22.5, [10.5, 2.5, 7]))
    c += os_long(1.6, 4.4, 5.5, "os_1", ("y", 22.5, [4.4, 0.7, 4.8]))
    c += os_long(9.5, 12.4, 5, "os_2", ("y", -22.5, [12, 0.7, 12.8]), 0.02)
    c += os_long(5, 1.2, 7, "os_3", None, 0.04)
    c += [B((4.6, 0, 8.6), (5.4, 0.9, 14.6), "bone", name="colonne"),
          B((4.2, 0, 14.6), (5.8, 1.5, 15.6), "bone", name="vertebre")]
    for i, z in enumerate((9.2, 11, 12.8)):
        c += [B((2.2, 0, z), (2.9, 3.6, z + 0.7), "bone", name=f"cote_g_{i}"), B((7.1, 0, z), (7.8, 3.6, z + 0.7), "bone", name=f"cote_d_{i}"),
              B((2.2, 3.6, z), (7.8, 4.3, z + 0.7), "bone", name=f"cote_{i}")]
    return c


def squelette_enchaine():
    """Squelette pendu au mur par les poignets, tête tombée sur la poitrine (mural, haut de deux cases)."""
    c = tete_de_mort(5.7, 23.4, 10.8, 0.92, "crane", ("x", -22.5, [8, 23.4, 14]))
    c += [B((7.4, 10.6, 13.6), (8.6, 23.4, 14.8), "bone", name="colonne"), B((4.6, 21.4, 13.4), (11.4, 22.6, 14.9), "bone", name="clavicules"),
          B((5.4, 8.8, 13.2), (10.6, 11, 15), "bone", name="bassin"), B((7.2, 9.2, 13.06), (8.8, 10.2, 13.2), "black", name="bassin_jour"),
          B((7.5, 13.4, 12.2), (8.5, 20.4, 12.4), "bone", name="sternum"),
          B((3.8, 21.6, 13.6), (4.8, 30.4, 14.6), "bone", rot=("z", 22.5, [4.3, 21.6, 14.1]), name="bras_g"),
          B((11.2, 21.6, 13.6), (12.2, 30.4, 14.6), "bone", rot=("z", -22.5, [11.7, 21.6, 14.1]), name="bras_d"),
          B((3.4, 27.6, 13.3), (5.2, 28.8, 14.9), "iron_dark", rot=("z", 22.5, [4.3, 21.6, 14.1]), name="menotte_g"),
          B((10.8, 27.6, 13.3), (12.6, 28.8, 14.9), "iron_dark", rot=("z", -22.5, [11.7, 21.6, 14.1]), name="menotte_d"),
          B((0, 29.6, 15), (2.6, 32, 16), "iron_dark", name="platine_g"), B((13.4, 29.6, 15), (16, 32, 16), "iron_dark", name="platine_d"),
          B((0.8, 28.6, 14.2), (1.8, 31, 15), "iron", name="maillon_g"), B((14.2, 28.6, 14.2), (15.2, 31, 15), "iron", name="maillon_d"),
          B((5.6, 1.6, 13.6), (6.6, 8.8, 14.6), "bone", name="jambe_g"), B((9.4, 1.6, 13.6), (10.4, 8.8, 14.6), "bone", name="jambe_d"),
          B((5.4, 4.8, 13.4), (6.8, 5.8, 14.8), "bone", name="genou_g"), B((9.2, 4.8, 13.4), (10.6, 5.8, 14.8), "bone", name="genou_d"),
          B((5.4, 0.6, 12), (6.8, 1.6, 14.8), "bone", name="pied_g"), B((9.2, 0.6, 12), (10.6, 1.6, 14.8), "bone", name="pied_d")]
    for i, y in enumerate((13.6, 15.5, 17.4, 19.3)):
        w = 2.6 + min(i, 2) * 0.35
        c.append(B((8 - w, y, 12.4), (8 + w, y + 1, 14.7), "bone", name=f"cote_{i}"))
    return c


def menotte(cx, cz, y, name):
    """Menotte de fer pendue sous une chaîne (anneau carré, haut en y)."""
    return [B((cx - 1.8, y - 0.7, cz - 0.5), (cx + 1.8, y, cz + 0.5), "iron", name=name + "_haut"),
            B((cx - 1.8, y - 3.3, cz - 0.5), (cx - 1.1, y - 0.7, cz + 0.5), "iron", name=name + "_g"),
            B((cx + 1.1, y - 3.3, cz - 0.5), (cx + 1.8, y - 0.7, cz + 0.5), "iron", name=name + "_d"),
            B((cx - 1.8, y - 4, cz - 0.5), (cx + 1.8, y - 3.3, cz + 0.5), "iron", name=name + "_bas")]


def chaines():
    """Suspendu sous la case : platine au plafond, trois chaînes de longueurs inégales, deux menottes et un crochet."""
    c = [B((2.5, 15.2, 5.5), (13.5, 16, 10.5), "iron_dark", name="platine"),
         B((4, 14.4, 7.2), (5.6, 15.2, 8.8), "iron", name="anneau_1"), B((7.2, 14.4, 6.4), (8.8, 15.2, 8), "iron", name="anneau_2"),
         B((10.6, 14.4, 7.6), (12.2, 15.2, 9.2), "iron", name="anneau_3")]
    c += chaine(4.8, 8, 14.8, 8, name="chaine_1") + menotte(4.8, 8, -5.3, "menotte_1")
    c += chaine(8, 7.2, 14.8, 4, name="chaine_2")
    c += chaine(11.4, 8.4, 14.8, 10, name="chaine_3") + menotte(11.4, 8.4, -10.3, "menotte_2")
    c += [B((7.6, 2.2, 6.8), (8.4, 4.7, 7.6), "iron", name="crochet_tige"), B((7.6, 1.4, 6.8), (10, 2.2, 7.6), "iron", name="crochet_bas"),
          B((9.2, 2.2, 6.8), (10, 3.6, 7.6), "iron", name="crochet_pointe")]
    return c


def cocon():
    """Cocon de soie d'araignée : une proie emmaillotée debout, dont dépasse une botte, pendue à son fil."""
    c = octo(8, 8, 2.6, 0, 3, "web", "bas") + octo(8, 8, 4.2, 3, 9, "web", "ventre_bas") + octo(8, 8, 4.8, 9, 17, "web", "ventre")
    c += octo(8, 8, 4, 17, 21.4, "web", "epaules") + octo(8, 8, 2.8, 21.4, 24.4, "web", "tete")
    c += octo(8, 8, 4.95, 11, 11.8, "web_dark", "lien_1") + octo(8, 8, 4.95, 14.6, 15.4, "web_dark", "lien_2")
    c += octo(8, 8, 4.35, 5.4, 6.2, "web_dark", "lien_3") + octo(8, 8, 4.15, 18.6, 19.4, "web_dark", "lien_4")
    c += [B((7.6, 24.4, 7.6), (8.4, 32, 8.4), "web_dark", name="fil"),
          B((6.6, 0, 3.4), (9.4, 2.2, 6.2), "leather", name="botte"),
          B((2.4, 0, 7.7), (3, 8, 8.3), "web", rot=("z", -22.5, [2.7, 0, 8]), name="hauban_o"),
          B((13, 0, 7.7), (13.6, 8, 8.3), "web", rot=("z", 22.5, [13.3, 0, 8]), name="hauban_e"),
          B((7.7, 0, 13), (8.3, 8, 13.6), "web", rot=("x", -22.5, [8, 0, 13.3]), name="hauban_s"),
          B((0.6, 0, 6.6), (4, 0.3, 9.4), "web_dark", name="toile_sol_o"), B((12, 0, 6.6), (15.4, 0.3, 9.4), "web_dark", name="toile_sol_e")]
    return c


def oeufs_araignee():
    """Grappe d'œufs blanchâtres sur un lit de toile, deux petites araignées déjà écloses."""
    c = [B((1.5, 0, 1.5), (14.5, 0.4, 14.5), "web", name="toile"),
         B((1.5, 0.02, 1.5), (14.5, 0.38, 14.5), "web", rot=("y", 45, [8, 0.2, 8]), name="toile_45"),
         B((-2, 0, 7.6), (18, 0.25, 8.4), "web_dark", name="fil_x"), B((7.6, 0, -2), (8.4, 0.24, 18), "web_dark", name="fil_z")]
    eggs = [(8, 8, 2.6, 5.6), (4.2, 6, 1.9, 4), (11.6, 5.6, 2.0, 4.4), (5.4, 11.4, 2.1, 4.6), (11, 11, 1.8, 3.8), (8, 3.4, 1.5, 3.2),
            (2.6, 10, 1.3, 2.7), (13.4, 8.6, 1.3, 2.9), (8.2, 13.6, 1.4, 3)]
    for i, (x, z, r, h) in enumerate(eggs):
        c += [B((x - r, 0.4, z - r), (x + r, 0.4 + h * 0.8, z + r), "egg", name=f"oeuf_{i}"),
              B((x - r * 0.65, 0.4 + h * 0.8, z - r * 0.65), (x + r * 0.65, 0.4 + h, z + r * 0.65), "egg", name=f"oeuf_{i}_haut")]
    c += [B((1.6, 0.4, 3), (2.8, 1.1, 4.4), "black", name="araignee_1"), B((1, 0.5, 3.4), (3.4, 0.8, 3.7), "black", name="araignee_1_pattes"),
          B((12.8, 0.4, 12.6), (14, 1.1, 14), "black", name="araignee_2"), B((12.2, 0.5, 13.2), (14.6, 0.8, 13.5), "black", name="araignee_2_pattes"),
          B((7.4, 6, 7.4), (8.6, 6.3, 8.6), "web_dark", name="voile")]
    return c


def statue_serpent():
    """Cobra de pierre dressé sur ses anneaux, capuchon déployé, gueule ouverte, yeux d'émeraude qui luisent."""
    jaw = ("x", -22.5, [8, 23.2, 8.6])
    c = [B((2, 0, 2), (14, 2.6, 14), "stone_dark", name="socle"), B((3, 2.6, 3), (13, 4.2, 13), "stone", name="plinthe")]
    c += octo(8, 8.4, 4.6, 4.2, 7, "stone", "anneau_1") + octo(8, 8.8, 3.6, 7, 9.6, "stone_light", "anneau_2") + octo(8, 9.2, 2.6, 9.6, 12, "stone", "anneau_3")
    c += [B((6.5, 12, 8), (9.5, 17, 11), "stone_light", name="cou_bas"), B((6.5, 17, 6.6), (9.5, 23.4, 9.6), "stone_light", name="cou_haut"),
          B((3.4, 15.6, 9), (12.6, 25, 10.2), "stone", name="capuchon"), B((4.8, 13.4, 9.05), (11.2, 15.6, 10.15), "stone", name="capuchon_bas"),
          B((4.8, 25, 9.05), (11.2, 26.2, 10.15), "stone", name="capuchon_haut"),
          B((4.4, 17, 8.86), (5.6, 23.6, 9), "stone_dark", name="capuchon_marque_g"), B((10.4, 17, 8.86), (11.6, 23.6, 9), "stone_dark", name="capuchon_marque_d"),
          # tête plate et large, mâchoire ouverte
          B((5.8, 23.4, 3.4), (10.2, 26, 9.4), "stone_light", name="tete"), B((6.4, 23.6, 1.6), (9.6, 25.4, 3.4), "stone_light", name="museau"),
          B((6.3, 22.3, 2), (9.7, 23.2, 8.6), "stone", rot=jaw, name="machoire"),
          B((6.9, 23.2, 3), (9.1, 23.3, 8), "c_red", rot=jaw, name="gueule"),
          B((7.7, 23.3, 0.4), (8.3, 23.6, 4), "c_red", rot=jaw, name="langue"),
          B((6.7, 21.8, 2), (7.2, 23.6, 2.5), "bone", name="croc_g"), B((8.8, 21.8, 2), (9.3, 23.6, 2.5), "bone", name="croc_d"),
          B((5.8, 24.3, 3.26), (6.4, 25.5, 3.4), "emerald_glow", name="oeil_g"), B((9.6, 24.3, 3.26), (10.2, 25.5, 3.4), "emerald_glow", name="oeil_d"),
          B((5.66, 24.3, 3.4), (5.8, 25.5, 5.2), "emerald_glow", name="oeil_cote_g"), B((10.2, 24.3, 3.4), (10.34, 25.5, 5.2), "emerald_glow", name="oeil_cote_d"),
          B((9.4, 4.2, 3.4), (12.9, 5.6, 5), "stone_light", name="queue"),
          B((7, 0.8, 1.86), (9, 1.8, 2), "emerald_glow", name="gemme")]
    for i, y in enumerate((12.8, 14.6, 17.6, 19.4, 21.2)):      # écailles du ventre
        z = 8 if y < 17 else 6.6
        c.append(B((6.9, y, z - 0.14), (9.1, y + 0.8, z), "stone_dark", name=f"ecaille_{i}"))
    return c


def wagonnet():
    """Wagonnet de mine sur un bout de voie, plein de minerai où brillent des pépites."""
    c = [B((0, 0, 1.5), (16, 0.7, 3.5), "oak_dark", name="traverse_1"), B((0, 0, 7), (16, 0.7, 9), "oak_dark", name="traverse_2"),
         B((0, 0, 12.5), (16, 0.7, 14.5), "oak_dark", name="traverse_3"),
         B((1.7, 0.7, 0), (2.7, 1.5, 16), "iron", name="rail_g"), B((13.3, 0.7, 0), (14.3, 1.5, 16), "iron", name="rail_d")]
    for i, (x, z) in enumerate(((1.5, 4.2), (13.1, 4.2), (1.5, 11.8), (13.1, 11.8))):
        c += roue_x(x, x + 1.4, 3.7, z, 2.2, "iron_dark", f"roue_{i}")[:2]
    c += [B((2.9, 3, 3.4), (13.1, 4.2, 12.6), "iron_dark", name="chassis"),
          B((3, 4.2, 1.4), (13, 11, 14.6), "iron", name="benne"), B((2.4, 11, 0.9), (13.6, 12.2, 15.1), "iron_dark", name="rebord"),
          B((2.8, 6.6, 1.2), (13.2, 7.6, 14.8), "iron_dark", name="cerclage"),
          B((7.2, 5, 14.6), (8.8, 6.2, 16), "iron_dark", name="attelage_ar"), B((7.2, 5, 0), (8.8, 6.2, 1.4), "iron_dark", name="attelage_av"),
          B((3.6, 11.6, 2), (12.4, 13.2, 14), "stone_dark", name="minerai"),
          B((4, 13.2, 3.4), (8, 15, 7.4), "stone", name="bloc_1"), B((8.4, 13.2, 6), (12, 14.6, 10), "stone_dark", name="bloc_2"),
          B((5, 13.2, 9), (9, 15.6, 12.6), "stone", name="bloc_3"),
          B((5, 15, 4.4), (6.4, 15.6, 5.8), "gold", name="pepite_1"), B((9.4, 14.6, 7), (11, 15.3, 8.4), "gold", name="pepite_2"),
          B((6, 15.6, 10), (7.6, 16.3, 11.4), "crystal_blue", name="gemme"), B((9.6, 13.2, 11), (11.2, 14.2, 12.6), "gold", name="pepite_3")]
    return c


def pioches():
    """Outils de mineur appuyés au mur du fond : deux pioches et une pelle, lanterne allumée posée devant."""
    r1, r2 = ("x", 22.5, [8, 0, 6]), ("x", 22.5, [8, 0, 4.5])
    return [B((2.9, 0, 5.4), (4.1, 24, 6.6), "oak", rot=r1, name="manche_1"), B((-0.5, 20.6, 5.2), (7.5, 22.4, 6.8), "iron", rot=r1, name="fer_1"),
            B((-1.6, 19.8, 5.5), (-0.5, 21.6, 6.5), "iron_dark", rot=r1, name="pointe_1_g"), B((7.5, 19.8, 5.5), (8.6, 21.6, 6.5), "iron_dark", rot=r1, name="pointe_1_d"),
            B((8.6, 0, 3.9), (9.8, 19.6, 5.1), "oak_dark", rot=r2, name="manche_2"), B((5.2, 16.2, 3.7), (13.2, 18, 5.3), "iron", rot=r2, name="fer_2"),
            B((4.1, 15.4, 4), (5.2, 17.2, 5), "iron_dark", rot=r2, name="pointe_2_g"), B((13.2, 15.4, 4), (14.3, 17.2, 5), "iron_dark", rot=r2, name="pointe_2_d"),
            B((12.9, 4, 5.5), (13.9, 23, 6.5), "oak_light", rot=r1, name="pelle_manche"), B((11.8, 0, 5.6), (15, 5, 6.4), "iron", rot=r1, name="pelle"),
            B((12.2, 23, 5.4), (14.6, 24, 6.6), "oak_dark", rot=r1, name="pelle_poignee"),
            # lanterne
            B((2, 0, 0.8), (5.6, 0.8, 4.4), "iron_dark", name="lanterne_socle"), B((2.6, 0.8, 1.4), (5, 5, 3.8), "fire_core", name="lanterne_flamme"),
            B((2, 5, 0.8), (5.6, 5.8, 4.4), "iron_dark", name="lanterne_chapeau"), B((3, 5.8, 1.8), (4.6, 6.6, 3.4), "iron", name="lanterne_bouton"),
            B((2.6, 6.6, 2.3), (5, 8.4, 2.9), "iron_dark", name="lanterne_anse"), B((3.2, 7, 2.2), (4.4, 7.8, 3), "black", name="lanterne_jour"),
            B((2.2, 0.8, 1), (2.8, 5, 1.6), "iron_dark", name="lanterne_montant_0"), B((4.8, 0.8, 1), (5.4, 5, 1.6), "iron_dark", name="lanterne_montant_1"),
            B((2.2, 0.8, 3.6), (2.8, 5, 4.2), "iron_dark", name="lanterne_montant_2"), B((4.8, 0.8, 3.6), (5.4, 5, 4.2), "iron_dark", name="lanterne_montant_3"),
            # bloc de minerai
            B((10.4, 0, 0.6), (14, 2.6, 3.8), "stone_dark", name="minerai"), B((11.2, 2.6, 1.2), (12.6, 3.3, 2.6), "gold", name="pepite")]


def tas_or():
    """Tas de pièces d'or : lingots empilés, calice d'argent, gemmes et pièces éparses."""
    c = octo(8, 8, 6.4, 0, 2, "gold", "tas_1") + octo(9, 9.4, 4.2, 2, 4.2, "gold_dark", "tas_2") + octo(9, 9.6, 2.8, 4.2, 6.2, "gold", "tas_3")
    c += [B((7.8, 6.2, 8.4), (10.2, 7.4, 10.8), "gold_dark", name="tas_4"),
          B((2, 2, 1.8), (6.6, 3.3, 3.4), "gold", name="lingot_1"), B((2.4, 2, 3.7), (7, 3.3, 5.3), "gold", name="lingot_2"),
          B((2.6, 3.3, 2.6), (6.4, 4.6, 4.4), "core_gold", name="lingot_3"),
          B((11.2, 2, 3.4), (13.6, 2.6, 5.8), "silver_dark", name="calice_pied"), B((11.9, 2.6, 4.1), (12.9, 4.6, 5.1), "silver", name="calice_tige"),
          B((10.9, 4.6, 3.1), (13.9, 7.4, 6.1), "silver", name="calice"), B((10.7, 7.4, 2.9), (14.1, 7.9, 6.3), "silver_dark", name="calice_levre"),
          B((11.9, 5.4, 2.96), (12.9, 6.4, 3.1), "potion_red", name="calice_gemme"),
          B((8.4, 7.4, 9), (9.6, 8.6, 10.2), "crystal_violet", rot=("y", 45, [9, 8, 9.6]), name="gemme_1"),
          B((4.6, 4.2, 9), (6, 5.4, 10.4), "ice", name="gemme_2"), B((11.4, 4.2, 11), (12.6, 5.2, 12.2), "potion_red", name="gemme_3"),
          B((0.2, 0, 11.4), (1.8, 0.3, 13), "gold", name="piece_1"), B((13.8, 0, 14), (15.2, 0.3, 15.4), "gold", name="piece_2"),
          B((14.2, 0, 0.6), (15.6, 0.3, 2), "gold_dark", name="piece_3"),
          B((3.2, 2, 11), (4.8, 4.4, 12.6), "gold_dark", name="pile_pieces")]
    return c


def cage_fer():
    """Cage de fer à barreaux, serrure sur le devant, un crâne et des os au fond."""
    c = [B((1.5, 0, 1.5), (14.5, 1.4, 14.5), "iron_dark", name="fond"), B((1.5, 23, 1.5), (14.5, 24.4, 14.5), "iron_dark", name="toit"),
         B((6.8, 24.4, 6.8), (9.2, 25.4, 9.2), "iron", name="bouton"), B((6.6, 25.4, 7.5), (9.4, 27.8, 8.5), "iron_dark", name="anneau"),
         B((7.5, 25.9, 7.4), (8.5, 26.9, 8.6), "black", name="anneau_jour"),
         B((1.7, 11.6, 1.7), (14.3, 12.6, 2.5), "iron_dark", name="ceinture_av"), B((1.7, 11.6, 13.5), (14.3, 12.6, 14.3), "iron_dark", name="ceinture_ar"),
         B((1.7, 11.62, 2.5), (2.5, 12.58, 13.5), "iron_dark", name="ceinture_g"), B((13.5, 11.62, 2.5), (14.3, 12.58, 13.5), "iron_dark", name="ceinture_d"),
         B((6.8, 10.4, 1.3), (9.2, 13.8, 1.7), "gold_dark", name="serrure"), B((7.6, 11.4, 1.16), (8.4, 12.4, 1.3), "black", name="serrure_trou")]
    pos, k = [1.8, 4.75, 7.7, 10.65, 13.6], 0
    for i, a in enumerate(pos):
        for x, z in ((a, 1.8), (a, 13.6)) + (((1.8, a), (13.6, a)) if 0 < i < 4 else ()):
            c.append(B((x, 1.4, z), (x + 0.6, 23, z + 0.6), "iron", name=f"barreau_{k}"))
            k += 1
    c += tete_de_mort(5.2, 1.4, 6.4, 0.8, "crane", ("y", 22.5, [7.2, 3, 8.4]))
    c += os_long(8.6, 10.6, 3.6, "os_1", ("y", -22.5, [10.4, 2, 11]), 1.4) + os_long(4.4, 3.8, 5, "os_2", None, 1.42)
    return c


def autel():
    """Autel de pierre de deux cases : nappe violette, grimoire ouvert, calice, crâne, quatre bougies, runes qui luisent."""
    c = [B((1, 0, 2), (31, 2, 14), "stone_dark", name="degre"),
         B((3, 2, 3.4), (10, 11, 12.6), "stone", name="pilier_g"), B((22, 2, 3.4), (29, 11, 12.6), "stone", name="pilier_d"),
         B((10, 2, 5), (22, 11, 11), "stone_dark", name="ame"), B((0, 11, 1), (32, 14, 15), "stone_light", name="dalle"),
         B((10.5, 14, 1.2), (21.5, 14.3, 14.8), "c_purple", name="nappe"), B((10.5, 6.5, 0.6), (21.5, 14.25, 1), "c_purple", name="nappe_pan"),
         B((10.3, 6.5, 0.5), (21.7, 7.3, 1.1), "gold", name="nappe_galon"),
         B((14.6, 9, 0.46), (17.4, 11.8, 0.6), "gold", rot=("z", 45, [16, 10.4, 0.53]), name="nappe_signe"),
         B((5.6, 5, 3.26), (7.4, 8.4, 3.4), "core_violet", name="rune_g"), B((24.6, 5, 3.26), (26.4, 8.4, 3.4), "core_violet", name="rune_d"),
         B((11.5, 14.3, 4.5), (20.5, 15, 11.5), "leather", name="grimoire"),
         B((11.9, 15, 4.9), (15.8, 15.4, 11.1), "parchment", name="page_g"), B((16.2, 15, 4.9), (20.1, 15.4, 11.1), "parchment", name="page_d"),
         B((15.8, 15, 3.6), (16.2, 15.25, 11.1), "c_red", name="signet"),
         B((4.4, 14, 5), (7.6, 14.6, 8.2), "silver_dark", name="calice_pied"), B((5.4, 14.6, 6), (6.6, 16.4, 7.2), "silver", name="calice_tige"),
         B((4.2, 16.4, 4.8), (7.8, 18.6, 8.4), "silver", name="calice"), B((4.7, 18.6, 5.3), (7.3, 18.9, 7.9), "potion_red", name="calice_vin")]
    c += tete_de_mort(24, 14, 5.4, 0.8, "crane", ("y", 22.5, [26, 16, 7.6]))
    c += candle(2.5, 12, 14, 5, 0.7, "bougie_1") + candle(5, 12.6, 14, 3.4, 0.6, "bougie_2")
    c += candle(29.5, 12, 14, 5.4, 0.7, "bougie_3") + candle(27, 12.8, 14, 3.6, 0.6, "bougie_4")
    return c


def sarcophage():
    """Sarcophage de pierre, une case de large et deux de long : cuve à pilastres, gisant sculpté tenant son épée."""
    z0, z1 = -15.0, 16.0
    c = [B((0.6, 0, z0), (15.4, 2, z1), "stone_dark", name="socle"), B((1.8, 2, z0 + 1), (14.2, 9, z1 - 1), "stone", name="cuve"),
         B((1, 9, z0 + 0.4), (15, 11, z1 - 0.4), "stone_light", name="couvercle"),
         B((2.4, 11, z0 + 1.6), (13.6, 11.8, z1 - 1.6), "stone", name="couvercle_haut"),
         B((5, 11.8, -11), (11, 13.6, 7), "stone_light", name="gisant"),
         B((5.8, 11.8, 7.6), (10.2, 14.6, 12), "stone_light", name="gisant_tete"), B((4.6, 11.8, 7), (11.4, 12.6, 13), "stone_dark", name="coussin"),
         B((5.4, 11.8, -13), (10.6, 14.8, -11), "stone_light", name="gisant_pieds"),
         B((7.5, 13.6, -8), (8.5, 14.1, 4), "stone_dark", name="epee"), B((6, 13.6, 1.4), (10, 14.05, 2.4), "stone_dark", name="epee_garde"),
         B((6.4, 13.6, 4), (9.6, 14.4, 6), "stone", name="mains"),
         B((5.5, 4, z0 + 0.86), (10.5, 7, z0 + 1), "gold_dark", name="cartouche")]
    for i, z in enumerate((-13, -6.2, 0.6, 7.4, 13.2)):
        c.append(B((1.4, 2, z), (14.6, 9, z + 1.4), "stone_light", name=f"pilastre_{i}"))
    for i, z in enumerate((-9.4, -2.6, 4.2, 10.6)):
        c.append(B((1.66, 4, z), (14.34, 7, z + 1.4), "gold_dark", name=f"motif_{i}"))
    return c


def ancre():
    """Ancre de navire rouillée appuyée contre le mur du fond, bout de chaîne au sol."""
    r = ("x", 22.5, [8, 0, 4.5])
    c = [B((7, 2, 3.6), (9, 24, 5.4), "rust", rot=r, name="verge"), B((2, 20.4, 3.4), (14, 22, 5.6), "oak_dark", rot=r, name="jas"),
         B((1.4, 19.9, 3.2), (2.4, 22.5, 5.8), "rust_dark", rot=r, name="jas_embout_g"), B((13.6, 19.9, 3.2), (14.6, 22.5, 5.8), "rust_dark", rot=r, name="jas_embout_d"),
         B((6, 24, 4), (10, 25, 5), "rust_dark", rot=r, name="organeau_bas"), B((6, 27, 4), (10, 28, 5), "rust_dark", rot=r, name="organeau_haut"),
         B((6, 25, 4), (7, 27, 5), "rust_dark", rot=r, name="organeau_g"), B((9, 25, 4), (10, 27, 5), "rust_dark", rot=r, name="organeau_d"),
         B((2.5, 1, 3.5), (13.5, 3.2, 5.5), "rust", rot=r, name="bras"),
         B((1.2, 3.2, 3.6), (3.4, 7, 5.4), "rust", rot=r, name="patte_g"), B((12.6, 3.2, 3.6), (14.8, 7, 5.4), "rust", rot=r, name="patte_d"),
         B((0.2, 7, 3.4), (4, 9, 5.6), "rust_dark", rot=r, name="bec_g"), B((12, 7, 3.4), (15.8, 9, 5.6), "rust_dark", rot=r, name="bec_d"),
         B((1.4, 9, 3.6), (2.6, 10.4, 5.4), "rust_dark", rot=r, name="pointe_g"), B((13.4, 9, 3.6), (14.6, 10.4, 5.4), "rust_dark", rot=r, name="pointe_d"),
         B((7.2, 0, 3.8), (8.8, 2, 5.2), "rust_dark", rot=r, name="diamant")]
    for i in range(5):
        flat = i % 2 == 0
        c.append(B((2 + i * 2.4, 0, 0.4 if flat else 0.9), (5 + i * 2.4, 0.7 if flat else 1.7, 2.2 if flat else 1.6), "iron_dark", name=f"maillon_{i}"))
    return c


def barre_navire():
    """Barre à roue de navire sur sa colonne : roue à huit rayons face à -z, moyeu de laiton."""
    cx, cy = 8.0, 16.1
    c = [B((3.5, 0, 6.4), (12.5, 1.6, 14.4), "oak_dark", name="socle"), B((5.6, 1.6, 8), (10.4, 13, 12.8), "oak", name="colonne"),
         B((5.2, 13, 7.6), (10.8, 14.4, 13.2), "oak_dark", name="chapiteau"), B((6.4, 14.4, 6.6), (9.6, 18.4, 12.4), "oak", name="boite"),
         B((6.6, cy - 1.4, 4.7), (9.4, cy + 1.4, 6.6), "gold_dark", name="moyeu"), B((7.4, cy - 0.6, 4.3), (8.6, cy + 0.6, 4.7), "gold", name="moyeu_bouton"),
         # jante octogonale
         B((cx - 2.5, cy + 5, 5), (cx + 2.5, cy + 6, 6), "oak_dark", name="jante_haut"), B((cx - 2.5, cy - 6, 5), (cx + 2.5, cy - 5, 6), "oak_dark", name="jante_bas"),
         B((cx - 6, cy - 2.5, 5), (cx - 5, cy + 2.5, 6), "oak_dark", name="jante_g"), B((cx + 5, cy - 2.5, 5), (cx + 6, cy + 2.5, 6), "oak_dark", name="jante_d"),
         # rayons, qui dépassent en poignées
         B((cx - 0.4, cy - 8, 5.2), (cx + 0.4, cy + 8, 5.8), "oak", name="rayon_v"), B((cx - 8, cy - 0.4, 5.22), (cx + 8, cy + 0.4, 5.78), "oak", name="rayon_h")]
    for i, a in enumerate((45, -45)):
        c += [B((cx - 2.5, cy + 5, 5.03), (cx + 2.5, cy + 6, 5.97), "oak_dark", rot=("z", a, [cx, cy, 5.5]), name=f"jante_haut_{i}"),
              B((cx - 2.5, cy - 6, 5.03), (cx + 2.5, cy - 5, 5.97), "oak_dark", rot=("z", a, [cx, cy, 5.5]), name=f"jante_bas_{i}"),
              B((cx - 0.4, cy - 8, 5.24 + i * 0.02), (cx + 0.4, cy + 8, 5.76 - i * 0.02), "oak", rot=("z", a, [cx, cy, 5.5]), name=f"rayon_{i}")]
    return c


def hamac():
    """Hamac de toile rayée tendu entre deux poteaux, une case de large et deux de long (tête vers +z)."""
    ra, rb = ("x", 22.5, [8, 7.45, -6]), ("x", -22.5, [8, 7.45, 7])
    return [B((7, 0, -15), (9, 15, -13), "oak_dark", name="poteau_av"), B((7, 0, 14), (9, 15, 16), "oak_dark", name="poteau_ar"),
            B((4, 0, -15.6), (12, 1.2, -12.4), "oak_dark", name="pied_av"), B((4, 0, 13.4), (12, 1.2, 16.6), "oak_dark", name="pied_ar"),
            B((6.6, 15, -15.4), (9.4, 16, -12.6), "oak", name="chapeau_av"), B((6.6, 15, 13.6), (9.4, 16, 16.4), "oak", name="chapeau_ar"),
            B((2.6, 7, -6), (13.4, 7.9, 7), "c_cream", name="toile"),
            B((2.6, 7, -13), (13.4, 7.9, -6), "c_cream", rot=ra, name="toile_av"), B((2.6, 7, 7), (13.4, 7.9, 14), "c_cream", rot=rb, name="toile_ar"),
            B((2.5, 6.95, -3.5), (13.5, 7.95, -1.5), "c_red", name="raie_1"), B((2.5, 6.95, 2), (13.5, 7.95, 4), "c_red", name="raie_2"),
            B((2.5, 6.95, -10.5), (13.5, 7.95, -8.5), "c_red", rot=ra, name="raie_av"), B((2.5, 6.95, 9.5), (13.5, 7.95, 11.5), "c_red", rot=rb, name="raie_ar"),
            B((4, 7.9, 8), (12, 9.6, 12.4), "c_white", rot=rb, name="oreiller"),
            B((6.4, 9.2, -13.6), (9.6, 11, -12.2), "rope", name="amarre_av"), B((6.4, 9.2, 13.2), (9.6, 11, 14.6), "rope", name="amarre_ar"),
            B((3, 7.9, -5), (13, 8.6, -0.5), "c_blue", name="couverture")]


def amphore():
    """Poteries de terre cuite : grande amphore à deux anses, jarre ventrue à couvercle, pot renversé."""
    ax, az = 5.0, 10.4
    c = octo(ax, az, 1.5, 0, 1.4, "terracotta_dark", "pied") + octo(ax, az, 3, 1.4, 4, "terracotta", "panse_bas") + octo(ax, az, 3.6, 4, 9.5, "terracotta", "panse")
    c += octo(ax, az, 2.8, 9.5, 12, "terracotta", "epaule") + octo(ax, az, 1.4, 12, 16, "terracotta", "col") + octo(ax, az, 2, 16, 17, "terracotta_dark", "levre")
    c += octo(ax, az, 3.75, 6, 7.2, "c_black", "frise")
    c += [B((ax - 3.6, 11, az - 0.6), (ax - 2.6, 15.4, az + 0.6), "terracotta_dark", name="anse_g"),
          B((ax - 2.6, 14.4, az - 0.6), (ax - 1.4, 15.4, az + 0.6), "terracotta_dark", name="anse_g_haut"),
          B((ax + 2.6, 11, az - 0.6), (ax + 3.6, 15.4, az + 0.6), "terracotta_dark", name="anse_d"),
          B((ax + 1.4, 14.4, az - 0.6), (ax + 2.6, 15.4, az + 0.6), "terracotta_dark", name="anse_d_haut")]
    jx, jz = 12.2, 4.4
    c += octo(jx, jz, 2.2, 0, 1, "terracotta_dark", "jarre_pied") + octo(jx, jz, 3.2, 1, 7, "terracotta", "jarre")
    c += octo(jx, jz, 2.4, 7, 8.4, "terracotta", "jarre_col") + octo(jx, jz, 2.8, 8.4, 9.2, "terracotta_dark", "jarre_levre")
    c += octo(jx, jz, 3.35, 3.4, 4.4, "c_cream", "jarre_frise")
    c += [B((jx - 1.8, 9.2, jz - 1.8), (jx + 1.8, 9.8, jz + 1.8), "oak", name="jarre_couvercle"),
          B((jx - 0.5, 9.8, jz - 0.5), (jx + 0.5, 10.6, jz + 0.5), "oak_dark", name="jarre_bouton"),
          # pot renversé, grain répandu
          B((1.2, 0.7, 1), (6, 4.1, 4.4), "terracotta", name="pot"),
          B((1.25, 0.7, 1), (5.95, 4.1, 4.4), "terracotta", rot=("x", 45, [3.6, 2.4, 2.7]), name="pot_45"),
          B((6, 1.4, 1.7), (7.2, 3.4, 3.7), "terracotta_dark", name="pot_col"),
          B((7.2, 0, 1.2), (9.8, 0.4, 4.2), "hay", name="grain"), B((7.2, 0.4, 2), (8.6, 0.8, 3.4), "hay", name="grain_tas")]
    return c


def stalagmite(cx, cz, r, h, name, rot=None):
    """Stalagmite : quatre tronçons de pierre qui s'affinent."""
    out, y = [], 0.0
    for i, (k, f) in enumerate(((1.0, 0.3), (0.72, 0.28), (0.46, 0.24), (0.22, 0.18))):
        rr = ("y", rot, [cx, 0, cz]) if rot else None
        out.append(B((cx - r * k, y, cz - r * k), (cx + r * k, y + h * f, cz + r * k), ("stone_dark", "stone", "stone", "stone_light")[i],
                     rot=rr, name=f"{name}_{i}"))
        y += h * f
    return out


def stalagmites():
    """Groupe de six stalagmites de tailles inégales, flaque d'eau au pied."""
    c = stalagmite(8.6, 9, 3.4, 27, "grande") + stalagmite(3.6, 5.4, 2.4, 15, "moyenne_1", 22.5) + stalagmite(12.6, 4.2, 2.2, 11, "petite_1")
    c += stalagmite(3.4, 12.4, 2, 9, "petite_2", -22.5) + stalagmite(12.8, 12.6, 2.6, 19, "moyenne_2", 22.5) + stalagmite(7.6, 2.6, 1.4, 6, "petite_3", 45)
    c += [B((1, 0, 1), (15, 0.5, 15), "stone_dark", name="sol"), B((8.6, 0.5, 4.6), (10.8, 0.62, 6.2), "water", name="flaque"),
          B((0.4, 0, 8.6), (1.6, 1.2, 10), "stone", name="caillou_1"), B((14.2, 0, 8), (15.6, 1, 9.6), "stone", name="caillou_2")]
    return c


def toiles():
    """Toiles d'araignée dans l'angle du mur du fond (z = 16) et du mur du côté x = 0 (à droite de qui regarde l'objet
    de face), hautes de deux cases : sur chaque mur un éventail de fils qui part du haut de l'angle, trois fils tendus
    en travers, une araignée."""
    c = []
    au, av = 0.4, 31.6                                         # haut de l'angle : u = distance à l'angle le long du mur, v = hauteur
    for wall in ("fond", "gauche"):
        k = 0

        def S(u0, v0, u1, v1, name, ang=0, pu=au, pv=av):
            nonlocal k
            k += 1
            t = 0.004 * k                                      # épaisseurs toutes différentes : pas de faces confondues aux croisements
            if wall == "fond":
                return B((u0, v0, 15.5 + t), (u1, v1, 15.8 - t), "web", rot=("z", ang, [pu, pv, 15.65]) if ang else None, name=f"{name}_{wall}")
            return B((0.2 + t, v0, 16 - u1), (0.5 - t, v1, 16 - u0), "web", rot=("x", ang, [0.35, pv, 16 - pu]) if ang else None, name=f"{name}_{wall}")

        if wall == "fond":                                     # le fil de l'angle est commun aux deux murs
            c.append(S(0.2, 6, 0.6, av, "rayon_0"))
        c += [S(0.2, av - 24, 0.6, av, "rayon_1", 22.5), S(0.2, av - 20.5, 0.6, av, "rayon_2", 45),
              S(au, av - 0.2, au + 16.5, av + 0.2, "rayon_3", -22.5), S(au if wall == "fond" else 0.8, av - 0.2, 15.8, av + 0.2, "rayon_4"),
              S(4.6, 7.4, 4.9, 13.2, "lambeau_1"), S(10.6, 11, 10.9, 16.4, "lambeau_2")]
        for i, r in enumerate((8, 14, 20)):
            hl = 0.383 * r + 0.2
            u, v = au + 0.354 * r, av - 0.854 * r
            c.append(S(u - hl, v - 0.2, u + hl, v + 0.2, f"arc_{i}_bas", 22.5, u, v))
            if r < 20:
                u, v = au + 0.854 * r, av - 0.354 * r
                c.append(S(u - 0.2, v - hl, u + 0.2, min(32, v + hl), f"arc_{i}_haut", -22.5, u, v))
    for i, (d, y) in enumerate(((6, 29), (10, 24), (13, 18))):  # fils tendus d'un mur à l'autre
        x, z = d / 2, 16 - d / 2
        c.append(B((x - d * 0.707, y, z - 0.15), (x + d * 0.707, y + 0.3, z + 0.15), "web_dark", rot=("y", -45, [x, y, z]), name=f"fil_{i}"))
    # l'araignée, pendue au fil du milieu, tournée vers la pièce
    cx, cy, cz = 5.0, 22.4, 11.0
    rot = ("y", -45, [cx, cy, cz])
    c += [B((cx - 1.3, cy - 1.9, cz - 1.2), (cx + 1.3, cy + 0.7, cz + 1), "black", rot=rot, name="araignee"),
          B((cx - 0.8, cy + 0.7, cz - 0.8), (cx + 0.8, cy + 1.6, cz + 0.7), "black", rot=rot, name="araignee_tete"),
          B((cx - 0.5, cy - 1.3, cz - 1.34), (cx + 0.5, cy - 0.3, cz - 1.2), "c_red", rot=rot, name="araignee_marque")]
    for i, y in enumerate((cy + 1.05, cy + 0.2, cy - 0.6, cy - 1.5)):
        c.append(B((cx - 3.6 + (i % 2) * 0.5, y, cz - 0.3), (cx + 3.6 - (i % 2) * 0.5, y + 0.4, cz + 0.1), "black", rot=rot, name=f"araignee_pattes_{i}"))
    return c


# ============================================================================================
#  Catalogue
# ============================================================================================

# ============================================================================================
#  Végétation et rouages
# ============================================================================================

def buisson(fleurs=None):
    """Buisson rond, un peu plus large que sa case. fleurs : matériaux de petites fleurs piquées dans le feuillage."""
    c = octo(8, 8, 6.2, 0, 5.5, "leaf_dark", "bas") + octo(8, 8, 7.4, 2.5, 9.5, "leaf", "milieu") + octo(8, 8, 5.2, 9.5, 12.8, "leaf_light", "haut")
    c += [B((0.2, 3.5, 9.4), (4.4, 8, 13.6), "leaf_light", rot=("y", 22.5, [2.3, 6, 11.5]), name="bosse_1"),
          B((11, 5, 1.4), (15.4, 10.6, 5.8), "leaf_dark", rot=("y", -22.5, [13.2, 8, 3.6]), name="bosse_2"),
          B((9.6, 10.5, 9.2), (13.2, 14, 12.8), "leaf", name="bosse_3"),
          B((3, 11, 3.4), (6.2, 13.6, 6.6), "leaf_dark", name="bosse_4")]
    if fleurs:
        pts = [(6.4, 12.8, 9.6), (9.8, 12.8, 6), (11.4, 14, 11), (4.6, 13.6, 5), (1.8, 9.5, 5), (14, 9.5, 11.6), (5, 9.5, 14),
               (12, 9.5, 14.4), (8.4, 9.5, 1.6), (2.2, 8, 11.4), (13.2, 10.6, 3.6)]
        for i, (x, y, z) in enumerate(pts):
            c.append(B((x - 0.75, y - 0.05, z - 0.75), (x + 0.75, y + 0.9, z + 0.75), fleurs[i % len(fleurs)], name=f"fleur_{i}"))
            c.append(B((x - 0.3, y + 0.9, z - 0.3), (x + 0.3, y + 1.2, z + 0.3), "sand", name=f"coeur_{i}"))
    return c


def fougere():
    """Fougère : huit frondes qui s'écartent du cœur, quatre couchées et quatre dressées."""
    o = [8, 1.6, 8]
    c = [B((6.8, 0, 6.8), (9.2, 2.2, 9.2), "leaf_dark", name="coeur"),
         B((8, 1.2, 6.9), (16, 2, 9.1), "leaf", rot=("z", 22.5, o), name="fronde_e"),
         B((0, 1.2, 6.9), (8, 2, 9.1), "leaf", rot=("z", -22.5, o), name="fronde_o"),
         B((6.9, 1.2, 8), (9.1, 2, 16), "leaf", rot=("x", -22.5, o), name="fronde_s"),
         B((6.9, 1.2, 0), (9.1, 2, 8), "leaf", rot=("x", 22.5, o), name="fronde_n"),
         B((8, 1.6, 7.3), (13.6, 2.3, 8.7), "leaf_light", rot=("z", 45, o), name="jeune_e"),
         B((2.4, 1.6, 7.3), (8, 2.3, 8.7), "leaf_light", rot=("z", -45, o), name="jeune_o"),
         B((7.3, 1.6, 8), (8.7, 2.3, 13.6), "leaf_light", rot=("x", -45, o), name="jeune_s"),
         B((7.3, 1.6, 2.4), (8.7, 2.3, 8), "leaf_light", rot=("x", 45, o), name="jeune_n"),
         B((0.6, 2.4, 7.1), (15.4, 3, 8.9), "leaf_dark", rot=("y", 45, [8, 2.7, 8]), name="diagonale_1"),
         B((0.6, 2.45, 7.1), (15.4, 3.05, 8.9), "leaf_dark", rot=("y", -45, [8, 2.7, 8]), name="diagonale_2")]
    return c


def massif_fleurs():
    """Massif : un tapis de feuilles et neuf fleurs de couleurs et de hauteurs variées."""
    c = octo(8, 8, 6, 0, 1.6, "leaf_dark", "feuillage")
    fl = [(3.5, 4.5, 7, "c_red"), (11.5, 3.6, 8.4, "c_yellow"), (6.6, 11.6, 6.2, "c_purple"), (12.2, 11, 7.4, "pink"),
          (8.2, 7.6, 9.8, "c_white"), (2.8, 9.4, 5.6, "c_blue"), (9.4, 13.6, 5, "c_yellow"), (5.4, 2.2, 5.4, "pink"), (13.6, 7, 5.8, "c_red")]
    for i, (x, z, h, m) in enumerate(fl):
        c += [B((x - 0.3, 1.4, z - 0.3), (x + 0.3, h, z + 0.3), "leaf", name=f"tige_{i}"),
              B((x - 1.1, h, z - 1.1), (x + 1.1, h + 1.1, z + 1.1), m, name=f"fleur_{i}"),
              B((x - 0.45, h + 1.1, z - 0.45), (x + 0.45, h + 1.5, z + 0.45), "pumpkin" if m == "c_yellow" else "sand", name=f"coeur_{i}"),
              B((x - 1.5, h * 0.45, z - 0.3), (x + 1.5, h * 0.45 + 0.4, z + 0.3), "leaf_light", name=f"feuille_{i}")]
    return c


def rocher():
    """Rocher moussu : un gros bloc, un second posé de travers, un éclat et des plaques de mousse."""
    c = octo(8, 8, 6.4, 0, 5, "stone", "base")
    c += [B((3, 5, 4), (11.5, 9.4, 12), "stone_dark", rot=("y", 22.5, [7.2, 7, 8]), name="bloc"),
          B((9.6, 5, 8.6), (14, 7.4, 13.6), "stone_light", name="eclat"),
          B((4.4, 9.4, 5.6), (9.6, 10, 10.6), "moss", rot=("y", 22.5, [7.2, 9.7, 8]), name="mousse_1"),
          B((10, 7.4, 9.4), (13.6, 7.9, 13), "moss", name="mousse_2"),
          B((2, 5, 10.4), (5.4, 5.5, 13.6), "moss", name="mousse_3"),
          B((-1.4, 0, 9), (1.8, 2.4, 12.4), "stone_dark", name="caillou"),
          B((12.6, 0, 0.6), (15.4, 1.8, 3.4), "stone_light", name="caillou_2")]
    return c


def champi(cx, cz, h, r, cap, name, dots=True, y0=0.0):
    c = [B((cx - r * 0.34, y0, cz - r * 0.34), (cx + r * 0.34, y0 + h, cz + r * 0.34), "c_cream", name=name + "_pied"),
         B((cx - r, y0 + h, cz - r), (cx + r, y0 + h + r * 0.5, cz + r), cap, name=name + "_chapeau"),
         B((cx - r * 0.62, y0 + h + r * 0.5, cz - r * 0.62), (cx + r * 0.62, y0 + h + r * 0.9, cz + r * 0.62), cap, name=name + "_dome")]
    if dots:
        t = y0 + h + r * 0.5
        c += [B((cx - r * 0.2, y0 + h + r * 0.9, cz - r * 0.2), (cx + r * 0.2, y0 + h + r * 0.9 + 0.15, cz + r * 0.2), "c_white", name=name + "_point_0"),
              B((cx - r * 0.92, t, cz - r * 0.9), (cx - r * 0.66, t + 0.15, cz - r * 0.5), "c_white", name=name + "_point_1"),
              B((cx + r * 0.66, t, cz + r * 0.2), (cx + r * 0.92, t + 0.15, cz + r * 0.7), "c_white", name=name + "_point_2"),
              B((cx - r * 0.3, t, cz + r * 0.68), (cx + r * 0.2, t + 0.15, cz + r * 0.92), "c_white", name=name + "_point_3")]
    return c


def champignons():
    c = champi(6, 7, 6, 3.6, "c_red", "grand") + champi(11.6, 10.8, 3.6, 2.5, "c_red", "moyen")
    c += champi(11, 4, 2.2, 1.6, "wicker", "petit", dots=False) + champi(3.6, 12.4, 1.8, 1.4, "wicker", "petit_2", dots=False)
    c += [B((7.6, 0, 11.6), (10, 0.5, 14.4), "moss", name="mousse"), B((1.6, 0, 3), (4, 0.4, 5.6), "moss", name="mousse_2")]
    return c


def souche():
    """Souche : tronc coupé, racines, mousse et champignons."""
    c = octo(8, 8, 4.4, 0, 7, "wood_dark", "tronc") + octo(8, 8, 3.6, 7, 7.5, "wood_pale", "coupe")
    c += [B((7.2, 7.5, 7.2), (8.8, 7.7, 8.8), "wood", name="coeur"),
          B((0.6, 0, 7), (4, 2.4, 9), "wood_dark", name="racine_1"), B((12, 0, 6.6), (15.4, 2, 8.6), "wood_dark", name="racine_2"),
          B((7, 0, 12), (9, 2.6, 15.4), "wood_dark", name="racine_3"), B((7.4, 0, 1), (9.2, 1.8, 4), "wood_dark", name="racine_4"),
          B((3.2, 2.4, 6), (3.6, 6.4, 10.4), "moss", name="mousse_1"), B((5.2, 7.5, 9), (7.4, 7.8, 11), "moss", name="mousse_2"),
          B((12.4, 4, 7), (14.2, 4.6, 9.6), "wicker", name="amadou"), B((12.4, 2.4, 6.2), (13.8, 2.9, 8.2), "wicker_dark", name="amadou_2")]
    c += champi(12.4, 12.4, 2.6, 1.7, "c_red", "champi") + champi(3.4, 3.6, 1.8, 1.3, "wicker", "champi_2", dots=False)
    return c


def arbuste():
    """Jeune arbre de deux blocs de haut : tronc fin, branche, houppier en quatre étages."""
    c = octo(8, 8, 1.3, 0, 13, "wood_dark", "tronc")
    c += [B((8, 7, 7.5), (12.4, 8, 8.5), "wood_dark", rot=("z", 45, [8, 7.5, 8]), name="branche"),
          B((7.5, 9, 3.6), (8.5, 10, 8), "wood_dark", rot=("x", 45, [8, 9.5, 8]), name="branche_2")]
    c += octo(8, 8, 6.6, 11, 17.5, "leaf_dark", "bas") + octo(8, 8, 8, 14.5, 23, "leaf", "milieu")
    c += octo(8, 8, 5.8, 23, 27.6, "leaf_light", "haut") + octo(8, 8, 3, 27.6, 30.4, "leaf", "cime")
    c += [B((-1, 16, 9.6), (3.4, 21, 14), "leaf_light", rot=("y", 22.5, [1.2, 18.5, 11.8]), name="bosse_1"),
          B((12, 18, 0.6), (16.6, 24, 5), "leaf_dark", rot=("y", -22.5, [14.3, 21, 2.8]), name="bosse_2"),
          B((10, 23.5, 10), (14, 27, 14), "leaf", name="bosse_3")]
    return c


def roue_dentee(cx, cy, z0, z1, R, mat, name, teeth="same", hub="gold"):
    """Roue dentée dans un plan (x, y) : la roue, seize dents (huit barres en travers) et un moyeu."""
    t = mat if teeth == "same" else teeth
    c = roue_z(z0, z1, cx, cy, R, mat, name)[:2]
    o = [cx, cy, (z0 + z1) / 2]
    w = max(0.7, R * 0.14)
    for k, ang in enumerate((0, 22.5, 45, -22.5, -45)):
        c.append(B((cx - w, cy - R - R * 0.18, z0 + 0.1 + 0.02 * k), (cx + w, cy + R + R * 0.18, z1 - 0.1 - 0.02 * k), t,
                   rot=("z", ang, o) if ang else None, name=f"{name}_dents_{k}"))
    for k, ang in enumerate((0, 22.5, -22.5)):
        c.append(B((cx - R - R * 0.18, cy - w, z0 + 0.2 + 0.02 * k), (cx + R + R * 0.18, cy + w, z1 - 0.2 - 0.02 * k), t,
                   rot=("z", ang, o) if ang else None, name=f"{name}_dents_h{k}"))
    c.append(B((cx - R * 0.3, cy - R * 0.3, z0 - 0.3), (cx + R * 0.3, cy + R * 0.3, z1 + 0.3), hub, name=name + "_moyeu"))
    c.append(B((cx - R * 0.12, cy - R * 0.12, z0 - 0.5), (cx + R * 0.12, cy + R * 0.12, z1 + 0.5), "iron_dark", name=name + "_axe"))
    return c


def engrenage():
    """Trois roues dentées engrenées, fixées au mur : une grande de cuivre, deux petites dorées."""
    c = roue_dentee(6, 10, 13.2, 15, 8.6, "copper", "grande")
    c += roue_dentee(18.4, 18.6, 12, 13.8, 4.6, "gold_dark", "moyenne", hub="iron")
    c += roue_dentee(17.6, 2.4, 12.6, 14.2, 3.6, "gold", "petite", hub="iron")
    c += [B((5.3, 9.3, 15), (6.7, 10.7, 16), "iron_dark", name="arbre_1"), B((17.8, 18, 13.8), (19, 19.2, 16), "iron_dark", name="arbre_2"),
          B((17.1, 1.9, 14.2), (18.1, 2.9, 16), "iron_dark", name="arbre_3")]
    return c


def mecanisme_horloge():
    """Mouvement d'une horloge de tour : bâti de fer, rouages, tambour à corde, poids et balancier."""
    c = []
    for i, (x, z) in enumerate(((-5, 2), (19.6, 2), (-5, 12.6), (19.6, 12.6))):
        c.append(B((x, 0, z), (x + 1.4, 30, z + 1.4), "iron_dark", name=f"montant_{i}"))
    for i, z in enumerate((2, 12.6)):
        c += [B((-5, 28.6, z), (21, 30, z + 1.4), "iron", name=f"traverse_haute_{i}"), B((-5, 0, z), (21, 1.4, z + 1.4), "iron", name=f"traverse_basse_{i}"),
              B((-5, 14, z + 0.2), (21, 15, z + 1.2), "iron", name=f"traverse_milieu_{i}")]
    for i, x in enumerate((-5, 19.6)):
        c += [B((x, 28.6, 3.4), (x + 1.4, 30, 12.6), "iron", name=f"entretoise_haute_{i}"), B((x, 0, 3.4), (x + 1.4, 1.4, 12.6), "iron", name=f"entretoise_basse_{i}")]
    c += roue_dentee(8, 18, 5.4, 6.8, 8.4, "copper", "grande_roue")
    c += roue_dentee(18.2, 8.4, 7.4, 8.8, 4.6, "gold_dark", "roue_droite", hub="iron")
    c += roue_dentee(-0.6, 9.4, 7.4, 8.8, 4.2, "gold", "roue_gauche", hub="iron")
    c += roue_dentee(8, 26, 9.4, 10.6, 2.6, "gold", "echappement", hub="iron")
    c += [B((7.5, 17.5, 3.4), (8.5, 18.5, 12.6), "iron_dark", name="arbre_central"),
          B((1.4, 4, 9.6), (14.6, 9, 12), "wood_dark", name="tambour"), B((0.8, 3.4, 9), (1.6, 9.6, 12.6), "iron", name="joue_1"),
          B((14.4, 3.4, 9), (15.2, 9.6, 12.6), "iron", name="joue_2"),
          B((3, 3.8, 9.4), (4, 9.2, 12.2), "rope", name="corde_1"), B((6, 3.8, 9.4), (7, 9.2, 12.2), "rope", name="corde_2"),
          B((9, 3.8, 9.4), (10, 9.2, 12.2), "rope", name="corde_3"), B((12, 3.8, 9.4), (13, 9.2, 12.2), "rope", name="corde_4"),
          B((7.7, 4.4, 2.2), (8.3, 27, 2.8), "gold_dark", name="tige_balancier")]
    c += roue_z(1.8, 3.2, 8, 4.4, 2.6, "gold", "lentille")[:2]
    return c


CATEGORIES = [("sieges", "Sièges"), ("tables", "Tables"), ("rangement", "Rangement"), ("lits", "Lits"),
              ("lumieres", "Lumières"), ("magie", "Magie"), ("decor", "Décor"),
              ("exterieur", "Extérieur"), ("donjon", "Donjons")]


def F(fid, name, cat, cubes, seats=(), solid=False, light=None, mount="floor", density=None,
      group=None, color=None, hidden=False, toggle=None, kind=None, on=False, use=None, lie=False, shape=None):
    """
    seats : [(x, y, z)] en unités de modèle (y = dessus de l'assise) ; light : (niveau, x, y, z) ; mount : floor / wall / ceiling.
    solid : True (cases calculées) ou liste de cases [(x, y, z)].
    group / color : variantes de couleur d'un même meuble (une seule case dans le panel, clic droit pour changer).
    toggle / kind / on : identifiant de l'autre état (ouvert / fermé, allumé / éteint), famille de son, état « actif ».
    hidden : absent du panel (état secondaire). use : petit effet au clic (bell, harp, brew, hat). lie : on s'y allonge.
    shape : cubes qui servent aux zones de clic et aux cases solides (un état garde celles de son meuble de base).
    """
    return {"id": fid, "name": name, "cat": cat, "cubes": cubes, "seats": list(seats), "solid": solid,
            "light": light, "mount": mount, "density": density, "group": group, "color": color, "hidden": hidden,
            "toggle": toggle, "kind": kind, "on": on, "use": use, "lie": lie, "shape": shape or cubes}


COLORS = [("rouge", "c_red", "c_red_dark", "rouge", "rouge"), ("vert", "c_green", "c_green_dark", "vert", "verte"),
          ("bleu", "c_blue", "c_blue_dark", "bleu", "bleue"), ("jaune", "c_yellow", "c_yellow_dark", "jaune", "jaune")]


def colored(base, name, cat, fn, fem=False, plural=False, all_suffixed=False, **kw):
    """Le même meuble dans les quatre couleurs : `fn(tissu, tissu_sombre)` rend les cubes."""
    out = []
    for key, cloth, dark, masc, femi in COLORS:
        adj = (femi if fem else masc) + ("s" if plural else "")
        fid = base if key == "rouge" and not all_suffixed else f"{base}_{key}"
        out.append(F(fid, f"{name} {adj}", cat, fn(cloth, dark), group=base, color=masc.capitalize(), **kw))
    return out


def lights(fid, name, cat, cubes, light, **kw):
    """Une lumière et son état éteint (clic droit pour passer de l'un à l'autre)."""
    return [F(fid, name, cat, cubes, light=light, toggle=fid + "_eteint", kind="fire", on=True, **kw),
            F(fid + "_eteint", name + " (éteint)", cat, unlit(cubes), hidden=True, toggle=fid, kind="fire", shape=cubes, **kw)]


def states(fid, name, cat, closed, opened, kind, **kw):
    """Un meuble fermé et son état ouvert."""
    return [F(fid, name, cat, closed, toggle=fid + "_ouverte", kind=kind, **kw),
            F(fid + "_ouverte", name + " (ouverte)", cat, opened, hidden=True, toggle=fid, kind=kind, on=True, shape=closed, **kw)]


FURNITURE = [
    # ── Sièges ──
    F("chaise", "Chaise en bois", "sieges", chaise(), seats=[(8, 8.5, 7.5)]),
    *colored("chaise_haute", "Chaise à haut dossier", "sieges", lambda c, d: chaise(26, "oak_dark", c, "gold"), fem=True, seats=[(8, 9.4, 7.5)]),
    F("tabouret", "Tabouret", "sieges", tabouret(), seats=[(8, 9.6, 8)]),
    F("banc", "Banc", "sieges", banc(0, 32), seats=[(8, 9, 8), (24, 9, 8)]),
    F("banc_dossier", "Banc à dossier", "sieges", banc_dossier(), seats=[(8, 9, 8), (24, 9, 8)]),
    F("banc_long", "Long banc de la Grande Salle", "sieges", banc(-16, 32), seats=[(-8, 9, 8), (8, 9, 8), (24, 9, 8)]),
    F("banc_pierre", "Banc de pierre", "sieges", banc(0, 32, stone=True), seats=[(8, 9, 8), (24, 9, 8)]),
    *colored("fauteuil", "Fauteuil", "sieges", lambda c, d: fauteuil(cloth=c, dark=d), seats=[(8, 8.8, 7)]),
    *colored("canape", "Canapé", "sieges", lambda c, d: fauteuil(0.5, 31.5, c, d), seats=[(9, 8.8, 7), (23, 8.8, 7)]),
    F("trone", "Trône", "sieges", trone(), seats=[(8, 9.6, 7.5)]),
    F("pouf", "Pouf violet", "sieges", pouf(), seats=[(8, 6.2, 8)], group="pouf", color="Violet"),
    F("pouf_rouge", "Pouf rouge", "sieges", pouf("c_red"), seats=[(8, 6.2, 8)], group="pouf", color="Rouge"),
    F("pouf_vert", "Pouf vert", "sieges", pouf("c_green"), seats=[(8, 6.2, 8)], group="pouf", color="Vert"),
    F("pouf_bleu", "Pouf bleu", "sieges", pouf("c_blue"), seats=[(8, 6.2, 8)], group="pouf", color="Bleu"),
    # ── Tables ──
    F("table", "Table", "tables", table(0, 16), solid=True),
    F("table_longue", "Table longue", "tables", table(0, 32), solid=True),
    *colored("table_banquet", "Table de banquet", "tables", lambda c, d: table(-16, 32, runner=c), fem=True, solid=True),
    F("table_dressee", "Table de banquet dressée", "tables", table_dressee(), solid=True, light=(12, 8, 22, 8)),
    # Table de banquet et ses deux bancs en un seul modèle (une entité au lieu de trois, une zone de clic au lieu de onze) :
    # pour les longues rangées de la Grande Salle. Places du banc avant tournées vers la table (4e valeur : demi-tour).
    *colored("banquet_complet", "Banquet (table et bancs)", "tables",
             lambda c, d: table(-16, 32, runner=c) + shift(banc(-16, 32), dz=-16) + shift(banc(-16, 32), dz=16),
             solid=[(-1, 0, 0), (0, 0, 0), (1, 0, 0)],
             seats=[(-8, 9, -8, 180), (8, 9, -8, 180), (24, 9, -8, 180), (-8, 9, 24), (8, 9, 24), (24, 9, 24)]),
    F("table_ronde", "Table ronde", "tables", table_ronde(), solid=True),
    F("table_basse", "Table basse", "tables", table_basse()),
    F("table_potions", "Paillasse de potions", "tables", table_potions(), solid=True, light=(8, 29, 21, 4)),
    F("bureau", "Bureau", "tables", bureau(), solid=True, light=(8, 27.5, 21, 11)),
    F("lutrin", "Lutrin", "tables", lutrin()),
    F("chevet", "Table de chevet", "tables", chevet(), light=(8, 10.5, 17, 9.8)),
    F("echiquier", "Échiquier version sorcier", "tables", echiquier()),
    # ── Rangement ──
    *states("armoire", "Armoire", "rangement", armoire(), armoire_ouverte(), "door", solid=True),
    F("bibliotheque", "Bibliothèque", "rangement", bibliotheque(32), solid=True),
    F("bibliotheque_basse", "Bibliothèque basse", "rangement", bibliotheque(16), solid=True),
    F("etagere_potions", "Étagère à potions", "rangement", etagere_potions(), solid=True),
    F("vaisselier", "Vaisselier", "rangement", vaisselier(), solid=True),
    *states("commode", "Commode", "rangement", commode(), commode(True), "drawer", solid=True),
    *states("malle", "Malle", "rangement", malle(), malle(opened=True), "chest"),
    F("coffre_or", "Coffre au trésor", "rangement", malle(True), toggle="coffre_or_ferme", kind="chest", on=True),
    F("coffre_or_ferme", "Coffre au trésor (fermé)", "rangement", malle(trim="gold_dark"), hidden=True, toggle="coffre_or", kind="chest",
      shape=malle(True)),
    F("vitrine", "Vitrine aux trophées", "rangement", vitrine(), solid=True),
    F("ratelier_armes", "Râtelier d'armes", "rangement", ratelier_armes()),
    F("tonneau", "Tonneau", "rangement", tonneau(), solid=True),
    F("tonneau_couche", "Tonneau couché", "rangement", tonneau_couche(), solid=True),
    F("caisse", "Caisse", "rangement", caisse(), solid=True),
    F("sacs", "Sacs de grain", "rangement", sacs()),
    F("etagere_murale", "Étagère murale", "rangement", etagere_murale(), mount="wall"),
    # ── Lits ──
    *colored("lit", "Lit", "lits", lambda c, d: lit(False, c, d), seats=[(8, 9, 0)], lie=True),
    *colored("lit_baldaquin", "Lit à baldaquin", "lits", lambda c, d: lit(True, c, d), seats=[(8, 9, 0)], lie=True),
    # ── Lumières ──
    *lights("bougeoir", "Bougeoir", "lumieres", bougeoir(), (10, 8, 8, 8)),
    *lights("chandelier", "Chandelier sur pied", "lumieres", chandelier(), (14, 8, 24, 8)),
    *lights("torchere", "Torchère", "lumieres", torchere(), (15, 8, 26, 8)),
    *lights("lustre", "Lustre", "lumieres", lustre(), (15, 8, 8, 8), mount="ceiling"),
    *lights("applique", "Torche murale", "lumieres", applique(), (13, 8, 13, 11), mount="wall"),
    *lights("candelabre_mural", "Candélabre mural", "lumieres", candelabre_mural(), (13, 8, 12, 10), mount="wall"),
    *lights("lanterne", "Lanterne", "lumieres", lanterne(), (13, 8, 6, 8)),
    *lights("brasero", "Braséro", "lumieres", brasero(), (15, 8, 18, 8)),
    *lights("bougies_flottantes", "Bougies flottantes", "lumieres", bougies_flottantes(), (13, 8, 16, 8)),
    *lights("citrouille", "Citrouille-lanterne", "lumieres", citrouille(), (12, 8, 6, 8)),
    *lights("cheminee", "Cheminée", "lumieres", cheminee(), (15, 16, 6, -4), solid=True),
    # cheminées du réseau de poudre de Cheminette (à poser contre un mur) ; celle de l'île est une garniture de sa niche
    F("cheminette", "Cheminée de Cheminette", "lumieres", cheminette(), density=1,
      solid=[(-1, 0, 0), (0, 0, 0), (1, 0, 0), (-1, 1, 0), (0, 1, 0), (1, 1, 0)]),
    F("cheminette_ile", "Cheminée de l'île (niche)", "lumieres", cheminette_ile(), density=1, hidden=True),
    # ── Magie ──
    F("chaudron", "Chaudron", "magie", chaudron(), light=(7, 8, 12, 8), use="brew"),
    *lights("chaudron_fumant", "Chaudron sur le feu", "magie", chaudron_fumant(), (12, 8, 17, 8)),
    F("pensine", "Pensine", "magie", pensine(), light=(9, 8, 15, 8)),
    F("globe", "Globe", "magie", globe()),
    F("telescope", "Télescope", "magie", telescope()),
    F("sablier", "Sablier", "magie", sablier()),
    F("boule_cristal", "Boule de cristal", "magie", boule_cristal(), light=(8, 8, 8, 8)),
    F("pile_livres", "Pile de livres", "magie", pile_livres()),
    F("fioles", "Fioles de potions", "magie", fioles()),
    F("choixpeau", "Choixpeau", "magie", choixpeau(), use="hat"),
    F("balai", "Balai volant", "magie", balai(), mount="wall"),
    F("cage_hibou", "Cage à chouette", "magie", cage_hibou()),
    F("perchoir_phenix", "Perchoir du phénix", "magie", perchoir_phenix()),
    F("vif_dor", "Vif d'or", "magie", vif_dor()),
    F("mandragore", "Mandragore", "magie", mandragore()),
    *lights("crane", "Crâne à la bougie", "magie", crane(), (9, 8, 12, 8)),
    F("harpe", "Harpe enchantée", "magie", harpe(), use="harp"),
    F("miroir", "Grand miroir", "magie", miroir()),
    # ── Décor ──
    F("coupe", "Coupe", "decor", coupe()),
    F("armure", "Armure", "decor", armure()),
    F("statue", "Statue de sorcier", "decor", statue(), solid=True),
    F("gargouille", "Gargouille", "decor", gargouille()),
    F("fontaine", "Fontaine", "decor", fontaine(), solid=[(0, 0, 0)]),
    F("colonne", "Colonne de pierre", "decor", colonne(), solid=True),
    F("rambarde", "Balustrade de pierre", "decor", rambarde(), solid=[(0, 0, 0)]),
    F("horloge", "Horloge comtoise", "decor", horloge(), use="bell"),
    F("engrenage", "Engrenages", "decor", engrenage(), mount="wall"),
    F("mecanisme_horloge", "Mécanisme d'horloge", "decor", mecanisme_horloge(), solid=[(0, 0, 0), (0, 1, 0)]),
    F("plante", "Plante en pot", "decor", plante()),
    F("vase", "Vase fleuri", "decor", vase()),
    F("paravent", "Paravent", "decor", paravent()),
    F("banniere_rouge", "Bannière rouge et or", "decor", banniere("c_red", "c_red_dark", "gold"), mount="wall", group="banniere", color="Rouge"),
    F("banniere_bleue", "Bannière bleue et bronze", "decor", banniere("c_blue", "c_blue_dark", "copper", "copper"), mount="wall", group="banniere", color="Bleu"),
    F("banniere_verte", "Bannière verte et argent", "decor", banniere("c_green", "c_green_dark", "silver", "silver"), mount="wall", group="banniere", color="Vert"),
    F("banniere_jaune", "Bannière jaune et noire", "decor", banniere("c_yellow", "c_black", "c_yellow", "c_black"), mount="wall", group="banniere", color="Jaune"),
    *colored("tapis", "Tapis", "decor", lambda c, d: tapis(c, d), all_suffixed=True),
    *colored("rideaux", "Rideaux", "decor", lambda c, d: rideaux(c, d), plural=True, mount="wall"),
    F("tapisserie", "Tapisserie du château", "decor", tapisserie(), mount="wall"),
    F("tableau", "Portrait de sorcier", "decor", tableau(), mount="wall"),
    F("tableau_dame", "Portrait de sorcière", "decor", tableau_dame(), mount="wall"),
    F("paysage", "Grand paysage", "decor", paysage(), mount="wall"),
    F("trophee_cerf", "Trophée de cerf", "decor", trophee_cerf(), mount="wall"),
    F("bouclier_mural", "Écu et épées", "decor", bouclier_mural(), mount="wall"),
    F("sapin", "Sapin de Noël", "decor", sapin(), light=(9, 8, 16, 8)),
    F("cadeaux", "Cadeaux", "decor", cadeaux()),
    # ── Maison et boutiques ──
    *lights("fourneau", "Fourneau en fonte", "lumieres", fourneau(), (12, 8, 20, 6), solid=[(0, 0, 0)]),
    F("plan_travail", "Plan de travail de cuisine", "tables", plan_travail(), solid=True),
    F("etabli_forgeron", "Établi de forgeron", "tables", etabli_forgeron(), solid=True),
    F("garde_manger", "Garde-manger", "rangement", garde_manger(), solid=True),
    F("panier", "Panier d'osier", "rangement", panier()),
    F("comptoir", "Comptoir de boutique", "rangement", comptoir(), solid=True),
    F("presentoir_bonbons", "Présentoir de bonbons", "rangement", presentoir_bonbons(), solid=True),
    F("etagere_farces", "Étagère de farces et attrapes", "rangement", etagere_farces(), solid=True),
    F("fut_biere", "Fût sur chevalet", "rangement", fut_biere(), solid=True),
    F("casiers_poste", "Casiers de la poste", "rangement", casiers_poste(), solid=True),
    F("sac_postal", "Sacs de courrier", "rangement", sac_postal()),
    F("valises", "Pile de valises", "rangement", valises()),
    F("baquet", "Baquet de lessive", "decor", baquet()),
    F("seau", "Seau d'eau", "decor", seau()),
    F("baignoire", "Baignoire", "decor", baignoire(), solid=True),
    F("porte_manteau", "Portemanteau", "decor", porte_manteau()),
    F("bocaux_bonbons", "Bocaux de bonbons", "decor", bocaux_bonbons()),
    F("chopes", "Chopes de Bièraubeurre", "decor", chopes()),
    F("soufflet", "Soufflet de forge", "decor", soufflet()),
    F("perchoir_hiboux", "Perchoir à hiboux", "decor", perchoir_hiboux()),
    F("banquette_train", "Banquette de train", "sieges", banquette_train(), seats=[(8, 8.4, 7), (24, 8.4, 7)]),
    # ── Extérieur ──
    F("chariot_bagages", "Chariot à bagages", "exterieur", chariot_bagages()),
    F("charrette", "Charrette de foin", "exterieur", charrette()),
    F("brouette", "Brouette", "exterieur", brouette()),
    F("puits", "Puits", "exterieur", puits(), solid=[(0, 0, 0), (0, 1, 0)]),
    F("panneau", "Poteau indicateur", "exterieur", panneau()),
    F("botte_foin", "Bottes de foin", "exterieur", botte_foin(), solid=[(0, 0, 0)]),
    F("epouvantail", "Épouvantail", "exterieur", epouvantail()),
    F("tente", "Tente de toile", "exterieur", tente()),
    F("sac_couchage", "Sac de couchage", "exterieur", sac_couchage(), seats=[(8, 3, 0)], lie=True),
    *lights("feu_camp", "Feu de camp", "exterieur", feu_camp(), (15, 8, 10, 8)),
    F("abreuvoir", "Abreuvoir", "exterieur", abreuvoir()),
    F("barque", "Barque", "exterieur", barque()),
    F("filet_peche", "Séchoir à filets", "exterieur", filet_peche()),
    F("casier_peche", "Casiers de pêche", "exterieur", casier_peche()),
    F("etendoir", "Fil à linge", "exterieur", etendoir()),
    F("niche_chien", "Niche", "exterieur", niche_chien(), solid=[(0, 0, 0)]),
    F("citrouille_geante", "Citrouille géante", "exterieur", citrouille_geante(), solid=[(0, 0, 0)]),
    F("pierre_tombale", "Pierre tombale", "exterieur", pierre_tombale()),
    F("croix_tombe", "Croix celtique", "exterieur", croix_tombe()),
    F("cercueil", "Cercueil", "exterieur", cercueil()),
    F("tas_buches", "Tas de bûches", "exterieur", tas_buches(), solid=[(0, 0, 0), (1, 0, 0)]),
    F("etal_marche", "Étal de marché", "exterieur", etal_marche()),
    F("caisses_pile", "Pile de caisses", "exterieur", caisses_pile(), solid=[(0, 0, 0), (0, 1, 0)]),
    F("buisson", "Buisson", "exterieur", buisson()),
    F("buisson_fleuri", "Buisson fleuri", "exterieur", buisson(["pink", "c_white", "c_yellow"])),
    F("arbuste", "Arbuste", "exterieur", arbuste()),
    F("fougere", "Fougère", "exterieur", fougere()),
    F("massif_fleurs", "Massif de fleurs", "exterieur", massif_fleurs()),
    F("champignons", "Champignons", "exterieur", champignons()),
    F("souche", "Souche", "exterieur", souche(), solid=[(0, 0, 0)]),
    F("rocher", "Rocher moussu", "exterieur", rocher(), solid=[(0, 0, 0)]),
    # ── Donjons ──
    F("ossements", "Ossements", "donjon", ossements()),
    F("squelette_enchaine", "Squelette enchaîné", "donjon", squelette_enchaine(), mount="wall"),
    F("chaines", "Chaînes et menottes", "donjon", chaines(), mount="ceiling"),
    F("cocon", "Cocon d'araignée", "donjon", cocon()),
    F("oeufs_araignee", "Œufs d'araignée", "donjon", oeufs_araignee()),
    F("statue_serpent", "Statue de serpent", "donjon", statue_serpent(), solid=[(0, 0, 0), (0, 1, 0)], light=(6, 8, 25, -4)),
    F("wagonnet", "Wagonnet de mine", "donjon", wagonnet()),
    F("pioches", "Outils de mineur", "donjon", pioches(), light=(12, 3.8, 6, 2.6)),
    F("tas_or", "Tas d'or", "donjon", tas_or()),
    F("cage_fer", "Cage de fer", "donjon", cage_fer()),
    F("autel", "Autel de pierre", "donjon", autel(), solid=[(0, 0, 0), (1, 0, 0)], light=(12, 16, 20, 8)),
    F("sarcophage", "Sarcophage", "donjon", sarcophage(), solid=[(0, 0, -1), (0, 0, 0)]),
    F("ancre", "Ancre rouillée", "donjon", ancre()),
    F("barre_navire", "Barre de navire", "donjon", barre_navire()),
    F("hamac", "Hamac", "donjon", hamac(), seats=[(8, 7.9, 0)], lie=True),
    F("amphore", "Amphores", "donjon", amphore()),
    F("stalagmites", "Stalagmites", "donjon", stalagmites()),
    F("toiles", "Toiles d'araignée", "donjon", toiles()),
]


def S(sid, name, icon, pieces):
    """Ensemble prêt à poser. pieces : (type, x, y, z, yaw) en blocs dans les axes du meuble (face avant vers -z),
    par rapport au point d'ancrage ; yaw relatif : 0 = même sens que l'ensemble, 180 = tourné vers +z, -90 = tourné
    vers -x, 90 = tourné vers +x."""
    return {"id": sid, "name": name, "icon": icon, "pieces": [{"type": t, "x": x, "y": y, "z": z, "yaw": yaw} for t, x, y, z, yaw in pieces]}


SETS = [
    S("coin_repas", "Table et quatre chaises", "table",
      [("table", 0, 0, 0, 0), ("chaise", 0, 0, -1, 180), ("chaise", 0, 0, 1, 0), ("chaise", 1, 0, 0, -90), ("chaise", -1, 0, 0, 90)]),
    S("banquet", "Banquet de la Grande Salle", "table_dressee",
      [("table_dressee", 0, 0, 0, 0), ("banc_long", 0, 0, -1, 180), ("banc_long", 0, 0, 1, 0)]),
    S("coin_cheminee", "Coin cheminée", "cheminee",
      [("cheminee", 0, 0, 0, 0), ("tapis_rouge", 0.5, 0, -2, 0), ("table_basse", 0.5, 0, -2, 0),
       ("fauteuil", -1, 0, -2.5, 157.5), ("fauteuil", 2, 0, -2.5, -157.5)]),
    S("salon", "Salon", "canape",
      [("canape", 0, 0, 0, 0), ("tapis_bleu", 0.5, 0, -1.5, 0), ("table_basse", 0.5, 0, -1.5, 0),
       ("fauteuil", -1.5, 0, -1.5, 90), ("plante", 2.5, 0, 0, 0)]),
    S("coin_lecture", "Coin lecture", "fauteuil",
      [("fauteuil", 0, 0, 0, 0), ("table_ronde", 1, 0, 0, 0), ("pile_livres", 1, 1, 0, 22.5), ("chandelier", -1, 0, 0, 0)]),
    S("chambre", "Chambre", "lit_baldaquin",
      [("lit_baldaquin", 0, 0, 0, 0), ("chevet", 1, 0, 0, 0), ("chevet", -1, 0, 0, 0), ("malle", 0, 0, -2, 0)]),
    S("dortoir", "Dortoir (deux lits)", "lit",
      [("lit", 0, 0, 0, 0), ("chevet", 1, 0, 0, 0), ("lit", 2, 0, 0, 0), ("malle", 0, 0, -2, 0), ("malle", 2, 0, -2, 0)]),
    S("bureau_etude", "Bureau d'étude", "bureau",
      [("bureau", 0, 0, 0, 0), ("chaise_haute", 0.75, 0, -1, 180), ("bibliotheque", -1, 0, 0, 0), ("globe", 2, 0, 0, 0)]),
    S("mur_livres", "Mur de bibliothèques", "bibliotheque",
      [("bibliotheque", -1, 0, 0, 0), ("bibliotheque", 0, 0, 0, 0), ("bibliotheque", 1, 0, 0, 0), ("chandelier", 2, 0, 0, 0)]),
    S("labo_potions", "Laboratoire de potions", "chaudron_fumant",
      [("table_potions", 0, 0, 0, 0), ("tabouret", 0.5, 0, -1, 180), ("chaudron_fumant", -1.5, 0, 0, 0), ("etagere_potions", 2, 0, 0, 0)]),
    S("salle_trone", "Salle du trône", "trone",
      [("trone", 0, 0, 0, 0), ("tapis_rouge", 0, 0, -2, 0), ("brasero", -2, 0, 0, 0), ("brasero", 2, 0, 0, 0),
       ("armure", -3, 0, 0, 0), ("armure", 3, 0, 0, 0)]),
    S("echecs", "Partie d'échecs", "echiquier",
      [("echiquier", 0, 0, 0, 0), ("tabouret", 0, 0, -1, 180), ("tabouret", 0, 0, 1, 0)]),
]


# ============================================================================================
#  Données pour le plugin
# ============================================================================================

def bounds(cubes):
    pts = mk.all_corners(cubes)
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def rel(x, y, z):
    return [round((x - 8) / 16, 3), round(y / 16, 3), round((z - 8) / 16, 3)]


def hitboxes(cubes):
    """Zones de clic (entités Interaction, à base carrée) : la boîte du meuble découpée le long de son grand côté."""
    lo, hi = bounds(cubes)
    dx, dz = hi[0] - lo[0], hi[2] - lo[2]
    w = max(6.0, min(dx, dz))
    n = max(1, min(4, math.ceil(max(dx, dz) / w - 0.25)))
    h = max(3.0, hi[1] - lo[1])
    out = []
    for i in range(n):
        t = (i + 0.5) / n
        cx = lo[0] + dx * t if dx >= dz else (lo[0] + hi[0]) / 2
        cz = lo[2] + dz * t if dz > dx else (lo[2] + hi[2]) / 2
        out.append(rel(cx, lo[1], cz) + [round(max(w, max(dx, dz) / n) / 16, 3), round(h / 16, 3)])
    return out


def solid_cells(cubes):
    """Cases de bloc occupées à plus de 60 % par la boîte du meuble (blocs invisibles posés par le plugin)."""
    lo, hi = bounds(cubes)
    cells = []
    for cx in range(-1, 2):
        for cy in range(0, 2):
            for cz in range(-1, 2):
                ok = True
                for a, c in ((0, cx), (1, cy), (2, cz)):
                    over = min(hi[a], 16 * c + 16) - max(lo[a], 16 * c)
                    if over < 16 * 0.6:
                        ok = False
                if ok:
                    cells.append([cx, cy, cz])
    return cells


def catalogue() -> dict:
    ids = {f["id"] for f in FURNITURE}
    assert len(ids) == len(FURNITURE), "identifiant de meuble en double"
    types = []
    for f in FURNITURE:
        cells = f["solid"] if isinstance(f["solid"], list) else solid_cells(f["shape"]) if f["solid"] else []
        entry = {"id": f["id"], "name": f["name"], "category": f["cat"], "mount": f["mount"],
                 "hitboxes": hitboxes(f["shape"]), "seats": [rel(*s[:3]) + list(s[3:]) for s in f["seats"]],
                 "cells": [list(c) for c in cells]}
        if f["light"]:
            lv, x, y, z = f["light"]
            entry["light"] = [lv] + rel(x, y, z)
        if f["group"]:
            entry["group"], entry["color"] = f["group"], f["color"]
        if f["toggle"]:
            assert f["toggle"] in ids, f["toggle"]
            entry["toggle"], entry["kind"], entry["on"] = f["toggle"], f["kind"], f["on"]
        for key in ("hidden", "lie"):
            if f[key]:
                entry[key] = True
        if f["use"]:
            entry["use"] = f["use"]
        types.append(entry)
    for st in SETS:
        assert st["icon"] in ids and all(pc["type"] in ids for pc in st["pieces"]), st["id"]
    return {"categories": [{"id": c, "name": n} for c, n in CATEGORIES], "types": types, "sets": SETS}


# ============================================================================================
#  Construction
# ============================================================================================

def contact_sheet(models: dict, out: Path) -> None:
    """Planche d'ensemble : tous les meubles en vue trois-quarts, avec leur nom."""
    cols, S = 10, 150
    rows = math.ceil(len(FURNITURE) / cols)
    sheet = Image.new("RGBA", (cols * S, rows * (S + 22)), (32, 34, 48, 255))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 12)
    for i, f in enumerate(FURNITURE):
        img = mk.render_model(models[f["id"]], (22, 210, 0), S - 12, supersample=2)
        x, y = (i % cols) * S, (i // cols) * (S + 22)
        sheet.alpha_composite(img, (x + 6, y + 4))
        d.text((x + S // 2, y + S + 9), f["id"], fill=(225, 225, 235), font=font, anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)


def build(pack: Path, previews: Path | None = None, reset: bool = False) -> list[str]:
    specs = {f"furniture/{f['id']}": {"kind": "object", "cubes": f["cubes"], "pulse": False,
                                      **({"density": f["density"]} if f["density"] else {})} for f in FURNITURE}
    saved = dict(sm.MODELS)
    try:
        sm.MODELS.clear()
        sm.MODELS.update(specs)
        for mid, spec in specs.items():
            if reset or not mk.bb_path(mid).exists():
                mk.write_bbmodel(mid, spec, mk.object_display(spec["cubes"]))
        ids = gen_models.build(pack, previews)
    finally:
        sm.MODELS.clear()
        sm.MODELS.update(saved)
    for mid in ids:
        mk.write_json(pack / "assets" / mk.NS / "items" / f"{mid}.json",
                      {"model": {"type": "minecraft:model", "model": f"{mk.NS}:item/{mid}"}})
    root = pack.parent
    (root / "src" / "main" / "resources" / "furniture.json").write_text(
        json.dumps(catalogue(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if previews is not None:
        contact_sheet({f["id"]: mk.load_bbmodel(mk.bb_path(f"furniture/{f['id']}")) for f in FURNITURE},
                      previews / "furniture" / "catalogue.png")
    return ids


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = Path(__file__).resolve().parents[2]
    done = build(root / "resourcepack", root / "resourcepack" / "apercus", "--reset" in sys.argv)
    print(f"{len(done)} meubles :", ", ".join(d.split('/')[-1] for d in done))
