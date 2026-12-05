#!/usr/bin/env python3
"""
Menus du lobby SkyDefender, dessinés dans le titre du coffre (même technique que les menus de
PartyGames : smash_menu.py, gen_lobby.py).

  teams          : « Rejoindre une équipe ». Reprend l'illustration de l'ancien pack (ciel du soir,
                   château, portraits attaquant / défenseur / fantôme), recalée sur les cases :
                   attaquants 1-3 × 0-3, défenseurs 5-7 × 0-3, spectateurs 3-5 × 4-5. Les pastilles
                   en haut des cartes reçoivent le nombre de joueurs (texte écrit par le plugin) ; un
                   calque « chosen_<équipe> » entoure la carte de l'équipe du joueur.
  settings_main  : panneau de l'hôte : 3 cartes (Équipes, Bordure, Récolte), ligne d'état, et le
                   gros bouton en calque (« launch » : lancer, « cancel » : annuler le lancement).
  settings_<p>   : une page de réglages : 6 cartes de 4 × 2 cases (colonnes 0-3 et 5-8), bouton
                   Retour en case 49. Carte : icône (objet vanilla posé par le plugin), libellé,
                   [−] valeur [+] (la valeur est écrite par le plugin), ou [✗] OUI/NON [✓], ou un
                   bouton « MODIFIER ».

Polices produites :
  skydefender:lobby        fonds (tuiles ≤ 256 px de texture, double résolution), calques, espaces
                           (U+F100+k : −2^k px, U+F120+k : +2^k px).
  skydefender:lobby_row<r> texte des valeurs, centré verticalement dans le rang r du coffre (0..5, et 6 sous le coffre).
Le plugin lit src/main/resources/lobby_gui.json (chaînes des fonds et calques, chasse des lettres).

Utilisation seule : python lobby_menu.py   (aperçus dans resourcepack/apercus/lobby/)
"""
from __future__ import annotations

import json
import math
import random
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw

import hud
import icons as I

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"
FONT_ID = "lobby"
PLUGIN_JSON = ROOT / "src" / "main" / "resources" / "lobby_gui.json"
OLD_TEAMS = TOOLS / "sources" / "teams_kearraa.png"      # illustration de l'ancien pack (256×256)

K = 2                         # pixels de texture par pixel d'écran
TITLE_X = 8                   # début du titre d'un coffre
SPACE_NEG, SPACE_POS = 0xF100, 0xF120
TILE_BASE = 0xE300            # glyphes des fonds et calques (alloués à la suite)
TEXT_TOPS = {r: 17 + 18 * r + 5 for r in range(6)}      # haut du texte (7 px) dans chaque rang
TEXT_TOPS[6] = 131                                       # sous le coffre (pastille des spectateurs)

hexrgb = I.hexrgb


def rgba(col, a=255):
    return hexrgb(col) + (a,) if isinstance(col, str) else tuple(col[:3]) + (a,)


def slot_xy(col, row):
    """Coin haut-gauche du cadre 18×18 de la case (col, row) du coffre (objet à +1, +1)."""
    return 7 + 18 * col, 17 + 18 * row


# ============================================================================================
#  Dessin en coordonnées d'écran sur une image K× (origine = coin du coffre, décalable)
# ============================================================================================

class Board:
    """Image à K× couvrant le rectangle d'écran (ox, oy, w, h) ; on dessine en pixels d'écran."""

    def __init__(self, ox, oy, w, h):
        self.ox, self.oy, self.w, self.h = ox, oy, w, h
        self.img = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)

    def P(self, x, y):
        return (round((x - self.ox) * K), round((y - self.oy) * K))

    def rect(self, x0, y0, x1, y1, col, a=255):
        """Rectangle plein, bornes d'écran incluses (x1, y1 compris)."""
        (a0, b0), (a1, b1) = self.P(x0, y0), self.P(x1 + 1, y1 + 1)
        self.d.rectangle([a0, b0, a1 - 1, b1 - 1], fill=rgba(col, a))

    def fine(self, x0, y0, x1, y1, col, a=255):
        """Rectangle en pixels de texture (demi-pixels d'écran) : x0..x1 en écran, réels."""
        (a0, b0), (a1, b1) = self.P(x0, y0), self.P(x1, y1)
        self.d.rectangle([a0, b0, a1 - 1, b1 - 1], fill=rgba(col, a))

    def ellipse(self, x0, y0, x1, y1, col, a=255):
        (a0, b0), (a1, b1) = self.P(x0, y0), self.P(x1, y1)
        self.d.ellipse([a0, b0, a1 - 1, b1 - 1], fill=rgba(col, a))

    def poly(self, pts, col, a=255):
        self.d.polygon([self.P(x, y) for x, y in pts], fill=rgba(col, a))

    def paste(self, im, x, y):
        """Colle une image K× dont le coin est à (x, y) d'écran."""
        self.img.alpha_composite(im, self.P(x, y))

    def text(self, s, x, y, fill, edge=None, light=None, dark=None, scale=1, center=False, shadow=None):
        """Texte pixel (police 5×7 de hud.py) ; scale 1 = 1 px d'écran par point, 1.5 permis."""
        sc = int(round(scale * K))
        px, py = self.P(x, y)
        if center:
            px -= hud.text_width(s, sc) // 2
        if shadow:
            hud.draw_text(self.img, s, px, py + max(1, sc // 2), shadow, scale=sc)
        hud.draw_text(self.img, s, px, py, fill, edge=edge, light=light, dark=dark, scale=sc)


def text_w(s, scale=1):
    return hud.text_width(s, 1) * scale


# ============================================================================================
#  Éléments communs
# ============================================================================================

def bevel(b: Board, x0, y0, x1, y1, fill, light, dark, edge=None):
    if edge:
        b.rect(x0, y0, x1, y1, edge)
        x0, y0, x1, y1 = x0 + 1, y0 + 1, x1 - 1, y1 - 1
    b.rect(x0, y0, x1, y1, dark)
    b.rect(x0, y0, x1 - 1, y1 - 1, light)
    b.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, fill)


def gradient(b: Board, x0, y0, x1, y1, top, bottom, a=255):
    t, bo = hexrgb(top) if isinstance(top, str) else top, hexrgb(bottom) if isinstance(bottom, str) else bottom
    _, by0 = b.P(x0, y0)
    _, by1 = b.P(x1 + 1, y1 + 1)
    bx0, _ = b.P(x0, y0)
    bx1, _ = b.P(x1 + 1, y0)
    for y in range(by0, by1):
        f = (y - by0) / max(1, by1 - by0 - 1)
        c = tuple(int(t[i] * (1 - f) + bo[i] * f) for i in range(3))
        b.d.line([bx0, y, bx1 - 1, y], fill=c + (a,))


def stud(b: Board, x, y, gem=I.ICE2):
    """Clou doré à gemme (coins des cartes), 5×5 px d'écran centré sur (x, y)."""
    b.rect(x - 2, y - 2, x + 2, y + 2, I.NIGHT0)
    b.fine(x - 1.5, y - 1.5, x + 2.5, y + 2.5, I.GOLD2)
    b.fine(x - 1.5, y - 1.5, x + 2.0, y + 2.0, I.GOLD3)
    b.fine(x - 1.0, y - 1.0, x + 2.0, y + 2.0, I.GOLD1)
    b.fine(x - 0.5, y - 0.5, x + 1.5, y + 1.5, gem)
    b.fine(x - 0.5, y - 0.5, x + 0.5, y + 0.5, I.WHITE)


def starfield(b: Board, x0, y0, x1, y1, n, seed):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y = rnd.uniform(x0, x1), rnd.uniform(y0, y1)
        col = rnd.choice((I.NIGHT4, I.NIGHT5, I.NIGHT5, I.WHITE, I.GOLD3))
        a = rnd.randint(120, 255)
        if rnd.random() < 0.15:
            b.fine(x - 0.5, y - 1.5, x + 1.0, y + 2.0, col, a // 2)
            b.fine(x - 1.5, y - 0.5, x + 2.0, y + 1.0, col, a // 2)
        b.fine(x, y, x + 0.5, y + 0.5, col, a)


THEMES = {   # carte : (haut du dégradé, bas, liseré, reflet)
    "team": ("#3a1d4a", "#150c22", "#8a3a8a", "#d77ad7"),
    "red": ("#6e1a12", "#2a0a08", I.FIRE1, I.FIRE2),
    "blue": ("#1d3f7a", "#0b1430", I.NIGHT3, I.NIGHT4),
    "border": ("#3b1d6e", "#140a2e", I.SHADOW1, I.SHADOW2),
    "harvest": ("#1c4a2a", "#08180e", I.GREEN1, I.GREEN2),
    "gold": ("#5a3a0c", "#22140a", I.GOLD1, I.GOLD2),
    "hallows": ("#2c2a3a", "#0c0b14", "#8a8d93", "#e4e8ee"),   # Reliques de la Mort : argent sur nuit
    "ores": ("#1e3348", "#08101c", I.ICE1, I.ICE2),            # Minerais spéciaux : roche bleu nuit, liseré cristal
}


def card_box(c0, r0, c1, r1):
    x0, y0 = slot_xy(c0, r0)
    x1, y1 = slot_xy(c1, r1)
    return x0, y0, x1 + 17, y1 + 17


def card(b: Board, c0, r0, c1, r1, theme, studs=True):
    top, bottom, rim, shine = THEMES[theme]
    x0, y0, x1, y1 = card_box(c0, r0, c1, r1)
    b.rect(x0, y0, x1, y1, I.NIGHT0)
    b.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, I.GOLD1)
    b.rect(x0 + 1, y0 + 1, x1 - 1, y0 + 1, I.GOLD2)
    b.rect(x0 + 1, y0 + 1, x0 + 1, y1 - 1, I.GOLD2)
    b.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, I.NIGHT0)
    gradient(b, x0 + 3, y0 + 3, x1 - 3, y1 - 3, top, bottom)
    b.fine(x0 + 3, y0 + 3, x1 - 2, y0 + 3.5, shine, 150)
    b.fine(x0 + 3, y0 + 3, x0 + 3.5, y1 - 2, rim, 160)
    if studs:
        for (x, y) in ((x0 + 2, y0 + 2), (x1 - 2, y0 + 2), (x0 + 2, y1 - 2), (x1 - 2, y1 - 2)):
            stud(b, x, y)


def socket(b: Board, col, row, theme, round_=True):
    """Alvéole d'objet (cases à icône)."""
    top, bottom, rim, shine = THEMES[theme]
    x, y = slot_xy(col, row)
    if round_:
        b.ellipse(x - 0.5, y - 0.5, x + 18.5, y + 18.5, I.NIGHT0)
        b.ellipse(x + 0.5, y + 0.5, x + 17.5, y + 17.5, I.GOLD1)
        b.ellipse(x + 1.5, y + 1.5, x + 16.5, y + 16.5, bottom)
        b.ellipse(x + 2.5, y + 3.0, x + 15.5, y + 16.5, top)
    else:
        b.rect(x, y, x + 17, y + 17, I.NIGHT0)
        b.rect(x + 1, y + 1, x + 16, y + 16, bottom)


def well(b: Board, x0, y0, x1, y1, theme):
    """Puits sombre où le plugin écrit une valeur."""
    top, bottom, rim, shine = THEMES[theme]
    b.rect(x0, y0, x1, y1, I.NIGHT0)
    b.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, rim)
    b.rect(x0 + 1, y1 - 1, x1 - 1, y1 - 1, shine)
    b.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, "#07081a")
    b.fine(x0 + 2, y0 + 2, x1 - 1, y0 + 2.5, I.NIGHT0)


