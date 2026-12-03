"""
Propositions de motifs de murailles assortis au chateau (gres, briques d'ardoise, briques de tuf).

    python murailles.py   -> sortie/murailles/muraille_<lettre>.schem + planches PNG

Chaque motif fait 6 blocs de haut et se repete tous les 6 blocs (troncon de 19 = 3 modules + pilier
de fin), vu depuis le sud : z=2 = relief, z=1 = parement, z=0 = mur existant.
L'elevation est dessinee avec les vraies textures du jeu (jar client 26.1.2).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from schemlib import Schematic  # noqa: E402
from shapes import Noise  # noqa: E402

OUT = os.path.join(HERE, "sortie", "murailles")
MOD = 6
LEN, DEPTH, HEIGHT = 3 * MOD + 1, 3, 7
N = Noise(4)


def pick(x, y, choices, s=0):
    tot = sum(w for _, w in choices)
    v = N.rnd(x, y, 0, s) * tot
    for b, w in choices:
        v -= w
        if v < 0:
            return b
    return choices[-1][0]


def st(mat, facing, half="bottom"):
    return f"{mat}_stairs[facing={facing},half={half}]"


def new():
    return Schematic((0, 0, 0), (LEN, HEIGHT, DEPTH), (0, 0, 0))


def base(core):
    s = new()
    for x in range(LEN):
        for y in range(0, 5):
            s.set(x, y, 0, core)
    return s


# ------------------------------------------------------------------------------------- A
def gres():
    """A - Piliers de tuf : reprend les piliers et arcs deja poses contre le chateau."""
    s = base("sandstone")
    for x in range(LEN):
        m = x % MOD
        for y in range(0, 5):
            if y == 0:
                b = "tuff_bricks"
            elif y == 3:
                b = "chiseled_sandstone" if m == 3 else "cut_sandstone"
            else:
                b = pick(x, y, [("smooth_sandstone", 4), ("sandstone", 2), ("cut_sandstone", 1)])
            s.set(x, y, 1, b)
        if m == 0:                                   # pilier
            s.set(x, 0, 2, "chiseled_tuff_bricks")
            for y in (1, 2, 3):
                s.set(x, y, 2, "tuff_bricks")
            s.set(x, 4, 2, "chiseled_tuff_bricks")
        else:
            if m in (1, MOD - 1):
                s.set(x, 0, 2, st("tuff_brick", "east" if m == MOD - 1 else "west"))
                s.set(x, 4, 2, st("tuff_brick", "west" if m == 1 else "east", "top"))
            else:
                s.set(x, 4, 2, "tuff_brick_slab[type=top]")
        s.set(x, 5, 1, "deepslate_bricks" if x % 2 == 0 else "deepslate_brick_slab[type=bottom]")
        s.set(x, 5, 2, "deepslate_brick_slab[type=bottom]" if m == 0 else "air")
    return s


# ------------------------------------------------------------------------------------- B
def ardoise():
    """B - Rempart d'ardoise : sombre comme les toits, avec un lisere de gres."""
    s = base("deepslate_bricks")
    for x in range(LEN):
        m = x % MOD
        for y in range(0, 5):
            if y == 0:
                b = pick(x, y, [("cobbled_deepslate", 3), ("polished_deepslate", 2)])
            elif y == 3:
                b = "smooth_sandstone"
            elif y < 3:
                b = pick(x, y, [("deepslate_bricks", 5), ("cracked_deepslate_bricks", 2), ("cobbled_deepslate", 1)])
            else:
                b = pick(x, y, [("deepslate_tiles", 3), ("deepslate_bricks", 2)])
            s.set(x, y, 1, b)
        if m == 0:
            for y in range(0, 5):
                s.set(x, y, 2, "polished_deepslate")
            s.set(x, 3, 2, "chiseled_sandstone")
            s.set(x, 5, 2, "deepslate_brick_wall")
        elif m == 3:
            s.set(x, 4, 2, "lantern[hanging=true]")
            s.set(x, 5, 2, "deepslate_tile_slab[type=bottom]")
        if m in (1, MOD - 1):
            s.set(x, 0, 2, st("cobbled_deepslate", "north"))
        s.set(x, 5, 1, "cut_sandstone" if m not in (2, 4) else "smooth_sandstone_slab[type=bottom]")
    return s


