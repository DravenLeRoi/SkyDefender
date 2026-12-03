"""
Structures du Lac Noir et du marais (sud-est) : cabanes sur pilotis, epave du navire de Durmstrang,
village des etres de l'eau, tombeau blanc, grotte inondee.

Sous l'eau, on ne pose JAMAIS d'air : une ouverture est simplement un bloc qu'on ne pose pas
(l'eau du lac reste en place), et les coffres sont `waterlogged`.
"""
from __future__ import annotations

import math

from batir import Chantier
from plan import SITES
from sd_common import WATER_Y

ROC = [("stone", 3), ("deepslate", 3), ("blackstone", 2), ("cobbled_deepslate", 2), ("mossy_cobblestone", 1)]
COQUE = [("dark_oak_planks", 5), ("spruce_planks", 3), ("stripped_dark_oak_log", 1)]
NAGE = [("prismarine", 4), ("mossy_cobblestone", 2), ("dark_prismarine", 2), ("prismarine_bricks", 2), ("stone", 1)]


def site(w, name):
    x, z = SITES[name]["pos"]
    return x, w.h(x, z), z


def _wet(c, x, y, z):
    return c.get(x, y, z).split(":")[-1] == "water"


# ---------------------------------------------------------------------- cabanes sur pilotis
def cabanes_sur_pilotis(w):
    x, y, z = site(w, "cabanes_sur_pilotis")
    c = Chantier(w, "cabanes_sur_pilotis", x, WATER_Y, z)                    # y = 0 : surface de l'eau
    rng = c.rng
    D = 2                                                                   # niveau des plates-formes

    def pilotis(px, pz):
        for k in range(D - 1, c.ground(px, pz), -1):
            wl = _wet(c, px, k, pz)
            c.set(px, k, pz, "spruce_log[axis=y]")

    def plateforme(x0, z0, x1, z1):
        c.clear(x0, D + 1, z0, x1, D + 9, z1)
        c.box(x0, D, z0, x1, D, z1, [("spruce_planks", 4), ("dark_oak_planks", 1)])
        for px in (x0, x1):
            for pz in (z0, z1):
                pilotis(px, pz)

    def cabane(x0, z0, tier, porte):
        x1, z1 = x0 + 5, z0 + 5
        c.walls(x0, D + 1, z0, x1, D + 3, z1, [("spruce_planks", 4), ("stripped_spruce_log", 2), ("mangrove_planks", 1)])
        for (cx, cz) in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):
            c.box(cx, D + 1, cz, cx, D + 3, cz, "spruce_log[axis=y]")
        c.gable_roof(x0, z0, x1, z1, D + 4, "spruce", axis="x", overhang=1, fill="spruce_planks")
        px, pz = {"south": (x0 + 2, z1), "north": (x0 + 2, z0), "east": (x1, z0 + 2), "west": (x0, z0 + 2)}[porte]
        c.clear(px, D + 1, pz, px, D + 2, pz)
        c.door(px, D + 1, pz, porte, "spruce")
        c.set(x0 + 3 if porte in ("south", "north") else x0, D + 2, z0 if porte != "north" else z1, "glass_pane")
        c.chest(x0 + 1, D + 1, z0 + 1, "south", tier)
        c.set(x0 + 4, D + 1, z0 + 1, "crafting_table")
        c.set(x0 + 2, D + 3, z0 + 2, "lantern[hanging=true]")
        c.set(x0 + 4, D + 3, z0 + 4, "cobweb")

    decks = [(-4, -4, 5, 5), (10, 2, 19, 11), (0, 14, 9, 23)]
    for d in decks:
        plateforme(*d)
    cabane(-3, -3, "commun", "south")
    cabane(12, 4, "moyen", "west")
    cabane(2, 16, "commun", "north")
    # passerelles
    for (p0, p1) in (((5, 3), (10, 5)), ((4, 5), (4, 14)), ((9, 16), (12, 11))):
        c.line((p0[0], D, p0[1]), (p1[0], D, p1[1]), "spruce_planks", r=0.0)
        c.line((p0[0], D, p0[1] + 1), (p1[0], D, p1[1] + 1), "spruce_planks", r=0.0)
    # ponton vers la berge (nord-ouest) et echelles
    px, pz = -5, -5
    for i in range(40):
        if c.ground(px, pz) >= D - 1:
            break
        c.set(px, D, pz, "spruce_slab[type=top]")
        c.set(px + 1, D, pz, "spruce_slab[type=top]")
        if i % 4 == 0:
            pilotis(px, pz)
        px, pz = px - 1, pz - (1 if i % 2 else 0)
    for (lx, lz, f) in ((5, 6, "south"), (20, 6, "east")):
        for k in range(D, c.ground(lx, lz), -1):
            c.set(lx, k, lz, "spruce_log[axis=y]")
    # mat de guet : le repere
    for k in range(D + 1, D + 13):
        c.set(18, k, 10, "spruce_log[axis=y]")
    c.box(17, D + 10, 9, 19, D + 10, 11, "spruce_slab[type=top]")
    c.set(18, D + 13, 10, "lantern[hanging=false]")
    c.landmark(18, D + 13, 10, "mat de guet")
    # filets, barque
    for (nx, nz) in ((9, 22), (0, 24), (20, 3)):
        c.set(nx, D + 1, nz, "spruce_fence")
        c.set(nx, D + 2, nz, "spruce_fence")
        c.set(nx, D + 2, nz + 1, "cobweb", only_air=True)
    c.reserve(-8, -8, 22, 26)


