"""
Effets des sorts écrits directement en modèles Java (textures dessinées, translucides et/ou
animées), à côté des modèles en cubes peints de models.py :

  fx/protego_maxima     dôme doré translucide (octogones empilés), motif d'alvéoles
  fx/episkey            cercle runique au sol (2×2 blocs), qui tourne (texture animée)
  fx/umbra_porta        portail : cadre ovale (models.py) + voile d'ombre en spirale animée
  fx/ventus             tornade translucide, rayures de vent qui défilent

Tous les modèles sont posés par le plugin avec des ItemDisplay (contexte « none » : aucune
transformation du modèle) ; 16 unités = 1 bloc avant la mise à l'échelle de l'entité.
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

import icons as I
import paint

NS = "skydefender"
FRAMES = 8
TAN = math.tan(math.radians(22.5))


def write_json(path: Path, data) -> None:
    import json
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def rgba(h, a=255):
    return I.hexrgb(h) + (a,)


# ============================================================================================
#  Géométrie
# ============================================================================================

def el(f, t, rot=None, faces=("north", "east", "south", "west", "up", "down"), uv=(0, 0, 16, 16)):
    """Élément Java : cube f..t, toutes les faces sur la même zone de texture."""
    e = {"from": [round(v, 4) for v in f], "to": [round(v, 4) for v in t],
         "faces": {d: {"uv": list(uv), "texture": "#tex"} for d in faces}}
    if rot:
        axis, angle, origin = rot
        e["rotation"] = {"angle": angle, "axis": axis, "origin": [round(v, 4) for v in origin]}
    return e


def octagon_ring(r: float, y0: float, y1: float, t: float, cx=8.0, cz=8.0) -> list[dict]:
    """Paroi octogonale verticale (apothème r, épaisseur t) : 4 murs droits + 4 tournés de 45°."""
    s = 2 * r * TAN + 0.25
    walls = [
        ((cx - s / 2, y0, cz - r), (cx + s / 2, y1, cz - r + t)),
        ((cx - s / 2, y0, cz + r - t), (cx + s / 2, y1, cz + r)),
        ((cx - r, y0, cz - s / 2), (cx - r + t, y1, cz + s / 2)),
        ((cx + r - t, y0, cz - s / 2), (cx + r, y1, cz + s / 2)),
    ]
    out = [el(f, to) for f, to in walls]
    out += [el(f, to, rot=("y", 45, (cx, y0, cz))) for f, to in walls]
    return out


def model(tex: str, elements: list[dict]) -> dict:
    return {"textures": {"tex": tex, "particle": tex}, "elements": elements}


# ============================================================================================
#  Textures
# ============================================================================================

def dome_texture() -> Image.Image:
    """32×32 : voile doré translucide, alvéoles hexagonales plus opaques, quelques étincelles."""
    S = 32
    img = Image.new("RGBA", (S, S), rgba(I.GOLD2, 95))
    d = ImageDraw.Draw(img)
    hx = 8
    for row in range(-1, 6):
        for col in range(-1, 5):
            cx = col * hx * 1.5 * 1.33 + (row % 2) * hx
            cy = row * hx * 0.87 * 0.75 * 2
            pts = [(cx + 5 * math.cos(math.radians(60 * k)), cy + 5 * math.sin(math.radians(60 * k))) for k in range(7)]
            d.line(pts, fill=rgba(I.GOLD3, 190), width=1)
    for (x, y) in ((5, 7), (21, 4), (14, 20), (27, 25), (3, 28)):
        img.putpixel((x, y), rgba(I.WHITE, 230))
    return img


def episkey_frame(angle: float) -> Image.Image:
    """64×64 : cercle runique de soin (rose et or), runes tournées d'`angle` degrés."""
    c = I.Canvas(64)
    c.circle(32, 32, 31, I.PINK0)
    c.circle(32, 32, 29.6, (0, 0, 0, 0))
    c.circle(32, 32, 28.4, I.PINK1)
    c.circle(32, 32, 27.2, (0, 0, 0, 0))
    c.circle(32, 32, 19, I.GOLD1)
    c.circle(32, 32, 18, (0, 0, 0, 0))
    # runes sur l'anneau, tournées avec le cercle
    for k in range(12):
        a = math.radians(angle + k * 30)
        x, y = 32 + 23.3 * math.cos(a), 32 + 23.3 * math.sin(a)
        if k % 3 == 0:
            c.star(x, y, 3.2, 1.0, I.PINK2, points=4, rot=math.degrees(a))
        elif k % 3 == 1:
            c.line([(x - 1.8 * math.sin(a), y + 1.8 * math.cos(a)), (x + 1.8 * math.sin(a), y - 1.8 * math.cos(a))], 1.2, I.GOLD2)
            c.circle(x + 1.4 * math.cos(a), y + 1.4 * math.sin(a), 0.9, I.GOLD2)
        else:
            c.circle(x, y, 1.5, I.PINK1)
    # croix de soin au centre (fixe) et rayons qui tournent en sens inverse
    for k in range(6):
        a = math.radians(-angle * 1.5 + k * 60)
        c.line([(32 + 8 * math.cos(a), 32 + 8 * math.sin(a)), (32 + 16 * math.cos(a), 32 + 16 * math.sin(a))], 1.1, I.PINK1)
    c.rect(29, 24, 35, 40, I.PINK1)
    c.rect(24, 29, 40, 35, I.PINK1)
    c.rect(30, 25, 34, 39, I.PINK2)
    c.rect(25, 30, 39, 34, I.PINK2)
    img = c.reduce(outline=None)
    # légère transparence du voile intérieur
    px = img.load()
    for y in range(64):
        for x in range(64):
            if px[x, y][3] == 0 and math.hypot(x - 31.5, y - 31.5) < 27:
                px[x, y] = rgba(I.PINK2, 45)
    return img


