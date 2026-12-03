"""
Structures du parc de Poudlard (centre de la carte, sous l'ile) :
cercle de pierres (point d'arrivee des defenseurs), cabane de Hagrid, Saule Cogneur et son passage,
Chambre des Secrets (grand donjon souterrain de la zone finale).
"""
from __future__ import annotations

import math

from batir import Chantier
from plan import SITES

PIERRE = [("stone_bricks", 5), ("cracked_stone_bricks", 1), ("mossy_stone_bricks", 1.5), ("cobblestone", 1)]
MOELLON = [("cobblestone", 4), ("mossy_cobblestone", 2), ("stone", 1), ("andesite", 1)]
SOMBRE = [("deepslate_bricks", 4), ("cracked_deepslate_bricks", 1), ("deepslate_tiles", 2), ("cobbled_deepslate", 1)]
ECORCE = [("oak_wood", 3), ("spruce_wood", 1.2), ("stripped_oak_wood", 0.4)]


def site(w, name):
    x, z = SITES[name]["pos"]
    return x, w.h(x, z), z


# ---------------------------------------------------------------------- cercle de pierres
def cercle_de_pierres(w):
    x, y, z = site(w, "cercle_de_pierres")
    c = Chantier(w, "cercle_de_pierres", x, y, z)
    c.clear(-10, 1, -10, 10, 14, 10)
    c.foundation(-8, -8, 8, 8, 0, "dirt")
    c.disc(0, 0, 0, 7.5, [("stone_bricks", 4), ("mossy_stone_bricks", 2), ("cobblestone", 2), ("grass_block", 1.5)])
    c.disc(0, 0, 0, 2.4, "polished_andesite")
    c.disc(0, 0, 0, 1.0, "chiseled_stone_bricks")
    c.set(0, 0, 0, "sea_lantern")
    tops = []
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        px, pz = round(math.cos(a) * 7.2), round(math.sin(a) * 7.2)
        hgt = 5 if i % 2 == 0 else 4
        tx, tz = round(-math.sin(a)), round(math.cos(a))
        for k in range(0, hgt + 1):
            c.set(px, k, pz, MOELLON)
            if k < hgt:
                c.set(px + tx, k, pz + tz, MOELLON)
        tops.append((px, hgt, pz))
    for i in (0, 2, 4, 6):                      # linteaux des trilithes
        (ax, ah, az), (bx, bh, bz) = tops[i], tops[i + 1]
        c.line((ax, 6, az), (bx, 6, bz), "stone_bricks")
        c.set(bx, 5, bz, "cobblestone")
    for (dx, dz) in ((4, 4), (-4, 4), (4, -4), (-4, -4)):
        c.set(dx, 1, dz, "andesite_wall")
        c.set(dx, 2, dz, "soul_lantern[hanging=false]")
    c.landmark(0, 1, 0, "arrivee des defenseurs")