# ---------------------------------------------------------------------- epave de Durmstrang
def epave_de_durmstrang(w):
    x, y, z = site(w, "epave_de_durmstrang")
    c = Chantier(w, "epave_de_durmstrang", x, y, z)                          # y = 0 : fond du lac
    rng = c.rng
    S = WATER_Y - y                                                         # y relatif de la surface
    L, H = 19, 8

    def half(t, k):
        """demi-largeur de la coque a la position t (-1 poupe .. 1 proue) et a la hauteur k."""
        taper = 1 - abs(t) ** 2.6 if t > 0 else 1 - abs(t) ** 4
        return 4.6 * taper * (0.5 + 0.5 * min(1.0, k / 5.0))

    def pitch(px):
        return round(-px * 0.14)                                            # le navire pique du nez

    for px in range(-L, L + 1):
        t = px / L
        base = 1 + pitch(px) - min(0, 0)
        for k in range(0, H + 1):
            hw = half(t, k)
            if hw < 0.4:
                continue
            for pz in range(-int(hw + 0.5), int(hw + 0.5) + 1):
                edge = abs(pz) >= int(hw + 0.5) or k == 0
                deck = k in (4, H)
                if (edge or deck) and rng.random() > 0.07:
                    c.set(px, base + k, pz, COQUE)
        # gaillards d'avant et d'arriere
        if px < -L + 9 or px > L - 6:
            hw = half(t, H)
            for k in range(H + 1, H + 4):
                for pz in range(-int(hw + 0.5), int(hw + 0.5) + 1):
                    if (abs(pz) >= int(hw + 0.5) or k == H + 3) and rng.random() > 0.1:
                        c.set(px, base + k, pz, COQUE)
    # mats : ils depassent de l'eau
    tops = []
    for mx in (-10, 0, 10):
        base = 1 + pitch(mx) + H
        top = S + 7 + (3 if mx == 0 else 0)
        for k in range(base, top + 1):
            c.set(mx, k, 0, "dark_oak_log[axis=y]")
        for yard in (top - 2, top - 7):
            if yard > base + 3:
                c.box(mx, yard, -4, mx, yard, 4, "dark_oak_fence" if yard > S else "dark_oak_log[axis=z]")
                if yard > S + 1:
                    for pz in range(-4, 5):                                 # voiles en lambeaux
                        for k in range(1, 4):
                            if rng.random() < 0.55 and yard - k > S:
                                c.set(mx, yard - k, pz, ["white_wool", "light_gray_wool", "gray_wool"], only_air=True)
        tops.append((mx, top))
    mx, top = tops[1]
    c.box(mx - 1, top - 1, -1, mx + 1, top - 1, 1, "dark_oak_slab[type=bottom]")
    c.set(mx, top + 1, 0, "lantern[hanging=false]")
    c.landmark(mx, top + 1, 0, "mats du navire englouti")
    c.line((L, 1 + pitch(L) + H, 0), (L + 6, 1 + pitch(L) + H + 3, 0), "dark_oak_log[axis=x]")   # beaupre
    # coffres dans la cale et la cabine du capitaine (sous l'eau)
    for (px, k, pz, tier) in ((-12, 1, 0, "rare"), (6, 1, 1, "rare"), (-15, H + 1, 0, "moyen"), (-3, 5, -2, "moyen"),
                              (14, H + 1, 0, "commun")):
        yy = 1 + pitch(px) + k
        c.set(px, yy - 1, pz, "dark_oak_planks")
        c.chest(px, yy, pz, "east", tier, waterlogged=_wet(c, px, yy, pz) or yy <= S)
    for i in range(10):
        px, pz = rng.randint(-14, 14), rng.randint(-2, 2)
        yy = 1 + pitch(px) + 1
        if _wet(c, px, yy, pz):
            c.set(px, yy - 1, pz, "dark_oak_planks")
    c.reserve(-L - 2, -6, L + 8, 6)


