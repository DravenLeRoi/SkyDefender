#!/usr/bin/env python3
"""
Barre de vie du gardien du trésor (donjons), police skydefender:boss, dans le titre d'une barre de boss blanche
(invisible). Même principe que la barre de chargement (minerais.py) : cadre, retour, remplissage.

  U+E900 cadre (W = 182, hauteur 22, ascent 10), nom gravé au-dessus de la jauge
  U+E901..U+E93C vie restante k/60     U+E960 espace -(W + 1)

Utilisation seule : python donjons.py. build_pack.py l'appelle aussi (étape 4d).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

import hud
from minerais import NS, ROOT, lerp, write_json

W, H, ASCENT, STEPS = 182, 22, 10, 60
X0, X1, Y0, Y1 = 5, 177, 14, 19          # intérieur de la jauge
FRAME, BACK = 0xE900, 0xE960
NIGHT, DEEP = (16, 10, 26), (38, 22, 54)
GOLD = [(92, 62, 22), (150, 104, 38), (214, 164, 66), (255, 224, 138)]
BLOOD = [(255, 120, 110), (232, 58, 62), (204, 34, 48), (164, 20, 42), (118, 12, 36)]
VIOLET = (192, 132, 252)
TITLE = "GARDIEN DU TRÉSOR"


def frame() -> Image.Image:
    img = Image.new("RGBA", (W, H))
    px = img.load()
    top, bottom = Y0 - 3, Y1 + 2
    for y in range(top, bottom + 1):
        for x in range(1, W - 1):
            edge = min(x - 1, W - 2 - x)
            vert = min(y - top, bottom - y)
            if edge + vert < 2:
                continue
            c = NIGHT
            if min(edge, vert) == 1:
                c = GOLD[3] if y == top + 1 else GOLD[1] if y == bottom - 1 else GOLD[2]
            elif X0 <= x < X1 and Y0 <= y < Y1:
                c = lerp((30, 12, 24), DEEP, (y - Y0) / 4)
            px[x, y] = c + (255,)
    # cartouche du nom, posé sur le bord haut de la jauge
    tw = hud.text_width(TITLE)
    a, b = (W - tw) // 2 - 11, (W + tw) // 2 + 10
    for y in range(0, top + 2):
        for x in range(a, b + 1):
            edge = min(x - a, b - x)
            if edge + y < 3:
                continue
            c = lerp(DEEP, NIGHT, y / 13)
            if edge + y == 3 or y == 0 or edge == 0:
                c = GOLD[2] if y < 5 else GOLD[1]
            px[x, y] = c + (255,)
    hud.draw_text(img, TITLE, (W - tw) // 2, 3, "#FFE08A")
    # gemmes violettes : aux deux bouts de la jauge et de chaque côté du nom
    for cx, cy in ((2, (Y0 + Y1) // 2), (W - 3, (Y0 + Y1) // 2), (a + 5, 6), (b - 5, 6)):
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                d = abs(dx) + abs(dy)
                if d <= 2:
                    c = GOLD[1] if d == 2 else (236, 214, 255) if dx + dy < 0 else VIOLET
                    px[cx + dx, cy + dy] = c + (255,)
    px[W - 1, H - 1] = (0, 0, 0, 1)      # tous les glyphes font W de large
    return img


def fill(k: int) -> Image.Image:
    img = Image.new("RGBA", (W, H))
    px = img.load()
    width = max(1, round((X1 - X0) * k / STEPS))
    marks = {X0 + (X1 - X0) * q // 4 for q in (1, 2, 3)}
    for x in range(X0, X0 + width):
        for y in range(Y0, Y1):
            c = BLOOD[y - Y0]
            if (x + y) % 13 in (0, 1):
                c = lerp(c, (255, 170, 150), 0.22)
            lead = X0 + width - 1 - x
            if lead < 2:
                c = lerp(c, (255, 244, 220), 0.85 if lead == 0 else 0.4)
            if x in marks:
                c = lerp(c, NIGHT, 0.45)
            px[x, y] = c + (255,)
    px[W - 1, H - 1] = (0, 0, 0, 1)
    return img


def build(pack: Path, previews: Path | None = None) -> list[str]:
    tex = pack / "assets" / NS / "textures" / "font" / "boss"
    tex.mkdir(parents=True, exist_ok=True)
    images = {FRAME: ("frame", frame())}
    for k in range(1, STEPS + 1):
        images[FRAME + k] = (f"fill_{k:02d}", fill(k))
    providers = [{"type": "space", "advances": {chr(BACK): -(W + 1)}}]
    for code, (name, img) in images.items():
        img.save(tex / f"{name}.png")
        providers.append({"type": "bitmap", "file": f"{NS}:font/boss/{name}.png", "height": H,
                          "ascent": ASCENT, "chars": [chr(code)]})
    write_json(pack / "assets" / NS / "font" / "boss.json", {"providers": providers})
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
        can = Image.new("RGBA", (W + 20, 100), (58, 62, 66, 255))
        for i, k in enumerate((60, 27, 4)):
            for im in (images[FRAME][1], images[FRAME + k][1]):
                can.alpha_composite(im, (10, 8 + i * 30))
        can.resize((can.width * 4, can.height * 4), Image.NEAREST).save(previews / "barre_boss.png")
    return [f"police {NS}:boss"]


if __name__ == "__main__":
    print(", ".join(build(ROOT / "resourcepack", ROOT / "resourcepack" / "apercus" / "donjons")))
