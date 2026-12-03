"""
Serre de botanique (Poudlard) : schematic autonome de 35 x 20 blocs au sol.

    python serre.py            -> sortie/serre/serre.schem + apercus

Plan : une nef de 35 x 11 (z 4..14), un transept de 11 x 20 (x 12..22) et une coupole octogonale
a la croisee. y=0 est le niveau du sol (le dallage remplace l'herbe). L'origine de la schematic
est le coin nord-ouest au niveau du sol : `//paste -a` pour ne pas effacer le terrain autour.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import shapes  # noqa: E402
from schemlib import Schematic  # noqa: E402
from shapes import Noise, mix  # noqa: E402

W, L, H = 35, 20, 25
NZ0, NZ1 = 4, 14          # nef
TX0, TX1 = 12, 22         # transept
CX, CZ = 17, 9            # croisee
OUT = os.path.join(HERE, "sortie", "serre")

POST = "stripped_pale_oak_wood[axis=y]"
PLK = "pale_oak_planks"
PANE = "glass_pane"
GLASS = "glass"
RIBS = (4, 8, 12, 22, 26, 30)
SOIL = mix([("podzol", 3), ("rooted_dirt", 3), ("coarse_dirt", 3), ("moss_block", 4)], seed=3)
PAVE = mix([("mud_bricks", 7), ("packed_mud", 2), ("polished_andesite", 1)], seed=5)
N = Noise(11)


def beam(axis):
    return f"stripped_pale_oak_wood[axis={axis}]"


def st(facing, half="bottom", mat="pale_oak"):
    return f"{mat}_stairs[facing={facing},half={half}]"


def nav_h(z):
    return 9 + min(z - NZ0, NZ1 - z) if NZ0 <= z <= NZ1 else None


def tra_h(x):
    return 9 + min(x - TX0, TX1 - x) if TX0 <= x <= TX1 else None


def inside(x, z):
    return 0 <= x < W and 0 <= z < L and (NZ0 <= z <= NZ1 or TX0 <= x <= TX1)


def roof_h(x, z):
    a = nav_h(z) if 0 <= x < W else None
    b = tra_h(x) if 0 <= z < L else None
    return max(v for v in (a, b) if v is not None)


def perimeter(x, z):
    return inside(x, z) and not all(inside(x + dx, z + dz) for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def build():
    s = Schematic((0, 0, 0), (W, H, L), (0, 0, 0))
    put = s.set

    # ------------------------------------------------------------------ toit vitre
    for x in range(W):
        for z in range(L):
            if not inside(x, z):
                continue
            h = roof_h(x, z)
            a, b = nav_h(z), tra_h(x)
            nave = a is not None and (b is None or a >= b)
            blk = GLASS
            if nave and x in RIBS and z != CZ:
                blk = st("south" if z < CZ else "north")
            elif not nave and x == CX:
                blk = beam("z")
            put(x, h, z, blk)
    # debord du toit de la nef
    for x in list(range(0, TX0)) + list(range(TX1 + 1, W)):
        put(x, 8, NZ0 - 1, st("south", "top"))
        put(x, 8, NZ1 + 1, st("north", "top"))
    # lanterneau de faitage sur les deux ailes de la nef
    for x in list(range(0, TX0)) + list(range(TX1 + 1, W)):
        end = x in (0, TX0 - 1, TX1 + 1, W - 1)
        frame = end or x in RIBS
        put(x, 14, CZ, PANE if end else "air")
        for z, f in ((CZ - 1, "south"), (CZ + 1, "north")):
            put(x, 14, z, PLK if frame else PANE)
            put(x, 15, z, st(f))
        put(x, 15, CZ, PLK)

    # ------------------------------------------------------------------ murs
    def wall(cells, posts, axis, gable=False, opening=()):
        lo, hi = ("west", "east") if axis == "x" else ("north", "south")
        for i, (x, z) in enumerate(cells):
            h = roof_h(x, z)
            put(x, 0, z, "tuff_bricks")
            if (x, z) in opening:
                put(x, 0, z, PAVE(x, 0, z))
                continue
            if (x, z) in posts:
                put(x, 1, z, "chiseled_tuff_bricks")
                for y in range(2, 8):
                    put(x, y, z, POST)
                if gable:
                    for y in range(8, h):
                        put(x, y, z, POST)
                    put(x, h, z, PLK)
                else:
                    put(x, 8, z, PLK)
                continue
            put(x, 1, z, "tuff_bricks")
            put(x, 2, z, "cut_sandstone")
            for y in range(3, 7):
                put(x, y, z, PANE)
            before = i > 0 and cells[i - 1] in posts
            after = i + 1 < len(cells) and cells[i + 1] in posts
            put(x, 7, z, st(lo, "top") if before else st(hi, "top") if after else PANE)
            put(x, 8, z, beam(axis))
            if gable:
                for y in range(9, h):
                    put(x, y, z, PANE)
                put(x, h, z, PLK)

    xs_w, xs_e = range(0, TX0 + 1), range(TX1, W)
    for z in (NZ0, NZ1):
        wall([(x, z) for x in xs_w], {(x, z) for x in (0, 4, 8, 12)}, "x")
        wall([(x, z) for x in xs_e], {(x, z) for x in (22, 26, 30, 34)}, "x")
    for x in (TX0, TX1):
        wall([(x, z) for z in range(0, NZ0 + 1)], {(x, 0), (x, NZ0)}, "z")
        wall([(x, z) for z in range(NZ1, L)], {(x, NZ1), (x, L - 1)}, "z")
    for x in (0, W - 1):
        wall([(x, z) for z in range(NZ0, NZ1 + 1)], {(x, z) for z in (4, 7, 11, 14)}, "z", gable=True)
    # pignon nord : petite porte
    wall([(x, 0) for x in range(TX0, TX1 + 1)], {(x, 0) for x in (12, 16, 18, 22)}, "x", gable=True,
         opening={(CX, 0)})
    put(CX, 1, 0, "pale_oak_door[facing=south,half=lower,hinge=left,open=false]")
    put(CX, 2, 0, "pale_oak_door[facing=south,half=upper,hinge=left,open=false]")
    put(CX, 3, 0, PLK)
    for y in range(4, 8):
        put(CX, y, 0, PANE)
    put(CX, 8, 0, beam("x"))
    for y in range(9, 14):
        put(CX, y, 0, PANE)
    # pignon sud : grande arche d'entree
    front = {(x, L - 1) for x in (16, 17, 18)}
    wall([(x, L - 1) for x in range(TX0, TX1 + 1)], {(x, L - 1) for x in (12, 15, 19, 22)}, "x", gable=True,
         opening=front)
    put(16, 5, L - 1, st("west", "top"))
    put(18, 5, L - 1, st("east", "top"))
    for x in (16, 17, 18):
        put(x, 6, L - 1, beam("x"))
        put(x, 7, L - 1, PANE)
        put(x, 8, L - 1, beam("x"))
        for y in range(9, roof_h(x, L - 1)):
            put(x, y, L - 1, PANE)
    put(CX, 5, L - 1, "lantern[hanging=true]")
    for z in (0, L - 1):
        put(CX, 15, z, "pale_oak_fence")
        put(CX, 16, z, "lightning_rod[facing=up]")

    # ------------------------------------------------------------------ coupole octogonale
    def ring(r):
        """Cellules du contour d'un octogone de rayon r (r=3 : 7x7, r=2 : 5x5)."""
        out = []
        for dx in range(-r, r + 1):
            for dz in range(-r, r + 1):
                ax, az = abs(dx), abs(dz)
                side = (ax == r and az <= r - 2) or (az == r and ax <= r - 2)
                diag = ax == r - 1 and az == r - 1
                if side or diag:
                    out.append((dx, dz, diag))
        return out

    for dx in range(-2, 3):
        for dz in range(-2, 3):
            if abs(dx) == 2 and abs(dz) == 2:
                continue
            for y in range(10, 20):
                put(CX + dx, y, CZ + dz, "air")
    for dx, dz, diag in ring(3):
        x, z = CX + dx, CZ + dz
        for y in range(roof_h(x, z) + 1, 16):
            put(x, y, z, PLK)
        for y in (16, 17, 18):
            put(x, y, z, POST if diag else PANE)
        put(x, 19, z, PLK)
    for dx, dz, _ in ring(2):
        put(CX + dx, 20, CZ + dz, GLASS)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            put(CX + dx, 21, CZ + dz, GLASS)
    put(CX, 22, CZ, PLK)
    put(CX, 23, CZ, "pale_oak_fence")
    put(CX, 24, CZ, "lightning_rod[facing=up]")

    # ------------------------------------------------------------------ sol
    def aisle(x, z):
        if NZ0 < z < NZ1 and abs(z - CZ) <= 1:
            return True
        if abs(x - CX) <= 1:
            return True
        if max(abs(x - CX), abs(z - CZ)) <= 3:
            return True
        return TX0 < x < TX1 and (z < NZ0 or z > NZ1)

    beds = []
    for x in range(W):
        for z in range(L):
            if not inside(x, z) or perimeter(x, z):
                continue
            if aisle(x, z):
                put(x, 0, z, PAVE(x, 0, z))
            else:
                put(x, 0, z, SOIL(x, 0, z))
                top = 0
                if z in (5, 6, 12, 13) and not TX0 <= x <= TX1:
                    put(x, 1, z, SOIL(x, 1, z))
                    top = 1
                beds.append((x, top, z))

    # ------------------------------------------------------------------ plantes
    low = [("fern", 5), ("large_fern", 3), ("azalea", 2), ("flowering_azalea", 2), ("blue_orchid", 2),
           ("allium", 1), ("pink_tulip", 1), ("white_tulip", 1), ("lily_of_the_valley", 1),
           ("sweet_berry_bush[age=3]", 1), ("torchflower", 1), ("pitcher_plant", 2), ("dripleaf", 2),
           ("firefly_bush", 1), ("bush", 2), ("shrub", 2), (None, 2)]
    tot = sum(w for _, w in low)

    def plant(x, y, z, k=0):
        v = N.rnd(x, y, z, 21 + k) * tot
        for name, w in low:
            v -= w
            if v < 0:
                break
        if name is None or not s.is_air(x, y, z):
            return
        if name in ("large_fern", "pitcher_plant"):
            put(x, y, z, f"{name}[half=lower]")
            put(x, y + 1, z, f"{name}[half=upper]")
        elif name == "dripleaf":
            f = ("north", "east", "south", "west")[int(N.rnd(x, y, z, 4) * 4)]
            hh = 1 + int(N.rnd(x, y, z, 5) * 2)
            for i in range(hh):
                put(x, y + i, z, f"big_dripleaf_stem[facing={f}]")
            put(x, y + hh, z, f"big_dripleaf[facing={f},tilt=none]")
        elif name == "shrub":
            leaf = "flowering_azalea_leaves" if N.rnd(x, y, z, 6) < 0.4 else "azalea_leaves"
            for i in range(1 + int(N.rnd(x, y, z, 7) * 2)):
                put(x, y + i, z, leaf + "[persistent=true]")
        else:
            put(x, y, z, name)

    for x, top, z in beds:
        plant(x, top + 1, z)

    # arbre de la croisee, qui monte dans la coupole
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            x, z = CX + dx, CZ + dz
            put(x, 0, z, "tuff_bricks")
            if dx and dz:
                put(x, 1, z, "tuff_brick_slab[type=bottom]")
            elif dx or dz:
                f = "east" if dx < 0 else "west" if dx > 0 else "south" if dz < 0 else "north"
                put(x, 1, z, st(f, mat="tuff_brick"))
    for y in range(1, 14):
        put(CX, y, CZ, "oak_log[axis=y]")
    leaves = mix([("azalea_leaves[persistent=true]", 3), ("flowering_azalea_leaves[persistent=true]", 2)], seed=8)
    shapes.ellipsoid(s, CX, 8.6, CZ, 3.3, 1.7, 3.3, shapes.only_air(s, leaves))
    shapes.ellipsoid(s, CX, 14.2, CZ, 2.6, 3.8, 2.6, shapes.only_air(s, leaves))
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        put(CX + dx * 2, 6, CZ + dz * 2, "lantern[hanging=true]")

    # ------------------------------------------------------------------ atelier de rempotage (bras nord)
    put(13, 1, 1, "barrel[facing=up]")
    put(14, 1, 1, "composter[level=5]")
    put(15, 1, 1, "spruce_slab[type=top]")
    put(15, 2, 1, "potted_fern")
    put(19, 1, 1, "spruce_slab[type=top]")
    put(19, 2, 1, "potted_dead_bush")
    put(20, 1, 1, "water_cauldron[level=3]")
    put(21, 1, 1, "bookshelf")
    put(21, 2, 1, "bookshelf")
    for z, pot in ((2, "potted_azalea_bush"), (3, "potted_torchflower")):
        put(13, 1, z, "spruce_trapdoor[facing=east,half=top,open=false]")
        put(13, 2, z, pot)
    put(21, 1, 2, "spruce_trapdoor[facing=west,half=top,open=false]")
    put(21, 2, 2, "potted_flowering_azalea_bush")
    put(21, 1, 3, "decorated_pot[facing=west]")
    put(CX, 6, 2, "lantern[hanging=true]")
    put(CX, 7, 2, "iron_chain[axis=y]")
    # hall d'entree (bras sud) : massifs dans les angles
    for x in (13, 21):
        for z in (15, 16, 17, 18):
            put(x, 0, z, "moss_block")
            if z in (15, 18):
                put(x, 1, z, "flowering_azalea")
            else:
                put(x, 1, z, "large_fern[half=lower]")
                put(x, 2, z, "large_fern[half=upper]")

    # ------------------------------------------------------------------ suspensions
    for x in (4, 8, 26, 30):
        put(x, 14, CZ, "iron_chain[axis=y]")
        put(x, 13, CZ, "iron_chain[axis=y]")
        put(x, 12, CZ, "lantern[hanging=true]")
    for x in range(1, W - 1):
        for z in range(NZ0 + 1, NZ1):
            if TX0 <= x <= TX1 or abs(z - CZ) <= 1 or x in RIBS:
                continue
            y = nav_h(z) - 1
            r = N.rnd(x, 0, z, 33)
            if r < 0.10:
                put(x, y, z, "spore_blossom")
            elif r < 0.30:
                n = 1 + int(N.rnd(x, 0, z, 34) * 3)
                for i in range(n):
                    tip = i == n - 1
                    berries = "true" if N.rnd(x, i, z, 35) < 0.5 else "false"
                    if s.is_air(x, y - i, z):
                        put(x, y - i, z, f"cave_vines[berries={berries}]" if tip else f"cave_vines_plant[berries={berries}]")
            elif r < 0.36:
                put(x, y, z, "hanging_roots")

    # ------------------------------------------------------------------ dragons et lianes (facade sud)
    for x in (4, 8, 26, 30):
        put(x, 9, NZ1 + 1, "dragon_head[rotation=8]")
        for y in range(7, 7 - (2 + int(N.rnd(x, 0, 0, 40) * 3)), -1):
            put(x, y, NZ1 + 1, "vine[north=true]")
        for y in range(7, 7 - (1 + int(N.rnd(x, 0, 0, 41) * 3)), -1):
            put(x, y, NZ0 - 1, "vine[south=true]")
    for x in (1, 2, 11, 23, 32, 33):
        for y in range(7, 7 - (1 + int(N.rnd(x, 0, 0, 42) * 4)), -1):
            put(x, y, NZ1 + 1, "vine[north=true]")

    # ------------------------------------------------------------------ plates-bandes exterieures
    tulips = mix([("pink_tulip", 2), ("white_tulip", 2), ("orange_tulip", 1), ("fern", 2), ("allium", 1),
                  ("blue_orchid", 1), ("short_grass", 2)], seed=9)
    for x in list(range(1, TX0 - 1)) + list(range(TX1 + 2, W - 1)):
        for z in (NZ1 + 1, NZ1 + 2):
            put(x, 0, z, SOIL(x, 0, z))
            if x not in (4, 8, 26, 30) or z != NZ1 + 1:
                put(x, 1, z, tulips(x, 1, z))
        put(x, 0, NZ0 - 1, SOIL(x, 0, NZ0 - 1))
        if N.rnd(x, 0, 3, 50) < 0.7:
            plant(x, 1, NZ0 - 1, k=9)
    return s


