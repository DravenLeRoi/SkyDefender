"""
Boîte à outils des modèles 3D SkyDefender, reprise de reference_partygames/gen_smash.py :
  write_bbmodel / load_bbmodel  : .bbmodel (cubes + texture peinte incluse), retouchable dans Blockbench
  java_model                    : modèle Java (assets/skydefender/models/...)
  weapon_display / object_display : positions d'affichage (main, inventaire, sol, cadre)
  render_model / harden         : rendu logiciel pour les aperçus
"""
from __future__ import annotations

import base64
import io
import json
import math
import uuid
from pathlib import Path

from PIL import Image

import models as sm
import paint

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
BB_DIR = TOOLS / "blockbench"
NS = "skydefender"
# ============================================================================================
#  Utilitaires
# ============================================================================================

def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def shade(c, d):
    return tuple(max(0, min(255, int(v + d))) for v in c[:3])


def scale_rgb(c, f):
    return tuple(max(0, min(255, int(v * f))) for v in c[:3])


def mat_mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def mat_vec(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def rot_axis(axis: str, deg: float):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    if axis == "x":
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    if axis == "y":
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def euler(rx, ry, rz):
    """Rotation d'affichage de Minecraft : Rx·Ry·Rz (z appliqué en premier)."""
    return mat_mul(mat_mul(rot_axis("x", rx), rot_axis("y", ry)), rot_axis("z", rz))


def r4(v):
    return [round(x, 4) for x in v]


# ============================================================================================
#  Blockbench (géométrie + texture peinte)
# ============================================================================================

FACES = paint.FACES


def _png_data_url(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def bb_path(model_id: str) -> Path:
    return BB_DIR / f"{model_id.replace('/', '__')}.bbmodel"


def write_bbmodel(model_id: str, spec: dict, display: dict, path: Path | None = None,
                  folder: str = "item") -> Path:
    """
    Crée le .bbmodel : cubes du modèle + texture peinte face par face (incluse dans le fichier).
    Un modèle agrandi en jeu peut demander une texture plus fine (spec["density"], pixels par
    unité) et plus large (spec["max_width"]).
    """
    cubes = spec["cubes"]
    with paint.reglage(spec.get("density"), spec.get("max_width")):
        texture, uvs = paint.layout(cubes)
    elements = []
    for c, uv in zip(cubes, uvs):
        rot = [0, 0, 0]
        origin = [(c["from"][i] + c["to"][i]) / 2 for i in range(3)]
        if c["rot"]:
            axis, angle, org = c["rot"]
            rot["xyz".index(axis)] = angle
            origin = list(org)
        elements.append({
            "name": c["name"], "box_uv": False, "rescale": False, "locked": False,
            "light_emission": 15 if sm.PALETTE[c["mat"]][1] == "glow" else 0,
            "render_order": "default", "allow_mirror_modeling": True,
            "from": c["from"], "to": c["to"], "autouv": 0, "color": list(sm.PALETTE).index(c["mat"]) % 8,
            "origin": origin, "rotation": rot,
            "faces": {f: ({"uv": uv[f], "texture": 0} if f in uv else {"uv": [0, 0, 0, 0], "texture": None})
                      for f in FACES},
            "type": "cube", "uuid": str(uuid.uuid4()),
        })
    name = model_id.replace("/", "__")
    bb = {
        "meta": {"format_version": "4.10", "model_format": "java_block", "box_uv": False},
        "name": name, "parent": "", "ambientocclusion": False, "front_gui_light": False,
        "visible_box": [1, 1, 0], "variable_placeholders": "", "variable_placeholder_buttons": [],
        "timeline_setups": [], "unhandled_root_fields": {},
        "resolution": {"width": texture.width, "height": texture.height},
        "elements": elements,
        "outliner": [e["uuid"] for e in elements],
        "textures": [{
            "path": "", "name": f"{name}.png", "folder": folder, "namespace": NS, "id": "0",
            "width": texture.width, "height": texture.height,
            "uv_width": texture.width, "uv_height": texture.height,
            "particle": True, "render_mode": "default", "render_sides": "auto", "frame_time": 1,
            "frame_order_type": "loop", "frame_order": "", "frame_interpolate": False,
            "visible": True, "internal": True, "saved": False, "uuid": str(uuid.uuid4()),
            "source": _png_data_url(texture),
        }],
        "display": display,
    }
    path = path or bb_path(model_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bb, indent=1, ensure_ascii=False), encoding="utf-8")
    return path


def load_bbmodel(path: Path) -> dict:
    """
    Lit un .bbmodel : cubes (coordonnées, rotation, lumière), UV des faces en pixels de texture,
    texture (incluse dans le fichier) et positions d'affichage.
    """
    bb = json.loads(path.read_text(encoding="utf-8"))
    tex_entry = bb["textures"][0]
    src = tex_entry.get("source", "")
    if not src.startswith("data:image/png;base64,"):
        raise ValueError(f"{path.name} : la texture doit être incluse dans le .bbmodel")
    texture = Image.open(io.BytesIO(base64.b64decode(src.split(",", 1)[1]))).convert("RGBA")
    uvw = tex_entry.get("uv_width") or bb["resolution"]["width"]
    uvh = tex_entry.get("uv_height") or bb["resolution"]["height"]
    sx, sy = texture.width / uvw, texture.height / uvh
    cubes, uvs = [], []
    for e in bb["elements"]:
        if e.get("type", "cube") != "cube" or e.get("export") is False:
            continue
        rot = [float(v) for v in e.get("rotation", [0, 0, 0])]
        axes = [i for i, v in enumerate(rot) if abs(v) > 1e-6]
        if len(axes) > 1 or (axes and rot[axes[0]] not in (-45, -22.5, 22.5, 45)):
            raise ValueError(f"{path.name}, cube « {e['name']} » : rotation {rot} impossible en Java")
        face_uv = {}
        for d, f in e["faces"].items():
            if f.get("texture") is None:
                continue
            u = f["uv"]
            face_uv[d] = [u[0] * sx, u[1] * sy, u[2] * sx, u[3] * sy]
        cubes.append({
            "name": e["name"], "from": [float(v) for v in e["from"]], "to": [float(v) for v in e["to"]],
            "rot": ("xyz"[axes[0]], rot[axes[0]], [float(v) for v in e["origin"]]) if axes else None,
            "light": int(e.get("light_emission", 0) or 0),
            "face_rot": {d: f.get("rotation") for d, f in e["faces"].items() if f.get("rotation")},
        })
        uvs.append(face_uv)
    return {"cubes": cubes, "uvs": uvs, "texture": texture, "display": bb.get("display", {})}


def java_model(model: dict, texture_ref: str) -> dict:
    w, h = model["texture"].size
    elements = []
    for c, uv in zip(model["cubes"], model["uvs"]):
        faces = {}
        for d, (u1, v1, u2, v2) in uv.items():
            face = {"uv": r4([u1 * 16 / w, v1 * 16 / h, u2 * 16 / w, v2 * 16 / h]), "texture": "#skin"}
            if c["face_rot"].get(d):
                face["rotation"] = c["face_rot"][d]
            faces[d] = face
        el = {"from": r4(c["from"]), "to": r4(c["to"]), "faces": faces}
        if c["rot"]:
            axis, angle, origin = c["rot"]
            el["rotation"] = {"angle": angle, "axis": axis, "origin": r4(origin)}
        if c["light"]:
            el["light_emission"] = c["light"]
        elements.append(el)
    return {"textures": {"skin": texture_ref, "particle": texture_ref},
            "elements": elements, "display": model["display"]}


def glow_rects(model: dict) -> list:
    """Zones de texture des cubes lumineux (elles pulsent sur l'ultime chargé)."""
    return [uv for c, face_uvs in zip(model["cubes"], model["uvs"]) if c["light"] for uv in face_uvs.values()]


# ============================================================================================
#  Géométrie et positions d'affichage
# ============================================================================================

def cube_corners(c) -> list[list[float]]:
    f, t = c["from"], c["to"]
    pts = [[x, y, z] for x in (f[0], t[0]) for y in (f[1], t[1]) for z in (f[2], t[2])]
    if c["rot"]:
        axis, angle, org = c["rot"]
        m = rot_axis(axis, angle)
        pts = [[a + b for a, b in zip(mat_vec(m, [p[i] - org[i] for i in range(3)]), org)] for p in pts]
    return pts


def all_corners(cubes):
    return [p for c in cubes for p in cube_corners(c)]


def fit(cubes, rot, size, extra=(0, 0, 0)):
    """Rotation, échelle et translation qui centrent le modèle tourné dans un carré de `size` px."""
    m = euler(*rot)
    pts = [mat_vec(m, [p[i] - 8 for i in range(3)]) for p in all_corners(cubes)]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    span = max(hi[0] - lo[0], hi[1] - lo[1], 1e-3)
    s = min(4.0, size / span)
    t = [-(lo[i] + hi[i]) / 2 * s + extra[i] for i in range(3)]
    return {"rotation": r4(rot), "translation": r4([max(-80, min(80, v)) for v in t]), "scale": r4([s, s, s])}


# Positions de Minecraft pour un outil tenu (item/handheld) : poignée en (2, 2) de la texture
HANDHELD = {
    "thirdperson_righthand": ((0, -90, 55), (0, 4, 0.5), 0.85),
    "thirdperson_lefthand": ((0, 90, -55), (0, 4, 0.5), 0.85),
    "firstperson_righthand": ((0, -90, 25), (1.13, 3.2, 1.13), 0.68),
    "firstperson_lefthand": ((0, 90, -25), (1.13, 3.2, 1.13), 0.68),
}
VANILLA_GRIP = (-6, -6, 0)
VANILLA_LENGTH = 19.8  # diagonale d'un outil vanilla, en pixels


def weapon_display(spec, cubes) -> dict:
    """Arme verticale tenue comme un outil vanilla (même poignée), un peu plus grande."""
    grip = [g - 8 for g in spec["grip"]]
    size = 1.35 * VANILLA_LENGTH / spec["length"]
    out = {}
    for ctx, (rv, tv, sv) in HANDHELD.items():
        rot = (rv[0], rv[1], rv[2] - 45)       # l'arme verticale, couchée à 45° comme une texture d'outil
        s = sv * size
        mv, m = euler(*rv), euler(*rot)
        target = [tv[i] + sv * mat_vec(mv, VANILLA_GRIP)[i] for i in range(3)]
        here = [s * v for v in mat_vec(m, grip)]
        t = [max(-80, min(80, target[i] - here[i])) for i in range(3)]
        out[ctx] = {"rotation": r4(rot), "translation": r4(t), "scale": r4([s, s, s])}
    out["gui"] = fit(cubes, (12, -18, -45), 16)
    out["fixed"] = fit(cubes, (0, 0, -45), 15)
    out["ground"] = fit(cubes, (0, 0, 0), 11, (0, 2, 0))
    out["head"] = fit(cubes, (0, 0, -45), 12, (0, 14, 0))
    return out


def object_display(cubes) -> dict:
    """Objet tenu comme un bloc, ajusté à sa taille."""
    return {
        "gui": fit(cubes, (18, -28, 0), 15.5),
        "fixed": fit(cubes, (0, 0, 0), 14),
        "ground": fit(cubes, (0, 0, 0), 6, (0, 3, 0)),
        "thirdperson_righthand": fit(cubes, (75, 45, 0), 7, (0, 2.5, 0)),
        "thirdperson_lefthand": fit(cubes, (75, 45, 0), 7, (0, 2.5, 0)),
        "firstperson_righthand": fit(cubes, (0, 45, 0), 7.5),
        "firstperson_lefthand": fit(cubes, (0, 225, 0), 7.5),
        "head": fit(cubes, (0, 0, 0), 10, (0, 14, 0)),
    }


def puppet_display(cubes) -> dict:
    # « fixed » : affiché par l'ItemDisplay passager du support d'armure (taille et position réglées
    # par le plugin : un pixel = 1/16 de bloc, centre du modèle (8, 8, 8) sur l'entité)
    d = object_display(cubes)
    d["fixed"] = {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}
    return d


def display_for(spec, cubes) -> dict:
    if spec["kind"] == "weapon":
        return weapon_display(spec, cubes)
    if spec["kind"] in ("puppet", "fx"):       # fx : effets posés par le plugin (SmashVfx)
        return puppet_display(cubes)
    return object_display(cubes)


# ============================================================================================
#  Rendu logiciel (emblèmes du HUD, aperçu)
# ============================================================================================

def render_model(model: dict, rot, size, supersample=4) -> Image.Image:
    return paint.render(model["cubes"], model["texture"], model["uvs"], rot, size, supersample)


def harden(img: Image.Image, outline=(20, 16, 24)) -> Image.Image:
    """Alpha tout-ou-rien + contour sombre d'un pixel (lisible sur tous les fonds)."""
    w, h = img.size
    src = img.load()
    out = Image.new("RGBA", (w, h))
    o = out.load()
    solid = [[src[x, y][3] > 110 for y in range(h)] for x in range(w)]
    for x in range(w):
        for y in range(h):
            if solid[x][y]:
                r, g, b, _ = src[x, y]
                o[x, y] = (r, g, b, 255)
            elif any(0 <= x + dx < w and 0 <= y + dy < h and solid[x + dx][y + dy]
                     for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                o[x, y] = outline + (255,)
    return out


# ============================================================================================
#  Polices (HUD de combat, menu)
# ============================================================================================
