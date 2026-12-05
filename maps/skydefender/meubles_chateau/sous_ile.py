"""Chemins de terre et lumieres au sol, sous l'ile (python sous_ile.py [images]).

L'ombre de l'ile laisse le parc dans le noir : des monstres y apparaissent en plein jour. Le plugin interdit deja ces
apparitions (PveSafety.underIsland) ; ce script donne au lieu l'air d'un parc habite et bien eclaire : chemins de terre
en etoile depuis le cercle de pierres, lumieres de huit sortes (reverberes, potences, lanternes sur muret ou sur
souche, torches sur pierre, citrouilles, feux de camp, lanternes pendues dans les arbres) semees au hasard, sans
alignement, jusqu'a ce que tout le sol naturel a l'ombre soit au niveau 5 au moins (calcul de propagation).
Ecrit maps/skydefender/sortie/furniture_import_sous_ile.yml (blocs seulement).
"""
import collections
import math
import os
import pickle
import random
import sys

import numpy as np

import lib

GB = (-110, 170, 60, 141, -150, 150)             # emprise du sol (cache sol.pkl) : x0, x1, y0, y1, z0, z1
IB = (-70, 150, 140, 280, -140, 140)             # emprise de l'ile (cache large.pkl)
MARGIN = 8                                        # l'ombre deborde de quelques blocs
NATURAL = ("grass_block", "dirt", "coarse_dirt", "podzol", "moss_block", "mud", "snow_block", "stone", "gravel", "sand",
           "rooted_dirt", "andesite", "cobblestone", "mossy_cobblestone", "dirt_path", "packed_mud", "tuff")
PATHABLE = ("grass_block", "dirt", "coarse_dirt", "podzol", "moss_block", "rooted_dirt", "snow_block")
SEE = ("leaves", "glass", "fence", "wall", "lantern", "torch", "carpet", "door", "ladder", "vine", "water", "snow", "pane",
       "bars", "chain", "sign", "banner", "campfire", "button", "rail", "lily", "seagrass", "kelp", "sapling", "mushroom",
       "tulip", "bush", "roots", "dripleaf", "petals", "moss_carpet", "cobweb", "candle", "head", "skull", "pot", "rod")
PLANTS = ("short_grass", "tall_grass", "fern", "large_fern", "dandelion", "poppy", "blue_orchid", "oxeye_daisy", "cornflower",
          "azure_bluet", "allium", "wildflowers", "snow", "dead_bush", "orange_tulip", "red_tulip", "white_tulip", "pink_tulip",
          "lily_of_the_valley", "sweet_berry_bush", "brown_mushroom", "red_mushroom", "pink_petals", "leaf_litter", "bush",
          "firefly_bush", "moss_carpet")
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"
FENCE_WET = "spruce_fence[east=false,north=false,south=false,waterlogged=true,west=false]"
WALL = "mossy_cobblestone_wall[east=none,north=none,south=none,up=true,waterlogged=false,west=none]"
LANTERN = "lantern[hanging=false,waterlogged=false]"
# chemins : du cercle de pierres vers les quatre bords, la cabane de Hagrid, le saule cogneur et la Chambre des Secrets
PATHS = [[(0, -7), (4, -60), (10, -128)], [(7, 0), (70, 4), (150, 7)], [(0, 7), (8, 50), (14, 80), (18, 132)],
         [(-7, 0), (-50, -4), (-88, 0)], [(-5, 5), (-30, 30), (-56, 52)], [(5, -5), (35, -28), (62, -46)],
         [(-56, 52), (-30, 76), (14, 80)], [(62, -46), (84, -20), (70, 4)]]


def load(name):
    names, grid = pickle.load(open(os.path.join(lib.DATA, name), "rb"))
    return [n.split("[")[0] for n in names], names, grid


