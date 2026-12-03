"""
Table des couleurs et formes des blocs, calculee a partir des textures du jeu (jar client).

Pour chaque bloc : couleur moyenne du dessus et des cotes (avec teinte des feuilles, herbe,
eau...), opacite moyenne, boite englobante du modele (dalle, barriere, tapis...) et type
(plante en croix, bloc invisible). Resultat mis en cache dans maps/block_colors.json.

Usage : python maps/blockcolors.py   (reconstruit le cache)
"""
import io
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "block_colors.json")
CLIENT_JARS = [
    os.path.expandvars(r"%APPDATA%\.minecraft\versions\26.1.2\26.1.2.jar"),
    os.path.expandvars(r"%USERPROFILE%\curseforge\minecraft\Install\versions\26.1.2\26.1.2.jar"),
]

GRASS = (145, 189, 89)
FOLIAGE = (119, 171, 47)
WATER = (63, 118, 228)
TINTS = [
    ("spruce_leaves", (97, 153, 97)),
    ("birch_leaves", (128, 167, 85)),
    ("mangrove_leaves", (141, 177, 39)),
    ("leaves", FOLIAGE),
    ("vine", FOLIAGE),
    ("lily_pad", (32, 128, 48)),
    ("water", WATER),
    ("bubble_column", WATER),
    ("redstone_wire", (200, 20, 10)),
    ("stem", (140, 180, 60)),
]
NO_TINT = {"cherry_leaves", "azalea_leaves", "flowering_azalea_leaves", "pale_oak_leaves"}
# Multipart dont chaque partie n'est qu'une face : le bloc reste un cube plein
FULL_CUBES = {"red_mushroom_block", "brown_mushroom_block", "mushroom_stem"}
INVISIBLE = {"air", "cave_air", "void_air", "light", "barrier", "structure_void", "moving_piston"}
# Blocs rendus par une entite (pas d'elements dans le modele) : boite approximative (0..16)
ENTITY_BOXES = {
    "chest": (1, 0, 1, 15, 14, 15), "trapped_chest": (1, 0, 1, 15, 14, 15),
    "ender_chest": (1, 0, 1, 15, 14, 15), "_bed": (0, 0, 0, 16, 9, 16),
    "_sign": (0, 0, 7, 16, 12, 9), "_hanging_sign": (1, 0, 7, 15, 10, 9),
    "_banner": (1, 0, 7, 15, 16, 9), "_skull": (4, 0, 4, 12, 8, 12), "_head": (4, 0, 4, 12, 8, 12),
    "decorated_pot": (1, 0, 1, 15, 16, 15), "conduit": (5, 5, 5, 11, 11, 11),
    "water": (0, 0, 0, 16, 14, 16), "lava": (0, 0, 0, 16, 14, 16),
    "bell": (4, 4, 4, 12, 16, 12), "copper_golem_statue": (3, 0, 3, 13, 14, 13),
}


def _find_jar():
    for p in CLIENT_JARS:
        if os.path.isfile(p):
            return p
    return None


class _Assets:
    def __init__(self, jar):
        self.z = zipfile.ZipFile(jar)
        self.names = set(self.z.namelist())
        self.models = {}
        self.tex = {}

    def json(self, path):
        return json.loads(self.z.read(path))

    def model(self, name):
        """Modele resolu : (textures fusionnees, elements, chaine des parents)."""
        name = name.split(":", 1)[-1]
        if name in self.models:
            return self.models[name]
        path = f"assets/minecraft/models/{name}.json"
        if path not in self.names:
            res = ({}, None, [name])
        else:
            m = self.json(path)
            if "parent" in m:
                ptex, pel, chain = self.model(m["parent"])
            else:
                ptex, pel, chain = {}, None, []
            tex = dict(ptex)
            tex.update(m.get("textures", {}))
            res = (tex, m.get("elements", pel), [name] + chain)
        self.models[name] = res
        return res

    def color(self, ref):
        """(r, g, b, couverture, alpha moyen) d'une texture."""
        ref = ref.split(":", 1)[-1]
        if ref in self.tex:
            return self.tex[ref]
        path = f"assets/minecraft/textures/{ref}.png"
        res = None
        if path in self.names:
            from PIL import Image
            im = Image.open(io.BytesIO(self.z.read(path))).convert("RGBA")
            w, h = im.size
            if h > w:  # texture animee : premiere image
                im = im.crop((0, 0, w, w))
            px = list(im.get_flattened_data()) if hasattr(im, "get_flattened_data") else list(im.getdata())
            vis = [p for p in px if p[3] > 0]
            if vis:
                n = len(vis)
                res = (sum(p[0] for p in vis) / n, sum(p[1] for p in vis) / n, sum(p[2] for p in vis) / n,
                       n / len(px), sum(p[3] for p in vis) / n / 255)
        self.tex[ref] = res
        return res


def _resolve_tex(textures, key, depth=0):
    v = textures.get(key)
    while depth < 10:
        if isinstance(v, dict):  # 26.x : {"sprite": ..., "force_translucent": ...}
            v = v.get("sprite")
        if isinstance(v, str) and v.startswith("#"):
            v = textures.get(v[1:])
            depth += 1
            continue
        break
    return v


def _tint_for(block):
    for key, c in TINTS:
        if key in block:
            return c
    return GRASS


