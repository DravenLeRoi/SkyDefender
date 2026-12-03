#!/usr/bin/env python3
"""
Visuels du Smash Bros dans le pack de ressources PartyGames.

  - Une texture peinte par modèle, face par face (smash_paint.py, motifs par matériau), incluse
    dans son .bbmodel ; variante animée <id>_charged.png pour les ultimes (faces lumineuses qui pulsent).
  - Modèles 3D : blockbench/smash/<id>.bbmodel (créés depuis smash_models.py s'ils n'existent pas,
    puis retouchables dans Blockbench), convertis en modèles Java avec leurs positions d'affichage
    (main, inventaire, sol, cadre) calculées pour chaque forme.
  - Définitions d'items partygames:smash/<id> ; les ultimes affichent dans l'inventaire une jauge
    pilotée par custom_model_data (flottant 0..1) et brillent une fois chargés.
  - Polices : HUD de combat (partygames:smash_hud : emblèmes de classe, chiffres des %, vies,
    jauge d'ultime) et fond du menu de sélection (partygames:smash_gui).
  - Cadres d'infobulle par classe (tooltip_style partygames:smash_<classe>).
  - Aperçu tools/resourcepack/smash_preview.png (rendu de tous les modèles).

Appelé par build_pack.py ; seul : python gen_smash.py [--reset-models]
"""
from __future__ import annotations

import base64
import io
import json
import math
import sys
import uuid
from pathlib import Path

from PIL import Image, ImageDraw

import smash_menu as menu
import smash_models as sm
import smash_paint as paint

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
BB_DIR = TOOLS / "blockbench" / "smash"
NS = "partygames"
CHARGED_FRAMES = 8
GAUGE_STEPS = 10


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
                  folder: str = "item/smash") -> Path:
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

# Chiffres 5×7 (grossis ×2 puis cernés) : style « gros pourcentage de dégâts »
DIGITS = {
    "0": ["01110", "11011", "11011", "11011", "11011", "11011", "01110"],
    "1": ["00110", "01110", "11110", "00110", "00110", "00110", "11111"],
    "2": ["01110", "11011", "00011", "00110", "01100", "11000", "11111"],
    "3": ["11110", "00011", "00011", "01110", "00011", "00011", "11110"],
    "4": ["00110", "01110", "11010", "11111", "00010", "00010", "00010"],
    "5": ["11111", "11000", "11110", "00011", "00011", "11011", "01110"],
    "6": ["01110", "11000", "11110", "11011", "11011", "11011", "01110"],
    "7": ["11111", "00011", "00110", "00110", "01100", "01100", "01100"],
    "8": ["01110", "11011", "11011", "01110", "11011", "11011", "01110"],
    "9": ["01110", "11011", "11011", "01111", "00011", "00011", "01110"],
    "%": ["11001", "11011", "00010", "00100", "01000", "11011", "10011"],
}
HEART = ["0110110", "1111111", "1111111", "1111111", "0111110", "0011100", "0001000"]

# Caractères privés des polices (repris côté plugin : SmashBrosVisuals)
HUD_EMBLEM = 0xE100      # + index de classe (ordre de sm.CLASSES)
HUD_DIGIT = 0xE110       # 0..9 puis % (0xE11A)
HUD_HEART_FULL, HUD_HEART_EMPTY = 0xE120, 0xE121
HUD_ULT = 0xE130         # 0..10 dixièmes, 0xE13B = chargé
HUD_DIGIT_BIG = 0xE140   # mêmes chiffres agrandis (×1,3) : le % « saute » quand on est touché
SPACES = {0xF801: -1, 0xF802: -2, 0xF803: -3, 0xF804: -4, 0xF808: -8,
          0xF821: 1, 0xF822: 2, 0xF823: 3, 0xF824: 4, 0xF826: 6, 0xF828: 8}
GUI_BG = 0xE200
GUI_SHIFT_START, GUI_SHIFT_BACK = 0xF000, 0xF001
GUI_W, GUI_H = 176, 168


def glyph_digit(pattern) -> Image.Image:
    img = Image.new("RGBA", (12, 16))
    px = img.load()
    on = set()
    for y, row in enumerate(pattern):
        for x, ch in enumerate(row):
            if ch == "1":
                for dx in (0, 1):
                    for dy in (0, 1):
                        on.add((1 + x * 2 + dx, 1 + y * 2 + dy))
    for (x, y) in on:
        # blanc (teinté par la couleur du texte), bas des chiffres légèrement ombré
        v = 255 if y < 11 else 215
        px[x, y] = (v, v, v, 255)
    for (x, y) in on:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                p = (x + dx, y + dy)
                if p not in on and 0 <= p[0] < 12 and 0 <= p[1] < 16 and px[p][3] == 0:
                    px[p] = (24, 18, 28, 255)
    return img


