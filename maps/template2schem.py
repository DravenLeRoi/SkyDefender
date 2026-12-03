"""
Extrait une map de template PartyGames (fichiers de region) en schematic WorldEdit (v3).

Lit region/ (blocs, block entities, biomes) et entities/ (entites) du dossier de la map,
prend l'emprise des blocs non-air (ou --bbox) et ecrit une schematic a coordonnees
d'origine : `//paste -o` la recolle exactement au meme endroit.

Exemples :
  python maps/template2schem.py --template smash_bros --map nature
  python maps/template2schem.py --template smash_bros --map noel --sortie maps/smash_bros/noel.schem
  python maps/template2schem.py --dossier "C:/.../dimensions/minecraft/stone" --bbox -60 40 -60 60 160 60
"""
import argparse
import glob
import os
import struct
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbt  # noqa: E402
from schemlib import Schematic  # noqa: E402

SERVER_DIR = r"C:\Jeux\MC Servers\Dev 26.1.2"
AIRS = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}


def read_region_dir(folder):
    """Itere (cx, cz, compound) sur tous les chunks des fichiers r.X.Z.mca du dossier."""
    for path in sorted(glob.glob(os.path.join(folder, "r.*.mca"))):
        with open(path, "rb") as f:
            data = f.read()
        if len(data) < 8192:
            continue
        for i in range(1024):
            loc = struct.unpack(">I", data[i * 4:i * 4 + 4])[0]
            if not loc:
                continue
            o = (loc >> 8) * 4096
            n = struct.unpack(">I", data[o:o + 4])[0]
            comp = data[o + 4]
            raw = data[o + 5:o + 4 + n]
            if comp == 2:
                raw = zlib.decompress(raw)
            elif comp == 1:
                import gzip
                raw = gzip.decompress(raw)
            elif comp == 3:
                pass
            else:
                continue  # compression externe / inconnue
            _, c = nbt.read(raw)
            yield c


def _unpack(longs, bits, count):
    arr = np.array(longs, dtype=np.int64).view(np.uint64)
    per = 64 // bits
    shifts = (np.arange(per, dtype=np.uint64) * np.uint64(bits))
    vals = (arr[:, None] >> shifts[None, :]) & np.uint64((1 << bits) - 1)
    return vals.ravel()[:count].astype(np.int32)


def _state(c):
    """Etat de bloc d'une palette, quel que soit le format de la version qui l'a ecrit :
    {Name, Properties} (jusqu'a 26.1), chaine nue ou {"": nom} / {id, properties} (26.3+)."""
    if isinstance(c, str):
        return c
    if "" in c:
        return c[""][1]
    name = c["Name"][1] if "Name" in c else c["id"][1]
    props = c.get("Properties") or c.get("properties")
    if props:
        name += "[" + ",".join(f"{k}={v[1]}" for k, v in sorted(props[1].items())) + "]"
    return name


