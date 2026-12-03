#!/usr/bin/env python3
"""
Reliques de la Mort (session reliques) :

  relic/elder_wand            Baguette de Sureau : bois gris pâle et noueux, nœuds en chapelet le long du fût,
                              pommeau à l'ancienne. Tenue comme la baguette (modèle « weapon »).
  relic/resurrection_stone    Pierre de Résurrection : bague d'or sertie d'une pierre noire taillée, marquée
                              du signe des Reliques (triangle, cercle, trait) en argent.
  relic/invisibility_cloak    Cape d'invisibilité (objet) : cape suspendue, capuche rabattue, agrafe d'argent,
                              pans plissés ouverts sur la doublure.
  équipement skydefender:invisibility_cloak
                              Cape portée à la place du plastron (composant equippable posé par le plugin) :
                              couche « humanoid » (mantelet sur les épaules et le buste) + couche « wings »
                              (le modèle d'élytres replié, qui pend dans le dos comme un pan de cape).
  fx/relic_halo               Halo d'objet légendaire au sol (ItemDisplay posée par le plugin sur la relique) :
                              anneau doré animé au sol et colonne de lumière translucide, lumineux.
  sons relic.pickup, relic.resurrect, relic.cloak_on, relic.master
                              ajoutés à sounds.json et aux sous-titres (fusion : le reste du fichier est gardé).

Utilisation seule : python reliques.py   (aperçus dans resourcepack/apercus/reliques/)
build_pack.py l'appelle aussi, après l'écriture de sounds.json.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import fx
import gen_models
import modelkit as mk
import models as sm
import paint
from synth import (SR, bell, crystal, curve, env_ad, formant_voice, master, mix, moving_filter, n_of, noise,
                   reverb, shimmer, whoosh)

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"
FRAMES = 8

# Matériaux propres aux reliques (ajoutés à la palette commune, lue par paint.py)
sm.PALETTE.update({
    "elder": ("#a89a86", "wood"), "elder_dark": ("#6f6454", "wood"), "elder_knob": ("#c9bda8", "bone"),
    "elder_black": ("#2e2822", "wood"),
    "stone_black": ("#1a1622", "crystal"), "stone_glint": ("#3e3458", "crystal"),
    "hallows_silver": ("#e4e8ee", "metal"),
    "cloak": ("#9fb0c8", "cloth"), "cloak_light": ("#d6e2f2", "cloth"), "cloak_dark": ("#64708c", "cloth"),
})

box, col = sm.box, sm.col


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ============================================================================================
#  Modèles 3D (même chaîne que gen_models.py : .bbmodel qui fait foi, texture peinte)
# ============================================================================================

def elder_wand_cubes() -> list[dict]:
    """
    Baguette de Sureau : longue, gris pâle, noueuse. Les nœuds forment un chapelet régulier le long du
    fût (renflements tournés de 45° en losange) ; le bois serpente un peu (tronçons décalés).
    """
    c = [
        col(-0.4, 0.6, 0.8, "elder_black", "pommeau_bout"),
        col(0.6, 2.2, 1.2, "elder_dark", "pommeau"),
        box((6.6, 1.0, 6.6), (9.4, 1.9, 9.4), "elder_knob", rot=("y", 45, [8, 1.4, 8]), name="pommeau_noeud"),
        col(2.2, 6.8, 0.95, "elder_dark", "poignee"),
        col(6.8, 7.4, 1.05, "elder_black", "garde"),
    ]
    # fût en tronçons légèrement décalés (le bois serpente), un nœud en losange entre chaque tronçon
    y, r = 7.4, 0.8
    offsets = [(0.0, 0.0), (0.25, -0.1), (0.0, 0.2), (-0.2, 0.05), (0.1, -0.15), (0.0, 0.0)]
    for i, (dx, dz) in enumerate(offsets):
        h = 2.6 - i * 0.12
        c.append(col(y, y + h, r, "elder", f"fut_{i}", cx=8 + dx, cz=8 + dz))
        y += h
        k = r + 0.3
        c.append(box((8 + dx - k, y - 0.35, 8 + dz - k), (8 + dx + k, y + 0.35, 8 + dz + k), "elder_knob",
                     rot=("y", 45, [8 + dx, y, 8 + dz]), name=f"noeud_{i}"))
        r = max(0.38, r - 0.08)
    # excroissances latérales, comme des bourgeons
    c.append(box((8.7, 10.0, 7.6), (9.5, 10.8, 8.4), "elder_dark", name="bourgeon_1"))
    c.append(box((6.6, 15.2, 7.7), (7.3, 15.9, 8.3), "elder_dark", name="bourgeon_2"))
    c.append(box((8.0, 19.4, 8.5), (8.6, 20.0, 9.2), "elder_dark", name="bourgeon_3"))
    c.append(col(y, y + 1.2, 0.32, "elder_knob", "pointe"))
    return c


def resurrection_stone_cubes() -> list[dict]:
    """Bague d'or (anneau octogonal vertical) sertie d'une pierre noire, signe des Reliques en argent."""
    c = []
    # anneau : 8 barreaux autour de l'axe z (plan x-y), centre (8, 6)
    cx, cy, R, t = 8.0, 6.0, 4.2, 1.1
    s = 2 * R * math.tan(math.radians(22.5)) + 0.2
    walls = [((cx - s / 2, cy - R, 7), (cx + s / 2, cy - R + t, 9)),          # bas
             ((cx - s / 2, cy + R - t, 7), (cx + s / 2, cy + R, 9)),          # haut (sous le chaton)
             ((cx - R, cy - s / 2, 7), (cx - R + t, cy + s / 2, 9)),          # gauche
             ((cx + R - t, cy - s / 2, 7), (cx + R, cy + s / 2, 9))]          # droite
    for i, (f, to) in enumerate(walls):
        c.append(box(f, to, "gold", name=f"anneau_{i}"))
        if i < 2:   # les deux barreaux horizontaux tournés de 45° donnent les quatre diagonales
            c.append(box(f, to, "gold_dark", rot=("z", 45, [cx, cy, 8]), name=f"anneau_biais_{i}"))
            c.append(box(f, to, "gold_dark", rot=("z", -45, [cx, cy, 8]), name=f"anneau_biais_{i}b"))
    # chaton (support doré) puis pierre noire taillée posée sur le haut de l'anneau
    c.append(box((5.6, cy + R - 0.6, 6.4), (10.4, cy + R + 0.6, 9.6), "gold_dark", name="chaton"))
    c.append(box((5.9, cy + R + 0.4, 6.0), (10.1, cy + R + 3.8, 10.0), "stone_black", name="pierre"))
    c.append(box((6.6, cy + R + 3.6, 6.7), (9.4, cy + R + 4.4, 9.3), "stone_glint", name="pierre_table"))
    # signe des Reliques sur la face avant (z = 10) : triangle (base + deux côtés penchés), cercle, trait
    z0, z1 = 10.0, 10.2
    by = cy + R + 0.8          # base du triangle
    ty = by + 2.6              # sommet
    c.append(box((6.5, by, z0), (9.5, by + 0.22, z1), "hallows_silver", name="signe_base"))
    c.append(box((6.9, by, z0), (7.12, ty, z1), "hallows_silver", rot=("z", -22.5, [6.9, by, z0]), name="signe_cote_g"))
    c.append(box((8.88, by, z0), (9.1, ty, z1), "hallows_silver", rot=("z", 22.5, [9.1, by, z0]), name="signe_cote_d"))
    c.append(box((7.89, by, z0), (8.11, ty, z1), "hallows_silver", name="signe_baguette"))
    # cercle inscrit : petit carré creux
    c.append(box((7.45, by + 0.45, z0), (8.55, by + 0.6, z1), "hallows_silver", name="signe_cercle_bas"))
    c.append(box((7.45, by + 1.4, z0), (8.55, by + 1.55, z1), "hallows_silver", name="signe_cercle_haut"))
    c.append(box((7.45, by + 0.45, z0), (7.6, by + 1.55, z1), "hallows_silver", name="signe_cercle_g"))
    c.append(box((8.4, by + 0.45, z0), (8.55, by + 1.55, z1), "hallows_silver", name="signe_cercle_d"))
    return c


def cloak_cubes() -> list[dict]:
    """
    Cape d'invisibilité vue de face, comme suspendue : capuche rabattue derrière la nuque, mantelet sur les
    épaules, agrafe d'argent à deux médaillons, deux pans ouverts sur la doublure sombre. Chaque pan est fait
    de bandes d'épaisseurs différentes (les plis), le bord extérieur s'évase et l'ourlet est irrégulier.
    """
    c = [
        # dos et doublure (visible entre les deux pans)
        box((3.6, 0.6, 6.6), (12.4, 12.0, 7.9), "cloak_dark", name="dos_doublure"),
        # capuche rabattue, qui dépasse juste derrière la nuque
        box((5.2, 12.2, 5.9), (10.8, 14.4, 7.4), "cloak_dark", name="capuche"),
        box((6.0, 14.4, 6.2), (10.0, 14.9, 7.2), "cloak_dark", name="capuche_haut"),
        # mantelet sur les épaules
        box((3.2, 11.4, 6.8), (12.8, 13.2, 10.4), "cloak_light", name="mantelet"),
        # agrafe : deux médaillons reliés par une chaînette
        box((6.1, 11.9, 10.3), (7.3, 13.0, 10.8), "hallows_silver", name="agrafe_g"),
        box((8.7, 11.9, 10.3), (9.9, 13.0, 10.8), "hallows_silver", name="agrafe_d"),
        box((7.3, 12.3, 10.4), (8.7, 12.6, 10.7), "hallows_silver", name="chainette"),
    ]
    # pans (gauche puis miroir à droite) : bandes verticales de profondeurs alternées = plis souples
    strips = [  # x0, x1, bas, avant (z), matériau
        (3.4, 4.5, 0.8, 9.2, "cloak_dark"),
        (4.5, 5.6, 0.4, 9.9, "cloak"),
        (5.6, 6.6, 0.6, 9.5, "cloak_light"),
        (6.6, 7.5, 1.0, 9.1, "cloak"),
    ]
    for side in (0, 1):
        tag = "g" if side == 0 else "d"
        for i, (x0, x1, y0, zf, mat) in enumerate(strips):
            a, b = (x0, x1) if side == 0 else (16 - x1, 16 - x0)
            c.append(box((a, y0, 7.9), (b, 11.6, zf), mat, name=f"pan_{tag}_{i}"))
    return c


WAND_SPEC = {"kind": "weapon", "grip": (8, 4.5, 8), "length": 24.0, "density": 4}
MODELS = {
    "relic/elder_wand": dict(WAND_SPEC, cubes=elder_wand_cubes(), pulse=False),
    "relic/resurrection_stone": {"kind": "object", "cubes": resurrection_stone_cubes(), "density": 6, "pulse": False},
    "relic/invisibility_cloak": {"kind": "object", "cubes": cloak_cubes(), "density": 4, "pulse": False},
}


def build_models(pack: Path, previews: Path | None) -> list[str]:
    ids = []
    for mid, spec in MODELS.items():
        bb = mk.bb_path(mid)
        if not bb.exists():
            bb.parent.mkdir(parents=True, exist_ok=True)
            mk.write_bbmodel(mid, spec, mk.display_for(spec, spec["cubes"]))
        model = mk.load_bbmodel(bb)
        tex_path = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
        tex_path.parent.mkdir(parents=True, exist_ok=True)
        model["texture"].save(tex_path)
        write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json",
                   mk.java_model(model, f"{NS}:item/{mid}"))
        write_json(pack / "assets" / NS / "items" / f"{mid}.json",
                   {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})
        if previews is not None:
            gen_models.preview_sheet(mid, model, previews / f"{mid.split('/')[-1]}.png")
        ids.append(f"{NS}:{mid}")
    return ids


# ============================================================================================
#  Cape portée (équipement)
# ============================================================================================

SILVER = [(214, 226, 242), (184, 198, 220), (150, 166, 194), (112, 126, 156)]


def _fabric(x: int, y: int, seed: int = 0) -> tuple[int, int, int, int]:
    """Étoffe argentée : plis verticaux, reflets d'eau qui ondulent."""
    fold = (x * 3 + seed) % 7
    ripple = math.sin((y + x * 0.7 + seed) * 0.9) + math.sin((x - y * 0.5) * 0.6)
    i = 1 + (fold == 0) - (fold == 3) + (ripple > 1.3) * -1 + (ripple < -1.2)
    i = max(0, min(3, i))
    return SILVER[i] + (255,)