# ------------------------------------------------------------------------------------- C
def vieille_pierre():
    """C - Vieille pierre moussue : garde la pierre actuelle, vieillie, avec un chaperon d'ardoise."""
    s = base("stone")
    for x in range(LEN):
        m = x % MOD
        for y in range(0, 5):
            if y == 0:
                b = pick(x, y, [("cobblestone", 3), ("mossy_cobblestone", 3), ("andesite", 1)])
            elif y < 3:
                b = pick(x, y, [("stone_bricks", 3), ("mossy_stone_bricks", 2), ("cracked_stone_bricks", 2),
                                ("andesite", 2), ("cobblestone", 1)])
            else:
                b = pick(x, y, [("stone_bricks", 5), ("cracked_stone_bricks", 1), ("polished_andesite", 2)])
            s.set(x, y, 1, b)
        if N.rnd(x, 0, 0, 3) < 0.5:
            s.set(x, 0, 2, st("mossy_cobblestone" if N.rnd(x, 1, 0, 3) < 0.5 else "cobblestone", "north"))
        if m == 0:                                   # contrefort bas
            s.set(x, 0, 2, "stone_bricks")
            s.set(x, 1, 2, "stone_bricks")
            s.set(x, 2, 2, st("stone_brick", "north"))
        elif N.rnd(x, 0, 0, 9) < 0.45:
            for y in range(4, 4 - (1 + int(N.rnd(x, 2, 0, 9) * 3)), -1):
                s.set(x, y, 2, "vine[north=true]")
        s.set(x, 5, 1, "deepslate_bricks")
        s.set(x, 5, 2, "deepslate_brick_slab[type=bottom]" if m else "deepslate_brick_wall")
        s.set(x, 5, 0, "deepslate_brick_slab[type=bottom]")
    return s


# ------------------------------------------------------------------------------------- D
def tuf():
    """D - Arcades de tuf : niches a fond de gres entre des piliers, creneaux d'ardoise."""
    s = base("smooth_sandstone")
    for x in range(LEN):
        m = x % MOD
        for y in range(0, 5):
            s.set(x, y, 1, "polished_tuff" if y == 0 else "tuff_bricks")
        s.set(x, 4, 1, "chiseled_tuff_bricks")
        if m not in (0, 1, MOD - 1) or MOD - 1 > m > 0 and m in (1, MOD - 1):
            pass
        if 1 <= m <= MOD - 1:                        # niche de 5 de large, 3 de haut
            for y in (1, 2, 3):
                s.set(x, y, 1, "air")
            if m == 1:
                s.set(x, 3, 1, st("tuff_brick", "west", "top"))
            if m == MOD - 1:
                s.set(x, 3, 1, st("tuff_brick", "east", "top"))
            if m == 3:
                s.set(x, 3, 1, "lantern[hanging=true]")
                s.set(x, 2, 0, "chiseled_sandstone")
            else:
                s.set(x, 2, 0, "cut_sandstone")
        else:
            s.set(x, 0, 2, "chiseled_tuff_bricks")
            for y in (1, 2, 3):
                s.set(x, y, 2, "polished_tuff")
            s.set(x, 4, 2, "chiseled_tuff_bricks")
        s.set(x, 5, 1, "deepslate_bricks" if m in (0, 2, 4) else "deepslate_brick_slab[type=bottom]")
    return s


PATTERNS = [
    ("a", "A - Piliers de tuf sur grès", gres,
     "grès lisse / taillé · piliers en briques de tuf, chapiteaux sculptés · créneaux en ardoise"),
    ("b", "B - Rempart d'ardoise", ardoise,
     "briques et tuiles d'ardoise · lisière et créneaux en grès"),
    ("c", "C - Vieille pierre moussue", vieille_pierre,
     "pierre taillée moussue / craquelée · andésite · lianes · chaperon en ardoise"),
    ("d", "D - Arcades de tuf", tuf,
     "briques de tuf · tuf poli et sculpté · niches à fond de grès · créneaux en ardoise"),
]

# ------------------------------------------------------------------------------------- elevation texturee
TEX = {"smooth_sandstone": "sandstone_top", "stripped_spruce_log": "stripped_spruce_log", "spruce": "spruce_planks",
       "spruce_fence": "spruce_planks"}
PX = 32


def texture(assets, base, cache={}):
    if base in cache:
        return cache[base]
    mat = base
    for suf in ("_stairs", "_slab", "_wall"):
        if mat.endswith(suf):
            mat = mat[:-len(suf)]
    cands = [TEX.get(base), TEX.get(mat), mat, mat + "s", mat + "_planks", mat + "_side"]
    im = None
    for c in cands:
        if c:
            im = assets.texture_image("block/" + c)
            if im is not None:
                break
    cache[base] = im
    return im


