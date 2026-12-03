"""
Chateau des defenseurs : celui de l'utilisateur (SKY2.schem), pose au centre de la carte et JAMAIS modifie
(seuls ses minerais, enfouis dans la roche, sont regroupes en filons). Autour, decide avec lui le 2026-11-23 :

  place()     le chateau d'origine, intact
  agrandir()  base de l'ile elargie d'environ 20 blocs (sauf a l'ouest : pont et terrain de Quidditch), dessous
              dans le style de l'ile d'origine (cuvette qui s'epaissit vers l'interieur, pics coniques), trois
              iles nues au nord, a l'est et au sud, sans pont, puis minerais en filons dans toute la roche
  magie()     halos de glace, grand cercle magique, anneaux, sceaux, eclats et cristaux sous l'ile

L'ancienne version (remparts, tourelles, ilots batis, ponts, forge, mines : agrandir_v1) et le decor de Noel
(noel) restent dans ce fichier mais ne sont plus appeles.
"""
from __future__ import annotations

import math
import os

import numpy as np

import blockcolors
from batir import Chantier
from sd_common import HALF, HEIGHT, SERVER_DIR, fbm2, noise2, noise3, ridged2, rnd, smoothstep
from schemlib import Schematic

SOURCE = os.path.join(SERVER_DIR, "plugins", "WorldEdit", "schematics", "SKY2.schem")
LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources", "SKY2.schem")
SHIFT = (78, 0, -194)          # le centre de l'ile arrive en (0, 0)

# positions reperees dans le chateau (coordonnees du monde, apres decalage)
POSITIONS = {
    "island-min-y": 140,       # l'ile commence a y = 143 : en dessous, on est tombe
    "lobby": dict(x=22.5, y=192.0, z=-8.5, yaw=90, pitch=0),            # cour interieure
    "center": dict(x=0.5, y=192.0, z=0.5),
    "defender-spawn": dict(x=0.5, y=192.0, z=13.5, yaw=0, pitch=0),      # Grande Salle, face a l'estrade
    "flag": dict(x=0, y=192, z=22),                                      # fond de la Grande Salle, derriere l'estrade
    "campfire-base": dict(x=0.5, y=192.0, z=-28.5),                      # pelouse devant le chateau
    "campfire-arrival": dict(x=0.5, y=192.0, z=-26.5, yaw=0, pitch=0),
}
KEEP_CLEAR = [(22, -9), (0, 13), (0, 22), (0, -29), (0, -27)]            # jamais de decor sur ces points

CX, CZ = 14, 1                 # centre de l'ile principale
SOL = 191                      # niveau du gazon
R = 150                        # demi-cote de la zone de travail autour du chateau
MUR = [("smooth_sandstone", 4), ("sandstone", 3), ("cut_sandstone", 3)]
TOIT = [("deepslate_bricks", 3), ("tuff_bricks", 3)]
ROCHE = [("stone", 6), ("cobblestone", 3), ("andesite", 1.5)]
ILOTS_V1 = {"astronomie": (14, -96, 11), "voliere": (108, 1, 10), "serres": (14, 99, 14)}
# iles nues : centre (x, z), rayon moyen, etirement en x, graine
ILOTS = {"nord": (12, -101, 22, 1.15, 331), "est": (114, 4, 20, 0.85, 332), "sud": (17, 104, 24, 1.2, 333)}
EXT = 20                       # elargissement de la base de l'ile principale
FILONS = [("iron_ore", 0.61, 3, 9, 189), ("gold_ore", 0.21, 3, 8, 182), ("lapis_ore", 0.15, 3, 7, 184),
          ("diamond_ore", 0.037, 2, 5, 172)]      # minerai, part, taille mini / maxi, y maxi du filon
TAUX_MINERAI = 0.03            # part de la roche en minerai, comme dans l'ile d'origine


def place(w, log=print):
    src = LOCAL if os.path.isfile(LOCAL) else SOURCE
    s = Schematic.load(src)
    g = np.frombuffer(s.data, dtype=np.uint16).reshape(s.H, s.L, s.W)
    remap = np.array([w.pid(n) for n in s.names], np.uint16)
    dx, dy, dz = SHIFT
    x0, y0, z0 = s.mx + dx + HALF, s.my + dy, s.mz + dz + HALF
    dest = w.G[y0:y0 + s.H, z0:z0 + s.L, x0:x0 + s.W]
    m = g != 0
    dest[m] = remap[g][m]
    for (x, y, z), v in s.block_entities.items():
        w.sch.block_entities[(x + dx, y + dy, z + dz)] = v
    for (x, y, z, eid, d) in s.entities:
        w.sch.entities.append((x + dx, y + dy, z + dz, eid, d, SHIFT))
    ys, zs, xs = np.nonzero(m)
    w.island_box = (int(xs.min()) + s.mx + dx, int(ys.min()) + s.my + dy, int(zs.min()) + s.mz + dz,
                    int(xs.max()) + s.mx + dx, int(ys.max()) + s.my + dy, int(zs.max()) + s.mz + dz)
    log(f"chateau pose : {int(m.sum())} blocs, {len(s.block_entities)} block entities, {len(s.entities)} entites, "
        f"emprise {w.island_box}")


# ====================================================================== outils
def _grid():
    zz, xx = np.mgrid[-R:R + 1, -R:R + 1]
    return zz, xx


def _dilate8(m):
    n = m.copy()
    n[1:] |= m[:-1]
    n[:-1] |= m[1:]
    n[:, 1:] |= m[:, :-1]
    n[:, :-1] |= m[:, 1:]
    n[1:, 1:] |= m[:-1, :-1]
    n[:-1, :-1] |= m[1:, 1:]
    n[1:, :-1] |= m[:-1, 1:]
    n[:-1, 1:] |= m[1:, :-1]
    return n


def _dist_out(m, steps):
    """distance (en pas de dilatation) des cases hors de m jusqu'a m ; 0 dans m, steps + 1 au-dela."""
    d = np.where(m, 0, steps + 1).astype(np.int16)
    cur = m.copy()
    for i in range(1, steps + 1):
        nxt = _dilate8(cur)
        d[nxt & ~cur] = i
        cur = nxt
    return d


def _sub(w, y0, y1):
    return w.G[y0:y1, HALF - R:HALF + R + 1, HALF - R:HALF + R + 1]


def _solid_table(w):
    names = w.sch.names
    solid = np.zeros(len(names), bool)
    for i, nm in enumerate(names):
        base = nm.split(":", 1)[-1].split("[", 1)[0]
        if base in ("air", "water", "lava", "light", "barrier"):
            continue
        e = blockcolors.info(nm)
        if not e.get("inv") and not e.get("plant") and e.get("box") is None and e.get("a", 1.0) >= 0.99 \
                and not base.endswith("_leaves") and not base.endswith("_fence") and not base.endswith("_wall") \
                and not base.endswith("glass_pane") and base != "iron_bars":
            solid[i] = True
    return solid


def _near_keep(x, z, r=3):
    return any(abs(x - kx) <= r and abs(z - kz) <= r for kx, kz in KEEP_CLEAR)


# ====================================================================== agrandissement (style de l'ile d'origine)
def _edt(m, steps=60):
    """distance (a peu pres euclidienne) de chaque case a la case la plus proche de m ; 0 dans m."""
    d = np.where(m, 0.0, 1e6).astype(np.float32)
    for _ in range(steps):
        p = np.pad(d, 1, constant_values=1e6)
        n = np.minimum.reduce([p[:-2, 1:-1] + 1, p[2:, 1:-1] + 1, p[1:-1, :-2] + 1, p[1:-1, 2:] + 1,
                               p[:-2, :-2] + 1.414, p[:-2, 2:] + 1.414, p[2:, :-2] + 1.414, p[2:, 2:] + 1.414])
        n = np.minimum(d, n)
        if np.array_equal(n, d):
            break
        d = n
    return d


def _pics(rng, ok, din, xx, zz, gap, hmin, hmax, maxi):
    """Pics coniques sous l'ile, comme ceux de l'ile d'origine : profondeur ajoutee par colonne."""
    add = np.zeros(ok.shape, np.float32)
    cand = [(int(j), int(i)) for j, i in zip(*np.nonzero(ok))]
    rng.shuffle(cand)
    pris = []
    for (j, i) in cand:
        if len(pris) >= maxi:
            break
        if any((j - a) ** 2 + (i - b) ** 2 < gap * gap for a, b in pris):
            continue
        pris.append((j, i))
        rad = min(float(din[j, i]) - 1.0, rng.uniform(6.0, 10.5))
        h = rng.uniform(hmin, hmax) * min(1.0, rad / 7.0)
        r = np.hypot(xx - xx[j, i], zz - zz[j, i])
        add = np.maximum(add, h * np.clip(1 - r / rad, 0, 1) ** 1.5)
    return add, len(pris)


