"""
Decors de la map SkyDefender : petits elements propres a chaque biome, sans coffre ni loot
(les structures a loot sont dans structures_*.py). Poses AVANT les arbres, qui evitent leur emprise.

  foret   : troncs couches, souches, champignons geants, pierres levees moussues, mares, carcasses,
            troncs creux, cercles de champignons ; apres les arbres : toiles d'araignee et cocons
  montagne: aiguilles rocheuses, mares gelees, cairns, bivouacs, pins couches, pics de glace, ruines de refuge
  marais  : roseaux, barques echouees, pontons, troncs morts dans l'eau, feux follets, sechoirs, racines,
            rochers et colonnes englouties dans le lac
  lande   : murets de pierre seche, cercles de menhirs, tors, bergeries en ruine, epouvantails, meules,
            enclos, puits, tombes isolees, ajoncs, petits lochs
  parc    : reverberes, bancs, haies, massifs de fleurs, obelisques, topiaires, bassins, potirons
"""
from __future__ import annotations

import math
import random

import numpy as np

import sd_common  # noqa: F401  (ajoute maps/ au chemin des modules)
import blockcolors
from sd_common import (B_FORET, B_LAC, B_LANDE, B_MARAIS, B_MONT, B_PARC, HALF, HEIGHT, SIZE, WATER_Y,
                       fbm2, noise2, noise3, rnd)
from vegetation import Pen

DIRS = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}


class Ctx:
    def __init__(self, w):
        self.w, self.G, self.pen = w, w.G, Pen(w)
        self.h = w.height
        self.count = {}

    def p(self, name):
        return self.w.pid(name)

    def gy(self, x, z):
        return int(self.h[int(z) + HALF, int(x) + HALF])

    def put(self, x, y, z, name, replace=True):
        self.pen.put(x, y, z, self.p(name), replace)

    def get(self, x, y, z):
        return self.w.sch.names[self.pen.get(x, y, z)]

    def flat(self, x, z, rad, tol=1):
        zi, xi = z + HALF, x + HALF
        if not (rad + 2 <= zi < SIZE - rad - 2 and rad + 2 <= xi < SIZE - rad - 2):
            return False
        sub = self.h[zi - rad:zi + rad + 1, xi - rad:xi + rad + 1]
        if int(sub.max()) - int(sub.min()) > tol:
            return False
        if self.w.reserved[zi - rad:zi + rad + 1, xi - rad:xi + rad + 1].any():
            return False
        if self.w.cave_open[zi - rad - 1:zi + rad + 2, xi - rad - 1:xi + rad + 2].any():
            return False
        return True

    def dry(self, x, z, rad):
        zi, xi = z + HALF, x + HALF
        return bool((self.h[zi - rad:zi + rad + 1, xi - rad:xi + rad + 1] >= WATER_Y).all())

    def reserve(self, x, z, rad):
        zi, xi = z + HALF, x + HALF
        zz, xx = np.ogrid[-rad:rad + 1, -rad:rad + 1]
        m = zz * zz + xx * xx <= rad * rad
        self.w.reserved[zi - rad:zi + rad + 1, xi - rad:xi + rad + 1] |= m

    def pillar(self, x, z, y0, y1, name):
        for y in range(y0, y1 + 1):
            self.put(x, y, z, name)


def stairs(mat, facing, half="bottom"):
    return f"{mat}_stairs[facing={facing},half={half},shape=straight,waterlogged=false]"


def slab(mat, kind="bottom"):
    return f"{mat}_slab[type={kind},waterlogged=false]"


LANTERN = "lantern[hanging=false,waterlogged=false]"
SOUL = "soul_lantern[hanging=false,waterlogged=false]"
CAMPFIRE = "campfire[facing=north,lit=false,signal_fire=false,waterlogged=false]"


# ====================================================================== foret
def fallen_log(c, x, z, rng, kind="dark_oak", snow=False):
    ln = rng.randint(5, 13)
    ax = rng.choice("xz")
    dx, dz = (1, 0) if ax == "x" else (0, 1)
    prev = None
    for i in range(ln):
        px, pz = x + dx * i, z + dz * i
        y = c.gy(px, pz) + 1
        if prev is not None and abs(y - prev) > 1:
            break
        prev = y
        if y <= WATER_Y:
            continue
        c.put(px, y, pz, f"{kind}_log[axis={ax}]", replace=False)
        r = rng.random()
        if snow:
            c.put(px, y + 1, pz, "snow[layers=%d]" % rng.randint(1, 3), replace=False)
        elif r < 0.25:
            c.put(px, y + 1, pz, "moss_carpet", replace=False)
        elif r < 0.33:
            c.put(px, y + 1, pz, "brown_mushroom", replace=False)
    c.reserve(x + dx * ln // 2, z + dz * ln // 2, ln // 2 + 1)


def stump(c, x, z, rng, kind="dark_oak"):
    y = c.gy(x, z) + 1
    big = rng.random() < 0.5
    for ddx in ((0, 1) if big else (0,)):
        for ddz in ((0, 1) if big else (0,)):
            for k in range(rng.randint(1, 2)):
                c.put(x + ddx, c.gy(x + ddx, z + ddz) + 1 + k, z + ddz, f"{kind}_log[axis=y]")
    if rng.random() < 0.6:
        c.put(x, y + 2, z, "moss_carpet", replace=False)
    c.reserve(x, z, 2)


def giant_mushroom(c, x, z, rng):
    y = c.gy(x, z) + 1
    hgt = rng.randint(5, 10)
    red = rng.random() < 0.5
    for k in range(hgt):
        c.put(x, y + k, z, "mushroom_stem")
    cap = "red_mushroom_block" if red else "brown_mushroom_block"
    if red:
        rad = rng.choice((2, 3))
        for dy in range(-2, 1):
            rr = rad if dy < 0 else rad - 1
            for dx in range(-rr, rr + 1):
                for dz in range(-rr, rr + 1):
                    edge = max(abs(dx), abs(dz)) == rr
                    if dy == 0 or (edge and not (abs(dx) == rr and abs(dz) == rr)):
                        c.put(x + dx, y + hgt + dy, z + dz, cap, replace=False)
    else:
        rad = rng.choice((3, 4))
        for dx in range(-rad, rad + 1):
            for dz in range(-rad, rad + 1):
                if abs(dx) + abs(dz) < 2 * rad - 1:
                    c.put(x + dx, y + hgt, z + dz, cap, replace=False)
    c.reserve(x, z, 3)


def standing_stones(c, x, z, rng, mossy=True, big=False):
    n = rng.randint(6, 9) if big else rng.randint(4, 6)
    rad = rng.uniform(6, 9) if big else rng.uniform(3, 4.5)
    mats = ["mossy_cobblestone", "mossy_stone_bricks", "cobblestone", "stone"] if mossy else \
        ["stone", "andesite", "cobblestone", "polished_andesite"]
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.15, 0.15)
        px, pz = round(x + math.cos(a) * rad), round(z + math.sin(a) * rad)
        y = c.gy(px, pz)
        hgt = rng.randint(3, 6) if big else rng.randint(2, 4)
        if rng.random() < 0.15:          # pierre tombee
            for k in range(hgt):
                c.put(px + k, c.gy(px + k, pz) + 1, pz, rng.choice(mats), replace=False)
            continue
        for k in range(-1, hgt + 1):
            c.put(px, y + k, pz, rng.choice(mats))
            if big and k < hgt - 1:
                c.put(px + 1, y + k, pz, rng.choice(mats))
    y = c.gy(x, z)
    c.put(x, y + 1, z, "chiseled_stone_bricks")
    if big:
        for dx in (-1, 1):
            c.put(x + dx, y + 1, z, slab("stone_brick"), replace=False)
    c.reserve(x, z, int(rad) + 2)


