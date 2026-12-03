"""
Structures du quadrant nord-ouest (montagnes) : village de Pre-au-Lard, Cabane hurlante,
gare et Poudlard Express avec son viaduc.
"""
from __future__ import annotations

import math

from batir import Chantier
from maisons import MOELLON, PIERRE, lampadaire, maison, table
from plan import SITES

PAVE = [("cobblestone", 3), ("andesite", 2), ("stone", 1.5), ("polished_andesite", 0.6), ("mossy_cobblestone", 0.5)]
VIEUX_BOIS = [("spruce_planks", 4), ("dark_oak_planks", 3), ("stripped_spruce_log", 1)]


def site(w, name):
    x, z = SITES[name]["pos"]
    return x, w.h(x, z), z


# ---------------------------------------------------------------------- Pre-au-Lard
def pre_au_lard(w):
    x, y, z = site(w, "pre_au_lard")
    c = Chantier(w, "pre_au_lard", x, y, z)
    # place, rues et fontaine gelee
    c.disc(0, 0, 0, 10.5, PAVE)
    c.clear(-11, 1, -11, 11, 12, 11)
    for (x0, z0, x1, z1) in ((-2, -18, 2, -10), (-2, 10, 2, 26), (-30, -2, -10, 2), (10, -2, 30, 2),
                             (-14, 8, -11, 14), (11, 8, 13, 14), (-28, -20, -11, -18), (11, -20, 28, -18)):
        c.box(x0, 0, z0, x1, 0, z1, PAVE)
        c.clear(x0, 1, z0, x1, 5, z1)
    c.disc(0, 1, 0, 3.3, "stone_bricks", hollow=2.3)
    c.disc(0, 0, 0, 2.3, "stone_bricks")
    c.disc(0, 1, 0, 2.2, "packed_ice")
    for k in (1, 2, 3):
        c.set(0, k, 0, "stone_brick_wall" if k > 1 else "chiseled_stone_bricks")
    c.set(0, 4, 0, "soul_lantern[hanging=false]")
    for (lx, lz) in ((8, 8), (-8, 8), (8, -8), (-8, -8), (0, -17), (0, 22), (-26, 0), (26, 0)):
        lampadaire(c, lx, lz)

    # ---- Les Trois Balais : grande auberge au nord de la place
    m = maison(c, -10, -32, 21, 14, etages=2, porte="south", toit="dark_oak", neige=True, hauteur=4)
    y1, y2 = m["niveaux"]
    c.box(-8, y1, -30, 4, y1, -30, "spruce_planks")                       # comptoir
    c.box(-8, y1 + 1, -30, 4, y1 + 1, -30, "spruce_slab[type=bottom]")
    c.station(-6, y1 + 1, -30, "brewing_stand", "alambic")
    c.station(0, y1 + 1, -30, "brewing_stand", "alambic")
    c.chest(-9, y1, -31, "east", "commun", block="barrel")
    c.chest(6, y1, -31, "south", "commun", block="barrel")
    c.set(7, y1, -31, "barrel[facing=up]")
    c.be(7, y1, -31, "minecraft:barrel")
    for (tx, tz) in ((-6, -25), (-1, -24), (4, -25), (7, -22), (-7, -21)):
        table(c, tx, y1, tz)
    c.set(8, y1, -27, "cauldron")
    c.chest(-9, y2, -21, "east", "moyen")
    c.chest(8, y2, -30, "west", "commun")
    c.chest(8, y2, -21, "west", "commun")
    for zz in (-28, -24):
        c.box(-2, y2, zz, -2, y2 + 2, zz, "spruce_planks")                 # cloisons des chambres
    c.set(-1, 3, -18, "spruce_fence")                                     # enseigne : trois balais
    for i, bx in enumerate((-2, 0, 2)):
        c.set(bx, 4, -17, "spruce_fence")
        c.set(bx, 3, -17, "hay_block[axis=y]")

    # ---- Honeydukes : confiserie rose, a l'est
    m = maison(c, 14, -7, 11, 13, etages=2, porte="west", mur_bas=[("pink_terracotta", 4), ("magenta_terracotta", 1)],
               enduit="white_terracotta", toit="mangrove", neige=True, vitre="pink_stained_glass_pane")
    y1, y2 = m["niveaux"]
    for zz in (-5, -3, -1, 1, 3):
        c.set(23, y1, zz, c.rng.choice(("lime_glazed_terracotta", "pink_glazed_terracotta", "yellow_glazed_terracotta",
                                         "light_blue_glazed_terracotta")))
        c.set(23, y1 + 1, zz, "cake")
    c.box(17, y1, -2, 20, y1, -2, "birch_planks")
    c.set(18, y1 + 1, -2, "cake")
    c.chest(22, y1, 4, "north", "commun")
    c.chest(16, y2, 4, "north", "commun", block="barrel")
    c.chest(22, y2, -5, "west", "commun")
    # passage secret : trappe de la cave, galerie vers l'est
    c.box(19, -7, 1, 25, -2, 5, MOELLON)
    c.clear(20, -6, 2, 24, -3, 4)
    c.set(21, 0, 3, "spruce_trapdoor[facing=north,half=top,open=false]")
    for k in range(-6, 0):
        c.set(21, k, 3, "ladder[facing=east]")
        c.set(20, k, 3, "cobblestone")
    c.box(25, -7, 2, 40, -2, 4, MOELLON)
    c.box(34, -7, 1, 41, -2, 5, MOELLON)
    c.clear(25, -6, 3, 38, -5, 3)
    c.clear(36, -6, 2, 39, -4, 4)
    c.chest(39, -6, 3, "west", "moyen")
    c.set(30, -5, 3, "cobweb")
    c.set(24, -3, 2, "soul_lantern[hanging=true]")

    # ---- Zonko : farces et attrapes, a l'ouest
    m = maison(c, -24, -7, 11, 13, etages=2, porte="east", mur_bas=[("orange_terracotta", 4), ("yellow_terracotta", 1)],
               enduit="purple_terracotta", toit="acacia", neige=True, vitre="orange_stained_glass_pane")
    y1, y2 = m["niveaux"]
    for zz in (-5, -2, 1, 4):
        c.set(-23, y1, zz, c.rng.choice(("note_block", "target", "redstone_lamp", "orange_glazed_terracotta")))
    c.chest(-22, y1, 4, "north", "commun")
    c.chest(-16, y2, 4, "north", "moyen")
    c.chest(-22, y2, -5, "east", "commun", block="barrel")

    # ---- forge
    m = maison(c, -23, 13, 11, 10, etages=1, porte="east", toit="cobblestone", neige=True, hauteur=5, bois="spruce")
    y1 = m["niveaux"][0]
    c.station(-20, y1, 15, "anvil[facing=east]", "enclume")
    c.station(-22, y1, 14, "furnace[facing=east,lit=false]", "four")
    c.station(-22, y1, 15, "blast_furnace[facing=east,lit=false]", "four")
    c.set(-22, y1, 17, "smithing_table")
    c.set(-22, y1, 18, "grindstone[face=floor,facing=east]")
    c.set(-22, y1, 20, "water_cauldron[level=3]")
    c.set(-18, y1, 21, "crafting_table")
    c.chest(-15, y1, 21, "north", "moyen")

    # ---- librairie et salle d'enchantement
    m = maison(c, 13, 13, 11, 12, etages=2, porte="west", toit="deepslate_tile", neige=True, bois="spruce")
    y1, y2 = m["niveaux"]
    for zz in range(15, 23):
        if zz % 3 != 0:
            c.box(22, y1, zz, 22, y1 + 2, zz, "bookshelf")
    for xx in range(16, 22):
        c.box(xx, y1, 23, xx, y1 + 2, 23, "bookshelf")
    c.set(18, y1, 18, "lectern[facing=west,has_book=false]")
    c.be(18, y1, 18, "minecraft:lectern")
    c.chest(15, y1, 22, "north", "commun")
    c.station(18, y2, 19, "enchanting_table", "enchantement")
    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if max(abs(dx), abs(dz)) == 2 and not (dx == -2 and abs(dz) <= 1):
                c.box(18 + dx, y2, 19 + dz, 18 + dx, y2 + 1, 19 + dz, "bookshelf")
    c.chest(14, y2, 22, "east", "moyen")

    # ---- maisons
    for (hx, hz, wd, ln, porte, toit) in ((-33, -29, 9, 10, "east", "spruce"), (25, -29, 9, 10, "west", "dark_oak"),
                                          (-38, -5, 8, 10, "east", "dark_oak"), (30, -5, 8, 10, "west", "spruce")):
        m = maison(c, hx, hz, wd, ln, etages=1, porte=porte, toit=toit, neige=True)
        y1 = m["niveaux"][0]
        c.chest(m["x1"] - 1 if porte == "east" else m["x0"] + 1, y1, m["z1"] - 1, "north", "commun")
        c.set(m["x0"] + 2, y1, m["z1"] - 1, "crafting_table")
        c.station(m["x0"] + 3, y1, m["z1"] - 1, "furnace[facing=north,lit=false]", "four")
        table(c, (m["x0"] + m["x1"]) // 2, y1, m["z0"] + 2)
        c.chest(m["x1"] - 1, m["grenier"], m["z0"] + 2, "west", "commun", block="barrel")

    # ---- bureau de poste : tour aux hiboux, repere du village
    tx, tz = 0, 31
    c.clear(tx - 6, 1, tz - 6, tx + 6, 40, tz + 6)
    c.foundation(tx - 5, tz - 5, tx + 5, tz + 5, 0, "cobblestone")
    c.cylinder(tx, tz, 0, 18, 4.3, PIERRE, hollow=3.3)
    c.disc(tx, 0, tz, 3.4, "spruce_planks")
    for fy in (6, 12, 18):
        c.disc(tx, fy, tz, 3.4, "spruce_planks")
        c.set(tx, fy - 1, tz, "soul_lantern[hanging=true]")
    for k in range(1, 19):
        c.set(tx - 3, k, tz, "ladder[facing=east]")
    for fy in (6, 12, 18):
        c.set(tx - 3, fy, tz, "ladder[facing=east]")
    c.clear(tx, 1, tz - 4, tx, 2, tz - 4)
    c.door(tx, 1, tz - 4, "north", "spruce")
    for i in range(8):                                                     # belvedere : arcades et perchoirs
        a = i * math.pi / 4
        px, pz = tx + round(math.cos(a) * 4), tz + round(math.sin(a) * 4)
        for k in (19, 20, 21):
            c.set(px, k, pz, "stone_brick_wall")
        c.set(tx + round(math.cos(a) * 5), 19, tz + round(math.sin(a) * 5), "spruce_fence")
    c.disc(tx, 22, tz, 5.0, "stone_bricks", hollow=3.4)
    top = c.cone_roof(tx, tz, 23, 5.4, [("deepslate_tiles", 3), ("cobbled_deepslate", 1)], steep=1.4, tip="stone_brick_wall")
    c.set(tx, 21, tz, "sea_lantern")
    c.set(tx, 22, tz, "stone_bricks")
    c.landmark(tx, top, tz, "tour du bureau de poste")
    c.chest(tx + 2, 1, tz + 2, "north", "commun")
    c.chest(tx + 2, 13, tz + 1, "west", "moyen")
    c.reserve(-44, -40, 44, 40)


# ---------------------------------------------------------------------- Cabane hurlante
def cabane_hurlante(w):
    x, y, z = site(w, "cabane_hurlante")
    c = Chantier(w, "cabane_hurlante", x, y, z)
    c.clear(-11, 1, -11, 11, 40, 11)
    c.foundation(-5, -5, 5, 5, 0, "cobblestone")
    offs = [(0, 0), (1, 0), (1, 1), (0, 1)]                                # chaque etage se decale : batisse de guingois
    yy = 1
    for e, (ox, oz) in enumerate(offs[:3]):
        x0, z0, x1, z1 = -4 + ox, -4 + oz, 4 + ox, 4 + oz
        c.box(x0, yy - 1, z0, x1, yy - 1, z1, VIEUX_BOIS)
        c.walls(x0, yy, z0, x1, yy + 4, z1, VIEUX_BOIS)
        for (cx, cz) in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
            c.box(cx, yy, cz, cx, yy + 4, cz, "dark_oak_log[axis=y]")
        for (wx, wz, f) in ((x0 + 2, z0, "north"), (x1 - 2, z0, "north"), (x0 + 2, z1, "south"), (x1 - 2, z1, "south"),
                            (x0, z0 + 3, "west"), (x1, z0 + 4, "east")):
            c.set(wx, yy + 2, wz, "air")                                   # fenetres condamnees
            c.set(wx, yy + 1, wz, f"spruce_trapdoor[facing={f},half=bottom,open=true]")
            c.set(wx, yy + 2, wz, "iron_bars" if c.rng.random() < 0.5 else "cobweb")
        for i in range(5):                                                 # planches manquantes, toiles
            c.set(c.rng.randint(x0 + 1, x1 - 1), yy + 4, c.rng.choice((z0, z1)), "air")
            c.set(c.rng.randint(x0 + 1, x1 - 1), yy + 3, c.rng.randint(z0 + 1, z1 - 1), "cobweb")
        c.set(x0 + 4, yy + 3, z0 + 4, "soul_lantern[hanging=false]" if e == 2 else "cobweb")
        yy += 5
    c.box(-3, yy - 1, -3, 5, yy - 1, 5, VIEUX_BOIS)
    for k in range(1, yy):                                                 # echelle unique, du sol au grenier
        c.set(-3, k, -2, "dark_oak_log[axis=y]")
        c.set(-2, k, -2, "ladder[facing=east]")
    ridge = c.gable_roof(-3, -3, 5, 5, yy, "dark_oak", axis="x", overhang=1, fill="spruce_planks")
    for i in range(9):                                                     # toit creve
        c.set(c.rng.randint(-3, 5), yy + c.rng.randint(0, 2), c.rng.randint(-4, 6), "air")
    for k in range(0, ridge + 4):
        c.set(5 + (1 if k > 8 else 0), k, -5 + (1 if k > 14 else 0), MOELLON)
    c.set(6, ridge + 4, -4, "soul_lantern[hanging=false]")
    c.landmark(1, ridge + 1, 1, "haute batisse de guingois")
    c.clear(0, 1, 4, 0, 2, 4)
    c.door(0, 1, 4, "south", "dark_oak", open_=True)
    c.chest(3, 1, -3, "west", "commun")
    c.chest(4, 6, 3, "west", "moyen")
    c.chest(-2, 11, -2, "south", "moyen")
    c.chest(3, yy, 3, "north", "rare")
    # cloture brisee et arbres morts
    for i in range(44):
        a = i * 2 * math.pi / 44
        px, pz = round(math.cos(a) * 10), round(math.sin(a) * 10)
        if c.rng.random() < 0.7 and not (abs(px) < 2 and pz > 0):
            c.set(px, c.ground(px, pz) + 1, pz, "spruce_fence")
    for (tx, tz) in ((-8, 6), (8, -7), (-7, -8)):
        g = c.ground(tx, tz)
        for k in range(1, c.rng.randint(5, 8)):
            c.set(tx, g + k, tz, "stripped_dark_oak_log[axis=y]")
        c.set(tx + 1, g + 4, tz, "stripped_dark_oak_log[axis=x]")
        c.set(tx - 1, g + 5, tz, "stripped_dark_oak_log[axis=x]")
    c.reserve(-11, -11, 11, 11)


# ---------------------------------------------------------------------- gare et Poudlard Express
def gare(w):
    x, y, z = site(w, "gare")
    c = Chantier(w, "gare", x, y, z)
    c.clear(-24, 1, -12, 26, 30, 12)
    # quai et abri
    c.foundation(-19, -1, 19, 4, 1, "stone_bricks")
    c.box(-19, 1, 0, 19, 1, 4, [("smooth_stone", 3), ("stone_bricks", 2), ("polished_andesite", 1)])
    for px in range(-18, 19, 6):
        for k in (2, 3, 4):
            c.set(px, k, 4, "spruce_fence")
        c.set(px, 4, 3, "soul_lantern[hanging=true]") if px % 12 == 0 else None
    c.gable_roof(-19, 0, 19, 4, 5, "spruce", axis="x", overhang=0, snow=True)
    # batiment de la gare et tour de l'horloge
    m = maison(c, -8, -10, 17, 9, etages=1, porte="south", toit="deepslate_tile", neige=True, hauteur=4,
               mur_bas=[("bricks", 5), ("granite", 1)], bois="spruce", cheminee=False)
    y1 = m["niveaux"][0]
    c.box(-8, 1, -1, 8, 1, -1, "stone_bricks")
    c.chest(6, y1, -9, "south", "commun")
    c.chest(-6, y1, -9, "south", "commun", block="barrel")
    table(c, 2, y1, -6)
    c.box(-2, 1, -8, 2, 17, -4, [("bricks", 5), ("granite", 1)], hollow=True)
    c.clear(-1, 2, -7, 1, 4, -5)
    c.clear(0, 2, -4, 0, 3, -4)
    for (cx, cz, ax) in ((0, -4, "x"), (0, -8, "x"), (2, -6, "z"), (-2, -6, "z")):       # cadrans de l'horloge
        for d in (-1, 0, 1):
            for k in (13, 14, 15):
                px, pz = (cx + d, cz) if ax == "x" else (cx, cz + d)
                c.set(px, k, pz, "black_concrete" if (d == 0 and k == 14) else "smooth_quartz")
    c.box(-3, 18, -9, 3, 18, -3, "stone_brick_slab[type=bottom]")
    top = c.cone_roof(0, -6, 19, 3.6, "deepslate_tiles", steep=1.6, tip="lightning_rod")
    c.set(0, 17, -6, "sea_lantern")
    c.landmark(0, top, -6, "tour de l'horloge de la gare")
    # voie
    BALLAST = [("cobblestone", 3), ("andesite", 3), ("stone", 2), ("tuff", 1)]
    c.foundation(-26, 6, 26, 8, 0, "cobblestone")
    c.box(-26, 0, 5, 26, 0, 9, BALLAST)
    c.box(-26, 1, 7, 26, 1, 7, "rail[shape=east_west]")
    c.box(26, 1, 6, 27, 2, 8, "cobblestone")                                # butoir
    c.set(26, 3, 7, "soul_lantern[hanging=false]")
    # locomotive (vers l'est)
    c.box(6, 1, 6, 15, 1, 8, "air")
    c.box(6, 1, 6, 15, 1, 8, "coal_block")
    for wx in (7, 10, 13):
        c.set(wx, 1, 6, "polished_blackstone")
        c.set(wx, 1, 8, "polished_blackstone")
    c.box(9, 2, 6, 15, 4, 8, "red_concrete")
    c.box(10, 2, 7, 15, 3, 7, "black_concrete")
    c.box(6, 2, 6, 8, 5, 8, "red_concrete")                                 # cabine
    c.clear(7, 3, 7, 7, 4, 7)
    c.set(6, 4, 7, "glass_pane")
    c.set(7, 4, 6, "glass_pane")
    c.set(7, 4, 8, "glass_pane")
    c.box(6, 6, 6, 8, 6, 8, "polished_blackstone_slab[type=bottom]")
    c.box(9, 5, 7, 15, 5, 7, "gold_block")
    c.set(16, 2, 7, "iron_bars")
    c.set(16, 1, 7, "iron_bars")
    c.set(15, 3, 7, "sea_lantern")
    c.set(14, 5, 7, "blackstone_wall")
    c.set(14, 6, 7, "blackstone_wall")
    c.smoke(14, 8, 7)
    c.set(14, 7, 7, "hay_block[axis=y]")
    # wagons
    for i, x0 in enumerate((-5, -16)):
        c.box(x0, 1, 6, x0 + 9, 1, 8, "coal_block")
        c.box(x0, 2, 6, x0 + 9, 4, 8, "red_concrete", hollow=False)
        c.clear(x0 + 1, 2, 7, x0 + 8, 3, 7)
        c.box(x0, 5, 6, x0 + 9, 5, 8, "polished_blackstone_slab[type=bottom]")
        c.box(x0, 2, 6, x0 + 9, 2, 6, "yellow_concrete")
        c.box(x0, 2, 8, x0 + 9, 2, 8, "yellow_concrete")
        for wx in range(x0 + 1, x0 + 9, 2):
            c.set(wx, 3, 6, "glass_pane")
            c.set(wx, 3, 8, "glass_pane")
        c.clear(x0 + 4, 2, 6, x0 + 4, 3, 6)                                 # porte cote quai
        c.set(x0 + 4, 1, 5, "stone_brick_slab[type=top]")
        c.chest(x0 + 8, 2, 7, "west", "commun" if i == 0 else "moyen")
        c.set(x0 + 1, 2, 7, "spruce_stairs[facing=east]")
        c.set(x0 + 5, 4, 7, "soul_lantern[hanging=true]")
    # viaduc vers l'ouest : arches sur le vide, tranchee dans la pente
    for vx in range(-27, -110, -1):
        g = c.ground(vx, 7)
        if vx < -100 and g > 3:
            break
        c.clear(vx, 1, 4, vx, 9, 10)
        c.box(vx, 0, 6, vx, 0, 8, "stone_bricks")
        c.set(vx, 1, 7, "rail[shape=east_west]")
        if g < -1:
            c.set(vx, 1, 5, "stone_brick_wall")
            c.set(vx, 1, 9, "stone_brick_wall")
            c.box(vx, 0, 5, vx, 0, 9, "stone_bricks")
            m8 = vx % 8
            if m8 in (0, 1):                                                # piles
                for zz in (5, 6, 7, 8, 9):
                    for k in range(-1, c.ground(vx, zz) - 1, -1):
                        if k < -60:
                            break
                        c.set(vx, k, zz, PIERRE)
            elif m8 in (2, 7):                                              # naissance des arches
                c.box(vx, -2, 5, vx, -1, 9, "stone_bricks")
            elif m8 in (3, 6):
                c.box(vx, -1, 5, vx, -1, 9, "stone_bricks")
        else:
            c.clear(vx, 1, 5, vx, 5, 9)
            c.set(vx, 1, 7, "rail[shape=east_west]")
            if g > 4:                                                       # entree de tunnel
                c.box(vx, 1, 5, vx, 6, 5, PIERRE, only_air=True)
                c.box(vx, 1, 9, vx, 6, 9, PIERRE, only_air=True)
                c.box(vx, 6, 5, vx, 6, 9, PIERRE)
    c.reserve(-110, -12, 28, 12)


def build(w, log=print):
    for f in (pre_au_lard, cabane_hurlante, gare):
        f(w)
        log(f"structure : {f.__name__}")
