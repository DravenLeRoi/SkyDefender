"""Apercus de eau_grottes.py : carte d'ensemble, puis plans et coupes de quelques lacs et sources."""
import os
import pickle
import sys

import numpy as np
from PIL import Image, ImageDraw

import eau_grottes as e

OUT = os.path.join(e.HERE, "apercus", "eau_grottes")
os.makedirs(OUT, exist_ok=True)
COUL = {e.T_ROCHE: (58, 58, 64), e.T_VIDE: (150, 150, 156), e.T_LAVE: (240, 120, 20), e.T_EAU: (40, 90, 200), e.T_AUTRE: (150, 100, 60)}


def couleur(K, eau, x, y, z):
    s = eau.get((x, y, z))
    if s == "water":
        return (45, 110, 235)
    if s:
        return (120, 190, 255) if "level=8" in s else (85, 150, 245)
    return COUL[int(K[y, z + e.LIM, x + e.LIM])]


def panneau(K, eau, cx, cy, cz, r=22, h=16, pas=8):
    """Plan au niveau cy (en haut) et coupe verticale ouest-est en z = cz (en bas)."""
    im = Image.new("RGB", ((2 * r + 1) * pas, (2 * r + 1 + 2 * h + 2) * pas), (20, 20, 22))
    d = ImageDraw.Draw(im)
    for dz in range(-r, r + 1):
        for dx in range(-r, r + 1):
            x, z = cx + dx, cz + dz
            # vu du dessus : premiere case non vide en descendant depuis cy + 2
            col = (30, 30, 34)
            for y in range(cy + 2, max(cy - 6, 1), -1):
                c = couleur(K, eau, x, y, z)
                if c != COUL[e.T_VIDE]:
                    f = 1.0 - 0.09 * (cy + 2 - y)
                    col = tuple(int(v * max(f, 0.35)) for v in c) if (x, y, z) not in eau else c
                    break
            d.rectangle([(dx + r) * pas, (dz + r) * pas, (dx + r + 1) * pas - 1, (dz + r + 1) * pas - 1], fill=col)
    y0 = (2 * r + 2) * pas
    for dy in range(-h, h + 1):
        for dx in range(-r, r + 1):
            y = cy + dy
            if 0 <= y < e.YMAX:
                d.rectangle([(dx + r) * pas, y0 + (h - dy) * pas, (dx + r + 1) * pas - 1, y0 + (h - dy + 1) * pas - 1],
                            fill=couleur(K, eau, cx + dx, y, cz))
    d.text((4, 2), f"x {cx}  y {cy}  z {cz}", fill=(255, 255, 255))
    return im


if __name__ == "__main__":
    names, G, K = e.charger()
    lacs, sources, eau = pickle.load(open(os.path.join(e.DATA, "resultat.pkl"), "rb"))
    # carte d'ensemble : densite de cavites (y < 64), lacs en bleu, sources en blanc
    dens = (K[7:64] == e.T_VIDE).sum(axis=0).astype(np.float32)
    g = np.clip(dens / 14.0, 0, 1)
    img = np.stack([40 + g * 90] * 3, axis=-1).astype(np.uint8)
    lave = (K[6] == e.T_LAVE)
    img[lave] = (150, 70, 20)
    im = Image.fromarray(img).resize((2 * e.LIM, 2 * e.LIM))
    d = ImageDraw.Draw(im)
    for (x, y, z), R, s in lacs:
        for c in R:
            if c[1] == y:
                d.point((c[0] + e.LIM, c[2] + e.LIM), fill=(70, 150, 255))
    for (x, y, z), A in sources:
        d.ellipse([x + e.LIM - 3, z + e.LIM - 3, x + e.LIM + 3, z + e.LIM + 3], outline=(255, 255, 255))
    d.ellipse([e.LIM - 500, e.LIM - 500, e.LIM + 500, e.LIM + 500], outline=(200, 200, 60))
    im.save(os.path.join(OUT, "ensemble.png"))
    for nom, liste in (("lacs", lacs), ("sources", sources)):
        pick = liste[::max(1, len(liste) // 8)][:8]
        ims = [panneau(K, eau, *p[0]) for p in pick]
        W, H = ims[0].size
        pl = Image.new("RGB", (4 * W + 30, 2 * H + 10), (0, 0, 0))
        for i, m in enumerate(ims):
            pl.paste(m, ((i % 4) * (W + 10), (i // 4) * (H + 10)))
        pl.save(os.path.join(OUT, f"{nom}.png"))
    print(OUT)