# ---- % sous le nom des joueurs (police partygames:smash_tag, objectif BELOW_NAME)
# Chiffres « gros pourcentage de combat » dessinés à double résolution (2 px de texture = 1 unité
# de texte) : gras, en italique, remplissage dégradé (teinté par la couleur du texte : blanc → rouge
# selon le %), cerne sombre épais et ombre portée. Le « % » est plus petit et calé en haut.
TAG_DIGIT = 0xE160        # 0..9 puis % (0xE16A)
TAG_BACK_SPACE = 0xF804   # -4 : annule l'espace que le client ajoute avant le nom de l'objectif
TAG_KERN = 0xF801         # -1 : resserre les chiffres (penchés, ils s'emboîtent)
TAG_TEX_H = 30            # hauteur de texture (glyphe affiché sur 15 unités)
TAG_HEIGHT, TAG_ASCENT = 15, 8   # dépasse vers le bas : ne mord jamais sur le pseudo au-dessus


def glyph_tag(pattern, cell: int, top: int) -> Image.Image:
    """Chiffre stylé : cellules de {cell} px, penché de 1 px toutes les {cell + 1} lignes."""
    rows, cols = len(pattern), len(pattern[0])
    bh = rows * cell
    slant = (bh - 1) // (cell + 1)
    w = cols * cell + slant + 6
    img = Image.new("RGBA", (w, TAG_TEX_H))
    px = img.load()
    on = set()
    for y, row in enumerate(pattern):
        for x, ch in enumerate(row):
            if ch != "1":
                continue
            for dy in range(cell):
                ty = top + y * cell + dy
                sh = (bh - 1 - (y * cell + dy)) // (cell + 1)    # italique : le haut part à droite
                for dx in range(cell):
                    on.add((2 + x * cell + dx + sh, ty))
    # ombre portée (décalée de 2 px vers le bas-droite), puis cerne de 2 px, puis remplissage
    for (x, y) in on:
        for dx in range(-2, 5):
            for dy in range(-2, 5):
                p = (x + dx, y + dy)
                if 0 <= p[0] < w and 0 <= p[1] < TAG_TEX_H and p not in on:
                    outline = abs(dx) <= 2 and abs(dy) <= 2 and abs(dx) + abs(dy) <= 3
                    if outline:
                        px[p] = (22, 14, 26, 255)
                    elif px[p][3] == 0 and dx >= 1 and dy >= 1:
                        px[p] = (8, 4, 10, 150)
    for (x, y) in on:
        f = (y - top) / max(1, bh - 1)          # 0 en haut, 1 en bas
        v = round(255 - 70 * f)                   # dégradé : vif en haut, plus sombre en bas
        if (x - 1, y) not in on or (x, y - 1) not in on:
            v = min(255, v + 25)                  # arête éclairée (haut-gauche de chaque trait)
        px[x, y] = (v, v, v, 255)
    return img


TAG_COLORS = [(0, (255, 255, 255)), (50, (255, 236, 120)), (100, (255, 150, 40)),
              (150, (235, 50, 40)), (200, (200, 28, 40))]   # = SmashBrosScoreboard.tagColor


def tag_color(pct: int) -> tuple:
    for (a, ca), (b, cb) in zip(TAG_COLORS, TAG_COLORS[1:]):
        if pct <= b:
            f = (pct - a) / (b - a)
            return tuple(round(x + (y - x) * f) for x, y in zip(ca, cb))
    return TAG_COLORS[-1][1]