# ---------------------------------------------------------------------- village des etres de l'eau
def village_des_etres_de_l_eau(w):
    x, y, z = site(w, "village_des_etres_de_l_eau")
    c = Chantier(w, "village_des_etres_de_l_eau", x, y, z)                   # y = 0 : fond du lac
    rng = c.rng
    S = WATER_Y - y

    def dome(cx, cz, r, tier=None):
        g = c.ground(cx, cz)
        door = rng.uniform(0, 2 * math.pi)
        for dx in range(-r - 1, r + 2):
            for dz in range(-r - 1, r + 2):
                for dy in range(0, r + 2):
                    d = math.sqrt(dx * dx + dy * dy * 1.3 + dz * dz)
                    if r - 1.0 <= d <= r + 0.2:
                        a = math.atan2(dz, dx)
                        gap = abs((a - door + math.pi) % (2 * math.pi) - math.pi) < 0.45 and dy < 3
                        hole = dy >= 2 and rng.random() < 0.08
                        if not gap and not hole:
                            c.set(cx + dx, g + 1 + dy, cz + dz, NAGE)
                    elif d < r - 1.0 and dy == 0:
                        c.set(cx + dx, g, cz + dz, [("prismarine_bricks", 2), ("dark_prismarine", 1)])
        c.set(cx, g + r, cz, "sea_lantern")
        if tier:
            c.set(cx, g, cz, "dark_prismarine")
            c.chest(cx, g + 1, cz, "south", tier, waterlogged=True)

    # place centrale : colonnes, statue, fleche qui perce la surface (repere)
    for i in range(10):
        a = i * 2 * math.pi / 10
        px, pz = round(math.cos(a) * 8), round(math.sin(a) * 8)
        g = c.ground(px, pz)
        for k in range(1, 6):
            c.set(px, g + k, pz, "prismarine_bricks" if k < 5 else "sea_lantern")
    g0 = c.ground(0, 0)
    c.disc(0, g0, 0, 5.5, [("prismarine_bricks", 3), ("dark_prismarine", 2)])
    for k in range(1, S - g0 + 4):
        r = 2.4 * (1 - k / (S - g0 + 4)) + 0.5
        c.disc(0, g0 + k, 0, r, ROC if k % 5 else "prismarine_bricks")
    c.set(0, S + 4 - 0, 0, "sea_lantern")
    c.set(0, S + 5, 0, "prismarine_wall")
    c.landmark(0, S + 5, 0, "fleche de pierre qui sort de l'eau")
    for (sx, sz) in ((4, 4), (-4, 4), (4, -4), (-4, -4)):                    # gardiens au trident
        for k in (1, 2, 3):
            c.set(sx, g0 + k, sz, "dark_prismarine")
        c.set(sx, g0 + 4, sz, "prismarine_bricks")
        for k in (2, 3, 4, 5):
            c.set(sx + (1 if sx > 0 else -1), g0 + k, sz, "prismarine_wall[waterlogged=true]")
    domes = [(14, 3, 4, "rare"), (-13, 6, 4, "rare"), (5, -15, 4, "rare"), (-8, -13, 3, "moyen"), (12, 14, 3, "moyen"),
             (-15, -5, 3, None), (-3, 17, 3, None)]
    for d in domes:
        dome(*d)
    # jardins d'algues et cornichons de mer lumineux
    for i in range(70):
        px, pz = rng.randint(-20, 20), rng.randint(-20, 20)
        g = c.ground(px, pz)
        if not _wet(c, px, g + 1, pz):
            continue
        if rng.random() < 0.3:
            c.set(px, g + 1, pz, "sea_pickle[pickles=%d,waterlogged=true]" % rng.randint(1, 4))
        else:
            ln = rng.randint(3, 9)
            ok = all(_wet(c, px, g + 1 + k, pz) for k in range(ln + 1))
            if ok:
                for k in range(ln):
                    c.set(px, g + 1 + k, pz, "kelp_plant")
                c.set(px, g + 1 + ln, pz, "kelp[age=25]")
    c.reserve(-20, -20, 20, 20)


