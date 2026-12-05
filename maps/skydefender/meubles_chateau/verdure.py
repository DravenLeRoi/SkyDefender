"""Vegetation des quatre iles dans le style de l'ile principale, cabane de l'ile sud et interieur de la tour de l'horloge.

python verdure.py          ecrit maps/skydefender/sortie/furniture_import_verdure.yml (et build/tmp/salle)
python verdure.py images   ecrit en plus les vues de build/tmp/iles

Style releve sur l'ile principale : sapins (tronc de 8 a 10, couronnes alternees), buissons de feuilles de sapin et
de bouleau, herbe courte sur 19 % de la pelouse, fleurs sur 7 % (orchidees bleues, fleurs des champs, coquelicots).
Chaque ile est completee jusqu'a ces densites, case de 10 x 10 par case de 10 x 10, puis recoit arbres, buissons et
plantes 3D espaces regulierement : l'aspect est le meme partout. Rien de dur n'est remplace : on ne pose que sur la
pelouse a ciel ouvert, a l'ecart des murs, des chemins et des tetes de pont.
"""
import collections
import math
import os
import random
import re
import sys

import large
import lib
import ponts
import iles
import tour_horloge

FLOWERS = ("blue_orchid", "wildflowers", "poppy", "dandelion")
FOREIGN = {"cornflower": "blue_orchid", "allium": "wildflowers", "oxeye_daisy": "wildflowers", "azure_bluet": "poppy",
           "fern": "short_grass"}
GRASSES = ("short_grass", "tall_grass", "fern")
SOFT = GRASSES + FLOWERS + tuple(FOREIGN) + ("large_fern",)
ponts.SOFT = tuple(set(ponts.SOFT) | set(SOFT))
LAWN_Y = range(188, 194)
T = 10                                            # cote d'une case de densite
GRASS_RATE, FLOWER_RATE = 0.19, 0.07
LEAF = "{}_leaves[distance=1,persistent=true,waterlogged=false]"
# couronnes d'un sapin de l'ile, du bas vers le haut : (hauteur sous le sommet du tronc, forme, rayon)
SPRUCE = ((-6, "losange", 3), (-5, "losange", 2), (-4, "rond", 2), (-3, "losange", 2), (-2, "carre", 1), (-1, "losange", 1),
          (0, "carre", 1), (1, "losange", 1), (2, "point", 0), (3, "point", 0))

ZONES = {  # nom : (x0, x1, z0, z1), bandes a garder degagees (tetes de pont, allees), objets du lieu
    "principale": ((-70, 90, -70, 72), [(5, 15, -69, -57), (13, 23, 57, 69), (68, 81, 2, 12)], []),
    "nord": ((-14, 36, -122, -86), [(5, 15, -98, -80)], []),
    "sud": ((-12, 52, 83, 125), [(13, 23, 83, 98)], []),
    "est": ((94, 142, -22, 34), [(97, 109, 2, 12)],
            ["banc_pierre", "brouette", "mandragore", "mandragore", "seau", "botte_foin", "panier", "epouvantail", "tonneau"]),
}
# cases de pelouse par arbre, par buisson, par plante 3D ; rayon de pelouse libre et ecart entre deux arbres ; ecart
# entre deux plantes 3D, entre deux buissons. L'ile de la serre est etroite autour de la verriere : memes plantes, plus serrees.
DENSITY = {"principale": (300, 130, 110, 3, 12, 8, 9), "nord": (300, 130, 110, 3, 12, 8, 9), "sud": (300, 130, 110, 3, 12, 8, 9),
           "est": (120, 45, 28, 2, 8, 4, 5)}
PLANTS = (["buisson"] * 3 + ["buisson_fleuri"] * 2 + ["fougere"] * 3 + ["massif_fleurs"] * 3 + ["champignons"] * 2
          + ["souche"] + ["rocher"] * 2 + ["arbuste"] * 2)
SHADE = ["fougere", "fougere", "champignons", "souche"]


def flower(rng):
    k = rng.choices(FLOWERS, (40, 30, 25, 5))[0]
    if k == "wildflowers":
        return f"wildflowers[facing={rng.choice(('north', 'south', 'east', 'west'))},flower_amount={rng.randint(1, 4)}]"
    return k