def tag_preview(glyphs: dict, out: Path) -> None:
    """Aperçu : quelques % teintés comme en jeu, sur un pseudo, fond de ciel, agrandis ×3."""
    samples = [0, 27, 64, 118, 163, 199]
    lines = []
    for pct in samples:
        text = f"{pct}%"
        # avance du client : colonne opaque la plus à droite + 1, + 1 unité (2 px), - 1 unité de crénage
        adv = {c: glyphs[c].getbbox()[2] + 2 - 2 for c in text}
        w = sum(adv[c] for c in text[:-1]) + glyphs[text[-1]].width
        line = Image.new("RGBA", (w, TAG_TEX_H))
        x = 0
        tint = tag_color(pct)
        for c in text:
            g = glyphs[c].copy()
            gp = g.load()
            for yy in range(g.height):
                for xx in range(g.width):
                    r, gg, b, a = gp[xx, yy]
                    gp[xx, yy] = (r * tint[0] // 255, gg * tint[1] // 255, b * tint[2] // 255, a)
            line.alpha_composite(g, (x, 0))
            x += adv[c]
        lines.append(line)
    W = max(l.width for l in lines) + 40
    H = sum(TAG_TEX_H + 30 for _ in lines) + 10
    bg = Image.new("RGBA", (W, H), (120, 170, 220, 255))
    d = ImageDraw.Draw(bg)
    y = 10
    for line in lines:
        # fond translucide du nametag vanilla
        d.rectangle([(W - line.width) // 2 - 4, y - 2, (W + line.width) // 2 + 4, y + TAG_TEX_H],
                    fill=(60, 80, 105, 255))
        bg.alpha_composite(line, ((W - line.width) // 2, y))
        y += TAG_TEX_H + 30
    out.parent.mkdir(parents=True, exist_ok=True)
    bg.resize((W * 3, H * 3), Image.NEAREST).save(out)


def glyph_heart(full: bool) -> Image.Image:
    img = Image.new("RGBA", (9, 9))
    px = img.load()
    on = {(x + 1, y + 1) for y, row in enumerate(HEART) for x, ch in enumerate(row) if ch == "1"}
    for (x, y) in on:
        if full:
            c = (255, 210, 210) if (x, y) in ((2, 2), (3, 2), (2, 3)) else (228, 44, 56) if y < 5 else (176, 24, 36)
        else:
            c = (78, 74, 84)
        px[x, y] = c + (255,)
    for (x, y) in on:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p = (x + dx, y + dy)
            if p not in on and 0 <= p[0] < 9 and 0 <= p[1] < 9:
                px[p] = (20, 14, 22, 255)
    return img


def glyph_ult(step: int, charged: bool) -> Image.Image:
    """Jauge d'ultime 52×9 : cadre, 10 segments, éclair en tête."""
    w, h = 52, 9
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w - 1, h - 1], fill=(20, 14, 22, 255))
    d.rectangle([1, 1, w - 2, h - 2], fill=(52, 46, 60, 255))
    # éclair (zone 1..8)
    bolt = [(5, 1), (4, 2), (3, 3), (4, 3), (5, 3), (6, 3), (5, 4), (4, 5), (3, 6), (2, 7)]
    bc = (255, 230, 90) if (charged or step >= GAUGE_STEPS) else (150, 140, 120)
    for p in bolt:
        img.putpixel(p, bc + (255,))
    for i in range(GAUGE_STEPS):
        x0 = 9 + i * 4
        if charged:
            top, body = (255, 244, 170), (255, 150, 40) if i % 2 == 0 else (255, 186, 60)
        elif i < step:
            top, body = (255, 236, 140), (240, 186, 40)
        else:
            top, body = (70, 64, 78), (38, 34, 44)
        d.rectangle([x0, 2, x0 + 2, 6], fill=body + (255,))
        d.line([x0, 2, x0 + 2, 2], fill=top + (255,))
    return img


def emblem_tile(icon: Image.Image, main: str, second: str) -> Image.Image:
    """Emblème du HUD : médaillon 18×18 aux couleurs de la classe, icône 3D au centre."""
    img = Image.new("RGBA", (18, 18))
    d = ImageDraw.Draw(img)
    c1, c2 = hexrgb(main), hexrgb(second)
    d.rounded_rectangle([0, 0, 17, 17], 4, fill=(20, 14, 22, 255))
    d.rounded_rectangle([1, 1, 16, 16], 3, fill=shade(c1, -40) + (255,))
    d.rounded_rectangle([1, 1, 16, 8], 3, fill=shade(c1, -15) + (255,))
    d.line([3, 16, 14, 16], fill=c2 + (255,))
    small = icon.resize((14, 14), Image.NEAREST)
    img.alpha_composite(small, (2, 2))
    return img


def selector_background(class_colors: list[tuple[str, str]]) -> Image.Image:
    """
    Fond du menu de sélection (coffre de 3 rangées, 176×168). Seule la partie haute (0..71) est
    dessinée : l'inventaire du joueur garde la texture vanilla. Cartes derrière les slots 11 à 15,
    cadran de l'horloge au slot 4, bandeau du titre.
    """
    img = Image.new("RGBA", (GUI_W, GUI_H))
    d = ImageDraw.Draw(img)
    # panneau
    d.rounded_rectangle([0, 0, GUI_W - 1, 74], 5, fill=(24, 18, 30, 255))
    d.rounded_rectangle([2, 2, GUI_W - 3, 72], 4, fill=(40, 30, 52, 255))
    for y in range(3, 72):
        f = y / 72
        d.line([3, y, GUI_W - 4, y], fill=(int(54 - 18 * f), int(38 - 12 * f), int(70 - 20 * f), 255))
    # rayons « écran de sélection »
    for i in range(-10, 30):
        x = i * 10
        d.line([x, 72, x + 40, 3], fill=(62, 46, 80, 255))
    # bandeau du titre
    d.rounded_rectangle([4, 3, GUI_W - 5, 15], 3, fill=(18, 12, 24, 255))
    d.line([6, 15, GUI_W - 7, 15], fill=(242, 192, 51, 255))
    # cadran de l'horloge (slot 4 : x 80, y 18)
    d.ellipse([77, 16, 98, 37], fill=(18, 12, 24, 255), outline=(242, 192, 51, 255))
    # cartes de classe (slots 11..15 : colonnes 2..6, rangée 1 -> x = 8 + col*18, y = 36)
    for i, (main, second) in enumerate(class_colors):
        col = 2 + i
        x = 8 + col * 18
        c1, c2 = hexrgb(main), hexrgb(second)
        d.rounded_rectangle([x - 1, 31, x + 16, 70], 3, fill=(14, 10, 18, 255))
        d.rounded_rectangle([x, 32, x + 15, 69], 2, fill=shade(c1, -55) + (255,))
        for yy in range(33, 69):
            f = (yy - 33) / 36
            d.line([x + 1, yy, x + 14, yy], fill=tuple(int(shade(c1, -20)[k] * (1 - f) + shade(c1, -75)[k] * f)
                                                    for k in range(3)) + (255,))
        d.rectangle([x, 35, x + 15, 50], fill=(14, 10, 18, 200))     # emplacement de l'icône
        d.line([x, 52, x + 15, 52], fill=c2 + (255,))
        for k in range(4):                                             # étoiles de difficulté (déco)
            d.point((x + 2 + k * 4, 57), fill=c2 + (255,))
        d.line([x + 1, 66, x + 14, 66], fill=c2 + (255,))
    return img


def tooltip_textures(main: str, second: str) -> tuple[Image.Image, Image.Image]:
    """Fond et cadre d'infobulle 100×100 (nine-slice, marge transparente de 9 px comme vanilla)."""
    c1, c2 = hexrgb(main), hexrgb(second)
    bg = Image.new("RGBA", (100, 100))
    d = ImageDraw.Draw(bg)
    d.rectangle([10, 9, 89, 90], fill=(16, 8, 20, 240))
    d.rectangle([9, 10, 90, 89], fill=(16, 8, 20, 240))
    frame = Image.new("RGBA", (100, 100))
    px = frame.load()
    top, bottom = shade(c2, 0), shade(c1, -10)
    for y in range(10, 90):
        f = (y - 10) / 79
        col = tuple(int(top[k] * (1 - f) + bottom[k] * f) for k in range(3)) + (255,)
        px[10, y] = col
        px[89, y] = col
    for x in range(10, 90):
        px[x, 10] = top + (255,)
        px[x, 89] = bottom + (255,)
    # ornements dans les coins (losanges qui débordent dans la marge)
    for cx, cy in ((10, 10), (89, 10), (10, 89), (89, 89)):
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                if abs(dx) + abs(dy) <= 2:
                    px[cx + dx, cy + dy] = (c2 if abs(dx) + abs(dy) < 2 else shade(c1, -30)) + (255,)
    return bg, frame


# ============================================================================================
#  Construction
# ============================================================================================

def item_def_model(ref: str) -> dict:
    return {"type": "minecraft:model", "model": ref}


def ultimate_item(mid: str) -> dict:
    """
    Ultime : en inventaire, l'icône + une jauge (custom_model_data[0] = charge 0..1), et l'icône
    animée une fois chargé ; en main, l'arme brille quand l'ultime est prêt.
    """
    base = item_def_model(f"{NS}:item/smash/{mid}")
    charged = item_def_model(f"{NS}:item/smash/{mid}_charged")

    def gui(step):
        if step >= GAUGE_STEPS:
            return {"type": "minecraft:composite", "models": [charged, item_def_model(f"{NS}:item/smash/jauge_pleine")]}
        return {"type": "minecraft:composite", "models": [base, item_def_model(f"{NS}:item/smash/jauge_{step}")]}

    in_gui = {
        "type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
        "entries": [{"threshold": s / GAUGE_STEPS - 1e-4, "model": gui(s)} for s in range(1, GAUGE_STEPS + 1)],
        "fallback": gui(0),
    }
    in_world = {
        "type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
        "entries": [{"threshold": 1.0 - 1e-4, "model": charged}], "fallback": base,
    }
    return {"model": {"type": "minecraft:select", "property": "minecraft:display_context",
                      "cases": [{"when": "gui", "model": in_gui}], "fallback": in_world}}


def spell_item(mid: str) -> dict:
    """
    Sort : en inventaire, l'icône, avec un éclat lumineux par-dessus quand le plugin lève
    custom_model_data.flags[0] (pendant quelques ticks, à la fin de la recharge).
    """
    base = item_def_model(f"{NS}:item/smash/{mid}")
    flash = {"type": "minecraft:composite", "models": [base, item_def_model(f"{NS}:item/smash/eclat_pret")]}
    in_gui = {"type": "minecraft:condition", "property": "minecraft:custom_model_data", "index": 0,
              "on_true": flash, "on_false": base}
    return {"model": {"type": "minecraft:select", "property": "minecraft:display_context",
                      "cases": [{"when": "gui", "model": in_gui}], "fallback": base}}


PALETTE_COLORS = [((232, 52, 58), (130, 16, 24)), ((246, 246, 250), (150, 156, 176)), ((62, 196, 84), (18, 96, 36))]


def palette_texture(used: int) -> Image.Image:
    """Pastilles de la palette du Pinceau (32×32, en bas de la case) : rouge, blanc, vert ; les
    `used` premières sont vides (charges déjà tirées)."""
    img = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(img)
    for i, (fill, edge) in enumerate(PALETTE_COLORS):
        x = 2 + i * 9
        y = 23
        if i < used:
            d.ellipse([x, y, x + 7, y + 7], fill=(30, 26, 36, 200), outline=(90, 86, 100, 255))
        else:
            d.ellipse([x - 1, y - 1, x + 8, y + 8], fill=(20, 16, 24, 255))
            d.ellipse([x, y, x + 7, y + 7], fill=fill + (255,), outline=edge + (255,))
            d.point((x + 2, y + 2), fill=(255, 255, 255, 255))
            d.point((x + 3, y + 2), fill=(255, 255, 255, 200))
    return img


def palette_model(used: int) -> dict:
    """Plan des pastilles au premier plan de la case, invisible hors inventaire (comme l'éclat)."""
    m = ready_flash_model()
    tex = f"{NS}:item/smash/palette_{used}"
    m["textures"] = {"skin": tex, "particle": tex}
    m["elements"] = [{"from": [0, 0, 16], "to": [16, 16, 16.01],
                      "faces": {"south": {"uv": [0, 0, 16, 16], "texture": "#skin"}}}]
    m["display"]["gui"] = {"rotation": [0, 0, 0], "translation": [0, 0, 25], "scale": [1, 1, 1]}
    return m


def palette_item(mid: str) -> dict:
    """
    Pinceau : l'icône, les pastilles des charges restantes (custom_model_data.floats[0] = charges
    tirées, 0 par défaut = palette pleine) et l'éclat « prêt » (flags[0]) quand la palette revient.
    """
    base = item_def_model(f"{NS}:item/smash/{mid}")
    pal = {"type": "minecraft:range_dispatch", "property": "minecraft:custom_model_data", "index": 0,
           "entries": [{"threshold": u - 0.5, "model": item_def_model(f"{NS}:item/smash/palette_{u}")}
                       for u in (1, 2, 3)],
           "fallback": item_def_model(f"{NS}:item/smash/palette_0")}
    flash = {"type": "minecraft:composite", "models": [base, item_def_model(f"{NS}:item/smash/eclat_pret"), pal]}
    plain = {"type": "minecraft:composite", "models": [base, pal]}
    in_gui = {"type": "minecraft:condition", "property": "minecraft:custom_model_data", "index": 0,
              "on_true": flash, "on_false": plain}
    return {"model": {"type": "minecraft:select", "property": "minecraft:display_context",
                      "cases": [{"when": "gui", "model": in_gui}], "fallback": base}}


def ready_flash_texture() -> Image.Image:
    """Éclat « sort prêt » : anneau et étoile à 4 branches, 4 images (s'ouvre puis scintille)."""
    S2 = 32
    frames = 4
    img = Image.new("RGBA", (S2, S2 * frames))
    px = img.load()
    c = (S2 - 1) / 2
    for f in range(frames):
        oy = f * S2
        ring_r = 9 + f * 2.2
        arm = 9 + (3 if f % 2 == 0 else 6)
        for y in range(S2):
            for x in range(S2):
                dx, dy = x - c, y - c
                d = math.hypot(dx, dy)
                a = 0
                col = (255, 255, 255)
                # anneau qui s'ouvre
                if abs(d - ring_r) < 1.0:
                    a = 230 - f * 40
                    col = (255, 244, 190)
                # étoile : branches fines horizontales et verticales
                for ax, ay in ((dx, dy), (dy, dx)):
                    if abs(ay) <= 0.6 and abs(ax) <= arm:
                        aa = int(255 * (1 - abs(ax) / arm) ** 0.7)
                        if aa > a:
                            a, col = aa, (255, 255, 255)
                if d < 2.2:
                    a, col = 255, (255, 255, 255)
                if a > 0:
                    px[x, oy + y] = col + (a,)
    return img


def ready_flash_model() -> dict:
    """Plan lumineux au premier plan de la case (comme la jauge), invisible hors inventaire."""
    hidden = {"scale": [0, 0, 0]}
    tex = f"{NS}:item/smash/eclat_pret"
    return {"textures": {"skin": tex, "particle": tex}, "gui_light": "front",
            "elements": [{"from": [-2, -2, 16], "to": [18, 18, 16.01], "light_emission": 15,
                          "faces": {"south": {"uv": [0, 0, 16, 16], "texture": "#skin"}}}],
            "display": {"gui": {"rotation": [0, 0, 0], "translation": [0, 0, 26], "scale": [1, 1, 1]},
                        "thirdperson_righthand": hidden, "thirdperson_lefthand": hidden,
                        "firstperson_righthand": hidden, "firstperson_lefthand": hidden,
                        "ground": hidden, "fixed": hidden, "head": hidden}}


TURN_GROUPS = 3          # une rotation complète toutes les 3 secondes
TURN_FRAMES = TURN_GROUPS * 10   # 10 images par seconde (dixièmes de seconde de l'horloge locale)


def turntable_displays(cubes, kind: str) -> list[dict]:
    """
    Vues « gui » d'un modèle qui tourne sur lui-même (présentoir du menu de sélection) : même
    échelle pour toutes les images (la plus petite), centrage propre à chaque image.
    """
    tilt = -38 if kind == "weapon" else 0
    rots = [(16, 360 * i / TURN_FRAMES, tilt) for i in range(TURN_FRAMES)]
    scale = min(fit(cubes, r, 15)["scale"][0] for r in rots)
    out = []
    for r in rots:
        m = euler(*r)
        pts = [mat_vec(m, [p[i] - 8 for i in range(3)]) for p in all_corners(cubes)]
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        t = [max(-80, min(80, -(lo[i] + hi[i]) / 2 * scale)) for i in range(3)]
        out.append({"rotation": r4(r), "translation": r4(t), "scale": r4([scale] * 3)})
    return out


def turntable_item(mid: str) -> dict:
    """
    Icône de classe du menu : en inventaire, le modèle tourne (horloge locale du client :
    secondes modulo 3, puis dixièmes de seconde → 30 images) ; ailleurs, le modèle normal.
    """
    def frame(i):
        return item_def_model(f"{NS}:item/smash/icone/{mid}_{i}")

    groups = []
    for g in range(TURN_GROUPS):
        inner = {"type": "minecraft:select", "property": "minecraft:local_time", "pattern": "S",
                 "cases": [{"when": str(d), "model": frame(g * 10 + d)} for d in range(10)],
                 "fallback": frame(g * 10)}
        groups.append({"when": [str(sec) for sec in range(60) if sec % TURN_GROUPS == g], "model": inner})
    turning = {"type": "minecraft:select", "property": "minecraft:local_time", "pattern": "s",
               "cases": groups, "fallback": frame(0)}
    base = item_def_model(f"{NS}:item/smash/{mid}")
    return {"model": {"type": "minecraft:select", "property": "minecraft:display_context",
                      "cases": [{"when": "gui", "model": turning}], "fallback": base}}


def gauge_texture(charged: bool) -> Image.Image:
    """Texture 16×16 de la jauge : fond (rangées 0..3), remplissage (rangées 4..11)."""
    img = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 15, 3], fill=(24, 20, 28, 255))
    body = (255, 150, 40, 255) if charged else (255, 210, 63, 255)
    top = (255, 236, 150, 255) if charged else (255, 244, 170, 255)
    d.rectangle([0, 4, 15, 11], fill=body)
    d.rectangle([0, 4, 15, 6], fill=top)
    return img


