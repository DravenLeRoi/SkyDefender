#!/usr/bin/env python3
"""
Barre d'action (hotbar) et fond de l'inventaire du joueur, dans le style du menu des equipes : cadre dore, ciel de
nuit etoile, chateau, gemmes aux couleurs des quatre maisons.

Textures de Minecraft remplacees (dessinees a 2 pixels de texture par pixel d'ecran) :
  textures/gui/container/inventory.png            fond de l'inventaire (176 x 166 utiles sur 256 x 256)
  textures/gui/sprites/hud/hotbar.png             barre des neuf cases (182 x 22)
  textures/gui/sprites/hud/hotbar_selection.png   cadre de la case en main (24 x 23)
  textures/gui/sprites/hud/hotbar_offhand_left / _right.png   case de la seconde main (29 x 24)
Les positions des cases sont celles du jeu : rien d'autre ne bouge. Le titre « Artisanat » est ecrit par le jeu en
gris fonce, d'ou la plaque de parchemin derriere lui. La fenetre du personnage montre le chateau de l'illustration du
menu des equipes (sources/teams_kearraa.png).

Utilisation : python inventaire.py   (ecrit dans resourcepack/ et un apercu dans resourcepack/apercus/inventaire/)
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import icons as I

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
ART = TOOLS / "sources" / "teams_kearraa.png"
K = 2

SLOT_EDGE, SLOT_EDGE_DARK = "#8f6b34", "#5c4220"
SLOT_FILL_TOP, SLOT_FILL_BOT = "#1c1d49", "#13143a"
PANEL_TOP, PANEL_MID, PANEL_BOT = "#141a4a", "#2a2360", "#101233"
HOUSES = (("#c0302a", "#ff8a6a", "#5c0f0a"), ("#2c5fa8", "#8fc2ff", "#122a5c"),
          ("#2f8a4a", "#8cf0a0", "#0d3a1c"), ("#e0b040", "#fff0a0", "#7a5210"))     # rouge, bleu, vert, jaune


def rgb(h):
    return I.hexrgb(h) if isinstance(h, str) else tuple(h[:3])


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Art:
    """Toile en pixels d'ecran (flottants au demi-pixel), dessinee a K pixels de texture par pixel d'ecran."""

    def __init__(self, w, h, tex_w=None, tex_h=None):
        self.w, self.h = w, h
        self.img = Image.new("RGBA", ((tex_w or w) * K, (tex_h or h) * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def rect(self, x0, y0, x1, y1, col, a=255):
        """Rectangle [x0, x1[ x [y0, y1[ en pixels d'ecran."""
        ax, ay, bx, by = round(x0 * K), round(y0 * K), round(x1 * K) - 1, round(y1 * K) - 1
        if bx < ax or by < ay:
            return
        self.d.rectangle([ax, ay, bx, by], fill=rgb(col) + (a,))

    def px(self, x, y, col, a=255):
        """Un pixel de texture (demi-pixel d'ecran), coordonnees d'ecran."""
        self.img.putpixel((round(x * K), round(y * K)), rgb(col) + (a,))

    def clear(self, x0, y0, x1, y1):
        self.d.rectangle([round(x0 * K), round(y0 * K), round(x1 * K) - 1, round(y1 * K) - 1], fill=(0, 0, 0, 0))

    def vgrad(self, x0, y0, x1, y1, stops):
        """Degrade vertical : stops = [(t, couleur)] avec t de 0 a 1."""
        ya, yb = round(y0 * K), round(y1 * K)
        for y in range(ya, yb):
            t = (y - ya) / max(1, yb - ya - 1)
            for (t0, c0), (t1, c1) in zip(stops, stops[1:]):
                if t0 <= t <= t1:
                    col = mix(c0, c1, (t - t0) / max(1e-9, t1 - t0))
                    break
            self.d.line([round(x0 * K), y, round(x1 * K) - 1, y], fill=col + (255,))

    def paste(self, im, x, y):
        self.img.alpha_composite(im, (round(x * K), round(y * K)))


def stars(a: Art, x0, y0, x1, y1, n, seed, avoid=()):
    rng = random.Random(seed)
    for _ in range(n):
        x = rng.randrange(round(x0 * K), round(x1 * K)) / K
        y = rng.randrange(round(y0 * K), round(y1 * K)) / K
        if any(bx0 <= x < bx1 and by0 <= y < by1 for (bx0, by0, bx1, by1) in avoid):
            continue
        r = rng.random()
        a.px(x, y, I.NIGHT5 if r > 0.8 else I.NIGHT4 if r > 0.45 else I.NIGHT3, 255 if r > 0.45 else 200)
        if r > 0.93:                                    # etoile a quatre branches
            for (dx, dy) in ((0.5, 0), (-0.5, 0), (0, 0.5), (0, -0.5)):
                if x0 <= x + dx < x1 and y0 <= y + dy < y1:
                    a.px(x + dx, y + dy, I.NIGHT4, 170)


def slot(a: Art, x, y, size=18, lit=False):
    """Case : cadre de 1 pixel d'ecran (laiton), fond bleu nuit, ombre en haut a gauche. (x, y) = coin du cadre."""
    a.rect(x, y, x + size, y + size, SLOT_EDGE_DARK)
    a.rect(x, y, x + size - 0.5, y + size - 0.5, SLOT_EDGE)
    a.rect(x + 0.5, y + 0.5, x + size - 0.5, y + size - 0.5, SLOT_EDGE_DARK)
    a.vgrad(x + 1, y + 1, x + size - 1, y + size - 1, [(0, SLOT_FILL_TOP), (1, SLOT_FILL_BOT)])
    a.rect(x + 1, y + 1, x + size - 1, y + 1.5, I.NIGHT0)                  # ombre interieure
    a.rect(x + 1, y + 1, x + 1.5, y + size - 1, I.NIGHT0)
    a.rect(x + 1.5, y + size - 1.5, x + size - 1, y + size - 1, "#2b2e6a")  # reflet en bas a droite
    a.rect(x + size - 1.5, y + 1.5, x + size - 1, y + size - 1, "#2b2e6a")
    if lit:
        a.rect(x, y, x + size, y + 0.5, I.GOLD2)
        a.rect(x, y, x + 0.5, y + size, I.GOLD2)


def gem(a: Art, cx, cy, colors, r=2.0):
    """Gemme en losange sertie d'or, centree en (cx, cy)."""
    mid, light, dark = colors
    n = round(r * K)
    for j in range(-n - 1, n + 2):
        for i in range(-n - 1, n + 2):
            d = abs(i) + abs(j)
            x, y = cx + i / K, cy + j / K
            if d <= n - 1:
                col = light if (i + j < -n * 0.45) else dark if (i + j > n * 0.6) else mid
                a.px(x, y, col)
            elif d == n:
                a.px(x, y, I.GOLD2 if i + j <= 0 else I.GOLD1)
            elif d == n + 1:
                a.px(x, y, I.GOLD0)
    a.px(cx - 0.5, cy - 0.5, "#ffffff")


def gold_frame(a: Art, x0, y0, x1, y1):
    """Cadre dore biseaute de 3,5 pixels d'ecran autour de [x0, x1[ x [y0, y1[."""
    a.rect(x0, y0, x1, y1, I.NIGHT0)
    a.rect(x0 + 0.5, y0 + 0.5, x1 - 0.5, y1 - 0.5, I.GOLD0)
    a.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, I.GOLD1)
    a.rect(x0 + 1, y0 + 1, x1 - 1.5, y1 - 1.5, I.GOLD2)
    a.rect(x0 + 1, y0 + 1, x1 - 2, y0 + 1.5, I.GOLD3)                      # reflet haut et gauche
    a.rect(x0 + 1, y0 + 1, x0 + 1.5, y1 - 2, I.GOLD3)
    a.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, I.GOLD1)
    a.rect(x0 + 2.5, y0 + 2.5, x1 - 2.5, y1 - 2.5, I.GOLD0)
    a.rect(x0 + 3, y0 + 3, x1 - 3, y1 - 3, I.WOOD0)
    a.rect(x0 + 3.5, y0 + 3.5, x1 - 3.5, y1 - 3.5, I.NIGHT0)


def hallows(a: Art, cx, cy, s=4.5):
    """Petit signe des Reliques de la Mort (triangle, cercle, trait), en or."""
    import math
    top, left, right = (cx, cy - s), (cx - s * 0.95, cy + s * 0.75), (cx + s * 0.95, cy + s * 0.75)
    pts = [tuple(round(v * K) for v in p) for p in (top, left, right)]
    a.d.line([pts[0], pts[1], pts[2], pts[0]], fill=rgb(I.GOLD2) + (255,), width=1)
    r = s * 0.42
    a.d.ellipse([round((cx - r) * K), round((cy + s * 0.75 - 2 * r) * K), round((cx + r) * K), round((cy + s * 0.75) * K)],
                outline=rgb(I.GOLD3) + (255,))
    a.d.line([round(cx * K), round((cy - s) * K), round(cx * K), round((cy + s * 0.75) * K)], fill=rgb(I.GOLD3) + (255,))


def scenery(a: Art):
    """Bas du panneau du haut, a droite de la fenetre : croissant de lune, deux lignes de cretes, sapins."""
    import math
    rng = random.Random(21)
    # croissant de lune
    mx, my, r = 84.5, 24.5, 4.0
    for j in range(-9, 10):
        for i in range(-9, 10):
            x, y = mx + i / K, my + j / K
            if math.hypot(i / K, j / K) <= r and math.hypot(i / K - 1.6, j / K + 1.1) > r - 0.4:
                a.px(x, y, "#fff3cf" if math.hypot(i / K + 1, j / K - 0.5) < r - 0.6 else "#e0c98a")
    # cretes lointaines puis proches (x 78..172), sapins sur la plus proche
    for (base, amp, col, seed) in ((70.0, 5.0, "#33286a", 3), (75.0, 3.5, "#1d1a4c", 5)):
        rr = random.Random(seed)
        ph = [rr.uniform(0, 6.28) for _ in range(3)]
        for xi in range(78 * K, 173 * K):
            x = xi / K
            h = base - amp * (0.5 * math.sin(x * 0.11 + ph[0]) + 0.3 * math.sin(x * 0.27 + ph[1]) + 0.2 * math.sin(x * 0.63 + ph[2]) + 0.6)
            a.rect(x, max(60, h), x + 0.5, 80, col)
    for cx in (80.5, 86, 92.5, 131, 138.5, 146, 166.5, 170):
        hgt = rng.choice((5.5, 6.5, 7.5))
        for k in range(int(hgt * K)):
            w = 0.25 + (k / K) * 0.42
            y = 79.5 - hgt + k / K
            a.rect(cx - w, y, cx + w, y + 0.5, "#0f2a2c" if k % 3 else "#16403a")


def castle_window(w, h) -> Image.Image:
    """Le chateau de l'illustration des equipes, cadre pour tenir derriere le personnage (w x h pixels d'ecran)."""
    art = Image.open(ART).convert("RGBA")
    x0, y0 = 169, 127
    crop = art.crop((x0, y0, x0 + w, y0 + h))
    return crop.resize((w * K, h * K), Image.NEAREST)


# ============================================================================================
#  Inventaire
# ============================================================================================

ARMOR = [(7, 7), (7, 25), (7, 43), (7, 61)]
OFFHAND = (76, 61)
CRAFT = [(97, 17), (115, 17), (97, 35), (115, 35)]
RESULT = (153, 27)
MAIN = [(7 + 18 * c, 83 + 18 * r) for r in range(3) for c in range(9)]
HOTBAR = [(7 + 18 * c, 141) for c in range(9)]
PLAYER = (25, 7, 77, 79)                 # cadre de la fenetre du personnage (bord compris)


def inventory() -> Image.Image:
    a = Art(176, 166, 256, 256)
    gold_frame(a, 0, 0, 176, 166)
    # fond : ciel de nuit en haut (bleu vers violet), nuit profonde derriere les cases du bas
    a.vgrad(3.5, 3.5, 172.5, 80, [(0, PANEL_TOP), (0.7, PANEL_MID), (1, "#3a2a6a")])
    a.vgrad(3.5, 81.5, 172.5, 162.5, [(0, "#191a48"), (1, PANEL_BOT)])
    boxes = [(x, y, x + 18, y + 18) for (x, y) in ARMOR + CRAFT + [OFFHAND, RESULT]] + [PLAYER, (94, 4, 173, 16)]
    stars(a, 4, 4, 172, 80, 70, 7, avoid=boxes)
    scenery(a)
    stars(a, 4, 82, 172, 162, 26, 8, avoid=[(x, y, x + 18, y + 18) for (x, y) in MAIN + HOTBAR])
    # liseres : entre le haut et les cases, entre les cases et la barre d'action
    for y in (80, 138.5):
        a.rect(3.5, y, 172.5, y + 0.5, I.GOLD0)
        a.rect(3.5, y + 0.5, 172.5, y + 1, I.GOLD2 if y == 80 else I.GOLD1)
        a.rect(3.5, y + 1, 172.5, y + 1.5, I.GOLD0)
    # fenetre du personnage : le chateau sous les etoiles, dans un cadre dore
    px0, py0, px1, py1 = PLAYER
    a.rect(px0, py0, px1, py1, I.NIGHT0)
    a.rect(px0 + 0.5, py0 + 0.5, px1 - 0.5, py1 - 0.5, I.GOLD1)
    a.rect(px0 + 0.5, py0 + 0.5, px1 - 1, py1 - 1, I.GOLD2)
    a.rect(px0 + 1, py0 + 1, px1 - 1, py1 - 1, I.NIGHT0)
    a.paste(castle_window(px1 - px0 - 3, py1 - py0 - 3), px0 + 1.5, py0 + 1.5)
    # leger voile sombre en bas, pour que les pieds du personnage se detachent
    veil = Image.new("RGBA", ((px1 - px0 - 3) * K, 14 * K), (0, 0, 0, 0))
    vd = ImageDraw.Draw(veil)
    for j in range(14 * K):
        vd.line([0, j, veil.width, j], fill=(11, 13, 36, round(110 * j / (14 * K))))
    a.paste(veil, px0 + 1.5, py1 - 1.5 - 14)
    for (x, y) in ARMOR + [OFFHAND] + CRAFT + MAIN + HOTBAR:
        slot(a, x, y)
    # case du resultat : plus grande (26 x 26 a l'ecran), bordee d'or
    rx, ry = RESULT
    a.rect(rx - 4.5, ry - 4.5, rx + 22.5, ry + 22.5, I.NIGHT0)
    a.rect(rx - 4, ry - 4, rx + 22, ry + 22, I.GOLD1)
    a.rect(rx - 4, ry - 4, rx + 21.5, ry + 21.5, I.GOLD2)
    a.rect(rx - 3.5, ry - 3.5, rx + 21.5, ry + 21.5, I.GOLD0)
    a.vgrad(rx - 3, ry - 3, rx + 21, ry + 21, [(0, SLOT_FILL_TOP), (1, SLOT_FILL_BOT)])
    a.rect(rx - 3, ry - 3, rx + 21, ry - 2.5, I.NIGHT0)
    a.rect(rx - 3, ry - 3, rx - 2.5, ry + 21, I.NIGHT0)
    # fleche de fabrication, en or
    ax, ay = 134.5, 36
    a.rect(ax, ay - 1.5, ax + 9, ay + 1.5, I.GOLD0)
    a.rect(ax + 0.5, ay - 1, ax + 9, ay + 1, I.GOLD2)
    a.rect(ax + 0.5, ay - 1, ax + 9, ay - 0.5, I.GOLD3)
    for i in range(12):                                   # pointe
        hh = 5.5 - i * 0.5
        if hh <= 0:
            break
        a.rect(ax + 9 + i * 0.5, ay - hh, ax + 9.5 + i * 0.5, ay + hh, I.GOLD2 if i else I.GOLD0)
        a.px(ax + 9 + i * 0.5, ay - hh, I.GOLD3)
        a.px(ax + 9 + i * 0.5, ay + hh - 0.5, I.GOLD0)
    # plaque de parchemin derriere le titre ecrit par le jeu (gris fonce, a partir de x = 97, y = 8)
    tx0, ty0, tx1, ty1 = 94.5, 5, 172, 16
    a.rect(tx0, ty0, tx1, ty1, I.WOOD0)
    a.rect(tx0 + 0.5, ty0 + 0.5, tx1 - 0.5, ty1 - 0.5, I.WOOD3)
    a.vgrad(tx0 + 1, ty0 + 1, tx1 - 1, ty1 - 1, [(0, I.PARCH), (1, "#dcc08a")])
    a.rect(tx0 + 1, ty0 + 1, tx1 - 1, ty0 + 1.5, "#fff3cf")
    # gemmes des quatre maisons aux angles, signe des Reliques au milieu du lisere
    for (cx, cy), col in zip(((3.5, 3.5), (172.5, 3.5), (3.5, 162.5), (172.5, 162.5)), HOUSES):
        gem(a, cx, cy, col, 2.5)
    a.rect(81, 76.5, 95, 84.5, I.NIGHT0)
    a.rect(81.5, 77, 94.5, 84, I.GOLD0)
    a.vgrad(82, 77.5, 94, 83.5, [(0, "#241d55"), (1, "#15153c")])
    hallows(a, 88, 80.8, 3.0)
    # coins du cadre a pans coupes (transparents), comme le fond d'origine
    for (x, y) in ((0, 0), (175.5, 0), (0, 165.5), (175.5, 165.5)):
        a.clear(x, y, x + 0.5, y + 0.5)
    return a.img


# ============================================================================================
#  Barre d'action
# ============================================================================================

def hotbar() -> Image.Image:
    a = Art(182, 22)
    a.rect(0, 0, 182, 22, I.NIGHT0)
    a.rect(0.5, 0.5, 181.5, 21.5, I.GOLD1)
    a.rect(0.5, 0.5, 181, 21, I.GOLD2)
    a.rect(0.5, 0.5, 181, 1, I.GOLD3)
    a.rect(1, 1, 181, 21, I.GOLD0)
    a.rect(1.5, 1.5, 180.5, 20.5, I.NIGHT0)
    for i in range(9):
        x = 1 + 20 * i
        a.vgrad(x + 1, 2, x + 19, 20, [(0, "#1f2050"), (1, "#121338")])
        a.rect(x + 1, 2, x + 19, 2.5, "#0b0d24")
        a.rect(x + 1, 2, x + 1.5, 20, "#0b0d24")
        a.rect(x + 1.5, 19.5, x + 19, 20, "#2d3070")
        if i:                                               # montant de laiton entre deux cases
            a.rect(x - 0.5, 1.5, x + 1, 20.5, SLOT_EDGE_DARK)
            a.rect(x, 1.5, x + 0.5, 20.5, SLOT_EDGE)
            for yy in (1.5, 19.5):                          # rivets
                a.rect(x - 0.5, yy, x + 1, yy + 1, I.GOLD1)
                a.px(x, yy, I.GOLD3)
    for (cx, col) in ((1, HOUSES[0]), (181, HOUSES[1])):
        pass
    return a.img


def selection() -> Image.Image:
    """Cadre de la case en main : or clair, epais de 2 pixels, coins renforces. Le centre reste transparent."""
    a = Art(24, 23)
    a.rect(0, 0, 24, 23, I.NIGHT0)
    a.rect(0.5, 0.5, 23.5, 23, I.GOLD1)
    a.rect(0.5, 0.5, 23, 23, I.GOLD3)
    a.rect(1, 1, 23, 23, I.GOLD2)
    a.rect(1.5, 1.5, 22.5, 23, I.GOLD1)
    a.rect(2, 2, 22, 23, I.GOLD0)
    a.rect(2.5, 2.5, 21.5, 23, I.NIGHT0)
    a.clear(3, 3, 21, 23)
    a.clear(3, 21, 21, 23)
    # le sprite du jeu n'a pas de bord bas (23 de haut) : on ferme quand meme le cadre sur sa derniere ligne
    a.rect(0, 22, 24, 23, I.NIGHT0)
    a.rect(0.5, 21.5, 23.5, 22.5, I.GOLD1)
    a.rect(0.5, 21, 23, 22, I.GOLD2)
    a.rect(2.5, 20.5, 21.5, 21, I.NIGHT0)
    a.clear(3, 3, 21, 20.5)
    for (x, y) in ((0.5, 0.5), (21, 0.5), (0.5, 19.5), (21, 19.5)):       # coins
        a.rect(x, y, x + 2.5, y + 2.5, I.GOLD3)
        a.rect(x + 0.5, y + 0.5, x + 2.5, y + 2.5, I.GOLD2)
        a.px(x + 1, y + 1, "#ffffff")
    return a.img


def offhand(left: bool) -> Image.Image:
    """Case de la seconde main : meme facture que la barre. Le jeu la dessine a 29 x 24, la case (22 x 22) cote barre."""
    a = Art(29, 24)
    x0 = 0 if left else 7
    a.rect(x0, 1, x0 + 22, 23, I.NIGHT0)
    a.rect(x0 + 0.5, 1.5, x0 + 21.5, 22.5, I.GOLD1)
    a.rect(x0 + 0.5, 1.5, x0 + 21, 22, I.GOLD2)
    a.rect(x0 + 0.5, 1.5, x0 + 21, 2, I.GOLD3)
    a.rect(x0 + 1, 2, x0 + 21, 22, I.GOLD0)
    a.rect(x0 + 1.5, 2.5, x0 + 20.5, 21.5, I.NIGHT0)
    a.vgrad(x0 + 2, 3, x0 + 20, 21, [(0, "#1f2050"), (1, "#121338")])
    a.rect(x0 + 2, 3, x0 + 20, 3.5, "#0b0d24")
    a.rect(x0 + 2, 3, x0 + 2.5, 21, "#0b0d24")
    a.rect(x0 + 2.5, 20.5, x0 + 20, 21, "#2d3070")
    for (x, y) in ((x0, 1), (x0 + 21.5, 1), (x0, 22.5), (x0 + 21.5, 22.5)):     # angles adoucis
        a.clear(x, y, x + 0.5, y + 0.5)
    return a.img


# ============================================================================================
#  Construction et apercu
# ============================================================================================

def build(pack: Path, previews: Path | None = None) -> list[str]:
    gui = pack / "assets" / "minecraft" / "textures" / "gui"
    out = {
        gui / "container" / "inventory.png": inventory(),
        gui / "sprites" / "hud" / "hotbar.png": hotbar(),
        gui / "sprites" / "hud" / "hotbar_selection.png": selection(),
        gui / "sprites" / "hud" / "hotbar_offhand_left.png": offhand(True),
        gui / "sprites" / "hud" / "hotbar_offhand_right.png": offhand(False),
    }
    for path, img in out.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        img.save(path)
    if previews is not None:
        d = previews / "inventaire"
        d.mkdir(parents=True, exist_ok=True)
        S = 3
        inv = out[gui / "container" / "inventory.png"].crop((0, 0, 176 * K, 166 * K))
        sheet = Image.new("RGBA", ((176 + 20) * K, (166 + 60) * K), (38, 44, 58, 255))
        sheet.alpha_composite(inv, (10 * K, 8 * K))
        hb = out[gui / "sprites" / "hud" / "hotbar.png"]
        sheet.alpha_composite(out[gui / "sprites" / "hud" / "hotbar_offhand_left.png"], ((7 - 29 + 0) * K + 22 * K, (166 + 26) * K))
        sheet.alpha_composite(hb, (7 * K, (166 + 27) * K))
        sheet.alpha_composite(out[gui / "sprites" / "hud" / "hotbar_selection.png"], ((7 - 1 + 40) * K, (166 + 26) * K))
        sheet = sheet.resize((sheet.width * S // 2 * 2 // 2, sheet.height * S // 2 * 2 // 2), Image.NEAREST)
        sheet.save(d / "inventaire.png")
    return [str(p.relative_to(pack)) for p in out]


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    done = build(ROOT / "resourcepack", ROOT / "resourcepack" / "apercus")
    print("ecrit :", ", ".join(done))