def pond(c, x, z, rng, rad=None, frozen=False, lily=True):
    """Mare contenue : le niveau de l'eau est le point le plus bas du pourtour."""
    w, G, h = c.w, c.G, c.h
    rad = rad or rng.randint(3, 6)
    zi, xi = z + HALF, x + HALF
    R = rad + 2
    zz, xx = np.mgrid[-R:R + 1, -R:R + 1]
    d = np.hypot(zz, xx) + (noise2(xx + x, zz + z, 5, 91) - 0.5) * 2.2
    sub = h[zi - R:zi + R + 1, xi - R:xi + R + 1]
    inside = d <= rad
    ring = (d > rad) & (d <= rad + 2)
    if not inside.any() or not ring.any():
        return False
    level = int(sub[ring].min())
    if level < WATER_Y + 1 or int(sub[inside].max()) - level > 2 or level - int(sub[inside].min()) > 1:
        return False
    WATER, ICE = c.p("water"), c.p("packed_ice")
    bottom = c.p("mud") if not frozen else c.p("packed_ice")
    for dz in range(-R, R + 1):
        for dx in range(-R, R + 1):
            if not inside[dz + R, dx + R]:
                continue
            czi, cxi = zi + dz, xi + dx
            depth = 1 + (1 if d[dz + R, dx + R] < rad - 1.6 else 0)
            G[level + 1:level + 6, czi, cxi] = 0
            for y in range(level - depth + 1, level + 1):
                G[y, czi, cxi] = ICE if (frozen and y == level) else WATER
            G[level - depth, czi, cxi] = bottom if rng.random() < 0.7 else c.p("clay")
            h[czi, cxi] = level - depth
            if lily and not frozen and rng.random() < 0.12:
                G[level + 1, czi, cxi] = c.p("lily_pad")
    c.reserve(x, z, rad + 2)
    return True


def carcass(c, x, z, rng):
    """Cage thoracique geante en os."""
    ax = rng.choice("xz")
    n = rng.randint(3, 5)
    wd = rng.choice((2, 3))
    base = c.gy(x, z)
    cross = "z" if ax == "x" else "x"
    for i in range(n):
        off = i * 2
        for s in (-1, 1):
            # cote : montant vertical, puis arceau qui rejoint l'echine
            px, pz = (x + off, z + wd * s) if ax == "x" else (x + wd * s, z + off)
            for y in range(c.gy(px, pz) + 1, base + wd + 1):
                c.put(px, y, pz, "bone_block[axis=y]", replace=False)
            for lx in range(1, wd):
                px, pz = (x + off, z + lx * s) if ax == "x" else (x + lx * s, z + off)
                c.put(px, base + wd + 1, pz, f"bone_block[axis={cross}]", replace=False)
    for i in range(-2, n * 2 + 1):
        px, pz = (x + i, z) if ax == "x" else (x, z + i)
        c.put(px, base + wd + 1, pz, f"bone_block[axis={ax}]", replace=False)
    c.reserve(x + (n if ax == "x" else 0), z + (n if ax == "z" else 0), n + 3)


def hollow_trunk(c, x, z, rng):
    y = c.gy(x, z)
    rad = rng.choice((2, 3))
    hgt = rng.randint(5, 11)
    door = rng.uniform(0, 2 * math.pi)
    for dx in range(-rad, rad + 1):
        for dz in range(-rad, rad + 1):
            d = math.hypot(dx, dz)
            if rad - 0.8 <= d <= rad + 0.5:
                a = math.atan2(dz, dx)
                top = hgt - int(3 * abs(math.sin(a * 1.5 + door))) - rng.randint(0, 2)
                gap = abs((a - door + math.pi) % (2 * math.pi) - math.pi) < 0.5
                for k in range(-1, top):
                    if gap and 0 <= k < 3:
                        continue
                    c.put(x + dx, y + 1 + k, z + dz, "dark_oak_log[axis=y]")
            elif d < rad - 0.8:
                c.put(x + dx, y, z + dz, "podzol")
    c.reserve(x, z, rad + 2)


def fairy_ring(c, x, z, rng):
    rad = rng.choice((3, 4))
    for i in range(16):
        a = 2 * math.pi * i / 16
        px, pz = round(x + math.cos(a) * rad), round(z + math.sin(a) * rad)
        y = c.gy(px, pz)
        if y < WATER_Y:
            continue
        c.put(px, y, pz, "podzol")
        c.put(px, y + 1, pz, rng.choice(("red_mushroom", "brown_mushroom")), replace=False)
    y = c.gy(x, z)
    c.put(x, y, z, "moss_block")
    c.reserve(x, z, rad + 1)