# ---------------------------------------------------------------------- tombeau blanc
def tombeau_blanc(w):
    x, y, z = site(w, "tombeau_blanc")
    c = Chantier(w, "tombeau_blanc", x, y, z)
    c.clear(-7, 1, -6, 7, 26, 6)
    c.foundation(-6, -5, 6, 5, 0, "calcite")
    c.box(-6, 0, -5, 6, 0, 5, [("calcite", 2), ("smooth_quartz", 3), ("diorite", 1)])
    c.box(-5, 1, -4, 5, 1, 4, "smooth_quartz")
    for xx in range(-5, 6):
        c.stairs(xx, 1, -4, "smooth_quartz", "south")
        c.stairs(xx, 1, 4, "smooth_quartz", "north")
    for zz in range(-3, 4):
        c.stairs(-5, 1, zz, "smooth_quartz", "east")
        c.stairs(5, 1, zz, "smooth_quartz", "west")
    for (px, pz) in ((-4, -3), (0, -3), (4, -3), (-4, 3), (0, 3), (4, 3)):   # colonnade
        for k in range(2, 7):
            c.set(px, k, pz, "quartz_pillar[axis=y]")
        c.set(px, 7, pz, "chiseled_quartz_block")
    c.box(-5, 8, -4, 5, 8, 4, "smooth_quartz_slab[type=bottom]")
    c.box(-4, 8, -3, 4, 8, 3, "smooth_quartz")
    c.box(-3, 9, -2, 3, 9, 2, "smooth_quartz_slab[type=bottom]")
    # sarcophage
    c.box(-2, 2, -1, 2, 2, 1, "quartz_bricks")
    c.box(-2, 3, -1, 2, 3, 1, "smooth_quartz_slab[type=bottom]")
    c.clear(0, 2, 0, 0, 3, 0)
    c.chest(0, 2, 0, "south", "rare")
    for (px, pz) in ((-5, -4), (5, -4), (-5, 4), (5, 4)):
        c.set(px, 2, pz, "end_rod[facing=up]")
    c.set(0, 10, 0, "end_rod[facing=up]")
    c.set(0, 7, 0, "end_rod[facing=down]")
    c.landmark(0, 10, 0, "temple blanc sur l'ilot central")
    c.reserve(-7, -6, 7, 6)


