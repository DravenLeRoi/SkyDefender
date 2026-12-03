"""
Vegetation de la map SkyDefender : arbres par biome, plantes au sol, plantes d'eau.

Les feuilles sont posees sans proprietes puis `fix_leaves` leur donne la bonne `distance` au tronc :
elles restent stables, et tombent normalement quand un joueur abat l'arbre (les feuilles trop loin
d'un tronc sont `persistent=true`).
"""
from __future__ import annotations

import math
import random

import numpy as np

from sd_common import (B_FORET, B_LAC, B_LANDE, B_MARAIS, B_MONT, B_PARC, HALF, HEIGHT, SIZE, WATER_Y,
                       fbm2, noise2, rnd)


# ---------------------------------------------------------------------- primitives rapides
class Pen:
    def __init__(self, w):
        self.w, self.G = w, w.G

    def put(self, x, y, z, pid, replace=False):
        zi, xi = int(z) + HALF, int(x) + HALF
        if 0 <= zi < SIZE and 0 <= xi < SIZE and 0 <= y < HEIGHT:
            if replace or self.G[y, zi, xi] == 0:
                self.G[y, zi, xi] = pid

    def get(self, x, y, z):
        zi, xi = int(z) + HALF, int(x) + HALF
        if 0 <= zi < SIZE and 0 <= xi < SIZE and 0 <= y < HEIGHT:
            return int(self.G[y, zi, xi])
        return 0

    def blob(self, cx, cy, cz, rx, ry, rz, pid, rng, density=0.92, replace=False, only=None):
        """Ellipsoide irregulier (seulement dans l'air sauf replace)."""
        x0, x1 = int(math.floor(cx - rx)), int(math.ceil(cx + rx))
        y0, y1 = max(0, int(math.floor(cy - ry))), min(HEIGHT - 1, int(math.ceil(cy + ry)))
        z0, z1 = int(math.floor(cz - rz)), int(math.ceil(cz + rz))
        xi0, xi1 = max(0, x0 + HALF), min(SIZE - 1, x1 + HALF)
        zi0, zi1 = max(0, z0 + HALF), min(SIZE - 1, z1 + HALF)
        if xi0 > xi1 or zi0 > zi1 or y0 > y1:
            return
        ys, zs, xs = np.mgrid[y0:y1 + 1, zi0:zi1 + 1, xi0:xi1 + 1]
        d = ((xs - HALF - cx) / rx) ** 2 + ((ys - cy) / ry) ** 2 + ((zs - HALF - cz) / rz) ** 2
        m = d <= 1.0
        if density < 1:
            edge = d > 0.55
            noise = np.random.default_rng(rng.randrange(1 << 30)).random(d.shape)
            m &= ~(edge & (noise > density))
        sub = self.G[y0:y1 + 1, zi0:zi1 + 1, xi0:xi1 + 1]
        if only is not None:
            m &= np.isin(sub, only)
        elif not replace:
            m &= sub == 0
        sub[m] = pid

    def seg(self, p0, p1, r0, r1, pid, replace=True):
        """Branche / tronc : boules le long d'un segment."""
        n = max(1, int(max(abs(p1[i] - p0[i]) for i in range(3)) * 1.4))
        for i in range(n + 1):
            t = i / n
            x, y, z = (p0[k] + (p1[k] - p0[k]) * t for k in range(3))
            r = r0 + (r1 - r0) * t
            if r <= 0.6:
                self.put(round(x), round(y), round(z), pid, replace)
            else:
                ri = int(math.ceil(r))
                for dx in range(-ri, ri + 1):
                    for dz in range(-ri, ri + 1):
                        for dy in range(-ri, ri + 1):
                            if dx * dx + dy * dy + dz * dz <= r * r:
                                self.put(round(x) + dx, round(y) + dy, round(z) + dz, pid, replace)


def _log(kind, axis="y"):
    return f"minecraft:{kind}_log[axis={axis}]"


