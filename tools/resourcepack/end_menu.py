#!/usr/bin/env python3
"""
Écran de fin de partie SkyDefender : tableau des scores dessiné dans le titre d'un coffre de 6 rangées
(même technique que lobby_menu.py et les menus de PartyGames).

Disposition (coordonnées d'écran du coffre, 176 × 222) :
  - bandeau en haut (titre + rang 0) : nom du camp de la page, VICTOIRE ou DÉFAITE ;
  - ligne d'en-tête : JOUEUR, puis icônes des colonnes au-dessus des cases 5, 6, 7, 8
    (éliminations, morts, dégâts en cœurs, sort favori) ;
  - 8 lignes de joueurs : rangs 1-5 du coffre puis les 3 rangées de l'inventaire du joueur.
    Case 0 = tête du joueur (objet), cases 5-7 = valeurs écrites par le plugin,
    case 8 = icône du sort favori (objet, quantité = nombre de lancers) ;
  - barre d'action (hotbar du joueur) : 0 = page précédente, 1, 2, 3, 6, 7 = médailles des titres
    honorifiques, 4 = horloge de la fin du tableau (quantité = secondes restantes), 8 = page suivante.

Une page = un camp (8 joueurs max, page suivante au-delà). Fond = camp affiché × résultat.

Utilisation seule : python end_menu.py   (aperçus dans resourcepack/apercus/fin/)
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from PIL import Image, ImageDraw

import hud
import icons as I
import lobby_menu as LM
from lobby_menu import Board, K, gradient, stud, starfield, castle, rgba

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"
FONT_ID = "end"
PLUGIN_JSON = ROOT / "src" / "main" / "resources" / "end_gui.json"
PREVIEWS = ROOT / "resourcepack" / "apercus" / "fin"

W, H = 176, 222
# haut du cadre 18×18 de chaque ligne de joueur : rangs 1-5 du coffre, puis inventaire du joueur
LINE_Y = [17 + 18 * r for r in range(1, 6)] + [139 + 18 * i for i in range(3)]
HOTBAR_Y = 197
COL_X = [7 + 18 * c for c in range(9)]
NAME_X = 28                          # début du nom (après la tête)
STAT_COLS = (5, 6, 7)                # éliminations, morts, dégâts
SPELL_COL = 8

TEAMS = {   # nom affiché, (haut du dégradé, bas), liseré, clair, foncé
    "att": ("ATTAQUANTS", ("#5a1a1e", "#1c0a12"), I.FIRE1, I.FIRE2, I.FIRE0),
    "def": ("DÉFENSEURS", ("#1d3f7a", "#0b1430"), I.NIGHT3, I.NIGHT4, I.NIGHT1),
}
RESULTS = {"win": ("VICTOIRE", I.GOLD2, I.GOLD3, I.GOLD1), "lose": ("DÉFAITE", I.STONE2, I.STONE3, I.STONE1)}

hud.FONT.setdefault("_", ["00000", "00000", "00000", "00000", "00000", "00000", "11111"])
hud.FONT.setdefault("♥", ["00000", "01010", "11111", "11111", "01110", "00100", "00000"])
hud.FONT.setdefault("×", ["000", "000", "101", "010", "101", "000", "000"])

HONORS = {   # id : (titre, description)
    "mvp": ("MVP", "meilleur score de la partie"),
    "duelist": ("MEILLEUR DUELLISTE", "le plus d'éliminations"),
    "guardian": ("GARDIEN DU DRAPEAU", "le plus de temps près du drapeau"),
    "wizard": ("SORCIER LE PLUS ACTIF", "le plus de sorts lancés"),
    "traitor": ("TRAÎTRE", "le plus d'attaquants éliminés par un attaquant"),
}
HONOR_SLOTS = {"mvp": 1, "duelist": 2, "guardian": 6, "wizard": 7, "traitor": 3}


# ============================================================================================
#  Icônes (16 px de texture)
# ============================================================================================

def ico_swords(c):
    for flip in (False, True):
        a, b = ((3, 13), (13, 3)) if not flip else ((13, 13), (3, 3))
        c.line([a, b], 2.0, I.STONE3)
        c.line([(a[0] + (1 if not flip else -1), a[1] - 1), b], 0.8, I.WHITE)
        g = ((2.5, 10), (6, 13.5)) if not flip else ((13.5, 10), (10, 13.5))
        c.line(list(g), 1.6, I.GOLD2)


def ico_flag(c):
    c.line([(4, 15), (4, 1.5)], 1.4, I.WOOD3)
    c.circle(4, 1.8, 1.3, I.GOLD3)
    c.poly([(4.6, 2.5), (14, 3.5), (11.5, 6.5), (14, 9.5), (4.6, 9.5)], I.NIGHT3)
    c.poly([(4.6, 2.5), (14, 3.5), (12.5, 5), (4.6, 5)], I.NIGHT4)
    c.star(8.5, 6, 2.0, 0.8, I.GOLD3)


def ico_wand(c):
    c.line([(2.5, 14), (10, 6.5)], 1.6, I.WOOD2)
    c.line([(2.5, 14), (4.5, 12)], 1.8, I.WOOD1)
    c.star(11.5, 5, 4.2, 1.3, I.GOLD3)
    c.circle(11.5, 5, 1.0, I.WHITE)
    c.circle(14.5, 10, 0.7, I.ICE2)
    c.circle(6.5, 3, 0.7, I.ICE2)


def ico_dagger(c):
    """Dague pointée vers le bas, une goutte de sang au bout."""
    c.circle(8, 1.6, 1.4, I.GOLD3)
    c.line([(8, 2), (8, 5)], 1.8, I.WOOD2)
    c.line([(4.5, 5.6), (11.5, 5.6)], 1.6, I.GOLD2)
    c.poly([(6.2, 6.4), (9.8, 6.4), (9.4, 10.5), (8, 13), (6.6, 10.5)], I.STONE3)
    c.poly([(6.2, 6.4), (8, 6.4), (8, 13), (6.6, 10.5)], I.WHITE)
    c.circle(8, 14, 1.7, I.FIRE1)


def ico_clock(c):
    c.circle(8, 8, 7, I.GOLD1)
    c.circle(8, 8, 5.8, I.PARCH)
    c.line([(8, 8), (8, 3.8)], 1.0, I.NIGHT0)
    c.line([(8, 8), (11, 9.5)], 1.0, I.NIGHT0)
    c.circle(8, 8, 0.9, I.FIRE1)


def ico_arrow(left):
    def f(c):
        pts = [(3, 8), (9, 2.5), (9, 5.5), (13.5, 5.5), (13.5, 10.5), (9, 10.5), (9, 13.5)]
        if not left:
            pts = [(16 - x, y) for x, y in pts]
        c.poly(pts, I.GOLD2)
        c.poly([(p[0], min(p[1], 8)) for p in pts], I.GOLD3)
    return f


HONOR_ICONS = {"mvp": hud.ico_crown, "duelist": ico_swords, "guardian": ico_flag, "wizard": ico_wand, "traitor": ico_dagger}
COLUMN_ICONS = [hud.ico_sword, hud.ico_skull, hud.ico_heart, ico_wand]


def icon(fn, size=16) -> Image.Image:
    return hud.small_icon(fn, size)


def medal(kind: str) -> Image.Image:
    """Médaille 32 px (objet des titres honorifiques) : disque doré, ruban, icône."""
    c = I.Canvas(32)
    c.poly([(9, 1), (15, 1), (19, 12), (13, 12)], I.FIRE1)
    c.poly([(23, 1), (17, 1), (13, 12), (19, 12)], I.NIGHT3)
    c.circle(16, 20, 11, I.GOLD1)
    c.circle(16, 20, 9.4, I.GOLD2)
    c.circle(15.3, 19.3, 7.6, I.GOLD3)
    c.circle(16, 20, 7.4, I.GOLD2)
    img = c.reduce()
    ic = icon(HONOR_ICONS[kind], 16)
    img.alpha_composite(ic, (8, 12))
    return img


# ============================================================================================
#  Fond d'une page
# ============================================================================================

def row_plate(b: Board, y, team, idx):
    _, (top, bottom), rim, light, dark = TEAMS[team]
    x0, x1 = 6, 169
    b.rect(x0, y, x1, y + 17, I.NIGHT0, 200)
    gradient(b, x0 + 1, y + 1, x1 - 1, y + 16, top, bottom, 200 if idx % 2 == 0 else 150)
    b.fine(x0 + 1, y + 1, x1, y + 1.5, light, 70)
    # tête : alvéole carrée
    hx = COL_X[0]
    b.rect(hx, y, hx + 17, y + 17, I.GOLD1)
    b.rect(hx + 1, y + 1, hx + 16, y + 16, I.NIGHT0)
    # valeurs : puits sombres
    for c in STAT_COLS:
        x = COL_X[c]
        b.rect(x + 1, y + 2, x + 16, y + 15, "#07081a", 220)
        b.fine(x + 1, y + 15, x + 17, y + 15.5, rim, 160)
    # sort favori : alvéole ronde
    x = COL_X[SPELL_COL]
    b.ellipse(x - 0.5, y - 0.5, x + 18.5, y + 18.5, I.NIGHT0)
    b.ellipse(x + 0.5, y + 0.5, x + 17.5, y + 17.5, I.GOLD1)
    b.ellipse(x + 1.5, y + 1.5, x + 16.5, y + 16.5, bottom)
    b.ellipse(x + 2.5, y + 3.0, x + 15.5, y + 16.5, top)


def banner(b: Board, team, result):
    name, (top, bottom), rim, light, dark = TEAMS[team]
    word, wc, wl, wd = RESULTS[result]
    bx0, bx1 = 26, W - 27
    # rubans
    rib = I.GOLD1 if result == "win" else I.STONE1
    b.poly([(bx0 - 14, 5), (bx0 + 2, 5), (bx0 + 2, 22), (bx0 - 14, 22), (bx0 - 8, 13.5)], dark)
    b.poly([(bx1 + 14, 5), (bx1 - 2, 5), (bx1 - 2, 22), (bx1 + 14, 22), (bx1 + 8, 13.5)], dark)
    b.poly([(bx0 - 12, 6), (bx0 + 1, 6), (bx0 + 1, 21), (bx0 - 12, 21), (bx0 - 7, 13.5)], rim)
    b.poly([(bx1 + 12, 6), (bx1 - 1, 6), (bx1 - 1, 21), (bx1 + 12, 21), (bx1 + 7, 13.5)], rim)
    # plaque
    b.rect(bx0, 1, bx1, 26, I.NIGHT0)
    b.rect(bx0 + 1, 2, bx1 - 1, 25, rib)
    b.rect(bx0 + 1, 2, bx1 - 1, 2, I.GOLD3 if result == "win" else I.STONE3)
    b.rect(bx0 + 2, 3, bx1 - 2, 24, I.NIGHT0)
    gradient(b, bx0 + 3, 4, bx1 - 3, 23, top, bottom)
    stud(b, bx0 + 1, 13.5)
    stud(b, bx1 - 1, 13.5)
    # emblème du camp de part et d'autre
    emb = icon(hud.ico_shield if team == "def" else hud.ico_sword, 16)
    emb2 = emb.resize((16 * K, 16 * K), Image.NEAREST)
    b.paste(emb2, bx0 + 4, 6)
    b.paste(emb2, bx1 - 20, 6)
    b.text(name, W / 2, 4.5, light, edge=I.NIGHT0, scale=1, center=True)
    b.text(word, W / 2, 12.5, wc, edge=I.NIGHT0, light=wl, dark=wd, scale=1.5, center=True, shadow=I.NIGHT0)
    if result == "win":
        for x, y in ((bx0 + 24, 9), (bx1 - 25, 9), (bx0 + 28, 19), (bx1 - 29, 19)):
            b.fine(x - 0.5, y - 2, x + 1, y + 2.5, I.GOLD3, 200)
            b.fine(x - 2, y - 0.5, x + 2.5, y + 1, I.GOLD3, 200)


def header(b: Board, team):
    _, _, rim, light, _ = TEAMS[team]
    y = 27.5
    b.text("JOUEUR", NAME_X, y, I.GOLD3, edge=I.NIGHT0)
    for c, fn in zip(STAT_COLS + (SPELL_COL,), COLUMN_ICONS):
        ic = icon(fn, 16)        # 16 px de texture = 8 px d'écran
        b.paste(ic, COL_X[c] + 5, y - 1)


def page_background(team: str, result: str) -> Image.Image:
    b = Board(0, 0, W, H)
    b.rect(0, 0, W - 1, H - 1, I.NIGHT0)
    gradient(b, 1, 1, W - 2, H - 2, "#2a356f", "#100c26")
    starfield(b, 2, 2, W - 3, H - 3, 120, 11 if team == "def" else 12)
    castle(b, 2, 136, W - 3, 5, col="#141638")
    # cadre doré
    b.rect(1, 1, W - 2, 1, I.GOLD2)
    b.rect(1, 1, 1, H - 2, I.GOLD2)
    b.rect(W - 2, 1, W - 2, H - 2, I.GOLD1)
    b.rect(1, H - 2, W - 2, H - 2, I.GOLD1)
    banner(b, team, result)
    header(b, team)
    lay = Board(0, 0, W, H)          # calque : les transparences se mélangent au fond
    for i, y in enumerate(LINE_Y):
        row_plate(lay, y, team, i)
    b.img.alpha_composite(lay.img)
    # séparation coffre / inventaire (le libellé « Inventaire » du jeu est masqué par le pack)
    y = 127
    b.rect(10, y + 4, W - 11, y + 4, I.GOLD1)
    b.rect(10, y + 5, W - 11, y + 5, I.NIGHT0)
    for x in (10, W / 2, W - 11):
        stud(b, x, y + 4.5)
    # barre d'action
    hy = HOTBAR_Y
    b.rect(6, hy - 2, W - 7, hy + 19, I.NIGHT0)
    gradient(b, 7, hy - 1, W - 8, hy + 18, "#2d3c86", "#141a4a")
    b.rect(7, hy - 1, W - 8, hy - 1, I.GOLD1)
    for c in range(9):
        x = COL_X[c]
        b.ellipse(x - 0.5, hy - 0.5, x + 18.5, hy + 18.5, I.NIGHT0)
        b.ellipse(x + 0.5, hy + 0.5, x + 17.5, hy + 17.5, I.GOLD1 if c in (1, 2, 4, 6, 7) else I.NIGHT3)
        b.ellipse(x + 1.5, hy + 1.5, x + 16.5, hy + 16.5, "#141a4a")
    return b.img


# ============================================================================================
#  Aperçu (valeurs d'exemple)
# ============================================================================================

def fake_head(seed: int) -> Image.Image:
    """Tête de joueur 8×8 (texture façon skin), agrandie à 16."""
    rnd = random.Random(seed)
    skin = rnd.choice(["#f0c8a0", "#d8a878", "#a8784e", "#6e4a32", "#f6d6b8"])
    hair = rnd.choice(["#3a2414", "#1a1410", "#c89a40", "#8a3a1a", "#d0d0d8", "#2a2a5a"])
    eye = rnd.choice(["#3a6ad8", "#2a8a3a", "#5a3a1a", "#1a1a1a"])
    img = Image.new("RGBA", (8, 8), rgba(skin))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 7, 1], fill=rgba(hair))
    d.rectangle([0, 2, 0, 3 + rnd.randint(0, 2)], fill=rgba(hair))
    d.rectangle([7, 2, 7, 3 + rnd.randint(0, 2)], fill=rgba(hair))
    d.point([(1, 4), (6, 4)], fill=rgba("#ffffff"))
    d.point([(2, 4), (5, 4)], fill=rgba(eye))
    d.rectangle([3, 6, 4, 6], fill=rgba("#8a4a3a"))
    if rnd.random() < 0.4:
        d.rectangle([1, 7, 6, 7], fill=rgba(hair))
    return img.resize((16, 16), Image.NEAREST)


def spell_icon(sid: str) -> Image.Image | None:
    """Icône du sort recalculée par icons.py (le pack n'est peut-être pas encore écrit)."""
    try:
        return I.spell_icon(sid).resize((16, 16), Image.LANCZOS)
    except Exception:
        return None


def draw_count(can: Image.Image, n: int, x: int, y: int):
    """Nombre d'objets façon vanilla (blanc, ombré, coin bas-droit de la case), écran K×."""
    s = str(n)
    w = hud.text_width(s, 1)
    tx, ty = x + 17 - w, y + 10
    b = Board(0, 0, can.width // K, can.height // K)
    b.img, b.d = can, ImageDraw.Draw(can)
    for (px, py) in hud.text_pixels(s, 0, 0):
        b.rect(tx + px + 1, ty + py + 1, tx + px + 1, ty + py + 1, "#3e3e3e")
    for (px, py) in hud.text_pixels(s, 0, 0):
        b.rect(tx + px, ty + py, tx + px, ty + py, "#ffffff")


def text_at(can, s, x, y, col, center=False):
    b = Board(0, 0, can.width // K, can.height // K)
    b.img, b.d = can, ImageDraw.Draw(can)
    s = s.upper()
    if center:
        x = round(x - (hud.text_width(s, 1)) / 2)
    for ch in s:
        if ch != " ":
            for (px, py) in hud.text_pixels(ch, 0, 0):
                b.rect(x + px, y + py, x + px, y + py, col)
        x += (hud.text_width(ch, 1) + 1) if ch != " " else 4


SAMPLE = {
    "def": [("_Pqin", 7, 2, 41, "fulgur", 23, ["mvp", "guardian"]),
            ("Kearraa", 4, 3, 28, "protego_maxima", 17, []),
            ("Lunatik_", 3, 1, 22, "episkey", 31, ["wizard"]),
            ("Bulle", 1, 4, 9, "lumos", 8, []),
            ("Mxrtin", 0, 2, 6, "imobulus", 12, [])],
    "att": [("DravenLeRoi", 9, 3, 47, "boule_du_phenix", 19, ["duelist", "traitor"]),
            ("Sky_vence", 5, 4, 30, "avada_kedavra", 11, []),
            ("Tomtom", 2, 5, 18, "accio", 14, []),
            ("Pixelle", 2, 3, 15, "umbra_porta", 9, []),
            ("Nono77", 1, 5, 11, "celeritas", 6, []),
            ("Zephyr", 0, 4, 4, "ventus", 5, [])],
}
HONOR_HOLDERS = {"mvp": "_Pqin", "duelist": "DravenLeRoi", "guardian": "_Pqin", "wizard": "Lunatik_", "traitor": "DravenLeRoi"}


def compose_page(team: str, result: str, seconds_left: int = 23) -> Image.Image:
    pad = 16
    can = Image.new("RGBA", ((W + 2 * pad) * K, (H + 2 * pad) * K), (24, 24, 30, 255))
    can.alpha_composite(LM.chest_base(), (pad * K, pad * K))
    can.alpha_composite(page_background(team, result), (pad * K, pad * K))
    sub = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
    medal_small = {k: icon(fn, 16) for k, fn in HONOR_ICONS.items()}
    for i, (name, k, d, dmg, spell, casts, hon) in enumerate(SAMPLE[team]):
        y = LINE_Y[i]
        sub.alpha_composite(fake_head(hash(name) & 0xFFFF).resize((16 * K, 16 * K), Image.NEAREST),
                            ((COL_X[0] + 1) * K, (y + 1) * K))
        text_at(sub, name, NAME_X, y + 6, I.WHITE)
        x = NAME_X + hud.text_width(name.upper(), 1) + 3
        for h in hon:
            sub.alpha_composite(medal_small[h], (x * K, (y + 5) * K))
            x += 9
        for c, v in zip(STAT_COLS, (k, d, dmg)):
            text_at(sub, str(v), COL_X[c] + 9, y + 6, I.GOLD3 if c == 5 else I.WHITE, center=True)
        ic = spell_icon(spell)
        if ic is not None:
            sub.alpha_composite(ic.resize((16 * K, 16 * K), Image.NEAREST), ((COL_X[SPELL_COL] + 1) * K, (y + 1) * K))
        draw_count(sub, casts, COL_X[SPELL_COL], y)
    # barre d'action
    hy = HOTBAR_Y
    for kind, slot in HONOR_SLOTS.items():
        sub.alpha_composite(medal(kind), ((COL_X[slot] + 1) * K, (hy + 1) * K))
    sub.alpha_composite(icon(ico_clock, 16).resize((16 * K, 16 * K), Image.NEAREST), ((COL_X[4] + 1) * K, (hy + 1) * K))
    draw_count(sub, seconds_left, COL_X[4], hy)
    for slot, left in ((0, True), (8, False)):
        sub.alpha_composite(icon(ico_arrow(left), 16).resize((16 * K, 16 * K), Image.NEAREST),
                            ((COL_X[slot] + 1) * K, (hy + 1) * K))
    can.alpha_composite(sub, (pad * K, pad * K))
    return can.resize((can.width * 2, can.height * 2), Image.NEAREST)


def tooltip(lines: list[tuple[str, str]]) -> Image.Image:
    """Infobulle vanilla approximative (fond violet sombre), lignes (texte, couleur)."""
    w = max(hud.text_width(s.upper(), 1) for s, _ in lines) + 8
    h = 10 * len(lines) + 4
    img = Image.new("RGBA", (w * K, h * K), (0, 0, 0, 0))
    b = Board(0, 0, w, h)
    b.img, b.d = img, ImageDraw.Draw(img)
    b.rect(1, 0, w - 2, h - 1, "#100010", 240)
    b.rect(0, 1, w - 1, h - 2, "#100010", 240)
    b.rect(1, 1, w - 2, h - 2, "#5000ff", 90)
    b.rect(2, 2, w - 3, h - 3, "#100010", 245)
    for i, (s, col) in enumerate(lines):
        text_at(img, s, 4, 4 + 10 * i, col)
    return img


def write_previews():
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    page = compose_page("def", "win")
    # infobulle d'exemple sur la tête de _Pqin
    tip = tooltip([("_Pqin", I.NIGHT4), ("MVP · GARDIEN DU DRAPEAU", I.GOLD3), ("", I.WHITE),
                   ("ÉLIMINATIONS  7", I.WHITE), ("MORTS  2", I.WHITE), ("DÉGÂTS  41 ♥ (REÇUS 26)", I.WHITE),
                   ("SORTS LANCÉS  64", I.WHITE), ("FAVORI  FULGUR ×23", I.WHITE),
                   ("PRÈS DU DRAPEAU  6:42", I.WHITE), ("COFFRES OUVERTS  5", I.WHITE)])
    tip = tip.resize((tip.width * 2, tip.height * 2), Image.NEAREST)
    canvas = Image.new("RGBA", (page.width + tip.width + 40, max(page.height, tip.height)), (24, 24, 30, 255))
    canvas.alpha_composite(page, (0, 0))
    canvas.alpha_composite(tip, (page.width + 20, 160))
    canvas.save(PREVIEWS / "tableau_defenseurs.png")
    compose_page("att", "lose").save(PREVIEWS / "tableau_attaquants.png")




# ============================================================================================
#  Annonce plein écran (glyphe affiché en titre : le jeu l'agrandit ×4)
# ============================================================================================

ANNOUNCE_W, ANNOUNCE_H = 100, 26


def announce_glyph(team: str, result: str) -> Image.Image:
    """Bandeau « VICTOIRE » / « DÉFAITE » aux couleurs du camp du joueur (80×26 px d'écran)."""
    name, (top, bottom), rim, light, dark = TEAMS[team]
    word, wc, wl, wd = RESULTS[result]
    b = Board(0, 0, ANNOUNCE_W, ANNOUNCE_H)
    cx = ANNOUNCE_W / 2
    # ailes / rubans
    for s in (-1, 1):
        x = cx + s * 40
        b.poly([(x, 9), (x + s * 9, 7), (x + s * 7, 13), (x + s * 9, 19), (x, 18)], dark)
        b.poly([(x, 10), (x + s * 7, 8.5), (x + s * 5.5, 13), (x + s * 7, 17.5), (x, 17)], rim)
    # plaque
    x0, x1 = cx - 41, cx + 41
    b.rect(x0, 5, x1, 22, I.NIGHT0)
    b.rect(x0 + 1, 6, x1 - 1, 21, I.GOLD1 if result == "win" else I.STONE1)
    b.rect(x0 + 1, 6, x1 - 1, 6, I.GOLD3 if result == "win" else I.STONE3)
    b.rect(x0 + 2, 7, x1 - 2, 20, I.NIGHT0)
    gradient(b, x0 + 3, 8, x1 - 3, 19, top, bottom)
    stud(b, x0 + 1, 13.5)
    stud(b, x1 - 1, 13.5)
    b.text(word, cx, 8.5, wc, edge=I.NIGHT0, light=wl, dark=wd, scale=1.5, center=True, shadow=I.NIGHT0)
    # couronne / crâne au-dessus
    ic = icon(hud.ico_crown if result == "win" else hud.ico_skull, 16)
    b.paste(ic, cx - 4, -0.5)
    if result == "win":
        for x, y in ((x0 + 6, 3), (x1 - 6, 3), (x0 + 3, 24), (x1 - 3, 24)):
            b.fine(x - 0.5, y - 2, x + 1, y + 2.5, I.GOLD3, 220)
            b.fine(x - 2, y - 0.5, x + 2.5, y + 1, I.GOLD3, 220)
    return b.img


def compose_announce(team: str, result: str) -> Image.Image:
    """Écran de jeu factice (480×270 GUI, échelle 4 en 1080p) avec le titre et le sous-titre."""
    GW, GH = 480, 270
    b = Board(0, 0, GW, GH)
    gradient(b, 0, 0, GW - 1, GH - 1, "#1a2050", "#d27a5a")
    starfield(b, 0, 0, GW - 1, 120, 160, 4)
    castle(b, 140, 230, 340, 9, col="#151a3a")
    b.rect(100, 230, 380, 236, "#151a3a")
    b.poly([(100, 236), (380, 236), (300, 262), (180, 262)], "#20244a")
    img = b.img
    g = announce_glyph(team, result)
    big = g.resize((ANNOUNCE_W * 4 * K, ANNOUNCE_H * 4 * K), Image.NEAREST)
    img.alpha_composite(big, ((GW // 2 - ANNOUNCE_W * 2) * K, (GH // 2 - 40 - ANNOUNCE_H * 4 + 20) * K))
    # sous-titre (×2) : nom du camp dans sa couleur
    name = TEAMS[team][0]
    sub = "LES " + name + (" ONT DÉFENDU LE DRAPEAU" if team == "def" and result == "win" else
                           " ONT PRIS LE DRAPEAU" if result == "win" else " ONT PERDU")
    lay = Image.new("RGBA", (GW * K, GH * K))
    text_at(lay, sub, GW // 4, 2, TEAMS[team][3], center=True)
    lay = lay.crop((0, 0, GW // 2 * K, 11 * K)).resize((GW * K, 22 * K), Image.NEAREST)
    img.alpha_composite(lay, (0, (GH // 2 + 4) * K))
    return img


def write_announce_previews():
    compose_announce("def", "win").save(PREVIEWS / "annonce_victoire.png")
    compose_announce("att", "lose").save(PREVIEWS / "annonce_defaite.png")


# ============================================================================================
#  Construction : police skydefender:end, polices de texte des lignes, objets, end_gui.json
# ============================================================================================

TITLE_X = 8
SPACE_NEG, SPACE_POS = 0xF100, 0xF120
GLYPH_BASE = 0xE400
TEXT_TOP_OFFSET = 6          # haut du texte (7 px) dans une ligne de 18 px
TAG_TOP_OFFSET = 5           # haut d'un badge de titre (8 px)
TEXT_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_!+-·.,:'?/()%×…ÉÈÀÊËÔÎÙÛÇÂÏ"
CELL_W, CELL_H, CELL_TOP = 6, 11, 2
NUL = chr(0)
hud.FONT.setdefault("…", ["000", "000", "000", "000", "000", "000", "101"])


def space_seq(n: int) -> str:
    out, base, n, k = "", (SPACE_NEG if n < 0 else SPACE_POS), abs(n), 0
    while n:
        if n & 1:
            out += chr(base + k)
        n >>= 1
        k += 1
    return out


class Glyphs:
    """Alloue les caractères de la police skydefender:end (tuiles ≤ 256 px de texture)."""

    def __init__(self, tex_dir: Path):
        self.tex_dir = tex_dir
        self.next = GLYPH_BASE
        self.providers = []

    def single(self, name: str, img: Image.Image, height: int, ascent: int) -> str:
        ch = chr(self.next)
        self.next += 1
        img = img.copy()
        if img.getpixel((img.width - 1, img.height - 1))[3] == 0:     # chasse = largeur pleine
            img.putpixel((img.width - 1, img.height - 1), (0, 0, 0, 1))
        img.save(self.tex_dir / f"{name}.png")
        self.providers.append({"type": "bitmap", "file": f"{NS}:font/end/{name}.png", "height": height,
                               "ascent": ascent, "chars": [ch]})
        return ch

    def place(self, name: str, img: Image.Image, sx: int, sy: int) -> str:
        """Image K× posée au point d'écran (sx, sy) : chaîne qui l'affiche et revient au début du titre."""
        bbox = img.getbbox()
        if bbox is None:
            return ""
        bx0, by0 = (bbox[0] // K) * K, (bbox[1] // K) * K
        bx1, by1 = -(-bbox[2] // K) * K, -(-bbox[3] // K) * K
        img = img.crop((bx0, by0, bx1, by1))
        sx, sy = sx + bx0 // K, sy + by0 // K
        Wd, Hd = img.size
        ncol, nrow = -(-Wd // 256), -(-Hd // 256)
        tw = -(-(Wd // K) // ncol) * K
        th = -(-(Hd // K) // nrow) * K
        seq = space_seq(sx - TITLE_X)
        for r in range(nrow):
            row_w = 0
            for c in range(ncol):
                t = img.crop((c * tw, r * th, min(Wd, (c + 1) * tw), min(Hd, (r + 1) * th)))
                # coin bas-droit non vide : le jeu calcule la chasse sur la largeur réelle
                if t.getpixel((t.width - 1, t.height - 1))[3] == 0:
                    t.putpixel((t.width - 1, t.height - 1), (0, 0, 0, 1))
                ch = chr(self.next)
                self.next += 1
                fname = f"{name}_{r}_{c}.png"
                t.save(self.tex_dir / fname)
                self.providers.append({"type": "bitmap", "file": f"{NS}:font/end/{fname}", "height": t.height // K,
                                       "ascent": 13 - (sy + r * th // K), "chars": [ch]})
                seq += ch + space_seq(-1)
                row_w += t.width // K
            seq += space_seq(-row_w)
        seq += space_seq(TITLE_X - sx)
        return seq


def text_sheet():
    chars = "".join(dict.fromkeys(TEXT_CHARS + TEXT_CHARS.lower().replace("×", "").replace("…", "")))
    per_row = 32
    rows = [chars[i:i + per_row] for i in range(0, len(chars), per_row)]
    rows[-1] += NUL * (per_row - len(rows[-1]))
    sheet = Image.new("RGBA", (per_row * CELL_W, len(rows) * CELL_H))
    adv = {}
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == NUL:
                continue
            up = ch.upper() if (ch.upper() in hud.FONT or ch.upper() in hud.ACCENTS) else ch
            cell = Image.new("RGBA", (CELL_W, CELL_H))
            px = cell.load()
            for (x, y) in hud.text_pixels(up, 0, CELL_TOP):
                if 0 <= x < CELL_W and 0 <= y < CELL_H:
                    px[x, y] = (255, 255, 255, 255)
            sheet.alpha_composite(cell, (c * CELL_W, r * CELL_H))
            bb = cell.getbbox()
            adv[ch] = (bb[2] if bb else 0) + 1
    adv[" "] = 4
    return sheet, rows, adv


def board_item() -> Image.Image:
    """Objet « Tableau des scores » : parchemin et coupe dorée (32 px)."""
    c = I.Canvas(32)
    c.rect(5, 5, 27, 27, I.PARCH)
    c.rect(5, 5, 27, 8, I.WOOD4)
    c.rect(5, 24, 27, 27, I.WOOD4)
    c.circle(5, 6.5, 2.5, I.WOOD3)
    c.circle(27, 25.5, 2.5, I.WOOD3)
    for y in (12, 16, 20):
        c.rect(15, y, 24, y + 1, I.WOOD2)
    c.poly([(7, 11), (14, 11), (13, 16), (8, 16)], I.GOLD2)
    c.rect(10, 16, 11, 19, I.GOLD1)
    c.rect(8, 19, 13, 21, I.GOLD1)
    return c.reduce()


def flat_item(pack: Path, rel: str, img: Image.Image) -> str:
    tex = pack / "assets" / NS / "textures" / "item" / f"{rel}.png"
    tex.parent.mkdir(parents=True, exist_ok=True)
    img.save(tex)
    for path, data in (
            (pack / "assets" / NS / "models" / "item" / f"{rel}.json",
             {"parent": "minecraft:item/generated", "textures": {"layer0": f"{NS}:item/{rel}"}}),
            (pack / "assets" / NS / "items" / f"{rel}.json",
             {"model": {"type": "minecraft:model", "model": f"{NS}:item/{rel}"}})):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    return f"{NS}:{rel}"


def hide_inventory_label(pack: Path):
    """Vide le libellé « Inventaire » des coffres : il tombe au milieu des fonds dessinés."""
    for lang in ("fr_fr", "en_us"):
        p = pack / "assets" / "minecraft" / "lang" / f"{lang}.json"
        data = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        data["container.inventory"] = ""
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build(pack: Path, previews: Path | None = None) -> list[str]:
    tex_dir = pack / "assets" / NS / "textures" / "font" / "end"
    tex_dir.mkdir(parents=True, exist_ok=True)
    for f in tex_dir.glob("*.png"):
        f.unlink()
    font_dir = pack / "assets" / NS / "font"
    font_dir.mkdir(parents=True, exist_ok=True)
    g = Glyphs(tex_dir)
    spaces = {}
    for k in range(10):
        spaces[chr(SPACE_NEG + k)] = -(1 << k)
        spaces[chr(SPACE_POS + k)] = 1 << k

    backgrounds, announce = {}, {}
    for team in TEAMS:
        for result in RESULTS:
            key = f"{team}_{result}"
            backgrounds[key] = g.place("bg_" + key, page_background(team, result), 0, 0)
            announce[key] = g.single("announce_" + key, announce_glyph(team, result), ANNOUNCE_H, ANNOUNCE_H // 2 + 4)
    tags = {}
    for kind in HONORS:
        img = icon(HONOR_ICONS[kind], 16)            # 16 px de texture = 8 px d'écran
        tags[kind] = [g.single(f"tag_{kind}_{i}", img, 8, 13 - (y + TAG_TOP_OFFSET)) for i, y in enumerate(LINE_Y)]

    font = {"providers": [{"type": "space", "advances": spaces}] + g.providers}
    (font_dir / f"{FONT_ID}.json").write_text(json.dumps(font, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    sheet, rows, adv = text_sheet()
    sheet.save(tex_dir / "text.png")
    line_fonts = []
    for i, y in enumerate(LINE_Y):
        fid = f"{FONT_ID}_line{i}"
        top = y + TEXT_TOP_OFFSET
        data = {"providers": [{"type": "space", "advances": {" ": 4}},
                              {"type": "bitmap", "file": f"{NS}:font/end/text.png", "height": CELL_H,
                               "ascent": 13 - (top - CELL_TOP), "chars": rows}]}
        (font_dir / f"{fid}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        line_fonts.append(f"{NS}:{fid}")

    items = [flat_item(pack, f"end/medal_{k}", medal(k)) for k in HONORS]
    items.append(flat_item(pack, "end/clock", icon(ico_clock, 16)))
    items.append(flat_item(pack, "end/arrow_left", icon(ico_arrow(True), 16)))
    items.append(flat_item(pack, "end/arrow_right", icon(ico_arrow(False), 16)))
    items.append(flat_item(pack, "end/board", board_item()))
    hide_inventory_label(pack)

    data = {
        "font": f"{NS}:{FONT_ID}", "space_neg": SPACE_NEG, "space_pos": SPACE_POS,
        "backgrounds": backgrounds, "announce": announce, "tags": tags,
        "line_fonts": line_fonts, "advances": adv,
        "name_x": NAME_X, "name_max_x": COL_X[STAT_COLS[0]] - 2,
        "stat_centers": [COL_X[c] + 9 for c in STAT_COLS],
        "tag_advance": 9,
    }
    PLUGIN_JSON.parent.mkdir(parents=True, exist_ok=True)
    PLUGIN_JSON.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if previews is not None:
        write_previews()
        write_announce_previews()
    return items + [f"police {NS}:{FONT_ID}", f"polices {NS}:{FONT_ID}_line0..{len(LINE_Y) - 1}"]


if __name__ == "__main__":
    print(", ".join(build(ROOT / "resourcepack", PREVIEWS)))
