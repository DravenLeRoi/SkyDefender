"""
Structures de la lande (sud-ouest) : cimetiere de Little Hangleton et sa chapelle, maison des Gaunt,
mine des gobelins (chevalement, deux niveaux de galeries, chambre forte).
"""
from __future__ import annotations

import math

from batir import Chantier
from maisons import MOELLON, PIERRE, maison
from plan import SITES

SOMBRE = [("deepslate_bricks", 4), ("cracked_deepslate_bricks", 1), ("deepslate_tiles", 2), ("cobbled_deepslate", 1)]


def site(w, name):
    x, z = SITES[name]["pos"]
    return x, w.h(x, z), z


# ---------------------------------------------------------------------- cimetiere
def cimetiere(w):
    x, y, z = site(w, "cimetiere")
    c = Chantier(w, "cimetiere", x, y, z)
    rng = c.rng
    X0, Z0, X1, Z1 = -19, -16, 19, 16
    c.clear(X0 - 1, 1, Z0 - 1, X1 + 1, 30, Z1 + 1)
    for xx in range(X0, X1 + 1):
        for zz in range(Z0, Z1 + 1):
            c.set(xx, c.ground(xx, zz), zz, [("grass_block", 5), ("podzol", 2), ("coarse_dirt", 2)])
    # mur d'enceinte et grille
    for xx in range(X0, X1 + 1):
        for zz in (Z0, Z1):
            g = c.ground(xx, zz)
            if zz == Z1 and abs(xx) <= 1:
                continue
            c.set(xx, g + 1, zz, MOELLON)
            c.set(xx, g + 2, zz, "stone_brick_wall" if rng.random() < 0.9 else "mossy_stone_brick_wall")
    for zz in range(Z0, Z1 + 1):
        for xx in (X0, X1):
            g = c.ground(xx, zz)
            c.set(xx, g + 1, zz, MOELLON)
            c.set(xx, g + 2, zz, "stone_brick_wall" if rng.random() < 0.9 else "mossy_stone_brick_wall")
    for (px, pz) in ((X0, Z0), (X1, Z0), (X0, Z1), (X1, Z1), (-2, Z1), (2, Z1), (X0, 0), (X1, 0), (0, Z0)):
        g = c.ground(px, pz)
        for k in (1, 2, 3):
            c.set(px, g + k, pz, PIERRE)
        c.set(px, g + 4, pz, "stone_brick_slab[type=bottom]")
    g = c.ground(0, Z1)
    c.box(-2, g + 4, Z1, 2, g + 4, Z1, "stone_bricks")
    c.box(-1, g + 3, Z1, 1, g + 3, Z1, "iron_bars")
    c.set(-2, g + 5, Z1, "soul_lantern[hanging=false]")
    c.set(2, g + 5, Z1, "soul_lantern[hanging=false]")
    # rangees de tombes
    stones = ("stone_brick_wall", "mossy_stone_brick_wall", "cobblestone_wall", "mossy_cobblestone_wall", "andesite_wall")
    for gx in range(X0 + 3, X1 - 2, 4):
        for gz in (-11, -5, 4, 10):
            if (abs(gx) < 5 and gz in (-11, -5)) or (gx > 5 and gz < -2) or rng.random() < 0.12:
                continue
            g = c.ground(gx, gz)
            c.set(gx, g, gz, "podzol")
            c.set(gx, g, gz + 1, "coarse_dirt")
            c.set(gx, g + 1, gz - 1, rng.choice(stones))
            r = rng.random()
            if r < 0.25:
                c.set(gx, g + 2, gz - 1, "stone_brick_slab[type=bottom]")
            elif r < 0.4:
                c.set(gx, g + 1, gz, "candle[candles=%d,lit=true]" % rng.randint(1, 3))
            elif r < 0.55:
                c.set(gx, g + 1, gz, rng.choice(("lily_of_the_valley", "poppy", "white_tulip")))
    # tombe des Jedusor : ange de la mort, chaudron
    sx, sz = 0, -9
    g = c.ground(sx, sz)
    c.box(sx - 1, g + 1, sz - 1, sx + 1, g + 2, sz + 1, "polished_blackstone")
    for k in range(3, 8):
        c.set(sx, g + k, sz, "polished_andesite" if k < 7 else "smooth_stone")
    c.set(sx, g + 8, sz, "skeleton_skull[rotation=8]")
    c.be(sx, g + 8, sz, "minecraft:skull")
    for s in (-1, 1):                                                       # ailes
        c.stairs(sx + s, g + 6, sz, "stone_brick", "west" if s > 0 else "east", half="top")
        c.set(sx + 2 * s, g + 7, sz, "stone_brick_slab[type=bottom]")
        c.stairs(sx + 2 * s, g + 6, sz, "stone_brick", "east" if s > 0 else "west", half="top")
        c.set(sx + 3 * s, g + 7, sz, "stone_brick_wall")
        c.set(sx + 3 * s, g + 8, sz, "stone_brick_wall")
    for k in range(3, 9):                                                   # faux
        c.set(sx + 1, g + k, sz + 1, "iron_bars")
    c.set(sx + 2, g + 8, sz + 1, "stone_brick_slab[type=top]")
    c.station(sx, g + 1, sz + 4, "soul_campfire[facing=north,lit=true,signal_fire=false]")
    c.set(sx, g + 2, sz + 4, "cauldron")
    # if : grand conifere sombre
    tx, tz = -14, -11
    g = c.ground(tx, tz)
    for k in range(0, 13):
        c.set(tx, g + k, tz, "spruce_log[axis=y]")
    for k in range(3, 15):
        r = 3.4 * (1 - (k - 3) / 12) + 0.6
        c.disc(tx, g + k, tz, r, "spruce_leaves", only_air=True)
    # ---- chapelle et clocher (repere), crypte en dessous
    m = maison(c, 8, -13, 9, 9, etages=1, porte="west", mur_bas=PIERRE, toit="deepslate_tile", hauteur=5,
               cheminee=False, lumiere="soul_lantern", bois="spruce", vitre="purple_stained_glass_pane",
               plancher="polished_andesite", base="stone_bricks")
    y1 = m["niveaux"][0]
    c.box(11, 1, -15, 13, 14, -13, PIERRE, hollow=True)
    c.clear(12, 9, -15, 12, 11, -15)
    c.clear(12, 9, -13, 12, 11, -13)
    c.clear(11, 9, -14, 11, 11, -14)
    c.clear(13, 9, -14, 13, 11, -14)
    c.station(12, 11, -14, "bell[attachment=ceiling,facing=north]")
    c.set(12, 12, -14, "stone_bricks")
    top = c.cone_roof(12, -14, 15, 2.4, "deepslate_tiles", steep=1.5, tip="lightning_rod")
    c.set(12, 14, -14, "sea_lantern")
    c.landmark(12, top, -14, "clocher de la chapelle")
    c.box(15, y1, -10, 15, y1, -8, "polished_blackstone")                   # autel
    c.set(15, y1 + 1, -9, "candle[candles=4,lit=true]")
    for bz in (-11, -7):
        c.stairs(11, y1, bz, "spruce", "east")
        c.stairs(13, y1, bz, "spruce", "east")
    # crypte
    c.box(7, -8, -14, 17, -1, -4, SOMBRE)
    c.clear(8, -7, -13, 16, -3, -5)
    c.set(15, 0, -12, "spruce_trapdoor[facing=west,half=top,open=false]")
    for k in range(-7, 0):
        c.set(15, k, -12, "ladder[facing=west]")
        c.set(16, k, -12, "deepslate_bricks")
    for sz_ in (-11, -7):                                                    # sarcophages
        c.box(9, -7, sz_, 11, -7, sz_, "polished_blackstone")
        c.box(9, -6, sz_, 11, -6, sz_, "polished_blackstone_slab[type=bottom]")
    c.chest(12, -7, -11, "south", "moyen")
    c.chest(12, -7, -7, "north", "moyen")
    c.chest(9, -7, -9, "east", "rare")
    c.set(13, -3, -9, "soul_lantern[hanging=true]")
    for i in range(10):
        c.set(rng.randint(8, 16), rng.randint(-5, -3), rng.randint(-13, -5), "cobweb", only_air=True)
    c.reserve(X0 - 1, Z0 - 1, X1 + 1, Z1 + 1)


