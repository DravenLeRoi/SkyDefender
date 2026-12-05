"""Ponts et decors des trois iles (python iles.py) : ecrit build/tmp/salle/furniture_import_iles2.yml.

Depuis le 2026-12-03 apres-midi : l'utilisateur a pose sa tour de l'horloge sur l'ile nord, nord() ne doit plus etre
applique (il raserait la tour). verdure.py reprend sud() tel quel et remplace est() ; ne plus lancer ce fichier seul.

Nord : rotonde a coupole sur la fontaine (structure centrale), estrade au telescope, statues, arbres, massifs.
Sud : cabane ronde a toit conique (structure centrale, meublee), enclos a citrouilles, puits, verger, campement.
Est (serre de l'utilisateur) : arbres, haies, massifs et quelques objets autour de la serre, sans toucher a celle-ci.

Nord et sud sont calcules sur l'etat d'avant tout decor (ponts.W), puis compares a la carte en ligne : seuls les blocs
qui different sont envoyes, et les objets 3D des deux iles sont retires puis reposes (section clear de l'import).
"""
import collections
import math
import os
import random

import large
import lib
import ponts

W = ponts.W
G = 191                                           # niveau de l'herbe
S, Wst, N, E = 0, 90, 180, -90


class Ile:
    def __init__(self, name, edits, seed):
        self.name, self.edits, self.place, self.errs = name, edits, [], []
        self.rng = random.Random(seed)
        self.taken = set()                         # cases (x, z) deja occupees par un decor

    def cur(self, x, y, z):
        return self.edits.get((x, y, z), W.at(x, y, z)).split("[")[0]

    def grass(self, x, z):
        """Colonne d'herbe libre : herbe a y = G et rien de dur au-dessus."""
        return W.b(x, G, z) == "grass_block" and all(lib.empty(self.cur(x, y, z)) or self.cur(x, y, z) in ponts.SOFT for y in (G + 1, G + 2))

    def land(self, x, z, margin=0):
        return all(W.b(x + a, G, z + b) in ("grass_block", "dirt") for a in range(-margin, margin + 1) for b in range(-margin, margin + 1))

    def ground(self, x, z, state):
        """Remplace l'herbe par un autre sol (allee, dallage)."""
        if W.b(x, G, z) != "grass_block" or (x, G, z) in self.edits:
            return False
        self.edits[(x, G, z)] = state
        if self.cur(x, G + 1, z) in ponts.SOFT:
            self.edits[(x, G + 1, z)] = "air"
        return True

    def block(self, x, y, z, state, need_free=True):
        b = self.cur(x, y, z)
        if need_free and not (lib.empty(b) or b in ponts.SOFT):
            self.errs.append(f"{self.name} : {state.split('[')[0]} en {x, y, z} sur {b}")
            return
        self.edits[(x, y, z)] = state
        self.taken.add((x, z))

    def disc(self, cx, cz, r, state, ring=None, ring_state=None):
        for x in range(cx - int(r) - 1, cx + int(r) + 2):
            for z in range(cz - int(r) - 1, cz + int(r) + 2):
                d = math.hypot(x - cx, z - cz)
                if d <= r:
                    self.ground(x, z, ring_state if ring and d > ring else state)

    def path(self, x0, x1, z0, z1, state="dirt_path"):
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for z in range(min(z0, z1), max(z0, z1) + 1):
                self.ground(x, z, state)

    def lamp(self, x, z):
        """Lanterne sur poteau, comme le bois du pont."""
        for y in (G + 1, G + 2):
            self.block(x, y, z, "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]")
        self.block(x, G + 3, z, "lantern[hanging=false,waterlogged=false]")

    def tree(self, x, z, h=5, wood="oak"):
        if not self.land(x, z, 2):
            self.errs.append(f"{self.name} : arbre {x, z} trop pres du bord")
            return
        self.edits[(x, G, z)] = "dirt"
        for y in range(G + 1, G + 1 + h):
            self.block(x, y, z, f"{wood}_log[axis=y]")
        top = G + h
        leaf = f"{wood}_leaves[distance=1,persistent=true,waterlogged=false]"
        for dy, r in ((-2, 2.3), (-1, 2.6), (0, 2.1), (1, 1.4), (2, 0.8)):
            for a in range(-3, 4):
                for b in range(-3, 4):
                    if math.hypot(a, b) <= r + self.rng.uniform(-0.35, 0.2) and not (a == 0 and b == 0 and dy <= 0):
                        if lib.empty(self.cur(x + a, top + dy, z + b)):
                            self.edits[(x + a, top + dy, z + b)] = leaf
        for a in range(-1, 2):
            for b in range(-1, 2):
                self.taken.add((x + a, z + b))

    def scatter(self, box, n, kinds):
        x0, x1, z0, z1 = box
        done = tries = 0
        while done < n and tries < n * 40:
            tries += 1
            x, z = self.rng.randint(x0, x1), self.rng.randint(z0, z1)
            if (x, z) in self.taken or (x, G, z) in self.edits or not self.grass(x, z) or not lib.empty(self.cur(x, G + 1, z)):
                continue
            if any(abs(x - p[1]) < 1.2 and abs(z - p[3]) < 1.2 for p in self.place):
                continue
            self.edits[(x, G + 1, z)] = self.rng.choice(kinds)
            self.taken.add((x, z))
            done += 1

    def put(self, t, x, z, yaw=0, y=None):
        """Modele 3D, (x, z) = position du point d'ancrage (centre de case : .5)."""
        self.place.append((t, float(x), float(G + 1 if y is None else y), float(z), float(yaw)))
        ty = lib.TYPES[t]
        for (a, b, c) in set([(0, 0, 0)] + [tuple(v) for v in ty.get("cells", [])]):
            o = lib.off(a, c, yaw)
            self.taken.add((math.floor(x + o[0] + 1e-9), math.floor(z + o[1] + 1e-9)))

    def bench(self, t, cx, cz, yaw):
        """Banc de deux places dont le milieu est en (cx, cz)."""
        o = lib.off(0.5, 0, yaw)                   # le banc s'etend de l'ancrage vers +x du modele
        self.put(t, cx - o[0], cz - o[1], yaw)

    def check(self):
        seen = {}
        for (t, x, y, z, yaw) in self.place:
            ty = lib.TYPES[t]
            where = f"{self.name} : {t} ({x:g}, {z:g})"
            for (a, b, c) in set([(0, 0, 0)] + [tuple(v) for v in ty.get("cells", [])]):
                o = lib.off(a, c, yaw)
                q = (math.floor(x + o[0] + 1e-9), int(y) + b, math.floor(z + o[1] + 1e-9))
                cur = self.cur(*q)
                if not (lib.empty(cur) or cur in ponts.SOFT):
                    self.errs.append(f"{where} : case {q} occupee par {cur}")
                if b == 0 and lib.empty(self.cur(q[0], q[1] - 1, q[2])):
                    self.errs.append(f"{where} : rien dessous en {q}")
                if ty.get("cells"):
                    if q in seen:
                        self.errs.append(f"{where} : case {q} deja prise par {seen[q]}")
                    seen[q] = t
                if self.cur(*q) in ponts.SOFT:
                    self.edits[q] = "air"         # pas d'herbe haute a travers un meuble
        for i, p in enumerate(self.place):
            for q in self.place[:i]:
                if abs(p[1] - q[1]) < 0.6 and abs(p[3] - q[3]) < 0.6:
                    self.errs.append(f"{self.name} : {p[0]} et {q[0]} au meme endroit ({p[1]:g}, {p[3]:g})")