def elevation(s, assets):
    from PIL import Image, ImageEnhance
    img = Image.new("RGBA", (s.W * PX, s.H * PX), (0, 0, 0, 0))
    for z in range(s.L):
        shade = 1.0 - 0.14 * (s.L - 1 - z)
        for x in range(s.W):
            for y in range(s.H):
                n = s.get(x, y, z).split(":", 1)[-1]
                base, _, props = n.partition("[")
                if base == "air":
                    continue
                p = dict(kv.split("=") for kv in props.rstrip("]").split(",")) if props else {}
                t = texture(assets, base)
                if t is None:
                    continue
                t = t.copy()
                box = [(0, 0, 16, 16, 1.0)]
                if base.endswith("_slab"):
                    box = [(0, 8, 16, 16, 1.0)] if p.get("type") == "bottom" else [(0, 0, 16, 8, 1.0)]
                elif base.endswith("_stairs"):
                    top = p.get("half") == "top"
                    full, other = ((0, 0, 16, 8), (0, 8, 16, 16)) if top else ((0, 8, 16, 16), (0, 0, 16, 8))
                    f = p.get("facing")
                    box = [full + (1.0,)]
                    if f == "east":
                        box.append((8, other[1], 16, other[3], 1.0))
                    elif f == "west":
                        box.append((0, other[1], 8, other[3], 1.0))
                    elif f == "south":
                        box.append(other + (1.0,))
                    else:
                        box.append(other + (0.72,))
                elif base.endswith("_wall"):
                    box = [(4, 0, 12, 16, 1.0)]
                elif base.endswith("_fence"):
                    box = [(6, 0, 10, 16, 1.0), (0, 2, 16, 5, 0.9), (0, 9, 16, 12, 0.9)]
                elif base == "lantern":
                    t = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
                    t.paste((60, 62, 70, 255), (5, 2, 11, 12))
                    t.paste((255, 196, 84, 255), (6, 5, 10, 11))
                    t.paste((60, 62, 70, 255), (7, 0, 9, 2))
                elif base == "vine":
                    r, g, b, a = t.split()
                    t = Image.merge("RGBA", (r.point(lambda v: v * 0.42), g.point(lambda v: v * 0.66),
                                             b.point(lambda v: v * 0.22), a))
                for x0, y0, x1, y1, k in box:
                    part = t.crop((x0, y0, x1, y1))
                    rgb = ImageEnhance.Brightness(part.convert("RGB")).enhance(shade * k)
                    part = Image.merge("RGBA", (*rgb.split(), part.getchannel("A")))
                    part = part.resize(((x1 - x0) * PX // 16, (y1 - y0) * PX // 16), Image.NEAREST)
                    img.alpha_composite(part, (x * PX + x0 * PX // 16, (s.H - 1 - y) * PX + y0 * PX // 16))
    return img


def sheet(title, legend, s, assets, path):
    from PIL import Image, ImageDraw, ImageFont
    from render import render_iso
    el = elevation(s, assets)
    iso = render_iso(s, None, angle=0, tile=20, bg="sky")
    try:
        f1, f2 = ImageFont.truetype("arialbd.ttf", 34), ImageFont.truetype("arial.ttf", 20)
    except Exception:
        f1 = f2 = None
    w = el.width + iso.width + 60
    h = max(el.height, iso.height) + 110
    out = Image.new("RGB", (w, h), (26, 27, 34))
    d = ImageDraw.Draw(out)
    d.text((20, 12), title, fill=(244, 236, 214), font=f1)
    d.text((20, 58), legend, fill=(170, 172, 184), font=f2)
    sky = Image.new("RGBA", el.size, (150, 190, 232, 255))
    sky.alpha_composite(el)
    out.paste(sky.convert("RGB"), (20, 96))
    out.paste(iso, (el.width + 40, 96 + (max(el.height, iso.height) - iso.height) // 2))
    out.save(path)
    return out


if __name__ == "__main__":
    import viewer3d
    from PIL import Image
    os.makedirs(OUT, exist_ok=True)
    assets = viewer3d.Assets()
    sheets = []
    for key, title, fn, legend in PATTERNS:
        sch = fn()
        sch.save(os.path.join(OUT, f"muraille_{key}.schem"), name=f"muraille_{key}")
        sheets.append(sheet(title, legend, sch, assets, os.path.join(OUT, f"muraille_{key}.png")))
    w = max(i.width for i in sheets)
    allv = Image.new("RGB", (w, sum(i.height for i in sheets)), (26, 27, 34))
    y = 0
    for i in sheets:
        allv.paste(i, (0, y))
        y += i.height
    allv.save(os.path.join(OUT, "murailles_planche.png"))
    print("OK ->", OUT)