def gem_button(b: Board, col, row, kind):
    """Bouton rond d'une case : '-' rouge, '+' vert, 'no' (croix) rouge, 'yes' (coche) vert, 'back'."""
    x, y = slot_xy(col, row)
    cols = {"-": (I.FIRE0, I.FIRE1, I.FIRE2), "no": (I.FIRE0, I.FIRE1, I.FIRE2),
            "+": (I.GREEN0, I.GREEN1, I.GREEN2), "yes": (I.GREEN0, I.GREEN1, I.GREEN2),
            "back": (I.NIGHT1, I.NIGHT3, I.NIGHT4)}[kind]
    dark, mid, light = cols
    b.ellipse(x + 0.5, y + 0.5, x + 17.5, y + 17.5, I.NIGHT0)
    b.ellipse(x + 1.5, y + 1.5, x + 16.5, y + 16.5, I.GOLD1)
    b.ellipse(x + 2.5, y + 2.5, x + 15.5, y + 15.5, dark)
    b.ellipse(x + 2.5, y + 2.5, x + 15.5, y + 14.5, mid)
    b.ellipse(x + 4.5, y + 3.5, x + 10.0, y + 7.0, light, 170)
    cx, cy = x + 9, y + 9
    w = I.WHITE
    if kind in ("-", "+"):
        b.fine(cx - 4, cy - 1, cx + 4, cy + 1, I.NIGHT0)
        b.fine(cx - 3.5, cy - 0.5, cx + 3.5, cy + 0.5, w)
        if kind == "+":
            b.fine(cx - 1, cy - 4, cx + 1, cy + 4, I.NIGHT0)
            b.fine(cx - 3.5, cy - 0.5, cx + 3.5, cy + 0.5, w)
            b.fine(cx - 0.5, cy - 3.5, cx + 0.5, cy + 3.5, w)
    elif kind == "no":
        for t in range(-3, 4):
            b.fine(cx + t - 0.5, cy + t - 0.5, cx + t + 1, cy + t + 1, w)
            b.fine(cx + t - 0.5, cy - t - 0.5, cx + t + 1, cy - t + 1, w)
    elif kind == "yes":
        for t in range(0, 3):
            b.fine(cx - 3.5 + t, cy + t - 0.5, cx - 2 + t, cy + t + 1, w)
        for t in range(0, 6):
            b.fine(cx - 1 + t, cy + 2 - t - 0.5, cx + 0.5 + t, cy + 2 - t + 1, w)
    elif kind == "back":
        b.poly([(cx - 5, cy), (cx - 1, cy - 4), (cx - 1, cy - 2), (cx + 4, cy - 2), (cx + 4, cy + 2),
                (cx - 1, cy + 2), (cx - 1, cy + 4)], w)


def castle(b: Board, x0, base, x1, seed, col=I.NIGHT0, lit=I.GOLD2):
    """Silhouette du château et des tours, fenêtres allumées."""
    rnd = random.Random(seed)
    x = x0
    while x < x1:
        w = rnd.choice((5, 7, 9, 11))
        h = rnd.choice((6, 9, 12, 16, 20))
        b.rect(x, base - h, x + w - 1, base, col)
        if h >= 12:
            b.poly([(x - 1, base - h), (x + w / 2, base - h - w), (x + w, base - h)], col)
        for wy in range(base - h + 3, base - 2, 5):
            if rnd.random() < 0.5:
                b.fine(x + w / 2 - 0.5, wy, x + w / 2 + 0.5, wy + 1.5, lit, 220)
        x += w + rnd.choice((0, 1, 2))


def settings_frame(b: Board, title: str):
    """Fond commun du panneau de l'hôte : ciel nocturne, cadre doré, bandeau du titre."""
    W, H = b.w, b.h
    b.rect(0, 0, W - 1, H - 1, I.NIGHT0)
    gradient(b, 1, 1, W - 2, H - 2, "#2a356f", "#120f2e")
    starfield(b, 2, 2, W - 3, H - 20, 90, 7)
    # lune
    b.ellipse(150, 18, 166, 34, "#fff3c4", 230)
    b.ellipse(146, 15, 161, 31, "#252f66", 255)
    castle(b, 2, H - 2, W - 3, 3, col="#0d0e26")
    # cadre doré
    b.rect(1, 1, W - 2, 1, I.GOLD2)
    b.rect(1, 1, 1, H - 2, I.GOLD2)
    b.rect(W - 2, 1, W - 2, H - 2, I.GOLD1)
    b.rect(1, H - 2, W - 2, H - 2, I.GOLD1)
    # bandeau du titre
    bx0, bx1 = 24, W - 25
    b.poly([(bx0 - 12, 3), (bx0 + 2, 3), (bx0 + 2, 14), (bx0 - 12, 14), (bx0 - 7, 8.5)], I.FIRE0)
    b.poly([(bx1 + 12, 3), (bx1 - 2, 3), (bx1 - 2, 14), (bx1 + 12, 14), (bx1 + 7, 8.5)], I.FIRE0)
    b.poly([(bx0 - 10, 4), (bx0 + 1, 4), (bx0 + 1, 13), (bx0 - 10, 13), (bx0 - 6, 8.5)], I.FIRE1)
    b.poly([(bx1 + 10, 4), (bx1 - 1, 4), (bx1 - 1, 13), (bx1 + 10, 13), (bx1 + 6, 8.5)], I.FIRE1)
    b.rect(bx0, 1, bx1, 16, I.NIGHT0)
    b.rect(bx0 + 1, 2, bx1 - 1, 15, I.GOLD1)
    b.rect(bx0 + 1, 2, bx1 - 1, 2, I.GOLD3)
    b.rect(bx0 + 2, 3, bx1 - 2, 14, I.NIGHT0)
    gradient(b, bx0 + 3, 4, bx1 - 3, 13, "#2d3c86", "#141a4a")
    stud(b, bx0 + 1, 8.5)
    stud(b, bx1 - 1, 8.5)
    b.text(title, W / 2, 4, I.GOLD2, edge=I.NIGHT0, light=I.GOLD3, dark=I.GOLD1, scale=1.5, center=True)


