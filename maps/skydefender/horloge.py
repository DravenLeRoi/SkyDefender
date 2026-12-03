"""
Tour d'horloge (facon Big Ben) pour une des iles autour du chateau : schematic de 12 x 12 x 45.

    python horloge.py          -> sortie/horloge/tour_horloge.schem + apercus

y=0 est le niveau du sol (le dallage remplace l'herbe). L'origine de la schematic est le coin
nord-ouest au niveau du sol : `//paste -a` pour ne pas effacer le terrain autour.
De bas en haut : socle 12x12 (y0-2), fut 10x10 (y1-23, trois etages relies par une echelle),
corniche (y24), etage des cadrans 12x12 (y25-32), toit d'ardoise (y33-34), beffroi ouvert (y35-37)
et fleche (y38-44).
Porte double au sud.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from schemlib import Schematic  # noqa: E402
from shapes import mix  # noqa: E402
from serre import connect  # noqa: E402

W, L, H = 12, 12, 45
OUT = os.path.join(HERE, "sortie", "horloge")

BODY = mix([("smooth_sandstone", 4), ("sandstone", 2), ("cut_sandstone", 1)], seed=12)
TUFF = "tuff_bricks"
ROOF = "deepslate_tile"
FLOORS = (9, 16, 24)
LADDER = (3, 2)           # colonne de l'echelle (contre le mur nord du fut)
DIAL = ("GQBQQG",         # y31
        "QQBQQQ",
        "QQBQQQ",
        "QQBBBQ",
        "QQQQQQ",
        "GQQQQG")         # y26
DIAL_BLOCKS = {"G": "gold_block", "Q": "smooth_quartz", "B": "polished_blackstone"}


def ring(o):
    """Cellules du contour du carre [o, 11-o] : (x, z, i, coin) ; i = rang le long de la face."""
    lo, hi = o, 11 - o
    out = []
    for x in range(lo, hi + 1):
        for z in range(lo, hi + 1):
            ex, ez = x in (lo, hi), z in (lo, hi)
            if ex or ez:
                out.append((x, z, (z - lo) if ex else (x - lo), ex and ez))
    return out


def stair_ring(s, y, o, mat, half="bottom", skip_corners=False):
    """Anneau d'escaliers dont le cote haut regarde la tour, coins exterieurs raccordes."""
    lo, hi = o, 11 - o
    for x, z, _, corner in ring(o):
        shape = "straight"
        if corner:
            if skip_corners:
                continue
            shape = "outer_left"
            f = {(lo, lo): "south", (hi, lo): "west", (hi, hi): "north", (lo, hi): "east"}[(x, z)]
        else:
            f = "south" if z == lo else "north" if z == hi else "east" if x == lo else "west"
        s.set(x, y, z, f"{mat}_stairs[facing={f},half={half},shape={shape},waterlogged=false]")


def fill(s, o, y, block):
    for x in range(o, 12 - o):
        for z in range(o, 12 - o):
            s.set(x, y, z, block)


