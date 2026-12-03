"""
Carte du Maraudeur : image de fond de la carte affichee en haut a droite de l'ecran (plugin + pack),
dessinee a partir du monde genere, facon parchemin a l'encre. Le nord est en haut (-z).

Ecrit dans sortie/carte/ :
    maraudeur_complet_1024.png      toute la carte (1 pixel = 1 bloc, x et z de -512 a 511), avec les noms
    maraudeur_r<R>_<taille>.png     fond ROND (disque de rayon R, transparent autour), SANS texte ni icone, pour
                                    chaque bordure R (200, 350, 500), en 128 / 256 / 512
    maraudeur_r<R>_<taille>_icones.png   le meme avec les icones des structures, grossies (toujours sans texte)
    carte.yml                       pour chaque image : l'emprise en blocs et la position en pixels de chaque structure

Conversion : pixel = (bloc - x0) * taille / (x1 - x0 + 1), idem en z. Le plugin dessine par-dessus les joueurs.
Pas de drapeau sur la carte (choix de l'utilisateur).
"""
from __future__ import annotations

import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from plan import SITES
from sd_common import (B_FORET, B_LAC, B_LANDE, B_MARAIS, B_MONT, B_PARC, BORDERS, HALF, OUT, WATER_Y, fbm2, noise2, rnd)

N = 512                        # demi-cote de l'image complete (blocs)
INK = np.array([58, 38, 22], np.float32)
PAPER = np.array([226, 204, 158], np.float32)
FONTS = r"C:\Windows\Fonts"

NOMS = {
    "cercle_de_pierres": "Cercle de pierres", "cabane_de_hagrid": "Cabane de Hagrid", "saule_cogneur": "Saule Cogneur",
    "chambre_des_secrets": "Chambre des Secrets", "pre_au_lard": "Pré-au-Lard", "cabane_hurlante": "Cabane hurlante",
    "gare": "Gare de Pré-au-Lard", "repaire_d_aragog": "Repaire d'Aragog", "clairiere_des_centaures": "Clairière des centaures",
    "voiture_des_weasley": "Voiture des Weasley", "cabanes_sur_pilotis": "Cabanes sur pilotis",
    "epave_de_durmstrang": "Épave de Durmstrang", "village_des_etres_de_l_eau": "Êtres de l'eau",
    "tombeau_blanc": "Tombeau blanc", "grotte_inondee": "Grotte inondée", "cimetiere": "Cimetière",
    "maison_des_gaunt": "Maison des Gaunt", "mine_des_gobelins": "Mine des gobelins",
}
# Icone propre a chaque structure (ancienne version, gardee au cas ou) ; la carte utilise ICONES ci-dessous
ICONES_DETAILLEES = {
    "cercle_de_pierres": "cercle", "cabane_de_hagrid": "maison", "saule_cogneur": "arbre", "chambre_des_secrets": "serpent",
    "pre_au_lard": "village", "cabane_hurlante": "maison", "gare": "train", "repaire_d_aragog": "araignee",
    "clairiere_des_centaures": "tente", "voiture_des_weasley": "voiture", "cabanes_sur_pilotis": "maison",
    "epave_de_durmstrang": "navire", "village_des_etres_de_l_eau": "trident", "tombeau_blanc": "temple",
    "grotte_inondee": "grotte", "cimetiere": "croix", "maison_des_gaunt": "maison", "mine_des_gobelins": "pioche",
}
# Meme icone pour toutes les structures (demande de l'utilisateur, 2026-11-24) : un petit losange a l'encre
# (le coffre, juge trop charge, reste dans _icon)
ICONES = {name: "losange" for name in ICONES_DETAILLEES}


def _font(name, size):
    try:
        return ImageFont.truetype(os.path.join(FONTS, name), size)
    except OSError:
        return ImageFont.load_default()


def _crop(a):
    return a[HALF - N:HALF + N, HALF - N:HALF + N]


