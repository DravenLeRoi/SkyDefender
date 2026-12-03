"""
Visionneuse 3D des schematics : produit une page HTML autonome (three.js) ou l'on tourne autour
des salles et ou l'on s'y promene, avec les vraies textures et formes des blocs du jeu.

Les modeles de blocs (blockstates, variantes, multipart, rotations, elements) et les textures
sont lus dans le jar client 26.1.2 (voir blockcolors.CLIENT_JARS), puis dans le pack de
ressources du projet (resourcepack/) pour les modeles personnalises.

Usage :
    python maps/viewer3d.py sortie.html salle1.schem [salle2.schem ...]

Dans la page : glisser = tourner, clic droit = deplacer, molette = zoom ; bouton « Marcher »
(ZQSD/WASD, espace, maj, ctrl = courir, Echap = sortir) ; curseur « Coupe » pour retirer le
plafond et voir l'interieur ; choix de la salle dans la liste.
"""
import base64
import io
import json
import math
import os
import sys
import zipfile
from array import array

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import blockcolors  # noqa: E402
from schemlib import Schematic  # noqa: E402

PACK_DIR = os.path.join(os.path.dirname(HERE), "resourcepack")
TILE = 16

DIRS = {
    "down": (0, -1, 0), "up": (0, 1, 0),
    "north": (0, 0, -1), "south": (0, 0, 1),
    "west": (-1, 0, 0), "east": (1, 0, 0),
}
DIR_BY_VEC = {v: k for k, v in DIRS.items()}
SHADE = {"up": 1.0, "down": 0.5, "north": 0.8, "south": 0.8, "west": 0.6, "east": 0.6}
AO_LEVELS = (0.45, 0.62, 0.8, 1.0)
INVISIBLE = {"air", "cave_air", "void_air", "light", "barrier", "structure_void", "moving_piston"}
LIQUIDS = {"water": "block/water_still", "bubble_column": "block/water_still", "lava": "block/lava_still"}


# =====================================================================================
#  Ressources (jar client + pack du projet)
# =====================================================================================
class Assets:
    def __init__(self):
        jar = blockcolors._find_jar()
        if jar is None:
            sys.exit("jar client 26.1.2 introuvable (voir blockcolors.CLIENT_JARS)")
        self.z = zipfile.ZipFile(jar)
        self.names = set(self.z.namelist())
        self._json = {}
        self._models = {}

    def read(self, path):
        """Octets de assets/<path> : pack du projet d'abord, puis jar client."""
        local = os.path.join(PACK_DIR, "assets", *path.split("/"))
        if os.path.isfile(local):
            with open(local, "rb") as f:
                return f.read()
        full = "assets/" + path
        if full in self.names:
            return self.z.read(full)
        return None

    def json(self, path):
        if path not in self._json:
            raw = self.read(path)
            self._json[path] = json.loads(raw) if raw else None
        return self._json[path]

    @staticmethod
    def split(ref):
        ns, _, p = ref.partition(":") if ":" in ref else ("minecraft", "", ref)
        return ns, p

    def model(self, ref):
        """(textures, elements) du modele, parents resolus."""
        if ref in self._models:
            return self._models[ref]
        ns, p = self.split(ref)
        m = self.json(f"{ns}/models/{p}.json")
        if m is None:
            res = ({}, None)
        else:
            if "parent" in m:
                ptex, pel = self.model(m["parent"] if ":" in m["parent"] else m["parent"])
            else:
                ptex, pel = {}, None
            tex = dict(ptex)
            tex.update(m.get("textures", {}))
            res = (tex, m.get("elements", pel))
        self._models[ref] = res
        return res

    def texture_image(self, ref):
        from PIL import Image
        ns, p = self.split(ref)
        raw = self.read(f"{ns}/textures/{p}.png")
        if raw is None:
            return None
        im = Image.open(io.BytesIO(raw)).convert("RGBA")
        w, h = im.size
        if h > w:
            im = im.crop((0, 0, w, w))
        if im.size != (TILE, TILE):
            im = im.resize((TILE, TILE), Image.NEAREST)
        return im


