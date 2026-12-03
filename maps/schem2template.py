"""
Convertit une schematic WorldEdit (.schem, Sponge v2 ou v3) en map de template PartyGames :
un monde vide dans lequel la schematic est "collee", ecrit directement en fichiers de region.

Resultat : plugins/PartyGames/templates/<template>/dimensions/minecraft/<map>/
             region/   (blocs, coffres, panneaux...)
             entities/ (tableaux, armor stands... si la schematic en contient)
C'est exactement ce que AbstractGame.copyMapAsWorld copie a chaque manche. Rien a changer
dans le plugin : la map apparait au prochain demarrage du serveur (scanTemplates).

Placement (comme WorldEdit) :
  - par defaut      : `//paste -o`, les blocs reviennent a leurs coordonnees d'origine ;
  - --at X Y Z      : `//paste` avec le joueur en X Y Z (l'origine de la copie va en X Y Z) ;
  - --centrer       : comme par defaut, mais la schematic est recentree sur x=0, z=0 (Y garde).

Monde vide : les mondes de manche utilisent le generateur normal du serveur. Autour de la
schematic, on ecrit donc des chunks vides (--marge, en chunks) pour qu'aucun terrain ne
soit genere a portee de vue des joueurs.

Lumiere et heightmaps ne sont pas ecrites : le serveur les recalcule au chargement.

Exemples :
  python maps/schem2template.py banquise --template rope_jump
  python maps/schem2template.py SKY2 --template smash_bros --map ciel --centrer
  python maps/schem2template.py chemin/vers/map.schem --sortie C:/tmp/test_map
"""
import argparse
import math
import os
import re
import shutil
import struct
import sys
import time
import zipfile
import zlib
from array import array

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nbt  # noqa: E402
from nbt import (BYTE, COMPOUND, DOUBLE, INT, INT_ARRAY, LIST, STRING)  # noqa: E402

SERVER_DIR = r"C:\Jeux\MC Servers\Dev 26.1.2"
SERVER_JAR = os.path.join(SERVER_DIR, "versions", "26.1.2", "server-26.1.2.jar")
SERVER_DATA_VERSION = 4790  # Minecraft 26.1.2

MIN_Y, MAX_Y = -64, 319          # monde de manche : dimension overworld
MIN_SECTION, MAX_SECTION = MIN_Y >> 4, MAX_Y >> 4
AIR = "minecraft:air"
DEFAULT_MARGIN = 10              # = view-distance du serveur de dev


def die(msg):
    sys.exit("ERREUR : " + msg)


# ====================================================================== lecture schematic
def _varints(data, count):
    out = array("i", bytes(4 * count))
    i = pos = 0
    n = len(data)
    while i < count:
        if pos >= n:
            die("donnees de blocs tronquees dans la schematic")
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


def _palette(compound):
    """Palette schematic {etat: index} -> liste d'etats indexee."""
    names = [None] * (max(v for _, v in compound.values()) + 1)
    for name, (_, idx) in compound.items():
        names[idx] = name if ":" in name.split("[", 1)[0] else "minecraft:" + name
    return [n if n is not None else AIR for n in names]


def _get(c, key, default=None):
    v = c.get(key)
    return default if v is None else v[1]