# ============================================================================================
#  Icônes dessinées (cartes du menu principal)
# ============================================================================================

def icon_border() -> Image.Image:
    """Bordure : anneau violet lumineux, flèches vers le centre, île au milieu (64 px)."""
    c = I.Canvas(32)
    c.ring(16, 16, 14, 11.5, I.SHADOW2)
    c.ring(16, 16, 12.6, 12.0, I.WHITE)
    for a in range(0, 360, 90):
        r = math.radians(a + 45)
        x, y = 16 + 9.5 * math.cos(r), 16 + 9.5 * math.sin(r)
        c.line([(x, y), (16 + 5.5 * math.cos(r), 16 + 5.5 * math.sin(r))], 1.6, I.GOLD3)
        tip = (16 + 4.2 * math.cos(r), 16 + 4.2 * math.sin(r))
        side = math.radians(a + 45 + 90)
        c.poly([tip, (16 + 6.5 * math.cos(r) + 2 * math.cos(side), 16 + 6.5 * math.sin(r) + 2 * math.sin(side)),
                (16 + 6.5 * math.cos(r) - 2 * math.cos(side), 16 + 6.5 * math.sin(r) - 2 * math.sin(side))], I.GOLD3)
    c.ellipse(16, 17, 3.6, 2.2, I.GREEN1)
    c.poly([(12.6, 17.4), (19.4, 17.4), (16, 21.5)], I.WOOD2)
    return c.reduce()


def icon_harvest() -> Image.Image:
    """Récolte : pioche et hache croisées, diamant."""
    c = I.Canvas(32)
    c.line([(7, 26), (24, 9)], 2.2, I.WOOD3)
    c.line([(25, 26), (8, 9)], 2.2, I.WOOD2)
    c.poly([(17, 6), (22, 4), (28, 8), (29, 13), (25, 9), (20, 8)], I.STONE3)       # pioche
    c.poly([(3, 8), (9, 4), (12, 9), (8, 14)], I.STONE3)                             # hache
    c.poly([(4, 8.5), (8.5, 5.5), (10.5, 9), (7.5, 12.5)], I.STONE2)
    c.poly([(16, 17), (20, 21), (16, 27), (12, 21)], I.ICE2)
    c.poly([(16, 17), (18, 21), (16, 27)], I.ICE1)
    return c.reduce()


def icon_launch(cancel=False) -> Image.Image:
    c = I.Canvas(16)
    if cancel:
        c.line([(4, 4), (12, 12)], 2.6, I.WHITE)
        c.line([(12, 4), (4, 12)], 2.6, I.WHITE)
    else:
        c.poly([(5, 3), (13, 8), (5, 13)], I.WHITE)
    return c.reduce(outline=None)


def render_icon(model_id: str, size_px: int) -> Image.Image | None:
    """Rendu d'un modèle 3D du pack (vue inventaire), à size_px de texture."""
    try:
        import modelkit as mk
        m = mk.load_bbmodel(mk.bb_path(model_id))
        rot = tuple(m["display"].get("gui", {}).get("rotation", (18, -28, 0)))
        return mk.harden(mk.render_model(m, rot, size_px), outline=hexrgb(I.NIGHT0))
    except Exception as e:          # modèle absent : on continue sans
        print("  rendu", model_id, "indisponible :", e)
        return None


# ============================================================================================
#  Pages de réglages
# ============================================================================================

# Positions des 6 cartes (case en haut à gauche), dans l'ordre de SettingsMenu.Page côté plugin
CARD_ORIGINS = [(0, 0), (5, 0), (0, 2), (5, 2), (0, 4), (5, 4)]
BACK_SLOT = 49

# page -> (titre, thème, cartes) ; carte = (type, ligne 1, ligne 2) ou None
# type : "num" ([−] valeur [+]), "bool" ([✗] OUI/NON [✓]), "action" (bouton MODIFIER, ou le libellé donné
# en 4e élément facultatif : ("action", ligne 1, ligne 2, "OUVRIR"))
PAGES = {
    "teams": ("ÉQUIPES", "blue", [
        ("num", "PLACES", "DÉFENSE"), ("bool", "TIRS", "ALLIÉS"),
        ("num", "VIES", "DÉFENSE"), ("num", "SANTÉ", "JOUEUR"),
        ("num", "DÉLAI", "DE RETOUR"), ("num", "BOUCLIER", "AU RETOUR")]),
    "border": ("BORDURE", "border", [
        ("bool", "BORDURE", "ACTIVÉE"), ("num", "RÉDUCTION", "À LA MIN."),
        ("num", "RAYON", "DE DÉPART"), ("num", "RAYON", "FINAL"),
        ("num", "VITESSE", "BLOCS/S"), ("num", "DÉGÂTS", "PV/BLOC")]),
    "harvest": ("RÉCOLTE", "harvest", [
        ("bool", "ARBRES", "D'UN COUP"), ("bool", "CUT-", "CLEAN"),
        ("action", "MINERAIS", "GÉNÉRATION", "OUVRIR"), ("num", "POMMES", "CHANCE"),
        ("num", "OUTILS", "RAPIDES"), ("num", "OUTILS", "SOLIDES")]),
    "rules": ("RÈGLES DU JEU", "gold", [
        ("num", "PVP À LA", "MINUTE"), ("num", "RETOUR", "SI DÉCO."),
        ("action", "KIT DE", "DÉPART"), None,
        ("action", "FIN DE", "PARTIE", "OUVRIR"), ("action", "RELIQUES", "DE LA MORT", "OUVRIR")]),
    # Fin de partie : prise du drapeau et deathmatch, page ouverte depuis la 5e carte des Règles du jeu
    "endgame": ("FIN DE PARTIE", "red", [
        ("num", "PRISE DU", "DRAPEAU"), ("bool", "DEATH-", "MATCH"),
        ("num", "DÉBUT", "À LA MIN."), ("num", "HAUTEUR", "MINIMALE"),
        ("num", "MONTÉE", "DÉGÂTS"), ("num", "DÉGÂTS", "MAXIMUM")]),
    # Reliques de la Mort (session reliques) : page ouverte depuis la 6e carte des Règles du jeu
    "relics": ("RELIQUES DE LA MORT", "hallows", [
        ("bool", "RELIQUES", "EN JEU"), ("num", "SUREAU", "RECHARGE"),
        ("num", "SUREAU", "DÉGÂTS"), ("num", "OMBRES", "DURÉE"),
        ("num", "OMBRES", "NOMBRE"), ("num", "CAPE", "RIPOSTE")]),
    # Minerais spéciaux (session minerais) : page ouverte depuis la 3e carte de Récolte
    "ores": ("MINERAIS", "ores", [
        ("num", "QUANTITÉ", "MINERAIS"), ("num", "XP DES", "MINERAIS"),
        ("num", "MINERAIS", "BONUS"), ("num", "PIERRE", "DE LUNE"),
        ("num", "PATRONUS", "DURÉE"), ("action", "GÉNÉRER", "MINERAIS", "LANCER")]),
}


def setting_card(b: Board, c0, r0, spec, theme):
    kind, l1, l2, *extra = spec
    card(b, c0, r0, c0 + 3, r0 + 1, theme)
    socket(b, c0, r0, theme)
    # libellé (2 lignes) à droite de l'icône
    lx0 = slot_xy(c0 + 1, r0)[0]
    lx1 = slot_xy(c0 + 3, r0)[0] + 15
    cx = (lx0 + lx1) / 2
    y = slot_xy(c0, r0)[1]
    for s, yy in ((l1, y + 3), (l2, y + 11)):
        over = text_w(s) - (lx1 - lx0 + 2)
        if over > 6:
            print(f"  libellé trop large : {s} ({text_w(s)} px)")
        # un libellé un peu trop large mord sur la marge droite de la carte plutôt que sur l'icône
        b.text(s, cx + min(3, max(0, over / 2)), yy, I.PARCH, light=I.WHITE, center=True, shadow=I.NIGHT0)
    yb = slot_xy(c0, r0 + 1)[1]
    if kind == "action":
        x0, x1 = slot_xy(c0, r0)[0] + 2, slot_xy(c0 + 3, r0)[0] + 15
        bevel(b, x0, yb + 1, x1, yb + 16, I.GOLD1, I.GOLD3, I.GOLD0, edge=I.NIGHT0)
        gradient(b, x0 + 2, yb + 3, x1 - 2, yb + 14, I.GOLD2, I.GOLD1)
        b.text(extra[0] if extra else "MODIFIER", (x0 + x1) / 2, yb + 5, I.NIGHT0, light=I.NIGHT1, center=True)
        return
    left, right = ("-", "+") if kind == "num" else ("no", "yes")
    gem_button(b, c0, r0 + 1, left)
    gem_button(b, c0 + 3, r0 + 1, right)
    wx0 = slot_xy(c0 + 1, r0)[0] - 1
    wx1 = slot_xy(c0 + 2, r0)[0] + 18
    well(b, wx0, yb + 2, wx1, yb + 15, theme)