def _axis(p0, p1):
    d = [abs(p1[i] - p0[i]) for i in range(3)]
    return "xyz"[d.index(max(d))]


# ---------------------------------------------------------------------- arbres
def giant_dark_oak(pen, x, z, y, rng, kind="dark_oak"):
    w = pen.w
    LOG, LEAF = w.pid(_log(kind)), w.pid(f"minecraft:{kind}_leaves")
    WOOD = w.pid(f"minecraft:{kind}_wood")
    hgt = rng.randint(17, 27)
    rad = rng.choice((1.6, 1.6, 2.1, 2.6))
    # racines
    for i in range(rng.randint(4, 7)):
        a = rng.uniform(0, 2 * math.pi)
        ln = rng.uniform(3.5, 7.5)
        pen.seg((x, y + rng.randint(2, 4), z), (x + math.cos(a) * ln, y - 2, z + math.sin(a) * ln), rad * 0.8, 0.7, WOOD)
    # tronc legerement tordu
    lean = (rng.uniform(-2.5, 2.5), rng.uniform(-2.5, 2.5))
    top = (x + lean[0], y + hgt, z + lean[1])
    pen.seg((x, y - 2, z), (x + lean[0] * 0.4, y + hgt * 0.5, z + lean[1] * 0.4), rad, rad * 0.8, LOG)
    pen.seg((x + lean[0] * 0.4, y + hgt * 0.5, z + lean[1] * 0.4), top, rad * 0.8, max(0.7, rad * 0.5), LOG)
    # branches et houppiers
    crowns = [(top[0], top[1] + 1, top[2], rng.uniform(5, 7.5))]
    for i in range(rng.randint(3, 6)):
        a = rng.uniform(0, 2 * math.pi)
        t = rng.uniform(0.5, 0.9)
        base = (x + lean[0] * t, y + hgt * t, z + lean[1] * t)
        ln = rng.uniform(5, 10)
        end = (base[0] + math.cos(a) * ln, base[1] + rng.uniform(1.5, 6), base[2] + math.sin(a) * ln)
        pen.seg(base, end, max(0.8, rad * 0.55), 0.6, w.pid(_log(kind, _axis(base, end))))
        crowns.append((end[0], end[1] + 1, end[2], rng.uniform(4, 6.5)))
    for (cx, cy, cz, r) in crowns:
        pen.blob(cx, cy, cz, r, r * 0.55, r, LEAF, rng, 0.78)
        pen.blob(cx + rng.uniform(-2, 2), cy + 1.5, cz + rng.uniform(-2, 2), r * 0.6, r * 0.4, r * 0.6, LEAF, rng, 0.8)


def dark_oak(pen, x, z, y, rng, kind="dark_oak"):
    w = pen.w
    LOG, LEAF = w.pid(_log(kind)), w.pid(f"minecraft:{kind}_leaves")
    hgt = rng.randint(7, 12)
    for dx in (0, 1):
        for dz in (0, 1):
            for yy in range(y - 1, y + hgt + 1):
                pen.put(x + dx, yy, z + dz, LOG, True)
    for i in range(rng.randint(2, 4)):
        a = rng.uniform(0, 2 * math.pi)
        base = (x + 0.5, y + hgt * rng.uniform(0.6, 0.95), z + 0.5)
        end = (base[0] + math.cos(a) * rng.uniform(3, 5), base[1] + rng.uniform(1, 3), base[2] + math.sin(a) * rng.uniform(3, 5))
        pen.seg(base, end, 0.6, 0.5, w.pid(_log(kind, _axis(base, end))))
        pen.blob(end[0], end[1] + 1, end[2], 3.6, 2.2, 3.6, LEAF, rng, 0.8)
    pen.blob(x + 0.5, y + hgt + 1, z + 0.5, 4.6, 2.8, 4.6, LEAF, rng, 0.8)