# ====================================================================== montagnes
def rock_spire(c, x, z, rng, snowy=True):
    y = c.gy(x, z)
    hgt = rng.randint(7, 17)
    r0 = rng.uniform(1.8, 3.2)
    lean = (rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15))
    ids = [c.p("stone"), c.p("andesite"), c.p("cobblestone"), c.p("stone")]
    for k in range(-2, hgt):
        r = r0 * (1 - k / hgt) ** 0.8 + 0.4
        cx, cz = x + lean[0] * k, z + lean[1] * k
        ri = int(math.ceil(r))
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= r * r:
                    c.pen.put(round(cx) + dx, y + k, round(cz) + dz, rng.choice(ids), True)
    if snowy:
        c.put(round(x + lean[0] * hgt), y + hgt, round(z + lean[1] * hgt), "snow_block")
    c.reserve(x, z, 4)


def frozen_pond(c, x, z, rng):
    if pond(c, x, z, rng, rad=rng.randint(4, 8), frozen=True, lily=False):
        pass


def cairn(c, x, z, rng):
    y = c.gy(x, z) + 1
    for k, r in enumerate((1, 1, 0, 0)):
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                if abs(dx) + abs(dz) <= r + (0 if k else 1):
                    c.put(x + dx, y + k, z + dz, rng.choice(("cobblestone", "andesite", "stone", "mossy_cobblestone")))
    c.put(x, y + 4, z, "cobblestone_wall")
    c.reserve(x, z, 2)


def bivouac(c, x, z, rng, kind="spruce"):
    y = c.gy(x, z) + 1
    c.put(x, y, z, CAMPFIRE)
    for (dx, dz) in ((2, 0), (-2, 1), (0, -2)):
        if rng.random() < 0.8:
            c.put(x + dx, c.gy(x + dx, z + dz) + 1, z + dz, f"stripped_{kind}_log[axis=y]")
    bx, bz = x + rng.choice((-4, 4)), z + rng.randint(-1, 1)
    for i in range(3):
        for k in range(2 if i != 1 else 3):
            c.put(bx, c.gy(bx, bz + i) + 1 + k, bz + i, f"{kind}_log[axis=x]", replace=False)
            c.put(bx + 1, c.gy(bx + 1, bz + i) + 1 + k, bz + i, f"{kind}_log[axis=x]", replace=False)
    px, pz = x + 3, z + 3
    for k in range(3):
        c.put(px, c.gy(px, pz) + 1 + k, pz, f"{kind}_fence")
    c.put(px, c.gy(px, pz) + 4, pz, SOUL)
    c.reserve(x, z, 6)


def ice_spikes(c, x, z, rng):
    for i in range(rng.randint(3, 6)):
        px, pz = x + rng.randint(-4, 4), z + rng.randint(-4, 4)
        y = c.gy(px, pz)
        hgt = rng.randint(4, 11)
        for k in range(-1, hgt):
            r = 1.6 * (1 - k / hgt)
            ri = int(math.ceil(r))
            for dx in range(-ri, ri + 1):
                for dz in range(-ri, ri + 1):
                    if dx * dx + dz * dz <= r * r + 0.3:
                        c.put(px + dx, y + k, pz + dz, "packed_ice" if rng.random() < 0.85 else "blue_ice")
    c.reserve(x, z, 6)