# ---------------------------------------------------------------------- cabane de Hagrid
def cabane_de_hagrid(w):
    x, y, z = site(w, "cabane_de_hagrid")
    c = Chantier(w, "cabane_de_hagrid", x, y, z)
    c.clear(-9, 1, -9, 17, 18, 9)
    c.foundation(-6, -6, 6, 6, 0, "cobblestone")
    c.disc(0, 0, 0, 5.3, MOELLON)
    c.disc(0, 0, 0, 4.3, "spruce_planks")
    c.cylinder(0, 0, 1, 4, 5.3, MOELLON, hollow=4.4)
    c.disc(0, 5, 0, 5.3, "spruce_planks")
    for (wx, wz) in ((5, 0), (-5, 0), (0, -5)):          # fenetres
        c.set(wx, 2, wz, "glass_pane")
        c.set(wx, 3, wz, "glass_pane")
    c.clear(0, 1, 5, 0, 2, 5)
    c.door(0, 1, 5, "south", "spruce")
    c.cone_roof(0, 0, 5, 6.6, [("dark_oak_planks", 3), ("spruce_planks", 2)], steep=0.85)
    for k in range(-1, 14):                              # cheminee
        c.set(4, k, -4, MOELLON)
    c.smoke(4, 15, -4)
    c.landmark(4, 15, -4, "fumee de la cheminee")
    # interieur
    c.station(-3, 1, -2, "furnace[facing=east,lit=false]", "four")
    c.set(-3, 1, -1, "crafting_table")
    c.chest(3, 1, -2, "west", "commun")
    c.chest(3, 1, -1, "west", "commun", block="barrel")
    c.set(0, 1, -3, "spruce_fence")
    c.set(0, 2, -3, "brown_carpet")
    c.stairs(1, 1, -3, "spruce", "west")
    c.set(-2, 1, 2, "brown_wool")
    c.set(-1, 1, 2, "brown_wool")
    c.set(0, 4, 0, "lantern[hanging=true]")
    c.set(2, 1, 3, "cauldron")
    # potager de citrouilles
    c.box(8, 0, -4, 16, 0, 4, [("coarse_dirt", 3), ("podzol", 2), ("grass_block", 1)])
    c.walls(8, 1, -4, 16, 1, 4, "oak_fence")
    c.clear(8, 1, 0, 8, 1, 0)
    for i in range(11):
        px, pz = c.rng.randint(9, 15), c.rng.randint(-3, 3)
        c.set(px, 1, pz, "pumpkin" if c.rng.random() < 0.8 else "jack_o_lantern[facing=west]")
    c.set(12, 1, 0, "oak_fence")
    c.set(12, 2, 0, "hay_block[axis=y]")
    c.set(12, 3, 0, "carved_pumpkin[facing=west]")
    c.set(12, 2, 1, "oak_fence")
    c.set(12, 2, -1, "oak_fence")
    # tas de bois et seuil
    for i in range(3):
        for k in range(2):
            c.set(-7, 1 + k, -1 + i, "spruce_log[axis=x]")
    for k in range(1, 4):
        c.set(0, 0, 5 + k, "cobblestone")
    c.reserve(-9, -9, 17, 9)


# ---------------------------------------------------------------------- Saule Cogneur
def saule_cogneur(w):
    x, y, z = site(w, "saule_cogneur")
    c = Chantier(w, "saule_cogneur", x, y, z)
    c.clear(-13, 1, -13, 13, 34, 13)
    c.sphere(0, 0, 0, 8, 2.8, 8, [("grass_block", 5), ("coarse_dirt", 1)], top_only=True)
    c.sphere(0, -1, 0, 7, 2.6, 7, "dirt", top_only=True)
    for i in range(7):                                    # racines
        a = i * 2 * math.pi / 7 + 0.3
        c.line((0, 3, 0), (math.cos(a) * 7, 0, math.sin(a) * 7), ECORCE, r=1.0)
    c.line((0, 0, 0), (1, 6, 0), "oak_wood", r=2.6)
    c.line((1, 6, 0), (-1, 11, 1), "oak_wood", r=2.1)
    c.line((-1, 11, 1), (0, 14, 0), "spruce_wood", r=1.8)
    top = (0, 14, 0)
    hi = 14
    for i in range(8):                                    # branches noueuses, terminees par une massue
        a = i * 2 * math.pi / 8 + c.rng.uniform(-0.2, 0.2)
        ln = c.rng.uniform(5, 8)
        mid = (top[0] + math.cos(a) * ln * 0.55, top[1] + c.rng.uniform(3, 6), top[2] + math.sin(a) * ln * 0.55)
        end = (top[0] + math.cos(a) * ln * 1.5, mid[1] + c.rng.uniform(1, 5), top[2] + math.sin(a) * ln * 1.5)
        c.line(top, mid, "oak_wood", r=1.2)
        c.line(mid, end, "oak_wood", r=0.8)
        c.sphere(round(end[0]), round(end[1]), round(end[2]), 1.7, 1.7, 1.7, "spruce_wood")
        hi = max(hi, int(end[1]) + 2)
        for s in range(c.rng.randint(4, 7)):              # rameaux pendants
            sx, sz = round(end[0]) + c.rng.randint(-2, 2), round(end[2]) + c.rng.randint(-2, 2)
            for k in range(c.rng.randint(3, 8)):
                c.set(sx, round(end[1]) - 1 - k, sz, "oak_leaves", only_air=True)
    c.landmark(0, hi, 0, "arbre geant aux branches en massue")
    # passage entre les racines : puits, galerie et petite cave
    c.box(-1, -9, -5, 1, 0, -2, "stone", only_air=False)
    c.clear(0, -8, -3, 0, 2, -3)
    for k in range(-8, 1):
        c.set(0, k, -3, "ladder[facing=north]")
    c.set(0, 1, -4, "air")
    c.set(0, 2, -4, "air")
    c.box(-2, -10, -22, 2, -5, -4, MOELLON, hollow=True)
    c.clear(0, -8, -12, 0, -7, -4)
    c.box(-1, -9, -13, 1, -9, -4, MOELLON)
    c.clear(-3, -8, -20, 3, -5, -14)
    c.box(-4, -9, -21, 4, -4, -13, MOELLON, only_air=False, hollow=True)
    c.clear(0, -8, -13, 0, -7, -13)
    c.chest(0, -8, -20, "south", "moyen")
    c.chest(-3, -8, -17, "east", "commun")
    c.set(2, -5, -17, "soul_lantern[hanging=true]")
    for (wx, wy, wz) in ((3, -5, -20), (-3, -6, -14), (3, -8, -14), (-2, -5, -19)):
        c.set(wx, wy, wz, "cobweb")
    c.reserve(-13, -13, 13, 13)