def oak(pen, x, z, y, rng, kind="oak"):
    w = pen.w
    LOG, LEAF = w.pid(_log(kind)), w.pid(f"minecraft:{kind}_leaves")
    hgt = rng.randint(5, 9)
    for yy in range(y, y + hgt + 1):
        pen.put(x, yy, z, LOG, True)
    r = rng.uniform(3.0, 4.4)
    pen.blob(x, y + hgt + 0.5, z, r, r * 0.7, r, LEAF, rng, 0.78)
    if hgt >= 7:
        a = rng.uniform(0, 2 * math.pi)
        end = (x + math.cos(a) * 3, y + hgt - 2, z + math.sin(a) * 3)
        pen.seg((x, y + hgt - 4, z), end, 0.5, 0.5, w.pid(_log(kind, _axis((x, 0, z), end))))
        pen.blob(end[0], end[1] + 1, end[2], 2.6, 1.8, 2.6, LEAF, rng, 0.8)


def birch(pen, x, z, y, rng):
    w = pen.w
    LOG, LEAF = w.pid(_log("birch")), w.pid("minecraft:birch_leaves")
    hgt = rng.randint(6, 10)
    for yy in range(y, y + hgt + 1):
        pen.put(x, yy, z, LOG, True)
    pen.blob(x, y + hgt, z, 2.6, 2.8, 2.6, LEAF, rng, 0.75)


def spruce(pen, x, z, y, rng, snowy=False):
    w = pen.w
    LOG, LEAF = w.pid(_log("spruce")), w.pid("minecraft:spruce_leaves")
    SNOW = w.pid("minecraft:snow[layers=1]")
    hgt = rng.randint(9, 21)
    big = hgt > 15
    for yy in range(y - 1, y + hgt):
        pen.put(x, yy, z, LOG, True)
        if big and yy < y + hgt * 0.5:
            pen.put(x + 1, yy, z, LOG, True)
            pen.put(x, yy, z + 1, LOG, True)
            pen.put(x + 1, yy, z + 1, LOG, True)
    off = 0.5 if big else 0.0
    start = y + rng.randint(2, 4)
    span = y + hgt + 1 - start
    rmax = 2.6 + hgt * 0.17
    G = pen.G
    for yy in range(start, y + hgt + 2):
        t = (yy - start) / span
        r = rmax * (1 - t) * (1.0 if (yy - start) % 3 != 2 else 0.55) + 0.6
        ri = int(math.ceil(r))
        for dx in range(-ri, ri + 2):
            for dz in range(-ri, ri + 2):
                if (dx - off) ** 2 + (dz - off) ** 2 <= r * r and (r < 1.5 or rng.random() < 0.93):
                    pen.put(x + dx, yy, z + dz, LEAF)
    pen.put(x, y + hgt + 2, z, LEAF)
    if snowy:
        ri = int(rmax) + 2
        for dx in range(-ri, ri + 2):
            for dz in range(-ri, ri + 2):
                zi, xi = z + dz + HALF, x + dx + HALF
                if not (0 <= zi < SIZE and 0 <= xi < SIZE):
                    continue
                colv = G[y:y + hgt + 4, zi, xi]
                nz = np.nonzero(colv == LEAF)[0]
                if len(nz) and rng.random() < 0.8:
                    ty = y + int(nz[-1]) + 1
                    if G[ty, zi, xi] == 0:
                        G[ty, zi, xi] = SNOW