def _edge(mask):
    e = np.zeros_like(mask)
    e[1:] |= mask[1:] != mask[:-1]
    e[:, 1:] |= mask[:, 1:] != mask[:, :-1]
    return e


def _ink(img, mask, alpha, color=INK):
    a = (mask.astype(np.float32) * alpha)[..., None]
    img[...] = img * (1 - a) + color * a


def _icon(d, kind, x, y, s=7, ink=(58, 38, 22), fill=(236, 218, 176)):
    """Petite icone a l'encre, centree en (x, y)."""
    w = max(1, s // 5)
    if kind in ("maison", "village"):
        offs = ((0, 0),) if kind == "maison" else ((-s, 1), (0, -2), (s, 1))
        for ox, oy in offs:
            r = s * 0.55
            d.rectangle([x + ox - r, y + oy - r * 0.2, x + ox + r, y + oy + r], fill=fill, outline=ink, width=w)
            d.polygon([(x + ox - r * 1.3, y + oy - r * 0.2), (x + ox, y + oy - r * 1.4), (x + ox + r * 1.3, y + oy - r * 0.2)],
                      fill=ink)
    elif kind == "losange":
        pts = [(x, y - s), (x + s * 0.75, y), (x, y + s), (x - s * 0.75, y)]
        d.polygon(pts, fill=ink)
        c = s * 0.38
        d.polygon([(x, y - c), (x + c * 0.75, y), (x, y + c), (x - c * 0.75, y)], fill=(214, 168, 64))
    elif kind == "coffre":
        gold = (214, 168, 64)
        top, mid, bot = y - s * 0.75, y - s * 0.05, y + s * 0.7
        d.rectangle([x - s, mid, x + s, bot], fill=fill, outline=ink, width=w)                 # caisse
        d.pieslice([x - s, top, x + s, 2 * mid - top], 180, 360,
                   fill=fill, outline=ink, width=w)                                             # couvercle bombe
        d.line([(x - s, mid), (x + s, mid)], fill=ink, width=w + 1)                             # jointure
        for ox in (-0.55, 0.55):                                                                # ferrures
            d.line([(x + ox * s, top + w), (x + ox * s, bot)], fill=ink, width=w)
        lk = max(2, s * 0.28)                                                                   # serrure doree
        d.rectangle([x - lk, mid - lk * 0.7, x + lk, mid + lk], fill=gold, outline=ink, width=max(1, w - 1))
    elif kind == "cercle":
        for i in range(8):
            a = i * math.pi / 4
            px, py = x + math.cos(a) * s * 0.8, y + math.sin(a) * s * 0.8
            d.rectangle([px - w, py - w, px + w, py + w], fill=ink)
    elif kind == "arbre":
        d.line([(x, y + s), (x, y - s * 0.2)], fill=ink, width=w + 1)
        for a in (-2.4, -1.9, -1.57, -1.2, -0.7):
            d.line([(x, y - s * 0.2), (x + math.cos(a) * s, y - s * 0.2 + math.sin(a) * s)], fill=ink, width=w)
    elif kind == "serpent":
        pts = [(x - s + i * s / 4, y + math.sin(i * 1.2) * s * 0.45) for i in range(9)]
        d.line(pts, fill=ink, width=w + 1)
        d.ellipse([pts[-1][0] - w - 1, pts[-1][1] - w - 1, pts[-1][0] + w + 1, pts[-1][1] + w + 1], fill=ink)
    elif kind == "train":
        d.rectangle([x - s, y - s * 0.35, x + s * 0.4, y + s * 0.35], fill=fill, outline=ink, width=w)
        d.rectangle([x + s * 0.4, y - s * 0.7, x + s, y + s * 0.35], fill=ink)
        for ox in (-0.6, 0.0, 0.7):
            d.ellipse([x + ox * s - w - 1, y + s * 0.35 - 1, x + ox * s + w + 1, y + s * 0.35 + 2 * w + 1], fill=ink)
    elif kind == "araignee":
        d.ellipse([x - s * 0.4, y - s * 0.4, x + s * 0.4, y + s * 0.4], fill=ink)
        for i in range(4):
            a = 0.35 + i * 0.5
            for sgn in (-1, 1):
                d.line([(x, y), (x + sgn * math.cos(a - 0.9) * s, y + math.sin(a - 0.9) * s)], fill=ink, width=w)
    elif kind == "tente":
        d.polygon([(x - s, y + s * 0.7), (x, y - s * 0.8), (x + s, y + s * 0.7)], fill=fill, outline=ink)
        d.line([(x, y - s * 0.8), (x, y + s * 0.7)], fill=ink, width=w)
    elif kind == "voiture":
        d.rectangle([x - s, y - s * 0.1, x + s, y + s * 0.4], fill=fill, outline=ink, width=w)
        d.rectangle([x - s * 0.5, y - s * 0.6, x + s * 0.4, y - s * 0.1], fill=fill, outline=ink, width=w)
        for ox in (-0.55, 0.55):
            d.ellipse([x + ox * s - w - 1, y + s * 0.4 - 1, x + ox * s + w + 1, y + s * 0.4 + 2 * w + 1], fill=ink)
    elif kind == "navire":
        d.polygon([(x - s, y), (x + s, y), (x + s * 0.6, y + s * 0.6), (x - s * 0.6, y + s * 0.6)], fill=fill, outline=ink)
        d.line([(x, y), (x, y - s)], fill=ink, width=w)
        d.polygon([(x, y - s), (x + s * 0.7, y - s * 0.3), (x, y - s * 0.2)], fill=ink)
    elif kind == "trident":
        d.line([(x, y + s), (x, y - s)], fill=ink, width=w)
        d.line([(x - s * 0.5, y - s), (x - s * 0.5, y - s * 0.35), (x + s * 0.5, y - s * 0.35), (x + s * 0.5, y - s)],
               fill=ink, width=w)
    elif kind == "temple":
        d.rectangle([x - s * 0.8, y - s * 0.2, x + s * 0.8, y + s * 0.7], fill=(250, 244, 226), outline=ink, width=w)
        d.polygon([(x - s, y - s * 0.2), (x, y - s), (x + s, y - s * 0.2)], fill=(250, 244, 226), outline=ink)
    elif kind == "grotte":
        d.pieslice([x - s, y - s, x + s, y + s], 180, 360, fill=ink)
        d.pieslice([x - s * 0.45, y - s * 0.45, x + s * 0.45, y + s * 0.6], 180, 360, fill=fill)
    elif kind == "croix":
        d.line([(x, y - s), (x, y + s)], fill=ink, width=w + 1)
        d.line([(x - s * 0.6, y - s * 0.35), (x + s * 0.6, y - s * 0.35)], fill=ink, width=w + 1)
    elif kind == "pioche":
        d.line([(x - s * 0.7, y + s * 0.8), (x + s * 0.5, y - s * 0.5)], fill=ink, width=w + 1)
        d.arc([x - s * 0.4, y - s * 1.1, x + s * 1.1, y + s * 0.4], 200, 320, fill=ink, width=w + 1)


def dessiner(w, log=print):
    out = os.path.join(OUT, "carte")
    os.makedirs(out, exist_ok=True)
    G = w.G
    names = w.sch.names
    h = _crop(w.height.astype(np.float32))
    biome = _crop(w.biome_full)
    zz, xx = np.mgrid[-N:N, -N:N].astype(np.float32)
    r = np.hypot(xx, zz)
    base = [n.split(":")[-1].split("[")[0] for n in names]
    is_water = np.array([b == "water" for b in base])
    is_leaf = np.array([b.endswith("_leaves") for b in base])
    is_snow = np.array([b in ("snow_block", "snow") for b in base])
    water = _crop(is_water[G[WATER_Y]]) & (h < WATER_Y)
    depth = np.clip((WATER_Y - h) / 26.0, 0, 1)
    sub = G[60:141, HALF - N:HALF + N, HALF - N:HALF + N]
    solid = sub != 0
    idx = sub.shape[0] - 1 - np.argmax(solid[::-1], axis=0)
    top = np.take_along_axis(sub, idx[None], 0)[0]
    trees = is_leaf[top] & ((idx + 60) > h + 3)
    zi, xi = np.mgrid[HALF - N:HALF + N, HALF - N:HALF + N]
    ground = G[np.clip(_crop(w.height).astype(np.int64), 0, 255), zi, xi]
    snow = is_snow[top] | is_snow[ground]
    island = (G[143:, HALF - N:HALF + N, HALF - N:HALF + N] != 0).any(axis=0)

    # ---- parchemin
    img = np.empty((2 * N, 2 * N, 3), np.float32)
    img[...] = PAPER
    blot = fbm2(xx, zz, 180, 4, 500) - 0.5
    fib = noise2(xx * 6, zz * 0.7, 9, 501) - 0.5
    img *= (1 + 0.16 * blot + 0.04 * fib)[..., None]
    img *= (1 - 0.22 * np.clip((np.maximum(np.abs(xx), np.abs(zz)) - 430) / 82, 0, 1) ** 1.5)[..., None]
    # ---- teintes par nature du terrain
    def tint(mask, color, a):
        m = (mask.astype(np.float32) * a)[..., None]
        img[...] = img * (1 - m) + np.array(color, np.float32) * m
    tint(snow & ~water, (244, 236, 214), 0.6)
    tint((biome == B_FORET) & ~water, (150, 150, 96), 0.3)
    tint((biome == B_MARAIS) & ~water, (170, 164, 110), 0.3)
    tint((biome == B_LANDE) & ~water, (196, 160, 118), 0.22)
    tint((biome == B_PARC) & ~water, (206, 198, 130), 0.2)
    # relief : ombrage leger et courbes de niveau
    gz, gx = np.gradient(h)
    img *= np.clip(1.0 - 0.035 * (gx + gz), 0.8, 1.15)[..., None]
    lvl = np.floor(h / 8)
    cont = (np.abs(np.diff(lvl, axis=0, prepend=lvl[:1])) > 0) | (np.abs(np.diff(lvl, axis=1, prepend=lvl[:, :1])) > 0)
    lv3 = np.floor(h / 24)
    major = (np.abs(np.diff(lv3, axis=0, prepend=lv3[:1])) > 0) | (np.abs(np.diff(lv3, axis=1, prepend=lv3[:, :1])) > 0)
    _ink(img, cont & ~water, 0.2)
    _ink(img, major & ~water, 0.22)
    # ---- arbres : pointilles serres, plus sombres en foret
    u = rnd(xx.astype(np.int64), 3, zz.astype(np.int64), 502)
    tree_e = _edge(trees)
    tint(trees, (96, 104, 60), 0.34)
    _ink(img, trees & (u < 0.2), 0.42)
    _ink(img, tree_e, 0.2)
    # ---- eau : aplat, vagues, rivage a l'encre
    tint(water, (118, 132, 128), 0.5)
    tint(water, (60, 74, 84), 0.45 * depth)
    wave = water & (((zz + 3 * np.sin(xx / 6.0)).astype(np.int32) % 6) == 0) & (u < 0.75)
    _ink(img, wave, 0.3)
    shore = _edge(water)
    _ink(img, shore, 0.75)
    # marais : roseaux ; lande : touffes
    marsh = (biome == B_MARAIS) & ~water & ~trees
    _ink(img, marsh & (u > 0.985), 0.6)
    _ink(img, np.roll(marsh & (u > 0.985), -1, 0), 0.6)
    moor = (biome == B_LANDE) & ~trees
    _ink(img, moor & (u > 0.992), 0.5)
    # ---- hors de la zone jouable : parchemin assombri, double filet
    tint(r > 506, (150, 122, 84), 0.3)
    _ink(img, (np.abs(r - 501) < 1.2) | (np.abs(r - 507) < 0.7), 0.7)
    # ---- le chateau au-dessus du parc : silhouette hachuree
    tint(island, (236, 222, 186), 0.55)
    hatch = island & (((xx + zz).astype(np.int32) % 4) == 0)
    _ink(img, hatch, 0.25)
    _ink(img, _edge(island), 0.9)

    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    fond = im.copy()                                     # sans icone ni texte
    d = ImageDraw.Draw(im)
    pos = {}
    for name, s in SITES.items():
        pos[name] = (s["pos"][0] + N, s["pos"][1] + N)
        _icon(d, ICONES[name], *pos[name], s=9)
    icones = im.copy()
    # ---- noms et decor de la version complete
    f_lab, f_big, f_title = _font("Gabriola.ttf", 26), _font("Gabriola.ttf", 40), _font("palai.ttf", 46)
    ink = (58, 38, 22)
    for name, (px, py) in pos.items():
        label = NOMS[name]
        tw = d.textlength(label, font=f_lab)
        tx = px - tw / 2
        ty = py + 8 if name not in ("cercle_de_pierres", "tombeau_blanc", "saule_cogneur") else py - 34
        d.text((tx, ty), label, font=f_lab, fill=ink, stroke_width=2, stroke_fill=(232, 212, 168))
    for label, (bx, bz) in (("Forêt Interdite", (300, -330)), ("Montagnes", (-330, -300)), ("Lande", (-320, 330)),
                            ("Marais", (360, 60)), ("Lac Noir", (215, 236)), ("Poudlard", (25, -78))):
        tw = d.textlength(label, font=f_big)
        d.text((bx + N - tw / 2, bz + N - 20), label, font=f_big, fill=ink, stroke_width=2, stroke_fill=(232, 212, 168))
    d.text((26, 14), "Carte du Maraudeur", font=f_title, fill=ink, stroke_width=2, stroke_fill=(232, 212, 168))
    cx, cy = 2 * N - 74, 2 * N - 78                      # rose des vents
    for a, ln in ((0, 44), (90, 30), (180, 30), (270, 30), (45, 16), (135, 16), (225, 16), (315, 16)):
        ra = math.radians(a - 90)
        d.polygon([(cx + math.cos(ra) * ln, cy + math.sin(ra) * ln),
                   (cx + math.cos(ra + 1.57) * 5, cy + math.sin(ra + 1.57) * 5),
                   (cx + math.cos(ra - 1.57) * 5, cy + math.sin(ra - 1.57) * 5)], fill=ink if a % 90 == 0 else (120, 92, 60))
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=(232, 212, 168), outline=ink, width=2)
    d.text((cx - 9, cy - 82), "N", font=f_big, fill=ink)
    im.save(os.path.join(out, "maraudeur_complet_1024.png"))

    # ---- versions par bordure, pour l'affichage en jeu : disque de la zone jouable seulement,
    # transparent autour, filet d'encre sur le bord, icones grossies dessinees a la taille finale
    lines = ["# Carte du Maraudeur : images RONDES (disque de la zone jouable, transparent autour).",
             "# Emprise en blocs : le carre qui contient le disque ; pixel = (bloc - min) * taille / (max - min + 1).",
             "# Nord en haut (-z). Pas de drapeau sur la carte.", "", "images:"]
    for R in BORDERS:
        half = min(N, R)
        box = (N - half, N - half, N + half, N + half)
        for size in (128, 256, 512):
            base_tile = fond.crop(box).resize((size, size), Image.LANCZOS)
            if size <= 256:
                base_tile = base_tile.filter(ImageFilter.UnsharpMask(radius=1.2, percent=70, threshold=2))
            k = size / (2 * half)
            ic = base_tile.copy()
            di = ImageDraw.Draw(ic)
            s_ic = max(3, round(size * 0.022))
            for name, st in SITES.items():
                x, z = st["pos"]
                if math.hypot(x, z) > half - 6:
                    continue
                _icon(di, ICONES[name], (x + half) * k, (z + half) * k, s=s_ic)
            # masque rond lisse (sur-echantillonne) et filet d'encre
            ss = 4
            m = Image.new("L", (size * ss, size * ss), 0)
            ImageDraw.Draw(m).ellipse([0, 0, size * ss - 1, size * ss - 1], fill=255)
            m = m.resize((size, size), Image.LANCZOS)
            ring = Image.new("L", (size * ss, size * ss), 0)
            lw = max(1, round(size / 128)) * ss
            ImageDraw.Draw(ring).ellipse([lw // 2, lw // 2, size * ss - 1 - lw // 2, size * ss - 1 - lw // 2],
                                         outline=255, width=lw)
            ring = ring.resize((size, size), Image.LANCZOS)
            for suffix, t in (("", base_tile), ("_icones", ic)):
                t = t.convert("RGBA")
                t.paste(Image.new("RGBA", (size, size), (58, 38, 22, 255)), (0, 0), ring)
                t.putalpha(m)
                t.save(os.path.join(out, f"maraudeur_r{R}_{size}{suffix}.png"))
            lines.append(f"  maraudeur_r{R}_{size}: {{bordure: {R}, taille: {size}, forme: ronde, min: [{-half}, {-half}], "
                         f"max: [{half - 1}, {half - 1}], blocs-par-pixel: {2 * half / size:.3f}, taille-icone-px: {2 * s_ic}}}")
    lines += ["  maraudeur_complet_1024: {taille: 1024, min: [-512, -512], max: [511, 511], blocs-par-pixel: 1.0}", "",
              "# Structures : nom affiche, icone, position (x, z en blocs) ; et pixel dans chaque image de fond",
              "structures:"]
    for name, s in SITES.items():
        x, z = s["pos"]
        px = []
        for R in BORDERS:
            half = min(N, R)
            if math.hypot(x, z) <= half - 6:
                px.append(f"r{R}: [{(x + half) / (2 * half):.4f}, {(z + half) / (2 * half):.4f}]")
        lines.append(f"  {name}: {{nom: \"{NOMS[name]}\", icone: {ICONES[name]}, x: {x}, z: {z}, fraction: {{{', '.join(px)}}}}}")
    with open(os.path.join(out, "carte.yml"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    log(f"carte du Maraudeur : {len(os.listdir(out))} fichiers -> {out}")
    return out


def icones_seulement(log=print):
    """Redessine les maraudeur_r<R>_<taille>_icones.png a partir des fonds sans icone deja generes, sans refaire
    le monde : python carte_maraudeur.py icones"""
    out = os.path.join(OUT, "carte")
    for R in BORDERS:
        half = min(N, R)
        for size in (128, 256, 512):
            t = Image.open(os.path.join(out, f"maraudeur_r{R}_{size}.png")).convert("RGBA")
            alpha = t.getchannel("A")
            di = ImageDraw.Draw(t)
            k = size / (2 * half)
            s_ic = max(3, round(size * 0.022))
            for name, st in SITES.items():
                x, z = st["pos"]
                if math.hypot(x, z) > half - 6:
                    continue
                _icon(di, ICONES[name], (x + half) * k, (z + half) * k, s=s_ic)
            t.putalpha(alpha)
            t.save(os.path.join(out, f"maraudeur_r{R}_{size}_icones.png"))
    log(f"icones redessinees -> {out}")


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["icones"]:
        icones_seulement()
    else:
        print("usage : python carte_maraudeur.py icones   (la carte complete se fait par generer.py)")
