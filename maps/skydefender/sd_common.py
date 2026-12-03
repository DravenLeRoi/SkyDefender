"""
Socle commun de la map SkyDefender (monde complet ecrit en fichiers de region).

Le monde est un `Schematic` de 1280 x 320 x 1280 (x, z de -640 a 639 ; y de 0 a 319) : on y travaille
soit en numpy (`world.G[y, z, x]`, index de palette), soit avec `shapes.py` (`world.sch.set(...)`).

Geometrie (decidee avec l'utilisateur) :
  - zone jouable : disque de rayon 500 centre en (0, 0) ; bordures proposees : rayons 200, 350, 500 ;
  - anneau de decor non jouable de 500 a ~640 (montagnes qui ferment l'horizon) ;
  - quadrants : NO (x<0, z<0) montagnes + Pre-au-Lard, NE (x>0, z<0) Foret Interdite,
    SE (x>0, z>0) Lac Noir + marais, SO (x<0, z>0) lande + cimetiere ; parc de Poudlard au centre ;
  - sous-sol : bedrock a y = 0, pas de minerai (le plugin les pose), grottes creusees ici ;
  - ile du chateau au-dessus du centre (y >= 142).
"""
from __future__ import annotations

import os
import struct
import sys
import time
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MAPS = os.path.dirname(HERE)
sys.path.insert(0, MAPS)

import nbt  # noqa: E402
import blockcolors  # noqa: E402
from nbt import COMPOUND, LIST, STRING  # noqa: E402
from schemlib import Schematic  # noqa: E402

SERVER_DIR = r"C:\Jeux\MC Servers\Dev 26.1.2"
DATA_VERSION = 4790            # Minecraft 26.1.2
OUT = os.path.join(HERE, "sortie")
APERCUS = os.path.join(HERE, "apercus")
CACHE = os.path.join(HERE, "cache")

HALF = int(os.environ.get("SD_HALF", 640))   # le tableau couvre x, z de -HALF a HALF - 1 (SD_HALF=320 : essai rapide)
SIZE = 2 * HALF
Y_MAX = 319
HEIGHT = Y_MAX + 1
R_PLAY = 500                   # plus grande bordure
BORDERS = (200, 350, 500)
WATER_Y = 66                   # surface du lac et du marais (dernier bloc d'eau)
SEED = 20261121

NS = "skydefender"
B_PARC, B_MONT, B_FORET, B_LAC, B_MARAIS, B_LANDE, B_CHATEAU, B_GROTTE = range(8)
BIOMES = [f"{NS}:parc_de_poudlard", f"{NS}:montagnes_de_pre_au_lard", f"{NS}:foret_interdite",
          f"{NS}:lac_noir", f"{NS}:marais_du_lac", f"{NS}:lande_des_gaunt", f"{NS}:chateau_de_noel",
          f"{NS}:profondeurs"]


# ====================================================================== bruit vectorise
def _hash(ix, iy, iz, seed):
    n = (ix.astype(np.uint32) * np.uint32(374761393) + iy.astype(np.uint32) * np.uint32(668265263)
         + iz.astype(np.uint32) * np.uint32(2147483647) + np.uint32(seed & 0xFFFFFFFF))
    n = (n ^ (n >> np.uint32(13))) * np.uint32(1274126177)
    n ^= n >> np.uint32(16)
    return n.astype(np.float32) / np.float32(4294967296.0)


def rnd(x, y, z, seed=0):
    """Hasard 0..1 par bloc (tableaux d'entiers)."""
    x, y, z = np.broadcast_arrays(np.asarray(x), np.asarray(y), np.asarray(z))
    return _hash(x.astype(np.int64), y.astype(np.int64), z.astype(np.int64), seed + SEED)


def _smooth(t):
    return t * t * (3 - 2 * t)


