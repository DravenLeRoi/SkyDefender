"""Ponts des iles nord et sud : copie du pont de la serre (ile est), tourne d'un quart de tour.

Reference : pont en arc de 18 x 7 entre l'ile principale et l'ile est (x 80..99, z 4..10, y 189..194), bati en jeu
par l'utilisateur. Nord : l'ancien pont (x 8..13, z -88..-66) est retire, le nouveau prend sa place. Sud : pont neuf
en face du milieu de l'ile. Tout sort en retouches de blocs pour furniture_import.yml.
"""
import collections

import large
import lib

# Etat d'avant les ponts et les decors (2026-12-03, 0 h 36) : tout se calcule a partir de lui, puis se compare a la
# carte en ligne (iles.py) pour n'envoyer que les blocs qui different.
W = large.Wide("region_avant_iles", "large_avant_iles.pkl")
REF = (80, 99, 189, 194, 4, 10)                  # x0, x1, y0, y1, z0, z1
UC, VC = 89.5, 7                                 # centre du pont de reference (le long de x, en travers z)
TERRAIN = ("grass_block", "dirt", "stone", "cobblestone", "andesite", "podzol", "coarse_dirt", "gravel", "tuff",
           "deepslate", "diorite", "granite", "iron_ore", "lapis_ore", "gold_ore", "diamond_ore")
SOFT = ("short_grass", "tall_grass", "fern", "dandelion", "poppy", "blue_orchid", "oxeye_daisy", "cornflower", "azure_bluet")


def reference():
    out = []
    x0, x1, y0, y1, z0, z1 = REF
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            for z in range(z0, z1 + 1):
                s = W.at(x, y, z)
                if "spruce" in s.split("[")[0]:
                    out.append((x - UC, y, z - VC, s))
    return out


def turn(state, dirs):
    """Etat de bloc apres le changement d'axes : dirs = {ancienne direction: nouvelle}."""
    if "[" not in state:
        return state
    name, props = state[:-1].split("[")
    kv = dict(p.split("=") for p in props.split(","))
    out = {}
    for k, v in kv.items():
        if k in dirs:                              # raccords d'une barriere : east=true -> south=true
            out[dirs[k]] = v
        elif k == "facing" and v in dirs:
            out[k] = dirs[v]
        elif k == "axis" and v in ("x", "z"):
            out[k] = "z" if v == "x" else "x"
        else:
            out[k] = v
    return name + "[" + ",".join(f"{k}={out[k]}" for k in sorted(out)) + "]"


def bridge(cx, cz, main_south):
    """Le pont de reference pose le long de z, centre en (cx, cz) ; main_south : l'ile principale est au sud (+z)."""
    blocks = {}
    if main_south:      # u (ouest = ile principale) -> +z
        dirs = {"west": "south", "east": "north", "south": "east", "north": "west"}
        sign = -1
    else:               # u (ouest = ile principale) -> -z
        dirs = {"west": "north", "east": "south", "south": "east", "north": "west"}
        sign = 1
    for (u, y, v, s) in reference():
        x, z = cx + int(v), int(round(cz + sign * u))
        blocks[(x, y, z)] = turn(s, dirs)
    return blocks


def plan(blocks, edits, x0, x1, z0, z1, ys):
    for y in ys:
        print(f"   y={y}")
        for z in range(z0, z1 + 1):
            line = ""
            for x in range(x0, x1 + 1):
                s = edits.get((x, y, z), W.at(x, y, z))
                b = s.split("[")[0]
                line += "." if lib.empty(b) else ("," if b in TERRAIN else large.gtop(b))
            print(f"   {z:5d} {line}")


def build():
    edits = collections.OrderedDict()
    notes = []
    # ── nord : retrait de l'ancien pont ──
    old = 0
    for x in range(8, 14):
        for y in range(188, 198):
            for z in range(-88, -65):
                if "spruce" in W.b(x, y, z):
                    edits[(x, y, z)] = "air"
                    old += 1
    notes.append(f"ancien pont nord : {old} blocs retires")
    # terre laissee a nu la ou l'ancien pont reposait : herbe
    for x in range(7, 15):
        for z in list(range(-90, -84)) + list(range(-70, -64)):
            if W.b(x, 191, z) == "dirt" and lib.empty(edits.get((x, 192, z), W.at(x, 192, z)).split("[")[0]):
                edits[(x, 191, z)] = "grass_block[snowy=false]"
    for name, cx, cz, main_south in (("nord", 10, -77.5, True), ("sud", 18, 77.5, False)):
        blocks = bridge(cx, cz, main_south)
        placed = skipped = replaced = 0
        for (x, y, z), s in sorted(blocks.items()):
            cur = edits.get((x, y, z), W.at(x, y, z)).split("[")[0]
            if lib.empty(cur) or cur in SOFT:
                edits[(x, y, z)] = s
                placed += 1
            elif cur in TERRAIN:
                if y >= 191:                       # au niveau du sol : le pont remplace l'herbe, comme a la serre
                    edits[(x, y, z)] = s
                    replaced += 1
                else:
                    skipped += 1                   # appui noye dans la terre
            else:
                raise SystemExit(f"pont {name} : {cur} en {x, y, z}")
        # herbes hautes dans l'emprise du tablier
        xs = [p[0] for p in blocks]
        zs = [p[2] for p in blocks]
        for x in range(min(xs), max(xs) + 1):
            for z in range(min(zs), max(zs) + 1):
                for y in (192, 193):
                    if (x, y, z) not in blocks and W.b(x, y, z) in SOFT:
                        edits[(x, y, z)] = "air"
        notes.append(f"pont {name} : x {min(xs)}..{max(xs)}, z {min(zs)}..{max(zs)}, {placed} blocs poses, "
                     f"{replaced} a la place du sol, {skipped} appuis noyes non poses")
    return edits, notes


if __name__ == "__main__":
    ref = reference()
    print("reference :", len(ref), "blocs", collections.Counter(s.split("[")[0] for _, _, _, s in ref).most_common())
    edits, notes = build()
    for n in notes:
        print(n)
    print("--- nord, apres")
    plan(None, edits, 5, 15, -90, -64, (191, 192, 193, 194))
    print("--- sud, apres")
    plan(None, edits, 13, 23, 64, 88, (191, 192, 193, 194))
