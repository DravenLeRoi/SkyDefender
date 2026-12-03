"""
Icônes 2D du pack SkyDefender (32×32), dessinées en code avec la palette skydefender.hex.

Méthode : chaque icône est tracée en formes simples sur une toile 8× plus grande (coordonnées en
pixels finaux, flottantes), puis réduite cellule par cellule en gardant la couleur dominante :
des pixels nets, sans flou, toujours dans la palette. Un contour sombre d'un pixel est ajouté
autour du sujet pour qu'il se lise sur n'importe quel fond.

  spell_icon(id)         -> icône d'un sort : médaillon « ciel nocturne », anneau de la couleur
                            de sa famille, symbole du sort par-dessus
  locked(icon)           -> variante verrouillée (grisée + cadenas)
  MENU_ICONS             -> icônes des menus (livre, retour, coût...)
"""
from __future__ import annotations

import math
from collections import Counter

from PIL import Image, ImageDraw

SS = 8          # suréchantillonnage
SIZE = 32

# ---- palette (tools/pixelart/palettes/skydefender.hex) ----------------------------------------
NIGHT0, NIGHT1, NIGHT2, NIGHT3, NIGHT4, NIGHT5, NIGHT6 = (
    "#0b0d24", "#171b45", "#26306e", "#3d55a8", "#6d93dc", "#b4d4ff", "#f4f8ff")
WOOD0, WOOD1, WOOD2, WOOD3, WOOD4, PARCH = "#2a1810", "#4a2c1c", "#74462a", "#a5703e", "#d9a866", "#f3dca6"
GOLD0, GOLD1, GOLD2, GOLD3 = "#5a3a0c", "#a8741c", "#e0b040", "#fff0a0"
STONE0, STONE1, STONE2, STONE3 = "#2b2d33", "#54575f", "#8a8d93", "#c3c5c8"
FIRE0, FIRE1, FIRE2, FIRE3 = "#5c0f0a", "#b5301a", "#f2702a", "#ffc94a"
ICE0, ICE1, ICE2 = "#13506e", "#3fa6d6", "#a8ecff"
GREEN0, GREEN1, GREEN2 = "#0d2e17", "#1f8a3e", "#7cf58a"
SHADOW0, SHADOW1, SHADOW2 = "#2a0f3e", "#6a2fa0", "#b97cf0"
PINK0, PINK1, PINK2 = "#8a1f4c", "#e05a90", "#ffc0dc"
WIND0, WIND1 = "#1c4a3a", "#5aa88a"
WHITE = NIGHT6
OUTLINE = NIGHT0

# Familles de sorts (Spell.Type) : (sombre, moyen, clair)
FAMILIES = {
    "OFFENSIVE": (FIRE0, FIRE1, FIRE2),
    "DEFENSIVE": (GOLD0, GOLD1, GOLD2),
    "CONTROL": (SHADOW0, SHADOW1, SHADOW2),
    "MOBILITY": (ICE0, ICE1, ICE2),
    "SKYVENCE": (PINK0, PINK1, PINK2),
}


# ============================================================================================
#  Toile suréchantillonnée
# ============================================================================================