FLOWERS = ["blue_orchid", "cornflower", "allium", "oxeye_daisy", "azure_bluet", "poppy", "dandelion"]
GRASS = ["short_grass", "short_grass", "short_grass", "fern"]
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"


def bush(i, x, z, wood="oak", r=1.3):
    """Buisson : petite boule de feuilles posee au sol."""
    leaf = f"{wood}_leaves[distance=1,persistent=true,waterlogged=false]"
    for dy, rr in ((1, r), (2, r - 0.6)):
        for a in range(-2, 3):
            for b in range(-2, 3):
                if math.hypot(a, b) <= rr + i.rng.uniform(-0.2, 0.2) and W.b(x + a, G, z + b) in ("grass_block", "dirt") \
                        and lib.empty(i.cur(x + a, G + dy, z + b)) and (x + a, G, z + b) not in i.edits:
                    i.edits[(x + a, G + dy, z + b)] = leaf
                    i.taken.add((x + a, z + b))


def nord(edits):
    i = Ile("nord", edits, 41)
    cx, cz = 10, -103
    # ── rotonde : dallage, huit colonnes, anneau, coupole en tuiles d'ardoise, lanterne sous la clef ──
    i.disc(cx, cz, 7.6, "stone_bricks", ring=6.5, ring_state="polished_andesite")
    for x in range(cx - 4, cx + 5):
        for z in range(cz - 4, cz + 5):
            d = math.hypot(x - cx, z - cz)
            if 2.6 < d <= 3.6 and (x, G, z) in i.edits:
                i.edits[(x, G, z)] = "polished_andesite"          # anneau clair autour de la fontaine
    cols = [(6, 2), (6, -2), (-6, 2), (-6, -2), (2, 6), (-2, 6), (2, -6), (-2, -6)]
    for (a, b) in cols:
        x, z = cx + a, cz + b
        i.block(x, G + 1, z, "chiseled_sandstone")
        for y in range(G + 2, G + 6):
            i.block(x, y, z, "cut_sandstone")
        i.block(x, G + 6, z, "chiseled_sandstone")
    top = G + 7                                                    # anneau qui porte la coupole
    for x in range(cx - 9, cx + 10):
        for z in range(cz - 9, cz + 10):
            d = math.hypot(x - cx, z - cz)
            if 5.5 <= d <= 7.2:
                i.block(x, top, z, "smooth_sandstone")
            if 7.2 < d <= 8.1:
                i.block(x, top, z, "tuff_brick_slab[type=top,waterlogged=false]")
    R = 7.0
    for y in range(top + 1, top + 9):
        for x in range(cx - 8, cx + 9):
            for z in range(cz - 8, cz + 9):
                d3 = math.sqrt((x - cx) ** 2 + (z - cz) ** 2 + ((y - top) * 1.08) ** 2)
                if R - 1.05 < d3 <= R:
                    i.block(x, y, z, "deepslate_tiles" if (x + z + y) % 5 else "cracked_deepslate_tiles")
    apex = max(y for (x, y, z) in i.edits if x == cx and z == cz)
    i.block(cx, apex + 1, cz, "tuff_brick_wall[east=none,north=none,south=none,up=true,waterlogged=false,west=none]")
    i.block(cx, apex + 2, cz, "lightning_rod[facing=up,powered=false,waterlogged=false]")
    i.block(cx, apex - 1, cz, "iron_chain[axis=y,waterlogged=false]")
    i.block(cx, apex - 2, cz, "iron_chain[axis=y,waterlogged=false]")
    i.block(cx, apex - 3, cz, "lantern[hanging=true,waterlogged=false]")
    i.put("fontaine", cx + 0.5, cz + 0.5)
    i.bench("banc_pierre", cx + 0.5, cz - 4.5, S)
    i.bench("banc_pierre", cx + 5.5, cz + 0.5, Wst)
    i.bench("banc_pierre", cx - 4.5, cz + 0.5, E)
    for (a, b) in ((-4, -4), (5, -4), (-4, 5), (5, 5)):
        i.put("torchere", cx + a + 0.5, cz + b + 0.5)
    # ── allees, estrade au telescope, entree ──
    i.path(9, 11, -95, -88)
    i.path(9, 11, -113, -111)
    i.disc(cx, -116, 3.3, "polished_andesite", ring=2.4, ring_state="stone_bricks")
    i.put("telescope", cx + 0.5, -115.5, N)
    i.put("globe", cx - 1.5, -114.5, 30)
    i.put("lutrin", cx + 2.5, -114.5, S)
    i.put("statue", 7.5, -90.5, S)
    i.put("statue", 13.5, -90.5, S)
    i.lamp(8, -93); i.lamp(12, -93)
    # ── jardin : arbres, buissons, bancs a l'ecart, massifs ──
    for (x, z, h, wood) in ((-4, -98, 5, "birch"), (-7, -108, 6, "oak"), (-1, -115, 5, "birch"), (20, -111, 6, "oak"),
                            (28, -104, 5, "birch"), (26, -94, 6, "oak"), (-2, -91, 5, "oak"), (20, -91, 5, "birch"),
                            (-9, -101, 5, "oak")):
        i.tree(x, z, h, wood)
    for (x, z, wood) in ((1, -96, "oak"), (20, -97, "birch"), (0, -110, "birch"), (21, -108, "oak"), (4, -119, "oak"),
                         (16, -119, "birch"), (-8, -94, "birch"), (26, -110, "oak")):
        bush(i, x, z, wood)
    i.put("banc_pierre", 24.5, -100.5, Wst)
    i.put("banc_pierre", -4.5, -104.5, E)
    i.put("perchoir_hiboux", -3.5, -111.5, E)
    i.put("gargouille", 5.5, -95.5, S)
    i.put("gargouille", 15.5, -95.5, S)
    i.put("vase", 3.5, -103.5)
    i.put("vase", 18.5, -103.5)
    i.scatter((-11, 32, -119, -87), 60, FLOWERS)
    i.scatter((-11, 32, -119, -87), 90, GRASS)
    return i


