"""Carte en ligne sur une emprise large (ile principale + les trois iles nord, est, sud) : lecture et vues.

python large.py dessus x0 x1 z0 z1 [ymin ymax]   vue de dessus : bloc le plus haut de chaque colonne
python large.py coupe  x0 x1 z0 z1 y0 y1         plans par couche, avec la liste des blocs
"""
import collections
import os
import pickle
import sys

import lib

BOUNDS = (-70, 150, 140, 280, -140, 140)          # x0, x1, y0, y1, z0, z1


def _build_from(folder):
    """lib._build sur un autre dossier de regions (lib lit toujours DATA/region)."""
    data = lib.DATA
    if os.path.basename(folder) == "region":
        return lib._build()
    import shutil
    import tempfile
    tmp = tempfile.mkdtemp()
    shutil.copytree(folder, os.path.join(tmp, "region"))
    lib.DATA = tmp
    try:
        return lib._build()
    finally:
        lib.DATA = data
        shutil.rmtree(tmp, ignore_errors=True)


class Wide:
    def __init__(self, region="region", cache="large.pkl"):
        """region : dossier des fichiers de region dans build/tmp/salle ; cache : nom du cache a cote."""
        cache = os.path.join(lib.DATA, cache)
        folder = os.path.join(lib.DATA, region)
        src = max(os.path.getmtime(os.path.join(folder, f)) for f in os.listdir(folder))
        if os.path.exists(cache) and os.path.getmtime(cache) > src:
            self.names, self.grid = pickle.load(open(cache, "rb"))
        else:
            old = (lib.X0, lib.X1, lib.Y0, lib.Y1, lib.Z0, lib.Z1, lib.DATA)
            lib.X0, lib.X1, lib.Y0, lib.Y1, lib.Z0, lib.Z1 = BOUNDS
            if region != "region":                       # lib._build lit DATA/region
                import tempfile
                tmp = tempfile.mkdtemp()
                os.symlink(folder, os.path.join(tmp, "region"), target_is_directory=True) if False else None
            try:
                self.names, self.grid = _build_from(folder)
            finally:
                lib.X0, lib.X1, lib.Y0, lib.Y1, lib.Z0, lib.Z1, lib.DATA = old
            pickle.dump((self.names, self.grid), open(cache, "wb"))
        self.base = [n.split("[")[0] for n in self.names]

    def at(self, x, y, z):
        x0, x1, y0, y1, z0, z1 = BOUNDS
        if not (x0 <= x <= x1 and y0 <= y <= y1 and z0 <= z <= z1):
            return "air"
        return self.names[self.grid[y - y0, z - z0, x - x0]]

    def b(self, x, y, z):
        return self.at(x, y, z).split("[")[0]

    def top(self, x, z, ymin=150, ymax=279):
        """(y, bloc) du bloc le plus haut de la colonne, sans compter air, lumiere et barriere."""
        for y in range(ymax, ymin - 1, -1):
            b = self.b(x, y, z)
            if not lib.empty(b):
                return y, b
        return None, "air"


TOPG = [("grass_block", ","), ("dirt", ","), ("podzol", ","), ("moss", ","), ("planks", "="), ("log", "o"), ("wood", "o"),
        ("fence", "f"), ("wall", "w"), ("stairs", "s"), ("slab", "_"), ("leaves", "%"), ("glass", "V"), ("lantern", "l"),
        ("chain", "|"), ("water", "~"), ("farmland", "a"), ("path", ":"), ("trapdoor", "T"), ("sandstone", "S"),
        ("brick", "B"), ("stone", "#"), ("deepslate", "#"), ("andesite", "#"), ("tuff", "#"), ("ice", "i"), ("snow", "i")]


def gtop(b):
    if b == "air":
        return " "
    for k, c in TOPG:
        if k in b:
            return c
    return "?"


def dessus(w, x0, x1, z0, z1, ymin=150, ymax=279, heights=False):
    print("      " + "".join(str(abs(x) // 100 % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
    print("      " + "".join(str(abs(x) // 10 % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
    print("      " + "".join(str(abs(x) % 10) for x in range(x0, x1 + 1)))
    kinds = collections.Counter()
    for z in range(z0, z1 + 1):
        line = ""
        for x in range(x0, x1 + 1):
            y, b = w.top(x, z, ymin, ymax)
            if heights:
                line += " " if y is None else "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"[min(35, max(0, y - 180))]
            else:
                line += gtop(b)
                if gtop(b) == "?":
                    kinds[b] += 1
        print(f"{z:5d} {line}")
    if kinds:
        print("? =", kinds.most_common(15))


def coupe(w, x0, x1, z0, z1, y0, y1):
    items = collections.defaultdict(list)
    for y in range(y0, y1 + 1):
        print(f"=== y={y}")
        print("      " + "".join(str(abs(x) // 10 % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
        print("      " + "".join(str(abs(x) % 10) for x in range(x0, x1 + 1)))
        for z in range(z0, z1 + 1):
            line = ""
            for x in range(x0, x1 + 1):
                s = w.at(x, y, z)
                b = s.split("[")[0]
                c = "." if lib.empty(b) else gtop(b)
                line += c
                if c != ".":
                    items[s].append((x, y, z))
            print(f"{z:5d} {line}")
    print("--- blocs")
    for s, v in sorted(items.items(), key=lambda kv: -len(kv[1])):
        print(f"{s} x{len(v)}")


if __name__ == "__main__":
    w = Wide()
    a = [int(v) for v in sys.argv[2:]]
    if sys.argv[1] == "dessus":
        dessus(w, *a)
    elif sys.argv[1] == "hauteurs":
        dessus(w, *a, heights=True)
    else:
        coupe(w, *a)