def willow(pen, x, z, y, rng):
    """Saule du marais : tronc penche, houppier plat, rideaux de feuilles qui tombent."""
    w = pen.w
    LOG, LEAF = w.pid(_log("mangrove")), w.pid("minecraft:mangrove_leaves")
    ROOT = w.pid("minecraft:mangrove_roots[waterlogged=false]")
    hgt = rng.randint(6, 10)
    lean = (rng.uniform(-3, 3), rng.uniform(-3, 3))
    top = (x + lean[0], y + hgt, z + lean[1])
    for i in range(rng.randint(3, 5)):
        a = rng.uniform(0, 2 * math.pi)
        pen.seg((x, y + 2, z), (x + math.cos(a) * 2.5, y - 2, z + math.sin(a) * 2.5), 0.5, 0.5, ROOT, replace=False)
    pen.seg((x, y - 1, z), top, 1.0, 0.7, LOG)
    r = rng.uniform(4.5, 6.5)
    pen.blob(top[0], top[1] + 1, top[2], r, 2.2, r, LEAF, rng, 0.8)
    G = pen.G
    for i in range(int(r * 9)):
        a = rng.uniform(0, 2 * math.pi)
        d = rng.uniform(r * 0.55, r * 0.98)
        cx, cz = round(top[0] + math.cos(a) * d), round(top[2] + math.sin(a) * d)
        yy = int(top[1])
        ln = rng.randint(2, hgt - 2)
        for k in range(ln):
            if pen.get(cx, yy - k, cz) != 0:
                if k > 0:
                    break
                continue
            pen.put(cx, yy - k, cz, LEAF)


