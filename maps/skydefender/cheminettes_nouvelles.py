#!/usr/bin/env python3
"""
Deux nouvelles cheminees du reseau de poudre de Cheminette (5 decembre 2026), chacune dans un petit decor bati
pour elle, hors donjon. Coordonnees verifiees sur le modele de carte en ligne du 5 decembre (14 h 09).

  - Cimetiere : abri du fossoyeur dans le coin sud-ouest de l'enclos, adosse au mur d'enceinte (pierres de la
    chapelle, toit de tuiles d'ardoise). A 36 blocs des coffres gardes de la crypte, 21 de l'autel.
  - Marais : cabane de planches (style de la ruine de 344, 360, trop pres de la bordure pour porter la cheminee),
    a 484 blocs du centre. Lieu « Marais » du menu : FlooNetwork.EXTRA.

  - Mine des gobelins : baraque de mineurs au campement a l'ouest de la mine (43 blocs du coffre garde du bureau du
    contremaitre ; les autres sont a 40 blocs sous terre).

    python cheminettes_nouvelles.py [cimetiere_marais | mine]  ->  sortie/furniture_import_cheminettes_<lot>.yml
"""
from __future__ import annotations

import os

HERE = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(HERE, "sortie", "furniture_import_cheminettes_cimetiere_marais.yml")


def melange(x, y, z, choix):
    """Choix stable d'un bloc parmi `choix` (pas de hasard : le fichier ne change pas d'un lancement a l'autre)."""
    return choix[(x * 73856093 ^ y * 19349663 ^ z * 83492791) % len(choix)]


def cimetiere():
    b = {}
    pierre = ["stone_bricks", "stone_bricks", "stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks"]
    # mur du fond (enceinte sud rehaussee) et retours ; le pilier d'angle (-169, 152) existe deja
    for x in range(-168, -162):
        for y in (91, 92):
            b[(x, y, 152)] = melange(x, y, 152, pierre)
    for z in (150, 151):
        for y in (91, 92):
            b[(-169, y, z)] = melange(-169, y, z, pierre)
        for y in (90, 91, 92):
            b[(-163, y, z)] = melange(-163, y, z, pierre)
    # poteaux de l'avant-toit, comme les angles de la chapelle
    for y in (91, 92):
        b[(-169, y, 149)] = "spruce_log[axis=y]"
    for y in (90, 91, 92):
        b[(-163, y, 149)] = "spruce_log[axis=y]"
    # sol de pierre sous l'abri
    for x in range(-168, -163):
        for z in (150, 151):
            b[(x, 89, z)] = melange(x, 89, z, ["cobblestone", "cobblestone", "mossy_cobblestone"])
    # toit bas en tuiles d'ardoise (celui de la chapelle), souche de cheminee dans le mur du fond
    for x in range(-169, -162):
        for z in range(149, 153):
            b[(x, 93, z)] = "deepslate_tile_slab[type=bottom,waterlogged=false]"
    b[(-166, 93, 152)] = "stone_bricks"
    b[(-166, 94, 152)] = "mossy_stone_bricks"
    b[(-166, 95, 152)] = "stone_brick_wall"
    meubles = [("cheminette", "pos", (-165.5, 90, 151.5), 180, "cimetiere : abri du fossoyeur, mur sud de l'enclos"),
               ("caisse", "block", (-168, 90, 151), 0, ""), ("seau", "block", (-164, 90, 151), 20, "")]
    return b, meubles


def marais():
    b = {}
    X0, X1, Z0, Z1 = 328, 334, 348, 353          # emprise des murs ; sol du marais a y = 69
    air = "air"
    # degagement de l'interieur (feuilles du paletuvier mort voisin, herbes)
    for x in range(X0 + 1, X1):
        for z in range(Z0 + 1, Z1):
            for y in range(70, 75):
                b[(x, y, z)] = air
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            bord = x in (X0, X1) or z in (Z0, Z1)
            coin = x in (X0, X1) and z in (Z0, Z1)
            b[(x, 69, z)] = melange(x, 69, z, ["mossy_cobblestone", "cobblestone"]) if bord else "spruce_planks"
            if not bord:
                continue
            for y in (70, 71, 72):
                b[(x, y, z)] = "mangrove_log[axis=y]" if coin else ("spruce_planks" if y == 70 else "mangrove_planks")
    # hauts des murs lateraux, pignons
    for z in range(Z0, Z1 + 1):
        b[(X0, 73, z)] = b[(X1, 73, z)] = "mangrove_planks"
    for z in (Z0, Z1):
        for x in range(X0 + 1, X1):
            b[(x, 73, z)] = b[(x, 74, z)] = "mangrove_planks"
        for x in range(X0 + 2, X1 - 1):
            b[(x, 75, z)] = "mangrove_planks"
    # porte au nord (vers le centre de la carte), fenetres est et ouest
    for y in (70, 71):
        b[(331, y, Z0)] = air
    for z in (350, 351):
        b[(X0, 71, z)] = b[(X1, 71, z)] = air
    # fond de l'atre en pierre
    for x in (330, 331, 332):
        for y in (70, 71, 72):
            b[(x, y, Z1)] = melange(x, y, Z1, ["cobblestone", "mossy_cobblestone"])
    # toit a deux pentes, debord d'un bloc au nord et au sud
    est = "dark_oak_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]"
    ouest = "dark_oak_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]"
    for z in range(Z0 - 1, Z1 + 2):
        for i in range(3):
            b[(X0 - 1 + i, 73 + i, z)] = est
            b[(X1 + 1 - i, 73 + i, z)] = ouest
        for x in (330, 331, 332):
            b[(x, 76, z)] = "dark_oak_slab[type=bottom,waterlogged=false]"
    b[(331, 75, 350)] = "soul_lantern[hanging=true,waterlogged=false]"
    # souche de cheminee dehors, contre le mur sud
    for y in range(70, 78):
        b[(331, y, Z1 + 1)] = melange(331, y, Z1 + 1, ["cobblestone", "cobblestone", "mossy_cobblestone"])
    b[(331, 69, Z1 + 1)] = "mossy_cobblestone"
    b[(331, 78, Z1 + 1)] = "cobblestone_wall"
    meubles = [("cheminette", "pos", (331.5, 70, 352.5), 180, "marais : cabane de planches, mur sud"),
               ("tonneau", "block", (329, 70, 352), 0, ""), ("caisse", "block", (333, 70, 352), 0, ""),
               ("casier_peche", "block", (333, 70, 349), 0, "")]
    return b, meubles