class Schem:
    """Schematic decodee. Coordonnees relatives au coin minimum (0..W-1, 0..H-1, 0..L-1)."""

    def __init__(self, path):
        _, root = nbt.read_file(path)
        s = _get(root, "Schematic") if "Schematic" in root else root
        self.version = _get(s, "Version", 1)
        self.data_version = _get(s, "DataVersion", 0)
        self.W, self.H, self.L = (_get(s, k) & 0xFFFF for k in ("Width", "Height", "Length"))
        offset = _get(s, "Offset", [0, 0, 0])
        meta = _get(s, "Metadata", {})
        n = self.W * self.H * self.L
        self.block_entities = []   # (x, y, z, id, compound de donnees)
        self.entities = []         # (x, y, z doubles, id, compound de donnees)
        self.biome_names = None
        self.biomes = None
        self.biomes_3d = False

        if self.version >= 3:
            we = _get(meta, "WorldEdit", {})
            origin = _get(we, "Origin", [0, 0, 0])
            self.min = [origin[i] + offset[i] for i in range(3)]
            self.origin = list(origin)
            blocks = _get(s, "Blocks")
            if blocks is None:
                die("schematic v3 sans blocs")
            self.names = _palette(_get(blocks, "Palette"))
            self.data = _varints(_get(blocks, "Data"), n)
            for be in _get(blocks, "BlockEntities", (COMPOUND, []))[1]:
                pos = _get(be, "Pos")
                data = dict(_get(be, "Data", {}))
                self.block_entities.append((*pos, _get(be, "Id"), data))
            for e in _get(s, "Entities", (COMPOUND, []))[1]:
                p = _get(e, "Pos")[1]
                data = dict(_get(e, "Data", {}))
                self.entities.append((p[0], p[1], p[2], _get(e, "Id"), data))
            bio = _get(s, "Biomes")
            if bio is not None:
                self.biome_names = _palette(_get(bio, "Palette"))
                self.biomes = _varints(_get(bio, "Data"), n)
                self.biomes_3d = True
        elif self.version == 2:
            # v2 : Offset = coin minimum absolu, origine = min - WEOffset
            self.min = list(offset)
            we_off = [_get(meta, k, 0) for k in ("WEOffsetX", "WEOffsetY", "WEOffsetZ")]
            self.origin = [self.min[i] - we_off[i] for i in range(3)]
            self.names = _palette(_get(s, "Palette"))
            self.data = _varints(_get(s, "BlockData"), n)
            for be in _get(s, "BlockEntities", (COMPOUND, []))[1]:
                data = {k: v for k, v in be.items() if k not in ("Pos", "Id")}
                self.block_entities.append((*_get(be, "Pos"), _get(be, "Id"), data))
            for e in _get(s, "Entities", (COMPOUND, []))[1]:
                # v2 (WorldEdit 7) : position absolue d'origine
                p = _get(e, "Pos")[1]
                data = {k: v for k, v in e.items() if k not in ("Pos", "Id")}
                self.entities.append((p[0] - self.min[0], p[1] - self.min[1], p[2] - self.min[2],
                                      _get(e, "Id"), data))
            if "BiomePalette" in s:
                self.biome_names = _palette(_get(s, "BiomePalette"))
                self.biomes = _varints(_get(s, "BiomeData"), self.W * self.L)
        else:
            die(f"format de schematic v{self.version} non gere (seuls v2 et v3 le sont)")

    def biome_at(self, x, y, z):
        if self.biomes is None:
            return None
        if self.biomes_3d:
            return self.biome_names[self.biomes[x + z * self.W + y * self.W * self.L]]
        return self.biome_names[self.biomes[x + z * self.W]]


# ====================================================================== chunks
def _bits_needed(n, minimum):
    return max(minimum, (n - 1).bit_length())


def _pack(indices, bits):
    """Empaquette des index dans des longs (sans debordement entre deux longs, format 1.16+)."""
    per_long = 64 // bits
    out = []
    for start in range(0, len(indices), per_long):
        v = 0
        for j, idx in enumerate(indices[start:start + per_long]):
            v |= idx << (j * bits)
        if v >= 1 << 63:
            v -= 1 << 64
        out.append(v)
    return out


def _block_state(name):
    m = re.fullmatch(r"([^\[]+)(?:\[(.*)\])?", name)
    state = {"Name": nbt.string(m.group(1))}
    if m.group(2):
        props = {}
        for kv in m.group(2).split(","):
            k, _, v = kv.partition("=")
            props[k.strip()] = nbt.string(v.strip())
        state["Properties"] = nbt.compound(props)
    return nbt.compound(state)


