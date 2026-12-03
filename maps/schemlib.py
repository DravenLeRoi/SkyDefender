"""
Mini-bibliotheque pour generer des schematics WorldEdit (format Sponge v3, .schem)
sans dependance externe, plus un rendu d'apercu isometrique (voir render.py).

Coordonnees : toujours ABSOLUES (coordonnees du monde ou la map est prevue).
La schematic garde l'origine fournie, donc :
  - `//paste -o` la recolle exactement a sa position d'origine ;
  - `//paste` la colle relativement a la position du joueur (joueur = origine).

En plus des blocs, une Schematic peut porter :
  - des block entities (panneaux, coffres, bannieres...) : sch.block_entities[(x, y, z)] = (id, data)
  - des entites (armor stands, tableaux, displays...)    : sch.entities.append((x, y, z, id, data))
  - des biomes par bloc (optionnel)                       : sch.set_biome(...)
`data` est un compound NBT au format de nbt.py ({nom: (type, valeur)}).

Schematic.load(chemin) relit une schematic v2 ou v3 (WorldEdit) avec tout son contenu.
"""
import gzip
import os
import sys
import time
from array import array

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbt  # noqa: E402

AIR = "minecraft:air"
DATA_VERSION = 4790  # Minecraft 26.1.2


def _ns(block: str) -> str:
    return block if ":" in block.split("[", 1)[0] else "minecraft:" + block


def _varints(values):
    out = bytearray()
    for v in values:
        while v & ~0x7F:
            out.append((v & 0x7F) | 0x80)
            v >>= 7
        out.append(v)
    return bytes(out)


def _read_varints(data, count):
    out = array("H", bytes(2 * count))
    i = pos = 0
    while i < count:
        value = shift = 0
        while True:
            b = data[pos]
            pos += 1
            value |= (b & 0x7F) << shift
            if not b & 0x80:
                break
            shift += 7
        out[i] = value
        i += 1
    return out