def gauge_model(step: int | None) -> dict:
    """Jauge plate au bas de la case d'inventaire (affichage gui = coordonnées de la case)."""
    els = [{"from": [1, 0.5, 15], "to": [15, 3, 16],
            "faces": {"south": {"uv": [0, 0, 16, 4], "texture": "#skin"}}}]
    full = step is None
    n = GAUGE_STEPS if full else step
    if n > 0:
        x_end = 1.5 + 13 * n / GAUGE_STEPS
        els.append({"from": [1.5, 1, 16], "to": [round(x_end, 3), 2.5, 16.5], "light_emission": 15,
                    "faces": {"south": {"uv": [0, 4, 16, 12], "texture": "#skin"}}})
    tex = f"{NS}:item/smash/jauge_chargee" if full else f"{NS}:item/smash/jauge"
    hidden = {"scale": [0, 0, 0]}
    return {"textures": {"skin": tex, "particle": tex}, "elements": els, "gui_light": "front",
            "display": {"gui": {"rotation": [0, 0, 0], "translation": [0, 0, 24], "scale": [1, 1, 1]},
                        "thirdperson_righthand": hidden, "thirdperson_lefthand": hidden,
                        "firstperson_righthand": hidden, "firstperson_lefthand": hidden,
                        "ground": hidden, "fixed": hidden, "head": hidden}}