def _profil(din, xx, zz, seed):
    """Epaisseur du socle selon la distance au bord, mesuree sur l'ile d'origine (3 au bord, ~20 a 13 blocs)."""
    return (2.5 + 18.5 * (1 - np.exp(-din / 8.0)) + 3.0 * (fbm2(xx, zz, 11, 2, seed) - 0.5)
            + 1.6 * (rnd(xx, 3, zz, seed + 1) - 0.5))


def _remplir(w, cols, bottom, zz, xx, seed):
    """Roche (melange de l'ile d'origine), terre et gazon dans les cases VIDES des colonnes, de bottom a SOL."""
    G = w.G
    ROCK = np.array([w.pid("stone"), w.pid("cobblestone"), w.pid("andesite")], np.uint16)
    DIRT, GRASS = w.pid("dirt"), w.pid("grass_block")
    zi0, xi0 = HALF - R, HALF - R
    terre = 2 + (rnd(xx, 5, zz, seed) < 0.45)               # 2 ou 3 couches de terre sous le gazon
    n = 0
    for y in range(141, SOL + 1):
        m = cols & (y >= bottom)
        if not m.any():
            continue
        layer = G[y, zi0:zi0 + 2 * R + 1, xi0:xi0 + 2 * R + 1]
        m = m & (layer == 0)
        if y == SOL:
            val = np.full(m.shape, GRASS, np.uint16)
        else:
            u = rnd(xx, y, zz, seed + 2)
            val = np.where(y >= SOL - terre, DIRT, ROCK[np.where(u < 0.57, 0, np.where(u < 0.86, 1, 2))]).astype(np.uint16)
        layer[m] = val[m]
        n += int(m.sum())
    return n


def agrandir(w, log=print):
    c = Chantier(w, "chateau", 0, 0, 0)
    rng = c.rng
    zz, xx = _grid()
    sub = _sub(w, 143, SOL + 1)
    solid = sub != 0
    exist = solid.any(axis=0)                               # colonnes qui ont du sol (pas les feuillages en surplomb)
    orig_bot = np.where(exist, np.argmax(solid, axis=0) + 143, SOL + 1)
    main = exist & (xx > -39)
    # ---- nouveau contour : ~20 blocs de plus, en lobes, sauf a l'ouest (pont et terrain de Quidditch)
    ang = np.arctan2(zz - CZ, xx - CX)
    dw = np.abs(ang % (2 * math.pi) - math.pi)              # ecart a la direction ouest
    ext = (EXT + 9.0 * (fbm2(xx, zz, 34, 2, 300) - 0.5) + 3.0 * (noise2(xx, zz, 9, 301) - 0.5)) * smoothstep(0.62, 1.05, dw)
    dist = _edt(main)
    ring = (~exist) & (dist <= ext) & (xx > -39)
    new = main | ring
    din = _edt(~new)                                        # distance au vide, dans l'ile agrandie
    din_main = _edt(~exist)                                 # idem dans l'ile d'origine
    ok = new & (din >= 8) & (ring | (din_main <= 5))
    pics, n_pics = _pics(rng, ok, din, xx, zz, 12, 11, 25, 40)
    thick = _profil(din, xx, zz, 302) + pics
    fade = smoothstep(0.0, 1.0, np.clip(1 - din_main / 14.0, 0, 1))      # sous l'ile d'origine : seulement le pourtour
    bottom = np.where(ring, SOL - thick, np.minimum(orig_bot, SOL - thick * fade))
    bottom = np.clip(np.round(bottom), 143, SOL - 2).astype(np.int32)
    n = _remplir(w, new, bottom, zz, xx, 303)
    log(f"base de l'ile elargie : {int(ring.sum())} colonnes neuves, {n} blocs, {n_pics} pics sous le pourtour")
    # ---- un peu d'herbe haute sur la pelouse neuve
    top = w.G[SOL + 1, HALF - R:HALF + R + 1, HALF - R:HALF + R + 1]
    herbe = ring & (top == 0) & (rnd(xx, 1, zz, 304) < 0.10)
    top[herbe] = w.pid("short_grass")

    # ---- trois iles nues, de la meme famille de formes
    iles = np.zeros(new.shape, bool)
    for name, (ix, iz, ir, etir, seed) in ILOTS.items():
        d = np.hypot((xx - ix) / etir, (zz - iz) * etir) + 13.0 * (fbm2(xx, zz, 22, 2, seed) - 0.5) \
            + 3.0 * (noise2(xx, zz, 7, seed + 10) - 0.5)
        m = (d <= ir) & ~new & ~exist
        di = _edt(~m)
        pk, k = _pics(rng, m & (di >= 7), di, xx, zz, 11, 9, 20, 5)
        th = _profil(di, xx, zz, seed + 20) + pk
        bot = np.clip(np.round(SOL - th), 143, SOL - 2).astype(np.int32)
        nb = _remplir(w, m, bot, zz, xx, seed + 30)
        iles |= m
        zs, xs = np.nonzero(m)
        log(f"ile {name} : {int(m.sum())} colonnes, {nb} blocs, {k} pics, x {xs.min() - R}..{xs.max() - R}, "
            f"z {zs.min() - R}..{zs.max() - R}, ecart a l'ile principale {float(_edt(new)[m].min()):.0f} blocs")
    filons(w, log)
    tout = new | iles | exist
    zs, xs = np.nonzero(tout)
    w.island_box = (int(xs.min()) - R, 143, int(zs.min()) - R, int(xs.max()) - R, 300, int(zs.max()) - R)
    zs, xs = np.nonzero(new)
    w.bords = {"nord": (CX, int(zs.min()) - R), "sud": (CX, int(zs.max()) - R), "est": (int(xs.max()) - R, CZ),
               "ouest": (int(xs.min()) - R, CZ)}
    w.gates = w.bords                # le plugin centre la Carte du Maraudeur sur le milieu de ces quatre points
    w.chateau_sites = {}
    return w.bords


def filons(w, log=print):
    """Minerais de toute la roche des iles (origine comprise) regroupes en filons, comme en vanilla : les
    minerais isoles redeviennent de la roche, puis des amas de 2 a 9 blocs poussent de proche en proche."""
    c = Chantier(w, "chateau-filons", 0, 0, 0)
    rng = c.rng
    Y0, Y1 = 143, 189
    ROCK = np.array([w.pid(n) for n in ("stone", "cobblestone", "andesite")], np.uint16)
    oids = {ore: w.pid(ore) for ore, *_ in FILONS}          # avant de lire la palette : pid() peut l'allonger
    sub = _sub(w, Y0, Y1 + 1)
    base = [n.split(":")[-1].split("[")[0] for n in w.sch.names]
    is_ore = np.array([b.endswith("_ore") for b in base])
    is_rock = np.array([b in ("stone", "cobblestone", "andesite") for b in base])
    old = is_ore[sub]
    n_old = int(old.sum())
    u = np.random.default_rng(305).random(n_old)
    sub[old] = ROCK[np.where(u < 0.57, 0, np.where(u < 0.86, 1, 2))]
    rock = is_rock[sub]
    cells = np.argwhere(rock)                               # (y, z, x) dans la zone
    cible = int(len(cells) * TAUX_MINERAI)
    VOIS = [(dy, dz, dx) for dy in (-1, 0, 1) for dz in (-1, 0, 1) for dx in (-1, 0, 1)
            if 1 <= abs(dy) + abs(dz) + abs(dx) <= 2]
    H, L, W = sub.shape
    pris = set()
    stats = {}
    for (ore, part, smin, smax, ymax) in FILONS:
        oid = oids[ore]
        want, done, veins, essais = int(cible * part), 0, 0, 0
        pool = cells[cells[:, 0] + Y0 <= ymax]
        while done < want and essais < 40000 and len(pool):
            essais += 1
            y, z, x = (int(v) for v in pool[rng.randrange(len(pool))])
            if (y, z, x) in pris or any((y + a, z + b, x + d) in pris for a, b, d in VOIS):
                continue                                    # pas de filon colle a un autre
            size = rng.randint(smin, smax)
            vein = [(y, z, x)]
            tries = 0
            while len(vein) < size and tries < size * 12:
                tries += 1
                by, bz, bx = vein[rng.randrange(len(vein))]
                a, b, d = VOIS[rng.randrange(len(VOIS))]
                q = (by + a, bz + b, bx + d)
                if q in vein or q in pris or not (0 <= q[0] < H and 0 <= q[1] < L and 0 <= q[2] < W) or not rock[q]:
                    continue
                vein.append(q)
            if len(vein) < smin:
                continue
            for q in vein:
                sub[q] = oid
                pris.add(q)
            done += len(vein)
            veins += 1
        stats[ore] = (veins, done)
    log(f"filons : {n_old} minerais isoles retires, roche {len(cells)} blocs, "
        + ", ".join(f"{k} {v[1]} blocs en {v[0]} filons" for k, v in stats.items()))