class Monde:
    """La carte en ligne et les retouches deja decidees par-dessus."""

    def __init__(self, live):
        self.live, self.edits = live, collections.OrderedDict()
        self.models = []                           # (type, x, y, z, yaw) poses par ce script
        self.kept = registry()                     # objets deja en ligne et conserves

    def at(self, x, y, z):
        return self.edits.get((x, y, z), self.live.at(x, y, z))

    def b(self, x, y, z):
        return self.at(x, y, z).split("[")[0]

    def free(self, x, y, z):
        b = self.b(x, y, z)
        return lib.empty(b) or b in SOFT

    def lawn(self, x, z):
        """Niveau de la pelouse a ciel ouvert en (x, z), ou None. Le second resultat dit s'il y a du feuillage au-dessus."""
        for g in LAWN_Y:
            if self.b(x, g, z) == "grass_block" and self.free(x, g + 1, z):
                shade = False
                for y in range(g + 2, min(g + 18, 214)):
                    b = self.b(x, y, z)
                    if "leaves" in b:
                        shade = True
                    elif not lib.empty(b):
                        return None, False
                return g, shade
        return None, False


def registry():
    out = []
    for l in open(os.path.join(lib.DATA, "furniture_placed.yml"), encoding="utf-8"):
        m = re.match(r"- [^;]+;([^;]+);([-\d.]+);([-\d.]+);([-\d.]+);([-\d.]+)", l)
        if m:
            out.append((m[1], float(m[2]), float(m[3]), float(m[4]), float(m[5])))
    return out


def sud_v2(w):
    """Cabane, enclos et jardin de l'ile sud (iles.sud) : seulement ce qui differe de la carte en ligne."""
    iles.FLOWERS = ["blue_orchid", "blue_orchid", "poppy", "dandelion", "wildflowers[facing=north,flower_amount=2]",
                    "wildflowers[facing=east,flower_amount=3]"]
    iles.GRASS = ["short_grass"]
    edits, _ = ponts.build()
    isle = iles.sud(edits)
    isle.check()
    x0, x1, z0, z1 = ZONES["sud"][0]
    inside = lambda p: x0 <= p[0] <= x1 and z0 <= p[2] <= z1
    old = []
    for l in open(os.path.join(lib.ROOT, "maps", "skydefender", "sortie", "furniture_import_iles.yml"), encoding="utf-8"):
        m = re.match(r'\s*- \{at: \[(-?\d+), (-?\d+), (-?\d+)\], set: "(.*)"\}', l)
        if m:
            old.append((int(m[1]), int(m[2]), int(m[3])))
    n = 0
    for pos in old + list(edits):
        if inside(pos) and pos not in w.edits:
            want = edits.get(pos, ponts.W.at(*pos))
            if not iles.same(w.live.at(*pos), want):
                w.edits[pos] = want
                n += 1
    w.kept = [p for p in w.kept if not (x0 <= p[1] <= x1 and z0 <= p[3] <= z1 and 190 <= p[2] <= 212)]
    w.models += isle.place
    return isle, n