def build():
    s = Schematic((0, 0, 0), (W, H, L), (0, 0, 0))
    put = s.set
    stair = "{}_stairs[facing={},half={},shape=straight,waterlogged=false]".format

    # ------------------------------------------------------------------ socle
    fill(s, 0, 0, TUFF)
    fill(s, 2, 0, "polished_tuff")
    for x, z, _, corner in ring(0):
        put(x, 1, z, "chiseled_tuff_bricks" if corner else TUFF)
    stair_ring(s, 2, 0, "tuff_brick")

    # ------------------------------------------------------------------ fut 10x10 : nervures et fenetres hautes
    for x, z, i, corner in ring(1):
        for y in range(1, 25):
            if y in (9, 16):
                b = "chiseled_tuff_bricks" if corner else "cut_sandstone"
            elif y >= 23:
                b = TUFF if corner else "chiseled_sandstone"
            elif corner:
                b = TUFF
            elif i in (2, 4, 5, 7):
                b = "cut_sandstone"
            elif y in (4, 5, 6, 7, 11, 12, 13, 14, 18, 19, 20, 21):
                b = "glass_pane"
            else:
                b = BODY(x, y, z)
            put(x, y, z, b)
    for y in FLOORS:
        fill(s, 2, y, "spruce_planks")
    for y in range(1, 25):
        put(LADDER[0], y, LADDER[1], "ladder[facing=south,waterlogged=false]")
    for y in (8, 15, 23):
        put(6, y, 6, "lantern[hanging=true,waterlogged=false]")
    # porte double au sud
    for x, hinge in ((5, "left"), (6, "right")):
        for y in (1, 2):
            put(x, y, 11, "air")
        put(x, 1, 10, f"spruce_door[facing=north,half=lower,hinge={hinge},open=false,powered=false]")
        put(x, 2, 10, f"spruce_door[facing=north,half=upper,hinge={hinge},open=false,powered=false]")
        put(x, 3, 10, "chiseled_sandstone")
    put(4, 2, 11, stair("tuff_brick", "east", "bottom"))
    put(7, 2, 11, stair("tuff_brick", "west", "bottom"))
    put(4, 3, 11, "lantern[hanging=false,waterlogged=false]")
    put(7, 3, 11, "lantern[hanging=false,waterlogged=false]")

    # ------------------------------------------------------------------ corniche et etage des cadrans (y25-32)
    stair_ring(s, 24, 0, "tuff_brick", half="top")
    for x, z, i, corner in ring(0):
        for y in range(25, 33):
            if corner:
                b = "chiseled_tuff_bricks" if y in (25, 32) else TUFF
            elif y in (25, 32):
                b = "chiseled_sandstone"
            elif 3 <= i <= 8:
                b = DIAL_BLOCKS[DIAL[31 - y][i - 3]]
            else:
                b = "cut_sandstone"
            put(x, y, z, b)
    for x, z in ((5, 5), (6, 6)):
        put(x, 32, z, "lantern[hanging=true,waterlogged=false]")

    # ------------------------------------------------------------------ toit et pinacles
    fill(s, 1, 33, f"{ROOF}s")
    stair_ring(s, 33, 0, ROOF, skip_corners=True)
    fill(s, 2, 34, f"{ROOF}s")
    stair_ring(s, 34, 1, ROOF)
    for x in (0, 11):
        for z in (0, 11):
            put(x, 33, z, "chiseled_tuff_bricks")
            put(x, 34, z, "tuff_brick_wall")
            put(x, 35, z, "tuff_brick_wall")
            put(x, 36, z, "lightning_rod[facing=up,powered=false,waterlogged=false]")

    # ------------------------------------------------------------------ beffroi ouvert 8x8 (y35-37)
    for x, z, i, corner in ring(2):
        if corner or i in (3, 4):
            put(x, 35, z, "cut_sandstone")
            put(x, 36, z, "cut_sandstone")
            put(x, 37, z, "chiseled_sandstone" if corner else "gold_block")
        else:
            low = i in (1, 5)                           # partie pleine vers le poteau voisin
            if z in (2, 9):
                f = "west" if low else "east"
            else:
                f = "north" if low else "south"
            put(x, 37, z, stair("sandstone", f, "top"))
    for x in (5, 6):
        for z in (5, 6):
            put(x, 37, z, "bell[attachment=ceiling,facing=north,powered=false]")
            s.block_entities[(x, 37, z)] = ("minecraft:bell", {})

    # ------------------------------------------------------------------ fleche
    fill(s, 3, 38, f"{ROOF}s")
    stair_ring(s, 38, 2, ROOF)
    fill(s, 3, 39, f"{ROOF}s")
    fill(s, 4, 40, f"{ROOF}s")
    stair_ring(s, 40, 3, ROOF)
    fill(s, 4, 41, f"{ROOF}s")
    fill(s, 5, 42, f"{ROOF}s")
    stair_ring(s, 42, 4, ROOF)
    fill(s, 5, 43, f"{ROOF}s")
    stair_ring(s, 44, 5, ROOF)
    return s


if __name__ == "__main__":
    from render import render_iso, render_top
    os.makedirs(OUT, exist_ok=True)
    sch = build()
    connect(sch)
    sch.save(os.path.join(OUT, "tour_horloge_45.schem"), name="tour_horloge_45")
    for a in range(4):
        render_iso(sch, os.path.join(OUT, f"horloge_iso_{a}.png"), angle=a, tile=22)
    render_iso(sch, os.path.join(OUT, "horloge_coupe.png"), angle=0, tile=22, keep=lambda x, y, z: z <= 5)
    render_top(sch, os.path.join(OUT, "horloge_dessus.png"), max_size=600)
    (x0, y0, z0), (x1, y1, z1) = sch.bounds()
    used = [sch.top_y(x, z) for x in sch.xs() for z in sch.zs()]
    print("OK ->", OUT, f"{sch.W}x{sch.L}x{sch.H}", "hauteur occupee", max(u for u in used if u is not None) + 1,
          len(sch.names), "etats")