def _section(sy, blocks, biome_cells, names):
    """blocks : array de 4096 index globaux (0 = air) ou None ; biome_cells : 64 noms de biome."""
    if blocks is None:
        bs = {"palette": nbt.lst(COMPOUND, [_block_state(AIR)[1]])}
    else:
        local, order = {}, []
        idx = []
        for g in blocks:
            li = local.get(g)
            if li is None:
                li = local[g] = len(order)
                order.append(g)
            idx.append(li)
        bs = {"palette": nbt.lst(COMPOUND, [_block_state(names[g])[1] for g in order])}
        if len(order) > 1:
            bs["data"] = nbt.long_array(_pack(idx, _bits_needed(len(order), 4)))

    blocal, border, bidx = {}, [], []
    for b in biome_cells:
        li = blocal.get(b)
        if li is None:
            li = blocal[b] = len(border)
            border.append(b)
        bidx.append(li)
    bio = {"palette": nbt.lst(STRING, border)}
    if len(border) > 1:
        bio["data"] = nbt.long_array(_pack(bidx, _bits_needed(len(border), 1)))

    return {"Y": nbt.byte(sy), "block_states": nbt.compound(bs), "biomes": nbt.compound(bio)}


def _chunk(cx, cz, data_version, sections, block_entities):
    return {
        "DataVersion": nbt.int_(data_version),
        "xPos": nbt.int_(cx),
        "yPos": nbt.int_(MIN_SECTION),
        "zPos": nbt.int_(cz),
        "Status": nbt.string("minecraft:full"),
        "LastUpdate": nbt.long(0),
        "InhabitedTime": nbt.long(0),
        "isLightOn": nbt.byte(0),  # lumiere recalculee par le serveur au chargement
        "sections": nbt.lst(COMPOUND, sections),
        "block_entities": nbt.lst(COMPOUND, block_entities),
        "block_ticks": nbt.lst(COMPOUND, []),
        "fluid_ticks": nbt.lst(COMPOUND, []),
        "PostProcessing": nbt.lst(LIST, [(0, []) for _ in range(MAX_SECTION - MIN_SECTION + 1)]),
        "structures": nbt.compound({"References": nbt.compound(), "starts": nbt.compound()}),
    }


# ====================================================================== fichiers de region
def write_regions(folder, chunks):
    """chunks : {(cx, cz): compound}. Ecrit les fichiers r.X.Z.mca (compression zlib)."""
    os.makedirs(folder, exist_ok=True)
    by_region = {}
    for (cx, cz), c in chunks.items():
        by_region.setdefault((cx >> 5, cz >> 5), {})[(cx & 31, cz & 31)] = c
    now = int(time.time())
    total = 0
    for (rx, rz), entries in by_region.items():
        header = bytearray(8192)
        body = bytearray()
        for (lx, lz), c in sorted(entries.items()):
            payload = zlib.compress(nbt.write(c))
            blob = struct.pack(">IB", len(payload) + 1, 2) + payload
            sectors = (len(blob) + 4095) // 4096
            if sectors > 255:
                die(f"chunk {lx + rx * 32},{lz + rz * 32} trop gros (> 1 Mo compresse)")
            offset = 2 + len(body) // 4096
            body += blob + bytes(sectors * 4096 - len(blob))
            i = 4 * (lx + lz * 32)
            header[i:i + 4] = struct.pack(">I", (offset << 8) | sectors)
            header[4096 + i:4096 + i + 4] = struct.pack(">I", now)
        path = os.path.join(folder, f"r.{rx}.{rz}.mca")
        with open(path, "wb") as f:
            f.write(header)
            f.write(body)
        total += 8192 + len(body)
    return total


# ====================================================================== conversion
def known_blocks():
    try:
        with zipfile.ZipFile(SERVER_JAR) as z:
            names = {m.group(1) for n in z.namelist()
                     if (m := re.match(r"data/minecraft/loot_table/blocks/(.+)\.json", n))}
        return names | {"air", "cave_air", "void_air", "water", "lava", "barrier", "light",
                        "structure_void", "bubble_column", "fire", "soul_fire", "moving_piston",
                        "piston_head", "nether_portal", "end_portal", "end_gateway", "frosted_ice",
                        "end_portal_frame", "spawner", "budding_amethyst", "reinforced_deepslate",
                        "infested_stone", "command_block", "jigsaw", "structure_block"}
    except OSError:
        return None


