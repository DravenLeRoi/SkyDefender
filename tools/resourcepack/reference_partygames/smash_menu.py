"""
Menu de sélection de classe du Smash Bros (coffre de 6 rangées), dessiné dans le titre du menu.

- Image à double résolution (352×444 px pour les 176×222 px d'écran du coffre) : les noms et
  les modèles restent nets. Une police ne peut pas afficher de glyphe de plus de 256 px : l'image
  est découpée en 4 tuiles de 176×222 px (88×111 px d'écran), recollées par des espaces négatives.
- Cartes de classe de 3×3 cases (même disposition que SmashBrosClassSelector.CARD_ORIGINS) :
  trois en haut (colonnes 0-2, 3-5, 6-8, rangs 0-2), deux en bas (colonnes 0-2 et 6-8, rangs 3-5),
  cadran de l'horloge au centre (case 40). Le plugin remplit les cases d'items invisibles
  (partygames:smash/menu/vide) qui portent l'infobulle de la classe.
- La partie basse (inventaire du joueur) reste transparente : la texture vanilla reste visible.
"""
from __future__ import annotations

import math

from PIL import Image, ImageDraw

import smash_models as sm

SCALE = 2                      # pixels d'image par pixel d'écran
GUI_W, GUI_H = 176, 222        # coffre de 6 rangées
PANEL_BOTTOM = 125             # bas de la partie « coffre » (l'inventaire du joueur commence dessous)
TILE_W, TILE_H = GUI_W * SCALE // 2, GUI_H * SCALE // 2   # 176×222 px (88×111 px d'écran)

# Caractères (repris côté plugin : SmashBrosVisuals.GUI_BACKGROUND)
MENU_TILES = [0xE210, 0xE211, 0xE212, 0xE213]   # haut-gauche, haut-droite, bas-gauche, bas-droite
# Avance d'une tuile : (int)(0.5 + 176 × 0,5) + 1 = 89 px d'écran
TILE_ADVANCE = 89
SPACE_START, SPACE_STEP, SPACE_ROW, SPACE_END = 0xF000, 0xF002, 0xF003, 0xF004
SPACE_ADVANCES = {
    SPACE_START: -8,                            # début du titre (x = 8) -> bord gauche
    SPACE_STEP: 88 - TILE_ADVANCE,              # 89 -> 88 : tuile de droite
    SPACE_ROW: -(88 + TILE_ADVANCE),            # 177 -> 0 : rangée suivante
    SPACE_END: -(88 + TILE_ADVANCE) + 8,        # 177 -> 8 : retour au début du titre
}

# Cartes : (colonne, rang) de la case en haut à gauche, dans l'ordre de classes_by_difficulty()
# (= SmashBrosClass.byDifficulty() côté plugin) : de la plus simple à la plus dure.
CARDS = [(0, 0), (3, 0), (6, 0), (0, 3), (6, 3)]
# Couleur des étoiles pleines par niveau de difficulté (vert, or, rouge)
DIFFICULTY_COLORS = {1: (110, 220, 90), 2: (255, 190, 50), 3: (240, 80, 70)}


def classes_by_difficulty() -> list:
    """Classes de sm.CLASSES triées par difficulté (tri stable : ordre de l'enum à égalité)."""
    return sorted(sm.CLASSES.items(), key=lambda kv: sm.DIFFICULTY[kv[0]])
CLOCK_SLOT = (4, 4)
NAMES = {"berserker": "BERSERKER", "faucheur": "FAUCHEUR", "colosse": "COLOSSE",
         "marionnettiste": "MARIONNETTISTE", "peintre": "PEINTRE"}
# Modèles des sorts (sort 1, sort 2, ultime), comme SmashBrosVisuals.SPELLS
SPELLS = {
    "berserker": ["berserker/hache", "berserker/saut", "berserker/rage"],
    "faucheur": ["faucheur/faux_cristal", "faucheur/fiole", "faucheur/ame"],
    "colosse": ["colosse/pietinement", "colosse/cyclone", "colosse/seisme"],
    "marionnettiste": ["marionnettiste/croix", "marionnettiste/permutation", "marionnettiste/ballet"],
    "peintre": ["peintre/pinceau", "peintre/aerosol", "peintre/surf"],
}

GOLD = (242, 192, 51)
GOLD_LIGHT = (255, 236, 150)
INK = (16, 11, 22)

# ---------------------------------------------------------------------------------------------
#  Police pixel 5×7 (majuscules)
# ---------------------------------------------------------------------------------------------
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
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "01010", "01010", "00100"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    " ": ["000", "000", "000", "000", "000", "000", "000"],
}