def build(pack: Path, reset_models: bool = False) -> list[str]:
    tex_dir = pack / "assets" / NS / "textures"
    models_dir = pack / "assets" / NS / "models" / "item" / "smash"
    items_dir = pack / "assets" / NS / "items" / "smash"
    font_dir = pack / "assets" / NS / "font"
    smash_tex = tex_dir / "item" / "smash"
    smash_tex.mkdir(parents=True, exist_ok=True)
    ids = []
    # anciens fichiers de la palette commune (remplacée par une texture par modèle)
    for old in ("atlas.png", "atlas_charged.png", "atlas_charged.png.mcmeta"):
        (smash_tex / old).unlink(missing_ok=True)

    gauge_texture(False).save(smash_tex / "jauge.png")
    gauge_texture(True).save(smash_tex / "jauge_chargee.png")

    # ---- Modèles 3D (Blockbench -> Java), une texture peinte par modèle
    loaded = {}
    for mid, spec in sm.MODELS.items():
        bb = bb_path(mid)
        if reset_models or not bb.exists():
            write_bbmodel(mid, spec, display_for(spec, spec["cubes"]))
        model = load_bbmodel(bb)
        loaded[mid] = model
        tex_file = smash_tex / f"{mid}.png"
        tex_file.parent.mkdir(parents=True, exist_ok=True)
        model["texture"].save(tex_file)
        write_json(models_dir / f"{mid}.json", java_model(model, f"{NS}:item/smash/{mid}"))
        if spec.get("ultimate"):
            paint.charged_frames(model["texture"], glow_rects(model), CHARGED_FRAMES) \
                .save(smash_tex / f"{mid}_charged.png")
            write_json(smash_tex / f"{mid}_charged.png.mcmeta",
                       {"animation": {"frametime": 2, "interpolate": True}})
            write_json(models_dir / f"{mid}_charged.json",
                       {"parent": f"{NS}:item/smash/{mid}",
                        "textures": {"skin": f"{NS}:item/smash/{mid}_charged",
                                     "particle": f"{NS}:item/smash/{mid}_charged"}})
            write_json(items_dir / f"{mid}.json", ultimate_item(mid))
        elif mid == "peintre/pinceau":
            write_json(items_dir / f"{mid}.json", palette_item(mid))
        elif spec.get("kind") in ("weapon", "object") and mid != "selecteur":
            write_json(items_dir / f"{mid}.json", spell_item(mid))
        else:
            write_json(items_dir / f"{mid}.json", {"model": item_def_model(f"{NS}:item/smash/{mid}")})
        ids.append(f"{NS}:smash/{mid}")
    # ---- Icônes tournantes du menu de sélection (une par classe)
    for cls, (mid, _, _) in sm.CLASSES.items():
        kind = sm.MODELS[mid].get("kind", "object")
        for i, disp in enumerate(turntable_displays(loaded[mid]["cubes"], kind)):
            write_json(models_dir / "icone" / f"{mid}_{i}.json",
                       {"parent": f"{NS}:item/smash/{mid}", "display": {"gui": disp}})
        write_json(items_dir / "icone" / f"{cls}.json", turntable_item(mid))
        ids.append(f"{NS}:smash/icone/{cls}")
    for used in range(4):
        palette_texture(used).save(smash_tex / f"palette_{used}.png")
        write_json(models_dir / f"palette_{used}.json", palette_model(used))
    ready_flash_texture().save(smash_tex / "eclat_pret.png")
    write_json(smash_tex / "eclat_pret.png.mcmeta", {"animation": {"frametime": 1}})
    write_json(models_dir / "eclat_pret.json", ready_flash_model())
    for step in range(GAUGE_STEPS):
        write_json(models_dir / f"jauge_{step}.json", gauge_model(step))
    write_json(models_dir / "jauge_pleine.json", gauge_model(None))

    # ---- HUD de combat
    hud_tex = tex_dir / "font" / "smash"
    hud_tex.mkdir(parents=True, exist_ok=True)
    providers = [{"type": "space", "advances": {chr(k): v for k, v in SPACES.items()}}]
    for i, (cls, (mid, main, second)) in enumerate(sm.CLASSES.items()):
        model = loaded[mid]
        icon = harden(render_model(model, model["display"].get("gui", {}).get("rotation", [0, 0, 0]), 14, 8))
        emblem_tile(icon, main, second).save(hud_tex / f"emblem_{cls}.png")
        providers.append({"type": "bitmap", "file": f"{NS}:font/smash/emblem_{cls}.png",
                          "height": 18, "ascent": 13, "chars": [chr(HUD_EMBLEM + i)]})
    strip = Image.new("RGBA", (12 * 11, 16))
    for i, ch in enumerate("0123456789%"):
        strip.paste(glyph_digit(DIGITS[ch]), (i * 12, 0))
    strip.save(hud_tex / "digits.png")
    providers.append({"type": "bitmap", "file": f"{NS}:font/smash/digits.png", "height": 16, "ascent": 12,
                      "chars": ["".join(chr(HUD_DIGIT + i) for i in range(11))]})
    # même planche, affichée plus grande (le client met le glyphe à l'échelle de « height »)
    providers.append({"type": "bitmap", "file": f"{NS}:font/smash/digits.png", "height": 21, "ascent": 14,
                      "chars": ["".join(chr(HUD_DIGIT_BIG + i) for i in range(11))]})
    glyph_heart(True).save(hud_tex / "heart_full.png")
    glyph_heart(False).save(hud_tex / "heart_empty.png")
    providers.append({"type": "bitmap", "file": f"{NS}:font/smash/heart_full.png", "height": 9, "ascent": 7,
                      "chars": [chr(HUD_HEART_FULL)]})
    providers.append({"type": "bitmap", "file": f"{NS}:font/smash/heart_empty.png", "height": 9, "ascent": 7,
                      "chars": [chr(HUD_HEART_EMPTY)]})
    ult = Image.new("RGBA", (52, 9 * (GAUGE_STEPS + 2)))
    for s in range(GAUGE_STEPS + 1):
        ult.paste(glyph_ult(s, False), (0, s * 9))
    ult.paste(glyph_ult(GAUGE_STEPS, True), (0, (GAUGE_STEPS + 1) * 9))
    ult.save(hud_tex / "ultimate.png")
    providers.append({"type": "bitmap", "file": f"{NS}:font/smash/ultimate.png", "height": 9, "ascent": 7,
                      "chars": [chr(HUD_ULT + s) for s in range(GAUGE_STEPS + 2)]})
    write_json(font_dir / "smash_hud.json", {"providers": providers})

    # ---- % sous le nom des joueurs
    tag_glyphs = {ch: glyph_tag(DIGITS[ch], 3, 3) for ch in "0123456789"}
    tag_glyphs["%"] = glyph_tag(DIGITS["%"], 2, 3)
    tag_providers = [{"type": "space", "advances": {chr(TAG_BACK_SPACE): -4, chr(TAG_KERN): -1}}]
    for i, ch in enumerate("0123456789%"):
        tag_glyphs[ch].save(hud_tex / f"tag_{i}.png")
        tag_providers.append({"type": "bitmap", "file": f"{NS}:font/smash/tag_{i}.png",
                              "height": TAG_HEIGHT, "ascent": TAG_ASCENT, "chars": [chr(TAG_DIGIT + i)]})
    write_json(font_dir / "smash_tag.json", {"providers": tag_providers})
    tag_preview(tag_glyphs, TOOLS / "previews" / "smash_pourcentages.png")

    # ---- Menu de sélection
    selector_background([(m, s) for _, m, s in sm.CLASSES.values()]).save(hud_tex / "selector.png")
    # menu de 6 rangées : grandes cartes de classe, image à double résolution en 4 tuiles
    menu_img = menu.background(loaded, render_model, harden)
    for i, tile in enumerate(menu.tiles(menu_img)):
        tile.save(hud_tex / f"menu_{i}.png")
    advances = {chr(GUI_SHIFT_BACK): -(GUI_W + 1 - 8)}
    advances.update({chr(k): v for k, v in menu.SPACE_ADVANCES.items()})   # 0xF000 = -8 (commun)
    write_json(font_dir / "smash_gui.json", {"providers": [
        {"type": "space", "advances": advances},
        {"type": "bitmap", "file": f"{NS}:font/smash/selector.png", "height": GUI_H, "ascent": 13,
         "chars": [chr(GUI_BG)]},
        *menu.font_providers(NS),
    ]})
    # cases des cartes : item invisible (infobulle seule) et pastille de la classe choisie
    write_json(items_dir / "menu" / "vide.json", {"model": {"type": "minecraft:empty"}})
    badge = menu.chosen_badge()
    (smash_tex / "menu").mkdir(parents=True, exist_ok=True)
    badge.save(smash_tex / "menu" / "choisi.png")
    write_json(models_dir / "menu" / "choisi.json",
               {"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/smash/menu/choisi"}})
    write_json(items_dir / "menu" / "choisi.json", {"model": item_def_model(f"{NS}:item/smash/menu/choisi")})
    ids += [f"{NS}:smash/menu/vide", f"{NS}:smash/menu/choisi"]
    menu.preview(menu_img, badge, TOOLS / "previews" / "menu_classes.png")

    # ---- Infobulles
    tip_dir = tex_dir / "gui" / "sprites" / "tooltip"
    tip_dir.mkdir(parents=True, exist_ok=True)
    nine = {"gui": {"scaling": {"type": "nine_slice", "width": 100, "height": 100, "border": 12}}}
    for cls, (_, main, second) in list(sm.CLASSES.items()) + [("commun", ("", "#f2c033", "#fff1a8"))]:
        bg, frame = tooltip_textures(main, second)
        bg.save(tip_dir / f"smash_{cls}_background.png")
        frame.save(tip_dir / f"smash_{cls}_frame.png")
        write_json(tip_dir / f"smash_{cls}_background.png.mcmeta", nine)
        write_json(tip_dir / f"smash_{cls}_frame.png.mcmeta", nine)

    preview(loaded, TOOLS / "smash_preview.png")
    class_sheets(loaded, TOOLS / "previews")
    return ids