def sud(edits):
    i = Ile("sud", edits, 42)
    cx, cz = 18, 103
    # ── cabane ronde : murs de pierre, toit conique en bois, cheminee qui fume, porte au nord (cote pont) ──
    wall_mix = ["cobblestone", "cobblestone", "mossy_cobblestone", "stone_bricks", "andesite", "mossy_stone_bricks"]
    ring, inside = [], []
    for x in range(cx - 6, cx + 7):
        for z in range(cz - 6, cz + 7):
            d = math.hypot(x - cx, z - cz)
            if d <= 4.4:
                inside.append((x, z))
            elif d <= 5.5:
                ring.append((x, z))
    for (x, z) in inside:
        i.ground(x, z, "spruce_planks" if (x + z) % 3 else "dark_oak_planks")
    door = (cx, cz - 5)
    windows = {(cx - 5, cz): 0, (cx + 4, cz - 3): 0, (cx - 4, cz - 3): 0, (cx + 5, cz): 0}
    for (x, z) in ring:
        i.ground(x, z, "stone_bricks")
        for y in range(G + 1, G + 6):
            if (x, z) == door and y <= G + 2:
                continue
            if (x, z) in windows and y in (G + 2, G + 3):
                i.block(x, y, z, "glass")
                continue
            i.block(x, y, z, "stone_bricks" if y == G + 5 else i.rng.choice(wall_mix))
    i.block(door[0], G + 1, door[1], "spruce_door[facing=south,half=lower,hinge=left,open=false,powered=false]")
    i.block(door[0], G + 2, door[1], "spruce_door[facing=south,half=upper,hinge=left,open=false,powered=false]")
    roof = G + 6
    for k in range(9):
        r = 7.2 - k * 0.95
        if r < 0.5:
            break
        for x in range(cx - 8, cx + 9):
            for z in range(cz - 8, cz + 9):
                d = math.hypot(x - cx, z - cz)
                if d <= r and (d > r - 1.5 or r < 2.2):
                    i.block(x, roof + k, z, "dark_oak_planks" if (x * 7 + z * 3 + k) % 4 else "spruce_planks")
        last = roof + k
    i.block(cx, last + 1, cz, FENCE)
    # cheminee : conduit de pierre derriere l'atre (mur sud), feu qui fume au sommet
    chx, chz = cx + 1, cz + 5
    for y in range(G + 1, roof + 6):
        i.edits[(chx, y, chz)] = "cobblestone" if y % 3 else "mossy_cobblestone"
    i.edits[(chx, roof + 6, chz)] = "campfire[facing=north,lit=true,signal_fire=true,waterlogged=false]"
    i.block(cx, roof + 1, cz, "iron_chain[axis=y,waterlogged=false]") if False else None
    i.edits[(cx, roof, cz)] = "lantern[hanging=true,waterlogged=false]" if lib.empty(i.cur(cx, roof, cz)) else i.edits.get((cx, roof, cz))
    # interieur
    i.put("cheminee", cx + 0.5, cz + 4.5, N)                       # dos au mur sud, s'etend vers l'est
    i.put("lit", cx - 2.5, cz + 1.5, N)
    i.put("table", cx + 2.5, cz - 0.5)
    i.put("chaise", cx + 1.4, cz - 0.5, E)
    i.put("chaise", cx + 2.5, cz - 1.7, S)
    i.put("armoire", cx + 4.5, cz + 1.5, Wst)
    i.put("tonneau", cx - 2.5, cz - 2.5)
    i.put("chaudron", cx - 1.5, cz + 3.5)
    i.put("malle", cx - 3.5, cz + 0.5, E)
    i.on = None
    # ── abords : allee, lanternes, banc, bois, puits ──
    i.path(17, 19, 88, 97)
    i.lamp(16, 96); i.lamp(20, 96)
    i.put("tas_buches", 11.5, 105.5, E)
    i.put("botte_foin", 11.5, 99.5)
    i.put("charrette", 23.5, 93.5, Wst)
    i.bench("banc", 12.5, 96.5, S)
    i.disc(27, 112, 2.4, "coarse_dirt", ring=1.5, ring_state="cobblestone")
    i.put("puits", 27.5, 112.5)
    i.put("seau", 29.5, 113.5, 40)
    # ── enclos a citrouilles, a l'est ──
    x0, x1, z0, z1 = 29, 41, 95, 107
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            if x in (x0, x1) or z in (z0, z1):
                if x == x0 and z in (100, 101, 102):
                    i.ground(x, z, "dirt_path")
                    continue
                e = "true" if (z in (z0, z1) and x < x1) else "false"
                w_ = "true" if (z in (z0, z1) and x > x0) else "false"
                n = "true" if (x in (x0, x1) and z > z0 and not (x == x0 and z == 103)) else "false"
                s = "true" if (x in (x0, x1) and z < z1 and not (x == x0 and z == 99)) else "false"
                i.block(x, G + 1, z, f"spruce_fence[east={e},north={n},south={s},waterlogged=false,west={w_}]")
            else:
                i.ground(x, z, i.rng.choice(["coarse_dirt", "coarse_dirt", "podzol[snowy=false]", "rooted_dirt"]))
    i.path(20, 26, 96, 97)                                         # de la porte vers l'enclos
    i.path(25, 26, 98, 101)
    i.path(27, 28, 100, 102)
    i.put("epouvantail", 35.5, 101.5, Wst)
    for (x, z) in ((32, 97), (38, 98), (33, 105), (39, 104)):
        i.put("citrouille_geante", x + 0.5, z + 0.5, 0)
    for (x, z, yaw) in ((31, 103, 60), (37, 101, -120), (35, 96, 10)):
        i.put("citrouille", x + 0.5, z + 0.5, yaw)
    for (x, z) in ((34, 99), (36, 104), (31, 100), (39, 101), (38, 106), (32, 106), (36, 97)):
        i.block(x, G + 1, z, "pumpkin")
    i.put("brouette", 30.5, 97.5, -30)
    i.put("botte_foin", 40.5, 106.5)
    i.lamp(28, 99); i.lamp(28, 103)
    # ── verger a l'ouest, bosquet a l'est, campement au sud ──
    for (x, z, h, wood) in ((2, 95, 5, "oak"), (8, 93, 5, "oak"), (-2, 102, 6, "oak"), (5, 103, 5, "oak"), (1, 110, 5, "oak"),
                            (8, 111, 6, "oak"), (46, 100, 6, "birch"), (43, 110, 5, "birch"), (32, 116, 6, "oak"),
                            (-5, 108, 5, "oak"), (38, 90, 5, "birch"), (-3, 93, 5, "birch")):
        i.tree(x, z, h, wood)
    for (x, z, wood) in ((12, 91, "oak"), (25, 90, "birch"), (44, 104, "oak"), (-6, 98, "oak"), (4, 116, "birch"),
                         (38, 113, "oak"), (24, 118, "oak"), (12, 118, "birch")):
        bush(i, x, z, wood)
    i.put("panier", 6.5, 99.5, 20)
    i.put("banc", 3.5, 106.5, E)
    i.disc(18, 114, 2.2, "coarse_dirt")
    i.put("feu_camp", 18.5, 114.5)
    i.bench("banc", 18.5, 117.5, N)
    i.put("tente", 13.5, 114.5, E)
    i.put("sac_couchage", 22.5, 115.5, 160)
    i.scatter((-9, 49, 84, 122), 70, FLOWERS)
    i.scatter((-9, 49, 84, 122), 120, GRASS)
    return i