# ====================================================================== ancien agrandissement (plus appele)
def agrandir_v1(w, log=print):
    c = Chantier(w, "chateau", 0, 0, 0)
    rng = c.rng
    zz, xx = _grid()
    sub = _sub(w, 150, 196)
    exist = (sub != 0).any(axis=0)
    main = exist & (xx > -39)
    # ---- nouveau contour : l'ile s'elargit de ~15 blocs, sauf a l'ouest (pont et terrain de Quidditch)
    ang = np.arctan2(zz - CZ, xx - CX)
    dw = np.abs((ang - math.pi + math.pi) % (2 * math.pi) - math.pi)          # ecart a la direction ouest
    ext = 15.5 * smoothstep(0.62, 1.05, dw) + 3.0 * (noise2(xx, zz, 14, 300) - 0.5)
    dist = _dist_out(main, 20)
    ring = (~exist) & (dist <= ext) & (dist >= 1)
    new = main | ring
    t = np.clip(dist / np.maximum(ext, 1.0), 0, 1)
    thick = 5 + 17 * np.sin(np.pi * t) ** 0.7 + 6 * (fbm2(xx, zz, 16, 3, 301) - 0.5) + 11 * ridged2(xx, zz, 9, 2, 302) ** 4
    bottom = np.clip(np.round(SOL - thick), 146, SOL - 3).astype(np.int32)
    G = w.G
    ROCK = np.array([w.pid("stone"), w.pid("cobblestone"), w.pid("andesite")], np.uint16)
    ORES = [("iron_ore", 0.30), ("coal_ore", 0.22), ("copper_ore", 0.12), ("gold_ore", 0.11), ("lapis_ore", 0.09),
            ("redstone_ore", 0.08), ("diamond_ore", 0.05), ("emerald_ore", 0.03)]
    ore_ids = np.array([w.pid(n) for n, _ in ORES], np.uint16)
    ore_cum = np.cumsum([p for _, p in ORES])
    DIRT, GRASS = w.pid("dirt"), w.pid("grass_block")
    n_ore = 0
    zi0, xi0 = HALF - R, HALF - R
    for y in range(146, SOL + 1):
        m = ring & (y >= bottom)
        if not m.any():
            continue
        layer = G[y, zi0:zi0 + 2 * R + 1, xi0:xi0 + 2 * R + 1]
        m &= layer == 0
        if y == SOL:
            val = np.full(m.shape, GRASS, np.uint16)
        elif y >= SOL - 2:
            val = np.full(m.shape, DIRT, np.uint16)
        else:
            n = noise3(xx, np.float32(y), zz, 7, 303, yscale=6)
            val = ROCK[np.where(n > 0.66, 1, np.where(n < 0.3, 2, 0))]
            vein = noise3(xx, np.float32(y), zz, 4.5, 304, yscale=4) > 0.83          # filons
            kind = rnd(xx // 3, y // 3, zz // 3, 305)
            oid = ore_ids[np.minimum(np.searchsorted(ore_cum, kind), len(ore_ids) - 1)]
            val = np.where(vein, oid, val)
            n_ore += int((vein & m).sum())
        layer[m] = val[m]
    log(f"socle elargi : {int(ring.sum())} colonnes, {n_ore} blocs de minerai")

    # ---- ilots satellites
    for name, (ix, iz, ir) in ILOTS_V1.items():
        _ilot(c, ix, iz, ir)

    # ---- rempart : 4 cases en retrait du bord, chemin de ronde a l'interieur
    inner = _dist_out(~new, 9)                       # distance au vide, dans l'ile
    wall = new & (inner == 4)
    walk = new & ((inner == 5) | (inner == 6))
    top = _top(w)
    wall &= xx > -34
    walk &= top <= SOL + 1
    VEG = ("air", "light", "short_grass", "tall_grass", "fern", "wildflowers", "blue_orchid", "dandelion", "poppy",
           "pink_petals", "leaf_litter", "bush", "firefly_bush")

    def vegetal(x, z):
        """vrai si la colonne ne porte que de la vegetation au-dessus du gazon (on peut y batir le rempart)."""
        for y in range(SOL + 1, 206):
            b = c.get(x, y, z).split(":")[-1].split("[")[0]
            if not (b in VEG or b.endswith("_leaves") or b.endswith("_log") or b.endswith("_wood") or b.endswith("_sapling")
                    or "flower" in b or "tulip" in b or b.endswith("_bush")):
                return False
        return True

    zs, xs = np.nonzero(wall)
    for z_, x_ in zip(zs, xs):
        x, z = int(x_) - R, int(z_) - R
        if not vegetal(x, z):
            wall[z_, x_] = False
            continue
        c.clear(x, SOL + 1, z, x, 204, z)
        c.box(x, SOL + 1, z, x, 197, z, MUR)
        if (x + z) % 2 == 0:
            c.set(x, 198, z, MUR)
    zs, xs = np.nonzero(walk)
    for z_, x_ in zip(zs, xs):
        x, z = int(x_) - R, int(z_) - R
        if c.is_air(x, 195, z):
            c.set(x, 195, z, "smooth_sandstone_slab[type=top]")
            if inner[z_, x_] == 6 and (x * 7 + z * 13) % 11 == 0:
                for k in (192, 193, 194):
                    c.set(x, k, z, "sandstone_wall", only_air=True)
    wall_pts = [(int(x_) - R, int(z_) - R) for z_, x_ in zip(*np.nonzero(wall))]

    def nearest(tx, tz):
        return min(wall_pts, key=lambda p: (p[0] - tx) ** 2 + (p[1] - tz) ** 2)

    # ---- portes : nord (Astronomie), est (voliere), sud (serres), ouest (pont du Quidditch)
    def extreme(axis, value, pick, default):
        line = [p for p in wall_pts if p[axis] == value]
        return pick(line, key=lambda p: p[1 - axis]) if line else default

    gates = {"nord": extreme(0, CX, min, nearest(CX, -200)), "sud": extreme(0, CX, max, nearest(CX, 200)),
             "est": extreme(1, CZ, max, nearest(200, CZ)), "ouest": extreme(1, 3, min, None)}
    for name, p in gates.items():
        if p is None:
            continue
        gx, gz = p
        ns = name in ("nord", "sud")                 # la porte traverse le mur selon z (nord/sud) ou x
        for a in range(-4, 5):
            for b in range(-1, 2):
                x, z = (gx + a, gz + b) if ns else (gx + b, gz + a)
                c.clear(x, SOL + 1, z, x, 206, z)
                if abs(a) >= 2:
                    c.box(x, SOL + 1, z, x, 201, z, MUR)
                else:
                    c.box(x, 196, z, x, 201, z, MUR)
                if (a + b) % 2 == 0 and abs(b) == 1:
                    c.set(x, 202, z, MUR)
                c.set(x, SOL, z, "polished_andesite")
        for a in (-1, 0, 1):                         # herse relevee
            x, z = (gx + a, gz) if ns else (gx, gz + a)
            c.set(x, 195, z, "iron_bars")
        for a in range(-4, 5):                       # le chemin de ronde traverse le corps de garde
            x, z = (gx + a, gz) if ns else (gx, gz + a)
            c.clear(x, 196, z, x, 197, z)
        for a in (-2, 2):
            for b in (-2, 2):
                x, z = (gx + a, gz + b) if ns else (gx + b, gz + a)
                c.set(x, 194, z, "lantern[hanging=true]", only_air=True)
                c.set(x, 195, z, "smooth_sandstone_slab[type=top]", only_air=True)
    # ---- tourelles sur le rempart
    used = [p for p in gates.values() if p]
    towers = []
    for k in range(12):
        a = k * 2 * math.pi / 12 + 0.26
        p = nearest(CX + math.cos(a) * 200, CZ + math.sin(a) * 200)
        if any(abs(p[0] - q[0]) + abs(p[1] - q[1]) < 16 for q in used + towers) or p[0] < -24:
            continue
        towers.append(p)
        _tourelle(c, p[0], p[1])
    log(f"rempart : {len(wall_pts)} blocs de long, {len(towers)} tourelles, portes {gates}")

    # ---- ponts destructibles vers les ilots
    gn, ge, gs = gates["nord"], gates["est"], gates["sud"]
    ix, iz, ir = ILOTS_V1["astronomie"]
    _pont(c, (gn[0], gn[1] - 2), (ix, iz + ir - 2), couvert=True)
    ix, iz, ir = ILOTS_V1["voliere"]
    _pont(c, (ge[0] + 2, ge[1]), (ix - ir + 2, iz))
    ix, iz, ir = ILOTS_V1["serres"]
    _pont(c, (gs[0], gs[1] + 2), (ix, iz - ir + 2))

    # ---- batiments des ilots et zones d'aide
    _astronomie(c, *ILOTS_V1["astronomie"][:2])
    _voliere(c, *ILOTS_V1["voliere"][:2])
    _serres(c, *ILOTS_V1["serres"][:2])
    lawn = new & (inner >= 8) & (top <= SOL + 1)                     # pelouse a l'ecart du rempart
    spots = _spots(lawn, ~exist)
    _amenagements(c, spots, log)
    _mines(c, ring, dist, ext, log)
    # ---- fleches rehaussees sur les grandes tours
    for (sx, sy, sz, n) in ((12, 256, -23, 9), (-9, 251, -23, 7), (0, 237, 25, 4)):
        for k in range(1, n + 1):
            c.set(sx, sy + k, sz, "tuff_brick_wall")
        c.set(sx, sy + n + 1, sz, "lightning_rod")
    w.island_box = (-62, 143, -108, 119, 300, 114)
    w.gates = gates
    return gates


def _top(w):
    """y du bloc le plus haut de chaque colonne de la zone (0 si vide), sans compter les blocs `light`."""
    sub = _sub(w, 143, HEIGHT)
    names = w.sch.names
    ignore = np.array([n.split(":")[-1].split("[")[0] in ("air", "light") for n in names])
    solid = ~ignore[sub]
    idx = sub.shape[0] - 1 - np.argmax(solid[::-1], axis=0)
    return np.where(solid.any(axis=0), idx + 143, 0)


def _ilot(c, ix, iz, ir):
    """Ilot rocheux : dessus plat en gazon a y = SOL, dessous en cone hérisse de pointes."""
    n = ir + 4
    dz, dx = np.mgrid[-n:n + 1, -n:n + 1]
    wx, wz = (dx + ix).astype(np.float32), (dz + iz).astype(np.float32)
    d = np.maximum(0.0, np.hypot(dx, dz) + (noise2(wx, wz, 6, 310) - 0.5) * 3)
    t = np.clip(d / ir, 0, 1)
    depth = (4 + (ir * 1.7) * (1 - t ** 1.6) + 9 * ridged2(wx, wz, 7, 2, 311) ** 4).astype(np.int32)
    for j in range(2 * n + 1):
        for i in range(2 * n + 1):
            if d[j, i] > ir:
                continue
            x, z = ix + int(dx[j, i]), iz + int(dz[j, i])
            for y in range(SOL - int(depth[j, i]), SOL + 1):
                if y == SOL:
                    c.set(x, y, z, "grass_block", only_air=True)
                elif y >= SOL - 2:
                    c.set(x, y, z, "dirt", only_air=True)
                else:
                    c.set(x, y, z, ROCHE, only_air=True)


def _tourelle(c, tx, tz):
    c.clear(tx - 4, SOL + 1, tz - 4, tx + 4, 214, tz + 4)
    c.cylinder(tx, tz, SOL + 1, 203, 3.4, MUR, hollow=2.4)
    c.disc(tx, SOL, tz, 3.4, "polished_andesite")
    c.disc(tx, 196, tz, 2.4, "spruce_planks")
    c.disc(tx, 203, tz, 2.4, "spruce_planks")
    for i in range(12):                                   # creneaux
        a = i * math.pi / 6
        if i % 2 == 0:
            c.set(tx + round(math.cos(a) * 3.2), 204, tz + round(math.sin(a) * 3.2), MUR)
    # echelle contre le mur, porte vers le centre de l'ile, sorties sur le chemin de ronde
    ux, uz = CX - tx, CZ - tz
    if abs(ux) >= abs(uz):
        sx, sz = (1 if ux > 0 else -1), 0
        facing_out = "west" if sx > 0 else "east"
    else:
        sx, sz = 0, (1 if uz > 0 else -1)
        facing_out = "north" if sz > 0 else "south"
    lx, lz = tx - sx * 2, tz - sz * 2                    # echelle sur la paroi exterieure
    for k in range(SOL + 1, 204):
        c.set(lx, k, lz, f"ladder[facing={ {'west': 'east', 'east': 'west', 'north': 'south', 'south': 'north'}[facing_out] }]")
    c.clear(tx + sx * 3, SOL + 1, tz + sz * 3, tx + sx * 3, SOL + 2, tz + sz * 3)     # porte basse
    px, pz = -sz, sx                                      # tangente : sorties sur le chemin de ronde
    for s in (-1, 1):
        c.clear(tx + px * 3 * s, 196, tz + pz * 3 * s, tx + px * 3 * s, 197, tz + pz * 3 * s)
    for (ax, az) in ((sx * 3, sz * 3), (-sx * 3, -sz * 3)):                           # meurtrieres
        c.set(tx + ax, 199, tz + az, "air")
    c.set(tx, 204, tz, "tuff_brick_wall")
    c.set(tx, 205, tz, "lantern[hanging=false]")


def _pont(c, a, b, couvert=False):
    """Pont de bois de 5 de large entre deux points alignes (axe x ou z), tablier a y = SOL."""
    (x0, z0), (x1, z1) = a, b
    along_z = x0 == x1
    n = abs(z1 - z0) if along_z else abs(x1 - x0)
    s = (1 if (z1 > z0 if along_z else x1 > x0) else -1)
    for i in range(n + 1):
        px, pz = (x0, z0 + s * i) if along_z else (x0 + s * i, z0)
        for wd in range(-2, 3):
            x, z = (px + wd, pz) if along_z else (px, pz + wd)
            if abs(wd) == 2:
                c.set(x, SOL, z, "spruce_log[axis=%s]" % ("z" if along_z else "x"), only_air=True)
                c.set(x, SOL + 1, z, "spruce_fence", only_air=True)
                if couvert and i % 3 == 0:
                    for k in (SOL + 2, SOL + 3, SOL + 4):
                        c.set(x, k, z, "spruce_fence", only_air=True)
                elif not couvert and i % 6 == 3:
                    c.set(x, SOL + 2, z, "spruce_fence", only_air=True)
                    c.set(x, SOL + 3, z, "lantern[hanging=false]", only_air=True)
            else:
                c.set(x, SOL, z, ["spruce_planks", "spruce_planks", "dark_oak_planks"], only_air=True)
        if couvert:
            for wd in range(-3, 4):
                x, z = (px + wd, pz) if along_z else (px, pz + wd)
                y = SOL + 5 + (3 - abs(wd)) // 1 * 0 + (3 - abs(wd))
                if wd == 0:
                    c.set(x, y - 1, z, "spruce_slab[type=bottom]", only_air=True)
                else:
                    facing = ("east" if wd < 0 else "west") if along_z else ("south" if wd < 0 else "north")
                    c.set(x, y - 1, z, f"spruce_stairs[facing={facing},half=bottom]", only_air=True)
            if i % 6 == 3:
                c.set(px, SOL + 6, pz, "lantern[hanging=true]", only_air=True)


def _astronomie(c, ix, iz):
    """Tour d'Astronomie : la plus haute du chateau, sur son piton."""
    base, top = SOL + 1, 262
    c.cylinder(ix, iz, SOL - 1, top, 6.4, MUR, hollow=5.4)
    c.disc(ix, SOL, iz, 5.5, "polished_andesite")
    for fy in range(base + 9, top + 1, 10):
        c.disc(ix, fy, iz, 5.4, "spruce_planks")
        c.set(ix, fy - 1, iz, "lantern[hanging=true]")
    for k in range(base, top + 1):                           # echelle continue, paroi nord
        c.set(ix, k, iz - 5, "ladder[facing=south]")
    for fy in range(base + 4, top - 3, 10):                  # fenetres
        for (dx, dz) in ((6, 0), (-6, 0), (0, -6), (4, 4), (-4, 4), (4, -4), (-4, -4)):
            c.set(ix + dx, fy, iz + dz, "white_stained_glass")
            c.set(ix + dx, fy + 1, iz + dz, "white_stained_glass")
    for by in range(base + 12, top, 16):                     # bandeaux de pierre sombre
        c.disc(ix, by, iz, 6.9, TOIT, hollow=6.3)
    c.clear(ix, base, iz + 6, ix, base + 1, iz + 6)          # porte vers le pont
    c.set(ix, base + 2, iz + 6, "smooth_sandstone_stairs[facing=north,half=top]")
    # plate-forme d'observation crenelee, tourelle et fleche
    c.disc(ix, top + 1, iz, 7.6, "smooth_sandstone", hollow=0)
    c.set(ix, top + 1, iz - 5, "ladder[facing=south]")
    for i in range(24):
        a = i * math.pi / 12
        px, pz = ix + round(math.cos(a) * 7.3), iz + round(math.sin(a) * 7.3)
        c.set(px, top + 2, pz, MUR)
        if i % 2 == 0:
            c.set(px, top + 3, pz, MUR)
    c.cylinder(ix + 3, iz + 3, top + 2, top + 12, 2.4, MUR, hollow=1.5)
    c.clear(ix + 1, top + 2, iz + 3, ix + 1, top + 3, iz + 3)
    tip = c.cone_roof(ix + 3, iz + 3, top + 13, 3.2, TOIT, steep=2.2, tip="tuff_brick_wall")
    c.set(ix + 3, tip + 1, iz + 3, "lightning_rod")
    # telescope
    for k, (dx, dy) in enumerate(((-3, 2), (-4, 3), (-5, 4))):
        c.set(ix + dx, top + dy, iz - 2, "polished_andesite" if k == 0 else "gold_block" if k == 2 else "smooth_quartz")
    c.set(ix - 3, top + 2, iz, "lectern[facing=east,has_book=false]")
    c.be(ix - 3, top + 2, iz, "minecraft:lectern")
    c.set(ix, top + 2, iz + 4, "lantern[hanging=false]")


def _voliere(c, ix, iz):
    base = SOL + 1
    c.cylinder(ix, iz, SOL - 1, base + 22, 5.4, MUR, hollow=4.4)
    c.disc(ix, SOL, iz, 4.5, [("hay_block[axis=y]", 1), ("spruce_planks", 3)])
    for fy in (base + 7, base + 14):
        c.disc(ix, fy, iz, 4.4, "spruce_planks", hollow=2.0)   # galeries : le centre reste ouvert
    for k in range(base, base + 22):
        c.set(ix, k, iz - 4, "ladder[facing=south]")
    for fy in range(base + 2, base + 21, 4):                   # ouvertures pour les hiboux
        for i in range(8):
            a = i * math.pi / 4 + (0.39 if (fy // 4) % 2 else 0)
            px, pz = ix + round(math.cos(a) * 5), iz + round(math.sin(a) * 5)
            if (px, pz) != (ix, iz - 5):
                c.set(px, fy, pz, "air")
                c.set(px, fy + 1, pz, "air")
    for i in range(14):                                        # perchoirs
        a = c.rng.uniform(0, 2 * math.pi)
        r = c.rng.uniform(1.5, 3.5)
        c.set(ix + round(math.cos(a) * r), base + c.rng.randint(3, 20), iz + round(math.sin(a) * r), "spruce_fence",
              only_air=True)
    c.clear(ix - 5, base, iz, ix - 5, base + 1, iz)             # porte vers le pont (ouest)
    c.disc(ix, base + 23, iz, 6.0, TOIT, hollow=4.6)
    c.cone_roof(ix, iz, base + 24, 5.6, TOIT, steep=1.5, tip="tuff_brick_wall")
    c.set(ix, base + 21, iz, "lantern[hanging=true]")
    c.set(ix, base + 22, iz, "spruce_planks")


def _serres(c, ix, iz):
    """Deux serres vitrees (cultures mures, eau contenue) et un petit verger."""
    crops = ("wheat[age=7]", "carrots[age=7]", "potatoes[age=7]", "beetroots[age=3]")
    for s, (gx0, gx1) in enumerate(((ix - 11, ix - 3), (ix + 3, ix + 11))):
        gz0, gz1 = iz - 6, iz + 6
        c.clear(gx0, SOL + 1, gz0, gx1, SOL + 9, gz1)
        c.box(gx0, SOL, gz0, gx1, SOL, gz1, "smooth_sandstone")
        for x in range(gx0 + 1, gx1):
            for z in range(gz0 + 1, gz1):
                if x == (gx0 + gx1) // 2:
                    c.set(x, SOL, z, "polished_andesite")                    # allee
                elif x in (gx0 + 2, gx1 - 2) and z % 4 == 0:
                    c.set(x, SOL, z, "water")                                # rigole (bordee de terre des 4 cotes)
                    c.set(x, SOL - 1, z, "smooth_sandstone")
                else:
                    c.set(x, SOL, z, "farmland[moisture=7]")
                    c.set(x, SOL + 1, z, crops[(x + s * 2) % 4])
        c.walls(gx0, SOL + 1, gz0, gx1, SOL + 3, gz1, "white_stained_glass")
        for (px, pz) in ((gx0, gz0), (gx1, gz0), (gx0, gz1), (gx1, gz1), (gx0, iz), (gx1, iz)):
            c.box(px, SOL + 1, pz, px, SOL + 3, pz, "stripped_spruce_wood")
        c.box(gx0, SOL + 4, gz0, gx1, SOL + 4, gz1, "white_stained_glass")
        c.box(gx0, SOL + 4, gz0, gx1, SOL + 4, gz0, "stripped_spruce_wood")
        c.box(gx0, SOL + 4, gz1, gx1, SOL + 4, gz1, "stripped_spruce_wood")
        c.box(gx0 + 2, SOL + 5, gz0 + 1, gx1 - 2, SOL + 5, gz1 - 1, "white_stained_glass")
        mid = (gx0 + gx1) // 2
        c.clear(mid, SOL + 1, gz0, mid, SOL + 2, gz0)                        # porte cote chateau
        c.set(mid, SOL + 3, (gz0 + gz1) // 2, "lantern[hanging=true]")
    # verger et puits entre les serres
    for (tx, tz) in ((ix, iz + 9), (ix - 6, iz + 10), (ix + 6, iz + 10)):
        for k in range(1, 5):
            c.set(tx, SOL + k, tz, "oak_log[axis=y]", only_air=True)
        c.sphere(tx, SOL + 6, tz, 2.6, 2.2, 2.6, "oak_leaves", only_air=True)
    c.set(ix, SOL + 1, iz - 9, "composter")
    c.set(ix + 1, SOL + 1, iz - 9, "hay_block[axis=y]")


def _spots(lawn, neuf):
    """Emplacements libres (9 x 9) sur la pelouse, en majorite sur le terrain neuf (on ne batit pas sur les jardins d'origine)."""
    out = []
    for z_ in range(6, lawn.shape[0] - 6, 2):
        for x_ in range(6, lawn.shape[1] - 6, 2):
            if lawn[z_ - 4:z_ + 5, x_ - 4:x_ + 5].all() and neuf[z_ - 4:z_ + 5, x_ - 4:x_ + 5].mean() >= 0.6:
                out.append((x_ - R, z_ - R))
    return out


def _take(spots, used, tx, tz, gap=13):
    """Le site libre le plus proche de (tx, tz), a bonne distance des sites deja pris."""
    best = None
    for p in spots:
        if any(abs(p[0] - q[0]) < gap and abs(p[1] - q[1]) < gap for q in used) or _near_keep(p[0], p[1], 6):
            continue
        d = (p[0] - tx) ** 2 + (p[1] - tz) ** 2
        if best is None or d < best[0]:
            best = (d, p)
    if best:
        used.append(best[1])
        return best[1]
    return None


def _amenagements(c, spots, log):
    """Zones d'aide aux defenseurs sur la pelouse neuve : forge, pavillon d'enchantement, bosquet."""
    used, done = [], []
    w = c.w
    w.chateau_sites = {}
    p = _take(spots, used, CX + 60, CZ + 30)
    if p:                                                    # forge
        x, z = p
        c.box(x - 3, SOL, z - 3, x + 3, SOL, z + 3, "polished_andesite")
        for (px, pz) in ((x - 3, z - 3), (x + 3, z - 3), (x - 3, z + 3), (x + 3, z + 3)):
            c.box(px, SOL + 1, pz, px, SOL + 4, pz, "stripped_spruce_wood")
        c.box(x - 3, SOL + 1, z - 3, x + 3, SOL + 4, z - 3, MUR)
        c.gable_roof(x - 3, z - 3, x + 3, z + 3, SOL + 5, "deepslate_brick", axis="x", overhang=1)
        c.station(x - 2, SOL + 1, z - 2, "furnace[facing=south,lit=false]", "four")
        c.station(x - 1, SOL + 1, z - 2, "blast_furnace[facing=south,lit=false]", "four")
        c.set(x, SOL + 1, z - 2, "smithing_table")
        c.set(x + 1, SOL + 1, z - 2, "grindstone[face=floor,facing=south]")
        c.station(x, SOL + 1, z + 1, "anvil[facing=east]", "enclume")
        c.set(x + 2, SOL + 1, z - 2, "water_cauldron[level=3]")
        c.set(x - 2, SOL + 1, z + 2, "crafting_table")
        c.set(x, SOL + 4, z, "lantern[hanging=true]")
        w.chateau_sites["forge"] = (x, SOL + 1, z)
        done.append("forge")
    p = _take(spots, used, CX + 20, CZ + 62)
    if p:                                                    # pavillon d'enchantement
        x, z = p
        c.disc(x, SOL, z, 4.3, [("polished_andesite", 2), ("smooth_sandstone", 2)])
        for i in range(8):
            a = i * math.pi / 4 + math.pi / 8
            px, pz = x + round(math.cos(a) * 4), z + round(math.sin(a) * 4)
            for k in range(1, 5):
                c.set(px, SOL + k, pz, "sandstone_wall" if k < 4 else "cut_sandstone")
        c.disc(x, SOL + 5, z, 4.8, TOIT, hollow=3.0)
        c.cone_roof(x, z, SOL + 6, 4.2, TOIT, steep=1.3, tip="tuff_brick_wall")
        c.station(x, SOL + 1, z, "enchanting_table", "enchantement")
        for dx in range(-2, 3):
            for dz in range(-2, 3):
                if max(abs(dx), abs(dz)) == 2 and not (dz == -2 and abs(dx) <= 1):
                    c.set(x + dx, SOL + 1, z + dz, "bookshelf")
                    if (dx + dz) % 2 == 0:
                        c.set(x + dx, SOL + 2, z + dz, "bookshelf")
        c.set(x, SOL + 4, z, "lantern[hanging=true]")
        w.chateau_sites["enchantement"] = (x, SOL + 1, z)
        done.append("pavillon d'enchantement")
    # bosquet : du bois pour les defenseurs
    n_trees = 0
    for (tx, tz) in ((CX + 50, CZ - 45), (CX - 25, CZ - 58), (CX - 30, CZ + 58), (CX + 62, CZ - 10)):
        p = _take(spots, used, tx, tz, gap=10)
        if not p:
            continue
        for (ox, oz) in ((0, 0), (3, 2), (-3, 2), (1, -3)):
            _sapin(c, p[0] + ox, p[1] + oz, c.rng.randint(7, 11), decor=False)
            n_trees += 1
    w.chateau_spots = (spots, used)
    log(f"zones d'aide : {', '.join(done)}, bosquet de {n_trees} sapins ({len(spots)} emplacements libres)")


def _mines(c, ring, dist, ext, log):
    """Deux galeries de mine dans le socle neuf (y = 178), a mi-largeur de l'anneau, avec leur descente."""
    w = c.w
    mid = ring & (np.abs(dist - ext * 0.5) <= 0.8) & (ext > 11)
    zs, xs = np.nonzero(mid)
    pts = [(int(x_) - R, int(z_) - R) for z_, x_ in zip(zs, xs)]
    FLOOR = 177
    done = 0
    w.chateau_sites = getattr(w, "chateau_sites", {})
    for name, (a0, a1) in (("mine nord-est", (-1.35, 0.25)), ("mine sud", (0.9, 2.3))):
        arc = [p for p in pts if a0 <= math.atan2(p[1] - CZ, p[0] - CX) <= a1]
        if len(arc) < 20:
            continue
        for (x, z) in arc:
            for (dx, dz) in ((0, 0), (1, 0), (0, 1), (1, 1)):
                c.clear(x + dx, FLOOR + 1, z + dz, x + dx, FLOOR + 3, z + dz)
                if c.is_air(x + dx, FLOOR, z + dz):
                    c.set(x + dx, FLOOR, z + dz, "spruce_planks")
            if (x * 3 + z * 5) % 13 == 0:
                c.set(x, FLOOR + 3, z, "lantern[hanging=true]")
            elif (x * 5 + z * 3) % 7 == 0:
                c.set(x, FLOOR + 1, z, "spruce_fence")
                c.set(x, FLOOR + 2, z, "spruce_fence")
                c.set(x, FLOOR + 3, z, "spruce_planks")
        # descente : puits a echelle depuis la pelouse, sous un petit abri
        arc.sort(key=lambda p: math.atan2(p[1] - CZ, p[0] - CX))
        ex, ez = arc[len(arc) // 2]
        c.box(ex - 1, FLOOR + 1, ez - 2, ex + 1, SOL, ez, ROCHE)
        c.clear(ex, FLOOR + 1, ez - 1, ex, SOL + 2, ez - 1)
        for k in range(FLOOR + 1, SOL + 1):
            c.set(ex, k, ez - 1, "ladder[facing=south]")
        c.clear(ex, FLOOR + 1, ez, ex, FLOOR + 2, ez)
        for (px, pz) in ((ex - 1, ez - 2), (ex + 1, ez - 2), (ex - 1, ez), (ex + 1, ez)):
            c.set(px, SOL + 1, pz, "spruce_fence")
            c.set(px, SOL + 2, pz, "spruce_fence")
        c.box(ex - 1, SOL + 3, ez - 2, ex + 1, SOL + 3, ez, "spruce_slab[type=bottom]")
        c.set(ex, SOL + 2, ez - 2, "lantern[hanging=true]")
        w.chateau_sites[name] = (ex, SOL + 1, ez - 1)
        done += 1
    log(f"mines du socle : {done} galeries")


# ====================================================================== Noel
ORNEMENTS = ("red_concrete", "yellow_concrete", "blue_concrete", "red_stained_glass", "gold_block", "ochre_froglight[axis=y]")


def _sapin(c, x, z, hgt, decor=True, y0=SOL + 1, etoile=True):
    """Sapin (decore ou non) : tronc, couronnes de feuilles, boules et etoile."""
    rng = c.rng
    for k in range(hgt):
        c.set(x, y0 + k, z, "spruce_log[axis=y]")
    r = 0.9 + hgt * 0.22
    for k in range(2, hgt + 2):
        t = (k - 2) / hgt
        rr = r * (1 - t) * (1.0 if k % 2 == 0 else 0.7) + 0.55
        ri = int(math.ceil(rr))
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                if dx * dx + dz * dz <= rr * rr and (dx, dz) != (0, 0) or (k >= hgt and dx == 0 and dz == 0):
                    edge = dx * dx + dz * dz >= (rr - 1) ** 2
                    if decor and edge and rng.random() < 0.16:
                        c.set(x + dx, y0 + k, z + dz, rng.choice(ORNEMENTS), only_air=True)
                    else:
                        c.set(x + dx, y0 + k, z + dz, "spruce_leaves", only_air=True)
    if decor and etoile:
        c.set(x, y0 + hgt + 2, z, "glowstone")
    return y0 + hgt + 2


def noel(w, log=print):
    c = Chantier(w, "chateau", 0, 0, 0)
    rng = c.rng
    G = w.G
    spots, used = getattr(w, "chateau_spots", ([], []))
    # ---- grand sapin de la pelouse, cadeaux et bonshommes de neige
    big = _take(spots, used, CX + 25, CZ - 62, gap=14)
    if big:
        bx, bz = big
        _sapin(c, bx, bz, 17)
        for i, (dx, dz) in enumerate(((3, 3), (-3, 2), (2, -4), (-4, -2), (4, -1), (0, 4))):
            col = ("red_wool", "green_wool", "blue_wool", "white_wool", "yellow_wool", "purple_wool")[i]
            c.set(bx + dx, SOL + 1, bz + dz, col, only_air=True)
            c.set(bx + dx, SOL + 2, bz + dz, "gold_block" if i % 2 else "red_carpet", only_air=True)
        w.chateau_sites["grand sapin"] = (bx, SOL + 1, bz)
    n_out = 0
    for k in range(9):
        a = k * 2 * math.pi / 9 + 0.5
        p = _take(spots, used, CX + math.cos(a) * 62, CZ + math.sin(a) * 62, gap=9)
        if not p:
            continue
        if k % 3 == 2:                                       # bonhomme de neige
            c.set(p[0], SOL + 1, p[1], "snow_block")
            c.set(p[0], SOL + 2, p[1], "snow_block")
            c.set(p[0], SOL + 3, p[1], "carved_pumpkin[facing=%s]" % rng.choice(("north", "south", "east", "west")))
            c.set(p[0] + 1, SOL + 2, p[1], "spruce_fence", only_air=True)
            c.set(p[0] - 1, SOL + 2, p[1], "spruce_fence", only_air=True)
        else:
            _sapin(c, p[0], p[1], rng.randint(6, 9))
            n_out += 1
    # ---- douze sapins dans la Grande Salle (emplacements libres de 3 x 3, pres des murs)
    halls = []
    air = lambda x, y, z: c.is_air(x, y, z) or c.get(x, y, z).endswith(":light[level=15,waterlogged=false]")  # noqa: E731
    cands = []
    for x in range(-14, 12):
        for z in range(-10, 23):
            if _near_keep(x, z, 3):
                continue
            ok = c.get(x, SOL, z).split(":")[-1] == "mud_bricks"
            ok = ok and all(air(x, y, z) for y in range(SOL + 1, SOL + 9))             # le tronc tient dans une allee
            ok = ok and sum(air(x + dx, y, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1)
                            for y in range(SOL + 3, SOL + 8)) >= 40                      # le feuillage a la place
            if ok:
                cands.append((min(abs(x + 14), abs(x - 11)), x, z))    # d'abord pres des longs murs
    cands.sort()
    for _, x, z in cands:
        if len(halls) >= 12:
            break
        if all(abs(x - hx) + abs(z - hz) >= 5 for hx, hz in halls):
            halls.append((x, z))
            _sapin(c, x, z, 5)
    # ---- bougies flottantes (bloc invisible sous chaque bougie), sous le plafond de la salle
    n_candles = 0
    for i in range(400):
        x, z = rng.randint(-13, 10), rng.randint(-9, 20)
        y = rng.randint(SOL + 7, SOL + 10)
        if all(c.is_air(x + dx, y + dy, z + dz) for dx in (-1, 0, 1) for dz in (-1, 0, 1) for dy in (-1, 0, 1, 2)):
            c.set(x, y, z, "barrier")
            c.set(x, y + 1, z, "candle[candles=1,lit=true]")
            n_candles += 1
            if n_candles >= 60:
                break
    # ---- guirlandes : bougies rouges et vertes sur les creneaux du rempart
    zz, xx = _grid()
    sub = _sub(w, 143, HEIGHT)
    names = w.sch.names
    n_g = 0
    wall_top = 198 - 143
    row = sub[wall_top]
    murs = np.isin(row, [w.pid(m[0]) for m in MUR]) & (sub[wall_top + 1] == 0)
    zs, xs = np.nonzero(murs)
    RED, GREEN = w.pid("red_candle[candles=2,lit=true]"), w.pid("green_candle[candles=2,lit=true]")
    for z_, x_ in zip(zs, xs):
        x, z = int(x_) - R, int(z_) - R
        if (x + z) % 4 == 0 and sub[wall_top - 1, z_, x_] != 0:
            sub[wall_top + 1, z_, x_] = RED if (x + z) % 8 == 0 else GREEN
            n_g += 1
    # ---- neige : couche sur tout ce qui regarde le ciel (tapis blanc sur les escaliers et dalles de toit)
    ignore = np.array([n.split(":")[-1].split("[")[0] in ("air", "light", "barrier") for n in names])
    solid_any = ~ignore[sub]
    idx = sub.shape[0] - 1 - np.argmax(solid_any[::-1], axis=0)
    has = solid_any.any(axis=0) & (idx < sub.shape[0] - 2)
    ids = np.take_along_axis(sub, idx[None], 0)[0]
    full = _solid_table(w)
    base = [n.split(":")[-1].split("[")[0] for n in names]
    is_leaf = np.array([b.endswith("_leaves") for b in base])
    is_step = np.array([(b.endswith("_stairs") and "half=top" not in n) or (b.endswith("_slab") and "type=bottom" in n)
                        for b, n in zip(base, names)])
    flat_top = np.array([(b.endswith("_stairs") and "half=top" in n) or (b.endswith("_slab") and "type=bottom" not in n)
                         for b, n in zip(base, names)])
    no_snow = np.array([b in ("farmland", "water", "packed_ice", "glowstone", "campfire", "dirt_path", "hay_block",
                              "spruce_planks", "dark_oak_planks", "snow_block", "polished_andesite")
                        or b.endswith("_ore") or b.endswith("_wool") or b.endswith("_concrete") for b in base])
    u = rnd(xx, 7, zz, 320)
    keep = np.zeros(has.shape, bool)
    for kx, kz in KEEP_CLEAR:
        keep |= (np.abs(xx - kx) <= 3) & (np.abs(zz - kz) <= 3)
    ok = has & ~keep
    lay = ok & (full[ids] | is_leaf[ids] | flat_top[ids]) & ~no_snow[ids] & (u < 0.9)
    carpet = ok & is_step[ids] & (u < 0.6)
    zi, xi = np.nonzero(lay)
    sub[idx[zi, xi] + 1, zi, xi] = w.pid("snow[layers=1]")
    grass = w.pid("grass_block")
    gm = lay & (ids == grass)
    zi, xi = np.nonzero(gm)
    sub[idx[zi, xi], zi, xi] = w.pid("grass_block[snowy=true]")
    zi, xi = np.nonzero(carpet)
    sub[idx[zi, xi] + 1, zi, xi] = w.pid("white_carpet")
    # ---- glacons sous l'ile et sous les ilots
    solid_all = sub != 0
    low = np.argmax(solid_all, axis=0)
    hasb = solid_all.any(axis=0)
    v = rnd(xx, 9, zz, 321)
    ICE, BLUE = w.pid("packed_ice"), w.pid("blue_ice")
    n_ice = 0
    zs, xs = np.nonzero(hasb & (v < 0.07) & (np.hypot(xx, zz) > 7))
    for z_, x_ in zip(zs, xs):
        yb = int(low[z_, x_])
        if not full[sub[yb, z_, x_]]:
            continue
        ln = 1 + int(v[z_, x_] * 1000) % 5
        for k in range(1, ln + 1):
            if yb - k < 0 or sub[yb - k, z_, x_] != 0:
                break
            sub[yb - k, z_, x_] = ICE if k < ln else BLUE
            n_ice += 1
    log(f"Noel : {len(halls)} sapins dans la Grande Salle, {n_out} dehors" + (" + le grand sapin" if big else "")
        + f", {n_candles} bougies flottantes, {n_g} bougies de guirlande, {int(lay.sum())} couches de neige, "
        f"{int(carpet.sum())} tapis de neige sur les toits, {n_ice} blocs de glacons")


# ====================================================================== magie
GLACE = [("packed_ice", 5), ("blue_ice", 3), ("light_blue_stained_glass", 1.5)]
CRISTAL = [("blue_ice", 4), ("packed_ice", 3), ("amethyst_block", 2)]
LUEUR = "sea_lantern"
MAGIE = (2, 0)                 # axe du grand cercle magique : au-dessus du corps du chateau


class _Plan:
    """Dessin dans un plan quelconque de l'espace : centre (x, y, z), normale ; les traces ne recouvrent rien."""

    def __init__(self, c, centre, normal):
        self.c = c
        self.o = np.array(centre, float)
        n = np.array(normal, float)
        n /= np.linalg.norm(n)
        a = np.array((0.0, 1.0, 0.0)) if abs(n[1]) < 0.9 else np.array((1.0, 0.0, 0.0))
        self.u = np.cross(a, n)
        self.u /= np.linalg.norm(self.u)
        self.v = np.cross(n, self.u)           # plan vertical : v pointe vers le haut
        self.n = 0

    def dot(self, a, b, mat, force=False):
        x, y, z = (int(round(k)) for k in self.o + a * self.u + b * self.v)
        if not force and not self.c.is_air(x, y, z):
            return
        self.c.set(x, y, z, mat)
        self.n += 1

    def arc(self, r, mat, width=1.0, ca=0.0, cb=0.0):
        rr = r
        while rr <= r + width - 1 + 1e-6:
            steps = max(8, int(rr * 2 * math.pi * 2))
            for i in range(steps):
                t = i * 2 * math.pi / steps
                self.dot(ca + math.cos(t) * rr, cb + math.sin(t) * rr, mat)
            rr += 0.5

    def seg(self, a0, b0, a1, b1, mat):
        steps = max(1, int(math.hypot(a1 - a0, b1 - b0) * 2))
        for i in range(steps + 1):
            t = i / steps
            self.dot(a0 + (a1 - a0) * t, b0 + (b1 - b0) * t, mat)

    def etoile(self, r, n, saut, mat, rot=0.0, lueur=True):
        pts = [(math.cos(rot + i * 2 * math.pi / n) * r, math.sin(rot + i * 2 * math.pi / n) * r) for i in range(n)]
        for i in range(n):
            self.seg(*pts[i], *pts[(i + saut) % n], mat)
        if lueur:
            for a, b in pts:
                self.dot(a, b, LUEUR, force=True)
        return r * math.cos(math.pi * saut / n) / math.cos(math.pi * (saut - 1) / n)    # rayon du polygone interieur

    def perles(self, r, n, mat=LUEUR, rot=0.0):
        for i in range(n):
            t = rot + i * 2 * math.pi / n
            self.dot(math.cos(t) * r, math.sin(t) * r, mat, force=True)

    def runes(self, r, n):
        """Bandeau de signes entre deux cercles : petits cercles, triangles, traits et croix en alternance."""
        for i in range(n):
            t = i * 2 * math.pi / n
            ca, cb = math.cos(t) * r, math.sin(t) * r
            ra, rb = math.cos(t), math.sin(t)                # radial
            ta, tb = -rb, ra                                 # tangent
            k = i % 4
            if k == 0:
                self.arc(1.6, "blue_ice", ca=ca, cb=cb)
                self.dot(ca, cb, LUEUR)
            elif k == 1:
                p = [(ca + ra * 2, cb + rb * 2), (ca - ra * 1.5 + ta * 2, cb - rb * 1.5 + tb * 2),
                     (ca - ra * 1.5 - ta * 2, cb - rb * 1.5 - tb * 2)]
                for j in range(3):
                    self.seg(*p[j], *p[(j + 1) % 3], "blue_ice")
            elif k == 2:
                self.seg(ca - ra * 2, cb - rb * 2, ca + ra * 2, cb + rb * 2, "blue_ice")
                self.seg(ca + ra - ta * 1.5, cb + rb - tb * 1.5, ca + ra + ta * 1.5, cb + rb + tb * 1.5, "blue_ice")
            else:
                self.seg(ca - ra * 2 - ta * 2, cb - rb * 2 - tb * 2, ca + ra * 2 + ta * 2, cb + rb * 2 + tb * 2, "blue_ice")
                self.seg(ca - ra * 2 + ta * 2, cb - rb * 2 + tb * 2, ca + ra * 2 - ta * 2, cb + rb * 2 - tb * 2, "blue_ice")


def _cristal(c, x, y, z, h, rad, coeur=True):
    """Cristal flottant : double pyramide de glace, coeur lumineux."""
    for dy in range(-h, h + 1):
        r = rad * (1 - abs(dy) / (h + 0.5))
        c.disc(x, y + dy, z, max(r, 0.0), CRISTAL, only_air=True)
    if coeur:
        c.set(x, y, z, LUEUR)


def magie(w, log=print):
    """Decors magiques autour et au-dessus du chateau : halos de glace, grand cercle magique, sceaux
    flottants (Reliques de la Mort, pentacles), eclats de cristal en suspension, grands cristaux sous l'ile.
    Rien n'est relie a l'ile et rien ne recouvre l'existant."""
    c = Chantier(w, "chateau-magie", 0, 0, 0)
    rng = c.rng
    mx, mz = MAGIE
    n = 0
    # ---- grand cercle magique, a plat au-dessus du chateau
    p = _Plan(c, (mx, 300, mz), (0, 1, 0))
    p.arc(47, GLACE, width=2)
    p.arc(39, GLACE)
    p.runes(43.5, 24)
    p.perles(48, 12)
    rin = p.etoile(39, 7, 3, GLACE, rot=math.pi / 2)
    p.arc(rin - 1.5, GLACE, width=1.5)
    p.etoile(rin - 2, 6, 2, "blue_ice", rot=math.pi / 6)
    p.arc(4, "blue_ice")
    _cristal(c, mx, 290, mz, 9, 3.6)
    n += p.n
    # ---- halos en entonnoir entre le cercle et les fleches
    for (y, r, k) in ((284, 30, 10), (278, 21, 8), (273, 13, 6)):
        p = _Plan(c, (mx, y, mz), (0, 1, 0))
        p.arc(r, GLACE, width=2)
        p.perles(r + 0.5, k, rot=y * 0.7)
        n += p.n
    # ---- deux grands anneaux inclines autour de toute l'ile
    t = math.radians(13)
    for (r, normal, k) in ((150, (math.sin(t), math.cos(t), 0), 36), (141, (0, math.cos(t), -math.sin(t)), 32)):
        p = _Plan(c, (CX, 214, CZ), normal)
        p.arc(r, GLACE, width=2.5)
        p.perles(r + 0.5, k)
        n += p.n
    # ---- halos au-dessus des trois iles
    for name, (ix, iz, ir, etir, seed) in ILOTS.items():
        y = SOL + 24
        p = _Plan(c, (ix, y, iz), (0, 1, 0))
        p.arc(ir * 0.8, GLACE, width=1.5)
        p.perles(ir * 0.8, 6)
        p = _Plan(c, (ix, y + 5, iz), (0, 1, 0))
        p.arc(ir * 0.45, GLACE)
        n += p.n
    # ---- sceaux verticaux tournes vers le chateau, sur les diagonales
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2
        sx, sz = CX + math.cos(a) * 122, CZ + math.sin(a) * 122
        p = _Plan(c, (sx, 234, sz), (math.cos(a), 0, math.sin(a)))
        p.arc(12, GLACE, width=1.5)
        p.perles(12.5, 8, rot=math.pi / 8)
        if i % 2 == 0:                                       # Reliques de la Mort
            rr = 10.0
            tri = [(math.cos(q) * rr, math.sin(q) * rr) for q in (math.pi / 2, math.pi * 7 / 6, math.pi * 11 / 6)]
            for j in range(3):
                p.seg(*tri[j], *tri[(j + 1) % 3], "blue_ice")
            p.arc(rr / 2 - 0.3, "packed_ice")
            p.seg(0, -rr / 2, 0, rr, LUEUR)
        else:                                                # pentacle
            rin = p.etoile(10.5, 5, 2, "blue_ice", rot=math.pi / 2)
            p.arc(rin, "packed_ice")
            p.dot(0, 0, LUEUR)
        n += p.n
    # ---- eclats de cristal en suspension
    n_ecl = 0
    for _ in range(400):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(78, 136)
        x, z, y = round(CX + math.cos(a) * d), round(CZ + math.sin(a) * d), rng.randint(204, 262)
        h = rng.randint(3, 7)
        if c._slice(x - 6, y - h - 5, z - 6, x + 6, y + h + 5, z + 6).any():
            continue
        _cristal(c, x, y, z, h, 1.0 + h * 0.22, coeur=h >= 5)
        n_ecl += 1
        if n_ecl >= 18:
            break
    # ---- grands cristaux sous l'ile (parties epaisses du socle seulement : loin des galeries de mine)
    zz, xx = _grid()
    sub = _sub(w, 143, HEIGHT)
    solid_all = sub != 0
    low = np.argmax(solid_all, axis=0) + 143
    full = _solid_table(w)
    ok = solid_all.any(axis=0) & (low <= 172) & (np.hypot(xx, zz) > 9)
    ok &= full[np.take_along_axis(sub, (low - 143)[None], 0)[0]]
    cand = [(int(x_) - R, int(z_) - R) for z_, x_ in zip(*np.nonzero(ok))]
    rng.shuffle(cand)
    pris = []
    for (x, z) in cand:
        if len(pris) >= 46:
            break
        if any(abs(x - qx) < 8 and abs(z - qz) < 8 for qx, qz in pris):
            continue
        pris.append((x, z))
        yb = int(low[z + R, x + R])
        ln = rng.randint(7, 19)
        rad = 1.2 + ln * 0.11
        ax, az = rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22)
        for k in range(1, ln + 1):
            y = yb - k
            if y < 141:
                break
            c.disc(round(x + ax * k), y, round(z + az * k), rad * (1 - k / (ln + 1)) ** 0.8, CRISTAL, only_air=True)
        if len(pris) % 3 == 0:
            c.set(x, yb - 1, z, LUEUR)
    log(f"magie : {n} blocs de halos, cercles et sceaux, {n_ecl} eclats de cristal, {len(pris)} grands cristaux sous l'ile")