def connect(s):
    """Raccorde vitres et barrieres a leurs voisins (WorldEdit ne le fait pas au collage)."""
    passthrough = ("pane", "fence", "stairs", "slab", "trapdoor", "door", "lantern", "chain", "vine", "leaves",
                   "pot", "head", "rod", "cauldron", "composter", "blossom", "roots")
    plants = {"fern", "large_fern", "azalea", "flowering_azalea", "blue_orchid", "allium", "pink_tulip",
              "white_tulip", "orange_tulip", "lily_of_the_valley", "sweet_berry_bush", "torchflower",
              "pitcher_plant", "big_dripleaf", "big_dripleaf_stem", "firefly_bush", "bush", "short_grass",
              "cave_vines", "cave_vines_plant", "air"}

    def base(n):
        return n.split(":", 1)[-1].split("[", 1)[0]

    def solid(n):
        b = base(n)
        return b not in plants and not any(k in b for k in passthrough)

    todo = []
    for x in s.xs():
        for y in s.ys():
            for z in s.zs():
                b = base(s.get(x, y, z))
                if b in ("glass_pane", "pale_oak_fence"):
                    todo.append((x, y, z, b))
    for x, y, z, b in todo:
        con = {}
        for d, (dx, dz) in {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}.items():
            nb = s.get(x + dx, y, z + dz)
            same = base(nb) == b
            con[d] = "true" if s.inside(x + dx, y, z + dz) and (same or solid(nb)) else "false"
        s.set(x, y, z, f"{b}[east={con['east']},north={con['north']},south={con['south']},"
                       f"waterlogged=false,west={con['west']}]")


if __name__ == "__main__":
    from render import render_iso, render_top
    os.makedirs(OUT, exist_ok=True)
    sch = build()
    connect(sch)
    sch.save(os.path.join(OUT, "serre.schem"), name="serre")
    for a in range(4):
        render_iso(sch, os.path.join(OUT, f"serre_iso_{a}.png"), angle=a, tile=18)
    render_iso(sch, os.path.join(OUT, "serre_coupe.png"), angle=0, tile=18, keep=lambda x, y, z: z <= CZ)
    render_top(sch, os.path.join(OUT, "serre_dessus.png"), max_size=1200)
    print("OK ->", OUT, len(sch.names), "etats")