def est(live, edits):
    """Autour de la serre : rien n'est remplace, tout se pose sur l'herbe libre de la carte en ligne."""
    i = Ile("est", edits, 43)
    i_cur = i.cur
    i.cur = lambda x, y, z: edits.get((x, y, z), live.at(x, y, z)).split("[")[0]
    free = lambda x, z, r=0: all(live.b(x + a, G, z + b) == "grass_block" and all(lib.empty(live.b(x + a, y, z + b)) or live.b(x + a, y, z + b) in ponts.SOFT for y in range(G + 1, G + 24))      # ciel degage : pas sous la verriere
                                 for a in range(-r, r + 1) for b in range(-r, r + 1))

    def tree(x, z, h, wood):
        if not free(x, z, 2):
            i.errs.append(f"est : arbre {x, z} pas de place")
            return
        edits[(x, G, z)] = "dirt"
        for y in range(G + 1, G + 1 + h):
            edits[(x, y, z)] = f"{wood}_log[axis=y]"
        top = G + h
        leaf = f"{wood}_leaves[distance=1,persistent=true,waterlogged=false]"
        for dy, r in ((-2, 2.3), (-1, 2.6), (0, 2.1), (1, 1.4), (2, 0.8)):
            for a in range(-3, 4):
                for b in range(-3, 4):
                    if math.hypot(a, b) <= r + i.rng.uniform(-0.35, 0.2) and not (a == 0 and b == 0 and dy <= 0) \
                            and lib.empty(i.cur(x + a, top + dy, z + b)):
                        edits[(x + a, top + dy, z + b)] = leaf
        for a in range(-1, 2):
            for b in range(-1, 2):
                i.taken.add((x + a, z + b))

    def shrub(x, z, wood):
        leaf = f"{wood}_leaves[distance=1,persistent=true,waterlogged=false]"
        for dy, rr in ((1, 1.3), (2, 0.7)):
            for a in range(-2, 3):
                for b in range(-2, 3):
                    if math.hypot(a, b) <= rr and free(x + a, z + b) and lib.empty(i.cur(x + a, G + dy, z + b)):
                        edits[(x + a, G + dy, z + b)] = leaf
                        i.taken.add((x + a, z + b))

    # emplacements trouves sur la pelouse libre : l'allee du pont a la serre reste degagee
    rng = i.rng
    lawn = [(x, z) for x in range(96, 140) for z in range(-18, 31) if not (x <= 106 and 2 <= z <= 12)]
    rng.shuffle(lawn)
    spots = []                                                     # (x, z, rayon) deja pris

    def far(x, z, gap):
        return all(math.hypot(x - sx, z - sz) >= gap + sr for (sx, sz, sr) in spots)

    n = 0
    for (x, z) in lawn:                                            # arbres : pelouse de 5 x 5 libre
        if n < 9 and free(x, z, 2) and far(x, z, 4):
            tree(x, z, rng.choice((5, 5, 6)), rng.choice(("oak", "birch")))
            spots.append((x, z, 2.5))
            n += 1
    n = 0
    for (x, z) in lawn:                                            # buissons
        if n < 10 and free(x, z, 1) and far(x, z, 1.5) and (x, z) not in i.taken:
            shrub(x, z, rng.choice(("oak", "birch")))
            spots.append((x, z, 1.5))
            n += 1
    for t in ("banc_pierre", "brouette", "mandragore", "mandragore", "tonneau", "seau", "botte_foin", "panier", "epouvantail"):
        for (x, z) in lawn:                                        # objets de jardinier
            if free(x, z, 1) and far(x, z, 1.2) and (x, z) not in i.taken:
                i.put(t, x + 0.5, z + 0.5, rng.choice((0, 90, 180, -90, 30, -40)))
                spots.append((x, z, 1.0))
                break
        else:
            i.errs.append(f"est : pas de place pour {t}")
    # fleurs et herbes sur toute la pelouse libre
    done = tries = 0
    while done < 110 and tries < 6000:
        tries += 1
        x, z = rng.randint(96, 138), rng.randint(-17, 29)
        if (x, z) in i.taken or (x, G + 1, z) in edits or not free(x, z) or any(abs(x + 0.5 - p[1]) < 1.2 and abs(z + 0.5 - p[3]) < 1.2 for p in i.place):
            continue
        edits[(x, G + 1, z)] = rng.choice(FLOWERS if done % 3 == 0 else GRASS)
        i.taken.add((x, z))
        done += 1
    i.cur = i_cur
    return i


