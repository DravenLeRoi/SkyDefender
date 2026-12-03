"""
Meubles 3D du chateau : outils communs.

La carte lue est celle du serveur (modele plugins/SkyDefender/map/region, copie dans build/tmp/salle/region) et le
registre des meubles deja poses (build/tmp/salle/furniture_placed.yml). Chaque piece est decrite dans salles.py :
blocs retires (anciens meubles en blocs), modeles poses. Tout est verifie avant l'ecriture du fichier d'import :
case libre, sol dessous, mur derriere un objet mural, accroche au-dessus d'un objet suspendu, rien de deja pose.

Reperes : yaw = direction regardee par la face avant (0 sud, 90 ouest, 180 nord, -90 est). Un meuble large
s'etend a la gauche de quelqu'un qui le regarde de face. Un siege regarde dans le sens de son yaw.
"""
import collections
import json
import math
import os
import pickle
import struct
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.path.join(ROOT, "build", "tmp", "salle")
sys.path.insert(0, os.path.join(ROOT, "maps"))

X0, X1, Y0, Y1, Z0, Z1 = -80, 95, 136, 295, -75, 80        # bornes monde lues, incluses
S, W, N, E = 0, 90, 180, -90                               # direction regardee par la face avant

FURNISH = ("stairs", "slab", "trapdoor", "fence", "carpet", "bookshelf", "barrel", "chest", "lantern", "bed", "candle",
           "pot", "banner", "sign", "chain", "lectern", "cauldron", "anvil", "loom", "table", "furnace", "shelf", "head",
           "skull", "campfire", "wool", "door", "ladder", "bell", "grindstone", "stonecutter", "composter", "hay",
           "end_rod", "brewing", "jukebox", "note_block", "button", "lever", "pressure_plate", "torch", "pane", "bars",
           "scaffolding", "coral", "leaves", "smoker", "rod", "flower", "azalea", "egg", "amethyst", "dripleaf", "moss",
           "sea_pickle", "cake", "bamboo", "vine", "rail", "hopper", "dropper", "dispenser", "observer", "piston",
           "target", "beacon", "conduit", "sponge", "melon", "pumpkin", "cobweb", "tripwire", "propagule", "roots",
           "sapling", "tulip", "dandelion", "poppy", "orchid", "allium", "bluet", "daisy", "cornflower", "lily",
           "mushroom", "fern", "grass", "bush", "cactus", "frame", "painting", "armor_stand", "crafter", "bee")
BLOCKERS = ("door", "trapdoor", "fence_gate", "pane", "bars")          # ferment une piece au niveau de la sonde


def empty(b):
    return b in ("air", "light", "barrier")


def furnish(b):
    """Vrai pour un bloc de mobilier ou de decor (pas un mur, pas un sol)."""
    if empty(b):
        return False
    if b.endswith("_wall") and "sign" not in b and "banner" not in b:
        return False                                        # muret : structure
    return any(k in b for k in FURNISH)


def structural(b):
    return not empty(b) and not furnish(b)