def build(jar):
    a = _Assets(jar)
    out = {}
    for path in sorted(a.names):
        if not (path.startswith("assets/minecraft/blockstates/") and path.endswith(".json")):
            continue
        block = path.rsplit("/", 1)[1][:-5]
        if block in INVISIBLE:
            out[block] = {"inv": True}
            continue
        bs = a.json(path)
        model = None
        if "variants" in bs:
            v = bs["variants"].get("") or next(iter(bs["variants"].values()))
            model = (v[0] if isinstance(v, list) else v)["model"]
        elif "multipart" in bs:
            parts = [p for p in bs["multipart"] if "when" not in p] or bs["multipart"]
            ap = parts[0]["apply"]
            model = (ap[0] if isinstance(ap, list) else ap)["model"]
        if model is None:
            continue
        textures, elements, chain = a.model(model)

        def pick(keys):
            for k in keys:
                t = _resolve_tex(textures, k)
                if isinstance(t, str):
                    return k, t
            return None, None

        tinted_vars = set()
        box = None
        if elements:
            x0 = y0 = z0 = 16
            x1 = y1 = z1 = 0
            for el in elements:
                f, t = el["from"], el["to"]
                x0, y0, z0 = min(x0, f[0], t[0]), min(y0, f[1], t[1]), min(z0, f[2], t[2])
                x1, y1, z1 = max(x1, f[0], t[0]), max(y1, f[1], t[1]), max(z1, f[2], t[2])
                for face in el.get("faces", {}).values():
                    if "tintindex" in face:
                        tinted_vars.add(face.get("texture", "").lstrip("#"))
            box = [max(0, x0), max(0, y0), max(0, z0), min(16, x1), min(16, y1), min(16, z1)]
            if box == [0, 0, 0, 16, 16, 16] or block in FULL_CUBES:
                box = None
        else:
            for key, b in ENTITY_BOXES.items():
                if block == key or (key.startswith("_") and block.endswith(key)):
                    box = list(b)
                    break
        plant = any(("cross" in c and "pot" not in c) for c in chain)

        tk, top = pick(["top", "end", "up", "all", "texture", "cross", "plant", "particle"])
        sk, side = pick(["side", "all", "texture", "north", "east", "cross", "plant", "front", "particle"])
        if block in ("water", "bubble_column"):
            top = side = "block/water_still"
            tk = sk = "water"
            tinted_vars.add("water")
        ct = a.color(top) if top else None
        cs = a.color(side) if side else None
        if ct is None and cs is None:
            continue
        ct = ct or cs
        cs = cs or ct
        tint = _tint_for(block)
        if block in NO_TINT:
            tinted_vars = set()

        tinted_tex = {_resolve_tex(textures, v) for v in tinted_vars} - {None}

        def tinted(c, k):
            rgb = list(c[:3])
            if k in tinted_vars or _resolve_tex(textures, k) in tinted_tex or block in ("water", "bubble_column"):
                rgb = [rgb[i] * tint[i] / 255 for i in range(3)]
            return [round(v) for v in rgb]

        alpha = min(ct[4], cs[4]) if not box else 1.0
        if block in ("water", "bubble_column"):
            alpha = 0.55
        entry = {"top": tinted(ct, tk), "side": tinted(cs, sk), "a": round(alpha, 2)}
        if box and box != [0, 0, 0, 16, 16, 16]:
            entry["box"] = box
        if plant:
            entry["plant"] = True
        # Feuilles, verre, glace... : rendu legerement transparent si la texture est trouee
        if ct[3] < 0.95 and not plant and not box and "leaves" not in block:
            entry["a"] = round(min(alpha, 0.35 + 0.65 * ct[3]), 2)
        out[block] = entry
    return out


_TABLE = None


def table():
    global _TABLE
    if _TABLE is None:
        if os.path.isfile(CACHE):
            with open(CACHE, encoding="utf-8") as f:
                _TABLE = json.load(f)
        else:
            jar = _find_jar()
            if jar is None:
                _TABLE = {}
            else:
                _TABLE = build(jar)
                with open(CACHE, "w", encoding="utf-8") as f:
                    json.dump(_TABLE, f, separators=(",", ":"))
    return _TABLE


def info(state):
    """Infos de rendu d'un etat de bloc ('minecraft:oak_slab[type=top]')."""
    name = state.split(":", 1)[-1]
    base, _, props = name.partition("[")
    e = table().get(base)
    if e is None:
        return {"top": [200, 0, 200], "side": [160, 0, 160], "a": 1.0}
    if e.get("inv"):
        return e
    props = props.rstrip("]")
    if not props:
        return e
    p = dict(kv.split("=", 1) for kv in props.split(",") if "=" in kv)
    box = e.get("box")
    if base.endswith("_slab"):
        box = {"top": [0, 8, 0, 16, 16, 16], "double": None}.get(p.get("type"), [0, 0, 0, 16, 8, 16])
    elif base == "snow" and "layers" in p:
        box = [0, 0, 0, 16, 2 * int(p["layers"]), 16]
    elif "waterlogged" in p and p.get("waterlogged") == "true" and box:
        pass
    if box is e.get("box"):
        return e
    e = dict(e)
    if box:
        e["box"] = box
    else:
        e.pop("box", None)
    return e


if __name__ == "__main__":
    jar = _find_jar()
    if jar is None:
        sys.exit("jar client 26.1.2 introuvable")
    t = build(jar)
    with open(CACHE + ".tmp", "w", encoding="utf-8") as f:
        json.dump(t, f, separators=(",", ":"))
    os.replace(CACHE + ".tmp", CACHE)
    print(f"{len(t)} blocs -> {CACHE}")
    for b in ("grass_block", "oak_leaves", "water", "stone", "oak_slab", "poppy", "oak_fence", "glass",
              "lava", "chest", "gold_block", "spruce_leaves", "ice", "blue_ice"):
        print(b, t.get(b))