def vue(cur, place, x0, x1, z0, z1):
    print("      " + "".join(str(abs(x) // 10 % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
    print("      " + "".join(str(abs(x) % 10) for x in range(x0, x1 + 1)))
    models = {(math.floor(p[1]), math.floor(p[3])): p[0] for p in place}
    for z in range(z0, z1 + 1):
        line = ""
        for x in range(x0, x1 + 1):
            top = None
            for y in range(G + 16, G - 1, -1):
                b = cur(x, y, z)
                if not lib.empty(b):
                    top = (y, b)
                    break
            if (x, z) in models and (top is None or top[0] <= G + 1):
                line += models[(x, z)][0].upper()
            elif top is None:
                line += " "
            elif top[1] == "grass_block":
                line += ","
            elif top[0] == G:
                line += {"dirt_path": ":", "stone_bricks": "#", "polished_andesite": "+", "cobblestone": "#", "coarse_dirt": ";",
                         "podzol": ";", "rooted_dirt": ";", "dirt": ",", "spruce_planks": "=", "dark_oak_planks": "="}.get(top[1], "?")
            else:
                line += "%" if "leaves" in top[1] else "f" if "fence" in top[1] else "l" if "lantern" in top[1] else \
                    "p" if top[1] == "pumpkin" else "'" if top[1] in ponts.SOFT + tuple(FLOWERS) else \
                    "^" if "tiles" in top[1] or "planks" in top[1] else "O" if "sandstone" in top[1] or "brick" in top[1] else large.gtop(top[1])
        print(f"{z:5d} {line}")


BOXES = {"nord": (-14, 36, -122, -86), "sud": (-12, 52, 83, 125)}      # les iles seules, sans les ponts


def same(a, b):
    """Meme bloc, a l'herbe pres (l'herbe couverte devient de la terre, et inversement)."""
    na, nb = a.split("[")[0], b.split("[")[0]
    return a == b or {na, nb} <= {"grass_block", "dirt"} or (lib.empty(na) and lib.empty(nb))


if __name__ == "__main__":
    import re
    live = large.Wide()
    edits, notes = ponts.build()
    a, b = nord(edits), sud(edits)
    for i in (a, b):
        i.check()
    old = {}
    for l in open(os.path.join(lib.ROOT, "maps", "skydefender", "sortie", "furniture_import_iles.yml"), encoding="utf-8"):
        m = re.match(r'\s*- \{at: \[(-?\d+), (-?\d+), (-?\d+)\], set: "(.*)"\}', l)
        if m:
            old[(int(m[1]), int(m[2]), int(m[3]))] = m[4]
    # ce qui doit changer sur la carte en ligne pour arriver au nouveau dessin
    out_edits = collections.OrderedDict()
    for pos in list(old) + list(edits):
        if pos in out_edits:
            continue
        want = edits.get(pos, W.at(*pos))
        if not same(live.at(*pos), want):
            out_edits[pos] = want
    east_edits = collections.OrderedDict()
    c = est(live, east_edits)
    c.check_live = None
    errs = a.errs + b.errs + c.errs
    for (t, x, y, z, yaw) in c.place:                                   # appui et place libres sur la carte en ligne
        q = (math.floor(x), int(y), math.floor(z))
        if not lib.empty(east_edits.get(q, live.at(*q)).split("[")[0]) and east_edits.get(q, live.at(*q)).split("[")[0] not in ponts.SOFT:
            errs.append(f"est : {t} {q} occupe")
        elif live.b(q[0], q[1], q[2]) in ponts.SOFT:
            east_edits[q] = "air"
    for pos, s in east_edits.items():
        cur = live.b(*pos)
        if not (lib.empty(cur) or cur in ponts.SOFT or (cur == "grass_block" and s == "dirt")):
            errs.append(f"est : {s} en {pos} sur {cur}")
    print(f"blocs a changer : nord et sud {len(out_edits)} (dessin complet : {len(edits)}), est {len(east_edits)}")
    for i in (a, b, c):
        print(i.name, len(i.place), "modeles :", collections.Counter(p[0] for p in i.place).most_common())
    print("ERREURS :", errs if errs else "aucune")
    vue(a.cur, a.place, -13, 34, -121, -86)
    vue(b.cur, b.place, -11, 51, 82, 124)
    vue(lambda x, y, z: east_edits.get((x, y, z), live.at(x, y, z)).split("[")[0], c.place, 95, 139, -18, 31)
    if not errs:
        out = ["# Iles nord et sud : structure centrale (rotonde, cabane) et decors refaits ; ile est : verdure autour de la serre.",
               "# Ecrit le 2026-12-03. Les objets 3D des iles nord et sud sont retires puis reposes.", "blocks:"]
        for (x, y, z), s in list(out_edits.items()) + list(east_edits.items()):
            out.append(f"  - {{at: [{x}, {y}, {z}], set: \"{s}\"}}")
        out.append("clear:")
        for (x0, x1, z0, z1) in BOXES.values():
            out.append(f"  - {{from: [{x0}, 190, {z0}], to: [{x1}, 212, {z1}]}}")
        out.append("place:")
        for i in (a, b, c):
            out.append(f"  # ile {i.name}")
            for (t, x, y, z, yaw) in i.place:
                out.append(f"  - {{type: {t}, pos: [{lib.fmt(x)}, {lib.fmt(y)}, {lib.fmt(z)}], yaw: {lib.fmt(yaw)}}}")
        for p in (os.path.join(lib.DATA, "furniture_import_iles2.yml"), os.path.join(lib.ROOT, "maps", "skydefender", "sortie", "furniture_import_iles2.yml")):
            open(p, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
        print("ecrit :", len(out_edits) + len(east_edits), "blocs,", len(a.place) + len(b.place) + len(c.place), "modeles")