def _build():
    import nbt
    from template2schem import _state, _unpack
    names, index = ["air"], {"air": 0}
    grid = np.zeros((Y1 - Y0 + 1, Z1 - Z0 + 1, X1 - X0 + 1), np.uint16)
    for rx in (-1, 0):
        for rz in (-1, 0):
            data = open(os.path.join(DATA, "region", f"r.{rx}.{rz}.mca"), "rb").read()
            for cx in range(X0 >> 4, (X1 >> 4) + 1):
                for cz in range(Z0 >> 4, (Z1 >> 4) + 1):
                    if (cx >> 5, cz >> 5) != (rx, rz):
                        continue
                    i = (cx & 31) + (cz & 31) * 32
                    loc = struct.unpack(">I", data[i * 4:i * 4 + 4])[0]
                    if not loc:
                        continue
                    o = (loc >> 8) * 4096
                    n = struct.unpack(">I", data[o:o + 4])[0]
                    _, c = nbt.read(zlib.decompress(data[o + 5:o + 4 + n]))
                    for s in c["sections"][1][1]:
                        sy = s["Y"][1]
                        if sy * 16 + 15 < Y0 or sy * 16 > Y1 or "block_states" not in s:
                            continue
                        bs = s["block_states"][1]
                        ids = []
                        for p in bs["palette"][1][1]:
                            p = _state(p).replace("minecraft:", "")
                            if p in ("cave_air", "void_air"):
                                p = "air"
                            if p not in index:
                                index[p] = len(names)
                                names.append(p)
                            ids.append(index[p])
                        if "data" not in bs:
                            if ids[0] == 0:
                                continue
                            sec = np.full((16, 16, 16), ids[0], np.uint16)
                        else:
                            sec = np.array(ids, np.uint16)[_unpack(bs["data"][1], max(4, (len(ids) - 1).bit_length()), 4096)].reshape(16, 16, 16)
                        ay0, ay1 = max(sy * 16, Y0), min(sy * 16 + 15, Y1)
                        ax0, ax1 = max(cx * 16, X0), min(cx * 16 + 15, X1)
                        az0, az1 = max(cz * 16, Z0), min(cz * 16 + 15, Z1)
                        if ax0 > ax1 or az0 > az1:
                            continue
                        grid[ay0 - Y0:ay1 - Y0 + 1, az0 - Z0:az1 - Z0 + 1, ax0 - X0:ax1 - X0 + 1] = \
                            sec[ay0 - sy * 16:ay1 - sy * 16 + 1, az0 - cz * 16:az1 - cz * 16 + 1, ax0 - cx * 16:ax1 - cx * 16 + 1]
    return names, grid


class Map:
    def __init__(self):
        cache = os.path.join(DATA, "live.pkl")
        src = max(os.path.getmtime(os.path.join(DATA, "region", f)) for f in os.listdir(os.path.join(DATA, "region")))
        if os.path.exists(cache) and os.path.getmtime(cache) > src:
            self.names, self.grid = pickle.load(open(cache, "rb"))
        else:
            self.names, self.grid = _build()
            pickle.dump((self.names, self.grid), open(cache, "wb"))
        self.base = [n.split("[")[0] for n in self.names]

    def at(self, x, y, z):
        if not (X0 <= x <= X1 and Y0 <= y <= Y1 and Z0 <= z <= Z1):
            return "air"
        return self.names[self.grid[y - Y0, z - Z0, x - X0]]

    def b(self, x, y, z):
        return self.at(x, y, z).split("[")[0]


def registry():
    rows = []
    for l in open(os.path.join(DATA, "furniture_placed.yml"), encoding="utf-8"):
        l = l.strip()
        if not l.startswith("- "):
            continue
        f = l[2:].strip().strip("'\"").split(";")
        rows.append((f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5])))
    return rows


MAP = Map()
REG = registry()
TYPES = {t["id"]: t for t in json.load(open(os.path.join(ROOT, "src", "main", "resources", "furniture.json"), encoding="utf-8"))["types"]}

LEGEND = [("stairs", "s"), ("slab", "_"), ("trapdoor", "T"), ("fence_gate", "G"), ("fence", "f"), ("banner", "b"), ("carpet", "c"),
          ("chiseled_bookshelf", "K"), ("bookshelf", "k"), ("shelf", "E"), ("barrel", "O"), ("chest", "C"), ("lantern", "l"),
          ("bed", "B"), ("candle", "i"), ("decorated_pot", "U"), ("potted", "p"), ("flower_pot", "p"), ("sign", "g"),
          ("chain", "|"), ("lectern", "L"), ("cauldron", "Q"), ("brewing", "W"), ("campfire", "F"), ("door", "D"),
          ("ladder", "H"), ("pane", "v"), ("bars", "v"), ("glass", "V"), ("end_rod", "!"), ("skull", "X"), ("head", "X"),
          ("enchanting", "N"), ("leaves", "%"), ("torch", "t"), ("button", "o"), ("wool", "w"), ("crafting", "A"),
          ("furnace", "R"), ("smoker", "R"), ("anvil", "a"), ("loom", "m"), ("hay", "h"), ("water", "~"), ("lava", "~")]


