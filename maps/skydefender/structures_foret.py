"""
Structures de la Foret Interdite (nord-est) : repaire d'Aragog (donjon souterrain a generateurs
d'araignees), clairiere des centaures, voiture volante des Weasley.
"""
from __future__ import annotations

import math

from batir import Chantier
from maisons import MOELLON
from plan import SITES

ROC = [("stone", 4), ("cobblestone", 2), ("mossy_cobblestone", 2), ("andesite", 1)]
ARAIGNEE = [("black_wool", 3), ("blackstone", 2), ("gray_wool", 1)]


def site(w, name):
    x, z = SITES[name]["pos"]
    return x, w.h(x, z), z


# ---------------------------------------------------------------------- repaire d'Aragog
def repaire_d_aragog(w):
    x, y, z = site(w, "repaire_d_aragog")
    c = Chantier(w, "repaire_d_aragog", x, y, z)
    rng = c.rng
    c.clear(-13, 1, -13, 13, 34, 13)
    # ---- combe et gueule de la grotte
    for dx in range(-9, 10):
        for dz in range(-9, 10):
            d = math.hypot(dx, dz)
            if d <= 8.5:
                depth = int(round(4 * (1 - (d / 8.5) ** 2)))
                c.clear(dx, 1 - depth, dz, dx, 0, dz)
                c.set(dx, -depth, dz, [("podzol", 3), ("coarse_dirt", 2), ("rooted_dirt", 1), ("mossy_cobblestone", 1)])
    for i in range(9):                                                     # racines autour de la combe
        a = i * 2 * math.pi / 9
        c.line((math.cos(a) * 9, 2, math.sin(a) * 9), (math.cos(a + 0.5) * 6, -2, math.sin(a + 0.5) * 6),
               "dark_oak_wood", r=0.7)
    # ---- arbre mort enveloppe de toiles : le repere
    tx, tz = 8, 6
    for k in range(-1, 24):
        r = 1.6 if k < 8 else (1.1 if k < 16 else 0.6)
        c.disc(tx, k, tz, r, "stripped_dark_oak_wood")
    for i in range(7):
        a = i * 2 * math.pi / 7
        by = 10 + i * 2
        end = (tx + math.cos(a) * 6, by + 3, tz + math.sin(a) * 6)
        c.line((tx, by, tz), end, "stripped_dark_oak_wood")
        for s in range(8):
            c.set(round(end[0]) + rng.randint(-2, 2), round(end[1]) - rng.randint(0, 5),
                  round(end[2]) + rng.randint(-2, 2), "cobweb", only_air=True)
        c.set(round(end[0]), round(end[1]) - 1, round(end[2]), "white_wool")
        c.set(round(end[0]), round(end[1]) - 2, round(end[2]), "white_wool")
    for i in range(60):
        c.set(tx + rng.randint(-3, 3), rng.randint(3, 22), tz + rng.randint(-3, 3), "cobweb", only_air=True)
    c.landmark(tx, 23, tz, "grand arbre mort couvert de toiles")
    # ---- galerie en pente vers le nord, puis caverne
    path = [(0, -4 - i * 0.8, -3 - i) for i in range(34)]
    for (px, py, pz) in path:
        c.sphere(round(px), round(py), round(pz), 5.0, 5.0, 5.0, ROC)
    cx, cy, cz = 0, -32, -52                                               # centre de la caverne
    c.sphere(cx, cy, cz, 20, 12, 20, ROC)
    for (px, py, pz) in path:
        c.sphere(round(px), round(py) + 1, round(pz), 2.6, 2.6, 2.6, "air")
    c.sphere(cx, cy, cz, 16, 8, 16, "air")
    c.sphere(0, -3, -1, 3, 2.5, 3, "air")
    floor = cy - 4
    for dx in range(-17, 18):                                              # sol de la caverne
        for dz in range(-17, 18):
            if (dx / 16) ** 2 + (dz / 16) ** 2 <= 1.0:
                c.box(cx + dx, floor - 4, cz + dz, cx + dx, floor, cz + dz,
                      [("podzol", 3), ("coarse_dirt", 3), ("stone", 2), ("mossy_cobblestone", 2)])
    c.set(0, 2, 3, "soul_lantern[hanging=false]")
    # niche a mi-galerie
    c.sphere(4, -17, -19, 2.5, 2.2, 2.5, "air")
    c.box(2, -20, -21, 6, -20, -17, ROC)
    c.chest(5, -19, -19, "west", "moyen")
    c.chest(4, -19, -21, "south", "moyen")
    # ---- toiles, cocons, ossements
    for i in range(900):
        px, py, pz = cx + rng.randint(-16, 16), floor + rng.randint(1, 11), cz + rng.randint(-16, 16)
        d = ((px - cx) / 16) ** 2 + ((py - cy) / 8) ** 2 + ((pz - cz) / 16) ** 2
        if 0.45 < d < 1.0 and rng.random() < 0.6:
            c.set(px, py, pz, "cobweb", only_air=True)
    for i in range(26):                                                    # cocons pendus a la voute
        px, pz = cx + rng.randint(-13, 13), cz + rng.randint(-13, 13)
        top = None
        for yy in range(cy + 9, floor, -1):
            if c.is_air(px, yy, pz):
                top = yy
                break
        if top is None:
            continue
        ln = rng.randint(2, 5)
        for k in range(ln):
            c.set(px, top - k, pz, "cobweb" if k < ln - 2 else "white_wool", only_air=True)
    for i in range(16):
        px, pz = cx + rng.randint(-13, 13), cz + rng.randint(-13, 13)
        c.set(px, floor + 1, pz, f"bone_block[axis={rng.choice('xyz')}]", only_air=True)
    # ---- Aragog, au fond de la caverne
    ax, az = cx, cz - 7
    c.sphere(ax, floor + 4, az - 3, 3.6, 2.8, 4.6, ARAIGNEE)                 # abdomen
    c.sphere(ax, floor + 3, az + 3, 2.4, 2.0, 2.4, ARAIGNEE)                 # cephalothorax
    for s in (-1, 1):
        for i, a in enumerate((0.35, 0.9, 1.5, 2.1)):
            kx, kz = ax + s * math.sin(a) * 5, az + 3 - math.cos(a) * 5 + 3
            fx, fz = ax + s * math.sin(a) * 9, az + 3 - math.cos(a) * 9 + 4
            c.line((ax + s * 2, floor + 3, az + 3), (kx, floor + 7, kz), "blackstone")
            c.line((kx, floor + 7, kz), (fx, floor + 1, fz), "blackstone")
        c.set(ax + s, floor + 4, az + 5, "redstone_block")
        c.set(ax + s * 2, floor + 3, az + 5, "redstone_block")
    # ---- generateurs et tresor
    c.spawner(cx - 9, floor + 1, cz + 6, "spider")
    c.spawner(cx + 9, floor + 1, cz + 6, "spider")
    c.spawner(cx, floor + 1, cz + 11, "spider")
    c.spawner(cx - 11, floor + 1, cz - 7, "cave_spider", count=2)
    c.chest(ax - 6, floor + 1, az - 5, "east", "rare")
    c.chest(ax + 6, floor + 1, az - 5, "west", "rare")
    c.chest(ax, floor + 1, az - 9, "south", "rare")
    for (px, pz) in ((ax - 6, az - 5), (ax + 6, az - 5), (ax, az - 9)):
        for (ddx, ddz) in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, 1)):
            c.set(px + ddx, floor + 1, pz + ddz, "cobweb", only_air=True)
    c.reserve(-13, -13, 13, 13)