# ---------------------------------------------------------------------- Chambre des Secrets
def chambre_des_secrets(w):
    x, y, z = site(w, "chambre_des_secrets")
    c = Chantier(w, "chambre_des_secrets", x, y, z)
    F = 30 - y                                            # y relatif du sol de la Chambre (y = 30)
    # ---- pavillon de surface
    c.clear(-8, 1, -8, 8, 16, 8)
    c.foundation(-6, -6, 6, 6, 0, "stone_bricks")
    c.disc(0, 0, 0, 6.2, [("polished_andesite", 3), ("stone_bricks", 2), ("mossy_stone_bricks", 1)])
    for i in range(8):
        a = i * math.pi / 4 + math.pi / 8
        px, pz = round(math.cos(a) * 5), round(math.sin(a) * 5)
        for k in range(1, 6):
            c.set(px, k, pz, "stone_brick_wall" if 1 < k < 5 else "chiseled_stone_bricks")
    c.disc(0, 6, 0, 5.8, "dark_prismarine", hollow=4.2)
    c.sphere(0, 6, 0, 5.6, 4.2, 5.6, "dark_prismarine", hollow=0.62, top_only=True)
    c.set(0, 10, 0, "sea_lantern")
    c.set(0, 11, 0, "prismarine_wall")
    c.set(0, 9, 0, "verdant_froglight[axis=y]")
    c.landmark(0, 11, 0, "pavillon a dome vert")
    # ---- puits : coque de pierre, echelle, bassin au fond pour amortir la chute
    c.box(-2, F - 3, -2, 2, 0, 2, PIERRE)
    c.clear(-1, F - 1, -1, 1, 0, 1)
    c.box(-1, F - 1, -1, 1, F, 1, "water")
    for k in range(F + 1, 1):
        c.set(0, k, -1, "ladder[facing=south]")
    for (dx, dz) in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        c.set(dx, 1, dz, "stone_brick_wall")
    # ---- antichambre
    c.box(-4, F - 1, 2, 4, F + 6, 10, SOMBRE)
    c.clear(-3, F + 1, 3, 3, F + 5, 9)
    c.clear(0, F + 1, 2, 0, F + 2, 2)
    c.set(0, F + 5, 6, "sea_lantern")
    c.chest(-3, F + 1, 8, "east", "moyen")
    c.chest(3, F + 1, 8, "west", "moyen")
    # ---- couloir aux serpents
    c.box(-3, F - 1, 10, 3, F + 6, 34, SOMBRE)
    c.clear(-1, F + 1, 10, 1, F + 4, 34)
    for zz in range(12, 34, 4):
        for s in (-1, 1):
            for k in (1, 2, 3):
                c.set(2 * s, F + k, zz, "dark_prismarine")
            c.set(2 * s, F + 4, zz, "prismarine_bricks")
            c.set(s, F + 4, zz, "verdant_froglight[axis=y]" if zz % 8 == 0 else "prismarine_brick_slab[type=top]")
    c.box(-1, F + 3, 34, 1, F + 4, 34, "iron_bars")
    # ---- grande salle
    c.box(-11, F - 3, 35, 11, F + 15, 94, SOMBRE)
    c.clear(-9, F + 1, 36, 9, F + 12, 79)
    for xx in range(-9, 10):
        for zz in range(36, 80):
            c.set(xx, F, zz, "dark_prismarine" if (xx + zz) % 2 == 0 else "deepslate_tiles")
    c.box(-2, F, 36, 2, F, 79, "polished_deepslate")
    for s in (-1, 1):                                      # canaux d'eau eclaires par le fond
        c.box(6 * s, F - 1, 38, 7 * s, F - 1, 76, "prismarine")
        c.box(6 * s, F, 38, 7 * s, F, 76, "water")
        for zz in range(40, 76, 6):
            c.set(6 * s, F - 1, zz, "sea_lantern")
    for zz in range(40, 76, 6):                            # statues de serpents le long de l'allee
        for s in (-1, 1):
            for k in (1, 2, 3):
                c.set(4 * s, F + k, zz, "dark_prismarine")
            c.set(4 * s, F + 4, zz, "prismarine_bricks")
            c.set(3 * s, F + 4, zz, "prismarine_bricks")
            c.stairs(3 * s, F + 3, zz, "prismarine_brick", "west" if s > 0 else "east", half="top")
            c.set(4 * s, F + 5, zz, "verdant_froglight[axis=y]")
    for zz in range(39, 78, 6):                            # piliers et lanternes des murs
        for s in (-1, 1):
            c.box(9 * s, F + 1, zz, 9 * s, F + 12, zz, "polished_deepslate")
            c.set(8 * s, F + 7, zz, "deepslate_bricks")
            c.set(8 * s, F + 6, zz, "soul_lantern[hanging=true]")
    for zz in range(36, 80, 4):                            # nervures de la voute
        c.box(-9, F + 12, zz, 9, F + 12, zz, "polished_deepslate")
        for s in (-1, 1):
            c.box(8 * s, F + 11, zz, 9 * s, F + 11, zz, "polished_deepslate")
    c.clear(-1, F + 1, 35, 1, F + 4, 35)
    # ---- visage de Serpentard au fond de la salle
    FACE = [("smooth_stone", 3), ("andesite", 2), ("polished_andesite", 1)]
    c.box(-7, F + 1, 78, 7, F + 12, 79, FACE)
    c.box(-6, F + 9, 77, 6, F + 10, 77, FACE)             # arcade sourciliere
    c.box(-1, F + 5, 77, 1, F + 8, 77, FACE)              # nez
    c.box(0, F + 5, 76, 0, F + 7, 76, FACE)
    for s in (-1, 1):
        c.box(3 * s, F + 7, 78, 4 * s, F + 8, 78, "black_concrete")     # yeux
        c.set(3 * s, F + 7, 78, "verdant_froglight[axis=z]")
        for i, xx in enumerate(range(2, 7)):                             # barbe en meches
            c.box(xx * s, F + 1, 77, xx * s, F + 4 - (i % 2), 77, "stone" if i % 2 else "andesite")
    c.box(-2, F + 9, 76, 2, F + 12, 76, FACE)             # front
    c.clear(-1, F + 1, 76, 1, F + 3, 82)                  # la bouche ouvre sur la salle du tresor
    c.set(0, F + 4, 77, "iron_bars")
    # ---- salle du tresor
    c.clear(-4, F + 1, 83, 4, F + 5, 91)
    c.box(-4, F, 83, 4, F, 91, "polished_blackstone_bricks")
    c.set(0, F + 5, 87, "sea_lantern")
    c.set(0, F + 6, 87, "sea_lantern")
    for (cx, tier) in ((-2, "tres_rare"), (0, "tres_rare"), (2, "tres_rare")):
        c.chest(cx, F + 1, 91, "north", tier)
    c.station(0, F + 1, 87, "enchanting_table", "enchantement")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if max(abs(dx), abs(dz)) == 2 and not (dz == -2 and abs(dx) <= 1) and not (dz == 2 and abs(dx) <= 2):
                c.set(dx, F + 1, 87 + dz, "bookshelf")
                c.set(dx, F + 2, 87 + dz, "bookshelf")
    c.station(3, F + 1, 84, "anvil[facing=north]", "enclume")
    c.set(-3, F + 1, 84, "gold_block")
    # ---- coffres et gardiens de la grande salle
    for s in (-1, 1):
        c.clear(10 * s, F + 1, 57, 10 * s, F + 2, 59)
        c.chest(10 * s, F + 1, 58, "west" if s > 0 else "east", "rare")
    c.spawner(-5, F + 1, 50, "skeleton")
    c.spawner(5, F + 1, 64, "zombie")
    c.spawner(-3, F + 1, 90, "cave_spider", count=2)
    c.reserve(-8, -8, 8, 8)


def build(w, log=print):
    for f in (cercle_de_pierres, cabane_de_hagrid, saule_cogneur, chambre_des_secrets):
        f(w)
        log(f"structure : {f.__name__}")