class Zone:
    def __init__(self, name, w, seed):
        self.name, self.w, self.rng = name, w, random.Random(seed)
        (self.x0, self.x1, self.z0, self.z1), self.clear, self.props = ZONES[name]
        self.props = list(self.props)
        self.per_tree, self.per_bush, self.per_plant, self.tree_r, self.tree_d, self.plant_d, self.bush_d = DENSITY[name]
        self.cols = {}                             # (x, z) -> (niveau, ombre) de la pelouse
        for x in range(self.x0, self.x1 + 1):
            for z in range(self.z0, self.z1 + 1):
                g, shade = w.lawn(x, z)
                if g is not None:
                    self.cols[(x, z)] = (g, shade)
        self.taken = set()                         # cases prises par un arbre, un buisson ou un objet
        for (t, x, y, z, yaw) in w.kept + w.models:
            if 188 <= y <= 196:
                for a in (-1, 0, 1):
                    for b in (-1, 0, 1):
                        self.taken.add((math.floor(x) + a, math.floor(z) + b))
        self.trees, self.bushes, self.objs = [], [], [(x, z) for (t, x, y, z, yaw) in w.kept + w.models if 188 <= y <= 196]
        for x in range(self.x0 - 12, self.x1 + 13):          # troncs et buissons deja la
            for z in range(self.z0 - 12, self.z1 + 13):
                for g in (191, 190, 189):
                    b = w.b(x, g + 1, z)
                    if ("log" in b or b.endswith("_wood")) and "log" in w.b(x, g + 3, z) + w.b(x, g + 2, z):
                        self.trees.append((x, z))
                        break
                    if "leaves" in b and w.b(x, g, z) in ("grass_block", "dirt"):
                        self.bushes.append((x, z))
                        break
        self.count = collections.Counter()

    def open(self, x, z, r):
        """Pelouse sur tout le carre de rayon r, hors des bandes degagees."""
        if any(a0 <= x <= a1 and b0 <= z <= b1 for (a0, a1, b0, b1) in self.clear):
            return False
        return all((x + a, z + b) in self.cols and (x + a, z + b) not in self.taken
                   for a in range(-r, r + 1) for b in range(-r, r + 1))

    @staticmethod
    def far(x, z, pts, d):
        return all((x - px) ** 2 + (z - pz) ** 2 >= d * d for (px, pz) in pts)

    def order(self):
        c = [p for p in self.cols if self.x0 <= p[0] <= self.x1]
        c.sort()
        self.rng.shuffle(c)
        return c

    # ── arbres : sapins comme ceux de l'ile principale ──
    def spruce(self, x, z):
        w, g = self.w, self.cols[(x, z)][0]
        h = self.rng.choice((8, 9, 10))
        top = g + h
        cells = []
        for (dy, shape, r) in SPRUCE:
            for a in range(-r, r + 1):
                for b in range(-r, r + 1):
                    if shape == "losange" and abs(a) + abs(b) > r:
                        continue
                    if shape == "rond" and abs(a) == r and abs(b) == r:
                        continue
                    if (a, b) == (0, 0) and dy <= 0:
                        continue
                    cells.append((x + a, top + dy, z + b))
        trunk = [(x, y, z) for y in range(g + 1, top + 1)]
        if not all(lib.empty(w.b(*c)) or (c[1] == g + 1 and w.free(*c)) for c in cells + trunk):
            return False
        for c in trunk:
            w.edits[c] = "spruce_log[axis=y]"
        for c in cells:
            w.edits[c] = LEAF.format("spruce")
        self.trees.append((x, z))
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                self.taken.add((x + a, z + b))
        return True

    def bush(self, x, z):
        w, rng = self.w, self.rng
        wood = "birch" if rng.random() < 0.2 else "spruce"
        r = rng.uniform(1.5, 2.3)
        n = 0
        for dy, rr in ((1, r), (2, r - 0.5), (3, r - 1.3)):
            for a in range(-3, 4):
                for b in range(-3, 4):
                    q = (x + a, z + b)
                    if math.hypot(a, b) <= rr + rng.uniform(-0.25, 0.15) and q in self.cols and q not in self.taken:
                        g = self.cols[q][0]
                        if dy == 1 and not w.free(q[0], g + 1, q[1]):
                            continue
                        if dy > 1 and (not lib.empty(w.b(q[0], g + dy, q[1])) or "leaves" not in w.b(q[0], g + dy - 1, q[1])):
                            continue
                        w.edits[(q[0], g + dy, q[1])] = LEAF.format(wood)
                        n += 1
        for a in range(-2, 3):
            for b in range(-2, 3):
                if (x + a, z + b) in self.cols and "leaves" in w.b(x + a, self.cols[(x + a, z + b)][0] + 1, z + b):
                    self.taken.add((x + a, z + b))
        self.bushes.append((x, z))
        return n

    def model(self, t, x, z, yaw=None):
        w, g = self.w, self.cols[(x, z)][0]
        if w.b(x, g + 1, z) in SOFT:
            w.edits[(x, g + 1, z)] = "air"
            if w.b(x, g + 2, z) == "tall_grass":
                w.edits[(x, g + 2, z)] = "air"
        w.models.append((t, x + 0.5, float(g + 1), z + 0.5, float(self.rng.randrange(0, 360, 15) if yaw is None else yaw)))
        self.objs.append((x + 0.5, z + 0.5))
        self.taken.add((x, z))
        self.count[t] += 1

    def grow(self):
        w, rng = self.w, self.rng
        area = len(self.cols)
        # fleurs d'une autre palette (premier decor des iles) : ramenees a celle de l'ile principale
        for (x, z), (g, shade) in self.cols.items():
            b = w.b(x, g + 1, z)
            if b in FOREIGN:
                w.edits[(x, g + 1, z)] = flower(rng) if FOREIGN[b] != "short_grass" else "short_grass"
                self.count["fleurs changees"] += 1
        for (x, z) in self.order():                # objets du lieu (jardinier de la serre)
            if not self.props:
                break
            if self.open(x, z, 1) and not self.cols[(x, z)][1] and self.far(x + 0.5, z + 0.5, self.objs, 6):
                self.model(self.props.pop(0), x, z, rng.choice((0, 90, 180, -90, 30, -45)))
        n = 0
        for (x, z) in self.order():                # arbres
            if n >= area / self.per_tree:
                break
            if self.open(x, z, self.tree_r) and self.far(x, z, self.trees, self.tree_d) and self.far(x, z, self.objs, 3) and self.spruce(x, z):
                n += 1
        self.count["sapins"] = n
        n = 0
        for (x, z) in self.order():                # buissons de feuilles
            if n >= area / self.per_bush:
                break
            if self.open(x, z, 2) and self.far(x, z, self.bushes, self.bush_d) and self.far(x, z, self.trees, 3) \
                    and self.far(x, z, self.objs, 3) and self.bush(x, z):
                n += 1
        self.count["buissons"] = n
        n = 0
        for (x, z) in self.order():                # plantes 3D
            if n >= area / self.per_plant:
                break
            if self.open(x, z, 1) and self.far(x + 0.5, z + 0.5, self.objs, self.plant_d) and self.far(x, z, self.bushes, 2.5):
                under = any("leaves" in w.b(x, y, z) for y in range(self.cols[(x, z)][0] + 2, self.cols[(x, z)][0] + 14))
                t = rng.choice(SHADE if under else PLANTS)
                if t == "arbuste" and not all(lib.empty(w.b(x + a, self.cols[(x, z)][0] + 2, z + b)) for a in (-1, 0, 1) for b in (-1, 0, 1)):
                    t = "fougere"
                self.model(t, x, z)
                n += 1
        # herbes et fleurs : chaque case de 10 x 10 completee jusqu'a la densite de l'ile principale
        tiles = collections.defaultdict(list)
        for p in self.cols:
            tiles[(p[0] // T, p[1] // T)].append(p)
        for key in sorted(tiles):
            cells = tiles[key]
            have_g = sum(1 for (x, z) in cells if w.b(x, self.cols[(x, z)][0] + 1, z) in GRASSES)
            have_f = sum(1 for (x, z) in cells if w.b(x, self.cols[(x, z)][0] + 1, z) in FLOWERS)
            spare = [p for p in sorted(cells) if lib.empty(w.b(p[0], self.cols[p][0] + 1, p[1])) and p not in self.taken
                     and not any(abs(p[0] + 0.5 - ox) < 1 and abs(p[1] + 0.5 - oz) < 1 for (ox, oz) in self.objs)]
            rng.shuffle(spare)
            for _ in range(max(0, round(len(cells) * FLOWER_RATE) - have_f)):
                if spare:
                    x, z = spare.pop()
                    w.edits[(x, self.cols[(x, z)][0] + 1, z)] = flower(rng)
                    self.count["fleurs"] += 1
            for _ in range(max(0, round(len(cells) * GRASS_RATE) - have_g)):
                if spare:
                    x, z = spare.pop()
                    g = self.cols[(x, z)][0]
                    if rng.random() < 0.06 and lib.empty(w.b(x, g + 2, z)):
                        w.edits[(x, g + 1, z)] = "tall_grass[half=lower]"
                        w.edits[(x, g + 2, z)] = "tall_grass[half=upper]"
                    else:
                        w.edits[(x, g + 1, z)] = "short_grass"
                    self.count["herbes"] += 1
        return area


def check(w, pieces):
    """Rien de dur n'est remplace, sauf la ou la cabane de l'ile sud reprend son propre premier decor."""
    errs = [e for p in pieces for e in p.errs]
    x0, x1, z0, z1 = ZONES["sud"][0]
    for (x, y, z), s in w.edits.items():
        cur = w.live.b(x, y, z)
        if lib.empty(cur) or cur in SOFT or (x0 <= x <= x1 and z0 <= z <= z1):
            continue
        errs.append(f"{s.split('[')[0]} en {x, y, z} remplace {cur}")
    seen = {}
    for (t, x, y, z, yaw) in w.models + w.kept:
        k = (round(x * 2), round(y), round(z * 2))
        if k in seen and lib.TYPES.get(t, {}).get("mount") == "floor" and float(y).is_integer() and seen[k] != t:
            errs.append(f"{t} et {seen[k]} au meme endroit {x, y, z}")
        seen[k] = t
    return errs


def run():
    live = large.Wide()
    w = Monde(live)
    pieces = tour_horloge.build(live)
    for p in pieces:
        w.edits.update(p.edits)
    isle, n_sud = sud_v2(w)
    n_models_sud = len(w.models)
    errs = list(isle.errs)
    report = [f"ile sud, cabane et jardin : {n_sud} blocs, {n_models_sud} objets"]
    start = len(w.models)
    for k, name in enumerate(("principale", "nord", "sud", "est")):
        before_b, before_m = len(w.edits), len(w.models)
        z = Zone(name, w, 70 + k)
        area = z.grow()
        report.append(f"{name} : pelouse {area} cases, {len(w.edits) - before_b} blocs, {len(w.models) - before_m} objets 3D ; "
                      + ", ".join(f"{v} {k2}" for k2, v in z.count.most_common()))
    for p in pieces:
        report.append(f"{p.name} : {len(p.place)} objets, {len(p.edits)} blocs")
    errs += check(w, pieces)
    return w, pieces, isle, report, errs, start


def write(w, pieces, isle, start):
    out = ["# Tour de l'horloge meublee, cabane de l'ile sud, vegetation des quatre iles dans le style de l'ile principale.",
           "# Ecrit le 2026-12-03 par maps/skydefender/meubles_chateau/verdure.py.", "blocks:"]
    for (x, y, z), s in w.edits.items():
        out.append(f"  - {{at: [{x}, {y}, {z}], set: \"{s}\"}}")
    x0, x1, z0, z1 = ZONES["sud"][0]
    out += ["clear:", f"  - {{from: [{x0}, 190, {z0}], to: [{x1}, 212, {z1}]}}", "place:"]
    groups = [(f"tour de l'horloge, {p.name}", p.place) for p in pieces]
    groups += [("ile sud", isle.place), ("vegetation", w.models[start:])]
    for name, place in groups:
        out.append(f"  # {name}")
        for (t, x, y, z, yaw) in place:
            out.append(f"  - {{type: {t}, pos: [{lib.fmt(x)}, {lib.fmt(y)}, {lib.fmt(z)}], yaw: {lib.fmt(yaw)}}}")
    for p in (os.path.join(lib.DATA, "furniture_import_verdure.yml"),
              os.path.join(lib.ROOT, "maps", "skydefender", "sortie", "furniture_import_verdure.yml")):
        open(p, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    return len(w.edits), sum(len(g[1]) for g in groups)


if __name__ == "__main__":
    w, pieces, isle, report, errs, start = run()
    print("\n".join(report))
    print("ERREURS :", errs[:40] if errs else "aucune", f"({len(errs)})" if errs else "")
    if not errs:
        print("ecrit : %d blocs, %d objets 3D" % write(w, pieces, isle, start))
    if "images" in sys.argv:
        import vues_verdure
        vues_verdure.shots(w, pieces)