def glyph(b):
    if empty(b):
        return "."
    if b.endswith("_wall") and "sign" not in b and "banner" not in b:
        return "#"
    for k, c in LEGEND:
        if k in b:
            return c
    return "?" if furnish(b) else "#"


def show(x0, x1, z0, z1, ys, details=True, short=("type", "half", "facing", "open", "hanging", "part", "axis", "lit")):
    """Plans par couche (une lettre par bloc, M = modele 3D deja pose) puis liste des blocs de mobilier."""
    reg = collections.defaultdict(list)
    for t, x, y, z, yaw in REG:
        reg[(math.floor(x), math.floor(y), math.floor(z))].append(t)
    items = collections.defaultdict(list)
    for y in ys:
        print(f"=== y={y}")
        print("      " + "".join(str(abs(x) // 10 % 10) if x % 10 == 0 else " " for x in range(x0, x1 + 1)))
        print("      " + "".join(str(abs(x) % 10) for x in range(x0, x1 + 1)))
        for z in range(z0, z1 + 1):
            line = ""
            for x in range(x0, x1 + 1):
                s = MAP.at(x, y, z)
                c = "M" if (x, y, z) in reg else glyph(s.split("[")[0])
                line += c
                if c not in ".#M":
                    nm = s.split("[")[0]
                    props = [p for p in s.split("[")[1][:-1].split(",") if p.split("=")[0] in short] if "[" in s else []
                    items[nm + ("[" + ",".join(props) + "]" if props else "")].append((x, y, z))
            print(f"{z:5d} {line}")
    if details:
        print("--- blocs de mobilier")
        for s, v in sorted(items.items()):
            print(f"{s} x{len(v)} :", " ".join(f"({x},{y},{z})" for x, y, z in v[:48]) + (" ..." if len(v) > 48 else ""))
        got = [(t, x, y, z, yaw) for t, x, y, z, yaw in REG if x0 <= x <= x1 + 1 and z0 <= z <= z1 + 1 and min(ys) <= y <= max(ys) + 1]
        if got:
            print("--- modeles 3D deja poses :", collections.Counter(g[0] for g in got).most_common())


def off(mx, mz, yaw):
    r = math.radians(yaw)
    c, s = math.cos(r), math.sin(r)
    return (-mx * c + mz * s, -mx * s - mz * c)


ROOMS = []


class Room:
    """Une piece : box = (x0, x1, z0, z1), y = couche ou sont poses les meubles (sol + 1), h = hauteur utile."""

    def __init__(self, name, seed, y, box, h=5, probe=2, walls=()):
        self.name, self.y, self.box, self.h = name, y, box, h
        self.edits, self.place, self.errs, self.removed = {}, [], [], collections.Counter()
        self.inside = set()
        blocked = set(walls)
        st = [seed]
        py = y + probe
        while st:
            x, z = st.pop()
            if (x, z) in self.inside or (x, z) in blocked or not (box[0] <= x <= box[1] and box[2] <= z <= box[3]):
                continue
            b = MAP.b(x, py, z)
            if structural(b) or any(k in b for k in BLOCKERS):
                continue
            self.inside.add((x, z))
            st += [(x + 1, z), (x - 1, z), (x, z + 1), (x, z - 1)]
        ROOMS.append(self)

    # ── blocs ──
    def after(self, x, y, z):
        return self.edits.get((x, y, z), MAP.at(x, y, z))

    def afterb(self, x, y, z):
        return self.after(x, y, z).split("[")[0]

    def set(self, x, y, z, state):
        self.edits[(x, y, z)] = state

    def rm(self, *kinds, ys=None, where=None):
        """Retire dans la piece les blocs dont le nom contient l'un des mots (ou egal a 'mot=')."""
        ys = ys or range(self.y, self.y + self.h)
        n = 0
        for (x, z) in sorted(self.inside):
            for y in ys:
                b = MAP.b(x, y, z)
                if empty(b) or (where and not where(x, y, z)):
                    continue
                if any((k.endswith("=") and b == k[:-1]) or (not k.endswith("=") and k in b) for k in kinds):
                    self.set(x, y, z, "air")
                    self.removed[b] += 1
                    n += 1
        if not n:
            self.errs.append(f"rm{kinds} : rien trouve")
        return n

    def rm_at(self, *coords, expect=None):
        for (x, y, z) in coords:
            b = MAP.b(x, y, z)
            if empty(b) or (expect and expect not in b):
                self.errs.append(f"rm_at {x, y, z} : {b} (attendu {expect})")
                continue
            self.set(x, y, z, "air")
            self.removed[b] += 1

    def rm_box(self, x0, x1, y0, y1, z0, z1, only=None):
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                for z in range(z0, z1 + 1):
                    b = MAP.b(x, y, z)
                    if furnish(b) and (only is None or any(k in b for k in only)):
                        self.set(x, y, z, "air")
                        self.removed[b] += 1

    # ── modeles ──
    def at(self, t, x, y, z, yaw=0):
        if t not in TYPES:
            self.errs.append(f"type inconnu {t}")
            return
        self.place.append((t, float(x), float(y), float(z), float(yaw)))

    def cell(self, t, cx, cz, yaw=0, y=None):
        self.at(t, cx + 0.5, self.y if y is None else y, cz + 0.5, yaw)

    def stack(self, t, cx, cz, yaw=0, n=2, y=None, step=2):
        y = self.y if y is None else y
        for i in range(n):
            self.cell(t, cx, cz, yaw, y + i * step)

    def on(self, t, cx, cz, yaw=0, dy=1.0, dx=0.0, dz=0.0):
        """Objet pose sur le meuble de la case (dessus a y + dy)."""
        self.at(t, cx + 0.5 + dx, self.y + dy, cz + 0.5 + dz, yaw)

    def chain(self, cx, cz, y0, y1):
        for y in range(y0, y1 + 1):
            self.set(cx, y, cz, "iron_chain[axis=y,waterlogged=false]")

    # ── verifications ──
    def solid(self, x, y, z):
        return not empty(self.afterb(x, y, z))

    def check(self, others=()):
        used, tops = {}, set()
        floor_items = {}
        for (t, x, y, z, yaw) in self.place:
            ty = TYPES[t]
            cx, cy, cz = math.floor(x), math.floor(y), math.floor(z)
            where = f"{t} ({x:g}, {y:g}, {z:g})"
            if (cx, cz) not in self.inside:
                self.errs.append(f"{where} : hors de la piece")
            cells = set([(0, 0, 0)] + [tuple(c) for c in ty.get("cells", [])])
            for (a, b, c) in cells:
                o = off(a, c, yaw)
                q = (math.floor(x + o[0] + 1e-9), cy + b, math.floor(z + o[1] + 1e-9))
                if self.solid(*q):
                    self.errs.append(f"{where} : case {q} occupee par {self.afterb(*q)}")
                if ty.get("cells"):
                    if q in used:
                        self.errs.append(f"{where} : case {q} deja prise par {used[q]}")
                    used[q] = t
            for r in REG:
                if abs(r[1] - x) < 0.45 and abs(r[2] - y) < 0.45 and abs(r[3] - z) < 0.45:
                    self.errs.append(f"{where} : un meuble {r[0]} est deja la")
        for (t, x, y, z, yaw) in self.place:
            ty = TYPES[t]
            cx, cy, cz = math.floor(x), math.floor(y), math.floor(z)
            where = f"{t} ({x:g}, {y:g}, {z:g})"
            if ty["mount"] == "floor":
                on_floor = abs(y - round(y)) < 1e-6 and self.solid(cx, cy - 1, cz) and (cx, cy - 1, cz) not in used
                below = [u for u in used if u[0] == cx and u[2] == cz and u[1] < y <= u[1] + 1.01]
                on_block = abs(y - round(y)) > 1e-6 and self.solid(cx, cy, cz) is False and self.solid(cx, math.floor(y - 0.5), cz)
                if not on_floor and not below and not on_block and not self._on_model(x, y, z):
                    self.errs.append(f"{where} : rien dessous")
                if on_floor and not ty.get("cells"):
                    k = (cx, cy, cz)
                    if k in floor_items and not ty.get("seats") and not TYPES[floor_items[k]].get("seats"):
                        pass
                    floor_items[k] = t
                if not ty.get("cells") and (cx, cy, cz) in used and abs(y - round(y)) < 1e-6 and not below:
                    self.errs.append(f"{where} : dans la case d'un autre meuble ({used[(cx, cy, cz)]})")
            elif ty["mount"] == "wall":
                o = off(0, 1, yaw)
                q = (cx + round(o[0]), cy, cz + round(o[1]))
                if not structural(self.afterb(*q)):
                    self.errs.append(f"{where} : pas de mur derriere ({q} = {self.afterb(*q)})")
            elif ty["mount"] == "ceiling":
                if not self.solid(cx, cy + 1, cz):
                    self.errs.append(f"{where} : rien au-dessus")
        return used

    def _on_model(self, x, y, z):
        """Pose sur un modele sans case solide (table basse, commode...) : un meuble de sol juste dessous."""
        for (t, px, py, pz, _) in self.place:
            if (t, px, py, pz) != (None, x, y, z) and abs(px - x) < 0.8 and abs(pz - z) < 0.8 and 0.2 < y - py <= 2.05 and TYPES[t]["mount"] == "floor":
                return True
        return False

    def report(self, plan=True, ys=None):
        used = self.check()
        print(f"\n##### {self.name} : {len(self.inside)} cases, {len(self.edits)} blocs retouches, {len(self.place)} modeles")
        print("   retires :", dict(self.removed))
        print("   poses   :", collections.Counter(p[0] for p in self.place).most_common())
        left = collections.Counter(self.afterb(x, y, z) for (x, z) in self.inside for y in range(self.y, self.y + self.h)
                                   if furnish(self.afterb(x, y, z)))
        print("   gardes  :", dict(left))
        print("   ERREURS :", self.errs if self.errs else "aucune")
        if plan:
            for y in (ys or (self.y, self.y + 1)):
                print(f"   --- apres, y={y}")
                for z in range(self.box[2] - 1, self.box[3] + 2):
                    line = ""
                    for x in range(self.box[0] - 1, self.box[1] + 2):
                        here = [p[0] for p in self.place if math.floor(p[1]) == x and math.floor(p[2]) == y and math.floor(p[3]) == z]
                        b = self.afterb(x, y, z)
                        line += (here[0][0].upper() if here else "+" if (x, y, z) in used else glyph(b).lower() if furnish(b) else glyph(b))
                    print(f"   {z:5d} {line}")
        return not self.errs


def fmt(v):
    return str(int(v)) if float(v).is_integer() else repr(round(v, 4))


def write(path, rooms, header):
    out = [f"# {header}", "blocks:"]
    for r in rooms:
        out.append(f"  # {r.name}")
        for (x, y, z), s in sorted(r.edits.items()):
            out.append(f"  - {{at: [{x}, {y}, {z}], set: \"{s}\"}}")
    out.append("place:")
    for r in rooms:
        out.append(f"  # {r.name}")
        for (t, x, y, z, yaw) in r.place:
            out.append(f"  - {{type: {t}, pos: [{fmt(x)}, {fmt(y)}, {fmt(z)}], yaw: {fmt(yaw)}}}")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
    return sum(len(r.edits) for r in rooms), sum(len(r.place) for r in rooms)
