"""
Interface 2D de SkyDefender : polices bitmap (glyphes dessinés en code, palette du pack).

  minecraft:custom    : remplace la police de l'ancien pack, MÊMES CARACTÈRES que l'enum Java
                        Ressources (U+E000..U+E014) pour ne rien casser : logo, badges d'état,
                        icônes d'équipe, préfixes du chat, fond du menu des équipes.
  skydefender:hud     : barre d'action : mini-icônes des sorts, jauge de recharge, espaces négatifs.
  skydefender:gui     : fonds dessinés des menus (Livre des sorts, déblocage ; celui des Favoris, supprimés, reste
                        dessiné pour l'aperçu de build_pack.hud_previews).

Tout est dessiné à l'échelle 1 (un pixel de texture = un pixel d'écran à l'échelle GUI 1), sauf
le logo (dessiné en 75×75 puis doublé) et les icônes (32 px affichées sur 16 : exactes à
l'échelle GUI 2).
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw

import icons as I

hexrgb = I.hexrgb

# ============================================================================================
#  Police pixel 5×7 (majuscules, chiffres, accents)
# ============================================================================================

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["111", "010", "010", "010", "010", "010", "111"],
    "J": ["00111", "00001", "00001", "00001", "10001", "10001", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "01010", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["010", "110", "010", "010", "010", "010", "111"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    "!": ["1", "1", "1", "1", "1", "0", "1"],
    "+": ["000", "010", "111", "010", "000", "000", "000"],
    "-": ["000", "000", "000", "111", "000", "000", "000"],
    "·": ["0", "0", "0", "1", "0", "0", "0"],
    " ": ["00", "00", "00", "00", "00", "00", "00"],
    ".": ["0", "0", "0", "0", "0", "0", "1"],
    ",": ["0", "0", "0", "0", "0", "1", "1"],
    ":": ["0", "1", "0", "0", "0", "1", "0"],
    "'": ["1", "1", "0", "0", "0", "0", "0"],
    "?": ["01110", "10001", "00001", "00110", "00100", "00000", "00100"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    "(": ["01", "10", "10", "10", "10", "10", "01"],
    ")": ["10", "01", "01", "01", "01", "01", "10"],
    "%": ["11001", "11010", "00010", "00100", "01000", "01011", "10011"],
    "★": ["00100", "00100", "11111", "01110", "01110", "11011", "10001"],
    "⚔": ["10001", "01010", "00100", "01010", "10101", "10001", "00000"],
}
# accents : lettre de base + points au-dessus (rangées -2 et -1) ou en dessous (rangées 7 et 8)
ACCENTS = {"É": ("E", [(3, -2), (2, -1)]), "È": ("E", [(1, -2), (2, -1)]), "À": ("A", [(1, -2), (2, -1)]),
           "Ê": ("E", [(2, -2), (1, -1), (3, -1)]), "Ë": ("E", [(1, -1), (3, -1)]),
           "Ô": ("O", [(2, -2), (1, -1), (3, -1)]), "Î": ("I", [(1, -2), (0, -1), (2, -1)]),
           "Ù": ("U", [(1, -2), (2, -1)]), "Û": ("U", [(2, -2), (1, -1), (3, -1)]), "Ç": ("C", [(2, 7), (1, 8)]),
           "Â": ("A", [(2, -2), (1, -1), (3, -1)]), "Ï": ("I", [(0, -1), (2, -1)])}


def glyph(ch: str):
    if ch in ACCENTS:
        base, marks = ACCENTS[ch]
        return FONT[base], marks
    return FONT[ch], []


def text_width(text: str, scale: int = 1) -> int:
    return (sum(len(glyph(c)[0][0]) + 1 for c in text) - 1) * scale


def text_pixels(text: str, x: int, y: int, scale: int = 1) -> set[tuple[int, int]]:
    on = set()
    for ch in text:
        rows, marks = glyph(ch)
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "1":
                    for sy in range(scale):
                        for sx in range(scale):
                            on.add((x + c * scale + sx, y + r * scale + sy))
        for (c, r) in marks:
            for sy in range(scale):
                for sx in range(scale):
                    on.add((x + c * scale + sx, y + r * scale + sy))
        x += (len(rows[0]) + 1) * scale
    return on


def draw_text(img: Image.Image, text: str, x: int, y: int, fill, edge=None, light=None, dark=None,
              scale: int = 1, shadow: bool = False, center: bool = False) -> None:
    """Texte pixel : remplissage (dégradé clair en haut / sombre en bas), contour, ombre portée."""
    if center:
        x -= text_width(text, scale) // 2
    px = img.load()
    w, h = img.size
    on = text_pixels(text, x, y, scale)
    if edge is not None:
        ring = set()
        for (a, b) in on:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1, 2) if shadow else (-1, 0, 1):
                    p = (a + dx, b + dy)
                    if p not in on and 0 <= p[0] < w and 0 <= p[1] < h:
                        ring.add(p)
        for p in ring:
            px[p] = hexrgb(edge) + (255,)
    top, bottom = y + 2 * scale, y + 5 * scale
    for (a, b) in on:
        if 0 <= a < w and 0 <= b < h:
            col = fill
            if light and b < top:
                col = light
            elif dark and b >= bottom:
                col = dark
            px[a, b] = hexrgb(col) + (255,)


# ============================================================================================
#  Petits outils de dessin pixel
# ============================================================================================

def rect(img, x0, y0, x1, y1, col):
    """Rectangle plein, bornes incluses."""
    ImageDraw.Draw(img).rectangle([x0, y0, x1, y1], fill=hexrgb(col) + (255,))


def bevel(img, x0, y0, x1, y1, fill, light, dark, edge=None):
    """Panneau en relief : bord clair en haut à gauche, sombre en bas à droite, cerné."""
    if edge:
        rect(img, x0, y0, x1, y1, edge)
        x0, y0, x1, y1 = x0 + 1, y0 + 1, x1 - 1, y1 - 1
    rect(img, x0, y0, x1, y1, dark)
    rect(img, x0, y0, x1 - 1, y1 - 1, light)
    rect(img, x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill)


def socket(img, sx, sy, frame=I.GOLD1, light=I.GOLD2, inner=I.NIGHT1, shade=I.NIGHT0):
    """Case d'objet (18×18 à (sx, sy)) : cadre et creux, la zone 16×16 de l'objet reste sombre."""
    rect(img, sx, sy, sx + 17, sy + 17, I.NIGHT0)
    rect(img, sx, sy, sx + 16, sy + 16, light)
    rect(img, sx + 1, sy + 1, sx + 17, sy + 17, frame)
    rect(img, sx + 1, sy + 1, sx + 16, sy + 16, shade)
    rect(img, sx + 2, sy + 2, sx + 16, sy + 16, inner)


def slot_xy(col: int, row: int) -> tuple[int, int]:
    """Coin haut-gauche du cadre de la case (col, row) d'un coffre (16×16 d'objet à +1, +1)."""
    return 7 + 18 * col, 17 + 18 * row


def rounded_mask(img: Image.Image, r: int = 3) -> None:
    """Coins arrondis transparents (comme le coffre vanilla)."""
    px = img.load()
    w, h = img.size
    for (cx, cy, dx, dy) in ((r, r, -1, -1), (w - 1 - r, r, 1, -1), (r, h - 1 - r, -1, 1), (w - 1 - r, h - 1 - r, 1, 1)):
        for y in range(r + 1):
            for x in range(r + 1):
                ax, ay = cx + dx * x, cy + dy * y
                if math.hypot(x, y) > r + 0.3:
                    px[ax, ay] = (0, 0, 0, 0)


def stars(img, box, n, seed, cols=(I.NIGHT3, I.NIGHT4, I.NIGHT5)):
    x0, y0, x1, y1 = box
    px = img.load()
    for i in range(n):
        a = I_hash(seed, i, 1) % max(1, x1 - x0)
        b = I_hash(seed, i, 2) % max(1, y1 - y0)
        px[x0 + a, y0 + b] = hexrgb(cols[I_hash(seed, i, 3) % len(cols)]) + (255,)


def I_hash(*v) -> int:
    x = 0
    for n in v:
        x = (x * 1000003 + int(n) * 2654435761 + 97) & 0xFFFFFFFF
        x ^= x >> 13
        x = (x * 1274126177) & 0xFFFFFFFF
    return x % 100000


def small_icon(draw_fn, size: int = 16) -> Image.Image:
    """Icône dessinée sur une toile de `size` px (Canvas suréchantillonnée), contour sombre."""
    c = I.Canvas(size)
    draw_fn(c)
    return c.reduce()


# ============================================================================================
#  minecraft:custom (compatibilité avec l'enum Ressources)
# ============================================================================================

def logo() -> Image.Image:
    """Logo 150×150 (dessiné en 75×75, doublé) : SKY / DEFENDER en lettres d'or, île flottante."""
    W = 75
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # halo nocturne
    c = I.Canvas(W)
    c.circle(37.5, 46, 27, I.NIGHT1)
    c.circle(36, 44.5, 25, I.NIGHT2)
    c.circle(38.5, 47, 24, I.NIGHT1)
    img.alpha_composite(c.reduce(outline=None))
    stars(img, (14, 25, 61, 62), 26, 3)
    # île flottante et sa tour
    c = I.Canvas(W)
    c.poly([(14, 52), (61, 52), (54, 58), (46, 64), (40, 72), (35, 72), (29, 64), (21, 58)], I.STONE1)
    c.poly([(14, 52), (37.5, 52), (37.5, 72), (35, 72), (29, 64), (21, 58)], I.STONE2)
    c.poly([(22, 57), (30, 57), (33, 63), (27, 61)], I.STONE0)
    c.poly([(42, 58), (50, 56), (45, 63)], I.STONE0)
    c.ellipse(37.5, 51.5, 24, 3.4, I.WIND0)
    c.ellipse(37, 50.8, 23, 2.6, I.WIND1)
    # tour
    c.rect(32, 33, 43, 51, I.STONE2)
    c.rect(32, 33, 35, 51, I.STONE3)
    c.rect(41, 33, 43, 51, I.STONE1)
    for x in (32, 36, 40):
        c.rect(x, 30.5, x + 3, 33, I.STONE2)
    c.rect(36, 42, 39, 51, I.WOOD1)
    c.rect(36, 38, 39, 41, I.GOLD2)
    c.poly([(30.5, 31), (37.5, 18), (44.5, 31)], I.NIGHT3)
    c.poly([(30.5, 31), (37.5, 18), (37.5, 31)], I.NIGHT4)
    c.rect(37, 13, 38, 18, I.WOOD3)
    c.poly([(38, 13), (44, 14.5), (38, 16.5)], I.ICE1)
    # petite tour basse
    c.rect(46, 41, 52, 51, I.STONE2)
    c.rect(46, 41, 48, 51, I.STONE3)
    c.poly([(45, 41.5), (49, 33), (53, 41.5)], I.FIRE1)
    c.poly([(45, 41.5), (49, 33), (49, 41.5)], I.FIRE2)
    # baguette et traînée d'étincelles
    c.line([(18, 47), (27, 36)], 1.4, I.WOOD2)
    c.circle(27.5, 35.5, 1.3, I.WHITE)
    c.star(27.5, 35.5, 3.6, 0.8, I.NIGHT5)
    img.alpha_composite(c.reduce())
    # lettrage
    draw_text(img, "SKY", 37, 2, I.GOLD2, edge=I.NIGHT0, light=I.GOLD3, dark=I.GOLD1, scale=2, shadow=True, center=True)
    tw = text_width("DEFENDER")
    plate_x0, plate_x1 = 37 - tw // 2 - 4, 37 + tw - tw // 2 + 3
    bevel(img, plate_x0, 18, plate_x1, 28, I.NIGHT2, I.NIGHT3, I.NIGHT1, edge=I.NIGHT0)
    draw_text(img, "DEFENDER", 37, 20, I.GOLD2, light=I.GOLD3, dark=I.GOLD1, center=True)
    for x in (plate_x0 - 3, plate_x1 + 3):
        img.alpha_composite(small_icon(lambda cv: cv.star(4, 4, 4, 1.2, I.GOLD3), 8), (x - 4, 19))
    return img.resize((150, 150), Image.NEAREST)