def portus_frame(angle: float) -> Image.Image:
    """64×64 : cercle d'arrivée de Portus Instantum (bleu glacé, étoile à quatre branches, runes)."""
    c = I.Canvas(64)
    c.circle(32, 32, 31, I.ICE0)
    c.circle(32, 32, 29.6, (0, 0, 0, 0))
    c.circle(32, 32, 28.2, I.ICE1)
    c.circle(32, 32, 27.0, (0, 0, 0, 0))
    for k in range(8):
        a = math.radians(angle + k * 45)
        x, y = 32 + 23.5 * math.cos(a), 32 + 23.5 * math.sin(a)
        if k % 2:
            c.circle(x, y, 1.5, I.ICE2)
        else:
            c.star(x, y, 3.0, 0.9, I.WHITE, points=4, rot=math.degrees(a))
    c.circle(32, 32, 14, I.NIGHT3)
    c.circle(32, 32, 13, (0, 0, 0, 0))
    c.star(32, 32, 12, 3.2, I.ICE1, points=4, rot=-angle * 2)
    c.star(32, 32, 8, 2.4, I.ICE2, points=4, rot=-angle * 2 + 45)
    c.star(32, 32, 5, 1.6, I.WHITE, points=4, rot=-angle * 2)
    img = c.reduce(outline=None)
    px = img.load()
    for y in range(64):
        for x in range(64):
            if px[x, y][3] == 0 and math.hypot(x - 31.5, y - 31.5) < 27:
                px[x, y] = rgba(I.NIGHT4, 40)
    return img


def beam_frame(shift: int) -> Image.Image:
    """32×32 : voile violet translucide du rayon d'Accio, chevrons qui descendent (vers le lanceur)."""
    S = 32
    img = Image.new("RGBA", (S, S), rgba(I.SHADOW1, 70))
    px = img.load()
    for k in range(4):
        y0 = (k * 8 + shift) % S
        for x in range(S):
            dy = abs(x - 15.5) // 4
            for t in range(2):
                y = int((y0 - dy + t) % S)
                px[x, y] = rgba(I.SHADOW2 if t == 0 else I.PINK2, 200 if t == 0 else 150)
    return img


def swirl_frame(angle: float) -> Image.Image:
    """32×64 : voile d'ombre du portail (ovale), bras de spirale violets qui tournent."""
    c = I.Canvas(64)
    c.circle(32, 32, 31.5, I.SHADOW0)
    for arm in range(3):
        pts = []
        for i in range(30):
            r = 2 + i * 0.95
            a = math.radians(angle + arm * 120 + i * 13)
            pts.append((32 + r * math.cos(a), 32 + r * math.sin(a)))
        c.line(pts, 2.2, I.SHADOW1)
        c.line(pts[:14], 1.0, I.SHADOW2)
    c.circle(32, 32, 3.2, I.PINK2)
    c.circle(32, 32, 1.6, I.WHITE)
    img = c.reduce(outline=None).resize((32, 64), Image.NEAREST)
    px = img.load()
    for y in range(64):
        for x in range(32):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (r, g, b, 235)
    return img