# ---------------------------------------------------------------------- maison des Gaunt
def maison_des_gaunt(w):
    x, y, z = site(w, "maison_des_gaunt")
    c = Chantier(w, "maison_des_gaunt", x, y, z)
    rng = c.rng
    m = maison(c, -5, -4, 11, 8, etages=1, porte="south", mur_bas=[("mossy_cobblestone", 4), ("cobblestone", 3), ("mud_bricks", 2)],
               toit="spruce", bois="spruce", lumiere="soul_lantern", vitre="iron_bars")
    y1 = m["niveaux"][0]
    for i in range(34):                                                     # toit creve, murs eventres
        c.set(rng.randint(-6, 6), rng.randint(6, 10), rng.randint(-5, 4), "air")
    for i in range(7):
        c.set(rng.choice((-5, 5)), rng.randint(2, 4), rng.randint(-3, 2), "air")
    for i in range(14):
        c.set(rng.randint(-4, 4), rng.randint(1, 4), rng.randint(-3, 2), "cobweb", only_air=True)
    hx, hy, hz = m["cheminee"]
    for k in range(3):
        c.set(hx, hy + k, hz, MOELLON)
    c.smoke(hx, hy + 4, hz)
    c.landmark(hx, hy + 4, hz, "fumee de la cheminee")
    c.door(m["porte"][0], 1, m["porte"][1], "south", "spruce", open_=True)
    c.set(-3, y1, -2, "cauldron")
    c.chest(3, y1, -3, "west", "moyen")
    c.set(-1, 0, 0, "spruce_trapdoor[facing=north,half=top,open=false]")     # cachette sous le plancher
    c.box(-2, -3, -1, 0, -1, 1, MOELLON)
    c.set(-1, -1, 0, "air")
    c.chest(-1, -2, 0, "south", "rare")
    c.station(2, y1, 2, "brewing_stand", "alambic")
    c.set(2, y1 - 1, 2, "spruce_planks")
    # jardin en friche, cloture effondree, puits
    for i in range(48):
        a = i * 2 * math.pi / 48
        px, pz = round(math.cos(a) * 11), round(math.sin(a) * 10)
        if rng.random() < 0.55:
            c.set(px, c.ground(px, pz) + 1, pz, "spruce_fence", only_air=True)
    for i in range(40):
        px, pz = rng.randint(-10, 10), rng.randint(-9, 9)
        if -6 <= px <= 6 and -5 <= pz <= 4:
            continue
        g = c.ground(px, pz)
        if c.is_air(px, g + 1, pz):
            c.set(px, g + 1, pz, rng.choice(("dead_bush", "fern", "short_grass", "fern")))
            if c.get(px, g, pz).split(":")[-1] not in ("grass_block", "podzol", "coarse_dirt", "dirt"):
                c.set(px, g, pz, "podzol")
    for (tx, tz) in ((-9, -7), (9, 6)):
        g = c.ground(tx, tz)
        for k in range(1, rng.randint(5, 8)):
            c.set(tx, g + k, tz, "stripped_spruce_log[axis=y]")
        c.set(tx + 1, g + 4, tz, "stripped_spruce_log[axis=x]")
    c.reserve(-12, -11, 12, 11)