def convert(schem, out_dir, shift, margin, default_biome, margin_east=0):
    W, H, L = schem.W, schem.H, schem.L
    x0, y0, z0 = (schem.min[i] + shift[i] for i in range(3))
    if y0 < MIN_Y or y0 + H - 1 > MAX_Y:
        die(f"la map irait de y={y0} a y={y0 + H - 1}, hors du monde ({MIN_Y}..{MAX_Y}). Utilise --at.")

    # Palette globale : 0 = air
    names = [AIR]
    remap = array("i")
    index = {AIR: 0}
    for n in schem.names:
        if n == AIR:
            remap.append(0)
        else:
            if n not in index:
                index[n] = len(names)
                names.append(n)
            remap.append(index[n])

    # Blocs -> sections (cx, sy, cz) -> 4096 index
    sections = {}
    data = schem.data
    WL = W * L
    for y in range(H):
        ay = y0 + y
        sy, ly = ay >> 4, (ay & 15) << 8
        for z in range(L):
            az = z0 + z
            cz, lz = az >> 4, (az & 15) << 4
            base = y * WL + z * W
            for x in range(W):
                g = remap[data[base + x]]
                if g == 0:
                    continue
                ax = x0 + x
                key = (ax >> 4, sy, cz)
                sec = sections.get(key)
                if sec is None:
                    sec = sections[key] = array("H", bytes(8192))
                sec[ly | lz | (ax & 15)] = g

    # Block entities (coffres, panneaux...)
    bents = {}
    for (x, y, z, bid, d) in schem.block_entities:
        ax, ay, az = x0 + x, y0 + y, z0 + z
        d = dict(d)
        d.pop("Id", None)
        d.pop("Pos", None)
        d["id"] = nbt.string(bid)
        d["x"], d["y"], d["z"] = nbt.int_(ax), nbt.int_(ay), nbt.int_(az)
        d["keepPacked"] = nbt.byte(0)
        bents.setdefault((ax >> 4, az >> 4), []).append(d)

    # Entites (tableaux, armor stands...)
    ents = {}
    for (x, y, z, eid, d) in schem.entities:
        ax, ay, az = x0 + x, y0 + y, z0 + z
        d = dict(d)
        for k in ("Id", "Paper.Origin", "Paper.OriginWorld", "WorldUUIDLeast", "WorldUUIDMost"):
            d.pop(k, None)
        d["id"] = nbt.string(eid)
        d["Pos"] = nbt.lst(DOUBLE, [ax, ay, az])
        if "block_pos" in d:  # objets accroches (tableaux, cadres)
            bp = d["block_pos"][1]
            d["block_pos"] = nbt.int_array([bp[0] + shift[0], bp[1] + shift[1], bp[2] + shift[2]])
        for k, s in (("TileX", 0), ("TileY", 1), ("TileZ", 2)):
            if k in d:
                d[k] = nbt.int_(d[k][1] + shift[s])
        ents.setdefault((math.floor(ax) >> 4, math.floor(az) >> 4), []).append(d)

    # Biomes d'une section : cellules 4x4x4 echantillonnees au centre
    def biome_cells(cx, sy, cz):
        cells = []
        for by in range(4):
            for bz in range(4):
                for bx in range(4):
                    ax, ay, az = cx * 16 + bx * 4 + 2, sy * 16 + by * 4 + 2, cz * 16 + bz * 4 + 2
                    lx, ly, lz = ax - x0, ay - y0, az - z0
                    b = None
                    if 0 <= lx < W and 0 <= ly < H and 0 <= lz < L:
                        b = schem.biome_at(lx, ly, lz)
                    cells.append(b or default_biome)
        return cells

    # Chunks : emprise de la schematic + marge de chunks vides
    cx_min, cx_max = (x0 >> 4) - margin, ((x0 + W - 1) >> 4) + margin + margin_east
    cz_min, cz_max = (z0 >> 4) - margin, ((z0 + L - 1) >> 4) + margin
    chunks = {}
    empty_cells = [default_biome] * 64
    for cx in range(cx_min, cx_max + 1):
        for cz in range(cz_min, cz_max + 1):
            secs = []
            for sy in range(MIN_SECTION, MAX_SECTION + 1):
                blocks = sections.get((cx, sy, cz))
                touches = schem.biomes is not None and (
                    x0 - 16 < cx * 16 < x0 + W and y0 - 16 < sy * 16 < y0 + H and z0 - 16 < cz * 16 < z0 + L)
                cells = biome_cells(cx, sy, cz) if touches else empty_cells
                secs.append(_section(sy, blocks, cells, names))
            chunks[(cx, cz)] = _chunk(cx, cz, schem.data_version, secs, bents.get((cx, cz), []))

    size = write_regions(os.path.join(out_dir, "region"), chunks)

    if ents:
        echunks = {}
        for (cx, cz), lst in ents.items():
            echunks[(cx, cz)] = {
                "DataVersion": nbt.int_(schem.data_version),
                "Position": nbt.int_array([cx, cz]),
                "Entities": nbt.lst(COMPOUND, lst),
            }
        size += write_regions(os.path.join(out_dir, "entities"), echunks)

    return {
        "names": names,
        "chunks": len(chunks),
        "size": size,
        "bbox": ((x0, y0, z0), (x0 + W - 1, y0 + H - 1, z0 + L - 1)),
        "block_entities": sum(len(v) for v in bents.values()),
        "entities": sum(len(v) for v in ents.values()),
    }