class Schematic:
    def __init__(self, min_corner, size, origin):
        self.mx, self.my, self.mz = min_corner
        self.W, self.H, self.L = size
        self.origin = tuple(origin)
        self.names = [AIR]
        self.index = {AIR: 0}
        self.data = array("H", bytes(2 * self.W * self.H * self.L))
        self.block_entities = {}
        self.entities = []
        self.biome_names = None
        self.biomes = None

    # ---------------------------------------------------------------- blocs
    def _i(self, x, y, z):
        lx, ly, lz = x - self.mx, y - self.my, z - self.mz
        if 0 <= lx < self.W and 0 <= ly < self.H and 0 <= lz < self.L:
            return lx + lz * self.W + ly * self.W * self.L
        return -1

    def pid(self, block):
        """Index de palette d'un etat de bloc (cree au besoin)."""
        block = _ns(block)
        p = self.index.get(block)
        if p is None:
            p = len(self.names)
            self.names.append(block)
            self.index[block] = p
        return p

    def set(self, x, y, z, block):
        i = self._i(x, y, z)
        if i < 0:
            return
        self.data[i] = self.pid(block)
        if self.block_entities:
            self.block_entities.pop((x, y, z), None)

    def get(self, x, y, z):
        i = self._i(x, y, z)
        return AIR if i < 0 else self.names[self.data[i]]

    def is_air(self, x, y, z):
        i = self._i(x, y, z)
        return i < 0 or self.data[i] == 0

    def inside(self, x, y, z):
        return self._i(x, y, z) >= 0

    def top_y(self, x, z):
        """Y du bloc non-air le plus haut de la colonne (ou None)."""
        for y in range(self.my + self.H - 1, self.my - 1, -1):
            if not self.is_air(x, y, z):
                return y
        return None

    def xs(self):
        return range(self.mx, self.mx + self.W)

    def ys(self):
        return range(self.my, self.my + self.H)

    def zs(self):
        return range(self.mz, self.mz + self.L)

    def bounds(self):
        """((xmin, ymin, zmin), (xmax, ymax, zmax)) inclusifs."""
        return ((self.mx, self.my, self.mz),
                (self.mx + self.W - 1, self.my + self.H - 1, self.mz + self.L - 1))

    # ---------------------------------------------------------------- biomes
    def set_biome(self, x, y, z, biome):
        if self.biomes is None:
            self.biome_names = ["minecraft:plains"]
            self.biomes = array("H", bytes(2 * self.W * self.H * self.L))
        i = self._i(x, y, z)
        if i < 0:
            return
        biome = _ns(biome)
        if biome not in self.biome_names:
            self.biome_names.append(biome)
        self.biomes[i] = self.biome_names.index(biome)

    # ---------------------------------------------------------------- copie
    def resized(self, min_corner, size, origin=None):
        """Copie dans une emprise differente (agrandie ou reduite), contenu conserve."""
        out = Schematic(min_corner, size, origin or self.origin)
        out.names = list(self.names)
        out.index = dict(self.index)
        x0 = max(self.mx, out.mx)
        x1 = min(self.mx + self.W, out.mx + out.W)
        z0 = max(self.mz, out.mz)
        z1 = min(self.mz + self.L, out.mz + out.L)
        if x1 > x0:
            n = x1 - x0
            for y in range(max(self.my, out.my), min(self.my + self.H, out.my + out.H)):
                for z in range(z0, z1):
                    si = self._i(x0, y, z)
                    di = out._i(x0, y, z)
                    out.data[di:di + n] = self.data[si:si + n]
        if self.biomes is not None:
            out.biome_names = list(self.biome_names)
            out.biomes = array("H", bytes(2 * out.W * out.H * out.L))
            if x1 > x0:
                for y in range(max(self.my, out.my), min(self.my + self.H, out.my + out.H)):
                    for z in range(z0, z1):
                        si = self._i(x0, y, z)
                        di = out._i(x0, y, z)
                        out.biomes[di:di + n] = self.biomes[si:si + n]
        out.block_entities = {p: v for p, v in self.block_entities.items() if out.inside(*p)}
        out.entities = [e for e in self.entities if out.inside(int(e[0] // 1), int(e[1] // 1), int(e[2] // 1))]
        return out

    # ---------------------------------------------------------------- lecture
    @classmethod
    def load(cls, path):
        """Relit une schematic WorldEdit (Sponge v2 ou v3) en coordonnees absolues (//paste -o)."""
        _, root = nbt.read_file(path)
        s = root["Schematic"][1] if "Schematic" in root else root
        g = lambda c, k, d=None: c[k][1] if k in c else d  # noqa: E731
        version = g(s, "Version", 1)
        W, H, L = (g(s, k) & 0xFFFF for k in ("Width", "Height", "Length"))
        offset = g(s, "Offset", [0, 0, 0])
        meta = g(s, "Metadata", {})
        if version >= 3:
            origin = g(g(meta, "WorldEdit", {}), "Origin", [0, 0, 0])
            mn = [origin[i] + offset[i] for i in range(3)]
            blocks = g(s, "Blocks")
            pal, raw = g(blocks, "Palette"), g(blocks, "Data")
            bes = g(blocks, "BlockEntities", (nbt.COMPOUND, []))[1]
            bio = g(s, "Biomes")
        elif version == 2:
            mn = list(offset)
            we = [g(meta, k, 0) for k in ("WEOffsetX", "WEOffsetY", "WEOffsetZ")]
            origin = [mn[i] - we[i] for i in range(3)]
            pal, raw = g(s, "Palette"), g(s, "BlockData")
            bes = g(s, "BlockEntities", (nbt.COMPOUND, []))[1]
            bio = None
        else:
            raise ValueError(f"schematic v{version} non geree")
        sch = cls(tuple(mn), (W, H, L), tuple(origin))
        names = [None] * (max(v for _, v in pal.values()) + 1)
        for name, (_, idx) in pal.items():
            names[idx] = _ns(name)
        names = [n or AIR for n in names]
        # palette compacte, air en 0
        remap = [sch.pid(n) if n != AIR else 0 for n in names]
        data = _read_varints(raw, W * H * L)
        if any(remap[i] != i for i in range(len(remap))):
            rm = array("H", remap)
            data = array("H", (rm[v] for v in data))
        sch.data = data
        for be in bes:
            pos = be["Pos"][1]
            if version >= 3:
                d = dict(g(be, "Data", {}))
            else:
                d = {k: v for k, v in be.items() if k not in ("Pos", "Id")}
            d.pop("id", None)
            sch.block_entities[(mn[0] + pos[0], mn[1] + pos[1], mn[2] + pos[2])] = (be["Id"][1], d)
        for e in g(s, "Entities", (nbt.COMPOUND, []))[1]:
            p = e["Pos"][1][1]
            if version >= 3:
                d = dict(g(e, "Data", {}))
                ax, ay, az = mn[0] + p[0], mn[1] + p[1], mn[2] + p[2]
            else:
                d = {k: v for k, v in e.items() if k not in ("Pos", "Id")}
                ax, ay, az = p
            for k in ("Pos", "id", "Paper.Origin", "Paper.OriginWorld", "WorldUUIDLeast", "WorldUUIDMost"):
                d.pop(k, None)
            sch.entities.append((ax, ay, az, e["Id"][1], d))
        if bio is not None:
            bpal = g(bio, "Palette")
            bn = [None] * (max(v for _, v in bpal.values()) + 1)
            for name, (_, idx) in bpal.items():
                bn[idx] = _ns(name)
            sch.biome_names = [b or "minecraft:plains" for b in bn]
            sch.biomes = _read_varints(g(bio, "Data"), W * H * L)
        return sch

    # ---------------------------------------------------------------- export
    def save(self, path, data_version=DATA_VERSION, biome=None, name="schematic"):
        ox, oy, oz = self.origin
        mn = (self.mx, self.my, self.mz)
        bes = []
        for (x, y, z), (bid, d) in sorted(self.block_entities.items()):
            data = dict(d)
            data["id"] = nbt.string(bid)
            bes.append({"Pos": nbt.int_array([x - mn[0], y - mn[1], z - mn[2]]),
                        "Id": nbt.string(bid), "Data": nbt.compound(data)})
        blocks = {
            "Palette": nbt.compound({n: nbt.int_(i) for i, n in enumerate(self.names)}),
            "Data": (nbt.BYTE_ARRAY, _varints(self.data)),
            "BlockEntities": nbt.lst(nbt.COMPOUND, bes),
        }
        schem = {
            "Version": nbt.int_(3),
            "DataVersion": nbt.int_(data_version),
            "Metadata": nbt.compound({
                "Name": nbt.string(name),
                "Date": nbt.long(int(time.time() * 1000)),
                "WorldEdit": nbt.compound({"Origin": nbt.int_array([ox, oy, oz])}),
            }),
            "Width": nbt.short(self.W),
            "Height": nbt.short(self.H),
            "Length": nbt.short(self.L),
            "Offset": nbt.int_array([self.mx - ox, self.my - oy, self.mz - oz]),
            "Blocks": nbt.compound(blocks),
        }
        if self.entities:
            ents = []
            for (x, y, z, eid, d) in self.entities:
                data = dict(d)
                data["id"] = nbt.string(eid)
                data["Pos"] = nbt.lst(nbt.DOUBLE, [float(x), float(y), float(z)])
                ents.append({"Pos": nbt.lst(nbt.DOUBLE, [x - mn[0], y - mn[1], z - mn[2]]),
                             "Id": nbt.string(eid), "Data": nbt.compound(data)})
            schem["Entities"] = nbt.lst(nbt.COMPOUND, ents)
        if self.biomes is not None:
            schem["Biomes"] = nbt.compound({
                "Palette": nbt.compound({n: nbt.int_(i) for i, n in enumerate(self.biome_names)}),
                "Data": (nbt.BYTE_ARRAY, _varints(self.biomes)),
            })
        elif biome:
            n = self.W * self.H * self.L
            schem["Biomes"] = nbt.compound({
                "Palette": nbt.compound({_ns(biome): nbt.int_(0)}),
                "Data": (nbt.BYTE_ARRAY, bytes(n)),
            })
        raw = nbt.write({"Schematic": nbt.compound(schem)})
        with gzip.open(path, "wb") as f:
            f.write(raw)


# ------------------------------------------------------------------ apercu
def render_preview(s: Schematic, path, scale=4, keep=None, bg="sky"):
    """Rendu isometrique (vue depuis +X +Z, en hauteur) avec les couleurs des textures.
    `keep(x, y, z)` optionnel : ne dessine que les blocs pour lesquels il renvoie True
    (pratique pour une vue en coupe)."""
    from render import render_iso
    return render_iso(s, path, angle=0, keep=keep, bg=bg, max_size=scale * (s.W + s.L))