# ---------------------------------------------------------------------- mine des gobelins
def _galerie(c, p0, p1, y, large=1, rails=True):
    """Galerie etayee de p0 a p1 (axe x ou z), sol a y, 3 de haut."""
    rng = c.rng
    (x0, z0), (x1, z1) = p0, p1
    along_x = z0 == z1
    n = abs(x1 - x0) if along_x else abs(z1 - z0)
    sx = (1 if x1 > x0 else -1) if along_x else 0
    sz = 0 if along_x else (1 if z1 > z0 else -1)
    for i in range(n + 1):
        px, pz = x0 + sx * i, z0 + sz * i
        for s in range(-large, large + 1):
            qx, qz = (px, pz + s) if along_x else (px + s, pz)
            c.clear(qx, y + 1, qz, qx, y + 3, qz)
            cur = c.get(qx, y, qz).split(":")[-1]
            if cur in ("air", "water", "lava"):
                c.set(qx, y, qz, "oak_planks")                               # passerelle au-dessus du vide
            if c.get(qx, y + 4, qz).split(":")[-1] in ("lava", "water"):
                c.set(qx, y + 4, qz, "cobblestone")
        for s in (-large - 1, large + 1):                                    # parois : jamais de lave ni d'eau
            qx, qz = (px, pz + s) if along_x else (px + s, pz)
            for k in (1, 2, 3):
                if c.get(qx, y + k, qz).split(":")[-1] in ("lava", "water"):
                    c.set(qx, y + k, qz, "cobblestone")
        if i % 4 == 0:                                                       # etais
            for s in (-large, large):
                qx, qz = (px, pz + s) if along_x else (px + s, pz)
                c.set(qx, y + 1, qz, "oak_fence")
                c.set(qx, y + 2, qz, "oak_fence")
            for s in range(-large, large + 1):
                qx, qz = (px, pz + s) if along_x else (px + s, pz)
                c.set(qx, y + 3, qz, "oak_planks")
            if i % 12 == 0:
                c.set(px, y + 2, pz, "lantern[hanging=true]")
        elif rng.random() < 0.05:
            c.set(px, y + 3, pz, "cobweb")
        if rails and rng.random() < 0.9:
            c.set(px, y + 1, pz, "rail[shape=%s]" % ("east_west" if along_x else "north_south"))