# ---------------------------------------------------------------------- clairiere des centaures
def clairiere_des_centaures(w):
    x, y, z = site(w, "clairiere_des_centaures")
    c = Chantier(w, "clairiere_des_centaures", x, y, z)
    rng = c.rng
    c.clear(-19, 1, -19, 19, 30, 19)
    for dx in range(-17, 18):
        for dz in range(-17, 18):
            if math.hypot(dx, dz) <= 16.5:
                c.set(dx, c.ground(dx, dz), dz, [("grass_block", 6), ("coarse_dirt", 2), ("podzol", 1)])
    # grand feu : le repere
    c.disc(0, 0, 0, 2.6, "coarse_dirt")
    for i in range(10):
        a = i * 2 * math.pi / 10
        c.set(round(math.cos(a) * 3), 1, round(math.sin(a) * 3), [("cobblestone", 2), ("mossy_cobblestone", 1), ("andesite", 1)])
    c.set(0, 1, 0, "hay_block[axis=y]")
    c.smoke(0, 2, 0)
    for (dx, dz) in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        c.set(dx, 1, dz, "spruce_log[axis=y]")
    c.landmark(0, 2, 0, "fumee du grand feu")
    # totems
    for (tx, tz) in ((-6, -6), (6, -6)):
        for k in range(1, 9):
            c.set(tx, k, tz, ["stripped_spruce_log[axis=y]", "stripped_dark_oak_log[axis=y]"] if k % 3 else "chiseled_tuff")
        c.set(tx, 9, tz, "carved_pumpkin[facing=south]")
        c.set(tx - 1, 7, tz, "stripped_spruce_log[axis=x]")
        c.set(tx + 1, 7, tz, "stripped_spruce_log[axis=x]")
    # cercle d'observation des etoiles
    for i in range(12):
        a = i * 2 * math.pi / 12
        px, pz = round(-9 + math.cos(a) * 4.5), round(8 + math.sin(a) * 4.5)
        c.set(px, c.ground(px, pz) + 1, pz, "polished_andesite" if i % 3 else "chiseled_stone_bricks")
    c.set(-9, c.ground(-9, 8) + 1, 8, "lodestone")
    # pas de tir a l'arc
    for i, tz in enumerate((-4, 0, 4)):
        g = c.ground(13, tz)
        c.set(13, g + 1, tz, "hay_block[axis=x]")
        c.set(13, g + 2, tz, "target")
        c.set(14, g + 1, tz, "hay_block[axis=x]")
        c.set(14, g + 2, tz, "hay_block[axis=x]")
    for tz in (-2, 2):
        g = c.ground(6, tz)
        c.set(6, g + 1, tz, "spruce_fence")
        c.set(6, g + 2, tz, "spruce_fence")
    # abris de peaux
    for (hx, hz, tier) in ((-11, -10, "moyen"), (9, 10, "moyen"), (-2, 13, "commun")):
        g = c.ground(hx, hz)
        c.box(hx - 2, g, hz - 2, hx + 2, g, hz + 2, "coarse_dirt")
        for k in (1, 2, 3):
            w_ = 3 - k
            for dx in range(-w_, w_ + 1):
                for dz in (-2, -1, 0, 1, 2):
                    if abs(dx) == w_:
                        c.set(hx + dx, g + k, hz + dz, ["brown_wool", "brown_terracotta"])
            c.set(hx, g + k, hz - 2, "brown_wool") if k < 3 else None
        c.box(hx, g + 3, hz - 2, hx, g + 3, hz + 2, "stripped_spruce_log[axis=z]")
        c.chest(hx, g + 1, hz - 1, "south", tier)
        c.set(hx, g + 1, hz + 1, "hay_block[axis=z]")
    c.reserve(-19, -19, 19, 19)