def text_width(text: str) -> int:
    return sum(len(FONT[ch][0]) + 1 for ch in text) - 1


def draw_text(img: Image.Image, text: str, cx: int, y: int, fill, edge=INK, shadow=True, light=None) -> None:
    """Texte centré sur cx : lettres pleines, cernées d'un pixel sombre, ombre portée en bas."""
    x = cx - text_width(text) // 2
    px = img.load()
    on = set()
    for ch in text:
        rows = FONT[ch]
        for r, row in enumerate(rows):
            for c, bit in enumerate(row):
                if bit == "1":
                    on.add((x + c, y + r))
        x += len(rows[0]) + 1
    w, h = img.size
    ring = set()
    for (a, b) in on:
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1, 2 if shadow else 1):
                p = (a + dx, b + dy)
                if p not in on and 0 <= p[0] < w and 0 <= p[1] < h:
                    ring.add(p)
    for p in ring:
        px[p] = edge + (255,)
    for (a, b) in on:
        if 0 <= a < w and 0 <= b < h:
            top = light is not None and (b - y) <= 2
            px[a, b] = (light if top else fill) + (255,)


# ---------------------------------------------------------------------------------------------
#  Dessin
# ---------------------------------------------------------------------------------------------

def _hex(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _shade(c, d):
    return tuple(max(0, min(255, v + d)) for v in c)


def _mix(a, b, f):
    return tuple(int(a[k] * (1 - f) + b[k] * f) for k in range(3))


def _slot_px(col: int, row: int):
    """Coin haut-gauche (px d'image) du fond 18×18 de la case (col, rang)."""
    return (7 + col * 18) * SCALE, (17 + row * 18) * SCALE


def _glow(size: int, color, strength=1.0) -> Image.Image:
    """Halo radial (alpha décroissant) de la couleur donnée."""
    img = Image.new("RGBA", (size, size))
    px = img.load()
    c = size / 2
    for y in range(size):
        for x in range(size):
            d = math.hypot(x + 0.5 - c, y + 0.5 - c) / c
            if d < 1:
                a = int(255 * strength * (1 - d) ** 1.8)
                px[x, y] = color + (a,)
    return img


def _star(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float, fill) -> None:
    """Étoile à 5 branches cernée de sombre."""
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=fill + (255,), outline=INK + (255,))


def _difficulty(img: Image.Image, level: int) -> None:
    """Trois étoiles en haut à gauche de la carte : pleines jusqu'au niveau, éteintes ensuite."""
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([7, 7, 49, 21], 4, fill=INK + (215,))
    for i in range(3):
        on = i < level
        _star(d, 15 + i * 13, 14.5, 6.5, DIFFICULTY_COLORS[level] if on else (70, 62, 82))
        if on:
            d.point((14 + i * 13, 12), fill=(255, 255, 255, 255))   # reflet