def mine_des_gobelins(w):
    x, y, z = site(w, "mine_des_gobelins")
    c = Chantier(w, "mine_des_gobelins", x, y, z)
    A, B = 42 - y, 22 - y                                                   # niveaux de galeries (y = 42 et y = 22)
    c.clear(-13, 1, -13, 13, 30, 13)
    # ---- chevalement au-dessus du puits : le repere
    for (px, pz) in ((-2, -2), (2, -2), (-2, 2), (2, 2)):
        for k in range(0, 13):
            c.set(px, k, pz, "spruce_log[axis=y]")
    for k in (4, 8, 12):
        c.box(-2, k, -2, 2, k, -2, "spruce_log[axis=x]")
        c.box(-2, k, 2, 2, k, 2, "spruce_log[axis=x]")
        c.box(-2, k, -2, -2, k, 2, "spruce_log[axis=z]")
        c.box(2, k, -2, 2, k, 2, "spruce_log[axis=z]")
    c.box(-3, 13, -3, 3, 13, 3, "spruce_slab[type=bottom]")
    c.box(-1, 12, 0, 1, 12, 0, "stripped_spruce_log[axis=x]")
    for k in range(B + 6, 12):
        c.set(1, k, 1, "iron_chain[axis=y]")
    c.set(0, 14, 0, "spruce_fence")
    c.set(0, 15, 0, "lantern[hanging=false]")
    c.landmark(0, 15, 0, "chevalement de la mine")
    # ---- puits : coque de pierre, echelle sur la paroi nord
    c.box(-2, B - 1, -2, 2, -1, 2, MOELLON)
    c.clear(-1, B + 1, -1, 1, 0, 1)
    c.box(-1, B, -1, 1, B, 1, "cobblestone")
    for k in range(B + 1, 1):
        c.set(0, k, -1, "ladder[facing=south]")
    c.box(-2, 0, -2, 2, 0, 2, "cobblestone")
    c.clear(-1, 0, -1, 1, 0, 1)
    for dx in range(-2, 3):                                                 # garde-corps, ouvert cote echelle
        for dz in range(-2, 3):
            if max(abs(dx), abs(dz)) == 2 and (dx, dz) != (0, -2):
                c.set(dx, 1, dz, "spruce_fence")
    # ---- bureau, voie de surface et terril
    m = maison(c, 6, -9, 7, 7, etages=1, porte="west", toit="spruce", bois="spruce", mur_bas=MOELLON, cheminee=False)
    c.chest(11, 1, -4, "north", "commun")
    c.set(11, 1, -8, "crafting_table")
    c.station(10, 1, -8, "furnace[facing=south,lit=false]", "four")
    for i in range(3, 12):
        c.set(0, c.ground(0, i) + 1, i, "rail[shape=north_south]")
    c.sphere(0, c.ground(0, 13), 13, 3.5, 3.0, 3.5, [("cobblestone", 3), ("stone", 2), ("andesite", 2), ("tuff", 1)],
             top_only=True)
    # ---- niveau A
    for (p0, p1) in (((-34, 0), (34, 0)), ((-22, -24), (-22, 24)), ((22, -24), (22, 24)), ((0, 2), (0, 26)),
                     ((0, -2), (0, -26)), ((-22, -24), (0, -24)), ((0, 26), (22, 26))):
        _galerie(c, p0, p1, A)
    c.clear(-1, A + 1, -2, 1, A + 3, 2)
    c.set(0, A, -1, "air")                                                  # le puits continue vers le niveau B
    for k in range(A, A + 4):
        c.set(0, k, -1, "ladder[facing=south]")
        c.set(0, k, -2, "cobblestone")
    for (ax, az, f, tier) in ((-34, 1, "north", "commun"), (34, -1, "south", "moyen"), (-22, 24, "north", "commun"),
                              (22, -24, "south", "moyen"), (0, 26, "north", "commun")):
        c.chest(ax, A + 1, az, f, tier, block="barrel")
    # ---- niveau B : galerie et chambre forte
    _galerie(c, (0, 2), (0, 20), B)
    c.clear(-1, B + 1, -1, 1, B + 3, 2)
    c.box(-6, B - 1, 21, 6, B + 7, 33, SOMBRE)
    c.clear(-4, B + 1, 23, 4, B + 5, 31)
    c.box(-4, B, 23, 4, B, 31, "polished_deepslate")
    c.clear(0, B + 1, 21, 0, B + 2, 22)
    c.box(-1, B + 1, 21, 1, B + 3, 21, "iron_bars")
    c.clear(0, B + 1, 21, 0, B + 2, 21)
    for (gx, gz) in ((-4, 23), (4, 23), (-4, 31), (4, 31)):
        c.box(gx, B + 1, gz, gx, B + 5, gz, "gilded_blackstone")
    c.set(0, B + 5, 27, "sea_lantern")
    c.set(0, B + 6, 27, "sea_lantern")
    c.chest(-2, B + 1, 31, "north", "rare")
    c.chest(2, B + 1, 31, "north", "rare")
    c.chest(-4, B + 1, 27, "east", "moyen")
    c.station(4, B + 1, 27, "anvil[facing=east]", "enclume")
    c.reserve(-13, -13, 13, 15)


def build(w, log=print):
    for f in (cimetiere, maison_des_gaunt, mine_des_gobelins):
        f(w)
        log(f"structure : {f.__name__}")