STATE_BADGES = {   # caractère, texte, (fond, clair, sombre, texte)
    "WAITING": (0xE004, "EN ATTENTE", (I.NIGHT3, I.NIGHT4, I.NIGHT2, I.WHITE)),
    "STARTING": (0xE005, "DÉMARRAGE", (I.GREEN1, I.GREEN2, I.GREEN0, I.WHITE)),
    "PLAYING": (0xE006, "EN JEU", (I.GOLD1, I.GOLD2, I.GOLD0, I.WHITE)),
    "ENDING": (0xE007, "TERMINÉE", (I.WOOD2, I.WOOD3, I.WOOD1, I.PARCH)),
}
BADGE_H = 12          # glyphe de 12 px, dont 2 au-dessus de la hauteur des majuscules
BADGE_ASCENT = 10


def badge(text: str, fill: str, light: str, dark: str, ink: str, icon: Image.Image | None = None) -> Image.Image:
    """Pastille de texte (12 px de haut) : bords arrondis, relief, texte pixel 5×7."""
    tw = text_width(text)
    pad_l = 4 + (icon.width + 2 if icon else 0)
    w = tw + pad_l + 4
    img = Image.new("RGBA", (w, BADGE_H), (0, 0, 0, 0))
    bevel(img, 0, 0, w - 1, BADGE_H - 1, fill, light, dark, edge=I.NIGHT0)
    px = img.load()
    for (x, y) in ((0, 0), (w - 1, 0), (0, BADGE_H - 1), (w - 1, BADGE_H - 1)):
        px[x, y] = (0, 0, 0, 0)
    if icon:
        img.alpha_composite(icon, (3, (BADGE_H - icon.height) // 2))
    draw_text(img, text, pad_l, 3, ink)
    return img


def ico_shield(c):
    s = [(8, 1), (14, 3), (13.5, 9), (8, 15), (2.5, 9), (2, 3)]
    c.poly(s, I.NIGHT3)
    c.poly([(8, 2.6), (12.6, 4.1), (12.2, 8.6), (8, 13.2)], I.ICE1)
    c.poly([(8, 2.6), (8, 13.2), (3.8, 8.6), (3.4, 4.1)], I.NIGHT5)
    c.star(8, 7.5, 3, 1, I.WHITE)


def ico_sword(c):
    c.line([(3, 13), (12.5, 3.5)], 2.2, I.STONE3)
    c.line([(4, 12), (12.5, 3.5)], 0.9, I.WHITE)
    c.line([(2.5, 9.5), (6.5, 13.5)], 1.8, I.GOLD2)
    c.line([(1.5, 14.5), (3.5, 12.5)], 1.8, I.FIRE1)
    c.circle(13, 3, 1.4, I.FIRE2)


def ico_eye(c):
    c.poly([(1, 8), (4, 4.5), (8, 3.5), (12, 4.5), (15, 8), (12, 11.5), (8, 12.5), (4, 11.5)], I.STONE2)
    c.circle(8, 8, 3.3, I.STONE0)
    c.circle(8, 8, 2, I.STONE3)
    c.px(7, 7, I.WHITE)


def ico_crown(c):
    c.poly([(1.5, 5), (5, 8), (8, 2.5), (11, 8), (14.5, 5), (13.5, 13), (2.5, 13)], I.GOLD2)
    c.rect(2.5, 11, 13.5, 13.5, I.GOLD1)
    c.circle(8, 9.5, 1.3, I.FIRE2)
    for x in (1.5, 8, 14.5):
        c.circle(x, 4 if x != 8 else 2.5, 1.1, I.GOLD3)


def ico_skull(c):
    c.circle(8, 7, 5.6, I.STONE3)
    c.rect(4.5, 9, 11.5, 14, I.STONE3)
    c.circle(5.9, 7.5, 1.6, I.NIGHT0)
    c.circle(10.1, 7.5, 1.6, I.NIGHT0)
    for x in (5, 7, 9):
        c.rect(x + 0.5, 12, x + 1.5, 14, I.STONE1)


def ico_heart(c):
    c.circle(5, 6, 3.6, I.FIRE1)
    c.circle(11, 6, 3.6, I.FIRE1)
    c.poly([(1.6, 7.5), (14.4, 7.5), (8, 14.5)], I.FIRE1)
    c.circle(4.6, 5.2, 1.4, I.PINK2)


def teams_background() -> Image.Image:
    """Fond du menu des équipes (coffre de 6 rangées, partie haute 176×126)."""
    W, H = 176, 126
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bevel(img, 0, 0, W - 1, H - 1, I.NIGHT1, I.NIGHT2, I.NIGHT0, edge=I.NIGHT0)
    stars(img, (3, 3, W - 3, H - 3), 70, 11)
    # panneaux : attaquants (cases 1-3 x 0-3), défenseurs (5-7 x 0-3), spectateurs (3-5 x 4-5)
    panels = [((1, 0, 3, 3), (I.FIRE0, I.FIRE1, I.FIRE2)), ((5, 0, 7, 3), (I.ICE0, I.NIGHT3, I.ICE1)),
              ((3, 4, 5, 5), (I.STONE0, I.STONE1, I.STONE2))]
    for (c0, r0, c1, r1), (dark, mid, light) in panels:
        x0, y0 = slot_xy(c0, r0)
        x1, y1 = slot_xy(c1, r1)
        bevel(img, x0 - 3, y0 - (3 if r0 == 0 else 1), x1 + 20, y1 + (18 if r1 == 3 else 20), mid, light, dark,
              edge=I.NIGHT0)
        for c in range(c0, c1 + 1):
            for r in range(r0, r1 + 1):
                socket(img, *slot_xy(c, r), frame=dark, light=light)
    # emblèmes dans les colonnes libres
    img.alpha_composite(small_icon(ico_sword, 16), (8, 44))
    img.alpha_composite(small_icon(ico_shield, 16), (152, 44))
    img.alpha_composite(small_icon(ico_eye, 16), (116, 98))
    draw_text(img, "VS", 88, 44, I.GOLD2, edge=I.NIGHT0, light=I.GOLD3, center=True)
    rounded_mask(img)
    return img


def heart_title() -> Image.Image:
    """TITRE (U+E000) : petit lettrage SKYDEFENDER pour le chat."""
    tw = text_width("SKYDEFENDER")
    img = Image.new("RGBA", (tw + 4, 11), (0, 0, 0, 0))
    draw_text(img, "SKYDEFENDER", 2, 2, I.GOLD2, edge=I.NIGHT0, light=I.GOLD3, dark=I.GOLD1)
    return img


def custom_font(tex_dir) -> dict:
    """Écrit les textures de minecraft:custom et retourne sa définition (mêmes caractères qu'avant)."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    provs = []

    def add(name, img, ch, height, ascent):
        img.save(tex_dir / f"{name}.png")
        provs.append({"type": "bitmap", "file": f"skydefender:font/custom/{name}.png",
                      "height": height, "ascent": ascent, "chars": [chr(ch)]})

    add("titre", heart_title(), 0xE000, 11, 9)
    # Logo de l'ancien pack (Kearraa), gardé à la demande ; logo() reste disponible en remplacement.
    add("logo", Image.open(Path(__file__).parent / "sources" / "logo_kearraa.png").convert("RGBA"), 0xE001, 150, 100)
    add("teams", teams_background(), 0xE002, 126, 13)           # avec OFFSET (-8) : collé au bord du coffre
    for name, (ch, text, (fill, light, dark, ink)) in STATE_BADGES.items():
        add(f"state_{name.lower()}", badge(text, fill, light, dark, ink), ch, BADGE_H, BADGE_ASCENT)
    for name, ch, fn in (("defenseur", 0xE008, ico_shield), ("attaquant", 0xE009, ico_sword),
                         ("spectateur", 0xE010, ico_eye), ("hote", 0xE011, ico_crown), ("coeur", 0xE014, ico_heart)):
        add(name, small_icon(fn, 16), ch, 9, 8)
    add("info", badge("INFO", I.GOLD1, I.GOLD2, I.GOLD0, I.WHITE), 0xE012, BADGE_H, BADGE_ASCENT)
    add("morts", badge("MORT", I.FIRE1, I.FIRE2, I.FIRE0, I.WHITE), 0xE013, BADGE_H, BADGE_ASCENT)
    provs.append({"type": "space", "advances": {chr(0xE003): -8}})
    return {"providers": provs}


# ============================================================================================
#  skydefender:hud (barre d'action)
# ============================================================================================

HUD_SPELL = 0xE100        # + index du sort dans icons.SPELLS
HUD_GAUGE = 0xE120        # + crans remplis (0..10)
HUD_GAUGE_READY = 0xE12B  # jauge pleine, dorée : sort prêt
HUD_EMPTY = 0xE10F        # case vide du deck : médaillon éteint marqué d'un « ? »
HUD_SPELL_MAX = 15        # U+E100..E10E : les 15 premiers sorts ; les suivants vont en U+E130 + k
HUD_SPELL_EXTRA = 0xE130  # (U+E10F est la case vide, U+E120.. les jauges)
GAUGE_STEPS = 10
SPACES = {0xF801: -1, 0xF802: -2, 0xF803: -3, 0xF804: -4, 0xF808: -8, 0xF810: -16, 0xF820: -32,
          0xF840: -64, 0xF880: -128, 0xF821: 1, 0xF822: 2, 0xF824: 4, 0xF828: 8, 0xF830: 16}


def gauge(filled: int, ready: bool = False) -> Image.Image:
    """Jauge de recharge : 10 crans dans un cadre, 2× la résolution d'affichage (84×16 → 42×8)."""
    W, H = 84, 16
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bevel(img, 0, 2, W - 1, H - 3, I.NIGHT1, I.NIGHT2, I.NIGHT0, edge=I.NIGHT0)
    for k in range(GAUGE_STEPS):
        x0 = 3 + k * 8
        if ready:
            cols = (I.GOLD2, I.GOLD3, I.GOLD1)
        elif k < filled:
            cols = (I.ICE1, I.ICE2, I.ICE0)
        else:
            cols = (I.NIGHT1, I.NIGHT2, I.NIGHT0)
        bevel(img, x0, 5, x0 + 6, H - 6, *cols)
    return img


def hud_spell_char(i: int) -> int:
    """Caractère de la mini-icône du sort de rang i dans icons.SPELLS."""
    return HUD_SPELL + i if i < HUD_SPELL_MAX else HUD_SPELL_EXTRA + i - HUD_SPELL_MAX


def hud_font(tex_dir) -> dict:
    tex_dir.mkdir(parents=True, exist_ok=True)
    provs = [{"type": "space", "advances": {chr(k): v for k, v in SPACES.items()}}]
    for i, sid in enumerate(I.SPELLS):
        I.spell_icon(sid).save(tex_dir / f"spell_{sid}.png")
        provs.append({"type": "bitmap", "file": f"skydefender:font/hud/spell_{sid}.png", "height": 16, "ascent": 12,
                      "chars": [chr(hud_spell_char(i))]})
    for k in range(GAUGE_STEPS + 1):
        gauge(k).save(tex_dir / f"gauge_{k}.png")
        provs.append({"type": "bitmap", "file": f"skydefender:font/hud/gauge_{k}.png", "height": 8, "ascent": 6,
                      "chars": [chr(HUD_GAUGE + k)]})
    gauge(GAUGE_STEPS, ready=True).save(tex_dir / "gauge_ready.png")
    provs.append({"type": "bitmap", "file": "skydefender:font/hud/gauge_ready.png", "height": 8, "ascent": 6,
                  "chars": [chr(HUD_GAUGE_READY)]})
    empty_spell_icon().save(tex_dir / "spell_empty.png")
    provs.append({"type": "bitmap", "file": "skydefender:font/hud/spell_empty.png", "height": 16, "ascent": 12,
                  "chars": [chr(HUD_EMPTY)]})
    return {"providers": provs}


def empty_spell_icon() -> Image.Image:
    """Case vide du deck : le médaillon éteint des menus, avec un « ? » doré au centre."""
    c = I.Canvas()
    I.menu_empty(c)
    q = I.Canvas()
    q.arc(16, 12.2, 4.0, 180, 405, 2.6, I.GOLD2)
    q.line([(18.8, 15.0), (16, 17.0), (16, 19.0)], 2.6, I.GOLD2)
    q.circle(16, 23.2, 1.6, I.GOLD2)
    base = c.reduce(outline=I.OUTLINE)
    base.alpha_composite(q.reduce(outline=I.OUTLINE))
    return base


# ============================================================================================
#  skydefender:hud_label (nom des sorts écrit au-dessus des jauges, dans la barre d'action)
# ============================================================================================

# Police pixel 5×7 en majuscules, en blanc (teintée par la couleur du texte). Cellule de 8×24 :
# glyphe sur les rangées 2..8 (accents en 0..1), le reste transparent. Avec height 24 et
# ascent 22, le bas des lettres tombe 13 px au-dessus de la ligne de base : juste au-dessus de
# l'icône du sort (ascent 12), donc un nom plus large que la jauge ne chevauche rien.
LABEL_CHARS = ["ABCDEFGHIJKLMNOP", "QRSTUVWXYZÉÈ!'.\u0000"]   # \u0000 : case vide
LABEL_CELL_W, LABEL_CELL_H = 8, 24


def hud_label_font(tex_dir) -> dict:
    tex_dir.mkdir(parents=True, exist_ok=True)
    rows = LABEL_CHARS
    sheet = Image.new("RGBA", (LABEL_CELL_W * 16, LABEL_CELL_H * len(rows)), (0, 0, 0, 0))
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "\u0000":
                continue
            draw_text(sheet, ch, c * LABEL_CELL_W, r * LABEL_CELL_H + 2, "#ffffff")
    sheet.save(tex_dir / "label.png")
    return {"providers": [
        {"type": "space", "advances": {" ": 3}},
        {"type": "bitmap", "file": "skydefender:font/hud/label.png", "height": LABEL_CELL_H, "ascent": 22,
         "chars": rows},
    ]}


# ============================================================================================
#  skydefender:gui (fonds de menus dans le titre du coffre)
# ============================================================================================

GUI_SPELLBOOK, GUI_UNLOCK, GUI_FAVORITES = 0xE200, 0xE201, 0xE202
GUI_START, GUI_END = 0xF000, 0xF001      # -8 avant le fond, -169 après (retour au début du titre)


def _frame(img, fill=I.NIGHT1):
    W, H = img.size
    bevel(img, 0, 0, W - 1, H - 1, fill, I.NIGHT3, I.NIGHT0, edge=I.NIGHT0)


def _parchment(img, x0, y0, x1, y1, seed):
    rect(img, x0, y0, x1, y1, I.PARCH)
    px = img.load()
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            n = I_hash(seed, x, y) % 100
            if n < 6:
                px[x, y] = hexrgb(I.WOOD4) + (255,)
            elif n > 97:
                px[x, y] = hexrgb("#fbeec8") + (255,)


def spellbook_background() -> Image.Image:
    """Livre des sorts (6 rangées) : grimoire ouvert, deux pages de parchemin, 54 cases gravées."""
    W, H = 176, 126
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bevel(img, 0, 0, W - 1, H - 1, I.WOOD1, I.WOOD2, I.WOOD0, edge=I.NIGHT0)   # couverture de cuir
    for x in (4, W - 5):                                                        # coins dorés
        for y in (4, H - 5):
            rect(img, x - 2, y - 2, x + 2, y + 2, I.GOLD1)
            rect(img, x - 1, y - 1, x + 1, y + 1, I.GOLD2)
    _parchment(img, 5, 14, 87, H - 5, 1)
    _parchment(img, 88, 14, W - 6, H - 5, 2)
    rect(img, 87, 14, 88, H - 5, I.WOOD3)                                       # reliure
    rect(img, 5, 14, W - 6, 15, I.WOOD3)
    for c in range(9):
        for r in range(6):
            socket(img, *slot_xy(c, r), frame=I.WOOD2, light=I.PARCH, inner=I.WOOD4, shade=I.WOOD3)
    rounded_mask(img)
    return img


def unlock_background() -> Image.Image:
    """Déblocage d'un sort (3 rangées) : sort (case 4), coût (13), retour (18), confirmer (22)."""
    W, H = 176, 72
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bevel(img, 0, 0, W - 1, H - 1, I.WOOD1, I.WOOD2, I.WOOD0, edge=I.NIGHT0)
    _parchment(img, 5, 14, W - 6, H - 4, 3)
    # flèche gravée du sort vers le bouton de confirmation
    x4, y4 = slot_xy(4, 0)
    rect(img, x4 + 8, y4 + 18, x4 + 9, slot_xy(4, 2)[1] - 1, I.WOOD3)
    for slot, frame, light in ((4, I.GOLD1, I.GOLD2), (13, I.GREEN0, I.GREEN1), (18, I.WOOD2, I.WOOD4),
                               (22, I.GOLD1, I.GOLD3)):
        socket(img, *slot_xy(slot % 9, slot // 9), frame=frame, light=light)
    # étoiles de part et d'autre du sort
    for x in (x4 - 22, x4 + 30):
        img.alpha_composite(small_icon(lambda cv: cv.star(8, 8, 7, 2, I.GOLD2), 16), (x, y4 + 1))
    rounded_mask(img)
    return img


COMBO_LABELS = {10: "D·G", 12: "D·D", 14: "G·D", 16: "G·G"}     # R = droit (D), L = gauche (G)


def favorites_background() -> Image.Image:
    """Favoris (6 rangées) : 4 combos (cases 10, 12, 14, 16) et leur clic, sorts en cases 27 à 53."""
    W, H = 176, 126
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _frame(img)
    stars(img, (3, 3, W - 3, 50), 40, 5)
    for slot, label in COMBO_LABELS.items():
        x, y = slot_xy(slot % 9, slot // 9)
        bevel(img, x - 4, y - 4, x + 21, y + 21, I.GOLD1, I.GOLD2, I.GOLD0, edge=I.NIGHT0)
        socket(img, x, y)
        bevel(img, x - 3, y + 22, x + 20, y + 31, I.NIGHT2, I.NIGHT3, I.NIGHT1, edge=I.NIGHT0)
        draw_text(img, label, x + 9, y + 23, I.GOLD3, center=True)
    # séparation et rayonnage des sorts
    y3 = slot_xy(0, 3)[1]
    rect(img, 3, y3 - 3, W - 4, y3 - 2, I.GOLD1)
    rect(img, 3, y3 - 2, W - 4, H - 4, I.NIGHT2)
    for c in range(9):
        for r in range(3, 6):
            socket(img, *slot_xy(c, r), frame=I.NIGHT3, light=I.NIGHT4)
    rounded_mask(img)
    return img


def gui_font(tex_dir) -> dict:
    tex_dir.mkdir(parents=True, exist_ok=True)
    provs = [{"type": "space", "advances": {chr(GUI_START): -8, chr(GUI_END): -169}}]
    for name, ch, fn in (("spellbook", GUI_SPELLBOOK, spellbook_background),
                         ("unlock", GUI_UNLOCK, unlock_background),
                         ("favorites", GUI_FAVORITES, favorites_background)):
        img = fn()
        img.save(tex_dir / f"{name}.png")
        provs.append({"type": "bitmap", "file": f"skydefender:font/gui/{name}.png", "height": img.height,
                      "ascent": 13, "chars": [chr(ch)]})
    return {"providers": provs}


# ============================================================================================
#  Aperçus
# ============================================================================================

def chest_preview(bg: Image.Image, items: dict[int, Image.Image], rows: int, title: str, zoom: int = 3) -> Image.Image:
    """Le fond posé sur un coffre vanilla approximatif, quelques objets dans leurs cases."""
    H = 17 + rows * 18 + 97
    img = Image.new("RGBA", (176, H), (198, 198, 198, 255))
    bevel(img, 0, 0, 175, H - 1, "#c6c6c6", "#ffffff", "#555555", edge="#000000")
    for c in range(9):
        for r in range(4):
            y = 17 + rows * 18 + 14 + r * 18 + (4 if r == 3 else 0)
            bevel(img, 7 + 18 * c, y, 7 + 18 * c + 17, y + 17, "#8b8b8b", "#373737", "#ffffff")
    img.alpha_composite(bg, (0, 0))
    for slot, it in items.items():
        x, y = slot_xy(slot % 9, slot // 9)
        img.alpha_composite(it.resize((16, 16), Image.NEAREST), (x + 1, y + 1))
    return img.resize((176 * zoom, H * zoom), Image.NEAREST)


# ============================================================================================
#  minecraft:anton (remplace la police TTF « Anton » de l'ancien pack ; plus utilisée par le code, voir CONTRAT §13)
# ============================================================================================

ANTON_CELL_W, ANTON_CELL_H = 8, 11      # 2 rangées pour les accents, 7 pour la lettre, 2 pour la cédille
ANTON_TOP = 2


def anton_glyph(ch: str) -> Image.Image:
    """Lettre pixel grasse (le trait est doublé vers la droite), blanche : la couleur du texte la teinte."""
    img = Image.new("RGBA", (ANTON_CELL_W, ANTON_CELL_H), (0, 0, 0, 0))
    up = ch.upper()
    if up not in FONT and up not in ACCENTS:
        return img
    on = text_pixels(up, 0, ANTON_TOP)
    bold = on | {(x + 1, y) for (x, y) in on}
    px = img.load()
    for (x, y) in bold:
        if 0 <= x < ANTON_CELL_W and 0 <= y < ANTON_CELL_H:
            px[x, y] = (255, 255, 255, 255) if y < ANTON_TOP + 5 else (222, 222, 222, 255)
    return img


ANTON_CHARS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ"
               "abcdefghijklmnopqrstuvwxyz"
               "0123456789!+-·.,:'?/()%★⚔"
               "ÉÈÀÊËÔÎÙÛÇÂÏéèàêëôîùûçâï")


def anton_font(tex_dir) -> dict:
    tex_dir.mkdir(parents=True, exist_ok=True)
    per_row = 26
    rows = [ANTON_CHARS[i:i + per_row] for i in range(0, len(ANTON_CHARS), per_row)]
    rows[-1] = rows[-1] + "\u0000" * (per_row - len(rows[-1]))     # cases vides (ignorées)
    sheet = Image.new("RGBA", (per_row * ANTON_CELL_W, len(rows) * ANTON_CELL_H), (0, 0, 0, 0))
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch != "\u0000":
                sheet.alpha_composite(anton_glyph(ch), (c * ANTON_CELL_W, r * ANTON_CELL_H))
    sheet.save(tex_dir / "anton.png")
    return {"providers": [
        {"type": "space", "advances": {" ": 5}},
        {"type": "bitmap", "file": "skydefender:font/anton.png", "height": ANTON_CELL_H, "ascent": 9, "chars": rows},
    ]}