# ====================================================================== ligne de commande
def resolve_schem(arg, server):
    if os.path.isfile(arg):
        return arg
    name = arg if arg.endswith(".schem") else arg + ".schem"
    for folder in (os.path.join(server, "plugins", "WorldEdit", "schematics"),
                   os.path.join(server, "plugins", "PartyGames", "schematics")):
        p = os.path.join(folder, name)
        if os.path.isfile(p):
            return p
    die(f"schematic introuvable : {arg} (ni chemin, ni dans plugins/WorldEdit/schematics)")


def resolve_template(server, name):
    root = os.path.join(server, "plugins", "PartyGames", "templates")
    if os.path.isdir(root):
        for d in os.listdir(root):
            if d.lower() == name.lower() and os.path.isdir(os.path.join(root, d)):
                return os.path.join(root, d)
    return None


def main():
    ap = argparse.ArgumentParser(description="Schematic WorldEdit -> map de template PartyGames (monde vide).")
    ap.add_argument("schematic", help="fichier .schem, ou nom d'une schematic de plugins/WorldEdit/schematics")
    ap.add_argument("--template", help="template cible (rope_jump, smash_bros, the_floor_is_water, dungeon...)")
    ap.add_argument("--map", help="nom de la map (defaut : nom du fichier, en minuscules)")
    ap.add_argument("--sortie", help="ecrire le dossier de la map ici au lieu d'un template (pour tester)")
    ap.add_argument("--server", default=SERVER_DIR, help="dossier du serveur (defaut : serveur de dev)")
    place = ap.add_mutually_exclusive_group()
    place.add_argument("--at", nargs=3, type=int, metavar=("X", "Y", "Z"),
                       help="coller comme `//paste` avec le joueur en X Y Z")
    place.add_argument("--centrer", action="store_true", help="recentrer la map sur x=0, z=0 (Y inchange)")
    ap.add_argument("--marge", type=int, default=DEFAULT_MARGIN,
                    help=f"chunks vides autour de la map (defaut {DEFAULT_MARGIN})")
    ap.add_argument("--marge-est", type=int, default=0,
                    help="chunks vides en plus vers +x (Forge en folie : forges recopiees tous les 256 blocs)")
    ap.add_argument("--biome", default="minecraft:plains",
                    help="biome hors schematic ou si elle n'en contient pas (defaut minecraft:plains)")
    ap.add_argument("--remplacer", action="store_true", help="ecraser la map si elle existe deja")
    ap.add_argument("--creer-template", metavar="MODELE",
                    help="si --template n'existe pas, le creer en reprenant le level.dat du template MODELE")
    args = ap.parse_args()

    path = resolve_schem(args.schematic, args.server)
    map_name = (args.map or os.path.splitext(os.path.basename(path))[0]).lower()
    if not re.fullmatch(r"[a-z0-9_.-]+", map_name):
        die(f"nom de map invalide : '{map_name}' (lettres minuscules, chiffres, _ . - uniquement)")

    if args.sortie:
        dest = os.path.abspath(args.sortie)
    else:
        if not args.template:
            die("indique --template <nom> (ou --sortie <dossier> pour un test)")
        tdir = resolve_template(args.server, args.template)
        if tdir is None:
            if not args.creer_template:
                die(f"template '{args.template}' introuvable. Ajoute --creer-template <modele> pour le creer.")
            model = resolve_template(args.server, args.creer_template)
            if model is None or not os.path.isfile(os.path.join(model, "level.dat")):
                die(f"template modele '{args.creer_template}' introuvable ou sans level.dat")
            tdir = os.path.join(args.server, "plugins", "PartyGames", "templates", args.template.lower())
            os.makedirs(tdir)
            shutil.copy2(os.path.join(model, "level.dat"), os.path.join(tdir, "level.dat"))
            print(f"Template cree : {tdir} (level.dat de '{os.path.basename(model)}')")
        dest = os.path.join(tdir, "dimensions", "minecraft", map_name)

    if os.path.exists(dest) and not args.remplacer:
        die(f"{dest} existe deja. Ajoute --remplacer pour l'ecraser.")

    t = time.time()
    schem = Schem(path)
    print(f"Schematic : {path}")
    print(f"  v{schem.version}, DataVersion {schem.data_version}, {schem.W}x{schem.H}x{schem.L}, "
          f"coin min {schem.min}, origine {schem.origin}")
    if schem.data_version > SERVER_DATA_VERSION:
        print(f"  ATTENTION : schematic plus recente que le serveur ({SERVER_DATA_VERSION}).")
    if schem.data_version < 2860:
        die("schematic anterieure a la 1.18 : format de chunk different, non gere.")

    if args.at:
        shift = [args.at[i] - schem.origin[i] for i in range(3)]
    elif args.centrer:
        shift = [-(schem.min[0] + schem.W // 2), 0, -(schem.min[2] + schem.L // 2)]
    else:
        shift = [0, 0, 0]

    # Ecriture dans un dossier temporaire puis remplacement : jamais de map a moitie ecrite
    tmp = dest + ".tmp"
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    try:
        info = convert(schem, tmp, shift, max(0, args.marge), args.biome, max(0, args.marge_est))
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    if os.path.exists(dest):
        # Les reglages de la map (map.yml : heure, effets...) survivent au remplacement
        settings = os.path.join(dest, "map.yml")
        if os.path.isfile(settings):
            shutil.copy2(settings, os.path.join(tmp, "map.yml"))
        shutil.rmtree(dest)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    os.replace(tmp, dest)

    known = known_blocks()
    if known and schem.data_version == SERVER_DATA_VERSION:
        def is_known(n):
            base = n.split(":", 1)[-1].split("[", 1)[0]
            # Variantes murales (wall_sign, wall_banner, coral_wall_fan...) : pas de loot table propre
            return base in known or base.replace("wall_", "", 1) in known
        unknown = sorted({n for n in info["names"] if not is_known(n)})
        if unknown:
            print("  ATTENTION : blocs inconnus de la 26.1.2 (deviendront de l'air) : " + ", ".join(unknown[:20]))

    (ax, ay, az), (bx, by, bz) = info["bbox"]
    print(f"Map ecrite : {dest}")
    print(f"  blocs de x={ax}..{bx}, y={ay}..{by}, z={az}..{bz} "
          f"(centre ~ {(ax + bx) / 2:.1f}, {(az + bz) / 2:.1f})")
    print(f"  {info['chunks']} chunks ({args.marge} de marge), {info['block_entities']} block entities, "
          f"{info['entities']} entites, {info['size'] / 1024 / 1024:.1f} Mo, {time.time() - t:.1f} s")
    if not args.sortie:
        print("  Redemarre le serveur pour que PartyGames detecte la nouvelle map.")


if __name__ == "__main__":
    main()