# ---------------------------------------------------------------------- grotte inondee
def grotte_inondee(w):
    x, y, z = site(w, "grotte_inondee")
    c = Chantier(w, "grotte_inondee", x, max(y, WATER_Y + 1), z)             # y = 0 : terre ferme, au-dessus de l'eau
    rng = c.rng
    c.clear(-18, 1, -18, 18, 34, 18)
    # socle rocheux (remplace l'eau du marais) et piton
    for dx in range(-17, 18):
        for dz in range(-17, 18):
            if math.hypot(dx, dz) <= 16.5:
                for k in range(0, -9, -1):
                    cur = c.get(dx, k, dz).split(":")[-1].split("[")[0]
                    if cur in ("stone", "deepslate", "andesite", "granite", "diorite", "tuff"):
                        break
                    c.set(dx, k, dz, ROC)
    c.sphere(2, 0, 0, 12, 12, 11, ROC, top_only=True)
    c.sphere(-3, 0, 4, 7, 8, 7, ROC, top_only=True)
    c.set(2, 12, 0, "verdant_froglight[axis=y]")
    c.set(2, 13, 0, "blackstone_wall")
    c.landmark(2, 13, 0, "piton rocheux a la lueur verte")
    # coque de la caverne et de la galerie, puis creusement
    cy = -17
    c.sphere(0, cy, 0, 17, 11, 17, ROC)
    path = [(-13 + i * 0.75, 1 - i * 0.95, 0) for i in range(15)]
    for (px, py, pz) in path:
        c.sphere(round(px), round(py), round(pz), 4.2, 4.2, 4.2, ROC)
    c.sphere(2, 0, 0, 12, 12, 11, ROC, top_only=True)
    for (px, py, pz) in path:
        c.sphere(round(px), round(py) + 1, round(pz), 2.3, 2.4, 2.3, "air")
    c.sphere(-15, 2, 0, 2.5, 2.5, 2.5, "air")                               # gueule, cote centre de la carte
    c.sphere(0, cy, 0, 13, 7, 13, "air")
    # lac souterrain : tout ce qui est creuse sous le niveau L devient de l'eau
    L = cy - 3
    for dx in range(-14, 15):
        for dz in range(-14, 15):
            for k in range(cy - 8, L + 1):
                inside = (dx / 13.0) ** 2 + ((k - cy) / 7.0) ** 2 + (dz / 13.0) ** 2 <= 1.0
                if inside and c.is_air(dx, k, dz):                           # seulement la caverne creusee ici
                    c.set(dx, k, dz, "water")
    # ilot central, bassin et coffres
    for k in range(cy - 8, L + 2):
        c.disc(0, k, 0, 3.4 if k < L + 1 else 2.6, [("deepslate", 3), ("blackstone", 2), ("cobbled_deepslate", 1)])
    c.set(0, L + 2, 0, "chiseled_deepslate")
    c.set(0, L + 3, 0, "water_cauldron[level=3]")
    c.set(0, L + 1, 0, "verdant_froglight[axis=y]")
    c.chest(2, L + 2, 0, "west", "rare")
    c.chest(-2, L + 2, 0, "east", "rare")
    c.chest(0, L + 2, 2, "north", "moyen")
    # debarcadere au bas de la galerie et gue de pierres vers l'ilot
    ex = round(path[-1][0])
    for dx in range(ex - 1, -3, 1):
        if c.get(dx, L, 0).split(":")[-1] == "water" and (dx % 2 == 0 or dx > -5):
            c.set(dx, L, 0, "cobbled_deepslate")
    for i in range(22):                                                     # concretions
        px, pz = rng.randint(-11, 11), rng.randint(-11, 11)
        for yy in range(cy + 7, cy, -1):
            if c.is_air(px, yy, pz) and not c.is_air(px, yy + 1, pz):
                for k in range(rng.randint(1, 3)):
                    c.set(px, yy - k, pz, "deepslate" if k == 0 else "cobbled_deepslate_wall", only_air=True)
                break
    c.set(-12, 1, 1, "soul_lantern[hanging=false]")
    c.reserve(-18, -18, 18, 18)


def build(w, log=print):
    for f in (cabanes_sur_pilotis, epave_de_durmstrang, village_des_etres_de_l_eau, tombeau_blanc, grotte_inondee):
        f(w)
        log(f"structure : {f.__name__}")