class Sol:
    def __init__(self):
        self.base, self.names, self.g = load("sol.pkl")
        ibase, _, ig = load("large.pkl")
        assert self.g.shape == (GB[3] - GB[2] + 1, GB[5] - GB[4] + 1, GB[1] - GB[0] + 1), self.g.shape
        assert ig.shape == (IB[3] - IB[2] + 1, IB[5] - IB[4] + 1, IB[1] - IB[0] + 1), ig.shape
        solid_i = ~np.array([lib.empty(n) for n in ibase])[ig]
        over = solid_i[160 - IB[2]:].any(axis=0)                      # [z, x] ; y >= 160 : l'ile, pas les grands arbres du sol
        self.shade = np.zeros(self.g.shape[1:], bool)
        self.shade[IB[4] - GB[4]:IB[5] - GB[4] + 1, IB[0] - GB[0]:IB[1] - GB[0] + 1] = over
        core = self.shade.copy()                                      # les anneaux de glace, fins, ne font pas d'ombre :
        for dz in range(-2, 3):                                       # on ne garde que ce qui fait 5 blocs de large
            for dx in range(-2, 3):
                core &= np.roll(np.roll(self.shade, dz, 0), dx, 1)
        s = core.copy()
        R = MARGIN + 2
        for dz in range(-R, R + 1):                                   # puis dilatation ronde
            for dx in range(-R, R + 1):
                if dx * dx + dz * dz <= R * R:
                    s |= np.roll(np.roll(core, dz, 0), dx, 1)
        self.shade = s
        self.clear = np.array([lib.empty(n) or any(k in n for k in SEE) or n in PLANTS for n in self.base])  # laisse passer la lumiere
        self.edits = collections.OrderedDict()
        self.light = np.zeros(self.g.shape, np.int8)
        self.lamps = []
        self.rng = random.Random(1997)
        self.kinds = collections.Counter()

    def inb(self, x, y, z):
        return GB[0] <= x <= GB[1] and GB[2] <= y <= GB[3] and GB[4] <= z <= GB[5]

    def b(self, x, y, z):
        if (x, y, z) in self.edits:
            return self.edits[(x, y, z)].split("[")[0]
        return self.base[self.g[y - GB[2], z - GB[4], x - GB[0]]] if self.inb(x, y, z) else "air"

    def shaded(self, x, z):
        return GB[0] <= x <= GB[1] and GB[4] <= z <= GB[5] and bool(self.shade[z - GB[4], x - GB[0]])

    def ground(self, x, z):
        """Niveau du sol : bloc plein le plus haut, feuillages et troncs ignores. None sous l'eau ou hors emprise."""
        for y in range(GB[3] - 2, GB[2], -1):
            b = self.b(x, y, z)
            if lib.empty(b) or b in PLANTS or "leaves" in b:
                continue
            if "log" in b or b.endswith("_wood"):
                if "leaves" in self.b(x, y + 1, z) or "log" in self.b(x, y - 1, z) or lib.empty(self.b(x, y - 1, z)):
                    return None                                       # un arbre
            return y
        return None

    def free(self, x, y, z):
        b = self.b(x, y, z)
        return lib.empty(b) or b in PLANTS

    def see(self, x, y, z):
        if (x, y, z) in self.edits:
            n = self.edits[(x, y, z)].split("[")[0]
            return lib.empty(n) or any(k in n for k in SEE)
        return bool(self.clear[self.g[y - GB[2], z - GB[4], x - GB[0]]])

    def shine(self, x, y, z, level=15):
        """Propage la lumiere d'une source (parcours en largeur, comme le jeu)."""
        L = self.light
        todo = collections.deque([(x, y, z, level)])
        L[y - GB[2], z - GB[4], x - GB[0]] = level
        while todo:
            x, y, z, v = todo.popleft()
            if v <= 1:
                continue
            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)):
                a, b, c = x + dx, y + dy, z + dz
                if self.inb(a, b, c) and L[b - GB[2], c - GB[4], a - GB[0]] < v - 1 and self.see(a, b, c):
                    L[b - GB[2], c - GB[4], a - GB[0]] = v - 1
                    todo.append((a, b, c, v - 1))

    def lit(self, x, y, z):
        return int(self.light[y - GB[2], z - GB[4], x - GB[0]])

    # ── poses ──
    def path(self, pts, width=1):
        cells = []
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            n = int(max(abs(x1 - x0), abs(z1 - z0)) * 2) + 1
            for i in range(n + 1):
                t = i / n
                x, z = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t
                d = math.hypot(x1 - x0, z1 - z0)
                wob = 2.2 * math.sin(t * math.pi) * math.sin(t * d / 9.0)      # leger serpentin, nul aux extremites
                x, z = x - (z1 - z0) / d * wob, z + (x1 - x0) / d * wob
                cells.append((x, z, (x1 - x0) / d, (z1 - z0) / d))
        done = 0
        for (x, z, ux, uz) in cells:
            for a in range(-width, width + 1):
                for b in range(-width, width + 1):
                    if a * a + b * b > width * width + 1:
                        continue
                    q = (round(x) + a, round(z) + b)
                    if not self.shaded(*q):
                        continue
                    g = self.ground(*q)
                    if g is None or self.b(q[0], g, q[1]) not in PATHABLE or not self.free(q[0], g + 1, q[1]) or not self.free(q[0], g + 2, q[1]):
                        continue
                    self.edits[(q[0], g, q[1])] = "dirt_path"
                    for y in (g + 1, g + 2):
                        if not lib.empty(self.b(q[0], y, q[1])):
                            self.edits[(q[0], y, q[1])] = "air"
                    done += 1
        posts, last, side, gap = 0, None, 1, 8
        for (x, z, ux, uz) in cells:                                  # reverberes : ecart et recul irreguliers
            if last is not None and math.hypot(x - last[0], z - last[1]) < gap:
                continue
            back = width + self.rng.choice((1, 2, 2, 3))
            q = (round(x - uz * back * side), round(z + ux * back * side))
            if self.put(self.rng.choice(("reverbere", "reverbere", "potence", "muret")), *q):
                posts, last, gap = posts + 1, (x, z), self.rng.uniform(6, 11)
                side = side if self.rng.random() < 0.3 else -side
        return done, posts

    def site(self, x, z, h=5):
        """Sol naturel degage ou planter une lumiere : rend son niveau."""
        if not self.shaded(x, z):
            return None
        g = self.ground(x, z)
        if g is None or self.b(x, g, z) not in NATURAL or (x, g, z) in self.edits:
            return None
        if not all(self.free(x, y, z) for y in range(g + 1, g + 1 + h)):
            return None
        return g

    def lamp(self, x, y, z, kind, level=15):
        self.shine(x, y, z, level)
        self.lamps.append((x, y, z, kind))
        self.kinds[kind] += 1

    def put(self, kind, x, z):
        """Pose une lumiere d'un des modeles ; False si la place manque."""
        rng, E = self.rng, self.edits
        if kind == "arbre":                                           # lanterne pendue sous un feuillage
            g = self.ground(x, z) if self.shaded(x, z) else None
            if g is None:
                # sous un arbre, ground() rend None au tronc seulement ; ici on veut une case de sol sous les feuilles
                return False
            for y in range(g + 3, g + 7):
                if "leaves" in self.b(x, y + 1, z) and all(lib.empty(self.b(x, k, z)) for k in range(g + 2, y + 1)):
                    E[(x, y, z)] = "lantern[hanging=true,waterlogged=false]"
                    self.lamp(x, y, z, kind)
                    return True
            return False
        g = self.site(x, z, 6 if kind == "potence" else 5)
        if g is None:
            return False
        if kind == "reverbere":
            for y in (g + 1, g + 2, g + 3):
                E[(x, y, z)] = FENCE
            E[(x, g + 4, z)] = LANTERN
            self.lamp(x, g + 4, z, kind)
        elif kind == "potence":                                       # grand poteau, lanterne pendue a un bras
            arms = [(a, b, n1, n2) for (a, b, n1, n2) in ((1, 0, "east", "west"), (-1, 0, "west", "east"), (0, 1, "south", "north"), (0, -1, "north", "south"))
                    if all(self.free(x + a, y, z + b) for y in range(g + 1, g + 6))]
            if not arms:
                return False
            a, b, n1, n2 = rng.choice(arms)
            for y in range(g + 1, g + 5):
                E[(x, y, z)] = FENCE
            st = {k: "false" for k in ("east", "north", "south", "west")}
            E[(x, g + 5, z)] = "spruce_fence[east={east},north={north},south={south},waterlogged=false,west={west}]".format(**dict(st, **{n1: "true"}))
            E[(x + a, g + 5, z + b)] = "spruce_fence[east={east},north={north},south={south},waterlogged=false,west={west}]".format(**dict(st, **{n2: "true"}))
            E[(x + a, g + 4, z + b)] = "lantern[hanging=true,waterlogged=false]"
            self.lamp(x + a, g + 4, z + b, kind)
        elif kind == "muret":
            E[(x, g + 1, z)] = WALL
            E[(x, g + 2, z)] = LANTERN
            self.lamp(x, g + 2, z, kind)
        elif kind == "souche":
            E[(x, g + 1, z)] = rng.choice(("oak_log[axis=y]", "spruce_log[axis=y]", "stripped_oak_log[axis=y]"))
            E[(x, g + 2, z)] = LANTERN
            self.lamp(x, g + 2, z, kind)
        elif kind == "torche":                                        # pierre moussue et torche
            E[(x, g + 1, z)] = rng.choice(("mossy_cobblestone", "cobblestone", "mossy_stone_bricks"))
            E[(x, g + 2, z)] = "torch"
            self.lamp(x, g + 2, z, kind, 14)
        elif kind == "citrouille":
            E[(x, g + 1, z)] = f"jack_o_lantern[facing={rng.choice(('north', 'south', 'east', 'west'))}]"
            self.lamp(x, g + 1, z, kind)
        elif kind == "feu":                                           # feu de camp et deux rondins pour s'asseoir
            if not all(self.site(x + a, z + b, 3) == g for a in (-2, 0, 2) for b in (-2, 0, 2)):
                return False
            E[(x, g + 1, z)] = "campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]"
            seats = [(2, 0, "z"), (-2, 0, "z"), (0, 2, "x"), (0, -2, "x")]
            rng.shuffle(seats)
            for (a, b, ax) in seats[:rng.choice((2, 3))]:
                E[(x + a, g + 1, z + b)] = f"spruce_log[axis={ax}]"
            self.lamp(x, g + 1, z, kind)
        else:
            raise ValueError(kind)
        return True

    def targets(self):
        """Cases ou un monstre pourrait apparaitre : air au-dessus d'un sol naturel plein, a l'ombre."""
        out = []
        for z in range(GB[4] + 1, GB[5]):
            for x in range(GB[0] + 1, GB[1]):
                if self.shaded(x, z):
                    g = self.ground(x, z)
                    if g is not None and self.b(x, g, z) in NATURAL and self.free(x, g + 1, z):
                        out.append((x, g + 1, z))
        return out

    def far(self, x, z, d):
        return all((x - a) ** 2 + (z - c) ** 2 >= d * d for (a, b, c, k) in self.lamps)

    KINDS = (("muret", 22), ("souche", 20), ("reverbere", 18), ("torche", 16), ("citrouille", 10), ("potence", 10), ("feu", 4))

    def pick(self):
        return self.rng.choices([k for k, w in self.KINDS], [w for k, w in self.KINDS])[0]

    def fill(self, floor=5):
        """Lumieres semees au hasard, a distance irreguliere les unes des autres, puis la ou il fait encore sombre."""
        rng = self.rng
        cells = self.targets()
        rng.shuffle(cells)
        for (x, y, z) in cells:                                       # lanternes pendues dans les arbres
            if self.far(x, z, rng.uniform(7, 12)):
                self.put("arbre", x, z)
        for (x, y, z) in cells:                                       # semis : chaque lumiere garde ses distances, jamais les memes
            if self.lit(x, y, z) < 11 and self.far(x, z, rng.uniform(6, 10)):
                k = self.pick()
                if k == "feu" and not all((x - a) ** 2 + (z - c) ** 2 >= 900 for (a, b, c, kk) in self.lamps if kk == "feu"):
                    k = "souche"
                self.put(k, x, z) or self.put("muret", x, z)
        left = [t for t in cells if self.lit(*t) < floor]             # retouches : plus de coin sombre
        while left:
            dark = set((t[0], t[2]) for t in left)                     # au coeur de la plus grande poche sombre
            x, y, z = max(left, key=lambda t: sum((t[0] + a, t[2] + b) in dark for a in range(-4, 5, 2) for b in range(-4, 5, 2)) + rng.random())
            ok = False
            for _ in range(6):
                a, b = x + rng.randint(-2, 2), z + rng.randint(-2, 2)
                if self.put(self.pick() if _ < 3 else "muret", a, b):
                    ok = True
                    break
            if self.lit(x, y, z) < floor and not self.put("muret", x, z) or self.lit(x, y, z) < floor:
                self.light[y - GB[2], z - GB[4], x - GB[0]] = -1      # recoin que rien n'eclaire : on passe
                self.skipped += 1
            left = [t for t in left if 0 <= self.lit(*t) < floor]

    skipped = 0