# ---------------------------------------------------------------------- voiture des Weasley
def voiture_des_weasley(w):
    x, y, z = site(w, "voiture_des_weasley")
    c = Chantier(w, "voiture_des_weasley", x, y, z)
    c.clear(-9, 1, -9, 9, 30, 9)
    # le gros chene qu'elle a percute
    for k in range(-1, 15):
        c.disc(5, k, 0, 1.5 if k < 9 else 1.0, "dark_oak_log[axis=y]")
    for (bx, by, bz) in ((9, 12, 3), (2, 13, -4), (8, 14, -3), (4, 16, 4)):
        c.line((5, by - 3, 0), (bx, by, bz), "dark_oak_log[axis=y]")
        c.sphere(bx, by + 1, bz, 4.2, 2.8, 4.2, "dark_oak_leaves", only_air=True)
    c.sphere(5, 17, 0, 5, 3, 5, "dark_oak_leaves", only_air=True)
    c.line((5, 8, 0), (0, 4, 2), "dark_oak_log[axis=x]")                    # branche cassee sur le toit
    # la Ford Anglia bleu ciel, le nez contre le tronc (vers l'est)
    B = "light_blue_concrete"
    for wx in (-3, 1):
        for wz in (-1, 1):
            c.set(wx, 1, wz, "polished_blackstone")
    c.box(-4, 2, -1, 2, 2, 1, B)
    c.box(-3, 1, 0, 1, 1, 0, "light_gray_concrete")
    c.box(-3, 3, -1, 0, 3, 1, B)
    for wz in (-1, 1):
        c.box(-2, 3, wz, -1, 3, wz, "light_blue_stained_glass")
    c.set(0, 3, 0, "light_blue_stained_glass")
    c.set(-3, 3, 0, "light_blue_stained_glass")
    c.clear(-2, 3, 0, -1, 3, 0)
    c.box(-3, 4, -1, 0, 4, 1, "light_blue_concrete")
    c.set(-2, 3, 0, "spruce_stairs[facing=east]")
    c.set(3, 2, -1, "pearlescent_froglight[axis=x]")                         # phares allumes
    c.set(3, 2, 1, "pearlescent_froglight[axis=x]")
    c.set(3, 2, 0, "iron_bars")
    c.set(-5, 2, 0, "smooth_stone_slab[type=bottom]")
    c.set(1, 2, 0, "hay_block[axis=y]")                                     # le moteur fume
    c.smoke(1, 3, 0)
    c.landmark(1, 3, 0, "fumee du moteur, phares allumes")
    c.clear(-4, 2, 0, -4, 2, 0)                                             # coffre ouvert
    c.chest(-4, 2, 0, "west", "commun")
    c.chest(-6, 1, 2, "north", "commun", block="barrel")
    c.reserve(-9, -9, 9, 9)


def build(w, log=print):
    for f in (repaire_d_aragog, clairiere_des_centaures, voiture_des_weasley):
        f(w)
        log(f"structure : {f.__name__}")