class Canvas:
    def __init__(self, size: int = SIZE):
        self.size = size
        self.img = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    @staticmethod
    def _p(x, y):
        return (x * SS, y * SS)

    def ellipse(self, cx, cy, rx, ry, fill):
        self.d.ellipse([(cx - rx) * SS, (cy - ry) * SS, (cx + rx) * SS - 1, (cy + ry) * SS - 1], fill=fill)

    def circle(self, cx, cy, r, fill):
        self.ellipse(cx, cy, r, r, fill)

    def rect(self, x0, y0, x1, y1, fill):
        self.d.rectangle([x0 * SS, y0 * SS, x1 * SS - 1, y1 * SS - 1], fill=fill)

    def poly(self, pts, fill):
        self.d.polygon([self._p(*p) for p in pts], fill=fill)

    def line(self, pts, width, fill, round_caps=True):
        sp = [self._p(*p) for p in pts]
        self.d.line(sp, fill=fill, width=max(1, int(width * SS)), joint="curve")
        if round_caps:
            for (x, y) in pts:
                self.circle(x, y, width / 2, fill)

    def arc(self, cx, cy, r, a0, a1, width, fill, steps=40):
        """Arc épais (angles en degrés, 0 = droite, sens horaire à l'écran)."""
        pts = [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
                cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / steps))) for i in range(steps + 1)]
        self.line(pts, width, fill)

    def ring(self, cx, cy, r_out, r_in, fill):
        """Anneau plein (dessine r_out puis efface r_in : à utiliser sur une couche vide)."""
        self.circle(cx, cy, r_out, fill)
        self.circle(cx, cy, r_in, (0, 0, 0, 0))

    def star(self, cx, cy, r_out, r_in, fill, points=4, rot=-90):
        pts = []
        for i in range(points * 2):
            r = r_out if i % 2 == 0 else r_in
            a = math.radians(rot + i * 180 / points)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, fill)

    def px(self, x, y, fill):
        """Un pixel final exact."""
        self.rect(x, y, x + 1, y + 1, fill)

    def paste(self, other: "Canvas"):
        self.img.alpha_composite(other.img)

    # ---- réduction --------------------------------------------------------------------------
    def reduce(self, outline: str | None = OUTLINE, coverage: float = 0.45) -> Image.Image:
        big = self.img.load()
        out = Image.new("RGBA", (self.size, self.size), (0, 0, 0, 0))
        o = out.load()
        need = SS * SS * coverage
        for y in range(self.size):
            for x in range(self.size):
                cnt = Counter()
                for yy in range(y * SS, y * SS + SS):
                    for xx in range(x * SS, x * SS + SS):
                        c = big[xx, yy]
                        if c[3] > 127:
                            cnt[c[:3]] += 1
                if sum(cnt.values()) >= need:
                    o[x, y] = cnt.most_common(1)[0][0] + (255,)
        if outline:
            out = add_outline(out, outline)
        return out


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def add_outline(img: Image.Image, color: str) -> Image.Image:
    w, h = img.size
    src = img.load()
    out = img.copy()
    o = out.load()
    c = hexrgb(color) + (255,)
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0 and any(0 <= x + dx < w and 0 <= y + dy < h and src[x + dx, y + dy][3]
                                         for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                o[x, y] = c
    return out


# ============================================================================================
#  Médaillon des sorts
# ============================================================================================

STARS = [(8, 11, NIGHT4), (23, 9, NIGHT5), (24, 22, NIGHT4), (9, 22, NIGHT3), (16, 6, NIGHT3), (20, 25, NIGHT3)]


def medallion(family: str, stars: bool = True) -> Canvas:
    dark, mid, light = FAMILIES[family]
    c = Canvas()
    c.circle(16, 16, 15, dark)
    # anneau éclairé en haut à gauche
    c.circle(15.6, 15.6, 14.2, light)
    c.circle(16.4, 16.4, 14.2, mid)
    c.circle(16, 16, 13.6, mid)
    # rivets aux quatre points cardinaux
    for (x, y) in ((16, 2.4), (16, 29.6), (2.4, 16), (29.6, 16)):
        c.circle(x, y, 1.05, light)
    # fond de ciel nocturne
    c.circle(16, 16, 12.2, NIGHT0)
    c.circle(16, 16, 11.4, NIGHT1)
    c.circle(14.6, 14.6, 8.5, NIGHT2)
    c.circle(16.6, 16.6, 8.2, NIGHT1)
    if stars:
        for (x, y, col) in STARS:
            c.px(x, y, col)
    return c


# ============================================================================================
#  Symboles des sorts (coordonnées en pixels finaux, toile 32×32)
# ============================================================================================

def sym_accio(c: Canvas):
    # aimant d'attraction (argent, pointes violettes) qui tire un objet doré vers lui
    c.arc(12.5, 14.5, 6.2, 90, 270, 4.6, STONE0)
    c.arc(12.5, 14.5, 6.2, 90, 270, 3.0, STONE3)
    c.arc(12.5, 14.5, 6.2, 130, 230, 1.0, WHITE)
    for y in (8.3, 20.7):
        c.rect(12.3, y - 2.3, 16.8, y + 2.3, STONE0)
        c.rect(12.5, y - 1.5, 13.6, y + 1.5, STONE3)
        c.rect(13.6, y - 1.5, 16.2, y + 1.5, SHADOW2)
    # arcs d'attraction et objet attiré
    c.arc(17, 14.5, 4.0, -40, 40, 1.0, SHADOW2)
    c.arc(17, 14.5, 6.6, -35, 35, 1.0, SHADOW1)
    c.star(24.5, 14.5, 4.4, 1.5, GOLD2)
    c.star(24.5, 14.5, 2.4, 0.8, GOLD3)
    for y in (11.2, 17.8):
        c.line([(27.5, y), (29, y)], 0.9, GOLD3)


def sym_apparition(c: Canvas):
    # silhouette spectrale qui surgit dans un tourbillon bleu, cible rouge marquée
    c.arc(13.5, 18, 7, 120, 380, 1.6, ICE1)
    c.arc(13.5, 18, 4.4, 160, 420, 1.2, ICE2)
    c.circle(13.5, 11.5, 3.0, ICE2)          # tête
    c.poly([(9.8, 23.5), (11, 14.5), (16, 14.5), (17.2, 23.5), (15, 21.8), (13.5, 23.8), (12, 21.8)], ICE2)
    c.circle(12.4, 11.3, 0.7, NIGHT1)
    c.circle(14.6, 11.3, 0.7, NIGHT1)
    # marque de cible
    c.circle(22.5, 21.5, 4.2, FIRE1)
    c.circle(22.5, 21.5, 2.9, NIGHT1)
    c.circle(22.5, 21.5, 1.5, FIRE2)
    c.rect(22, 15.6, 23, 17.6, FIRE2)
    c.rect(22, 25.4, 23, 27.4, FIRE2)
    c.rect(16.6, 21, 18.6, 22, FIRE2)
    c.rect(26.4, 21, 28.4, 22, FIRE2)


def sym_avada(c: Canvas):
    # crâne vert entouré d'un halo maléfique
    c.circle(16, 15.5, 9.5, GREEN0)
    c.circle(16, 14, 7.2, GREEN1)
    c.rect(11.5, 17, 20.5, 23.5, GREEN1)
    c.circle(15.2, 13.2, 6.0, GREEN2)
    c.rect(12.5, 17, 19.5, 22.5, GREEN2)
    # orbites et nez
    c.ellipse(13.2, 15.6, 2.0, 2.2, GREEN0)
    c.ellipse(18.8, 15.6, 2.0, 2.2, GREEN0)
    c.px(13, 15, WHITE)
    c.px(18, 15, WHITE)
    c.poly([(16, 18.2), (15, 20.2), (17, 20.2)], GREEN0)
    # dents
    for x in (13, 15, 17, 19):
        c.rect(x, 21.5, x + 1, 23.5, GREEN0)
    c.rect(12.5, 23.5, 19.5, 24.3, GREEN1)


def sym_episkey(c: Canvas):
    # croix de soin rose, cercle de soin et étincelles
    c.rect(13, 6.5, 19, 21.5, PINK0)
    c.rect(8.5, 11, 23.5, 17, PINK0)
    c.rect(14, 7.5, 18, 20.5, PINK1)
    c.rect(9.5, 12, 22.5, 16, PINK1)
    c.rect(14, 7.5, 15.5, 20.5, PINK2)
    c.rect(9.5, 12, 22.5, 13.3, PINK2)
    c.star(24.5, 7.5, 2.8, 0.8, WHITE)
    c.star(7.5, 21, 2.4, 0.7, PINK2)
    c.star(23.5, 23.5, 1.8, 0.6, WHITE)


def sym_fireball(c: Canvas):
    # boule de feu en diagonale, traînée de plumes de flammes (le phénix)
    tail = [((22, 10), 6.2, FIRE1), ((19.5, 12.5), 5.8, FIRE1), ((16.5, 15.5), 5.6, FIRE2)]
    for (x, y), r, col in tail:
        c.circle(x, y, r * 0.55, col)
    c.poly([(27, 4.5), (17, 12), (21, 15.5)], FIRE1)
    c.poly([(29, 9.5), (19, 15), (22, 18)], FIRE1)
    c.poly([(23, 3.5), (15.5, 11.5), (18.5, 13.5)], FIRE2)
    c.poly([(26.5, 8.5), (18, 14), (20, 16.5)], FIRE2)
    c.circle(13, 19, 7.2, FIRE1)
    c.circle(12.4, 19.6, 6.0, FIRE2)
    c.circle(11.8, 20.2, 4.2, FIRE3)
    c.circle(11.2, 20.8, 2.2, WHITE)


def sym_imobulus(c: Canvas):
    # flocon de glace à six branches
    cx, cy = 16, 16
    for k in range(6):
        a = math.radians(90 + k * 60)
        ex, ey = cx + 10.5 * math.cos(a), cy + 10.5 * math.sin(a)
        c.line([(cx, cy), (ex, ey)], 2.4, ICE0)
    for k in range(6):
        a = math.radians(90 + k * 60)
        ex, ey = cx + 10 * math.cos(a), cy + 10 * math.sin(a)
        c.line([(cx, cy), (ex, ey)], 1.3, ICE2)
        for t, ln in ((0.55, 3.4), (0.8, 2.2)):
            bx, by = cx + 10 * t * math.cos(a), cy + 10 * t * math.sin(a)
            for s in (-1, 1):
                b = a + s * math.radians(50)
                c.line([(bx, by), (bx + ln * math.cos(b), by + ln * math.sin(b))], 1.1, ICE1)
    c.star(cx, cy, 3.6, 1.6, ICE2, points=6, rot=-90)
    c.circle(cx, cy, 1.3, WHITE)


def sym_fulgur(c: Canvas):
    # éclair en zigzag, cœur blanc-bleu
    bolt = [(19.5, 3.5), (9.5, 17), (15, 17), (11.5, 28.5), (23, 13), (17, 13), (21.5, 3.5)]
    c.poly([(x + 0.8, y + 0.8) for x, y in bolt], ICE0)
    c.poly(bolt, ICE1)
    inner = [(19.6, 5.2), (11.8, 15.8), (16.6, 15.8), (13.8, 24.8), (21, 14.2), (15.6, 14.2), (19.9, 5.2)]
    c.poly(inner, ICE2)
    c.line([(18.8, 6.5), (13.5, 14.2)], 0.9, WHITE)
    c.star(7, 9, 2.4, 0.7, GOLD3)
    c.star(25, 24, 2.0, 0.6, ICE2)


def sym_lumos(c: Canvas):
    # œil qui voit tout, rayons dorés
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        c.line([(16 + 8.2 * math.cos(a), 16 + 8.2 * math.sin(a)),
                (16 + 11.2 * math.cos(a), 16 + 11.2 * math.sin(a))], 1.3, GOLD2)
    eye = [(5.5, 16), (9, 12), (16, 9.6), (23, 12), (26.5, 16), (23, 20), (16, 22.4), (9, 20)]
    c.poly(eye, GOLD1)
    c.poly([(7.2, 16), (10, 12.9), (16, 11), (22, 12.9), (24.8, 16), (22, 19.1), (16, 21), (10, 19.1)], GOLD3)
    c.circle(16, 16, 4.6, NIGHT3)
    c.circle(16, 16, 3.4, NIGHT4)
    c.circle(16, 16, 1.9, NIGHT0)
    c.px(14, 14, WHITE)
    c.px(15, 14, WHITE)


def sym_umbra(c: Canvas):
    # portail d'ombre ovale, spirale violette
    c.ellipse(16, 16, 8.2, 11.5, SHADOW0)
    c.ellipse(16, 16, 7.0, 10.3, SHADOW1)
    c.ellipse(16, 16, 5.2, 8.3, SHADOW0)
    c.arc(16, 16, 5.0, -90, 200, 1.3, SHADOW2)
    c.arc(16, 16, 2.6, 90, 380, 1.1, SHADOW2)
    c.circle(16, 16, 1.2, PINK2)
    for (x, y) in ((7.2, 9), (25, 12), (8, 24), (24.5, 23)):
        c.circle(x, y, 1.0, SHADOW2)


def sym_protego(c: Canvas):
    # bouclier à reflet, bord doré
    shield = [(16, 4.5), (25.5, 8), (25, 17), (21, 23.5), (16, 27.5), (11, 23.5), (7, 17), (6.5, 8)]
    c.poly(shield, GOLD1)
    c.poly([(16, 6.4), (23.8, 9.3), (23.3, 16.6), (19.9, 22.3), (16, 25.4), (12.1, 22.3), (8.7, 16.6), (8.2, 9.3)], GOLD2)
    c.poly([(16, 8.2), (22.2, 10.6), (21.8, 16.2), (18.9, 21.2), (16, 23.4), (13.1, 21.2), (10.2, 16.2), (9.8, 10.6)], NIGHT3)
    c.poly([(16, 8.2), (16, 23.4), (13.1, 21.2), (10.2, 16.2), (9.8, 10.6)], NIGHT4)
    c.line([(11.6, 11.6), (11.8, 15.6)], 1.1, NIGHT5)
    c.star(16, 15.2, 3.4, 1.1, WHITE)


def sym_skyvence(c: Canvas):
    # gâteau d'anniversaire et sa bougie
    c.rect(8, 17, 24, 25.5, PINK0)
    c.rect(8.8, 17, 23.2, 24.7, PINK1)
    c.rect(8.8, 22, 23.2, 23.2, PINK2)
    c.rect(7, 25, 25, 26.6, STONE3)
    c.rect(8, 15.4, 24, 17.8, WHITE)
    for x in (9.5, 13.5, 17.5, 21.5):
        c.circle(x, 17.9, 1.0, WHITE)
    c.rect(15.2, 9.5, 16.8, 15.5, NIGHT5)
    c.rect(15.2, 11, 16.8, 12, ICE1)
    c.ellipse(16, 7.4, 1.5, 2.4, FIRE2)
    c.ellipse(16, 7.9, 0.8, 1.3, FIRE3)
    c.star(24.5, 9, 2.0, 0.6, GOLD3)


def sym_celeritas(c: Canvas):
    # aile rapide et traits de vitesse
    for i, y in enumerate((11.5, 16, 20.5)):
        c.line([(4.5 + i * 1.2, y), (10 + i * 1.2, y)], 1.3, ICE1)
    feathers = [
        [(12, 21.5), (26.5, 8.5), (25.5, 12.5), (13.5, 23)],
        [(12.5, 22.5), (25.5, 14), (24, 17.5), (14, 24)],
        [(13, 23.5), (23.5, 19.5), (21.5, 22), (14.5, 25)],
    ]
    for f in feathers:
        c.poly([(x + 0.6, y + 0.6) for x, y in f], ICE0)
        c.poly(f, ICE2)
    c.line([(13.5, 21.8), (25, 10.2)], 0.8, WHITE)
    c.circle(12.6, 23, 2.4, ICE1)
    c.circle(12.2, 22.6, 1.2, WHITE)


def sym_switch(c: Canvas):
    # deux flèches qui échangent leur place (une bleue, une rouge)
    c.arc(16, 16, 8.2, 200, 330, 2.4, NIGHT4)
    c.poly([(23.8, 8.6), (25.6, 14.8), (19.6, 13.4)], NIGHT4)
    c.arc(16, 16, 8.2, 20, 150, 2.4, FIRE2)
    c.poly([(8.2, 23.4), (6.4, 17.2), (12.4, 18.6)], FIRE2)
    c.circle(10.6, 12.6, 2.6, NIGHT5)
    c.circle(21.4, 19.4, 2.6, FIRE3)
    c.circle(10.2, 12.2, 1.0, WHITE)
    c.circle(21, 19, 1.0, WHITE)


def sym_portus(c: Canvas):
    # trajectoire pointillée vers un point d'arrivée qui étincelle
    pts = [(6.5 + t * 13.5, 24.5 - 14 * math.sin(math.pi * t * 0.72)) for t in [i / 5 for i in range(6)]]
    c.ellipse(7, 26, 3.4, 1.3, ICE1)
    path = [(6.5 + t * 13.5, 24.5 - 14 * math.sin(math.pi * t * 0.72)) for t in [i / 40 for i in range(41)]]
    for k in range(0, 32, 8):
        c.line(path[k:k + 5], 1.8, WHITE if k % 16 else ICE2)
    c.star(22.5, 11.5, 7.2, 2.0, ICE1, points=4)
    c.star(22.5, 11.5, 4.8, 1.5, ICE2, points=4, rot=-45)
    c.star(22.5, 11.5, 3.6, 1.1, WHITE, points=4)


def sym_ventus(c: Canvas):
    # tornade : spires qui s'élargissent vers le haut
    rows = [(7.5, 10.5, 1.9), (11, 8.6, 1.8), (14.5, 6.8, 1.7), (18, 5.2, 1.6), (21.2, 3.8, 1.5), (24.2, 2.5, 1.4)]
    for i, (y, rx, h) in enumerate(rows):
        x = 16 + math.sin(i * 0.9) * 1.4
        c.ellipse(x, y, rx, h + 0.3, WIND0)
        c.ellipse(x - 0.3, y - 0.3, rx - 0.6, h - 0.4, STONE3 if i % 2 == 0 else WIND1)
        c.line([(x - rx * 0.5, y - 0.2), (x + rx * 0.2, y - 0.5)], 0.8, WHITE)
    c.ellipse(17.5, 27, 2.0, 0.9, WIND0)
    for (x, y) in ((5.5, 15), (26, 19.5)):
        c.line([(x, y), (x + 2.5, y - 0.5)], 0.9, STONE3)


def sym_expelliarmus(c: Canvas):
    # éclair écarlate qui frappe : la baguette adverse s'envole en tournoyant
    c.line([(4.5, 26.5), (13, 17.5)], 3.0, FIRE0)
    c.line([(4.5, 26.5), (13, 17.5)], 1.6, FIRE2)
    c.star(14.5, 16.5, 5.6, 1.6, FIRE2, points=6)
    c.star(14.5, 16.5, 3.0, 1.0, FIRE3, points=6, rot=0)
    c.circle(14.5, 16.5, 1.2, WHITE)
    # baguette arrachée (bois), pointe lumineuse
    c.line([(17.5, 13.5), (26.5, 5.5)], 2.2, WOOD0)
    c.line([(17.5, 13.5), (26.5, 5.5)], 1.2, WOOD3)
    c.circle(17.6, 13.4, 1.4, WOOD2)
    c.circle(26.6, 5.4, 1.0, GOLD3)
    # traits de rotation
    c.arc(22, 9.5, 6.5, 200, 260, 0.9, FIRE3)
    c.arc(22, 9.5, 6.5, 20, 80, 0.9, FIRE3)


def sym_stupefix(c: Canvas):
    # rayon rouge qui étourdit : impact et étoiles qui tournent
    c.line([(4, 27), (14, 17)], 3.2, PINK0)
    c.line([(4, 27), (14, 17)], 1.8, FIRE2)
    c.line([(4.6, 26.4), (13.4, 17.6)], 0.7, WHITE)
    c.circle(16, 15, 5.2, FIRE1)
    c.circle(16, 15, 3.6, FIRE2)
    c.circle(16, 15, 1.8, WHITE)
    c.arc(17, 11, 9.5, 190, 350, 1.0, PINK2)
    for (x, y) in ((8.5, 7.5), (17, 2.8), (25.5, 7.5)):
        c.star(x, y, 2.6, 0.8, GOLD3)


def sym_protego_simple(c: Canvas):
    # bulle de protection bleu glacé, un éclair rouge dévié sur sa paroi
    c.circle(16, 16, 10.5, ICE0)
    c.circle(16, 16, 9.4, ICE1)
    c.circle(16, 16, 7.8, NIGHT2)
    c.circle(15, 15, 6.4, NIGHT3)
    c.arc(16, 16, 8.6, 200, 280, 1.2, WHITE)
    c.star(16, 16, 3.6, 1.1, ICE2)
    c.line([(28.5, 27.5), (24.5, 22.5)], 1.6, FIRE2)
    c.line([(24.5, 22.5), (28.8, 20)], 1.3, FIRE3)
    c.star(24.4, 22.6, 2.4, 0.8, WHITE)


def sym_reparo(c: Canvas):
    # pan de mur : la dernière brique revient à sa place dans une traînée dorée
    for (x0, y0, x1, y1) in ((5, 20, 15.5, 25), (16.5, 20, 27, 25), (5, 14, 10, 19), (11, 14, 21, 19)):
        c.rect(x0, y0, x1, y1, STONE0)
        c.rect(x0 + 0.7, y0 + 0.7, x1 - 0.7, y1 - 0.7, STONE2)
        c.rect(x0 + 0.7, y0 + 0.7, x1 - 0.7, y0 + 1.6, STONE3)
    c.rect(5, 25, 27, 26.2, STONE0)
    # brique qui revient (case vide en 22..27 / 14..19)
    c.rect(20.5, 5.5, 27.5, 10.5, STONE0)
    c.rect(21.2, 6.2, 26.8, 9.8, STONE3)
    for k, (x, y) in enumerate(((24, 12.5), (25.5, 15.5), (22.5, 15))):
        c.star(x, y, 1.8 - k * 0.3, 0.6, GOLD3 if k % 2 == 0 else GOLD2)
    c.star(9, 7.5, 3.2, 1.0, GOLD2)
    c.star(9, 7.5, 1.8, 0.6, WHITE)


def sym_bombarda(c: Canvas):
    # explosion qui pulvérise un mur : souffle orange et éclats de pierre
    c.star(16, 16, 12.5, 6.0, FIRE1, points=8, rot=-67.5)
    c.star(16, 16, 9.5, 5.0, FIRE2, points=8)
    c.circle(16, 16, 5.2, FIRE3)
    c.circle(16, 16, 2.8, WHITE)
    for (x, y, s) in ((5.5, 6.5, 2.4), (26, 7.5, 2.0), (6, 25.5, 2.2), (25.5, 25, 2.6), (16, 3.5, 1.6)):
        c.rect(x - s / 2, y - s / 2, x + s / 2, y + s / 2, STONE0)
        c.rect(x - s / 2 + 0.4, y - s / 2 + 0.4, x + s / 2 - 0.4, y + s / 2 - 0.4, STONE2)


def sym_patronus(c: Canvas):
    # tête de cerf argentée et lumineuse (le Patronus), halo bleuté
    c.circle(16, 17, 10, NIGHT3)
    c.circle(16, 17, 8.5, NIGHT2)
    # bois
    for s in (-1, 1):
        c.line([(16 + s * 3, 12), (16 + s * 7.5, 5), (16 + s * 9.5, 2.5)], 1.3, NIGHT5)
        c.line([(16 + s * 6, 7.5), (16 + s * 10.5, 7.5)], 1.1, NIGHT5)
        c.line([(16 + s * 4.6, 9.6), (16 + s * 3.4, 4.6)], 1.0, NIGHT5)
        c.poly([(16 + s * 3.2, 13), (16 + s * 8.5, 11.5), (16 + s * 4.6, 15.2)], NIGHT4)   # oreilles
    c.poly([(11.5, 13), (20.5, 13), (19.5, 20), (17.6, 26), (14.4, 26), (12.5, 20)], NIGHT5)
    c.poly([(16, 13), (20.5, 13), (19.5, 20), (17.6, 26), (16, 26)], WHITE)
    c.circle(14, 17, 0.8, NIGHT2)
    c.circle(18, 17, 0.8, NIGHT2)
    c.ellipse(16, 25, 1.6, 1.0, NIGHT3)
    c.star(25.5, 22.5, 2.2, 0.7, WHITE)
    c.star(6.5, 22, 1.8, 0.6, NIGHT5)


# id -> (famille, fonction de dessin, nom affiché actuel, classe Java)
# Les cinq derniers (session « nouveaux sorts ») : leur mini-icône HUD est en U+E130 + k (voir hud.py).
SPELLS = {
    "accio": ("CONTROL", sym_accio, "Accio", "Accio"),
    "apparition": ("OFFENSIVE", sym_apparition, "Apparition", "Apparition"),
    "avada_kedavra": ("OFFENSIVE", sym_avada, "Avada Kedavra", "AvadaKedavra"),
    "episkey": ("DEFENSIVE", sym_episkey, "Episkey", "Episkey"),
    "boule_du_phenix": ("OFFENSIVE", sym_fireball, "Boule du Phénix", "Fireball"),
    "imobulus": ("CONTROL", sym_imobulus, "Imobulus", "Freeze"),
    "fulgur": ("OFFENSIVE", sym_fulgur, "Fulgur Dumbledore", "FulgurChaine"),
    "lumos": ("DEFENSIVE", sym_lumos, "Lumos", "Lumos"),
    "umbra_porta": ("MOBILITY", sym_umbra, "Umbra Porta", "Portals"),
    "protego_maxima": ("DEFENSIVE", sym_protego, "Protego Maxima", "ProtegoMaxima"),
    "skyvence": ("SKYVENCE", sym_skyvence, "Bon anniversaire Skyvence !", "Skyvence"),
    "celeritas": ("MOBILITY", sym_celeritas, "Celeritas", "Speed"),
    "switch": ("CONTROL", sym_switch, "Switch", "Switch"),
    "portus_instantum": ("MOBILITY", sym_portus, "Portus Instantum", "Teleport"),
    "ventus": ("CONTROL", sym_ventus, "Ventus", "Ventus"),
    "expelliarmus": ("CONTROL", sym_expelliarmus, "Expelliarmus", "Expelliarmus"),
    "stupefix": ("CONTROL", sym_stupefix, "Stupéfix", "Stupefix"),
    "protego": ("DEFENSIVE", sym_protego_simple, "Protego", "Protego"),
    "reparo": ("DEFENSIVE", sym_reparo, "Reparo", "Reparo"),
    "bombarda": ("OFFENSIVE", sym_bombarda, "Bombarda", "Bombarda"),
}


def spell_icon(sid: str) -> Image.Image:
    family, draw, _, _ = SPELLS[sid]
    c = medallion(family)
    s = Canvas()
    draw(s)
    sym = s.reduce(outline=OUTLINE)
    base = c.reduce(outline=OUTLINE)
    base.alpha_composite(sym)
    return base


# ============================================================================================
#  Variante verrouillée
# ============================================================================================

GREY_RAMP = [hexrgb(h) for h in (NIGHT0, STONE0, STONE1, STONE2, STONE3)]


def locked(icon: Image.Image) -> Image.Image:
    """Icône grisée (rampe de gris de la palette selon la luminance) + cadenas doré en bas à droite."""
    out = icon.copy()
    p = out.load()
    for y in range(out.height):
        for x in range(out.width):
            r, g, b, a = p[x, y]
            if a:
                lum = (0.3 * r + 0.59 * g + 0.11 * b) / 255
                p[x, y] = GREY_RAMP[min(len(GREY_RAMP) - 1, int(lum * 1.25 * len(GREY_RAMP)))] + (255,)
    lock = Canvas()
    lock.arc(24, 21.5, 3.0, 180, 360, 1.5, STONE3)
    lock.rect(19.5, 21.5, 28.5, 29, GOLD1)
    lock.rect(20.3, 21.5, 27.7, 28.2, GOLD2)
    lock.rect(20.3, 21.5, 27.7, 22.6, GOLD3)
    lock.rect(23.4, 24, 24.6, 26.8, GOLD0)
    out.alpha_composite(lock.reduce(outline=OUTLINE))
    return out


# ============================================================================================
#  Icônes des menus
# ============================================================================================

def menu_spellbook(c: Canvas):
    # grimoire ouvert, pages de parchemin, signet, étoile dorée
    c.poly([(3, 9), (16, 11), (29, 9), (29, 25), (16, 27), (3, 25)], WOOD1)
    c.poly([(4.5, 8), (16, 10), (16, 25.5), (4.5, 23.5)], PARCH)
    c.poly([(27.5, 8), (16, 10), (16, 25.5), (27.5, 23.5)], PARCH)
    c.poly([(16, 10), (16, 25.5), (14.8, 25.3), (14.8, 10)], WOOD4)
    for i in range(4):
        y = 13 + i * 2.6
        c.line([(6.5, y - 0.2), (13.3, y + 0.9)], 0.8, WOOD3)
    c.star(22, 15.5, 4.2, 1.3, GOLD2)
    c.star(22, 15.5, 2.4, 0.8, GOLD3)
    c.poly([(19, 25.2), (19, 30), (20.5, 28.6), (22, 30), (22, 25.5)], FIRE1)


def menu_favorites(c: Canvas):
    c.star(16, 16.5, 13.5, 6.0, GOLD0, points=5)
    c.star(16, 16.5, 12, 5.0, GOLD2, points=5)
    c.star(15.2, 15.5, 6, 2.6, GOLD3, points=5)
    c.circle(13, 12.5, 1.0, WHITE)


def menu_empty(c: Canvas):
    # emplacement vide : médaillon éteint
    c.circle(16, 16, 13, STONE1)
    c.circle(16, 16, 11.5, NIGHT1)
    c.circle(16, 16, 10.4, NIGHT0)
    for k in range(8):
        a = math.radians(k * 45)
        c.circle(16 + 12.25 * math.cos(a), 16 + 12.25 * math.sin(a), 0.7, STONE2)


def menu_back(c: Canvas):
    c.poly([(4, 16), (14, 6), (14, 11.5), (27, 11.5), (27, 20.5), (14, 20.5), (14, 26)], GOLD1)
    c.poly([(6.5, 16), (12.5, 10), (12.5, 13), (25.5, 13), (25.5, 19), (12.5, 19), (12.5, 22)], GOLD2)
    c.poly([(6.5, 16), (12.5, 10), (12.5, 13), (25.5, 13), (25.5, 14.4), (11.2, 14.4)], GOLD3)


def menu_xp(c: Canvas):
    # orbe d'expérience (coût en niveaux)
    c.circle(16, 16, 11, GREEN0)
    c.circle(16, 16, 9.8, GREEN1)
    c.circle(14.6, 14.6, 6.6, GREEN2)
    c.circle(13, 13, 2.4, WHITE)
    c.star(24, 7, 2.8, 0.8, GOLD3)


def menu_unlock(c: Canvas):
    # cadenas ouvert doré : débloquer le sort
    c.arc(13, 12, 5.5, 180, 360, 2.6, STONE2)
    c.line([(7.5, 12), (7.5, 15.5)], 2.6, STONE2)
    c.rect(9, 15, 27, 28, GOLD1)
    c.rect(10.5, 15, 25.5, 26.6, GOLD2)
    c.rect(10.5, 15, 25.5, 17, GOLD3)
    c.circle(18, 20.6, 1.8, GOLD0)
    c.rect(17.3, 21, 18.7, 24.6, GOLD0)


def menu_check(c: Canvas):
    c.line([(6.5, 16.5), (13, 23), (25.5, 9)], 4.4, GREEN0)
    c.line([(6.5, 16.5), (13, 23), (25.5, 9)], 2.6, GREEN2)


def menu_cross(c: Canvas):
    for a, b in (((8, 8), (24, 24)), ((24, 8), (8, 24))):
        c.line([a, b], 4.6, FIRE0)
    for a, b in (((8, 8), (24, 24)), ((24, 8), (8, 24))):
        c.line([a, b], 2.8, FIRE2)


MENU_ICONS = {
    "spellbook": menu_spellbook,
    "favorites": menu_favorites,
    "empty": menu_empty,
    "back": menu_back,
    "xp_cost": menu_xp,
    "unlock": menu_unlock,
    "unlocked": menu_check,
    "cannot_unlock": menu_cross,
}


def menu_icon(mid: str) -> Image.Image:
    c = Canvas()
    MENU_ICONS[mid](c)
    return c.reduce(outline=OUTLINE)


def transparent() -> Image.Image:
    return Image.new("RGBA", (16, 16), (0, 0, 0, 0))


def contact_sheet(items: list[tuple[str, Image.Image]], cols: int = 8, scale: int = 4) -> Image.Image:
    from PIL import ImageFont
    font = ImageFont.truetype("arial.ttf", 12)
    cell = SIZE * scale + 16
    rows = (len(items) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell, rows * (cell + 16)), (46, 46, 56, 255))
    d = ImageDraw.Draw(sheet)
    for i, (name, img) in enumerate(items):
        x, y = (i % cols) * cell + 8, (i // cols) * (cell + 16) + 8
        big = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
        sheet.alpha_composite(big, (x, y))
        d.text((x + SIZE * scale // 2, y + SIZE * scale + 8), name, fill=(220, 220, 230), font=font, anchor="mm")
    return sheet