def _card(cls: str, main, second, weapon: Image.Image, spells: list[Image.Image]) -> Image.Image:
    """Carte de classe : 108×108 px (54×54 px d'écran = 3×3 cases)."""
    S = 54 * SCALE
    img = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(img)
    # fond : dégradé de la couleur de la classe
    top, bottom = _shade(main, -25), _shade(main, -105)
    for y in range(S):
        d.line([0, y, S - 1, y], fill=_mix(top, bottom, y / (S - 1)) + (255,))
    # rayons qui partent du centre de l'illustration
    cx, cy = S // 2, 35
    rays = Image.new("RGBA", (S, S))
    rd = ImageDraw.Draw(rays)
    for i in range(12):
        a0 = i * math.tau / 12
        pts = [(cx, cy)] + [(cx + 140 * math.cos(a0 + da), cy + 140 * math.sin(a0 + da)) for da in (0, 0.13)]
        rd.polygon(pts, fill=_shade(main, 10) + (60,))
    img.alpha_composite(rays)
    # halo derrière l'arme
    img.alpha_composite(_glow(92, second, 0.75), (cx - 46, cy - 46))
    # illustration
    img.alpha_composite(weapon, (cx - weapon.width // 2, cy - weapon.height // 2))
    # bandeau du nom
    d = ImageDraw.Draw(img)
    d.rectangle([0, 63, S - 1, 77], fill=INK + (235,))
    d.line([0, 63, S - 1, 63], fill=second + (255,))
    d.line([0, 77, S - 1, 77], fill=_shade(second, -60) + (255,))
    draw_text(img, NAMES[cls], S // 2, 67, GOLD_LIGHT, light=(255, 255, 255))
    # icônes des sorts (sort 1, sort 2, ultime)
    d = ImageDraw.Draw(img)
    for i, icon in enumerate(spells):
        x = S // 2 - 34 + i * 24
        y = 81
        ring = GOLD if i == 2 else _shade(second, -20)
        d.rounded_rectangle([x - 1, y - 1, x + 20, y + 18], 3, fill=INK + (255,))
        d.rounded_rectangle([x, y, x + 19, y + 17], 3, fill=_shade(main, -80) + (255,), outline=ring + (255,))
        img.alpha_composite(icon, (x + 10 - icon.width // 2, y + 9 - icon.height // 2))
    # cadre (zone de survol) : liseré sombre, bordure de la couleur secondaire, biseau intérieur
    d.rectangle([0, 0, S - 1, S - 1], outline=INK + (255,), width=2)
    d.rectangle([2, 2, S - 3, S - 3], outline=second + (255,), width=2)
    d.line([4, 4, S - 5, 4], fill=_shade(second, 70) + (180,))
    d.line([4, 4, 4, S - 5], fill=_shade(second, 70) + (120,))
    d.rectangle([4, 4, S - 5, S - 5], outline=INK + (90,))
    # ornements en losange dans les coins
    for ox, oy in ((3, 3), (S - 4, 3), (3, S - 4), (S - 4, S - 4)):
        d.polygon([(ox, oy - 4), (ox + 4, oy), (ox, oy + 4), (ox - 4, oy)], fill=GOLD + (255,), outline=INK + (255,))
    _difficulty(img, sm.DIFFICULTY[cls])
    return img


def _center_panel() -> Image.Image:
    """Panneau central (3×3 cases) : cadran de l'horloge, mention « TEMPS »."""
    S = 54 * SCALE
    img = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(img)
    for y in range(S):
        d.line([0, y, S - 1, y], fill=_mix((44, 32, 58), (22, 15, 30), y / (S - 1)) + (255,))
    d.rectangle([0, 0, S - 1, S - 1], outline=INK + (255,), width=2)
    d.rectangle([2, 2, S - 3, S - 3], outline=_shade(GOLD, -70) + (255,), width=2)
    # cadran autour de la case 40 (au centre du panneau)
    c = S // 2
    for r, col in ((27, INK), (25, GOLD), (23, _shade(GOLD, -90)), (21, (14, 10, 20))):
        d.ellipse([c - r, c - r, c + r, c + r], fill=col + (255,))
    for k in range(12):
        a = k * math.tau / 12
        r0, r1 = (17, 21) if k % 3 == 0 else (19, 21)
        d.line([c + r0 * math.cos(a), c + r0 * math.sin(a), c + r1 * math.cos(a), c + r1 * math.sin(a)],
               fill=GOLD_LIGHT + (255,), width=2 if k % 3 == 0 else 1)
    # emplacement de l'horloge (case 18×18 d'écran)
    d.rectangle([c - 17, c - 17, c + 16, c + 16], fill=(10, 7, 14, 255), outline=_shade(GOLD, -40) + (255,))
    draw_text(img, "TEMPS", c, 6, GOLD_LIGHT)
    for x in (c - 30, c + 30):
        d.polygon([(x, S - 16), (x + 4, S - 12), (x, S - 8), (x - 4, S - 12)], fill=GOLD + (255,), outline=INK + (255,))
    d.line([c - 24, S - 12, c + 24, S - 12], fill=_shade(GOLD, -40) + (255,), width=2)
    return img


def background(loaded: dict, render_model, harden) -> Image.Image:
    """Image complète du menu (352×444 px), partie basse transparente."""
    W, H = GUI_W * SCALE, GUI_H * SCALE
    img = Image.new("RGBA", (W, H))
    d = ImageDraw.Draw(img)
    bottom = PANEL_BOTTOM * SCALE
    # panneau de fond
    d.rounded_rectangle([0, 0, W - 1, bottom + 3], 8, fill=INK + (255,))
    for y in range(2, bottom + 2):
        d.line([2, y, W - 3, y], fill=_mix((52, 36, 70), (26, 18, 36), y / bottom) + (255,))
    for i in range(-12, 40):
        x = i * 18
        d.line([x, bottom, x + 70, 2], fill=(60, 44, 80, 255), width=2)
    # bandeau du titre (texte écrit par le jeu en x 8, y 6)
    d.rounded_rectangle([4, 3, W - 5, 32], 6, fill=(14, 9, 20, 255))
    d.line([10, 32, W - 11, 32], fill=GOLD + (255,), width=2)
    for x in (9, W - 10):
        d.polygon([(x, 13), (x + 4, 17), (x, 21), (x - 4, 17)], fill=GOLD + (255,))
    # cartes
    for (cls, (mid, main, second)), (col, row) in zip(classes_by_difficulty(), CARDS):
        main, second = _hex(main), _hex(second)
        model = loaded[mid]
        rot = model["display"].get("gui", {}).get("rotation", [0, 0, 0])
        weapon = harden(render_model(model, rot, 56, 6))
        icons = []
        for sid in SPELLS[cls]:
            m = loaded[sid]
            r = m["display"].get("gui", {}).get("rotation", [0, 0, 0])
            icons.append(harden(render_model(m, r, 15, 6)))
        x, y = _slot_px(col, row)
        img.alpha_composite(_card(cls, main, second, weapon, icons), (x, y))
    x, y = _slot_px(3, 3)
    img.alpha_composite(_center_panel(), (x, y))
    return img


def tiles(img: Image.Image) -> list[Image.Image]:
    """4 tuiles de 176×222 px. La dernière colonne de chaque tuile reçoit un pixel presque
    transparent : le client mesure la largeur d'un glyphe jusqu'à sa dernière colonne non vide."""
    out = []
    for ty in range(2):
        for tx in range(2):
            t = img.crop((tx * TILE_W, ty * TILE_H, (tx + 1) * TILE_W, (ty + 1) * TILE_H))
            if t.getpixel((TILE_W - 1, TILE_H - 1))[3] == 0:
                t.putpixel((TILE_W - 1, TILE_H - 1), (0, 0, 0, 1))
            out.append(t)
    return out


def font_providers(ns: str) -> list[dict]:
    """Fournisseurs de police des 4 tuiles (fichiers font/smash/menu_<i>.png)."""
    provs = []
    for i, ch in enumerate(MENU_TILES):
        provs.append({"type": "bitmap", "file": f"{ns}:font/smash/menu_{i}.png", "height": GUI_H // 2,
                      "ascent": 13 if i < 2 else 13 - GUI_H // 2, "chars": [chr(ch)]})
    return provs


def chosen_badge() -> Image.Image:
    """Pastille « choisi » (32×32) : médaillon doré, coche blanche."""
    img = Image.new("RGBA", (32, 32))
    d = ImageDraw.Draw(img)
    d.ellipse([3, 3, 28, 28], fill=INK + (255,))
    d.ellipse([5, 5, 26, 26], fill=(200, 140, 20, 255))
    d.ellipse([6, 6, 25, 23], fill=GOLD + (255,))
    d.ellipse([9, 7, 18, 12], fill=GOLD_LIGHT + (255,))
    pts = [(10, 16), (14, 20), (22, 11)]
    d.line(pts, fill=INK + (255,), width=5, joint="curve")
    d.line(pts, fill=(255, 255, 255, 255), width=3, joint="curve")
    return img


def preview(img: Image.Image, badge: Image.Image, out, zoom=2) -> None:
    """Aperçu : le menu sur un fond de coffre vanilla approximatif, pastille sur la 1re carte."""
    W, H = GUI_W * SCALE * zoom, GUI_H * SCALE * zoom
    k = SCALE * zoom
    sheet = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(sheet)
    d.rounded_rectangle([0, 0, W - 1, H - 1], 4 * k, fill=(198, 198, 198, 255), outline=(0, 0, 0, 255), width=k)
    for row in range(4):
        for col in range(9):
            x, y = (7 + col * 18) * k, (139 + row * 18 + (4 if row == 3 else 0)) * k
            d.rectangle([x, y, x + 18 * k - 1, y + 18 * k - 1], fill=(139, 139, 139, 255))
            d.rectangle([x + k, y + k, x + 17 * k - 1, y + 17 * k - 1], fill=(160, 160, 160, 255))
    sheet.alpha_composite(img.resize((img.width * zoom, img.height * zoom), Image.NEAREST))
    # titre (écrit par le jeu)
    d = ImageDraw.Draw(sheet)
    d.text((8 * k, 6 * k), "* Choisir une classe *", fill=GOLD + (255,))
    # pastille sur la case en haut à droite de la 1re carte (case 2)
    bx, by = (8 + 2 * 18) * k, 18 * k
    sheet.alpha_composite(badge.resize((16 * k, 16 * k), Image.NEAREST), (bx, by))
    # horloge (case 40)
    cx, cy = (8 + 4 * 18) * k, (18 + 4 * 18) * k
    d.ellipse([cx + k, cy + k, cx + 15 * k, cy + 15 * k], fill=(230, 190, 60, 255), outline=(60, 40, 10, 255), width=k)
    sheet.save(out)