def empty_slot_card(b: Board, c0, r0, theme):
    """Case de carte libre : écusson décoratif."""
    card(b, c0, r0, c0 + 3, r0 + 1, theme)
    x0, y0, x1, y1 = card_box(c0, r0, c0 + 3, r0 + 1)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for (dx, col) in ((-14, I.FIRE1), (14, I.NIGHT3)):
        b.poly([(cx + dx - 8, cy - 9), (cx + dx + 8, cy - 9), (cx + dx + 8, cy + 2), (cx + dx, cy + 10),
                (cx + dx - 8, cy + 2)], I.GOLD1)
        b.poly([(cx + dx - 6.5, cy - 7.5), (cx + dx + 6.5, cy - 7.5), (cx + dx + 6.5, cy + 1.5), (cx + dx, cy + 8),
                (cx + dx - 6.5, cy + 1.5)], col)
    b.text("VS", cx, cy - 3.5, I.GOLD2, edge=I.NIGHT0, light=I.GOLD3, center=True)


def middle_column(b: Board):
    """Colonne 4 (entre les deux rangées de cartes) : chaîne dorée et étoiles ; Retour en bas."""
    x, _ = slot_xy(4, 0)
    cx = x + 9
    for y in range(18, 106, 6):
        b.ellipse(cx - 1.5, y, cx + 1.5, y + 4, I.GOLD1)
        b.ellipse(cx - 0.5, y + 1, cx + 0.5, y + 3, "#120f2e")
    for y in (34, 70):
        b.ellipse(cx - 4, y - 4, cx + 4, y + 4, I.NIGHT0)
        b.ellipse(cx - 3, y - 3, cx + 3, y + 3, I.GOLD2)
        b.ellipse(cx - 1.5, y - 1.5, cx + 1.5, y + 1.5, I.ICE2)