RIM = (238, 244, 252, 255)
LINING = [(70, 78, 104), (58, 64, 88), (48, 52, 74)]
CLASP = (250, 250, 255, 255)


def _lining(x: int, y: int) -> tuple[int, int, int, int]:
    return LINING[(x + y // 3) % 3 == 0 and 2 or (x % 4 == 1)] + (255,)


def box_faces(u: int, v: int, w: int, h: int, d: int) -> dict[str, tuple[int, int, int, int]]:
    """Gabarit « box UV » des modèles d'entité : rectangle (x0, y0, x1, y1) de chaque face."""
    return {
        "up": (u + d, v, u + d + w, v + d), "down": (u + d + w, v, u + d + 2 * w, v + d),
        "right": (u, v + d, u + d, v + d + h), "front": (u + d, v + d, u + d + w, v + d + h),
        "left": (u + d + w, v + d, u + 2 * d + w, v + d + h), "back": (u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h),
    }


def cloak_humanoid_texture() -> Image.Image:
    """
    64×32 au gabarit de la couche « humanoid » (gonflée d'un pixel autour du joueur).
    Buste (8×12×4 en (16,16)) : dos et flancs couverts jusqu'aux mollets du buste, devant ouvert (seuls les
    bords de la cape, le col et l'agrafe). Bras (4×12×4 en (40,16)) : mantelet sur le haut des épaules.
    Les pixels transparents ne sont pas dessinés : la cape a une vraie silhouette, pas une boîte pleine.
    """
    tex = Image.new("RGBA", (64, 32))
    px = tex.load()

    def fill(rect, fn):
        x0, y0, x1, y1 = rect
        for y in range(y0, y1):
            for x in range(x0, x1):
                p = fn(x - x0, y - y0, x, y)
                if p:
                    px[x, y] = p

    b = box_faces(16, 16, 8, 12, 4)
    fill(b["up"], lambda i, j, x, y: RIM)
    fill(b["back"], lambda i, j, x, y: RIM if j == 0 else (SILVER[3] + (255,) if j == 11 else _fabric(x, y, 2)))
    for side in ("left", "right"):
        fill(b[side], lambda i, j, x, y: RIM if j == 0 else (SILVER[3] + (255,) if j == 11 else _fabric(x, y, 7)))

    def front(i, j, x, y):
        if j <= 1:                                  # col replié
            return RIM if j == 0 else SILVER[1] + (255,)
        if j == 2 and i in (2, 5):                  # médaillons de l'agrafe
            return CLASP
        if j == 2 and i in (3, 4):                  # chaînette
            return (200, 206, 220, 255)
        if i <= 1 or i >= 6:                        # bords de la cape, ouverts sur le devant
            return SILVER[3] + (255,) if j == 11 else (SILVER[0] if (i in (1, 6)) else SILVER[2]) + (255,)
        if j == 2:
            return SILVER[2] + (255,)
        return None
    fill(b["front"], front)

    a = box_faces(40, 16, 4, 12, 4)
    fill(a["up"], lambda i, j, x, y: RIM)
    for side in ("front", "back", "left", "right"):
        fill(a[side], lambda i, j, x, y: None if j > 4 else
             (RIM if j == 0 else SILVER[3] + (255,) if j == 4 else _fabric(x, y, 3)))
    fill(a["down"], lambda i, j, x, y: _lining(x, y))
    return tex


def cloak_wings_texture() -> Image.Image:
    """
    64×32 au gabarit des élytres (boîte 10×20×2 en (22, 0)), repliées elles pendent des épaules comme une
    cape : face extérieure argentée à grands plis verticaux, capuche rabattue en haut, doublure sombre à
    l'intérieur, ourlet en pointes irrégulières (transparent sous l'ourlet).
    """
    tex = Image.new("RGBA", (64, 32))
    px = tex.load()
    f = box_faces(22, 0, 10, 20, 2)
    hem = [19, 19, 18, 19, 19, 18, 19, 19, 18, 19]   # dernière ligne de tissu, colonne par colonne

    def cloth(rect, outer: bool, mirror: bool = False):
        x0, y0, x1, y1 = rect
        for y in range(y0, y1):
            for x in range(x0, x1):
                i, j = x - x0, y - y0
                k = (x1 - 1 - x) if mirror else i
                bottom = hem[min(k, len(hem) - 1)] if x1 - x0 == 10 else 18
                if j > bottom:
                    continue
                if not outer:
                    px[x, y] = _lining(x, y) if j < bottom else SILVER[3] + (255,)
                    continue
                if j == bottom:
                    px[x, y] = SILVER[3] + (255,)
                elif j == 0:
                    px[x, y] = RIM
                elif j <= 2:                            # col replié
                    px[x, y] = SILVER[1] + (255,) if j == 2 else RIM
                else:
                    # grands plis : crête claire, creux sombre, reflets d'eau entre les deux
                    fold = k % 4
                    base = _fabric(x, y, 5)
                    px[x, y] = (SILVER[0] + (255,)) if fold == 1 and j > 5 else \
                               (SILVER[3] + (255,)) if fold == 3 and j > 6 else base

    cloth(f["back"], outer=True, mirror=True)
    cloth(f["front"], outer=False)
    cloth(f["left"], outer=True)
    cloth(f["right"], outer=True)
    for rect in (f["up"], f["down"]):
        x0, y0, x1, y1 = rect
        for y in range(y0, y1):
            for x in range(x0, x1):
                px[x, y] = RIM
    return tex


def worn_preview(hum: Image.Image, wings: Image.Image, out: Path) -> None:
    """Aperçu 3D : un joueur (gris translucide, comme le voit un spectateur) portant la cape, vu de dos et de face."""
    atlas = Image.new("RGBA", (64, 96))
    atlas.alpha_composite(hum, (0, 0))
    atlas.alpha_composite(wings, (0, 32))
    skin = Image.new("RGBA", (64, 32), (92, 98, 116, 255))
    atlas.alpha_composite(skin, (0, 64))

    def uv_for(u, v, w, h, d, dy):
        f = box_faces(u, v + dy, w, h, d)
        # repère du rendu : avant du joueur vers +z (sud), sa droite vers -x (ouest)
        return {"up": f["up"], "down": f["down"], "south": f["front"], "north": f["back"],
                "west": f["right"], "east": f["left"]}

    cubes, uvs = [], []

    def add(fr, to, uv, rot=None):
        cubes.append({"from": list(fr), "to": list(to), "rot": rot, "mat": "cloak"})
        uvs.append(uv)

    flat = {k: (0, 64, 8, 72) for k in ("up", "down", "north", "south", "east", "west")}
    # joueur (unités : pixels de skin ; corps x 4..12, z 6..10)
    add((4, 24, 4), (12, 32, 12), flat)              # tête
    add((4, 12, 6), (12, 24, 10), flat)              # buste
    add((0, 12, 6), (4, 24, 10), flat)               # bras
    add((12, 12, 6), (16, 24, 10), flat)
    add((4, 0, 6), (8, 12, 10), flat)                # jambes
    add((8, 0, 6), (12, 12, 10), flat)
    # couche « humanoid » gonflée d'un pixel
    add((3, 11, 5), (13, 25, 11), uv_for(16, 16, 8, 12, 4, 0))
    add((-1, 11, 5), (5, 25, 11), uv_for(40, 16, 4, 12, 4, 0))
    add((11, 11, 5), (17, 25, 11), uv_for(40, 16, 4, 12, 4, 0))
    # élytres repliées : dans le dos, ouvertes en V de 15°
    for side, rz in ((0, 15), (1, -15)):
        x0 = 3 if side == 0 else 3.2
        pivot = [13 if side == 0 else 3, 24, 5]
        add((x0, 4, 3.2 + side * 0.2), (x0 + 10, 24, 5.2 + side * 0.2), uv_for(22, 0, 10, 20, 2, 32),
            rot=("z", rz, pivot))

    S = 300
    sheet = Image.new("RGBA", (S * 3, S + 30), (32, 34, 48, 255))
    d = ImageDraw.Draw(sheet)
    from PIL import ImageFont
    font = ImageFont.truetype("arial.ttf", 16)
    for i, (label, rot) in enumerate((("dos", (10, 200, 0)), ("trois-quarts dos", (15, 145, 0)),
                                      ("face", (10, 20, 0)))):
        img = paint.render(cubes, atlas, uvs, rot, S - 20)
        sheet.alpha_composite(img, (i * S + 10, 10))
        d.text((i * S + S // 2, S + 12), label, fill=(220, 220, 230), font=font, anchor="mm")
    sheet.save(out)


def build_equipment(pack: Path, previews: Path | None) -> str:
    base = pack / "assets" / NS / "textures" / "entity" / "equipment"
    hum, wings = cloak_humanoid_texture(), cloak_wings_texture()
    (base / "humanoid").mkdir(parents=True, exist_ok=True)
    (base / "wings").mkdir(parents=True, exist_ok=True)
    hum.save(base / "humanoid" / "invisibility_cloak.png")
    wings.save(base / "wings" / "invisibility_cloak.png")
    write_json(pack / "assets" / NS / "equipment" / "invisibility_cloak.json", {"layers": {
        "humanoid": [{"texture": f"{NS}:invisibility_cloak"}],
        "wings": [{"texture": f"{NS}:invisibility_cloak"}]}})
    if previews is not None:
        worn_preview(hum, wings, previews / "cape_portee.png")
    return f"équipement {NS}:invisibility_cloak"


# ============================================================================================
#  Halo d'objet légendaire (au sol)
# ============================================================================================

def halo_ring_frame(k: int) -> Image.Image:
    """32×32 : anneau doré, rayons qui tournent, cœur transparent."""
    S = 32
    img = Image.new("RGBA", (S, S))
    px = img.load()
    rot = k * (2 * math.pi / FRAMES) / 4
    for y in range(S):
        for x in range(S):
            dx, dy = x - S / 2 + 0.5, y - S / 2 + 0.5
            r = math.hypot(dx, dy) / (S / 2)
            a = math.atan2(dy, dx) + rot
            ring = math.exp(-((r - 0.78) / 0.07) ** 2)
            rays = max(0.0, math.cos(a * 6)) ** 6 * max(0.0, 1 - abs(r - 0.55) / 0.35) * 0.7
            inner = math.exp(-((r - 0.3) / 0.12) ** 2) * 0.25
            v = min(1.0, ring + rays + inner)
            if v > 0.03 and r < 1.0:
                px[x, y] = (255, int(214 + 30 * v), int(110 + 120 * v), int(235 * v))
    return img


def halo_beam_frame(k: int) -> Image.Image:
    """16×32 : colonne de lumière qui s'efface vers le haut, étincelles qui montent."""
    W, H = 16, 32
    img = Image.new("RGBA", (W, H))
    px = img.load()
    for y in range(H):
        fade = (y / (H - 1)) ** 1.6          # y = 0 en haut de la texture : transparent
        for x in range(W):
            edge = 1 - abs(x - W / 2 + 0.5) / (W / 2)
            v = fade * edge ** 1.5
            spark = ((x * 7 + (y + k * 4) * 3) % 23 == 0) and y > 4
            if spark:
                v = max(v, 0.9 * fade + 0.3)
            if v > 0.03:
                px[x, y] = (255, 236, int(150 + 90 * v), int(200 * min(1.0, v)))
    return img


def strip(frames: list[Image.Image]) -> Image.Image:
    w, h = frames[0].size
    out = Image.new("RGBA", (w, h * len(frames)))
    for i, f in enumerate(frames):
        out.paste(f, (0, i * h))
    return out


def build_halo(pack: Path, previews: Path | None) -> str:
    mid = "fx/relic_halo"
    tex_dir = pack / "assets" / NS / "textures" / "item" / "fx"
    tex_dir.mkdir(parents=True, exist_ok=True)
    rings = [halo_ring_frame(k) for k in range(FRAMES)]
    beams = [halo_beam_frame(k) for k in range(FRAMES)]
    strip(rings).save(tex_dir / "relic_halo_ring.png")
    strip(beams).save(tex_dir / "relic_halo_beam.png")
    for name in ("relic_halo_ring", "relic_halo_beam"):
        write_json(tex_dir / f"{name}.png.mcmeta", {"animation": {"frametime": 2, "interpolate": True}})

    def face(tex, uv):
        return {"uv": uv, "texture": tex}

    ring = {"from": [-4, 0.1, -4], "to": [20, 0.2, 20], "light_emission": 15,
            "faces": {"up": face("#ring", [0, 0, 16, 16]), "down": face("#ring", [0, 0, 16, 16])}}
    beam_els = []
    for ang in (45, -45):
        beam_els.append({"from": [3, 0, 8], "to": [13, 30, 8], "light_emission": 15,
                      "rotation": {"angle": ang, "axis": "y", "origin": [8, 0, 8]},
                      "faces": {"north": face("#beam", [0, 0, 16, 16]), "south": face("#beam", [0, 0, 16, 16])}})
    write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json", {
        "textures": {"ring": f"{NS}:item/fx/relic_halo_ring", "beam": f"{NS}:item/fx/relic_halo_beam",
                     "particle": f"{NS}:item/fx/relic_halo_ring"},
        "elements": [ring] + beam_els,
        "display": {"fixed": {"rotation": [0, 0, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]}}})
    write_json(pack / "assets" / NS / "items" / f"{mid}.json",
               {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})
    if previews is not None:
        sheet = Image.new("RGBA", (32 * 4 + 16 * 4 + 10, 128), (32, 34, 48, 255))
        sheet.alpha_composite(rings[0].resize((128, 128), Image.NEAREST), (0, 0))
        sheet.alpha_composite(beams[0].resize((64, 128), Image.NEAREST), (138, 0))
        sheet.save(previews / "halo.png")
    return f"{NS}:{mid}"


# ============================================================================================
#  Sons
# ============================================================================================

def s_pickup(rng):
    """Relique trouvée : souffle grave qui s'ouvre sur un accord mineur scintillant, comme un secret ancien."""
    swell = whoosh(1.0, 150, 900, 300, 0.6, 1.0, rng) * 0.6
    chord = mix(*[(0.45, bell(f, 2.0, 0.5)) for f in (220.0, 261.63, 329.63, 440.0)],
                offsets=[0.35, 0.42, 0.49, 0.56])
    return master(reverb(mix(swell, chord, (0.4, shimmer(1.2, 2000, 5000, 18, rng, 1.6)), offsets=[0, 0, 0.5]),
                         2.0, 0.45), sat=1.3)


def s_resurrect(rng):
    """Pierre de Résurrection : murmure de voix d'outre-tombe qui monte, puis un battement de cœur et une cloche claire."""
    dur = 2.2
    voice = formant_voice(curve(dur, [(0, 110), (dur, 165)], log=True), [(420, 0.5, 1.0), (850, 0.4, 0.6)])
    voice *= curve(dur, [(0, 0), (1.2, 0.7), (dur, 0)])
    wind = moving_filter(noise(dur, rng), curve(dur, [(0, 300), (dur, 2400)], log=True), 1.0) \
        * curve(dur, [(0, 0), (1.5, 0.5), (dur, 0)])
    beat = np.zeros(n_of(0.6))
    for t0 in (0.0, 0.25):
        i = n_of(t0)
        th = np.sin(2 * np.pi * 55 * np.arange(n_of(0.15)) / SR) * env_ad(0.15, 0.005, 25)
        beat[i:i + len(th)] += th
    return master(reverb(mix((0.6, voice), (0.5, wind), beat, (0.6, bell(987.77, 1.4, 0.6)),
                             offsets=[0, 0, 2.0, 2.3]), 1.8, 0.4), sat=1.4)


def s_cloak_on(rng):
    """Cape d'invisibilité : bruissement d'étoffe soyeuse qui s'éteint dans un souffle et quelques éclats de verre."""
    rustle = moving_filter(noise(0.7, rng), curve(0.7, [(0, 2500), (0.7, 6000)], log=True), 1.4) \
        * curve(0.7, [(0, 0), (0.15, 1), (0.7, 0)]) * 0.7
    fade = whoosh(0.8, 3000, 1200, 300, 0.2, 0.8, rng) * 0.4
    return master(reverb(mix(rustle, fade, (0.3, crystal(2400, 0.9))), 1.2, 0.35), sat=1.2, peak_db=-2)


def s_master(rng):
    """Maître de la Mort : glas profond et chœur qui s'élève."""
    dur = 3.0
    voice = formant_voice(curve(dur, [(0, 98), (dur, 146.8)], log=True), [(500, 0.5, 1.0), (1000, 0.4, 0.4)])
    voice *= curve(dur, [(0, 0), (1.0, 0.8), (dur, 0)])
    bells = mix(*[(0.5, bell(f, 2.5, 0.4)) for f in (98.0, 146.83, 196.0)], offsets=[0, 0.02, 0.04])
    return master(reverb(mix(bells, (0.7, voice)), 2.4, 0.45), sat=1.5, tail=0.3)


SOUNDS = {
    "relic.pickup": (s_pickup, "Relique de la Mort trouvée", "Deathly Hallow found"),
    "relic.resurrect": (s_resurrect, "Retour d'entre les morts", "Back from the dead"),
    "relic.cloak_on": (s_cloak_on, "Cape d'invisibilité", "Invisibility cloak"),
    "relic.master": (s_master, "Maître de la Mort", "Master of Death"),
}


def write_ogg(path: Path, audio: np.ndarray) -> None:
    import soundfile as sf
    data = (audio * 0.8).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(path, "w", SR, 1, format="OGG", subtype="VORBIS") as f:
        for i in range(0, len(data), 4096):
            f.write(data[i:i + 4096])


def _merge_json(path: Path, add: dict) -> None:
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data.update(add)
    write_json(path, data)


def build_sounds(pack: Path, previews: Path | None) -> list[str]:
    events, fr, en = {}, {}, {}
    for sid, (fn, sub_fr, sub_en) in SOUNDS.items():
        group, name = sid.split(".", 1)
        seed = sum(ord(ch) * (i + 1) for i, ch in enumerate(sid)) * 101
        audio = fn(np.random.default_rng(seed))
        out = pack / "assets" / NS / "sounds" / group / f"{name}_1.ogg"
        write_ogg(out, audio)
        if previews is not None:
            write_ogg(previews / f"{sid}.ogg", audio)
        key = f"subtitles.{NS}.{sid}"
        events[sid] = {"sounds": [{"name": f"{NS}:{group}/{name}_1"}], "subtitle": key}
        fr[key], en[key] = sub_fr, sub_en
    _merge_json(pack / "assets" / NS / "sounds.json", events)
    _merge_json(pack / "assets" / NS / "lang" / "fr_fr.json", fr)
    _merge_json(pack / "assets" / NS / "lang" / "en_us.json", en)
    return [f"{NS}:{s}" for s in SOUNDS]


def build(pack: Path, previews: Path | None = None) -> list[str]:
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
    return (build_models(pack, previews) + [build_equipment(pack, previews), build_halo(pack, previews)]
            + build_sounds(pack, previews))


if __name__ == "__main__":
    pack = ROOT / "resourcepack"
    print(", ".join(build(pack, pack / "apercus" / "reliques")))