def run():
    s = Sol()
    report = []
    cells = posts = 0
    for p in PATHS:
        c, k = s.path(p)
        cells, posts = cells + c, posts + k
    report.append(f"chemins : {cells} cases de terre battue, {posts} lumieres le long des chemins")
    s.fill()
    after = s.targets()
    lv = [max(0, s.lit(*t)) for t in after]
    n = len(lv)
    report.append(f"{len(s.lamps)} lumieres : " + ", ".join(f"{v} {k}" for k, v in s.kinds.most_common()))
    report.append(f"sol naturel a l'ombre : {n} cases ; lumiere moyenne {sum(lv) / n:.1f} sur 15 ; "
                  f"niveau 8 ou plus : {100 * sum(v >= 8 for v in lv) / n:.0f} % ; sous 6 : {sum(v < 6 for v in lv)} cases ; "
                  f"noir complet : {sum(v == 0 for v in lv)} cases")
    errs = []
    for (x, y, z), st in s.edits.items():
        cur = s.base[s.g[y - GB[2], z - GB[4], x - GB[0]]]
        if st == "dirt_path":
            if cur not in PATHABLE:
                errs.append(f"chemin sur {cur} en {x, y, z}")
        elif not (lib.empty(cur) or cur in PLANTS):
            errs.append(f"{st.split('[')[0]} sur {cur} en {x, y, z}")
    return s, report, errs