def dead_tree(pen, x, z, y, rng, kind="spruce"):
    w = pen.w
    LOG = w.pid(f"minecraft:stripped_{kind}_log[axis=y]")
    hgt = rng.randint(5, 10)
    for yy in range(y - 1, y + hgt):
        pen.put(x, yy, z, LOG, True)
    for i in range(rng.randint(2, 4)):
        a = rng.choice((0, 1, 2, 3)) * math.pi / 2
        by = y + rng.randint(hgt // 2, hgt - 1)
        ln = rng.randint(2, 4)
        end = (x + round(math.cos(a)) * ln, by + rng.randint(1, 3), z + round(math.sin(a)) * ln)
        pen.seg((x, by, z), end, 0.5, 0.5, w.pid(f"minecraft:stripped_{kind}_log[axis={_axis((x, by, z), end)}]"))


def bush(pen, x, z, y, rng, kind="oak"):
    LEAF = pen.w.pid(f"minecraft:{kind}_leaves")
    pen.put(x, y, z, pen.w.pid(_log(kind)), True)
    pen.blob(x, y + 0.6, z, rng.uniform(1.4, 2.3), 1.3, rng.uniform(1.4, 2.3), LEAF, rng, 0.75)


def boulder(pen, x, z, y, rng, mossy=False):
    w = pen.w
    ids = [w.pid("minecraft:stone"), w.pid("minecraft:andesite"), w.pid("minecraft:cobblestone")]
    if mossy:
        ids += [w.pid("minecraft:mossy_cobblestone")] * 2
    r = rng.uniform(1.5, 3.4)
    for k in range(rng.randint(1, 3)):
        pen.blob(x + rng.uniform(-1.5, 1.5), y + rng.uniform(-0.5, 0.8), z + rng.uniform(-1.5, 1.5),
                 r, r * rng.uniform(0.6, 0.9), r * rng.uniform(0.7, 1.1), rng.choice(ids), rng, 1.0)


# ---------------------------------------------------------------------- repartition
def trees(w, log=print):
    pen = Pen(w)
    G, h, F = w.G, w.height.astype(np.int32), w.fields
    b = w.biome_full
    slope = F["slope"]
    X, Z = w.X, w.Z
    dens = fbm2(X, Z, 46, 3, 70)
    zone = fbm2(X, Z, 120, 3, 71)          # grandes zones de peuplement dans chaque biome
    count = {}
    blocked = w.reserved | w.cave_open
    SNOW = w.pid("minecraft:snow_block")
    cell = 5
    order = [(gx, gz) for gz in range(-HALF // cell, HALF // cell) for gx in range(-HALF // cell, HALF // cell)]
    for gx, gz in order:
        rng = random.Random(hash((gx, gz, 4242)) & 0xFFFFFFF)
        x = gx * cell + rng.randrange(cell)
        z = gz * cell + rng.randrange(cell)
        zi, xi = z + HALF, x + HALF
        if not (6 <= zi < SIZE - 6 and 6 <= xi < SIZE - 6) or blocked[zi, xi]:
            continue
        y = int(h[zi, xi])
        bio = int(b[zi, xi])
        d = float(dens[zi, xi])
        zn = float(zone[zi, xi])
        sl = float(slope[zi, xi])
        r = math.hypot(x, z)
        ground = int(G[y, zi, xi])
        if ground == 0 or sl > 2.6:
            continue
        u = rng.random()
        kind = None
        outer = float(F["outer"][zi, xi])
        if y < WATER_Y:
            if bio == B_MARAIS and y >= WATER_Y - 2 and u < 0.10:
                kind = "willow"
        elif outer > 0.5 and bio != B_MONT:
            # collines hors bordure : foret de decor
            if y < 150 and u < (0.34 if bio == B_FORET else 0.14):
                kind = "spruce" if (bio != B_FORET or y > 118) else rng.choice(("dark_oak", "spruce", "giant"))
        elif bio == B_FORET:
            if zn < 0.37:                              # clairiere
                if u < 0.03:
                    kind = rng.choice(("oak", "birch", "dark_oak"))
                elif u < 0.09:
                    kind = "bush_dark"
                elif u > 0.975:
                    kind = "boulder_mossy"
            elif zn > 0.64:                            # bois mort, territoire des araignees
                if u < 0.16:
                    kind = "giant"
                elif u < 0.42:
                    kind = "dead"
                elif u < 0.56:
                    kind = "dark_oak"
                elif u < 0.62:
                    kind = "boulder_mossy"
            elif r > 330 and zn > 0.5:                 # pinede sombre du fond de la foret
                if u < 0.5:
                    kind = "spruce"
                elif u < 0.6:
                    kind = "giant"
            elif u < 0.13 + 0.12 * d:
                kind = "giant"
            elif u < 0.48 + 0.2 * d:
                kind = "dark_oak"
            elif u < 0.52 + 0.2 * d:
                kind = "dead"
            elif u < 0.6 + 0.2 * d:
                kind = "boulder_mossy" if rng.random() < 0.3 else "bush_dark"
        elif bio == B_MONT:
            snowy = ground == SNOW
            if y < 128 and u < (0.07 + 0.34 * max(0.0, d - 0.42) * 2.2):
                kind = "spruce_snowy" if snowy or y > 86 else "spruce"
            elif u > 0.975:
                kind = "boulder"
        elif bio == B_PARC:
            if r > 22 and u < 0.035 + 0.1 * max(0.0, d - 0.5):
                kind = "oak"
            elif u > 0.985:
                kind = "bush"
        elif bio == B_MARAIS:
            if zn > 0.62:                              # tourbiere ouverte
                if u < 0.04:
                    kind = "dead_marsh"
                elif u > 0.96:
                    kind = "bush"
            elif u < 0.12 + 0.1 * d:
                kind = "willow"
            elif u < 0.17 + 0.1 * d:
                kind = "dead_marsh"
            elif u > 0.97:
                kind = "bush"
        elif bio == B_LANDE:
            if zn > 0.66 and u < 0.22:                 # boqueteau de bouleaux
                kind = rng.choice(("birch", "birch", "birch", "oak"))
            elif u < 0.012 + 0.07 * max(0.0, d - 0.55) * 3:
                kind = rng.choice(("birch", "dead", "dead", "oak"))
            elif u < 0.05:
                kind = "bush"
            elif u > 0.955:
                kind = "boulder"
        elif bio == B_LAC:
            if y >= WATER_Y and u < 0.2:
                kind = rng.choice(("willow", "dead_marsh"))
        if kind is None:
            continue
        count[kind] = count.get(kind, 0) + 1
        gy = y + 1
        if kind == "giant":
            giant_dark_oak(pen, x, z, gy, rng)
        elif kind == "dark_oak":
            dark_oak(pen, x, z, gy, rng)
        elif kind == "oak":
            oak(pen, x, z, gy, rng)
        elif kind == "birch":
            birch(pen, x, z, gy, rng)
        elif kind == "spruce":
            spruce(pen, x, z, gy, rng)
        elif kind == "spruce_snowy":
            spruce(pen, x, z, gy, rng, snowy=True)
        elif kind == "willow":
            willow(pen, x, z, max(gy, WATER_Y - 1), rng)
        elif kind == "dead":
            dead_tree(pen, x, z, gy, rng, rng.choice(("spruce", "dark_oak")))
        elif kind == "dead_marsh":
            dead_tree(pen, x, z, gy, rng, "mangrove")
        elif kind == "bush":
            bush(pen, x, z, gy, rng)
        elif kind == "bush_dark":
            bush(pen, x, z, gy, rng, "dark_oak")
        elif kind == "boulder":
            boulder(pen, x, z, gy, rng)
        elif kind == "boulder_mossy":
            boulder(pen, x, z, gy, rng, mossy=True)
    log("arbres : " + ", ".join(f"{k} {v}" for k, v in sorted(count.items())))


def plants(w, log=print):
    """Herbes, fleurs, plantes d'eau. Tout est pose sur le bloc de surface reel."""
    G, F = w.G, w.fields
    p = w.pid
    X, Z = w.X, w.Z
    xi_, zi_ = X.astype(np.int64), Z.astype(np.int64)
    b = w.biome_full
    names = w.sch.names
    zz, xx = np.indices((SIZE, SIZE))
    h = w.height.astype(np.int32)
    top = G[h, zz, xx]
    above = G[np.minimum(h + 1, HEIGHT - 1), zz, xx]
    free = (above == 0) & ~w.reserved
    u = rnd(xi_, 1, zi_, 80)
    v = rnd(xi_, 2, zi_, 81)
    patch = fbm2(X, Z, 12, 3, 82)
    soil = np.isin(top, w.pids(["grass_block", "podzol", "moss_block", "coarse_dirt", "rooted_dirt", "dirt", "mud"]))
    grassy = np.isin(top, w.pids(["grass_block", "moss_block", "podzol"]))

    def place(mask, name, upper=None):
        m = mask & free
        G[(h + 1)[m], zz[m], xx[m]] = p(name)
        if upper:
            m2 = m & (G[np.minimum(h + 2, HEIGHT - 1), zz, xx] == 0)
            G[(h + 2)[m2], zz[m2], xx[m2]] = p(upper)
            bad = m & ~m2
            G[(h + 1)[bad], zz[bad], xx[bad]] = 0
        free[m] = False

    park, forest, moor, marsh, mont = (b == B_PARC), (b == B_FORET), (b == B_LANDE), (b == B_MARAIS), (b == B_MONT)
    dry = h >= WATER_Y
    outer_green = (F["outer"] > 0.5) & grassy
    # parc
    for i, fl in enumerate(("dandelion", "poppy", "oxeye_daisy", "cornflower", "azure_bluet")):
        place(park & grassy & dry & (u > 0.955) & ((v * 5).astype(int) == i), fl)
    place(park & grassy & dry & (u < 0.36), "short_grass")
    # foret
    place(forest & grassy & (u < 0.035), "large_fern[half=lower]", "large_fern[half=upper]")
    place(forest & grassy & (u < 0.22), "fern")
    place(forest & grassy & (u < 0.3), "short_grass")
    place(forest & (top == p("podzol")) & (u > 0.975), "brown_mushroom")
    place(forest & soil & ~grassy & (u > 0.965), "dead_bush")
    # lande : herbe rase et bruyere (allium en plaques)
    place(moor & grassy & (patch > 0.6) & (u < 0.3), "allium")
    place(moor & grassy & (u < 0.07), "fern")
    place(moor & grassy & (u < 0.4), "short_grass")
    place(moor & soil & ~grassy & (u > 0.95), "dead_bush")
    # marais
    place(marsh & grassy & dry & (u < 0.07), "tall_grass[half=lower]", "tall_grass[half=upper]")
    place(marsh & grassy & dry & (u > 0.975), "blue_orchid")
    place(marsh & grassy & dry & (u < 0.36), "short_grass")
    place(marsh & (top == p("mud")) & dry & (u > 0.96), "dead_bush")
    # montagnes sans neige et collines de decor
    place((mont | outer_green) & grassy & (u < 0.05), "fern")
    place((mont | outer_green) & grassy & (u < 0.24), "short_grass")
    # ---- eau : herbes du fond, nenuphars, algues
    WATER = p("water")
    wet = (h < WATER_Y) & (above == WATER)
    depth = WATER_Y - h
    m = wet & (depth >= 1) & (u < 0.12) & (depth <= 12)
    G[(h + 1)[m], zz[m], xx[m]] = p("seagrass")
    m2 = wet & (depth >= 3) & (u > 0.88) & (depth <= 12) & ~m
    G[(h + 1)[m2], zz[m2], xx[m2]] = p("tall_seagrass[half=lower]")
    G[(h + 2)[m2], zz[m2], xx[m2]] = p("tall_seagrass[half=upper]")
    surf = G[WATER_Y, :, :] == WATER
    pads = surf & (G[WATER_Y + 1] == 0) & (depth <= 3) & (v < 0.09) & (h < WATER_Y)
    G[WATER_Y + 1][pads] = p("lily_pad")
    # algues geantes dans les fonds moyens du lac
    kelp = wet & (b == B_LAC) & (depth >= 7) & (depth <= 20) & (patch > 0.57) & (v > 0.74) & ~m & ~m2
    ks, kx = np.nonzero(kelp)
    KP, KT = p("kelp_plant"), p("kelp[age=25]")
    for zi, xi in zip(ks, kx):
        y0 = int(h[zi, xi]) + 1
        ln = 2 + int(u[zi, xi] * (WATER_Y - y0 - 2))
        for y in range(y0, min(y0 + ln, WATER_Y - 1)):
            G[y, zi, xi] = KP
        G[min(y0 + ln, WATER_Y - 1), zi, xi] = KT
    log("plantes posees")


def fix_leaves(w, log=print, y0=60, y1=230):
    """Donne a chaque feuille sa distance au tronc (1..6) ; au-dela : persistent=true."""
    G = w.G
    names = w.sch.names
    leaf_ids = [i for i, n in enumerate(names) if n.split("[")[0].endswith("_leaves") and "[" not in n]
    if not leaf_ids:
        return
    is_log = np.zeros(len(names), bool)
    for i, n in enumerate(names):
        base = n.split(":", 1)[-1].split("[", 1)[0]
        if base.endswith("_log") or base.endswith("_wood"):
            is_log[i] = True
    sub = G[y0:y1]
    leaf = np.isin(sub, leaf_ids)
    reach = is_log[sub]
    dist = np.zeros(sub.shape, np.uint8)
    for d in range(1, 7):
        n = np.zeros_like(reach)
        n[1:] |= reach[:-1]
        n[:-1] |= reach[1:]
        n[:, 1:] |= reach[:, :-1]
        n[:, :-1] |= reach[:, 1:]
        n[:, :, 1:] |= reach[:, :, :-1]
        n[:, :, :-1] |= reach[:, :, 1:]
        new = n & leaf & (dist == 0)
        dist[new] = d
        reach = new          # on ne propage qu'a travers les feuilles
        if not new.any():
            break
    total = far = 0
    for lid in leaf_ids:
        base = names[lid]
        m = sub == lid
        if not m.any():
            continue
        total += int(m.sum())
        for d in range(1, 7):
            md = m & (dist == d)
            if md.any():
                sub[md] = w.pid(f"{base}[distance={d},persistent=false,waterlogged=false]")
        mf = m & (dist == 0)
        if mf.any():
            far += int(mf.sum())
            sub[mf] = w.pid(f"{base}[distance=7,persistent=true,waterlogged=false]")
    log(f"feuilles : {total} dont {far} persistantes (trop loin d'un tronc)")
