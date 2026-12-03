"""
Controle "regles de Minecraft" d'une schematic : ce qui casserait une fois la map chargee
en jeu (ticks aleatoires, mises a jour de blocs).

    python maps/check_rules.py chemin/ou/nom.schem [autre.schem ...]

Signale :
  - lave a portee d'un bloc inflammable (risque d'incendie) ;
  - blocs soumis a la gravite poses sur du vide ;
  - feuilles non persistantes (elles disparaissent) ;
  - glace / couches de neige a portee d'une lumiere >= 12 (elles fondent) ;
  - sources de liquide qui deborderaient (air a cote ou dessous) ;
  - feu, coraux vivants hors de l'eau.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from schemlib import Schematic  # noqa: E402

SCHEM_DIR = r"C:\Jeux\MC Servers\Dev 26.1.2\plugins\WorldEdit\schematics"
WOODS = ("oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry", "pale_oak", "bamboo")
FLAMMABLE_PARTS = ("_leaves", "_wool", "_carpet", "hay_block", "bookshelf", "tnt", "coal_block", "dried_kelp_block",
                   "target", "beehive", "bee_nest", "composter", "lectern", "scaffolding", "vine", "short_grass",
                   "tall_grass", "fern", "dead_bush", "azalea", "moss_carpet", "moss_block")
GRAVITY = {"sand", "red_sand", "gravel", "suspicious_sand", "suspicious_gravel", "anvil", "chipped_anvil",
           "damaged_anvil", "dragon_egg", "scaffolding"}
LIGHT = {"glowstone": 15, "sea_lantern": 15, "lantern": 15, "jack_o_lantern": 15, "shroomlight": 15,
         "ochre_froglight": 15, "verdant_froglight": 15, "pearlescent_froglight": 15, "beacon": 15, "lava": 15,
         "fire": 15, "campfire": 15, "conduit": 15, "torch": 14, "wall_torch": 14, "end_rod": 14,
         "redstone_lamp": 15, "copper_bulb": 15, "lit_pumpkin": 15, "cave_vines": 14, "cave_vines_plant": 14,
         "furnace": 13, "blast_furnace": 13, "smoker": 13, "respawn_anchor": 15, "end_gateway": 15,
         "nether_portal": 11, "crying_obsidian": 10, "soul_lantern": 10, "soul_torch": 10, "soul_wall_torch": 10,
         "soul_campfire": 10, "magma_block": 3, "sea_pickle": 15, "candle": 12, "glow_lichen": 7}


def _base(name):
    return name.split(":", 1)[-1].split("[", 1)[0]


def _props(name):
    if "[" not in name:
        return {}
    return dict(kv.split("=", 1) for kv in name.split("[", 1)[1].rstrip("]").split(",") if "=" in kv)


def _light_level(name):
    b, p = _base(name), _props(name)
    if b == "light":
        return int(p.get("level", 15))
    if b in ("campfire", "soul_campfire", "redstone_lamp", "furnace", "blast_furnace", "smoker", "copper_bulb") \
            or b.endswith("copper_bulb"):
        if p.get("lit", "true") != "true":
            return 0
    if b.endswith("_candle") or b == "candle":
        return 3 * int(p.get("candles", 1)) if p.get("lit") == "true" else 0
    if b in ("cave_vines", "cave_vines_plant"):
        return 14 if p.get("berries") == "true" else 0
    if b == "sea_pickle":
        return 6 + 3 * (int(p.get("pickles", 1)) - 1) if p.get("waterlogged") == "true" else 0
    for k, v in LIGHT.items():
        if b == k:
            return v
    if b.endswith("_froglight"):
        return 15
    return 0


def _flammable(b):
    if b.startswith(("crimson", "warped", "stripped_crimson", "stripped_warped")):
        return False
    if any(b.startswith(w + "_") or b.startswith("stripped_" + w + "_") for w in WOODS) and \
            not b.endswith(("_sign", "_hanging_sign", "_button", "_pressure_plate", "_door", "_trapdoor")):
        return True
    return any(k in b for k in FLAMMABLE_PARTS)


def _dilate(mask, steps, up_only=False):
    """Dilatation (voisinage 6) repetee `steps` fois."""
    m = mask.copy()
    for _ in range(steps):
        n = m.copy()
        n[1:] |= m[:-1]
        if not up_only:
            n[:-1] |= m[1:]
        n[:, 1:] |= m[:, :-1]
        n[:, :-1] |= m[:, 1:]
        n[:, :, 1:] |= m[:, :, :-1]
        n[:, :, :-1] |= m[:, :, 1:]
        m = n
    return m


def check(path, verbose=True):
    sch = Schematic.load(path)
    g = np.frombuffer(sch.data, dtype=np.uint16).reshape(sch.H, sch.L, sch.W)  # [y, z, x]
    names = sch.names
    bases = [_base(n) for n in names]
    n = len(names)
    f = lambda pred: np.array([pred(i) for i in range(n)], bool)  # noqa: E731
    air = f(lambda i: bases[i] in ("air", "cave_air", "void_air"))
    lava = f(lambda i: bases[i] == "lava")
    water = f(lambda i: bases[i] in ("water", "bubble_column") or _props(names[i]).get("waterlogged") == "true")
    flam = f(lambda i: _flammable(bases[i]))
    grav = f(lambda i: bases[i] in GRAVITY or bases[i].endswith("_concrete_powder"))
    leaves = f(lambda i: bases[i].endswith("_leaves") and _props(names[i]).get("persistent") != "true")
    melt = f(lambda i: bases[i] in ("ice", "frosted_ice") or bases[i] == "snow")
    fire = f(lambda i: bases[i] in ("fire", "soul_fire"))
    coral = f(lambda i: ("coral" in bases[i]) and not bases[i].startswith("dead_"))
    source = f(lambda i: bases[i] in ("water", "lava") and _props(names[i]).get("level", "0") == "0")
    lvl = np.array([_light_level(nm) for nm in names], np.int16)

    report = {}
    A = air[g]
    # 1) lave pres d'inflammable : zone jusqu'a 4 blocs au-dessus et 4 a cote de la lave
    L = lava[g]
    if L.any():
        zone = L.copy()
        for _ in range(4):
            z2 = zone.copy()
            z2[1:] |= zone[:-1]           # monte
            zone = z2
        zone = _dilate(zone, 4)
        hit = zone & flam[g]
        report["lave pres d'un bloc inflammable"] = int(hit.sum())
        if hit.any():
            ys, zs, xs = np.nonzero(hit)
            report["  ex. inflammables"] = sorted({names[g[y, z, x]].split(':')[-1] for y, z, x in
                                                    zip(ys[:2000], zs[:2000], xs[:2000])})[:8]
            report["  ex. positions"] = [(int(sch.mx + x), int(sch.my + y), int(sch.mz + z))
                                         for y, z, x in list(zip(ys, zs, xs))[:5]]
    # 2) gravite sur du vide
    Gm = grav[g]
    below_air = np.zeros_like(A)
    below_air[1:] = A[:-1] | water[g][:-1]
    below_air[0] = True  # bas de la schematic : rien dessous
    bad = Gm & below_air
    report["blocs a gravite sans support"] = int(bad.sum())
    if bad.any():
        ys, zs, xs = np.nonzero(bad)
        report["  ex. gravite"] = [(int(sch.mx + x), int(sch.my + y), int(sch.mz + z), names[g[y, z, x]].split(':')[-1])
                                   for y, z, x in list(zip(ys, zs, xs))[:5]]
    # 3) feuilles non persistantes
    report["feuilles non persistantes"] = int(leaves[g].sum())
    # 4) glace / neige qui fond (lumiere de bloc >= 12)
    M = melt[g]
    if M.any():
        Lv = lvl[g]
        lit = np.zeros(g.shape, bool)
        for level in range(12, 16):
            src = Lv == level
            if src.any():
                lit |= _dilate(src, level - 12)
        hit = M & lit
        report["glace/neige a cote d'une lumiere >= 12"] = int(hit.sum())
        if hit.any():
            ys, zs, xs = np.nonzero(hit)
            report["  ex. fonte"] = [(int(sch.mx + x), int(sch.my + y), int(sch.mz + z), names[g[y, z, x]].split(':')[-1])
                                     for y, z, x in list(zip(ys, zs, xs))[:5]]
    # 5) sources de liquide qui debordent
    S = source[g]
    if S.any():
        leak = np.zeros_like(S)
        leak[1:] |= S[1:] & A[:-1]          # air dessous
        leak[:, 1:] |= S[:, 1:] & A[:, :-1]
        leak[:, :-1] |= S[:, :-1] & A[:, 1:]
        leak[:, :, 1:] |= S[:, :, 1:] & A[:, :, :-1]
        leak[:, :, :-1] |= S[:, :, :-1] & A[:, :, 1:]
        report["sources de liquide qui debordent"] = int(leak.sum())
        if leak.any():
            ys, zs, xs = np.nonzero(leak)
            report["  ex. fuites"] = [(int(sch.mx + x), int(sch.my + y), int(sch.mz + z), names[g[y, z, x]].split(':')[-1])
                                      for y, z, x in list(zip(ys, zs, xs))[:5]]
    # 6) feu, coraux vivants hors de l'eau
    report["feu"] = int(fire[g].sum())
    C = coral[g]
    if C.any():
        W = water[g]
        wet = _dilate(W, 1)
        report["coraux vivants hors de l'eau"] = int((C & ~wet).sum())

    if verbose:
        print(f"{os.path.basename(path)} ({sch.W}x{sch.H}x{sch.L})")
        for k, v in report.items():
            flag = "" if (isinstance(v, int) and v == 0) or k.startswith("  ") else "  <--"
            print(f"  {k} : {v}{flag}")
    return report


if __name__ == "__main__":
    for arg in sys.argv[1:]:
        p = arg if os.path.isfile(arg) else os.path.join(SCHEM_DIR, arg if arg.endswith(".schem") else arg + ".schem")
        check(p)