def preview(loaded: dict, out: Path) -> None:
    """Planche de contrôle : chaque modèle vu comme dans l'inventaire et de face."""
    names = list(loaded)
    cell, cols = 160, 3
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGBA", (cell * 2 * cols, (cell + 4) * rows), (48, 44, 56, 255))
    d = ImageDraw.Draw(sheet)
    for i, mid in enumerate(names):
        model = loaded[mid]
        x, y = (i % cols) * cell * 2, (i // cols) * (cell + 4)
        rot = model["display"].get("gui", {}).get("rotation", [0, 0, 0])
        sheet.alpha_composite(render_model(model, rot, cell - 16), (x + 6, y + 2))
        sheet.alpha_composite(render_model(model, (0, 0, 0), cell - 16), (x + cell + 6, y + 2))
        d.text((x + 6, y + cell - 12), mid, fill=(255, 255, 255, 255))
    sheet.save(out)


def class_sheets(loaded: dict, out_dir: Path, size=240) -> list[Path]:
    """Une planche par classe (et une commune) : chaque modèle en vue inventaire, de face, de dos."""
    groups: dict[str, list[str]] = {}
    for mid in loaded:
        groups.setdefault(mid.split("/")[0] if "/" in mid else "commun", []).append(mid)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for group, mids in groups.items():
        sheet = Image.new("RGBA", (size * 3, (size + 18) * len(mids)), (40, 36, 48, 255))
        d = ImageDraw.Draw(sheet)
        for row, mid in enumerate(mids):
            model = loaded[mid]
            y = row * (size + 18)
            d.text((8, y + 4), mid, fill=(255, 230, 150, 255))
            rot = model["display"].get("gui", {}).get("rotation", [0, 0, 0])
            for i, r in enumerate((rot, (0, 0, 0), (15, 160, 0))):
                sheet.alpha_composite(render_model(model, r, size - 12, 3), (i * size + 6, y + 18))
        path = out_dir / f"{group}.png"
        sheet.save(path)
        paths.append(path)
    return paths


def preview_one(model: dict, out: Path, size=300) -> None:
    """Image d'un modèle : vue inventaire, de face, de trois quarts arrière."""
    sheet = Image.new("RGBA", (size * 3, size), (48, 44, 56, 255))
    rot = model["display"].get("gui", {}).get("rotation", [0, 0, 0])
    for i, r in enumerate((rot, (0, 0, 0), (20, 150, 0))):
        sheet.alpha_composite(render_model(model, r, size - 10, 3), (i * size + 5, 5))
    sheet.save(out)


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ids = build(ROOT / "resourcepack", reset_models="--reset-models" in sys.argv)
    print(f"{len(ids)} modèles Smash :", *ids, sep="\n  ")
    return 0


if __name__ == "__main__":
    sys.exit(main())