def wind_frame(shift: int) -> Image.Image:
    """32×32 : rayures de vent translucides qui défilent de `shift` px vers la gauche."""
    S = 32
    img = Image.new("RGBA", (S, S), rgba(I.WIND1, 85))
    px = img.load()
    streaks = [(2, 14, I.WHITE, 200), (6, 10, I.STONE3, 180), (10, 20, I.WHITE, 190), (14, 9, I.WIND1, 210),
               (18, 16, I.STONE3, 190), (22, 12, I.WHITE, 200), (26, 18, I.STONE3, 180), (30, 8, I.WHITE, 170)]
    for (y, length, col, a) in streaks:
        x0 = (y * 7 + shift) % S
        for k in range(length):
            x = (x0 + k) % S
            fade_a = int(a * (0.4 + 0.6 * k / length))
            px[x, y] = rgba(col, fade_a)
            px[x, (y + 1) % S] = rgba(col, fade_a * 2 // 3)
    return img


def strip(frames: list[Image.Image]) -> Image.Image:
    w, h = frames[0].size
    out = Image.new("RGBA", (w, h * len(frames)))
    for i, f in enumerate(frames):
        out.paste(f, (0, i * h))
    return out


# ============================================================================================
#  Modèles
# ============================================================================================

def dome_elements() -> list[dict]:
    R = 15.0
    out = []
    edges = [0, 10, 20, 30, 40, 50, 60, 70, 78]
    for a0, a1 in zip(edges, edges[1:]):
        y0, y1 = R * math.sin(math.radians(a0)), R * math.sin(math.radians(a1))
        r = R * math.cos(math.radians((a0 + a1) / 2))
        out += octagon_ring(r, y0, y1 + 0.05, 0.4)
    y = R * math.sin(math.radians(78))
    rc = R * math.cos(math.radians(84)) + 0.9
    out.append(el((8 - rc, y, 8 - rc), (8 + rc, y + 0.4, 8 + rc)))
    out.append(el((8 - rc, y, 8 - rc), (8 + rc, y + 0.4, 8 + rc), rot=("y", 45, (8, y, 8))))
    return out


def tornado_elements() -> list[dict]:
    out = []
    n = 8
    for i in range(n):
        y0, y1 = i * 4.0, min(32.0, i * 4.0 + 4.05)
        r = 2.4 + 9.0 * (i / (n - 1)) ** 1.3
        cx = 8 + 1.6 * math.sin(i * 0.9)
        out += octagon_ring(r, y0, y1, 0.5, cx=cx, cz=8)
    return out


def circle_elements() -> list[dict]:
    return [el((-8, 0.05, -8), (24, 0.15, 24), faces=("up", "down"))]


def swirl_elements() -> list[dict]:
    # dans le cadre ovale (models.portal_frame_cubes : centre (8, 14), demi-axes 9 × 15)
    return [el((-0.4, -0.6, 7.9), (16.4, 28.6, 8.1), faces=("north", "south"))]


def beam_elements() -> list[dict]:
    """Tube octogonal vertical (y de 0 à 32, rayon 2,5) : le plugin l'oriente vers la cible."""
    out = []
    for i in range(4):
        out += octagon_ring(2.5, i * 8.0, i * 8.0 + 8.0, 0.4)
    return out


EFFECTS = {
    # id : (texture (image ou liste d'images animées), éléments)
    "fx/protego_maxima": (lambda: dome_texture(), dome_elements),
    "fx/episkey": (lambda: [episkey_frame(k * 360 / FRAMES / 3) for k in range(FRAMES)], circle_elements),
    "fx/umbra_porta_voile": (lambda: [swirl_frame(k * 360 / FRAMES) for k in range(FRAMES)], swirl_elements),
    "fx/ventus": (lambda: [wind_frame(k * 32 // FRAMES) for k in range(FRAMES)], tornado_elements),
    "fx/portus_instantum": (lambda: [portus_frame(k * 90 / FRAMES) for k in range(FRAMES)], circle_elements),
    "fx/accio": (lambda: [beam_frame(-k * 8 // 2) for k in range(FRAMES)], beam_elements),
}


def build(pack: Path, previews: Path | None = None) -> list[str]:
    """Écrit textures (+ .mcmeta des animées) et modèles ; retourne les ids de modèles écrits."""
    done = []
    for mid, (tex_fn, el_fn) in EFFECTS.items():
        tex = tex_fn()
        tex_path = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
        tex_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(tex, list):
            strip(tex).save(tex_path)
            write_json(tex_path.with_suffix(".png.mcmeta"), {"animation": {"frametime": 2, "interpolate": False}})
            frame0 = tex[0]
        else:
            tex.save(tex_path)
            frame0 = tex
        elements = el_fn()
        write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json", model(f"{NS}:item/{mid}", elements))
        if previews is not None:
            preview(mid, frame0, elements, previews / f"{mid}.png")
        done.append(mid)
    return done


def to_cubes(elements: list[dict], tex: Image.Image):
    """Éléments Java -> cubes et UV (pixels) pour le rendu logiciel de paint.render."""
    cubes, uvs = [], []
    w, h = tex.size
    for e in elements:
        rot = None
        if "rotation" in e:
            r = e["rotation"]
            rot = (r["axis"], r["angle"], r["origin"])
        cubes.append({"from": e["from"], "to": e["to"], "rot": rot, "mat": "night", "light": 0})
        uvs.append({d: [f["uv"][0] * w / 16, f["uv"][1] * h / 16, f["uv"][2] * w / 16, f["uv"][3] * h / 16]
                    for d, f in e["faces"].items()})
    return cubes, uvs


def preview(mid: str, tex: Image.Image, elements: list[dict], out: Path) -> None:
    from PIL import ImageFont
    cubes, uvs = to_cubes(elements, tex)
    views = [("trois-quarts", (25, 35, 0)), ("dessus", (80, 0, 0)), ("profil", (0, 0, 0))]
    S = 320
    sheet = Image.new("RGBA", (S * 3, S + 30), (32, 34, 48, 255))
    font = ImageFont.truetype("arial.ttf", 16)
    d = ImageDraw.Draw(sheet)
    for i, (label, rot) in enumerate(views):
        img = paint.render(cubes, tex, uvs, rot, S - 20, light=True)
        sheet.alpha_composite(img, (i * S + 10, 10))
        d.text((i * S + S // 2, S + 12), label, fill=(220, 220, 230), font=font, anchor="mm")
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