def noise2(x, z, scale, seed=0):
    """Bruit de valeur lisse 0..1 (x, z : tableaux)."""
    fx, fz = np.asarray(x, np.float32) / scale, np.asarray(z, np.float32) / scale
    ix, iz = np.floor(fx).astype(np.int64), np.floor(fz).astype(np.int64)
    tx, tz = _smooth(fx - ix), _smooth(fz - iz)
    zero = np.zeros_like(ix)
    s = seed * 7919 + SEED
    a = _hash(ix, zero, iz, s)
    b = _hash(ix + 1, zero, iz, s)
    c = _hash(ix, zero, iz + 1, s)
    d = _hash(ix + 1, zero, iz + 1, s)
    return (a + (b - a) * tx) + ((c + (d - c) * tx) - (a + (b - a) * tx)) * tz


def fbm2(x, z, scale, octaves=4, seed=0):
    tot = np.zeros(np.broadcast(x, z).shape, np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        tot += amp * noise2(x, z, scale / (2 ** o), seed + 31 * o)
        norm += amp
        amp *= 0.5
    return tot / norm


def ridged2(x, z, scale, octaves=4, seed=0):
    """Cretes 0..1 (1 = arete)."""
    tot = np.zeros(np.broadcast(x, z).shape, np.float32)
    amp, norm = 1.0, 0.0
    for o in range(octaves):
        n = noise2(x, z, scale / (2 ** o), seed + 57 * o)
        tot += amp * (1 - np.abs(2 * n - 1))
        norm += amp
        amp *= 0.5
    return tot / norm


def noise3(x, y, z, scale, seed=0, yscale=None):
    fx = np.asarray(x, np.float32) / scale
    fy = np.asarray(y, np.float32) / (yscale or scale)
    fz = np.asarray(z, np.float32) / scale
    fx, fy, fz = np.broadcast_arrays(fx, fy, fz)
    ix, iy, iz = np.floor(fx).astype(np.int64), np.floor(fy).astype(np.int64), np.floor(fz).astype(np.int64)
    tx, ty, tz = _smooth(fx - ix), _smooth(fy - iy), _smooth(fz - iz)
    s = seed * 7919 + SEED

    def lx(y_, z_):
        a = _hash(ix, y_, z_, s)
        return a + (_hash(ix + 1, y_, z_, s) - a) * tx
    a = lx(iy, iz)
    a = a + (lx(iy, iz + 1) - a) * tz
    b = lx(iy + 1, iz)
    b = b + (lx(iy + 1, iz + 1) - b) * tz
    return a + (b - a) * ty


def smoothstep(a, b, v):
    t = np.clip((np.asarray(v, np.float32) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ====================================================================== monde
class World:
    def __init__(self):
        self.sch = Schematic((-HALF, 0, -HALF), (SIZE, HEIGHT, SIZE), (0, 0, 0))
        self.G = np.frombuffer(self.sch.data, dtype=np.uint16).reshape(HEIGHT, SIZE, SIZE)  # [y, z, x]
        # biome de chaque colonne (resolution 4 x 4) et plancher du biome de surface
        self.biome2d = np.zeros((SIZE // 4, SIZE // 4), np.uint8)
        self.Z, self.X = np.meshgrid(np.arange(-HALF, HALF, dtype=np.float32),
                                     np.arange(-HALF, HALF, dtype=np.float32), indexing="ij")
        self.height = None       # y du sol (dernier bloc plein du terrain), [z, x]
        self.marks = {}          # positions cles pour le plugin
        self.reserved = np.zeros((SIZE, SIZE), bool)   # emprises des structures (pas d'arbre, pas de spawn)

    def pid(self, name):
        return self.sch.pid(name)

    def pids(self, names):
        return np.array([self.sch.pid(n) for n in names], np.uint16)

    # acces en coordonnees du monde
    def col(self, x, z):
        return int(z) + HALF, int(x) + HALF

    def h(self, x, z):
        return int(self.height[int(z) + HALF, int(x) + HALF])

    def surface(self, x, z, y_from=Y_MAX):
        """y du bloc non-air le plus haut de la colonne sous y_from (numpy)."""
        colv = self.G[:y_from + 1, int(z) + HALF, int(x) + HALF]
        nz = np.nonzero(colv)[0]
        return int(nz[-1]) if len(nz) else -1

    def save_cache(self, name):
        os.makedirs(CACHE, exist_ok=True)
        extra = {k: getattr(self, k) for k in ("biome_full", "cave_open") if hasattr(self, k)}
        if hasattr(self, "fields"):
            extra["slope"] = self.fields["slope"]
            extra["outer"] = self.fields["outer"]
        np.savez_compressed(os.path.join(CACHE, f"{name}_{HALF}.npz"), G=self.G, biome=self.biome2d,
                            height=self.height, reserved=self.reserved,
                            names=np.array(self.sch.names, dtype=object), **extra)

    def load_cache(self, name):
        p = os.path.join(CACHE, f"{name}_{HALF}.npz")
        if not os.path.isfile(p):
            return False
        d = np.load(p, allow_pickle=True)
        self.G[...] = d["G"]
        self.biome2d[...] = d["biome"]
        self.height = d["height"]
        self.reserved = d["reserved"]
        self.sch.names = list(d["names"])
        self.sch.index = {n: i for i, n in enumerate(self.sch.names)}
        if "biome_full" in d:
            self.biome_full = d["biome_full"]
            self.cave_open = d["cave_open"]
            self.fields = dict(slope=d["slope"], outer=d["outer"], r=np.hypot(self.X, self.Z))
        return True


# ====================================================================== ecriture des regions
def _block_state(name):
    base, _, props = name.partition("[")
    state = {"Name": nbt.string(base)}
    if props:
        d = {}
        for kv in props.rstrip("]").split(","):
            k, _, v = kv.partition("=")
            d[k.strip()] = nbt.string(v.strip())
        state["Properties"] = nbt.compound(d)
    return state


def _pack(idx, bits):
    """Index (numpy) -> liste de longs signes, sans debordement entre deux longs."""
    per = 64 // bits
    n = len(idx)
    pad = (-n) % per
    if pad:
        idx = np.concatenate([idx, np.zeros(pad, idx.dtype)])
    a = idx.astype(np.uint64).reshape(-1, per)
    shifts = (np.arange(per, dtype=np.uint64) * np.uint64(bits))
    return np.bitwise_or.reduce(a << shifts, axis=1).astype(np.int64).tolist()


def write_world(world, folder, biome3d, margin=12, log=print):
    """Ecrit region/*.mca. biome3d(cx, sy, cz) -> tableau [4, 4, 4] (y, z, x) d'index dans BIOMES."""
    G, names = world.G, world.sch.names
    states = [_block_state(n) for n in names]
    air_palette = nbt.lst(COMPOUND, [_block_state("minecraft:air")])
    void_bio = nbt.compound({"palette": nbt.lst(STRING, ["minecraft:the_void"])})
    min_sec, max_sec = -4, 19
    c0, c1 = -HALF // 16, HALF // 16 - 1
    bents = {}
    for (x, y, z), (bid, d) in world.sch.block_entities.items():
        d = dict(d)
        d.pop("Id", None)
        d.pop("Pos", None)
        d["id"] = nbt.string(bid)
        d["x"], d["y"], d["z"] = nbt.int_(x), nbt.int_(y), nbt.int_(z)
        d["keepPacked"] = nbt.byte(0)
        bents.setdefault((x >> 4, z >> 4), []).append(d)

    empty_secs = [{"Y": nbt.byte(sy), "block_states": nbt.compound({"palette": air_palette}), "biomes": void_bio}
                  for sy in range(min_sec, max_sec + 1)]
    regions = {}
    t0 = time.time()
    for cx in range(c0 - margin, c1 + margin + 1):
        for cz in range(c0 - margin, c1 + margin + 1):
            inside = c0 <= cx <= c1 and c0 <= cz <= c1
            if not inside:
                secs = empty_secs
            else:
                secs = []
                zi, xi = cz * 16 + HALF, cx * 16 + HALF
                colmn = G[:, zi:zi + 16, xi:xi + 16]
                for sy in range(min_sec, max_sec + 1):
                    if sy < 0:
                        bs = {"palette": air_palette}
                        cells = None
                    else:
                        sub = colmn[sy * 16:sy * 16 + 16].reshape(-1)
                        uniq, inv = np.unique(sub, return_inverse=True)
                        bs = {"palette": nbt.lst(COMPOUND, [states[g] for g in uniq])}
                        if len(uniq) > 1:
                            bits = max(4, int(len(uniq) - 1).bit_length())
                            bs["data"] = nbt.long_array(_pack(inv, bits))
                        cells = biome3d(cx, sy, cz)
                    if cells is None:
                        bio = void_bio
                    else:
                        bu, binv = np.unique(np.asarray(cells).reshape(-1), return_inverse=True)
                        b = {"palette": nbt.lst(STRING, [BIOMES[i] for i in bu])}
                        if len(bu) > 1:
                            b["data"] = nbt.long_array(_pack(binv, max(1, int(len(bu) - 1).bit_length())))
                        bio = nbt.compound(b)
                    secs.append({"Y": nbt.byte(sy), "block_states": nbt.compound(bs), "biomes": bio})
            chunk = {
                "DataVersion": nbt.int_(DATA_VERSION),
                "xPos": nbt.int_(cx), "yPos": nbt.int_(min_sec), "zPos": nbt.int_(cz),
                "Status": nbt.string("minecraft:full"),
                "LastUpdate": nbt.long(0), "InhabitedTime": nbt.long(0),
                "isLightOn": nbt.byte(0),
                "sections": nbt.lst(COMPOUND, secs),
                "block_entities": nbt.lst(COMPOUND, bents.get((cx, cz), [])),
                "block_ticks": nbt.lst(COMPOUND, []), "fluid_ticks": nbt.lst(COMPOUND, []),
                "PostProcessing": nbt.lst(LIST, [(0, []) for _ in range(max_sec - min_sec + 1)]),
                "structures": nbt.compound({"References": nbt.compound(), "starts": nbt.compound()}),
            }
            payload = zlib.compress(nbt.write(chunk), 6)
            regions.setdefault((cx >> 5, cz >> 5), {})[(cx & 31, cz & 31)] = payload
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        if f.endswith(".mca"):
            os.remove(os.path.join(folder, f))
    now, total = int(time.time()), 0
    for (rx, rz), entries in regions.items():
        header, body = bytearray(8192), bytearray()
        for (lx, lz), payload in sorted(entries.items()):
            blob = struct.pack(">IB", len(payload) + 1, 2) + payload
            sectors = (len(blob) + 4095) // 4096
            assert sectors <= 255, "chunk trop gros"
            offset = 2 + len(body) // 4096
            body += blob + bytes(sectors * 4096 - len(blob))
            i = 4 * (lx + lz * 32)
            header[i:i + 4] = struct.pack(">I", (offset << 8) | sectors)
            header[4096 + i:4096 + i + 4] = struct.pack(">I", now)
        with open(os.path.join(folder, f"r.{rx}.{rz}.mca"), "wb") as f:
            f.write(header)
            f.write(body)
        total += 8192 + len(body)
    log(f"regions : {len(regions)} fichiers, {total / 1e6:.1f} Mo, {time.time() - t0:.0f} s")
    return total


# ====================================================================== apercus rapides
_PAL_CACHE = {}


def _colors(names):
    key = len(names)
    if key in _PAL_CACHE:
        return _PAL_CACHE[key]
    n = len(names)
    top = np.zeros((n, 3), np.float32)
    side = np.zeros((n, 3), np.float32)
    vis = np.zeros(n, bool)
    alpha = np.ones(n, np.float32)
    for i, name in enumerate(names):
        base = name.split(":", 1)[-1].split("[", 1)[0]
        if base in ("air", "cave_air", "void_air", "light", "barrier"):
            continue
        e = blockcolors.info(name)
        if e.get("inv"):
            continue
        vis[i] = True
        top[i], side[i] = e["top"], e["side"]
        alpha[i] = e.get("a", 1.0)
        if base == "water":
            top[i] = side[i] = (38, 52, 74)
            alpha[i] = 0.75
    _PAL_CACHE[key] = (top, side, vis, alpha)
    return _PAL_CACHE[key]


def render_oblique(world, path, angle=0, box=None, scale=2, y_min=0, y_max=Y_MAX, cut=None):
    """Vue oblique rapide (camera au sud, en hauteur). angle : quarts de tour. box = (x0, z0, x1, z1).
    cut : masque [y, z, x] booleen des blocs a garder (coupe)."""
    from PIL import Image
    G = world.G
    if box:
        x0, z0, x1, z1 = box
        G = G[:, z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
        if cut is not None:
            cut = cut[:, z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
    G = G[y_min:y_max + 1]
    if cut is not None:
        G = np.where(cut[y_min:y_max + 1], G, 0)
    used = np.nonzero(G.reshape(G.shape[0], -1).any(axis=1))[0]
    if len(used):
        G = G[:int(used[-1]) + 2]
    G = np.rot90(G, k=angle % 4, axes=(1, 2))
    top, side, vis, alpha = _colors(world.sch.names)
    H, L, W = G.shape
    img = np.zeros((L + H + 2, W, 3), np.float32)
    sky = np.linspace(0, 1, L + H + 2)[:, None, None]
    img[:] = (np.array([112, 160, 222]) * (1 - sky) + np.array([196, 214, 236]) * sky)
    zz = np.arange(L)[:, None] + np.zeros((1, W), np.int64)
    xx = np.zeros((L, 1), np.int64) + np.arange(W)[None, :]
    for y in range(H):
        layer = G[y]
        m = vis[layer]
        if not m.any():
            continue
        shade = 0.72 + 0.4 * (y / max(1, H - 1))
        front = np.zeros_like(m)
        front[:-1] = m[:-1] & ~m[1:]
        front[-1] = m[-1]
        fz, fx = zz[front], xx[front]
        if len(fz):
            ids = layer[front]
            a = alpha[ids][:, None]
            r = fz - y + H + 1
            img[r, fx] = img[r, fx] * (1 - a) + side[ids] * (0.62 * shade) * a
        tz, tx = zz[m], xx[m]
        ids = layer[m]
        a = alpha[ids][:, None]
        r = tz - y + H
        jitter = 0.95 + 0.1 * (((tz * 7 + tx * 13 + y * 5) % 11) / 10.0)[:, None]
        img[r, tx] = img[r, tx] * (1 - a) + top[ids] * shade * jitter * a
    out = np.clip(img, 0, 255).astype(np.uint8)
    out = np.repeat(np.repeat(out, scale, 0), scale, 1)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    Image.fromarray(out).save(path)
    return path


def render_plan(world, path, scale=2, y_max=Y_MAX, circles=BORDERS, marks=None, box=None):
    """Vue de dessus avec ombrage du relief, cercles des bordures et reperes."""
    from PIL import Image, ImageDraw
    G = world.G[:y_max + 1]
    top, side, vis, alpha = _colors(world.sch.names)
    solid = vis[G]
    # bloc visible le plus haut
    idx = (HEIGHT if y_max == Y_MAX else y_max + 1) - 1 - np.argmax(solid[::-1], axis=0)
    has = solid.any(axis=0)
    idx = np.where(has, idx, 0)
    ids = np.take_along_axis(G, idx[None], 0)[0]
    col = top[ids].copy()
    # eau : couleur melangee avec le fond, plus sombre quand c'est profond
    water = np.array([base.split("[")[0].endswith(":water") for base in world.sch.names])
    w = water[ids]
    if w.any():
        nonw = solid & ~water[G]
        bidx = G.shape[0] - 1 - np.argmax(nonw[::-1], axis=0)
        depth = np.clip((idx - bidx) / 24.0, 0, 1)
        col[w] = (np.array([46, 66, 92]) * (1 - depth[w, None]) + np.array([10, 14, 26]) * depth[w, None])
    hgt = idx.astype(np.float32)
    dz = np.gradient(hgt, axis=0)
    dx = np.gradient(hgt, axis=1)
    light = np.clip(1.0 - 0.09 * (dx + dz), 0.55, 1.35)
    col = col * light[:, :, None] * (0.8 + 0.3 * np.clip((hgt - 40) / 160, 0, 1))[:, :, None]
    col[~has] = (14, 14, 20)
    out = np.clip(col, 0, 255).astype(np.uint8)
    if box:
        x0, z0, x1, z1 = box
        out = out[z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
        ox, oz = x0, z0
    else:
        ox, oz = -HALF, -HALF
    im = Image.fromarray(np.repeat(np.repeat(out, scale, 0), scale, 1))
    d = ImageDraw.Draw(im)
    for r in circles or ():
        cx, cz = (0 - ox) * scale, (0 - oz) * scale
        d.ellipse([cx - r * scale, cz - r * scale, cx + r * scale, cz + r * scale], outline=(255, 255, 255))
    for name, (x, z) in (marks or {}).items():
        px, pz = (x - ox) * scale, (z - oz) * scale
        d.ellipse([px - 3, pz - 3, px + 3, pz + 3], outline=(255, 230, 60), width=2)
        d.text((px + 6, pz - 6), name, fill=(255, 255, 255), stroke_width=2, stroke_fill=(0, 0, 0))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path)
    return path


def extract(world, x0, y0, z0, x1, y1, z1):
    """Sous-schematic (pour render.py / check_rules sur une zone)."""
    s = Schematic((x0, y0, z0), (x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1), (x0, y0, z0))
    s.names = list(world.sch.names)
    s.index = dict(world.sch.index)
    sub = world.G[y0:y1 + 1, z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
    np.frombuffer(s.data, dtype=np.uint16)[:] = sub.reshape(-1)
    s.block_entities = {p: v for p, v in world.sch.block_entities.items() if s.inside(*p)}
    return s


def write_entities(world, folder, log=print):
    """Ecrit entities/*.mca (tableaux, cadres, porte-armures du chateau)."""
    import math
    from nbt import DOUBLE
    chunks = {}
    for (x, y, z, eid, d, shift) in world.sch.entities:
        d = dict(d)
        for k in ("Id", "Paper.Origin", "Paper.OriginWorld", "WorldUUIDLeast", "WorldUUIDMost"):
            d.pop(k, None)
        d["id"] = nbt.string(eid)
        d["Pos"] = nbt.lst(DOUBLE, [x, y, z])
        if "block_pos" in d:
            bp = d["block_pos"][1]
            d["block_pos"] = nbt.int_array([bp[0] + shift[0], bp[1] + shift[1], bp[2] + shift[2]])
        for k, i in (("TileX", 0), ("TileY", 1), ("TileZ", 2)):
            if k in d:
                d[k] = nbt.int_(d[k][1] + shift[i])
        chunks.setdefault((math.floor(x) >> 4, math.floor(z) >> 4), []).append(d)
    os.makedirs(folder, exist_ok=True)
    for f in os.listdir(folder):
        if f.endswith(".mca"):
            os.remove(os.path.join(folder, f))
    regions = {}
    for (cx, cz), lst_ in chunks.items():
        c = {"DataVersion": nbt.int_(DATA_VERSION), "Position": nbt.int_array([cx, cz]),
             "Entities": nbt.lst(COMPOUND, lst_)}
        regions.setdefault((cx >> 5, cz >> 5), {})[(cx & 31, cz & 31)] = zlib.compress(nbt.write(c), 6)
    now = int(time.time())
    for (rx, rz), entries in regions.items():
        header, body = bytearray(8192), bytearray()
        for (lx, lz), payload in sorted(entries.items()):
            blob = struct.pack(">IB", len(payload) + 1, 2) + payload
            sectors = (len(blob) + 4095) // 4096
            offset = 2 + len(body) // 4096
            body += blob + bytes(sectors * 4096 - len(blob))
            i = 4 * (lx + lz * 32)
            header[i:i + 4] = struct.pack(">I", (offset << 8) | sectors)
            header[4096 + i:4096 + i + 4] = struct.pack(">I", now)
        with open(os.path.join(folder, f"r.{rx}.{rz}.mca"), "wb") as f:
            f.write(header)
            f.write(body)
    log(f"entites : {len(world.sch.entities)} dans {len(chunks)} chunks")


def check_world(world, log=print, y_max=141, box=None, label="controle"):
    """Regles Minecraft : liquides qui fuient, gravite, feuilles, feu. Par defaut le terrain sous l'ile ;
    box = (x0, y0, z0, x1, y1, z1) pour controler une zone (le chateau)."""
    G = world.G[:y_max]
    ox, oy, oz = -HALF, 0, -HALF
    if box:
        x0, y0, z0, x1, y1, z1 = box
        G = world.G[y0:y1 + 1, z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
        ox, oy, oz = x0, y0, z0
    names = world.sch.names
    base = [n.split(":", 1)[-1].split("[", 1)[0] for n in names]
    arr = lambda pred: np.array([pred(i) for i in range(len(names))], bool)  # noqa: E731
    air = arr(lambda i: base[i] in ("air", "cave_air"))
    liquid = arr(lambda i: base[i] in ("water", "lava"))
    wl = arr(lambda i: base[i] in ("water", "seagrass", "tall_seagrass", "kelp", "kelp_plant") or "waterlogged=true" in names[i])
    grav = arr(lambda i: base[i] in ("sand", "red_sand", "gravel", "anvil", "pointed_dripstone", "scaffolding")
               or base[i].endswith("_concrete_powder"))
    badleaf = arr(lambda i: base[i].endswith("_leaves") and "persistent=true" not in names[i] and "distance=7" in names[i]
                  or (base[i].endswith("_leaves") and "[" not in names[i]))
    fire = arr(lambda i: base[i] in ("fire", "soul_fire"))
    A, L = air[G], liquid[G]
    leak = np.zeros(G.shape, bool)
    leak[1:] |= L[1:] & A[:-1]
    leak[:, 1:] |= L[:, 1:] & A[:, :-1]
    leak[:, :-1] |= L[:, :-1] & A[:, 1:]
    leak[:, :, 1:] |= L[:, :, 1:] & A[:, :, :-1]
    leak[:, :, :-1] |= L[:, :, :-1] & A[:, :, 1:]
    Gm = grav[G]
    unsup = np.zeros(G.shape, bool)
    unsup[1:] = Gm[1:] & (A[:-1] | wl[G][:-1])
    rep = {"liquides qui fuient": int(leak.sum()), "blocs a gravite sans support": int(unsup.sum()),
           "feuilles instables": int(badleaf[G].sum()), "feu": int(fire[G].sum())}
    for k, v in rep.items():
        log(f"  {label} - {k} : {v}")
    if leak.any():
        ys, zs, xs = np.nonzero(leak)
        log("    ex. fuites : " + str([(int(x) + ox, int(y) + oy, int(z) + oz) for y, z, x in list(zip(ys, zs, xs))[:6]]))
    return rep, leak