def write(s):
    out = ["# Sous l'ile : chemins de terre battue, reverberes et lanternes sur muret (aucun objet 3D).",
           "# Ecrit par maps/skydefender/meubles_chateau/sous_ile.py.", "blocks:"]
    for (x, y, z), st in s.edits.items():
        out.append(f"  - {{at: [{x}, {y}, {z}], set: \"{st}\"}}")
    for p in (os.path.join(lib.DATA, "furniture_import_sous_ile.yml"),
              os.path.join(lib.ROOT, "maps", "skydefender", "sortie", "furniture_import_sous_ile.yml")):
        open(p, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    return len(s.edits)


def image(s):
    """Vue de dessus du sol sous l'ile : chemins, lumieres et niveau d'eclairage."""
    from PIL import Image
    K = 4
    W, H = GB[1] - GB[0] + 1, GB[5] - GB[4] + 1
    im = Image.new("RGB", (W * K, H * K), (10, 10, 16))
    px = im.load()
    col = {"grass_block": (74, 120, 62), "dirt_path": (176, 140, 84), "water": (52, 96, 170), "mud": (70, 60, 62),
           "coarse_dirt": (110, 84, 60), "podzol": (96, 70, 44), "moss_block": (90, 122, 50), "snow_block": (236, 240, 244),
           "stone": (120, 120, 124)}
    lamps = {(x, z): k for (x, y, z, k) in s.lamps}
    for z in range(GB[4], GB[5] + 1):
        for x in range(GB[0], GB[1] + 1):
            top = None
            for y in range(GB[3] - 2, GB[2], -1):
                b = s.b(x, y, z)
                if not (lib.empty(b) or b in PLANTS):
                    top = (y, b)
                    break
            if top is None:
                continue
            y, b = top
            c = col.get(b, (58, 96, 48) if "leaves" in b else (100, 78, 52) if "log" in b or "planks" in b or "wood" in b else (128, 126, 130))
            lv = max(s.lit(x, min(y + 1, GB[3]), z), s.lit(x, y, z))
            f = (0.25 + 0.75 * min(1, lv / 12)) if s.shaded(x, z) else 1.0
            c = tuple(int(v * f) for v in c)
            if (x, z) in lamps:
                c = (255, 214, 90) if lamps[(x, z)] in ("reverbere", "potence") else (255, 120, 40) if lamps[(x, z)] == "feu" else (255, 170, 60)
            for a in range(K):
                for d in range(K):
                    px[(x - GB[0]) * K + a, (z - GB[4]) * K + d] = c
    os.makedirs(os.path.join(lib.ROOT, "build", "tmp", "iles"), exist_ok=True)
    p = os.path.join(lib.ROOT, "build", "tmp", "iles", "sous_ile.png")
    im.save(p)
    print(p)


if __name__ == "__main__":
    s, report, errs = run()
    print("\n".join(report))
    print("ERREURS :", errs[:20] if errs else "aucune", f"({len(errs)})" if errs else "")
    if not errs:
        print("ecrit :", write(s), "blocs")
    if "images" in sys.argv:
        image(s)