def settings_page(name) -> Image.Image:
    title, theme, cards = PAGES[name]
    b = Board(0, 0, 176, 128)
    settings_frame(b, title)
    middle_column(b)
    for (c0, r0), spec in zip(CARD_ORIGINS, cards):
        if spec is None:
            empty_slot_card(b, c0, r0, theme)
        else:
            setting_card(b, c0, r0, spec, theme)
    gem_button(b, BACK_SLOT % 9, BACK_SLOT // 9, "back")
    return b.img


# ============================================================================================
#  Panneau principal
# ============================================================================================

MAIN_CARDS = [("ÉQUIPES", "blue", 0), ("BORDURE", "border", 3), ("RÉCOLTE", "harvest", 6)]
LOBBY_EDIT_SLOT = 35          # bouton « Éditer le lobby » (pinceau posé par le plugin), bout de la ligne d'état
STATUS_CX = 77                # centre du texte de la ligne d'état (colonnes 0-7)


def settings_main() -> Image.Image:
    b = Board(0, 0, 176, 128)
    settings_frame(b, "PARAMÈTRES")
    flag = render_icon("lobby/team_flag", 30 * K)
    icons_ = {"ÉQUIPES": flag, "BORDURE": icon_border().resize((30 * K, 30 * K), Image.NEAREST),
              "RÉCOLTE": icon_harvest().resize((30 * K, 30 * K), Image.NEAREST)}
    for label, theme, c0 in MAIN_CARDS:
        card(b, c0, 0, c0 + 2, 2, theme)
        x0, y0, x1, y1 = card_box(c0, 0, c0 + 2, 2)
        cx = (x0 + x1) / 2
        # ruban du nom
        b.rect(x0 + 4, y0 + 4, x1 - 4, y0 + 13, I.NIGHT0)
        gradient(b, x0 + 5, y0 + 5, x1 - 5, y0 + 12, "#2d3c86", "#141a4a")
        b.text(label, cx, y0 + 5, I.GOLD2, light=I.GOLD3, dark=I.GOLD1, center=True)
        # halo + icône
        top, bottom, rim, shine = THEMES[theme]
        b.ellipse(cx - 15, y0 + 16, cx + 15, y0 + 40, rim, 90)
        b.ellipse(cx - 10, y0 + 20, cx + 10, y0 + 36, shine, 70)
        ic = icons_[label]
        if ic is not None:
            b.paste(ic, cx - ic.width / (2 * K), y0 + 13)
        # résumé (écrit par le plugin, rang 2)
        yb = slot_xy(c0, 2)[1]
        well(b, x0 + 3, yb + 2, x1 - 3, yb + 15, theme)
    # ligne d'état (rang 3, colonnes 0-7 ; texte centré sur STATUS_CX) et bouton « Éditer le lobby » (case 35)
    y3 = slot_xy(0, 3)[1]
    xr = slot_xy(LOBBY_EDIT_SLOT % 9, 3)[0] - 3
    b.rect(5, y3 + 1, xr, y3 + 16, I.NIGHT0)
    b.rect(6, y3 + 2, xr - 1, y3 + 15, I.GOLD1)
    b.rect(6, y3 + 2, xr - 1, y3 + 2, I.GOLD3)
    b.rect(7, y3 + 3, xr - 2, y3 + 14, "#07081a")
    card(b, LOBBY_EDIT_SLOT % 9, 3, LOBBY_EDIT_SLOT % 9, 3, "blue", studs=False)
    socket(b, LOBBY_EDIT_SLOT % 9, 3, "blue")
    # cartes latérales (rangs 4-5) : Sorts à gauche (icône en case 36), Règles du jeu à droite (case 44)
    for label, theme, c0, icon_col in (("SORTS", "border", 0, 0), ("JEU", "gold", 7, 8)):
        card(b, c0, 4, c0 + 1, 5, theme, studs=False)
        socket(b, icon_col, 4, theme)
        other = c0 + 1 if icon_col == c0 else c0
        ox, oy = slot_xy(other, 4)
        stud(b, ox + 9, oy + 9, gem=I.GOLD2)
        x0, y0, x1, y1 = card_box(c0, 5, c0 + 1, 5)
        b.text(label, (x0 + x1) / 2, y0 + 5, I.GOLD2, light=I.GOLD3, dark=I.GOLD1, center=True, shadow=I.NIGHT0)
    return b.img


# ============================================================================================
#  Pages des sorts (liste, puis réglages d'un sort)
# ============================================================================================

SPELL_COLS, SPELL_ROWS = (2, 3, 4, 5, 6), (0, 1, 2, 3, 4)   # 25 alvéoles : sort i -> colonne i % 5, rang i // 5


def spells_page() -> Image.Image:
    """Liste des sorts : 25 alvéoles (rangs 0-4) ; le mode d'emploi est dans l'infobulle de chaque sort."""
    b = Board(0, 0, 176, 128)
    settings_frame(b, "SORTS")
    card(b, 1, 0, 7, 4, "border")
    for r in SPELL_ROWS:
        for c in SPELL_COLS:
            socket(b, c, r, "border")
    for c in (1, 7):                                      # colonnes d'ornement de part et d'autre
        for r in SPELL_ROWS:
            x, y = slot_xy(c, r)
            stud(b, x + 9, y + 9, gem=I.SHADOW2)
    gem_button(b, BACK_SLOT % 9, BACK_SLOT // 9, "back")
    return b.img


SPELL_CARDS = [((0, 1), ("num", "RECHARGE", "SECONDES")), ((5, 1), ("num", "COÛT", "NIVEAUX")),
               ((0, 3), ("bool", "AUTORISÉ", "EN PARTIE"))]
PARAM_CARD = (5, 3)   # réglage propre au sort : libellé écrit par le plugin (rang 3), clic sur l'icône = suivant


def param_card(b: Board, c0, r0, theme):
    """Carte de réglage dont le libellé (une ligne, rang r0) est écrit par le plugin : [icône] [libellé] / [−] valeur [+]."""
    setting_card(b, c0, r0, ("num", "", ""), theme)
    x0 = slot_xy(c0 + 1, r0)[0] - 1
    x1 = slot_xy(c0 + 3, r0)[0] + 18
    y = slot_xy(c0, r0)[1]
    well(b, x0, y + 2, x1, y + 15, theme)


PARAM_LABEL_CX = round((slot_xy(PARAM_CARD[0] + 1, 0)[0] - 1 + slot_xy(PARAM_CARD[0] + 3, 0)[0] + 18) / 2)


def spell_page() -> Image.Image:
    b = Board(0, 0, 176, 128)
    settings_frame(b, "RÉGLER UN SORT")
    # en-tête : icône du sort (case 0) et son nom (écrit par le plugin, rang 0)
    card(b, 0, 0, 8, 0, "border", studs=False)
    socket(b, 0, 0, "border")
    x0 = slot_xy(1, 0)[0]
    x1 = slot_xy(8, 0)[0] + 15
    y0 = slot_xy(0, 0)[1]
    well(b, x0, y0 + 2, x1, y0 + 15, "border")
    for (c0, r0), spec in SPELL_CARDS:
        setting_card(b, c0, r0, spec, "border")
    param_card(b, *PARAM_CARD, "border")
    gem_button(b, BACK_SLOT % 9, BACK_SLOT // 9, "back")
    return b.img


# ============================================================================================
#  Menus du joueur : /sd info (panneau), /sd craft (liste et recette)   (command/InfoMenu, CraftsMenu)
# ============================================================================================

#: Panneau du joueur : petit coffre de 3 rangs, 5 alvéoles au rang du milieu (colonne, thème) : crafts, carte, tableau
#: de droite, meubles 3D, wiki. Sous la carte, le tableau et les meubles, le plugin écrit la valeur (rang 2).
INFO_COLS = [(0, "gold"), (2, "blue"), (4, "harvest"), (6, "border"), (8, "gold")]
INFO_ROW = 1


def info_page() -> Image.Image:
    """Volontairement dépouillé (demande du 2026-12-05) : ciel, cadre, bandeau, cinq alvéoles. Pas de cartes."""
    W, H = 176, 17 + 18 * 3 + 3
    b = Board(0, 0, W, H)
    b.rect(0, 0, W - 1, H - 1, I.NIGHT0)
    gradient(b, 1, 1, W - 2, H - 2, "#2a356f", "#120f2e")
    starfield(b, 2, 2, W - 3, H - 3, 40, 11)
    b.rect(1, 1, W - 2, 1, I.GOLD2)
    b.rect(1, 1, 1, H - 2, I.GOLD2)
    b.rect(W - 2, 1, W - 2, H - 2, I.GOLD1)
    b.rect(1, H - 2, W - 2, H - 2, I.GOLD1)
    # bandeau du titre (comme les autres menus, sans les fanions)
    bx0, bx1 = 48, W - 49
    b.rect(bx0, 1, bx1, 16, I.NIGHT0)
    b.rect(bx0 + 1, 2, bx1 - 1, 15, I.GOLD1)
    b.rect(bx0 + 1, 2, bx1 - 1, 2, I.GOLD3)
    b.rect(bx0 + 2, 3, bx1 - 2, 14, I.NIGHT0)
    gradient(b, bx0 + 3, 4, bx1 - 3, 13, "#2d3c86", "#141a4a")
    b.text("INFOS", W / 2, 4, I.GOLD2, edge=I.NIGHT0, light=I.GOLD3, dark=I.GOLD1, scale=1.5, center=True)
    for col, theme in INFO_COLS:
        socket(b, col, INFO_ROW, theme)
    return b.img


def crafts_page() -> Image.Image:
    """Liste des crafts : 25 alvéoles (rangs 0-4, colonnes 2-6), Retour en case 49."""
    b = Board(0, 0, 176, 128)
    settings_frame(b, "CRAFTS")
    card(b, 1, 0, 7, 4, "gold")
    for r in SPELL_ROWS:
        for c in SPELL_COLS:
            socket(b, c, r, "gold")
    for c in (1, 7):
        for r in SPELL_ROWS:
            x, y = slot_xy(c, r)
            stud(b, x + 9, y + 9, gem=I.GOLD3)
    gem_button(b, BACK_SLOT % 9, BACK_SLOT // 9, "back")
    return b.img


RECIPE_GRID = (1, 1)          # coin de la grille 3 × 3 (colonne, rang)
RECIPE_RESULT = (7, 2)        # case du résultat


def recipe_page() -> Image.Image:
    """Une recette : nom du résultat (écrit par le plugin, rang 0), grille 3 × 3, flèche, résultat, Retour."""
    b = Board(0, 0, 176, 128)
    settings_frame(b, "RECETTE")
    # nom de l'objet
    x0 = slot_xy(0, 0)[0] + 2
    x1 = slot_xy(8, 0)[0] + 15
    y0 = slot_xy(0, 0)[1]
    well(b, x0, y0 + 2, x1, y0 + 15, "gold")
    # grille de l'établi
    c0, r0 = RECIPE_GRID
    card(b, c0, r0, c0 + 2, r0 + 2, "gold", studs=False)
    for r in range(3):
        for c in range(3):
            socket(b, c0 + c, r0 + r, "gold", round_=False)
            x, y = slot_xy(c0 + c, r0 + r)
            b.rect(x, y, x + 17, y, I.GOLD1)
            b.rect(x, y, x, y + 17, I.GOLD1)
    # flèche
    ax, ay = slot_xy(4, 2)
    cy = ay + 9
    pts = [(ax + 6, cy - 3), (ax + 20, cy - 3), (ax + 20, cy - 8), (ax + 31, cy), (ax + 20, cy + 8), (ax + 20, cy + 3),
           (ax + 6, cy + 3)]
    b.poly([(x + (1 if i in (3,) else 0), y) for i, (x, y) in enumerate(pts)], I.NIGHT0)
    b.poly([(ax + 7, cy - 2), (ax + 21, cy - 2), (ax + 21, cy - 6), (ax + 29.5, cy), (ax + 21, cy + 6), (ax + 21, cy + 2),
            (ax + 7, cy + 2)], I.GOLD2)
    b.fine(ax + 7, cy - 2, ax + 21, cy - 1, I.GOLD3)
    # résultat
    rc, rr = RECIPE_RESULT
    card(b, rc - 1, rr - 1, rc + 1, rr + 1, "gold")
    socket(b, rc, rr, "gold")
    gem_button(b, BACK_SLOT % 9, BACK_SLOT // 9, "back")
    return b.img


def launch_overlay(cancel=False) -> Image.Image:
    """Gros bouton des rangs 4-5, colonnes 2-6 : LANCER LA PARTIE (vert) ou ANNULER (rouge)."""
    b = Board(0, 0, 176, 128)
    x0, y0, x1, y1 = card_box(2, 4, 6, 5)
    x0, y0, x1, y1 = x0 - 1, y0 + 1, x1 + 1, y1 - 1
    dark, mid, light = (I.FIRE0, I.FIRE1, I.FIRE2) if cancel else (I.GREEN0, I.GREEN1, I.GREEN2)
    b.rect(x0, y0, x1, y1, I.NIGHT0)
    b.rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1, I.GOLD1)
    b.rect(x0 + 1, y0 + 1, x1 - 1, y0 + 1, I.GOLD3)
    b.rect(x0 + 2, y0 + 2, x1 - 2, y1 - 2, I.NIGHT0)
    gradient(b, x0 + 3, y0 + 3, x1 - 3, y1 - 3, light, dark)
    b.fine(x0 + 3, y0 + 3, x1 - 2, y0 + 4, I.WHITE, 120)
    for (x, y) in ((x0 + 2, y0 + 2), (x1 - 2, y0 + 2), (x0 + 2, y1 - 2), (x1 - 2, y1 - 2)):
        stud(b, x, y, gem=light)
    big, small = ("ANNULER", "LE LANCEMENT") if cancel else ("LANCER", "LA PARTIE")
    tx = (x0 + x1) / 2
    b.text(big, tx, y0 + 6, I.WHITE, edge=I.NIGHT0, light=I.WHITE, dark=I.NIGHT5, scale=2, center=True,
           shadow=dark)
    b.text(small, tx, y0 + 23, I.GOLD3, edge=I.NIGHT0, center=True)
    return b.img


# ============================================================================================
#  Menu des équipes (illustration de l'ancien pack)
# ============================================================================================

TEAMS_BOX = (-56, -41, 280, 282)       # rectangle d'écran couvert (comme l'ancien glyphe : 256 px -> 280)
ART_SCALE = 280 / 256
# cartes de l'illustration (en pixels de l'image 256×256) et case cible (c0, r0, c1, r1)
ART_CARDS = {"spec": ((102, 123, 152, 160), (3, 4, 5, 5))}
COUNT_PLATES = {"att": (2, 0), "def": (6, 0), "spec": (4, 6)}   # case (colonne, rang de texte) de la pastille
CARD_SLOTS = {"att": (1, 0, 3, 3), "def": (5, 0, 7, 3), "spec": (3, 4, 5, 5)}
# contour des cartes peintes (écran) : attaquants et défenseurs mesurés sur l'illustration,
# spectateurs = position recalée (teams_background)
ART_RECTS = {"att": (17, 20, 80, 92), "def": (90, 20, 155, 92), "spec": (59, 93, 116, 128)}


def old_teams_art() -> Image.Image:
    if OLD_TEAMS.exists():
        return Image.open(OLD_TEAMS).convert("RGBA")
    raise FileNotFoundError(f"illustration absente : {OLD_TEAMS}")


def teams_background() -> Image.Image:
    art = old_teams_art()
    ox, oy, w, h = TEAMS_BOX
    b = Board(ox, oy, w, h)
    big = art.resize((round(256 * ART_SCALE * K), round(256 * ART_SCALE * K)), Image.NEAREST)
    b.paste(big, ox, oy)
    # carte des spectateurs : recalée sur ses 6 cases (elle débordait de 6 px vers le bas)
    (ax0, ay0, ax1, ay1), (c0, r0, c1, r1) = ART_CARDS["spec"]
    crop = art.crop((ax0, ay0, ax1, ay1))
    old = (ox + ax0 * ART_SCALE, oy + ay0 * ART_SCALE, ox + ax1 * ART_SCALE, oy + ay1 * ART_SCALE)
    tx0, ty0, tx1, ty1 = ART_RECTS["spec"]      # sous les gemmes des deux grandes cartes
    # bouche le trou laissé par l'ancienne position : bandes de ciel prises juste à côté
    patch_src = big.crop((*b.P(old[0] - 12, old[1]), *b.P(old[0] - 1, old[3])))
    for x in range(int(old[0]), int(old[2]) + 1, 11):
        b.paste(patch_src, x, old[1])
    sky_below = big.crop((*b.P(old[0], old[3] + 1), *b.P(old[2], old[3] + 10)))
    b.paste(sky_below, old[0], old[3] - 8)
    fitted = crop.resize((round((tx1 - tx0 + 1) * K), round((ty1 - ty0 + 1) * K)), Image.NEAREST)
    b.paste(fitted, tx0, ty0)
    # pastilles du nombre de joueurs (le « 4 » peint de l'ancienne image disparaît dessous)
    for team, (c, r) in COUNT_PLATES.items():
        x, y = slot_xy(c, r)
        cx = x + 9
        ty = TEXT_TOPS[r]
        x0, x1 = cx - 13, cx + 13
        ty0p = ty - 3
        bevel(b, x0, ty0p, x1, ty0p + 12, "#07081a", I.GOLD2, I.GOLD0, edge=I.NIGHT0)
        b.rect(x0 + 2, ty0p + 2, x1 - 2, ty0p + 10, "#07081a")
    # rangée de la hotbar lisible (cases sombres sur l'herbe)
    hy = 17 + 108 + 14 + 54 + 4
    b.rect(5, hy - 2, 170, hy + 19, I.NIGHT0, 200)
    for c in range(9):
        x = 7 + 18 * c
        b.rect(x, hy, x + 17, hy + 17, I.WOOD0)
        b.rect(x + 1, hy + 1, x + 17, hy + 17, I.WOOD3)
        b.rect(x + 1, hy + 1, x + 16, hy + 16, "#2a2236")
    return b.img


def chosen_overlay(team: str) -> Image.Image:
    """Halo doré autour de la carte de l'équipe du joueur, médaillon coché en haut à droite."""
    x0, y0, x1, y1 = ART_RECTS[team]
    x0, y0, x1, y1 = x0 - 2, y0 - 2, x1 + 2, y1 + 2
    b = Board(x0 - 4, y0 - 4, x1 - x0 + 9, y1 - y0 + 9)
    for i, (col, a) in enumerate(((I.GOLD3, 255), (I.GOLD2, 235), (I.GOLD1, 150), (I.GOLD1, 60))):
        b.rect(x0 + i, y0 + i, x1 - i, y0 + i, col, a)
        b.rect(x0 + i, y1 - i, x1 - i, y1 - i, col, a)
        b.rect(x0 + i, y0 + i, x0 + i, y1 - i, col, a)
        b.rect(x1 - i, y0 + i, x1 - i, y1 - i, col, a)
    for (x, y) in ((x0, y0), (x0, y1), (x1, y1)):
        stud(b, x, y, gem=I.WHITE)
    # médaillon coché
    cx, cy = x1 - 1, y0 + 1
    b.ellipse(cx - 6, cy - 6, cx + 6, cy + 6, I.NIGHT0)
    b.ellipse(cx - 5, cy - 5, cx + 5, cy + 5, I.GOLD2)
    b.ellipse(cx - 4, cy - 4, cx + 4, cy + 4, I.GREEN1)
    for t in range(0, 2):
        b.fine(cx - 2.5 + t, cy + t - 0.5, cx - 1 + t, cy + t + 1, I.WHITE)
    for t in range(0, 4):
        b.fine(cx - 0.5 + t, cy + 1 - t - 0.5, cx + 1 + t, cy + 1 - t + 1, I.WHITE)
    return b.img


# ============================================================================================
#  Police : tuiles, calques, texte des valeurs
# ============================================================================================

def space_seq(n: int) -> str:
    """Suite de caractères d'espacement (police lobby) qui déplace le curseur de n px."""
    out = ""
    base = SPACE_NEG if n < 0 else SPACE_POS
    n = abs(n)
    k = 0
    while n:
        if n & 1:
            out += chr(base + k)
        n >>= 1
        k += 1
    return out


class Glyphs:
    def __init__(self, tex_dir: Path):
        self.tex_dir = tex_dir
        self.next = TILE_BASE
        self.providers = []

    def place(self, name: str, img: Image.Image, sx: int, sy: int) -> str:
        """
        Découpe une image K× posée au point d'écran (sx, sy) en tuiles ≤ 256 px de texture et
        retourne la chaîne qui l'affiche puis ramène le curseur au début du titre.
        """
        bbox = img.getbbox()
        if bbox is None:
            return ""
        # on garde des bornes alignées sur les pixels d'écran
        bx0, by0 = (bbox[0] // K) * K, (bbox[1] // K) * K
        bx1, by1 = -(-bbox[2] // K) * K, -(-bbox[3] // K) * K
        img = img.crop((bx0, by0, bx1, by1))
        sx, sy = sx + bx0 // K, sy + by0 // K
        W, H = img.size
        ncol, nrow = -(-W // 256), -(-H // 256)
        tw = -(-(W // K) // ncol) * K
        th = -(-(H // K) // nrow) * K
        seq = space_seq(sx - TITLE_X)
        for r in range(nrow):
            row_w = 0
            for c in range(ncol):
                t = img.crop((c * tw, r * th, min(W, (c + 1) * tw), min(H, (r + 1) * th)))
                if t.getbbox() is None:
                    t.putpixel((t.width - 1, t.height - 1), (0, 0, 0, 1))
                elif t.getpixel((t.width - 1, t.height - 1))[3] == 0:
                    t.putpixel((t.width - 1, t.height - 1), (0, 0, 0, 1))
                ch = chr(self.next)
                self.next += 1
                fname = f"{name}_{r}_{c}.png"
                t.save(self.tex_dir / fname)
                hpx = t.height // K
                self.providers.append({"type": "bitmap", "file": f"{NS}:font/lobby/{fname}", "height": hpx,
                                       "ascent": 13 - (sy + r * th // K), "chars": [ch]})
                adv = t.width // K + 1
                seq += ch + space_seq(-1)
                row_w += adv - 1
            seq += space_seq(-row_w)
        seq += space_seq(TITLE_X - sx)
        return seq


# ---- police des valeurs (5×7, blanche : la couleur du texte la teinte) ---------------------
TEXT_CHARS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!+-·.,:'?/()%×→≤"
              "ÉÈÀÊËÔÎÙÛÇÂÏ")
CELL_W, CELL_H, CELL_TOP = 6, 11, 2
hud.FONT.setdefault("×", ["000", "000", "101", "010", "101", "000", "000"])
hud.FONT.setdefault("→", ["00000", "00100", "00010", "11111", "00010", "00100", "00000"])
hud.FONT.setdefault("≤", ["00010", "00100", "01000", "00100", "00010", "00000", "01110"])


def text_sheet() -> tuple[Image.Image, list[str], dict]:
    chars = TEXT_CHARS + TEXT_CHARS.lower().replace("×", "").replace("→", "").replace("≤", "")
    chars = "".join(dict.fromkeys(chars))
    per_row = 32
    rows = [chars[i:i + per_row] for i in range(0, len(chars), per_row)]
    rows[-1] += "\u0000" * (per_row - len(rows[-1]))
    sheet = Image.new("RGBA", (per_row * CELL_W, len(rows) * CELL_H))
    adv = {}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == "\u0000":
                continue
            up = ch.upper() if ch.upper() in hud.FONT or ch.upper() in hud.ACCENTS else ch
            cell = Image.new("RGBA", (CELL_W, CELL_H))
            on = hud.text_pixels(up, 0, CELL_TOP)
            px = cell.load()
            for (x, y) in on:
                if 0 <= x < CELL_W and 0 <= y < CELL_H:
                    px[x, y] = (255, 255, 255, 255)
            sheet.alpha_composite(cell, (c * CELL_W, r * CELL_H))
            bb = cell.getbbox()
            adv[ch] = (bb[2] if bb else 0) + 1
    adv[" "] = 4
    return sheet, rows, adv


def text_fonts(pack: Path) -> dict:
    sheet, rows, adv = text_sheet()
    tex = pack / "assets" / NS / "textures" / "font" / "lobby" / "text.png"
    sheet.save(tex)
    fonts = {}
    for r, top in TEXT_TOPS.items():
        fid = f"{FONT_ID}_row{r}"
        data = {"providers": [
            {"type": "space", "advances": {" ": 4}},
            {"type": "bitmap", "file": f"{NS}:font/lobby/text.png", "height": CELL_H,
             "ascent": 13 - (top - CELL_TOP), "chars": rows}]}
        out = pack / "assets" / NS / "font" / f"{fid}.json"
        out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        fonts[str(r)] = f"{NS}:{fid}"
    return {"fonts": fonts, "advances": adv}


# ============================================================================================
#  Construction
# ============================================================================================

def all_backgrounds() -> dict:
    """nom -> (image K×, x d'écran, y d'écran)."""
    bg = {"teams": (teams_background(), TEAMS_BOX[0], TEAMS_BOX[1]),
          "settings_main": (settings_main(), 0, 0)}
    for p in PAGES:
        bg[f"settings_{p}"] = (settings_page(p), 0, 0)
    bg["spells"] = (spells_page(), 0, 0)
    bg["spell"] = (spell_page(), 0, 0)
    bg["info"] = (info_page(), 0, 0)
    bg["crafts"] = (crafts_page(), 0, 0)
    bg["recipe"] = (recipe_page(), 0, 0)
    return bg


ORES_BAR_STEPS = 10


def ores_amount_overlay(n: int) -> tuple[Image.Image, int, int]:
    """
    Jauge de quantité de minerais (1re carte de la page « ores ») : barre de chargement en cristal
    dessinée dans le puits de la carte, remplie à n/10, avec un cran par niveau.
    """
    c0, r0 = CARD_ORIGINS[0]
    wx0 = slot_xy(c0 + 1, r0)[0] - 1
    wx1 = slot_xy(c0 + 2, r0)[0] + 18
    wy0 = slot_xy(c0, r0 + 1)[1] + 2
    b = Board(wx0, wy0, wx1 - wx0 + 1, 14)
    x0, x1, y0, y1 = wx0 + 3, wx1 - 3, wy0 + 3, wy0 + 10     # intérieur du puits, marge de 1 px
    # rail éteint
    b.rect(x0, y0, x1, y1, "#0f1a2c")
    b.fine(x0, y1 + 0.5, x1 + 1, y1 + 1, I.ICE0, 120)
    seg = (x1 + 1 - x0) / ORES_BAR_STEPS
    fill_x = x0 + seg * n
    if n > 0:
        gradient(b, x0, y0, x0 + round(seg * n) - 1, y1, I.ICE2, I.ICE0)
        b.fine(x0, y0, fill_x, y0 + 0.5, I.WHITE, 170)                    # reflet
        b.fine(fill_x - 0.5, y0, fill_x, y1 + 1, I.WHITE, 200)            # front lumineux
    # crans entre les niveaux (sombres sur le remplissage, discrets sur le rail)
    for k in range(1, ORES_BAR_STEPS):
        x = x0 + seg * k
        lit = k < n
        b.fine(x - 0.5, y0 + 1, x, y1 + 0.5, I.NIGHT0 if lit else I.ICE0, 150 if lit else 110)
    return b.img, wx0, wy0


def all_overlays() -> dict:
    ov = {"launch": (launch_overlay(False), 0, 0), "cancel": (launch_overlay(True), 0, 0)}
    for n in range(ORES_BAR_STEPS + 1):
        ov[f"ores_amount_{n}"] = ores_amount_overlay(n)
    for team in CARD_SLOTS:
        x0, y0, _, _ = ART_RECTS[team]
        ov[f"chosen_{team}"] = (chosen_overlay(team), x0 - 6, y0 - 6)
    return ov


def build(pack: Path, previews: Path | None = None) -> dict:
    tex_dir = pack / "assets" / NS / "textures" / "font" / "lobby"
    tex_dir.mkdir(parents=True, exist_ok=True)
    for f in tex_dir.glob("*.png"):
        f.unlink()
    (pack / "assets" / NS / "font").mkdir(parents=True, exist_ok=True)
    g = Glyphs(tex_dir)
    spaces = {}
    for k in range(10):
        spaces[chr(SPACE_NEG + k)] = -(1 << k)
        spaces[chr(SPACE_POS + k)] = 1 << k
    menus, overlays = {}, {}
    bgs, ovs = all_backgrounds(), all_overlays()
    for name, (img, x, y) in bgs.items():
        menus[name] = g.place(name, img, x, y)
    for name, (img, x, y) in ovs.items():
        overlays[name] = g.place("ov_" + name, img, x, y)
    font = {"providers": [{"type": "space", "advances": spaces}] + g.providers}
    (pack / "assets" / NS / "font" / f"{FONT_ID}.json").write_text(
        json.dumps(font, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    text = text_fonts(pack)
    data = {"font": f"{NS}:{FONT_ID}", "space_neg": SPACE_NEG, "space_pos": SPACE_POS,
            "menus": menus, "overlays": overlays, "text": text}
    PLUGIN_JSON.parent.mkdir(parents=True, exist_ok=True)
    PLUGIN_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if previews is not None:
        write_previews(bgs, ovs, text["advances"], previews)
    return {"menus": list(menus), "overlays": list(overlays)}


# ============================================================================================
#  Aperçus (coffre vanilla, objets vanilla, valeurs d'exemple)
# ============================================================================================

def _vanilla_jar() -> Path | None:
    import os
    base = Path(os.environ.get("APPDATA", "")) / ".minecraft" / "versions"
    for v in ("26.1.2", "26.2", "26.1"):
        p = base / v / f"{v}.jar"
        if p.exists():
            return p
    return None


_JAR = None


def vanilla(path: str) -> Image.Image | None:
    global _JAR
    jar = _vanilla_jar()
    if jar is None:
        return None
    if _JAR is None:
        _JAR = zipfile.ZipFile(jar)
    try:
        with _JAR.open(f"assets/minecraft/textures/{path}.png") as f:
            return Image.open(f).convert("RGBA")
    except KeyError:
        return None


def chest_base() -> Image.Image:
    """Coffre de 6 rangées tel que le dessine le jeu (generic_54 : haut + inventaire), K×."""
    tex = vanilla("gui/container/generic_54")
    img = Image.new("RGBA", (176, 222))
    if tex is not None:
        img.alpha_composite(tex.crop((0, 0, 176, 125)), (0, 0))
        img.alpha_composite(tex.crop((0, 126, 176, 222)), (0, 125))
    else:
        ImageDraw.Draw(img).rectangle([0, 0, 175, 221], fill=(198, 198, 198, 255))
    return img.resize((176 * K, 222 * K), Image.NEAREST)


def write_text(sheet_img: Image.Image, origin, adv, s, cx, row, color):
    """Écrit `s` centré sur cx (écran) dans le rang `row`, comme le fera le plugin."""
    w = sum(adv.get(ch, 6) for ch in s) - 1
    b = Board(origin[0], origin[1], sheet_img.width // K, sheet_img.height // K)
    b.img = sheet_img
    b.d = ImageDraw.Draw(sheet_img)
    x = round(cx - w / 2)
    y = TEXT_TOPS[row]
    col = rgba(color)
    for ch in s:
        if ch != " ":
            for (px, py) in hud.text_pixels(ch.upper(), 0, 0):
                b.fine(x + px, y + py, x + px + 1, y + py + 1, col)
        x += adv.get(ch, 6)


def compose(bg, overlays, items, texts, adv, title_extra=None) -> Image.Image:
    """Image d'écran K× d'un coffre (avec débordement éventuel du fond), puis zoom 2."""
    pad_l, pad_t, pad_r, pad_b = 60, 44, 60, 22
    W, H = 176 + pad_l + pad_r, 222 + pad_t + pad_b
    can = Image.new("RGBA", (W * K, H * K), (24, 24, 30, 255))
    can.alpha_composite(chest_base(), (pad_l * K, pad_t * K))
    for img, x, y in [bg] + overlays:
        can.alpha_composite(img, ((pad_l + x) * K, (pad_t + y) * K))
    # « Inventaire » (libellé vanilla, approximatif)
    for slot, tex in items.items():
        if tex is None:
            continue
        if slot >= 100:                    # hotbar du joueur : 100 + colonne
            x, y = 7 + 18 * (slot - 100), 197
        else:
            x, y = slot_xy(slot % 9, slot // 9)
        can.alpha_composite(tex.resize((16 * K, 16 * K), Image.NEAREST), ((pad_l + x + 1) * K, (pad_t + y + 1) * K))
    for s, cx, row, color in texts:
        write_text(can, (-pad_l, -pad_t), adv, s, cx, row, color)
    return can.resize((W * K * 2, H * K * 2), Image.NEAREST)


PREVIEW_TEX = {"clock": "clock_00", "shield": "iron_chestplate", "chest": "chest_minecart", "anvil": "iron_ingot"}


def item(name):
    name = PREVIEW_TEX.get(name, name)
    return vanilla(f"item/{name}") or vanilla(f"block/{name}")


def write_previews(bgs, ovs, adv, out: Path):
    out.mkdir(parents=True, exist_ok=True)
    pack_items = {}
    try:
        flag = render_icon("lobby/team_flag", 64)
        gear = render_icon("lobby/settings", 64)
        pack_items = {"flag": flag, "gear": gear}
    except Exception:
        pass
    hot = {100: pack_items.get("flag"), 108: pack_items.get("gear")}
    RED, BLUE, GREY, WHITE, GOLD = "#ff6b5a", "#7fb8ff", "#c3c5c8", "#f4f8ff", "#fff0a0"

    # Équipes : le joueur est défenseur
    img = compose(bgs["teams"], [ovs["chosen_def"]], hot,
                  [("3", 52, 0, RED), ("2/4", 124, 0, BLUE), ("1", 88, 6, GREY)], adv)
    img.save(out / "menu_equipes.png")

    # Panneau principal
    texts = [("4 DÉF.", 34, 2, WHITE), ("150 → 50", 88, 2, WHITE), ("BONUS ×2", 142, 2, WHITE),
             ("ATT. 3 · DÉF. 2/4 · SPEC. 1", STATUS_CX, 3, GOLD)]
    main_items = {**hot, LOBBY_EDIT_SLOT: item("brush")}
    img = compose(bgs["settings_main"], [ovs["launch"]], main_items, texts, adv)
    img.save(out / "parametres.png")
    img = compose(bgs["settings_main"], [ovs["cancel"]], main_items, texts, adv)
    img.save(out / "parametres_lancement.png")

    centers = [(c0 * 18 + 7 + 18 + 18, r0 + 1) for (c0, r0) in CARD_ORIGINS]
    samples = {
        "teams": (["shield", "iron_sword", "totem_of_undying", "golden_apple", "clock", "shield"],
                  ["4", "NON", "3", "30 PV", "15 S", "3 S"], [WHITE, "#ff7a6a", WHITE, WHITE, WHITE, WHITE]),
        "rules": (["diamond_sword", "clock", "chest", None, "wither_skeleton_skull", "nether_star"],
                  ["20 MIN", "5 MIN", None, None, None, None], [WHITE, WHITE, None, None, None, None]),
        "border": (["barrier", "clock", "map", "filled_map", "feather", "redstone"],
                   ["OUI", "10 MIN", "150", "50", "2,00", "0,20"], ["#7cf58a", WHITE, WHITE, WHITE, WHITE, WHITE]),
        "harvest": (["iron_axe", "furnace", "diamond_ore", "apple", "golden_pickaxe", "anvil"],
                    ["OUI", "OUI", None, "5 %", "III", "III"], ["#7cf58a", "#7cf58a", WHITE, WHITE, WHITE, WHITE]),
        "ores": (["quartz", "experience_bottle", "diamond", "ghast_tear", "clock", "compass"],
                 [None, "×2", "×2", "4", "30 S", None], [None, WHITE, WHITE, WHITE, WHITE, None]),
    }
    page_overlays = {"ores": [ovs["ores_amount_6"]]}
    for page, (its, vals, cols) in samples.items():
        items = dict(hot)
        for (c0, r0), it in zip(CARD_ORIGINS, its):
            if it:
                items[c0 + 9 * r0] = item(it)
        texts = [(v, cx, row, col) for (cx, row), v, col in zip(centers, vals, cols) if v]
        img = compose(bgs[f"settings_{page}"], page_overlays.get(page, []), items, texts, adv)
        img.save(out / f"parametres_{page}.png")

    # Page d'un sort (réglage propre : libellé au rang 3, centré sur PARAM_LABEL_CX)
    texts = [("BOMBARDA", 96, 0, GOLD), ("20 S", 43, 2, WHITE), ("7 NIV.", 133, 2, WHITE), ("OUI", 43, 4, "#7cf58a"),
             ("RAYON", PARAM_LABEL_CX, 3, GOLD), ("2,5 BL.", 133, 4, WHITE)]
    img = compose(bgs["spell"], [], {**hot, 32: item("tnt"), 9: item("clock"), 14: item("experience_bottle"),
                                     27: item("lime_dye")}, texts, adv)
    img.save(out / "parametres_sort.png")
    img = compose(bgs["spells"], [], dict(hot), [], adv)
    img.save(out / "parametres_sorts.png")

    # Menus du joueur : panneau, liste des crafts, une recette
    def small(bg, items, texts):
        """Coffre de 3 rangs : la partie haute du grand, coupée sous le 3e rang."""
        full = compose(bg, [], items, texts, adv)
        z = K * 2
        cut = (44 + 17 + 18 * 3) * z
        top = full.crop((0, 0, full.width, cut))
        rest = full.crop((0, (44 + 125) * z, full.width, full.height))
        out_img = Image.new("RGBA", (full.width, top.height + rest.height), (24, 24, 30, 255))
        out_img.alpha_composite(top, (0, 0))
        out_img.alpha_composite(rest, (0, top.height))
        return out_img

    info_items = {100 + 8: pack_items.get("gear")}
    for (col, _), it in zip(INFO_COLS, ["crafting_table_front", "filled_map", "oak_sign", "armor_stand", "writable_book"]):
        info_items[col + 9 * INFO_ROW] = item(it)
    texts = [("×1,25", 2 * 18 + 16, 2, WHITE), ("OUI", 4 * 18 + 16, 2, "#7cf58a"), ("RÉDUIT", 6 * 18 + 16, 2, WHITE)]
    small(bgs["info"], info_items, texts).save(out / "joueur_panneau.png")
    craft_items = {**hot, 2: item("paper"), 3: item("glowstone_dust"), 4: item("ghast_tear"), 5: item("redstone")}
    compose(bgs["crafts"], [], craft_items, [], adv).save(out / "joueur_crafts.png")
    gc, gr = RECIPE_GRID
    rec_items = {**hot, (gc + 2) + 9 * gr: item("diamond"), (gc + 1) + 9 * (gr + 1): item("stick"),
                 gc + 9 * (gr + 2): item("stick"), RECIPE_RESULT[0] + 9 * RECIPE_RESULT[1]: item("paper")}
    compose(bgs["recipe"], [], rec_items, [("BAGUETTE MAGIQUE", 88, 0, GOLD)], adv).save(out / "joueur_recette.png")


if __name__ == "__main__":
    pack = ROOT / "resourcepack"
    res = build(pack, pack / "apercus" / "lobby")
    print("menus :", ", ".join(res["menus"]), "| calques :", ", ".join(res["overlays"]))