def extract(map_dir, bbox=None):
    sections = []        # (cx, sy, cz, palette_states, indices ndarray 4096 [y][z][x])
    biome_secs = []      # (cx, sy, cz, palette, indices 64)
    block_entities = []
    for c in read_region_dir(os.path.join(map_dir, "region")):
        cx, cz = c["xPos"][1], c["zPos"][1]
        for be in c.get("block_entities", (0, (0, [])))[1][1]:
            block_entities.append(be)
        for s in c.get("sections", (0, (0, [])))[1][1]:
            sy = s["Y"][1]
            if "block_states" in s:
                bs = s["block_states"][1]
                pal = [_state(p) for p in bs["palette"][1][1]]
                if not (len(pal) == 1 and pal[0] in AIRS):
                    if "data" in bs:
                        idx = _unpack(bs["data"][1], max(4, (len(pal) - 1).bit_length()), 4096)
                    else:
                        idx = np.zeros(4096, np.int32)
                    sections.append((cx, sy, cz, pal, idx))
            if "biomes" in s:
                bio = s["biomes"][1]
                bpal = list(bio["palette"][1][1])
                if "data" in bio:
                    bidx = _unpack(bio["data"][1], max(1, (len(bpal) - 1).bit_length()), 64)
                else:
                    bidx = np.zeros(64, np.int32)
                biome_secs.append((cx, sy, cz, bpal, bidx))

    # emprise des blocs non-air
    if bbox is None:
        lo = [None] * 3
        hi = [None] * 3
        for (cx, sy, cz, pal, idx) in sections:
            solid = np.array([p not in AIRS for p in pal])[idx].reshape(16, 16, 16)
            if not solid.any():
                continue
            ys, zs, xs = np.nonzero(solid)
            pts = ((cx * 16 + xs.min(), sy * 16 + ys.min(), cz * 16 + zs.min()),
                   (cx * 16 + xs.max(), sy * 16 + ys.max(), cz * 16 + zs.max()))
            for i in range(3):
                lo[i] = pts[0][i] if lo[i] is None else min(lo[i], pts[0][i])
                hi[i] = pts[1][i] if hi[i] is None else max(hi[i], pts[1][i])
        if lo[0] is None:
            raise SystemExit("aucun bloc dans cette map")
        bbox = (*lo, *hi)
    x0, y0, z0, x1, y1, z1 = (int(v) for v in bbox)
    W, H, L = x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1
    sch = Schematic((x0, y0, z0), (W, H, L), (0, y0, 0))
    grid = np.frombuffer(sch.data, dtype=np.uint16).reshape(H, L, W).copy()

    for (cx, sy, cz, pal, idx) in sections:
        bx, by, bz = cx * 16, sy * 16, cz * 16
        if bx + 15 < x0 or bx > x1 or by + 15 < y0 or by > y1 or bz + 15 < z0 or bz > z1:
            continue
        gids = np.array([0 if p in AIRS else sch.pid(p) for p in pal], np.uint16)
        block = gids[idx].reshape(16, 16, 16)  # [y][z][x]
        ya, yb = max(by, y0), min(by + 15, y1)
        za, zb = max(bz, z0), min(bz + 15, z1)
        xa, xb = max(bx, x0), min(bx + 15, x1)
        grid[ya - y0:yb - y0 + 1, za - z0:zb - z0 + 1, xa - x0:xb - x0 + 1] = \
            block[ya - by:yb - by + 1, za - bz:zb - bz + 1, xa - bx:xb - bx + 1]
    from array import array
    sch.data = array("H", grid.ravel().tobytes())

    # biomes (cellules 4x4x4 -> par bloc)
    if biome_secs:
        names = []
        bgrid = np.zeros((H, L, W), np.uint16)
        for (cx, sy, cz, bpal, bidx) in biome_secs:
            bx, by, bz = cx * 16, sy * 16, cz * 16
            if bx + 15 < x0 or bx > x1 or by + 15 < y0 or by > y1 or bz + 15 < z0 or bz > z1:
                continue
            ids = []
            for b in bpal:
                if b not in names:
                    names.append(b)
                ids.append(names.index(b))
            cells = np.array(ids, np.uint16)[bidx].reshape(4, 4, 4)
            full = np.repeat(np.repeat(np.repeat(cells, 4, 0), 4, 1), 4, 2)
            ya, yb = max(by, y0), min(by + 15, y1)
            za, zb = max(bz, z0), min(bz + 15, z1)
            xa, xb = max(bx, x0), min(bx + 15, x1)
            bgrid[ya - y0:yb - y0 + 1, za - z0:zb - z0 + 1, xa - x0:xb - x0 + 1] = \
                full[ya - by:yb - by + 1, za - bz:zb - bz + 1, xa - bx:xb - bx + 1]
        if names:
            sch.biome_names = names
            sch.biomes = array("H", bgrid.ravel().tobytes())

    for be in block_entities:
        x, y, z = be["x"][1], be["y"][1], be["z"][1]
        if not sch.inside(x, y, z) or sch.is_air(x, y, z):
            continue
        d = {k: v for k, v in be.items() if k not in ("id", "x", "y", "z", "keepPacked")}
        sch.block_entities[(x, y, z)] = (be["id"][1], d)

    ent_dir = os.path.join(map_dir, "entities")
    if os.path.isdir(ent_dir):
        for c in read_region_dir(ent_dir):
            for e in c.get("Entities", (0, (0, [])))[1][1]:
                p = e["Pos"][1][1]
                if not (x0 <= p[0] < x1 + 1 and y0 <= p[1] < y1 + 1 and z0 <= p[2] < z1 + 1):
                    continue
                d = {k: v for k, v in e.items()
                     if k not in ("id", "Pos", "Paper.Origin", "Paper.OriginWorld", "WorldUUIDLeast", "WorldUUIDMost")}
                sch.entities.append((p[0], p[1], p[2], e["id"][1], d))
    return sch


def main():
    ap = argparse.ArgumentParser(description="Map de template -> schematic WorldEdit")
    ap.add_argument("--template", help="template (ex : smash_bros)")
    ap.add_argument("--map", help="map du template (ex : nature)")
    ap.add_argument("--dossier", help="dossier de la map (a la place de --template/--map)")
    ap.add_argument("--bbox", nargs=6, type=int, metavar=("X0", "Y0", "Z0", "X1", "Y1", "Z1"))
    ap.add_argument("--sortie", help="fichier .schem (defaut : plugins/WorldEdit/schematics/<template>_<map>.schem)")
    ap.add_argument("--server", default=SERVER_DIR)
    args = ap.parse_args()

    if args.dossier:
        map_dir = args.dossier
        default_name = os.path.basename(os.path.normpath(map_dir))
    else:
        if not (args.template and args.map):
            sys.exit("indique --template et --map, ou --dossier")
        root = os.path.join(args.server, "plugins", "PartyGames", "templates")
        tdir = next((os.path.join(root, d) for d in os.listdir(root) if d.lower() == args.template.lower()), None)
        if tdir is None:
            sys.exit(f"template introuvable : {args.template}")
        mdir = os.path.join(tdir, "dimensions", "minecraft")
        m = next((d for d in os.listdir(mdir) if d.lower() == args.map.lower()), None)
        if m is None:
            sys.exit(f"map introuvable : {args.map}")
        map_dir = os.path.join(mdir, m)
        default_name = f"{os.path.basename(tdir).lower()}_{m.lower()}"
    out = args.sortie or os.path.join(args.server, "plugins", "WorldEdit", "schematics", default_name + ".schem")

    sch = extract(map_dir, tuple(args.bbox) if args.bbox else None)
    sch.save(out, name=default_name)
    (a, b) = sch.bounds()
    print(f"OK -> {out}")
    print(f"  emprise {a} -> {b} ({sch.W}x{sch.H}x{sch.L}), {len(sch.names)} etats de blocs, "
          f"{len(sch.block_entities)} block entities, {len(sch.entities)} entites, "
          f"biomes : {sch.biome_names}")


if __name__ == "__main__":
    main()