def mine():
    """Baraque de mineurs au campement a l'ouest de la mine des gobelins (style du bureau du contremaitre)."""
    b = {}
    X0, X1, Z0, Z1 = -168, -162, 287, 292        # emprise des murs ; sol du replat a y = 83
    air = "air"
    for x in range(X0 + 1, X1):
        for z in range(Z0 + 1, Z1):
            for y in range(84, 89):
                b[(x, y, z)] = air
    for x in range(X0, X1 + 1):
        for z in range(Z0, Z1 + 1):
            bord = x in (X0, X1) or z in (Z0, Z1)
            coin = x in (X0, X1) and z in (Z0, Z1)
            b[(x, 83, z)] = melange(x, 83, z, ["cobblestone", "cobblestone", "mossy_cobblestone"]) if bord else "spruce_planks"
            if not bord:
                continue
            for y in (84, 85, 86):
                b[(x, y, z)] = "spruce_log[axis=y]" if coin else (
                    melange(x, y, z, ["cobblestone", "cobblestone", "mossy_cobblestone", "andesite"]) if y == 84 else "spruce_planks")
    for z in range(Z0, Z1 + 1):
        b[(X0, 87, z)] = b[(X1, 87, z)] = "spruce_planks"
    for z in (Z0, Z1):
        for x in range(X0 + 1, X1):
            b[(x, 87, z)] = b[(x, 88, z)] = "spruce_planks"
        for x in range(X0 + 2, X1 - 1):
            b[(x, 89, z)] = "spruce_planks"
    # porte au sud (vers le feu de camp), fenetres est et ouest
    for y in (84, 85):
        b[(-165, y, Z1)] = air
    for z in (289, 290):
        b[(X0, 85, z)] = b[(X1, 85, z)] = air
    # fond de l'atre en pierre (mur nord)
    for x in (-166, -165, -164):
        for y in (84, 85, 86):
            b[(x, y, Z0)] = melange(x, y, Z0, ["cobblestone", "mossy_cobblestone"])
    est = "spruce_stairs[facing=east,half=bottom,shape=straight,waterlogged=false]"
    ouest = "spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]"
    for z in range(Z0 - 1, Z1 + 2):
        for i in range(3):
            b[(X0 - 1 + i, 87 + i, z)] = est
            b[(X1 + 1 - i, 87 + i, z)] = ouest
        for x in (-166, -165, -164):
            b[(x, 90, z)] = "spruce_slab[type=bottom,waterlogged=false]"
    b[(-165, 89, 290)] = "lantern[hanging=true,waterlogged=false]"
    for y in range(83, 92):
        b[(-165, y, Z0 - 1)] = melange(-165, y, Z0 - 1, ["cobblestone", "cobblestone", "mossy_cobblestone"])
    b[(-165, 92, Z0 - 1)] = "cobblestone_wall"
    meubles = [("cheminette", "pos", (-164.5, 84, 288.5), 0, "mine des gobelins : baraque de mineurs du campement, mur nord"),
               ("tonneau", "block", (-167, 84, 288), 0, ""), ("caisse", "block", (-163, 84, 288), 0, ""),
               ("pioches", "block", (-167, 84, 291), 180, "")]
    return b, meubles


LOTS = {"cimetiere_marais": (("cimetiere", cimetiere), ("marais", marais)), "mine": (("mine", mine),)}


def main():
    lignes = [l[4:] if l.startswith("    ") else l for l in __doc__.strip().splitlines()[:10]]
    out = ["# " + l if l else "#" for l in lignes]
    blocs, poses = [], []
    import sys
    lot = sys.argv[1] if len(sys.argv) > 1 else "cimetiere_marais"
    sortie = os.path.join(HERE, "sortie", f"furniture_import_cheminettes_{lot}.yml")
    for nom, f in LOTS[lot]:
        b, m = f()
        blocs.append((nom, b))
        poses += m
    out.append("blocks:")
    for nom, b in blocs:
        out.append(f"  # {nom} : {len(b)} blocs")
        for (x, y, z), bloc in sorted(b.items(), key=lambda e: (e[0][1], e[0][2], e[0][0])):
            out.append(f"  - {{at: [{x}, {y}, {z}], set: \"{bloc}\"}}")
    out.append("place:")
    for typ, mode, p, yaw, note in poses:
        out.append(f"  - {{type: {typ}, {mode}: [{p[0]}, {p[1]}, {p[2]}], yaw: {yaw}}}" + (f"   # {note}" if note else ""))
    open(sortie, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    print(sortie, ":", sum(len(b) for _, b in blocs), "blocs,", len(poses), "objets")


if __name__ == "__main__":
    main()