def ruin_walls(c, x, z, rng, mats, wd=None, ln=None, snow=False, inside=None):
    """Murs en ruine d'une petite batisse sans toit."""
    wd = wd or rng.randint(5, 7)
    ln = ln or rng.randint(5, 8)
    door = rng.randint(1, wd - 2)
    for dx in range(wd):
        for dz in range(ln):
            edge = dx in (0, wd - 1) or dz in (0, ln - 1)
            px, pz = x + dx, z + dz
            y = c.gy(px, pz)
            if not edge:
                if rng.random() < 0.5:
                    c.put(px, y, pz, rng.choice(("coarse_dirt", "cobblestone", "stone")))
                continue
            if dz == 0 and dx == door:
                continue
            corner = dx in (0, wd - 1) and dz in (0, ln - 1)
            top = rng.randint(1, 4) + (1 if corner else 0)
            if rng.random() < 0.12:
                top = 0
            for k in range(-1, top):
                c.put(px, y + 1 + k, pz, rng.choice(mats))
            if snow and top > 0:
                c.put(px, y + 1 + top, pz, "snow[layers=%d]" % rng.randint(1, 3), replace=False)
    if inside:
        c.put(x + wd // 2, c.gy(x + wd // 2, z + ln // 2) + 1, z + ln // 2, inside)
    c.reserve(x + wd // 2, z + ln // 2, max(wd, ln) // 2 + 2)


# ====================================================================== marais et lac
def rowboat(c, x, z, rng):
    """Barque echouee, a moitie dans l'eau ou sur la berge."""
    ax = rng.choice("xz")
    y = max(c.gy(x, z) + 1, WATER_Y)
    ln = rng.choice((5, 6))
    wood = rng.choice(("spruce", "dark_oak"))
    for i in range(ln):
        for s in (-1, 0, 1):
            px, pz = (x + i, z + s) if ax == "x" else (x + s, z + i)
            end = i in (0, ln - 1)
            if end and s != 0:
                continue
            if s == 0 and not end:
                name = f"{wood}_slab[type=bottom,waterlogged={'true' if y <= WATER_Y else 'false'}]"
                c.put(px, y, pz, name)
            else:
                if end:
                    facing = {("x", 0): "east", ("x", ln - 1): "west", ("z", 0): "south", ("z", ln - 1): "north"}[(ax, i)]
                else:
                    facing = {("x", -1): "south", ("x", 1): "north", ("z", -1): "east", ("z", 1): "west"}[(ax, s)]
                wl = "true" if y <= WATER_Y else "false"
                c.put(px, y, pz, f"{wood}_stairs[facing={facing},half=bottom,shape=straight,waterlogged={wl}]")
    c.reserve(x + (ln // 2 if ax == "x" else 0), z + (ln // 2 if ax == "z" else 0), 4)


def pontoon(c, x, z, rng):
    """Ponton qui part de la berge vers l'eau : planches sur pilotis, lanterne au bout."""
    G = c.G
    for facing, (dx, dz) in rng.sample(list(DIRS.items()), 4):
        ln = rng.randint(8, 16)
        cols = [(x + dx * i, z + dz * i) for i in range(ln)]
        wet = [c.gy(px, pz) < WATER_Y for px, pz in cols]
        if c.gy(x, z) < WATER_Y or sum(wet) < ln * 0.6 or not wet[-1]:
            continue
        sx, sz = (0, 1) if dx else (1, 0)
        deck = WATER_Y + 1
        for i, (px, pz) in enumerate(cols):
            for s in (0, 1):
                qx, qz = px + sx * s, pz + sz * s
                if c.gy(qx, qz) >= deck:
                    continue
                if rng.random() > 0.1:
                    c.put(qx, deck, qz, slab("spruce"), replace=False)
                if i % 4 == 3 or i == ln - 1:
                    for y in range(c.gy(qx, qz) + 1, deck):
                        wl = "[waterlogged=true]" if y <= WATER_Y else ""
                        c.put(qx, y, qz, "spruce_fence" + wl)
        ex, ez = cols[-1]
        c.put(ex, deck + 1, ez, "spruce_fence")
        c.put(ex, deck + 2, ez, SOUL)
        c.put(ex, deck, ez, "spruce_planks")
        for y in range(c.gy(ex, ez) + 1, deck):
            c.put(ex, y, ez, "spruce_fence" + ("[waterlogged=true]" if y <= WATER_Y else ""))
        c.reserve(x + dx * ln // 2, z + dz * ln // 2, ln // 2 + 2)
        return True
    return False


def dead_snags(c, x, z, rng):
    for i in range(rng.randint(2, 5)):
        px, pz = x + rng.randint(-4, 4), z + rng.randint(-4, 4)
        y = c.gy(px, pz)
        if y < WATER_Y - 4:
            continue
        top = max(y, WATER_Y) + rng.randint(2, 6)
        for yy in range(y + 1, top + 1):
            c.put(px, yy, pz, "stripped_mangrove_log[axis=y]")
    c.reserve(x, z, 4)


def wisp_post(c, x, z, rng):
    y = c.gy(x, z)
    if y < WATER_Y:
        return
    hgt = rng.randint(2, 3)
    for k in range(hgt):
        c.put(x, y + 1 + k, z, "mangrove_fence")
    c.put(x, y + 1 + hgt, z, SOUL)
    c.reserve(x, z, 1)


def drying_rack(c, x, z, rng):
    ax = rng.choice("xz")
    dx, dz = (1, 0) if ax == "x" else (0, 1)
    for i in (0, 4):
        px, pz = x + dx * i, z + dz * i
        y = c.gy(px, pz)
        for k in range(3):
            c.put(px, y + 1 + k, pz, "spruce_fence")
    y = max(c.gy(x, z), c.gy(x + dx * 4, z + dz * 4)) + 3
    for i in range(1, 4):
        c.put(x + dx * i, y, z + dz * i, "spruce_fence")
        if rng.random() < 0.7:
            c.put(x + dx * i, y - 1, z + dz * i, "cobweb", replace=False)
    c.reserve(x + dx * 2, z + dz * 2, 3)


def root_tangle(c, x, z, rng):
    R, M = c.p("mangrove_roots[waterlogged=false]"), c.p("muddy_mangrove_roots[axis=y]")
    y = max(c.gy(x, z), WATER_Y - 1)
    for i in range(rng.randint(3, 6)):
        a = rng.uniform(0, 2 * math.pi)
        ln = rng.uniform(2, 5)
        c.pen.seg((x, y + rng.randint(1, 3), z), (x + math.cos(a) * ln, y, z + math.sin(a) * ln), 0.5, 0.5, R, replace=False)
    c.pen.put(x, y, z, M, True)
    c.reserve(x, z, 3)


def lake_rock(c, x, z, rng):
    y = c.gy(x, z)
    ids = [c.p("blackstone"), c.p("deepslate"), c.p("cobbled_deepslate"), c.p("stone")]
    top = WATER_Y + rng.randint(0, 4)
    hgt = top - y
    if hgt < 2 or hgt > 16:
        return
    r0 = rng.uniform(2.2, 4.0)
    for k in range(0, hgt + 1):
        r = r0 * (1 - 0.75 * k / hgt) + 0.5
        ri = int(math.ceil(r))
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= r * r:
                    c.pen.put(x + dx, y + k, z + dz, rng.choice(ids), True)


def sunken_columns(c, x, z, rng):
    """Colonnade engloutie au fond du lac."""
    mats = ("stone_bricks", "mossy_stone_bricks", "cracked_stone_bricks", "polished_blackstone_bricks")
    for i in range(rng.randint(4, 7)):
        a = 2 * math.pi * i / 6
        px, pz = round(x + math.cos(a) * 6), round(z + math.sin(a) * 6)
        y = c.gy(px, pz)
        if y > WATER_Y - 6:
            continue
        hgt = min(rng.randint(4, 10), WATER_Y - 2 - y)
        for k in range(0, hgt):
            c.put(px, y + 1 + k, pz, rng.choice(mats))
        if rng.random() < 0.5 and hgt >= 4:
            c.put(px, y + hgt + 1, pz, "sea_lantern")
    y = c.gy(x, z)
    if y <= WATER_Y - 6:
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                if rng.random() < 0.7:
                    c.put(x + dx, c.gy(x + dx, z + dz), z + dz, rng.choice(mats))


def reeds(w, log=print):
    """Roseaux (canne a sucre) sur les berges : le bloc porteur touche l'eau."""
    G, h = w.G, w.height.astype(np.int32)
    p = w.pid
    WATER = p("water")
    zz, xx = np.indices((SIZE, SIZE))
    bank = (h == WATER_Y) & ~w.reserved
    top = G[h, zz, xx]
    bank &= np.isin(top, w.pids(["grass_block", "mud", "dirt", "coarse_dirt", "podzol", "moss_block"]))
    wl = G[WATER_Y] == WATER
    near = np.zeros_like(bank)
    near[1:] |= wl[:-1]
    near[:-1] |= wl[1:]
    near[:, 1:] |= wl[:, :-1]
    near[:, :-1] |= wl[:, 1:]
    patch = fbm2(w.X, w.Z, 14, 3, 95)
    u = rnd(w.X.astype(np.int64), 5, w.Z.astype(np.int64), 96)
    m = bank & near & (patch > 0.5) & (u < 0.7) & (G[WATER_Y + 1] == 0)
    cane = p("sugar_cane")
    hh = 1 + (u * 3.9).astype(np.int32) % 3
    for k in range(3):
        mk = m & (hh > k)
        G[WATER_Y + 1 + k][mk] = cane
    log(f"roseaux : {int(m.sum())} touffes")


# ====================================================================== lande
def stone_wall(c, x, z, rng):
    """Muret de pierre seche qui suit le terrain, avec des breches."""
    a = rng.uniform(0, 2 * math.pi)
    ln = rng.randint(14, 38)
    turn = rng.uniform(-0.03, 0.03)
    px, pz = float(x), float(z)
    last = None
    for i in range(ln):
        a += turn + rng.uniform(-0.05, 0.05)
        px += math.cos(a)
        pz += math.sin(a)
        ix, iz = round(px), round(pz)
        if (ix, iz) == last:
            continue
        zi, xi = iz + HALF, ix + HALF
        if not (4 <= zi < SIZE - 4 and 4 <= xi < SIZE - 4) or c.w.reserved[zi, xi] or c.w.cave_open[zi, xi]:
            break
        y = c.gy(ix, iz)
        if y < WATER_Y:
            break
        # garde un mur continu en 4-voisinage
        if last is not None and ix != last[0] and iz != last[1]:
            c.put(ix, c.gy(ix, last[1]) + 1, last[1], rng.choice(("cobblestone_wall", "mossy_cobblestone_wall")), replace=False)
        last = (ix, iz)
        if rng.random() < 0.1:
            continue
        c.put(ix, y + 1, iz, rng.choice(("cobblestone_wall", "cobblestone_wall", "mossy_cobblestone_wall")), replace=False)
        if rng.random() < 0.06:
            c.put(ix, y + 1, iz, "cobblestone")


def tor(c, x, z, rng):
    y = c.gy(x, z)
    ids = [c.p("stone"), c.p("andesite"), c.p("cobblestone"), c.p("mossy_cobblestone"), c.p("stone")]
    yy = y - 1
    r = rng.uniform(3.5, 6.0)
    for k in range(rng.randint(2, 4)):
        c.pen.blob(x + rng.uniform(-1.5, 1.5), yy + r * 0.45, z + rng.uniform(-1.5, 1.5), r, r * 0.55, r * rng.uniform(0.7, 1.0),
                   rng.choice(ids), rng, 1.0, replace=True)
        yy += r * 0.8
        r *= rng.uniform(0.6, 0.8)
    c.reserve(x, z, 6)


def scarecrow(c, x, z, rng):
    y = c.gy(x, z) + 1
    c.put(x, y, z, "oak_fence")
    c.put(x, y + 1, z, "hay_block[axis=y]")
    ax = rng.choice("xz")
    dx, dz = (1, 0) if ax == "x" else (0, 1)
    c.put(x + dx, y + 1, z + dz, "oak_fence")
    c.put(x - dx, y + 1, z - dz, "oak_fence")
    c.put(x, y + 2, z, "carved_pumpkin[facing=%s]" % ("south" if ax == "x" else "east"))
    c.reserve(x, z, 2)


def hay_field(c, x, z, rng):
    for i in range(rng.randint(4, 9)):
        px, pz = x + rng.randint(-6, 6), z + rng.randint(-6, 6)
        y = c.gy(px, pz) + 1
        if y <= WATER_Y:
            continue
        ax = rng.choice("xyz")
        c.put(px, y, pz, f"hay_block[axis={ax}]", replace=False)
        if rng.random() < 0.3:
            c.put(px, y + 1, pz, f"hay_block[axis={ax}]", replace=False)
    c.reserve(x, z, 7)


def sheep_pen(c, x, z, rng):
    wd, ln = rng.randint(6, 9), rng.randint(5, 8)
    gate = rng.randint(1, wd - 2)
    for dx in range(wd):
        for dz in range(ln):
            if dx in (0, wd - 1) or dz in (0, ln - 1):
                if dz == 0 and dx == gate:
                    continue
                if rng.random() < 0.08:
                    continue
                px, pz = x + dx, z + dz
                c.put(px, c.gy(px, pz) + 1, pz, "spruce_fence", replace=False)
    c.put(x + wd // 2, c.gy(x + wd // 2, z + ln // 2) + 1, z + ln // 2, "hay_block[axis=y]")
    c.reserve(x + wd // 2, z + ln // 2, max(wd, ln) // 2 + 2)


def well(c, x, z, rng):
    y = c.gy(x, z)
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            for k in range(-3, 2):
                c.put(x + dx, y + k, z + dz, rng.choice(("cobblestone", "mossy_cobblestone", "stone_bricks")))
    c.put(x, y + 1, z, "air")
    c.put(x, y, z, "water")
    c.put(x, y - 1, z, "water")
    for (dx, dz) in ((-1, -1), (1, 1)):
        for k in (2, 3):
            c.put(x + dx, y + k, z + dz, "spruce_fence")
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            c.put(x + dx, y + 4, z + dz, slab("spruce"))
    c.reserve(x, z, 3)


def lone_graves(c, x, z, rng):
    for i in range(rng.randint(2, 5)):
        px, pz = x + i * 3, z + rng.randint(-1, 1)
        y = c.gy(px, pz)
        if y < WATER_Y:
            continue
        c.put(px, y, pz, "podzol")
        c.put(px, y, pz + 1, "coarse_dirt")
        head = rng.choice(("cobblestone_wall", "mossy_cobblestone_wall", "stone_brick_wall"))
        c.put(px, y + 1, pz - 1, head, replace=False)
        if rng.random() < 0.35:
            c.put(px, y + 2, pz - 1, slab("stone_brick"), replace=False)
    c.reserve(x + 6, z, 8)


def gorse(c, x, z, rng):
    L = c.p("flowering_azalea_leaves")
    for i in range(rng.randint(2, 5)):
        px, pz = x + rng.randint(-3, 3), z + rng.randint(-3, 3)
        y = c.gy(px, pz) + 1
        if y <= WATER_Y:
            continue
        c.pen.blob(px, y + 0.3, pz, rng.uniform(1.0, 2.0), 1.1, rng.uniform(1.0, 2.0), L, rng, 0.8)


# ====================================================================== parc
def lamppost(c, x, z, rng, kind="dark_oak"):
    y = c.gy(x, z)
    c.put(x, y + 1, z, "stone_brick_wall")
    for k in (2, 3):
        c.put(x, y + k, z, f"{kind}_fence")
    c.put(x, y + 4, z, LANTERN)
    c.reserve(x, z, 1)


def bench(c, x, z, rng):
    facing = rng.choice(list(DIRS))
    dx, dz = DIRS[facing]
    sx, sz = (1, 0) if dz else (0, 1)
    for i in (-1, 0, 1):
        px, pz = x + sx * i, z + sz * i
        c.put(px, c.gy(px, pz) + 1, pz, stairs("spruce", facing), replace=False)
    c.reserve(x, z, 2)


def hedge(c, x, z, rng):
    L = c.p("oak_leaves")
    ax = rng.choice("xz")
    dx, dz = (1, 0) if ax == "x" else (0, 1)
    ln = rng.randint(6, 14)
    for i in range(ln):
        px, pz = x + dx * i, z + dz * i
        y = c.gy(px, pz) + 1
        c.pen.put(px, y, pz, L)
        if rng.random() < 0.8:
            c.pen.put(px, y + 1, pz, L)
    c.reserve(x + dx * ln // 2, z + dz * ln // 2, ln // 2 + 1)


def flowerbed(c, x, z, rng):
    rad = rng.choice((2, 3))
    flowers = rng.sample(["red_tulip", "orange_tulip", "white_tulip", "pink_tulip", "allium", "cornflower",
                          "oxeye_daisy", "lily_of_the_valley"], 3)
    for dx in range(-rad - 1, rad + 2):
        for dz in range(-rad - 1, rad + 2):
            d = math.hypot(dx, dz)
            px, pz = x + dx, z + dz
            y = c.gy(px, pz)
            if d <= rad:
                c.put(px, y, pz, "grass_block")
                c.put(px, y + 1, pz, flowers[int(d) % 3], replace=False)
            elif d <= rad + 1:
                c.put(px, y, pz, "coarse_dirt")
    c.reserve(x, z, rad + 2)


def obelisk(c, x, z, rng):
    y = c.gy(x, z)
    for dx in range(-1, 2):
        for dz in range(-1, 2):
            c.put(x + dx, y + 1, z + dz, "stone_bricks" if abs(dx) + abs(dz) < 2 else slab("stone_brick"))
            c.put(x + dx, y, z + dz, "stone_bricks")
    hgt = rng.randint(4, 6)
    for k in range(2, 2 + hgt):
        c.put(x, y + k, z, rng.choice(("polished_andesite", "stone_bricks", "chiseled_stone_bricks")))
    c.put(x, y + 2 + hgt, z, "stone_brick_wall")
    c.reserve(x, z, 2)


def topiary(c, x, z, rng):
    y = c.gy(x, z)
    hgt = rng.randint(2, 3)
    for k in range(1, hgt + 1):
        c.put(x, y + k, z, "oak_log[axis=y]")
    c.pen.blob(x, y + hgt + 1.5, z, 1.9, 1.9, 1.9, c.p("oak_leaves"), rng, 1.0)
    c.reserve(x, z, 2)


def pumpkin_patch(c, x, z, rng):
    for i in range(rng.randint(5, 10)):
        px, pz = x + rng.randint(-4, 4), z + rng.randint(-4, 4)
        y = c.gy(px, pz)
        if y < WATER_Y or c.get(px, y, pz).split(":")[-1] not in ("grass_block", "dirt", "podzol", "coarse_dirt"):
            continue
        c.put(px, y + 1, pz, "pumpkin" if rng.random() < 0.85 else "melon", replace=False)
    c.reserve(x, z, 5)


# ====================================================================== repartition
def scatter(w, log=print):
    c = Ctx(w)
    F, b = w.fields, w.biome_full
    h = w.height
    SNOW = w.pid("snow_block")
    cell = 10
    n = HALF // cell
    for gz in range(-n, n):
        for gx in range(-n, n):
            rng = random.Random(hash((gx, gz, 9191)) & 0xFFFFFFF)
            x = gx * cell + rng.randrange(cell)
            z = gz * cell + rng.randrange(cell)
            zi, xi = z + HALF, x + HALF
            if not (20 <= zi < SIZE - 20 and 20 <= xi < SIZE - 20):
                continue
            if w.reserved[zi, xi] or w.cave_open[zi, xi]:
                continue
            r = math.hypot(x, z)
            if r > 520:
                continue
            bio = int(b[zi, xi])
            y = int(h[zi, xi])
            u = rng.random()
            sl = float(F["slope"][zi, xi])
            name = None

            def pick(table):
                acc = 0.0
                for prob, nm in table:
                    acc += prob
                    if u < acc:
                        return nm
                return None

            if bio == B_FORET and y >= WATER_Y:
                name = pick([(0.13, "fallen_log"), (0.10, "stump"), (0.07, "giant_mushroom"), (0.04, "standing_stones"),
                             (0.05, "pond"), (0.03, "carcass"), (0.04, "hollow_trunk"), (0.05, "fairy_ring")])
            elif bio == B_MONT:
                snowy = int(w.G[y, zi, xi]) == SNOW
                name = pick([(0.07, "rock_spire"), (0.05, "frozen_pond" if snowy else "pond"), (0.06, "cairn"),
                             (0.04, "bivouac"), (0.08, "fallen_pine"), (0.04, "ice_spikes" if snowy and y > 96 else "cairn"),
                             (0.03, "refuge"), (0.03, "tor")])
            elif bio == B_MARAIS:
                if y >= WATER_Y:
                    name = pick([(0.10, "pontoon"), (0.08, "wisp_post"), (0.05, "drying_rack"), (0.07, "root_tangle"),
                                 (0.05, "rowboat"), (0.05, "fallen_mangrove"), (0.03, "carcass"), (0.03, "hut_ruin")])
                else:
                    name = pick([(0.14, "dead_snags"), (0.07, "rowboat"), (0.07, "root_tangle")])
            elif bio == B_LAC:
                depth = WATER_Y - y
                if depth >= 8:
                    name = pick([(0.10, "sunken_columns"), (0.05, "lake_rock")])
                elif depth >= 1:
                    name = pick([(0.12, "lake_rock"), (0.10, "dead_snags"), (0.04, "rowboat")])
            elif bio == B_LANDE and y >= WATER_Y:
                name = pick([(0.14, "stone_wall"), (0.03, "menhirs"), (0.06, "tor"), (0.05, "cairn"), (0.04, "bergerie"),
                             (0.04, "scarecrow"), (0.04, "hay_field"), (0.03, "sheep_pen"), (0.02, "well"),
                             (0.04, "lone_graves"), (0.09, "gorse"), (0.03, "pond")])
            elif bio == B_PARC and r > 14:
                name = pick([(0.20, "lamppost"), (0.08, "bench"), (0.10, "hedge"), (0.10, "flowerbed"), (0.03, "obelisk"),
                             (0.07, "topiary"), (0.03, "pond"), (0.03, "pumpkin_patch")])
            if name is None:
                continue
            ok = True
            if name in ("fallen_log", "fallen_pine", "fallen_mangrove"):
                kind = {"fallen_log": "dark_oak", "fallen_pine": "spruce", "fallen_mangrove": "mangrove"}[name]
                if sl < 1.8:
                    fallen_log(c, x, z, rng, kind, snow=(name == "fallen_pine" and int(w.G[y, zi, xi]) == SNOW))
                else:
                    ok = False
            elif name == "stump":
                stump(c, x, z, rng)
            elif name == "giant_mushroom" and c.flat(x, z, 2, 2):
                giant_mushroom(c, x, z, rng)
            elif name == "standing_stones" and c.flat(x, z, 5, 2):
                standing_stones(c, x, z, rng)
            elif name == "menhirs" and c.flat(x, z, 10, 3) and c.dry(x, z, 10):
                standing_stones(c, x, z, rng, mossy=False, big=True)
            elif name == "pond" and c.flat(x, z, 7, 3):
                ok = pond(c, x, z, rng)
            elif name == "frozen_pond" and c.flat(x, z, 9, 3):
                ok = pond(c, x, z, rng, rad=rng.randint(4, 7), frozen=True, lily=False)
            elif name == "carcass" and c.flat(x, z, 6, 2) and c.dry(x, z, 6):
                carcass(c, x, z, rng)
            elif name == "hollow_trunk" and c.flat(x, z, 4, 2):
                hollow_trunk(c, x, z, rng)
            elif name == "fairy_ring" and c.flat(x, z, 5, 2):
                fairy_ring(c, x, z, rng)
            elif name == "rock_spire" and c.flat(x, z, 3, 6):
                rock_spire(c, x, z, rng, snowy=int(w.G[y, zi, xi]) == SNOW)
            elif name == "cairn" and c.flat(x, z, 2, 2):
                cairn(c, x, z, rng)
            elif name == "bivouac" and c.flat(x, z, 6, 2):
                bivouac(c, x, z, rng)
            elif name == "ice_spikes" and c.flat(x, z, 5, 5):
                ice_spikes(c, x, z, rng)
            elif name == "refuge" and c.flat(x, z, 8, 2):
                ruin_walls(c, x, z, rng, ("stone_bricks", "cobblestone", "mossy_stone_bricks", "cracked_stone_bricks"),
                           snow=int(w.G[y, zi, xi]) == SNOW, inside=CAMPFIRE)
            elif name == "hut_ruin" and c.flat(x, z, 8, 1) and c.dry(x, z, 8):
                ruin_walls(c, x, z, rng, ("spruce_planks", "mangrove_planks", "stripped_spruce_log[axis=y]", "mossy_cobblestone"))
            elif name == "bergerie" and c.flat(x, z, 8, 2):
                ruin_walls(c, x, z, rng, ("cobblestone", "mossy_cobblestone", "stone", "andesite"), inside="hay_block[axis=y]")
            elif name == "tor" and c.flat(x, z, 5, 5):
                tor(c, x, z, rng)
            elif name == "pontoon":
                ok = pontoon(c, x, z, rng)
            elif name == "wisp_post":
                wisp_post(c, x, z, rng)
            elif name == "drying_rack" and c.flat(x, z, 4, 1) and c.dry(x, z, 4):
                drying_rack(c, x, z, rng)
            elif name == "root_tangle":
                root_tangle(c, x, z, rng)
            elif name == "rowboat" and c.flat(x, z, 4, 1):
                rowboat(c, x, z, rng)
            elif name == "dead_snags":
                dead_snags(c, x, z, rng)
            elif name == "lake_rock":
                lake_rock(c, x, z, rng)
            elif name == "sunken_columns":
                sunken_columns(c, x, z, rng)
            elif name == "stone_wall":
                stone_wall(c, x, z, rng)
            elif name == "scarecrow" and c.flat(x, z, 2, 1):
                scarecrow(c, x, z, rng)
            elif name == "hay_field" and c.flat(x, z, 7, 2):
                hay_field(c, x, z, rng)
            elif name == "sheep_pen" and c.flat(x, z, 8, 1):
                sheep_pen(c, x, z, rng)
            elif name == "well" and c.flat(x, z, 3, 1):
                well(c, x, z, rng)
            elif name == "lone_graves" and c.flat(x, z, 8, 2) and c.dry(x, z, 8):
                lone_graves(c, x, z, rng)
            elif name == "gorse":
                gorse(c, x, z, rng)
            elif name == "lamppost" and c.flat(x, z, 1, 1):
                lamppost(c, x, z, rng)
            elif name == "bench" and c.flat(x, z, 2, 0):
                bench(c, x, z, rng)
            elif name == "hedge" and c.flat(x, z, 3, 1):
                hedge(c, x, z, rng)
            elif name == "flowerbed" and c.flat(x, z, 4, 1):
                flowerbed(c, x, z, rng)
            elif name == "obelisk" and c.flat(x, z, 2, 0):
                obelisk(c, x, z, rng)
            elif name == "topiary" and c.flat(x, z, 2, 1):
                topiary(c, x, z, rng)
            elif name == "pumpkin_patch" and c.flat(x, z, 5, 2):
                pumpkin_patch(c, x, z, rng)
            else:
                ok = False
            if ok:
                c.count[name] = c.count.get(name, 0) + 1
    log("decors : " + ", ".join(f"{k} {v}" for k, v in sorted(c.count.items())) + f" (total {sum(c.count.values())})")


def webs(w, log=print):
    """Toiles d'araignee dans la Foret Interdite, par nids, accrochees aux troncs et aux feuillages."""
    G, h = w.G, w.height.astype(np.int32)
    names = w.sch.names
    woody = np.zeros(len(names), bool)
    for i, n in enumerate(names):
        base = n.split(":", 1)[-1].split("[", 1)[0]
        if base.endswith("_log") or base.endswith("_leaves") or base.endswith("_wood"):
            woody[i] = True
    forest = (w.biome_full == B_FORET) & (w.fields["r"] < 520)
    nest = fbm2(w.X, w.Z, 34, 3, 97) > 0.63
    zone = forest & nest
    if not zone.any():
        return
    WEB = w.pid("cobweb")
    xi_, zi_ = w.X.astype(np.int64), w.Z.astype(np.int64)
    total = 0
    y0, y1 = int(h[zone].min()) + 1, int(h[zone].max()) + 14
    for y in range(y0, min(y1, 140)):
        layer = G[y]
        wd = woody[layer]
        near = np.zeros_like(wd)
        near[1:] |= wd[:-1]
        near[:-1] |= wd[1:]
        near[:, 1:] |= wd[:, :-1]
        near[:, :-1] |= wd[:, 1:]
        near |= woody[G[y + 1]]
        m = zone & (layer == 0) & near & (y > h) & (y <= h + 13) & (rnd(xi_, y, zi_, 98) < 0.12)
        layer[m] = WEB
        total += int(m.sum())
    log(f"toiles d'araignee : {total}")


def connect(w, log=print):
    """Raccorde barrieres, murets, vitres et barreaux poses sans proprietes a leurs voisins."""
    G = w.G
    names = list(w.sch.names)
    n = len(names)
    solid = np.zeros(n, bool)
    fam = {"fence": np.zeros(n, bool), "wall": np.zeros(n, bool), "pane": np.zeros(n, bool)}
    todo = {}
    for i, nm in enumerate(names):
        base = nm.split(":", 1)[-1].split("[", 1)[0]
        kind = None
        if base.endswith("_fence"):
            kind = "fence"
        elif base.endswith("glass_pane") or base == "iron_bars":
            kind = "pane"
        elif base.endswith("_wall") and not any(k in base for k in ("banner", "sign", "torch", "skull", "head", "fan")):
            kind = "wall"
        if kind:
            fam[kind][i] = True
        if base in ("air", "water", "lava", "cave_air"):
            continue
        e = blockcolors.info(nm)
        if not e.get("inv") and not e.get("plant") and e.get("box") is None and e.get("a", 1.0) >= 0.99                 and not base.endswith("_leaves") and kind is None:
            solid[i] = True
        props = nm.partition("[")[2].rstrip("]")
        if kind and props in ("", "waterlogged=true"):
            todo[i] = (base, props == "waterlogged=true", kind)
    if not todo:
        return
    ids = np.array(list(todo), np.uint16)
    total = 0
    for y in range(1, HEIGHT - 1):
        layer = G[y]
        m = np.isin(layer, ids)
        if not m.any():
            continue
        zs, xs = np.nonzero(m)
        sol = solid[layer]
        fams = {k: v[layer] for k, v in fam.items()}
        above = G[y + 1]
        new = layer.copy()
        for z, x in zip(zs, xs):
            base, wl, kind = todo[int(layer[z, x])]
            f = fams[kind]
            con = {}
            for d, (dx, dz) in DIRS.items():
                zz, xx = z + dz, x + dx
                con[d] = bool(0 <= zz < SIZE and 0 <= xx < SIZE and (f[zz, xx] or sol[zz, xx]))
            wls = "true" if wl else "false"
            if kind in ("fence", "pane"):
                st = (f"minecraft:{base}[east={str(con['east']).lower()},north={str(con['north']).lower()},"
                      f"south={str(con['south']).lower()},waterlogged={wls},west={str(con['west']).lower()}]")
            else:
                line = (con["north"] and con["south"] and not con["east"] and not con["west"]) or                        (con["east"] and con["west"] and not con["north"] and not con["south"])
                up = "false" if (line and int(above[z, x]) == 0) else "true"
                v = {d: ("low" if con[d] else "none") for d in con}
                st = (f"minecraft:{base}[east={v['east']},north={v['north']},south={v['south']},up={up},"
                      f"waterlogged={wls},west={v['west']}]")
            new[z, x] = w.pid(st)
            total += 1
        G[y] = new
    log(f"barrieres, murets et vitres raccordes : {total}")


LIGHTS = {"lantern": 15, "sea_lantern": 15, "glowstone": 15, "jack_o_lantern": 15, "shroomlight": 15, "light": 15,
          "verdant_froglight": 15, "pearlescent_froglight": 15, "ochre_froglight": 15, "torch": 14, "wall_torch": 14,
          "end_rod": 14, "campfire": 15}


def fondre(w, log=print, y_max=HEIGHT):
    """Retire les couches de neige (et la glace fondante) qui fondraient pres d'une lumiere >= 12."""
    G = w.G[:y_max]
    names = w.sch.names
    level = np.zeros(len(names), np.int8)
    melt = np.zeros(len(names), bool)
    for i, nm in enumerate(names):
        base = nm.split(":", 1)[-1].split("[", 1)[0]
        if base in LIGHTS and not (base == "campfire" and "lit=false" in nm):
            level[i] = LIGHTS[base]
        if base in ("snow", "ice", "frosted_ice"):
            melt[i] = True
    src_ids = np.nonzero(level >= 12)[0]
    melt_ids = np.nonzero(melt)[0]
    if not len(src_ids) or not len(melt_ids):
        return
    ys, zs, xs = np.nonzero(np.isin(G, src_ids))
    removed = 0
    for y, z, x in zip(ys, zs, xs):
        r = int(level[G[y, z, x]]) - 12
        y0, y1 = max(0, y - r), min(G.shape[0], y + r + 1)
        z0, z1 = max(0, z - r), min(SIZE, z + r + 1)
        x0, x1 = max(0, x - r), min(SIZE, x + r + 1)
        sub = G[y0:y1, z0:z1, x0:x1]
        m = np.isin(sub, melt_ids)
        if not m.any():
            continue
        yy, zz, xx = np.nonzero(m)
        near = (np.abs(yy + y0 - y) + np.abs(zz + z0 - z) + np.abs(xx + x0 - x)) <= r
        sub[yy[near], zz[near], xx[near]] = 0
        removed += int(near.sum())
    log(f"neige retiree pres des lumieres : {removed} (sur {len(ys)} sources)")