# =====================================================================================
#  Atlas de textures
# =====================================================================================
class Atlas:
    def __init__(self, assets):
        self.assets = assets
        self.index = {}       # cle -> numero de tuile
        self.images = []
        self.translucent = []  # par tuile : alpha partiel (verre teinte, eau...)
        self.opaque = []       # par tuile : aucun pixel transparent

    def tile(self, key):
        """Numero de tuile d'une texture ('minecraft:block/stone') ou d'une couleur ('#rrggbb')."""
        if key in self.index:
            return self.index[key]
        from PIL import Image
        if key.startswith("#"):
            c = tuple(int(key[i:i + 2], 16) for i in (1, 3, 5))
            im = Image.new("RGBA", (TILE, TILE), c + (255,))
        else:
            im = self.assets.texture_image(key)
            if im is None:
                im = Image.new("RGBA", (TILE, TILE), (200, 0, 200, 255))
        alphas = [p[3] for p in (im.get_flattened_data() if hasattr(im, "get_flattened_data") else im.getdata())]
        partial = sum(1 for a in alphas if 0 < a < 250)
        self.translucent.append(partial > len(alphas) * 0.25)
        self.opaque.append(all(a == 255 for a in alphas))
        self.images.append(im)
        self.index[key] = len(self.images) - 1
        return self.index[key]

    def layout(self):
        n = max(1, len(self.images))
        cols = 1
        while cols * cols < n:
            cols *= 2
        rows = (n + cols - 1) // cols
        h = 1
        while h < rows:
            h *= 2
        return cols, h

    def png_data_uri(self):
        from PIL import Image
        cols, rows = self.layout()
        out = Image.new("RGBA", (cols * TILE, rows * TILE), (0, 0, 0, 0))
        for i, im in enumerate(self.images):
            out.paste(im, ((i % cols) * TILE, (i // cols) * TILE))
        buf = io.BytesIO()
        out.save(buf, "PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), cols * TILE, rows * TILE


# =====================================================================================
#  Geometrie des modeles
# =====================================================================================
def _rot(v, axis, deg, origin=(8, 8, 8)):
    if deg % 360 == 0:
        return v
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    x, y, z = v[0] - origin[0], v[1] - origin[1], v[2] - origin[2]
    if axis == "x":
        y, z = y * c - z * s, y * s + z * c
    elif axis == "y":
        x, z = x * c + z * s, -x * s + z * c
    else:
        x, y = x * c - y * s, x * s + y * c
    return (x + origin[0], y + origin[1], z + origin[2])


def _face_corners(f, t, face):
    """Coins TL, TR, BR, BL de la face vue de l'exterieur, et UV par defaut."""
    x0, y0, z0 = f
    x1, y1, z1 = t
    if face == "north":
        return [(x1, y1, z0), (x0, y1, z0), (x0, y0, z0), (x1, y0, z0)], [16 - x1, 16 - y1, 16 - x0, 16 - y0]
    if face == "south":
        return [(x0, y1, z1), (x1, y1, z1), (x1, y0, z1), (x0, y0, z1)], [x0, 16 - y1, x1, 16 - y0]
    if face == "west":
        return [(x0, y1, z0), (x0, y1, z1), (x0, y0, z1), (x0, y0, z0)], [z0, 16 - y1, z1, 16 - y0]
    if face == "east":
        return [(x1, y1, z1), (x1, y1, z0), (x1, y0, z0), (x1, y0, z1)], [16 - z1, 16 - y1, 16 - z0, 16 - y0]
    if face == "up":
        return [(x0, y1, z0), (x1, y1, z0), (x1, y1, z1), (x0, y1, z1)], [x0, z0, x1, z1]
    return [(x0, y0, z1), (x1, y0, z1), (x1, y0, z0), (x0, y0, z0)], [x0, 16 - z1, x1, 16 - z0]


def _tint(block):
    if block in blockcolors.NO_TINT:
        return None
    for key, c in blockcolors.TINTS:
        if key in block:
            return c
    return blockcolors.GRASS


def _cond_ok(cond, props):
    if "OR" in cond:
        return any(_cond_ok(c, props) for c in cond["OR"])
    if "AND" in cond:
        return all(_cond_ok(c, props) for c in cond["AND"])
    for k, v in cond.items():
        if str(props.get(k, "")).lower() not in str(v).lower().split("|"):
            return False
    return True


class Quad:
    __slots__ = ("pos", "uv", "tile", "shade", "tint", "cull", "aoface", "trans")

    def __init__(self, pos, uv, tile, shade, tint, cull, aoface, trans):
        self.pos, self.uv, self.tile, self.shade = pos, uv, tile, shade
        self.tint, self.cull, self.aoface, self.trans = tint, cull, aoface, trans


class Models:
    """Quads (coordonnees locales 0..16) de chaque etat de bloc, mis en cache."""

    def __init__(self, assets, atlas):
        self.assets = assets
        self.atlas = atlas
        self.cache = {}
        self.full = {}

    def parse(self, state):
        name = state.split(":", 1)[-1] if state.startswith("minecraft:") else state
        base, _, props = name.partition("[")
        p = dict(kv.split("=", 1) for kv in props.rstrip("]").split(",") if "=" in kv)
        return base, p

    def is_full(self, state):
        """Cube plein et opaque : cache les faces de ses voisins."""
        if state not in self.full:
            self.quads(state)
        return self.full[state]

    def quads(self, state):
        if state in self.cache:
            return self.cache[state]
        base, props = self.parse(state)
        quads, full = [], False
        if base in INVISIBLE:
            pass
        elif base in LIQUIDS:
            quads = self._liquid(base)
        else:
            applies = self._applies(base, props)
            built = False
            for ap in applies:
                tex, els = self.assets.model(ap.get("model", ""))
                if not els:
                    continue
                built = True
                quads += self._model_quads(base, tex, els, ap.get("x", 0), ap.get("y", 0))
            if not built:
                quads = self._fallback(state)
            elif len(applies) == 1:
                tex, els = self.assets.model(applies[0].get("model", ""))
                full = (len(els) == 1 and els[0]["from"] == [0, 0, 0] and els[0]["to"] == [16, 16, 16]
                        and "rotation" not in els[0] and len(els[0].get("faces", {})) == 6
                        and all(self.atlas.opaque[q.tile] for q in quads))
        self.cache[state] = quads
        self.full[state] = full
        return quads

    def deco_quads(self, ref, yaw=0):
        """Quads d'un modele de decor (item model du pack), tourne de `yaw` degres (sens horaire vu de dessus)."""
        key = (ref, yaw)
        if key not in self.cache:
            tex, els = self.assets.model(ref)
            self.cache[key] = self._model_quads("deco", tex, els or [], 0, yaw)
        return self.cache[key]

    def _applies(self, base, props):
        bs = self.assets.json(f"minecraft/blockstates/{base}.json")
        if bs is None:
            return []
        if "variants" in bs:
            for key, v in bs["variants"].items():
                conds = [kv.split("=", 1) for kv in key.split(",") if "=" in kv]
                if all(str(props.get(k)) == val for k, val in conds):
                    return [v[0] if isinstance(v, list) else v]
            v = next(iter(bs["variants"].values()))
            return [v[0] if isinstance(v, list) else v]
        out = []
        for part in bs.get("multipart", []):
            if "when" not in part or _cond_ok(part["when"], props):
                ap = part["apply"]
                out.append(ap[0] if isinstance(ap, list) else ap)
        return out

    def _texture_ref(self, tex, ref):
        v = blockcolors._resolve_tex(tex, ref.lstrip("#")) if ref.startswith("#") else ref
        if isinstance(v, dict):
            v = v.get("sprite")
        if not isinstance(v, str) or v.startswith("#"):
            return None
        return v if ":" in v else "minecraft:" + v

    def _model_quads(self, base, tex, elements, rx, ry):
        tint = _tint(base)
        out = []
        for el in elements:
            f, t = el["from"], el["to"]
            er = el.get("rotation")
            shade_on = el.get("shade", True)
            for face, fd in el.get("faces", {}).items():
                ref = self._texture_ref(tex, fd.get("texture", ""))
                if ref is None:
                    continue
                tile = self.atlas.tile(ref)
                corners, duv = _face_corners(f, t, face)
                uv = fd.get("uv", duv)
                u0, v0, u1, v1 = uv
                uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                k = (fd.get("rotation", 0) // 90) % 4
                uvs = [uvs[(i - k) % 4] for i in range(4)]
                if er:
                    ang = er.get("angle", 0)
                    ax = er.get("axis", "y")
                    corners = [_rot(c, ax, ang, er.get("origin", (8, 8, 8))) for c in corners]
                    if er.get("rescale") and ang % 90:
                        sc = 1 / math.cos(math.radians(ang))
                        o = er.get("origin", (8, 8, 8))
                        corners = [tuple(o[i] + (c[i] - o[i]) * (sc if "xyz"[i] != ax else 1) for i in range(3))
                                   for c in corners]
                # rotation de variante : x puis y (sens horaire vu de dessus = rotation standard negative)
                corners = [_rot(_rot(c, "x", -rx), "y", -ry) for c in corners]
                n = DIRS[face]
                n = _rot(_rot((8 + n[0], 8 + n[1], 8 + n[2]), "x", -rx), "y", -ry)
                n = (round(n[0] - 8, 4), round(n[1] - 8, 4), round(n[2] - 8, 4))
                nd = DIR_BY_VEC.get((round(n[0]), round(n[1]), round(n[2])))
                if not shade_on:
                    shade = 1.0
                elif nd is not None and not er:
                    shade = SHADE[nd]
                else:
                    shade = max(0.5, min(1.0, 0.75 + 0.25 * n[1]))
                cull = fd.get("cullface")
                if cull:
                    cv = _rot(_rot(tuple(8 + c for c in DIRS[cull]), "x", -rx), "y", -ry)
                    cull = DIR_BY_VEC.get((round(cv[0] - 8), round(cv[1] - 8), round(cv[2] - 8)))
                # occlusion ambiante : faces axe-alignees posees sur le bord du bloc
                aoface = None
                if nd is not None and not er:
                    axis = "xyz".index(next(a for a, v in zip("xyz", DIRS[nd]) if v))
                    edge = 16 if DIRS[nd][axis] > 0 else 0
                    if all(abs(c[axis] - edge) < 1e-3 for c in corners):
                        aoface = nd
                tinted = tint if "tintindex" in fd and tint else None
                out.append(Quad(corners, uvs, tile, shade, tinted, cull, aoface, self.atlas.translucent[tile]))
        return out

    def _liquid(self, base):
        tile = self.atlas.tile("minecraft:" + LIQUIDS[base])
        tint = blockcolors.WATER if base != "lava" else None
        out = []
        for face in DIRS:
            corners, duv = _face_corners((0, 0, 0), (16, 14 if face != "down" else 16, 16), face)
            u0, v0, u1, v1 = duv
            out.append(Quad(corners, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], tile,
                            SHADE[face] if base != "lava" else 1.0, tint, face, None, base != "lava"))
        return out

    def _fallback(self, state):
        """Blocs rendus par une entite (coffres, panneaux, tetes...) : boite de couleur."""
        e = blockcolors.info(state)
        if e.get("inv"):
            return []
        box = e.get("box") or [0, 0, 0, 16, 16, 16]
        top = "#%02x%02x%02x" % tuple(e["top"])
        side = "#%02x%02x%02x" % tuple(e["side"])
        out = []
        for face in DIRS:
            corners, duv = _face_corners(box[:3], box[3:], face)
            tile = self.atlas.tile(top if face in ("up", "down") else side)
            out.append(Quad(corners, [(0, 0), (16, 0), (16, 16), (0, 16)], tile, SHADE[face], None, None,
                            None, False))
        return out


# =====================================================================================
#  Maillage d'une schematic
# =====================================================================================
def _srgb_to_lin(c):
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def mesh(sch, models, atlas, decor=()):
    cols, rows = atlas.layout()
    aw, ah = cols * TILE, rows * TILE
    occ_cache = {}

    def full_at(x, y, z):
        if not sch.inside(x, y, z):
            return False
        st = sch.get(x, y, z)
        r = occ_cache.get(st)
        if r is None:
            r = occ_cache[st] = models.is_full(st)
        return r

    buffers = {False: (array("h"), array("H"), array("B")), True: (array("h"), array("H"), array("B"))}
    counts = {False: 0, True: 0}
    lin = [round(_srgb_to_lin(i) * 255) for i in range(256)]

    for x in sch.xs():
        for y in sch.ys():
            for z in sch.zs():
                st = sch.get(x, y, z)
                if st.endswith(":air"):
                    continue
                qs = models.quads(st)
                if not qs:
                    continue
                for q in qs:
                    if q.cull:
                        d = DIRS[q.cull]
                        nx, ny, nz = x + d[0], y + d[1], z + d[2]
                        if full_at(nx, ny, nz):
                            continue
                        if st == (sch.get(nx, ny, nz) if sch.inside(nx, ny, nz) else None) and q.trans:
                            continue
                    ao = (3, 3, 3, 3)
                    if q.aoface:
                        ao = _ao(q, x, y, z, full_at)
                    pos, uv = q.pos, q.uv
                    order = (0, 1, 2, 3)
                    if ao[0] + ao[2] < ao[1] + ao[3]:
                        order = (1, 2, 3, 0)
                    P, U, C = buffers[q.trans]
                    col = q.tint or (255, 255, 255)
                    tx, ty = (q.tile % cols) * TILE, (q.tile // cols) * TILE
                    for i in order:
                        px, py, pz = pos[i]
                        P.extend((round(((x - sch.mx) * 16 + px) * 4), round(((y - sch.my) * 16 + py) * 4),
                                  round(((z - sch.mz) * 16 + pz) * 4)))
                        u = min(max(uv[i][0], 0.02), 15.98) * TILE / 16 + tx
                        v = min(max(uv[i][1], 0.02), 15.98) * TILE / 16 + ty
                        U.extend((round(u / aw * 65535), round(v / ah * 65535)))
                        k = q.shade * AO_LEVELS[ao[i]]
                        C.extend((min(255, round(lin[col[0]] * k)), min(255, round(lin[col[1]] * k)),
                                  min(255, round(lin[col[2]] * k))))
                    counts[q.trans] += 1

    # decor 3D (ItemDisplay, transformation NONE) : modele centre sur `pos` (8, 8, 8 = pos)
    for d in decor:
        scale = d.get("scale", 1.0)
        px0, py0, pz0 = d["pos"]
        for q in models.deco_quads(d["model"], d.get("yaw", 0)):
            P, U, C = buffers[q.trans]
            tx, ty = (q.tile % cols) * TILE, (q.tile // cols) * TILE
            for i in range(4):
                vx, vy, vz = q.pos[i]
                P.extend((round(((px0 - sch.mx) * 16 + (vx - 8) * scale) * 4),
                          round(((py0 - sch.my) * 16 + (vy - 8) * scale) * 4),
                          round(((pz0 - sch.mz) * 16 + (vz - 8) * scale) * 4)))
                u = min(max(q.uv[i][0], 0.02), 15.98) * TILE / 16 + tx
                v = min(max(q.uv[i][1], 0.02), 15.98) * TILE / 16 + ty
                U.extend((round(u / aw * 65535), round(v / ah * 65535)))
                k = lin[round(q.shade * 255)]
                C.extend((k, k, k))
            counts[q.trans] += 1

    def pack(trans):
        P, U, C = buffers[trans]
        return {"n": counts[trans],
                "p": base64.b64encode(P.tobytes()).decode(),
                "uv": base64.b64encode(U.tobytes()).decode(),
                "c": base64.b64encode(C.tobytes()).decode()}

    return {"opaque": pack(False), "trans": pack(True)}


def _ao(q, x, y, z, full_at):
    d = DIRS[q.aoface]
    axis = next(i for i in range(3) if d[i])
    t1, t2 = [i for i in range(3) if i != axis]
    res = []
    for c in q.pos:
        base = [x, y, z]
        base[axis] += d[axis]
        s1 = [0, 0, 0]
        s2 = [0, 0, 0]
        s1[t1] = 1 if c[t1] > 8 else -1
        s2[t2] = 1 if c[t2] > 8 else -1
        a = full_at(base[0] + s1[0], base[1] + s1[1], base[2] + s1[2])
        b = full_at(base[0] + s2[0], base[1] + s2[1], base[2] + s2[2])
        cc = full_at(base[0] + s1[0] + s2[0], base[1] + s1[1] + s2[1], base[2] + s1[2] + s2[2])
        res.append(0 if (a and b) else 3 - (a + b + cc))
    return tuple(res)


# =====================================================================================
#  Page HTML
# =====================================================================================
def export(entries, path, title="Salles du donjon"):
    """entries : liste de (nom, Schematic[, decor[, etiquettes]]). Ecrit une page HTML autonome.

    decor : [{"model": "partygames:item/dungeon/deco/crane", "pos": [x, y, z], "yaw": 90, "scale": 1}]
    (pos = position de l'ItemDisplay, coordonnees de la schematic). etiquettes : [{"t": texte, "p": [x, y, z]}].
    """
    entries = [tuple(e) + ((), ())[:4 - len(e)] for e in entries]
    assets = Assets()
    atlas = Atlas(assets)
    models = Models(assets, atlas)
    # 1er passage : toutes les textures entrent dans l'atlas avant de calculer les UV
    for _, sch, decor, _labels in entries:
        for st in set(sch.names):
            models.quads(st)
        for d in decor:
            models.deco_quads(d["model"], d.get("yaw", 0))
    rooms = [{"name": name, "size": [sch.W, sch.H, sch.L], "geo": mesh(sch, models, atlas, decor),
              "labels": [{"t": l["t"], "p": [l["p"][0] - sch.mx, l["p"][1] - sch.my, l["p"][2] - sch.mz]}
                         for l in labels]}
             for name, sch, decor, labels in entries]
    uri, aw, ah = atlas.png_data_uri()
    data = {"atlas": uri, "rooms": rooms}
    html = HTML.replace("__TITLE__", title).replace("__DATA__", json.dumps(data, separators=(",", ":")))
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path


HTML = r"""<!doctype html>
<html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>__TITLE__</title>
<style>
:root{--bg:#0d0e12;--panel:rgba(18,20,26,.86);--fg:#e8e6df;--mut:#9a978d;--acc:#d9a441;--line:rgba(255,255,255,.1)}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);font:14px/1.4 system-ui,sans-serif;overflow:hidden}
canvas{display:block}
#ui{position:fixed;top:12px;left:12px;background:var(--panel);border:1px solid var(--line);border-radius:10px;
 padding:12px 14px;width:250px;backdrop-filter:blur(6px)}
#ui h1{font-size:15px;margin:0 0 8px;color:var(--acc);letter-spacing:.02em}
#ui label{display:block;color:var(--mut);font-size:12px;margin:10px 0 4px}
select,button{width:100%;background:#22252e;color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px 8px;font:inherit}
button{cursor:pointer;margin-top:6px}button:hover{border-color:var(--acc)}
input[type=range]{width:100%}
.row{display:flex;gap:6px}.row button{flex:1}
#help{color:var(--mut);font-size:12px;margin-top:10px;line-height:1.5}
#cross{position:fixed;left:50%;top:50%;width:14px;height:14px;margin:-7px 0 0 -7px;display:none;pointer-events:none}
#cross:before,#cross:after{content:"";position:absolute;background:#fff;opacity:.8}
#cross:before{left:6px;top:0;width:2px;height:14px}#cross:after{top:6px;left:0;height:2px;width:14px}
#info{position:fixed;right:12px;bottom:12px;color:var(--mut);font-size:12px;background:var(--panel);padding:6px 10px;border-radius:8px}
@media (max-width:600px){#ui{width:auto;right:12px}}
</style>
<script type="importmap">{"imports":{"three":"https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js","three/addons/":"https://cdn.jsdelivr.net/npm/three@0.160.0/examples/jsm/"}}</script>
</head><body>
<div id="ui">
 <h1>__TITLE__</h1>
 <label>Salle</label><select id="room"></select>
 <label>Coupe en hauteur : <span id="cutv"></span></label><input id="cut" type="range" min="0" max="20" step="1">
 <label>Ambiance</label>
 <div class="row"><button id="day">Jour</button><button id="crypt">Crypte</button></div>
 <button id="walk">Marcher dans la salle</button>
 <div id="help">Glisser : tourner · clic droit : déplacer · molette : zoom<br>
 Marche : ZQSD / WASD, espace / maj, ctrl pour courir, Échap pour sortir</div>
</div>
<div id="cross"></div><div id="info"></div>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {PointerLockControls} from 'three/addons/controls/PointerLockControls.js';
const DATA = __DATA__;
const b64 = s => { const b = atob(s), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); return u.buffer; };

const renderer = new THREE.WebGLRenderer({antialias: true});
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.setSize(innerWidth, innerHeight);
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.localClippingEnabled = true;
document.body.appendChild(renderer.domElement);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(70, innerWidth / innerHeight, 0.05, 2000);
const orbit = new OrbitControls(camera, renderer.domElement);
orbit.enableDamping = true;
const walk = new PointerLockControls(camera, document.body);

const tex = new THREE.TextureLoader().load(DATA.atlas);
tex.magFilter = THREE.NearestFilter; tex.minFilter = THREE.NearestFilter; tex.generateMipmaps = false;
tex.colorSpace = THREE.SRGBColorSpace; tex.flipY = false;
const clip = new THREE.Plane(new THREE.Vector3(0, -1, 0), 100);
const matO = new THREE.MeshBasicMaterial({map: tex, vertexColors: true, alphaTest: 0.1, side: THREE.DoubleSide, clippingPlanes: [clip]});
const matT = new THREE.MeshBasicMaterial({map: tex, vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide, clippingPlanes: [clip]});

function geometry(g) {
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Int16Array(b64(g.p)), 3));
  geo.setAttribute('uv', new THREE.BufferAttribute(new Uint16Array(b64(g.uv)), 2, true));
  geo.setAttribute('color', new THREE.BufferAttribute(new Uint8Array(b64(g.c)), 3, true));
  const idx = new Uint32Array(g.n * 6);
  for (let q = 0; q < g.n; q++) { const v = q * 4, i = q * 6; idx[i]=v; idx[i+1]=v+1; idx[i+2]=v+2; idx[i+3]=v; idx[i+4]=v+2; idx[i+5]=v+3; }
  geo.setIndex(new THREE.BufferAttribute(idx, 1));
  return geo;
}

let group = null, current = null;
const sel = document.getElementById('room'), cut = document.getElementById('cut'), cutv = document.getElementById('cutv');
DATA.rooms.forEach((r, i) => sel.add(new Option(r.name, i)));
function show(i) {
  if (group) { scene.remove(group); group.traverse(o => { if (o.geometry) o.geometry.dispose(); if (o.isSprite) { o.material.map.dispose(); o.material.dispose(); } }); }
  current = DATA.rooms[i];
  group = new THREE.Group();
  group.scale.setScalar(1 / 64);
  if (current.geo.opaque.n) group.add(new THREE.Mesh(geometry(current.geo.opaque), matO));
  if (current.geo.trans.n) { const m = new THREE.Mesh(geometry(current.geo.trans), matT); m.renderOrder = 1; group.add(m); }
  scene.add(group);
  const [W, H, L] = current.size;
  for (const l of current.labels || []) {
    const cv = document.createElement('canvas'); cv.width = 256; cv.height = 64;
    const g = cv.getContext('2d'); g.fillStyle = 'rgba(12,13,18,.78)'; g.fillRect(0, 0, 256, 64);
    g.fillStyle = '#e8c36a'; g.font = '600 26px system-ui,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(l.t, 128, 33);
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({map: new THREE.CanvasTexture(cv), depthTest: false}));
    sp.scale.set(1.5 * 64, 0.375 * 64, 1); sp.position.set(l.p[0] * 64, l.p[1] * 64, l.p[2] * 64); sp.renderOrder = 2;
    group.add(sp);
  }
  group.position.set(-W / 2, 0, -L / 2);
  cut.max = H; cut.value = H; setCut();
  orbit.target.set(0, Math.min(H, 12) * 0.3, 0);
  camera.position.set(W * 0.75, Math.min(H, 14) * 1.7, L * 0.95);
  orbit.update();
  document.getElementById('info').textContent = current.name + ' — ' + W + '×' + H + '×' + L + ' blocs';
}
function setCut() { clip.constant = +cut.value + 0.001; cutv.textContent = cut.value == cut.max ? 'aucune' : cut.value + ' blocs'; }
cut.oninput = setCut;
sel.onchange = () => show(+sel.value);

function ambiance(dark) {
  const c = dark ? 0x07080b : 0x8fb6e0;
  scene.background = new THREE.Color(c);
  scene.fog = dark ? new THREE.Fog(c, 25, 110) : null;
  matO.color.setScalar(dark ? 0.85 : 1); matT.color.setScalar(dark ? 0.85 : 1);
}
document.getElementById('day').onclick = () => ambiance(false);
document.getElementById('crypt').onclick = () => ambiance(true);
ambiance(true);

const cross = document.getElementById('cross');
document.getElementById('walk').onclick = () => {
  const [W, H, L] = current.size;
  camera.position.set(0, 3.6, 0);
  walk.lock();
};
walk.addEventListener('lock', () => { orbit.enabled = false; cross.style.display = 'block'; });
walk.addEventListener('unlock', () => {
  orbit.enabled = true; cross.style.display = 'none';
  const dir = new THREE.Vector3(); camera.getWorldDirection(dir);
  orbit.target.copy(camera.position).addScaledVector(dir, 4); orbit.update();
});
const keys = {};
addEventListener('keydown', e => { keys[e.code] = true; if (walk.isLocked && e.code === 'Space') e.preventDefault(); });
addEventListener('keyup', e => keys[e.code] = false);

const clock = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(clock.getDelta(), 0.1);
  if (walk.isLocked) {
    const sp = (keys.ControlLeft ? 10 : 4.3) * dt;
    if (keys.KeyW) walk.moveForward(sp); if (keys.KeyS) walk.moveForward(-sp);
    if (keys.KeyD) walk.moveRight(sp); if (keys.KeyA) walk.moveRight(-sp);
    if (keys.Space) camera.position.y += sp; if (keys.ShiftLeft) camera.position.y -= sp;
  } else orbit.update();
  renderer.render(scene, camera);
});
addEventListener('resize', () => { camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); renderer.setSize(innerWidth, innerHeight); });
show(0);
// acces pour les captures scriptees : view.at([x,y,z],[tx,ty,tz]) en blocs de la schematic
window.view = {camera, orbit, at(p, t) { const [W,,L] = current.size; camera.position.set(p[0]-W/2, p[1], p[2]-L/2); orbit.target.set(t[0]-W/2, t[1], t[2]-L/2); orbit.update(); }};
</script></body></html>
"""


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out = sys.argv[1]
    entries = [(os.path.splitext(os.path.basename(p))[0], Schematic.load(p)) for p in sys.argv[2:]]
    print("OK ->", export(entries, out))
