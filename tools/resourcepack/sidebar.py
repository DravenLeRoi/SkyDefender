#!/usr/bin/env python3
"""
Sidebar (scoreboard de droite) et badges d'équipe de SkyDefender : police skydefender:sidebar.
Même technique que la sidebar de PartyGames (gen_sidebar.py, gen_tab.py), habillée Poudlard.

Le client dessine la sidebar ligne par ligne (9 px par ligne, texte sans ombre). Chaque ligne
envoyée par le plugin (Sidebar/SidebarBuilder.java) est une suite de glyphes de cette police,
posés avec des espaces négatives :

  - fond du panneau : une tranche de PANEL_W px par ligne (titre, ligne, dernière ligne), aux
    couleurs du thème (lobby or, attaquants pourpre, défenseurs bleu nuit, spectateurs argent),
    qui recouvre exactement le fond gris vanilla ;
  - logo SKY DEFENDER en lettres d'or (titre de la sidebar, déborde au-dessus du panneau) ;
  - bandeau du thème (2 lignes, nom dessiné dedans), icônes 8×8, traits de titre de section ;
  - badges d'équipe (« badge.att », « badge.def », « badge.spec », « badge.host ») : préfixes
    des pseudos au-dessus des têtes et dans le TAB.

Tout est dessiné à double résolution (2 px de texture par pixel d'interface). La police vanilla
(lettres du logo, largeurs) est lue dans le jar du client installé.

Le plugin lit src/main/resources/sidebar.json (écrit ici). Aperçus : resourcepack/apercus/sidebar/.
"""
from __future__ import annotations

import io
import json
import math
import os
import random
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"
FONT_ID = "sidebar"
PLUGIN_JSON = ROOT / "src" / "main" / "resources" / "sidebar.json"
MC_VERSIONS = ("26.1.2", "26.1.1", "26.1", "26.2")

K = 2
TEXT_W = 136
PANEL_W = TEXT_W + 4
LINE_H = 9
SPACE_NEG, SPACE_POS = 0xF200, 0xF220
FIRST_CODE = 0xE600


# ============================================================================================
#  Police vanilla (lue dans le jar du client)
# ============================================================================================
def client_jar() -> Path | None:
    base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / ".minecraft" / "versions"
    for v in MC_VERSIONS:
        jar = base / v / f"{v}.jar"
        if jar.exists():
            return jar
    return None


class McFont:
    """Glyphes bitmap de la police par défaut : image (largeur réelle), avance, ascent."""

    def __init__(self, jar: Path):
        self.glyphs: dict[str, tuple[Image.Image, int, int]] = {}
        with zipfile.ZipFile(jar) as z:
            prov = json.loads(z.read("assets/minecraft/font/include/default.json"))["providers"]
            for p in reversed(prov):
                if p.get("type") != "bitmap":
                    continue
                path = "assets/minecraft/textures/" + p["file"].split(":")[1]
                img = Image.open(io.BytesIO(z.read(path))).convert("RGBA")
                rows = p["chars"]
                ch_h, ch_w = img.height // len(rows), img.width // len(rows[0])
                scale = p.get("height", 8) / ch_h
                for r, row in enumerate(rows):
                    for c, ch in enumerate(row):
                        if ch in ("\u0000", " "):
                            continue
                        g = img.crop((c * ch_w, r * ch_h, (c + 1) * ch_w, (r + 1) * ch_h))
                        box = g.getbbox()
                        if not box:
                            continue
                        real_w = box[2]
                        adv = int(0.5 + real_w * scale) + 1
                        gs = g.crop((0, 0, real_w, ch_h))
                        if scale != 1:
                            gs = gs.resize((max(1, round(real_w * scale)), round(ch_h * scale)), Image.NEAREST)
                        self.glyphs[ch] = (gs, adv, p["ascent"])

    def adv(self, ch: str, bold=False) -> int:
        a = 4 if ch == " " else (self.glyphs[ch][1] if ch in self.glyphs else 6)
        return a + (1 if bold else 0)

    def width(self, text: str, bold=False) -> int:
        return sum(self.adv(ch, bold) for ch in text)

    def draw(self, canvas: Image.Image, x: float, y: float, text: str, color, shadow=False, bold=False):
        passes = ((1, True), (0, False)) if shadow else ((0, False),)
        for off, is_shadow in passes:
            cx = x + off
            col = tuple(int(v * 0.25) for v in color[:3]) if is_shadow else tuple(color[:3])
            for ch in text:
                if ch == " " or ch not in self.glyphs:
                    cx += self.adv(ch, bold)
                    continue
                g, adv, asc = self.glyphs[ch]
                tint = Image.new("RGBA", g.size, col + (255,))
                tint.putalpha(g.split()[3])
                tint = tint.resize((g.width * K, g.height * K), Image.NEAREST)
                gx, gy = round(cx * K), round((y + off + 7 - asc) * K)
                canvas.alpha_composite(tint, (gx, gy))
                if bold:
                    canvas.alpha_composite(tint, (gx + K, gy))
                cx += adv + (1 if bold else 0)


# ============================================================================================
#  Couleurs et thèmes
# ============================================================================================
def hx(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    return tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def shade(c, d):
    return tuple(max(0, min(255, int(v + d))) for v in c[:3])


OUTLINE = (11, 13, 36)
GOLD, GOLD_LIGHT, GOLD_DARK = hx("#e0b040"), hx("#fff0a0"), hx("#a8741c")

PAL = {
    "w": (255, 255, 255), "W": (220, 214, 232), "g": (150, 144, 166),
    "r": (232, 52, 64), "R": (168, 26, 40), "p": (255, 150, 160),
    "y": (255, 214, 72), "Y": (214, 150, 30), "o": (255, 156, 44),
    "b": (80, 170, 255), "B": (40, 96, 200), "c": (140, 236, 255),
    "l": (120, 220, 90), "L": (60, 150, 50), "m": (190, 110, 255),
    "n": (160, 110, 60), "N": (110, 70, 36),
}


# ============================================================================================
#  Icônes (16×16 = 8×8 px d'interface)
# ============================================================================================
def make_icon(name) -> Image.Image:
    img = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(img)
    O = OUTLINE
    if name == "joueurs":
        d.ellipse([1, 1, 8, 8], fill=O); d.ellipse([2, 2, 7, 7], fill=PAL["W"])
        d.rounded_rectangle([0, 8, 9, 15], 3, fill=O); d.rounded_rectangle([1, 9, 8, 15], 2, fill=PAL["g"])
        d.ellipse([7, 0, 15, 8], fill=O); d.ellipse([8, 1, 14, 7], fill=PAL["w"])
        d.rounded_rectangle([6, 8, 15, 15], 3, fill=O); d.rounded_rectangle([7, 9, 14, 15], 2, fill=PAL["W"])
    elif name == "horloge":
        d.ellipse([0, 0, 15, 15], fill=O); d.ellipse([1, 1, 14, 14], fill=PAL["y"])
        d.ellipse([3, 3, 12, 12], fill=PAL["w"])
        d.line([7, 4, 7, 8], fill=O, width=2); d.line([7, 8, 10, 8], fill=PAL["r"], width=2)
    elif name in ("coeur", "coeur_vide"):
        body = PAL["r"] if name == "coeur" else (70, 62, 82)
        d.ellipse([0, 1, 8, 9], fill=O); d.ellipse([7, 1, 15, 9], fill=O)
        d.polygon([(0, 6), (15, 6), (7, 15)], fill=O)
        d.ellipse([1, 2, 7, 8], fill=body); d.ellipse([8, 2, 14, 8], fill=body)
        d.polygon([(1, 6), (14, 6), (7, 13)], fill=body)
        if name == "coeur":
            d.polygon([(4, 11), (11, 11), (7, 13)], fill=PAL["R"])
            d.rectangle([3, 3, 4, 5], fill=PAL["p"])
    elif name == "drapeau":
        d.rectangle([1, 0, 3, 15], fill=O); d.rectangle([2, 1, 2, 15], fill=PAL["W"])
        d.polygon([(3, 1), (15, 1), (12, 5), (15, 9), (3, 9)], fill=O)
        d.polygon([(4, 2), (9, 2), (9, 8), (4, 8)], fill=PAL["r"])
        d.polygon([(9, 2), (13, 2), (10, 5), (13, 8), (9, 8)], fill=PAL["b"])
    elif name == "couronne":
        d.polygon([(0, 3), (4, 7), (7, 1), (10, 7), (15, 3), (14, 13), (1, 13)], fill=O)
        d.polygon([(2, 6), (4, 9), (7, 4), (10, 9), (13, 6), (12, 12), (3, 12)], fill=PAL["y"])
        d.rectangle([3, 11, 12, 12], fill=PAL["Y"]); d.rectangle([7, 8, 8, 9], fill=PAL["r"])
    elif name == "sablier":
        d.polygon([(2, 0), (13, 0), (13, 2), (9, 7), (13, 12), (13, 15), (2, 15), (2, 12), (6, 7), (2, 2)], fill=O)
        d.polygon([(4, 2), (11, 2), (8, 6), (7, 6)], fill=PAL["c"])
        d.polygon([(7, 9), (8, 9), (11, 13), (4, 13)], fill=PAL["y"])
        d.rectangle([1, 0, 14, 1], fill=PAL["n"]); d.rectangle([1, 14, 14, 15], fill=PAL["n"])
    elif name == "epee":
        d.line([2, 13, 13, 2], fill=O, width=4); d.line([3, 12, 13, 2], fill=PAL["W"], width=2)
        d.line([2, 9, 6, 13], fill=O, width=3); d.line([2, 9, 6, 13], fill=PAL["y"], width=1)
        d.line([0, 15, 3, 12], fill=PAL["n"], width=2)
    elif name == "bouclier":
        d.polygon([(1, 1), (14, 1), (14, 8), (7, 15), (1, 8)], fill=O)
        d.polygon([(2, 2), (13, 2), (13, 8), (7, 13), (2, 8)], fill=PAL["y"])
        d.polygon([(4, 4), (11, 4), (11, 8), (7, 11), (4, 8)], fill=PAL["B"])
        d.rectangle([7, 4, 8, 10], fill=PAL["w"]); d.rectangle([5, 6, 10, 7], fill=PAL["w"])
    elif name == "oeil":
        d.ellipse([0, 3, 15, 12], fill=O); d.ellipse([1, 4, 14, 11], fill=PAL["w"])
        d.ellipse([4, 4, 11, 11], fill=PAL["b"]); d.ellipse([6, 6, 9, 9], fill=O)
        d.point((5, 5), fill=PAL["w"])
    elif name == "crane":
        d.ellipse([1, 0, 14, 12], fill=O); d.rectangle([4, 10, 11, 15], fill=O)
        d.ellipse([2, 1, 13, 11], fill=PAL["W"]); d.rectangle([5, 10, 10, 14], fill=PAL["W"])
        d.rectangle([4, 5, 6, 7], fill=O); d.rectangle([9, 5, 11, 7], fill=O)
        d.point([(6, 13), (8, 13)], fill=O)
    elif name == "bordure":
        d.ellipse([0, 1, 15, 14], fill=O); d.ellipse([1, 2, 14, 13], fill=PAL["m"])
        d.ellipse([1, 2, 14, 11], fill=(214, 160, 255))
        d.ellipse([3, 4, 12, 11], fill=O); d.ellipse([4, 5, 11, 10], fill=(0, 0, 0, 0))
        for x, y in ((7, 1), (7, 11), (0, 6), (13, 6)):
            d.rectangle([x, y, x + 2, y + 3], fill=O); d.rectangle([x + 1, y + 1, x + 1, y + 2], fill=PAL["y"])
    elif name == "boussole":
        d.ellipse([0, 0, 15, 15], fill=O); d.ellipse([1, 1, 14, 14], fill=PAL["Y"])
        d.ellipse([2, 2, 13, 13], fill=(30, 36, 70))
        d.polygon([(7.5, 3), (9.5, 8), (5.5, 8)], fill=PAL["r"]); d.polygon([(7.5, 13), (9.5, 8), (5.5, 8)], fill=PAL["w"])
    elif name == "eclair":
        d.polygon([(8, 0), (1, 9), (6, 9), (4, 15), (6, 15), (14, 6), (9, 6), (12, 0)], fill=O)
        d.polygon([(9, 1), (3, 8), (8, 8), (6, 13), (12, 7), (7, 7), (10, 1)], fill=PAL["y"])
        d.line([9, 2, 6, 6], fill=PAL["w"], width=1)
    elif name == "chateau":
        d.rectangle([0, 5, 15, 15], fill=O)
        d.rectangle([1, 7, 14, 14], fill=(150, 156, 190))
        for x in (0, 5, 10):
            d.rectangle([x, 2, x + 5, 7], fill=O); d.rectangle([x + 1, 3, x + 4, 7], fill=(180, 186, 214))
            d.rectangle([x + 2, 0, x + 3, 2], fill=O)
        d.rectangle([6, 10, 9, 14], fill=O); d.rectangle([7, 11, 8, 14], fill=PAL["y"])
        d.point([(3, 9), (12, 9)], fill=PAL["y"])
    elif name == "etoile":
        d.polygon([(8, 0), (10, 5), (15, 6), (11, 9), (12, 15), (8, 12), (3, 15), (4, 9), (0, 6), (6, 5)], fill=O)
        d.polygon([(8, 2), (9, 6), (13, 7), (10, 9), (11, 13), (8, 11), (4, 13), (5, 9), (2, 7), (7, 6)], fill=PAL["y"])
    elif name == "check":
        d.rounded_rectangle([0, 0, 15, 15], 4, fill=O); d.rounded_rectangle([1, 1, 14, 14], 3, fill=PAL["L"])
        d.line([3, 8, 6, 11, 12, 4], fill=PAL["w"], width=2)
    elif name == "croix":
        d.rounded_rectangle([0, 0, 15, 15], 4, fill=O); d.rounded_rectangle([1, 1, 14, 14], 3, fill=PAL["R"])
        d.line([4, 4, 11, 11], fill=PAL["w"], width=2); d.line([4, 11, 11, 4], fill=PAL["w"], width=2)
    else:
        raise ValueError(name)
    return img


ICON_NAMES = ["joueurs", "horloge", "coeur", "coeur_vide", "drapeau", "couronne", "sablier", "epee", "bouclier",
              "oeil", "crane", "bordure", "boussole", "eclair", "chateau", "etoile", "check", "croix"]


# ============================================================================================
#  Parchemin du Maraudeur : feuille, rouleaux, logo, en-têtes, sceaux, empreintes
# ============================================================================================
SHEET_ROWS = 15           # lignes possibles (la dernière porte le rouleau du bas)
ROLLER_H = 9              # hauteur d'un rouleau (px d'interface)
INK = hx("#3a2410")
INK_LIGHT = hx("#c9a874")


def _noise(rnd: np.random.Generator, w, h, cell) -> np.ndarray:
    """Bruit lissé (valeurs 0..1) : grille aléatoire agrandie en bilinéaire."""
    gw, gh = max(2, w // cell + 2), max(2, h // cell + 2)
    small = Image.fromarray((rnd.random((gh, gw)) * 255).astype(np.uint8), "L")
    return np.asarray(small.resize((gw * cell, gh * cell), Image.BILINEAR), dtype=np.float32)[:h, :w] / 255


def parchment_sheet() -> Image.Image:
    """Feuille complète (PANEL_W × SHEET_ROWS lignes) : grain, fibres, taches, auréoles, piqûres,
    pliure, bords brûlés. Découpée ensuite en tranches d'une ligne (continuité des taches)."""
    w, h = PANEL_W * K, SHEET_ROWS * LINE_H * K
    rnd = np.random.default_rng(1847)
    base = np.array(hx("#ead6a4"), dtype=np.float32)
    dark = np.array(hx("#c9a466"), dtype=np.float32)
    n = 0.55 * _noise(rnd, w, h, 40) + 0.3 * _noise(rnd, w, h, 12) + 0.15 * _noise(rnd, w, h, 3)
    img = base[None, None, :] * (1 - n[..., None] * 0.35) + dark[None, None, :] * (n[..., None] * 0.35)
    img += (rnd.random((h, w, 1)) - 0.5) * 10                       # grain fin
    xs = np.arange(w)[None, :]
    # bords latéraux : assombris et brûlés (profil ondulé)
    edge_l = 3 + 9 * _noise(rnd, 1, h, 10)[:, 0] ** 1.5 + rnd.random(h) * 1.2
    edge_r = 3 + 9 * _noise(rnd, 1, h, 10)[:, 0] ** 1.5 + rnd.random(h) * 1.2
    tl = np.clip(1 - xs.astype(np.float32) / (edge_l[:, None] * 1.8), 0, 1)
    tr = np.clip(1 - (w - 1 - xs).astype(np.float32) / (edge_r[:, None] * 1.8), 0, 1)
    t = np.maximum(tl, tr)
    burn = np.array(hx("#7a4a1c"), dtype=np.float32)
    char = np.array(hx("#2a1406"), dtype=np.float32)
    img = img * (1 - t[..., None] ** 1.4 * 0.9) + burn * (t[..., None] ** 1.4 * 0.9)
    charred = (xs < edge_l[:, None] * 0.5) | ((w - 1 - xs) < edge_r[:, None] * 0.5)
    img[charred] = char + (rnd.random((int(charred.sum()), 1)) - 0.5) * 16
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # fibres : petits traits clairs et sombres presque horizontaux (calque : ImageDraw ne mélange pas en RGBA)
    marks = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(marks)
    r = random.Random(77)
    for _ in range(260):
        x, y = r.uniform(10, w - 10), r.uniform(0, h)
        ln = r.uniform(3, 10)
        c = (255, 246, 214, 40) if r.random() < 0.5 else (120, 84, 40, 34)
        d.line([x, y, x + ln, y + r.uniform(-1.2, 1.2)], fill=c, width=1)

    # taches : couches floues brunâtres, auréoles de tasse, piqûres
    stains = Image.new("RGBA", (w, h))
    sd = ImageDraw.Draw(stains, "RGBA")
    for _ in range(15):
        cx, cy = r.uniform(14, w - 14), r.uniform(10, h - 10)
        for k in range(r.randint(2, 4)):
            rx, ry = r.uniform(5, 16), r.uniform(4, 12)
            ox, oy = r.uniform(-6, 6), r.uniform(-5, 5)
            sd.ellipse([cx + ox - rx, cy + oy - ry, cx + ox + rx, cy + oy + ry], fill=(146, 98, 40, r.randint(34, 60)))
    out.alpha_composite(marks)
    stains = stains.filter(ImageFilter.GaussianBlur(3))
    out.alpha_composite(stains)
    rings = Image.new("RGBA", (w, h))
    rd = ImageDraw.Draw(rings, "RGBA")
    for cx, cy, rr in ((w * 0.72, h * 0.22, 22), (w * 0.28, h * 0.63, 17)):
        rd.ellipse([cx - rr, cy - rr * 0.9, cx + rr, cy + rr * 0.9], outline=(122, 78, 30, 60), width=2)
        rd.arc([cx - rr + 2, cy - rr * 0.9 + 2, cx + rr - 1, cy + rr * 0.9 - 1], 200, 330, fill=(122, 78, 30, 46), width=2)
    out.alpha_composite(rings.filter(ImageFilter.GaussianBlur(0.7)))
    marks = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(marks)
    for _ in range(40):                                              # piqûres (rousseurs du papier)
        x, y = r.uniform(12, w - 12), r.uniform(0, h)
        s = r.choice([1, 1, 2, 2, 3])
        d.ellipse([x, y, x + s, y + s], fill=(132, 86, 36, r.randint(70, 140)))
    # pliure verticale au tiers : ligne claire + ombre
    fx = int(w * 0.36)
    d.line([fx, 0, fx, h], fill=(255, 244, 210, 30))
    d.line([fx + 1, 0, fx + 1, h], fill=(110, 76, 36, 26))
    out.alpha_composite(marks)
    return out


def roller_image(width_gui: int, flip=False) -> Image.Image:
    """Rouleau de bois (cylindre dégradé, veinage, nœud) et embouts de laiton cerclés."""
    w, h = width_gui * K, ROLLER_H * K
    rnd = np.random.default_rng(31 if not flip else 32)
    ys = (np.arange(h) + 0.5) / h
    light = np.array(hx("#e0aa68"), np.float32)
    mid = np.array(hx("#8e5628"), np.float32)
    dark = np.array(hx("#2e1808"), np.float32)
    # profil de cylindre : reflet au quart haut, ombre en bas
    prof = np.where(ys < 0.28, ys / 0.28, 1 - (ys - 0.28) / 0.72)
    p = prof[:, None]
    col = np.where(ys[:, None] < 0.28, light * p + mid * (1 - p), mid * p + dark * (1 - p))
    col = col[:, None, :].repeat(w, axis=1)
    # veinage : bandes sombres ondulées qui suivent le cylindre
    grain = _noise(rnd, w, h, 6)
    stretch = np.asarray(Image.fromarray((rnd.random((h // 2 + 2, 8)) * 255).astype(np.uint8), "L")
                         .resize((w, h), Image.BICUBIC), np.float32) / 255
    g = np.sin((np.arange(h)[:, None] * 1.7 + stretch * 9 + grain * 3)) * 0.5 + 0.5
    col = col * (1 - (g[..., None] ** 6) * 0.35)
    col += (rnd.random((h, w, 1)) - 0.5) * 8
    img = Image.fromarray(np.clip(col, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    knot = Image.new("RGBA", img.size)
    d = ImageDraw.Draw(knot)
    # nœud du bois
    kx = int(w * (0.62 if not flip else 0.3))
    d.ellipse([kx - 5, h * 0.35, kx + 5, h * 0.75], fill=(46, 24, 8, 150))
    d.ellipse([kx - 2, h * 0.45, kx + 2, h * 0.65], fill=(20, 10, 2, 200))
    img.alpha_composite(knot)
    d = ImageDraw.Draw(img)
    hy = int(h * 0.22)                                               # reflet du vernis
    for x in range(0, w, 1):
        if (x // 7) % 5 != 3:
            px = img.getpixel((x, hy))
            d.point((x, hy), fill=mix(px[:3], hx("#ffe0a8"), 0.45) + (255,))
    # embouts de laiton
    cap = 7 * K
    for side in (0, 1):
        x0 = 0 if side == 0 else w - cap
        for yy in range(h):
            t = (yy + 0.5) / h
            c = mix(hx("#fff3b0"), hx("#e0b040"), min(1, t / 0.3)) if t < 0.3 else mix(hx("#e0b040"), hx("#5a3608"), (t - 0.3) / 0.7)
            d.line([x0, yy, x0 + cap - 1, yy], fill=c + (255,))
        for rx in (2, cap - 3):                                      # cerclages
            xx = x0 + rx
            d.line([xx, 0, xx, h - 1], fill=hx("#5a3608") + (255,))
            d.line([xx + 1, 0, xx + 1, h - 1], fill=hx("#f4d88a") + (255,))
        # bouton rond à l'extrémité
        bx = x0 + (1 if side == 0 else cap - 4)
        d.rectangle([bx, 2, bx + 2, h - 3], fill=hx("#8a5a14") + (255,))
        d.point([(bx + 1, 4), (bx + 1, 5)], fill=hx("#fff6c8") + (255,))
    d.line([0, 0, w - 1, 0], fill=(30, 14, 4, 255))
    d.line([0, h - 1, w - 1, h - 1], fill=(20, 10, 2, 255))
    return img


def title_slice() -> Image.Image:
    """Bande du titre (9 px, couvre le fond vanilla du titre) : rouleau du haut."""
    return roller_image(PANEL_W)


def row_slices(sheet: Image.Image) -> list[Image.Image]:
    """Tranches de lignes 0..13 : la feuille, assombrie sous le rouleau du haut (ombre portée)."""
    out = []
    for i in range(SHEET_ROWS - 1):
        sl = sheet.crop((0, i * LINE_H * K, PANEL_W * K, (i + 1) * LINE_H * K))
        if i == 0:
            sh = Image.new("RGBA", sl.size)
            d = ImageDraw.Draw(sh)
            for yy in range(6):
                d.line([0, yy, sl.width - 1, yy], fill=(60, 30, 8, int(120 * (1 - yy / 6))))
            sl.alpha_composite(sh)
        out.append(sl)
    return out


def last_slice(sheet: Image.Image) -> Image.Image:
    """Dernière ligne : bas de feuille qui s'enroule (assombri) puis rouleau du bas et son ombre."""
    w = PANEL_W * K
    img = Image.new("RGBA", (w, (LINE_H + ROLLER_H + 2) * K))
    part = sheet.crop((0, (SHEET_ROWS - 1) * LINE_H * K, w, SHEET_ROWS * LINE_H * K))
    img.alpha_composite(part, (0, 0))
    sh = Image.new("RGBA", img.size)
    d = ImageDraw.Draw(sh)
    for yy in range(8):
        y = LINE_H * K - 1 - yy
        d.line([0, y, w - 1, y], fill=(70, 36, 10, int(110 * (1 - yy / 8))))
    img.alpha_composite(sh)
    d = ImageDraw.Draw(img)
    img.alpha_composite(roller_image(PANEL_W, flip=True), (0, LINE_H * K))
    d.rectangle([6, (LINE_H + ROLLER_H) * K, w - 1, (LINE_H + ROLLER_H) * K + 2], fill=(0, 0, 0, 60))
    return img


def logo_image() -> Image.Image:
    """Logo SkyDefender d'origine (ancien pack, Kearraa), 1 px de texture = 1 px d'interface."""
    src = Image.open(TOOLS / "sources" / "logo_kearraa.png").convert("RGBA")
    src = src.crop(src.getbbox())
    return src.resize((src.width * K, src.height * K), Image.NEAREST)


WAVE_PERIOD = 8


def wave_image(length: int) -> Image.Image:
    """Arabesque à l'encre (blanche, teintée par la couleur du titre) : sinus de période 8 px."""
    img = Image.new("RGBA", (length * K, 4 * K))
    d = ImageDraw.Draw(img)
    pts = []
    for i in range(length * K + 1):
        x = i / K
        pts.append((i, (2 + 1.1 * math.sin(x / WAVE_PERIOD * 2 * math.pi)) * K))
    d.line(pts, fill=(255, 255, 255, 255), width=1)
    img.putpixel((img.width - 1, 0), (0, 0, 0, 1))
    return img


def wave_end() -> Image.Image:
    img = Image.new("RGBA", (3 * K, 4 * K))
    d = ImageDraw.Draw(img)
    c = (3 * K) / 2
    d.polygon([(c, 0.5 * K), (3 * K - 1, 2 * K), (c, 3.5 * K), (0, 2 * K)], fill=(255, 255, 255, 255))
    return img


def footprints() -> Image.Image:
    """Séparateur : traces de pas qui traversent la feuille (comme sur la carte du Maraudeur)."""
    w = (TEXT_W - 24) * K
    img = Image.new("RGBA", (w, 7 * K))
    d = ImageDraw.Draw(img, "RGBA")
    col = INK + (175,)
    x = 1.0
    i = 0
    while x < w / K - 6:
        fy = 0.8 if i % 2 == 0 else 3.4
        X, Y = x * K, fy * K
        d.ellipse([X, Y, X + 3.2 * K, Y + 2.0 * K], fill=col)                    # semelle
        d.ellipse([X + 3.8 * K, Y + 0.25 * K, X + 5.4 * K, Y + 1.75 * K], fill=col)  # talon
        x += 8.5
        i += 1
    img = img.transpose(Image.FLIP_LEFT_RIGHT)                       # les pas vont vers la droite
    return img


# id -> (couleur de l'équipe, emblème)
SEALS = {"att": ("#c0302a", "epee"), "def": ("#2a5cb8", "bouclier"), "spec": ("#6a6e80", "oeil"), "host": ("#c08a1a", "couronne")}
SEAL_GOLD, SEAL_GOLD_LIGHT, SEAL_LIGHT = hx("#e0b040"), hx("#fff0a0"), hx("#fff6e0")


def _seal_emblem(d: ImageDraw.ImageDraw, emblem: str, light, dark) -> None:
    """Emblème clair dessiné dans le disque (toile 16×16, centre 8, 8)."""
    if emblem == "epee":                        # épée droite, pointe en haut
        d.rectangle([7, 3, 8, 9], fill=light)                                   # lame
        d.point((8, 4), fill=shade(light, -70))                                 # reflet
        d.rectangle([4, 10, 11, 10], fill=light)                                # garde
        d.rectangle([7, 11, 8, 12], fill=dark)                                  # poignée
        d.rectangle([6, 13, 9, 13], fill=light)                                 # pommeau
    elif emblem == "bouclier":                  # écu, croix en creux
        d.polygon([(5, 4), (11, 4), (11, 8), (8, 12), (5, 8)], fill=light)
        d.line([(8, 5), (8, 10)], fill=dark)
        d.line([(6, 7), (10, 7)], fill=dark)
    elif emblem == "oeil":                      # œil en amande, pupille sombre
        d.polygon([(3, 8), (6, 5), (10, 5), (13, 8), (10, 11), (6, 11)], fill=light)
        d.ellipse([6, 6, 10, 10], fill=dark)
        d.point((7, 7), fill=light)
    elif emblem == "couronne":
        d.polygon([(4, 11), (4, 6), (6, 8), (8, 4), (10, 8), (12, 6), (12, 11)], fill=light)
        d.line([(4, 10), (12, 10)], fill=dark)


def seal_image(sid: str) -> Image.Image:
    """
    Médaillon d'équipe de 8 px (toile 16×16 à K = 2) : contour sombre, anneau d'or éclairé en haut à
    gauche, disque à la couleur de l'équipe, emblème clair au centre. Il tient dans la hauteur
    d'une ligne (top=0) : la ligne suivante de la sidebar, dessinée après, ne le recouvre plus.
    """
    col, emblem = SEALS[sid]
    col = hx(col)
    img = Image.new("RGBA", (16, 16))
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, 15, 15], fill=OUTLINE + (255,))
    d.ellipse([1, 1, 14, 14], fill=SEAL_GOLD + (255,))
    d.arc([1, 1, 14, 14], 160, 290, fill=SEAL_GOLD_LIGHT + (255,), width=1)
    d.ellipse([2, 2, 13, 13], fill=shade(col, -70) + (255,))
    d.ellipse([3, 3, 12, 12], fill=col + (255,))
    d.arc([3, 3, 12, 12], 180, 270, fill=shade(col, 45) + (255,), width=1)
    _seal_emblem(d, emblem, SEAL_LIGHT + (255,), shade(col, -80) + (255,))
    return img


def ink_icon(name: str) -> Image.Image:
    """Icône dessinée à l'encre sépia (même tracé que les icônes colorées)."""
    ic = make_icon(name)
    px = ic.load()
    for y in range(ic.height):
        for x in range(ic.width):
            rr, gg, bb, a = px[x, y]
            if a:
                lum = (rr * 0.3 + gg * 0.59 + bb * 0.11) / 255
                px[x, y] = mix(INK, INK_LIGHT, min(1.0, lum * 0.9)) + (a,)
    return ic


# couleur de l'encre des titres selon l'équipe
THEMES = {"lobby": "#6a3a10", "att": "#8a1c1c", "def": "#1c3a8a", "spec": "#4a4440"}


# ============================================================================================
#  Badges d'équipe (préfixes des pseudos et du TAB)
# ============================================================================================
SMALL = {
    "A": ["010", "101", "111", "101", "101"], "B": ["110", "101", "110", "101", "110"],
    "C": ["011", "100", "100", "100", "011"], "D": ["110", "101", "101", "101", "110"],
    "E": ["111", "100", "110", "100", "111"], "F": ["111", "100", "110", "100", "100"],
    "H": ["101", "101", "111", "101", "101"], "I": ["111", "010", "010", "010", "111"],
    "N": ["1001", "1101", "1011", "1001", "1001"], "O": ["010", "101", "101", "101", "010"],
    "P": ["110", "101", "110", "100", "100"], "Q": ["010", "101", "101", "110", "011"],
    "R": ["110", "101", "110", "101", "101"], "S": ["011", "100", "010", "001", "110"],
    "T": ["111", "010", "010", "010", "010"], "U": ["101", "101", "101", "101", "111"],
}
ACCENTED = {"É": ("E", "aigu"), "Ô": ("O", "circ")}

# id -> (texte, icône, fond haut, fond bas, liseré)
BADGES = {
    "att": ("ATTAQUANT", "epee", "#d0402c", "#6e1a12", "#ff9a80"),
    "def": ("DÉFENSEUR", "bouclier", "#3a7cd0", "#13305e", "#a8d4ff"),
    "spec": ("SPECTATEUR", "oeil", "#6a6e80", "#2b2d38", "#c3c5c8"),
    "host": ("HÔTE", "couronne", "#c89020", "#6a4208", "#fff0a0"),
}


def small_text(text: str) -> tuple[Image.Image, int]:
    """Petites capitales 3×5 (1 px d'interface par point), accents au-dessus ; retourne (image K×, largeur)."""
    w = sum(len(SMALL[ACCENTED.get(c, (c, None))[0]][0]) + 1 for c in text) - 1
    img = Image.new("RGBA", (w * K, 7 * K))
    px = img.load()
    x = 0
    for ch in text:
        base, accent = ACCENTED.get(ch, (ch, None))
        pat = SMALL[base]
        cw = len(pat[0])
        for r, row in enumerate(pat):
            for c, v in enumerate(row):
                if v == "1":
                    for dx in range(K):
                        for dy in range(K):
                            px[(x + c) * K + dx, (2 + r) * K + dy] = (255, 255, 255, 255)
        if accent == "aigu":
            for dx in range(K):
                px[(x + 1) * K + dx + 1, K] = (255, 255, 255, 255)
                px[(x + 2) * K + dx - 1, 0] = (255, 255, 255, 255)
        elif accent == "circ":
            for xx in range(1, cw * K - 1):
                px[x * K + xx, K] = (255, 255, 255, 255)
            px[x * K + cw * K // 2, 0] = (255, 255, 255, 255)
        x += cw + 1
    return img, w


def badge_image(bid: str) -> Image.Image:
    """Plaque d'équipe : 9 px de haut, bouts en pointe, cadre d'or, icône, petites capitales."""
    text, icon, top, bottom, rim = BADGES[bid]
    label, lw = small_text(text)
    W = 4 + 8 + 2 + lw + 5
    H = 9
    img = Image.new("RGBA", (W * K, H * K))
    d = ImageDraw.Draw(img)
    w, h = W * K, H * K
    tip = 3 * K
    outer = [(tip, 0), (w - 1 - tip, 0), (w - 1, h // 2), (w - 1 - tip, h - 1), (tip, h - 1), (0, h // 2)]
    d.polygon(outer, fill=OUTLINE)
    gold = [(tip, 1), (w - 1 - tip, 1), (w - 2, h // 2), (w - 1 - tip, h - 2), (tip, h - 2), (1, h // 2)]
    d.polygon(gold, fill=GOLD)
    inner = [(tip + 1, 3), (w - 2 - tip, 3), (w - 5, h // 2), (w - 2 - tip, h - 4), (tip + 1, h - 4), (4, h // 2)]
    d.polygon(inner, fill=hx(bottom))
    for yy in range(3, h // 2):
        d.line([tip + 1 - (yy - 3) // 2, yy, w - 2 - tip + (yy - 3) // 2, yy], fill=mix(hx(top), hx(bottom), (yy - 3) / h))
    d.line([tip + 1, 3, w - 2 - tip, 3], fill=hx(rim))
    ic = make_icon(icon).resize((7 * K, 7 * K), Image.NEAREST)
    img.alpha_composite(ic, (3 * K, 1 * K))
    shadow = Image.new("RGBA", label.size, OUTLINE + (255,))
    shadow.putalpha(label.split()[3])
    img.alpha_composite(shadow, (13 * K, 0 + 1))
    tint = Image.new("RGBA", label.size, (255, 250, 230, 255))
    tint.putalpha(label.split()[3])
    img.alpha_composite(tint, (13 * K, 0))
    return img


# ============================================================================================
#  Registre des glyphes
# ============================================================================================
def space_seq(px: int) -> str:
    out = []
    base = SPACE_NEG if px < 0 else SPACE_POS
    v = abs(px)
    k = 0
    while v:
        if v & 1:
            out.append(chr(base + k))
        v >>= 1
        k += 1
    return "".join(out)


def real_width(img: Image.Image) -> int:
    box = img.split()[3].getbbox()
    return box[2] if box else 0


class Registry:
    def __init__(self, tex_dir: Path):
        self.tex_dir = tex_dir
        self.code = FIRST_CODE
        self.providers = []
        self.glyphs: dict[str, dict] = {}
        self.advances: dict[str, int] = {}
        self.images: dict[str, tuple[Image.Image, int]] = {}

    def _char(self, img: Image.Image, top: int, file: str) -> tuple[str, int]:
        file = file.lower()
        h_gui = img.height // K
        ascent = 7 - top
        if ascent > h_gui:
            pad = Image.new("RGBA", (img.width, ascent * K))
            pad.paste(img, (0, 0))
            img, h_gui = pad, ascent
        ch = chr(self.code)
        self.code += 1
        img.save(self.tex_dir / file)
        self.providers.append({"type": "bitmap", "file": f"{NS}:font/sidebar/{file}",
                               "height": h_gui, "ascent": ascent, "chars": [ch]})
        rw = real_width(img)
        adv = int(0.5 + rw * (h_gui / img.height)) + 1 if rw else 0
        self.advances[ch] = adv
        self.images[ch] = (img, top)
        return ch, adv

    def add(self, name: str, img: Image.Image, top: int, nominal: int | None = None):
        nominal = nominal if nominal is not None else img.width // K
        text = ""
        chunk = 256
        n = math.ceil(img.width / chunk)
        used = 0
        for i in range(n):
            part = img.crop((i * chunk, 0, min(img.width, (i + 1) * chunk), img.height))
            part_w = part.width // K
            if real_width(part):
                ch, adv = self._char(part, top, f"{name.replace('.', '_')}{'_' + str(i) if n > 1 else ''}.png")
                text += ch + space_seq(part_w - adv)
            else:
                text += space_seq(part_w)
            used += part_w
        text += space_seq(nominal - used)
        self.glyphs[name] = {"text": text, "width": nominal}


# ============================================================================================
#  Construction
# ============================================================================================
def build(pack: Path, previews: Path | None = None) -> dict | None:
    jar = client_jar()
    if jar is None:
        print("sidebar : jar du client Minecraft introuvable, police de la sidebar non générée.")
        return None
    font = McFont(jar)
    tex_dir = pack / "assets" / NS / "textures" / "font" / "sidebar"
    if tex_dir.exists():
        for f in tex_dir.glob("*.png"):
            f.unlink()
    tex_dir.mkdir(parents=True, exist_ok=True)
    reg = Registry(tex_dir)

    logo = logo_image()
    reg.add("logo", logo, top=2 - logo.height // K)
    for i in ICON_NAMES:
        reg.add(f"icon.{i}", ink_icon(i), top=0)
    for bid in BADGES:
        reg.add(f"badge.{bid}", badge_image(bid), top=-1)
    for sid in SEALS:
        reg.add(f"seal.{sid}", seal_image(sid), top=0, nominal=9)
    sheet = parchment_sheet()
    reg.add("slice.title", title_slice(), top=-1)
    for i, sl in enumerate(row_slices(sheet)):
        reg.add(f"slice.row.{i}", sl, top=-1)
    reg.add("slice.last", last_slice(sheet), top=-1)
    for k in range(3, 7):
        reg.add(f"wave.{1 << k}", wave_image(1 << k), top=2)
    reg.add("wave.end", wave_end(), top=2)
    reg.add("sep", footprints(), top=1)

    spaces = {}
    for k in range(10):
        spaces[chr(SPACE_NEG + k)] = -(1 << k)
        spaces[chr(SPACE_POS + k)] = 1 << k
    reg.advances.update(spaces)
    font_json = {"providers": [{"type": "space", "advances": spaces}] + reg.providers}
    out = pack / "assets" / NS / "font" / f"{FONT_ID}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(font_json, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")

    by_adv: dict[int, list[str]] = {}
    for ch in sorted(font.glyphs):
        by_adv.setdefault(font.glyphs[ch][1], []).append(ch)
    plugin = {
        "font": f"{NS}:{FONT_ID}",
        "textWidth": TEXT_W,
        "spaces": {"negative": SPACE_NEG, "positive": SPACE_POS, "count": 10},
        "headers": THEMES,
        "glyphs": reg.glyphs,
        "advances": reg.advances,
        "vanilla": {"default": 6, "space": 4, "widths": {str(a): "".join(c) for a, c in sorted(by_adv.items())}},
    }
    PLUGIN_JSON.parent.mkdir(parents=True, exist_ok=True)
    PLUGIN_JSON.write_text(json.dumps(plugin, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    ctx = {"font": font, "reg": reg}
    if previews is not None:
        write_previews(ctx, previews, jar)
    return {"glyphs": len(reg.glyphs)}


# ============================================================================================
#  Aperçus : simulation du rendu client (lignes construites comme SidebarBuilder côté Java)
# ============================================================================================
class Line:
    def __init__(self, reg: Registry, font: McFont):
        self.reg, self.font, self.segs, self.x = reg, font, [], 0

    def glyph(self, name):
        g = self.reg.glyphs[name]
        self.segs.append((g["text"], True, (255, 255, 255), False))
        self.x += g["width"]
        return self

    def glyph_tint(self, name, color):
        g = self.reg.glyphs[name]
        self.segs.append((g["text"], True, color, False))
        self.x += g["width"]
        return self

    def move(self, px):
        if px:
            self.segs.append((space_seq(px), True, (255, 255, 255), False))
            self.x += px
        return self

    def to(self, x):
        return self.move(x - self.x)

    def text(self, t, color, bold=False):
        self.segs.append((t, False, color, bold))
        self.x += self.font.width(t, bold)
        return self


# couleurs d'encre (miroir de SidebarBuilder.java)
LABEL = hx("#6a4a28")
INK_T, WARN, ATT, DEF, OK, MUTED = hx("#2b1a0c"), hx("#9a5a00"), hx("#8a1c1c"), hx("#1c3a8a"), hx("#2a6a1a"), hx("#6a5a48")
ICON_X, LABEL_X, RIGHT = 7, 17, TEXT_W - 7


class PySidebar:
    """Miroir Python de SidebarBuilder (Sidebar/SidebarBuilder.java) pour les aperçus."""

    def __init__(self, ctx, theme):
        self.reg, self.font, self.t = ctx["reg"], ctx["font"], theme
        self.rows = []

    def separator(self):
        if self.rows:
            ln = Line(self.reg, self.font)
            ln.to((TEXT_W - self.reg.glyphs["sep"]["width"]) // 2).glyph("sep")
            self.rows.append(ln)
        return self

    def row(self, icon, label, value, color):
        ln = Line(self.reg, self.font)
        ln.to(ICON_X).glyph(f"icon.{icon}").to(LABEL_X).text(label, LABEL)
        ln.to(RIGHT - self.font.width(value)).text(value, color)
        self.rows.append(ln)
        return self

    def row_seal(self, icon, label, sid, name, color):
        ln = Line(self.reg, self.font)
        ln.to(ICON_X).glyph(f"icon.{icon}").to(LABEL_X).text(label, LABEL)
        w = self.reg.glyphs[f"seal.{sid}"]["width"] + 2 + self.font.width(name)
        ln.to(RIGHT - w).glyph(f"seal.{sid}").move(2).text(name, color)
        self.rows.append(ln)
        return self

    def header(self, text):
        ln = Line(self.reg, self.font)
        t = text.upper()
        col = hx(THEMES[self.t])
        w = self.font.width(t, True)
        tx = TEXT_W // 2 - w // 2
        length = max(0, (tx - 4 - 9) // WAVE_PERIOD * WAVE_PERIOD)
        ln.to(tx - 4 - length - 3).glyph_tint("wave.end", col)
        for k in range(6, 2, -1):
            if length & (1 << k):
                ln.glyph_tint(f"wave.{1 << k}", col)
        ln.to(tx).text(t, col, True)
        ln.to(tx + w + 3)
        for k in range(6, 2, -1):
            if length & (1 << k):
                ln.glyph_tint(f"wave.{1 << k}", col)
        ln.glyph_tint("wave.end", col)
        self.rows.append(ln)
        return self

    def lines(self):
        rows = self.rows[:14] + [Line(self.reg, self.font)]
        out = []
        for i, ln in enumerate(rows):
            full = Line(self.reg, self.font)
            name = "slice.last" if i == len(rows) - 1 else f"slice.row.{i}"
            full.move(-2).glyph(name).move(-self.reg.glyphs[name]["width"] + 2)
            full.segs += ln.segs
            out.append(full)
        return out

    def title(self):
        ln = Line(self.reg, self.font)
        ln.move(-2).glyph("slice.title").move(-PANEL_W + 2)
        lw = self.reg.glyphs["logo"]["width"]
        ln.move((TEXT_W - lw) // 2).glyph("logo").to(TEXT_W)
        return ln


def _tint(img: Image.Image, color) -> Image.Image:
    """Couleur du texte appliquée à un glyphe bitmap (multiplication, comme le client)."""
    a = np.asarray(img, np.float32)
    a[..., :3] *= np.array(color[:3], np.float32) / 255
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def render_sidebar(ctx, title: Line, lines: list[Line], screen=(250, 300), bg=None) -> Image.Image:
    """Reproduit Gui#displayScoreboardSidebar (fond vanilla, positions, sans ombre)."""
    font, reg = ctx["font"], ctx["reg"]
    sw, sh = screen
    canvas = bg.copy() if bg is not None else Image.new("RGBA", (sw * K, sh * K), (40, 36, 48, 255))

    def seg_width(seg):
        text, sb, _, bold = seg
        return sum(reg.advances.get(c, 0) for c in text) if sb else font.width(text, bold)

    def line_width(ln):
        return sum(seg_width(s) for s in ln.segs)

    l1 = max([line_width(title)] + [line_width(l) for l in lines])
    n = len(lines)
    j1 = n * LINE_H
    k = sh // 2 + j1 // 3
    i1 = sw - l1 - 3
    j2 = sw - 3 + 2
    d = ImageDraw.Draw(canvas, "RGBA")
    d.rectangle([(i1 - 2) * K, (k - j1 - 10) * K, j2 * K - 1, (k - j1 - 1) * K - 1], fill=(0, 0, 0, 102))
    d.rectangle([(i1 - 2) * K, (k - j1 - 1) * K, j2 * K - 1, k * K - 1], fill=(0, 0, 0, 77))

    def draw_line(ln, x, y):
        for text, sb, color, bold in ln.segs:
            if not sb:
                font.draw(canvas, x, y, text, color, shadow=False, bold=bold)
                x += font.width(text, bold)
                continue
            for c in text:
                if c in reg.images:
                    img, top = reg.images[c]
                    if tuple(color[:3]) != (255, 255, 255):
                        img = _tint(img, color)
                    canvas.alpha_composite(img, (round(x * K), round((y + top) * K)))
                x += reg.advances.get(c, 0)

    tw = line_width(title)
    draw_line(title, i1 + l1 // 2 - tw // 2, k - j1 - 9)
    for idx, ln in enumerate(lines):
        draw_line(ln, i1, k - (n - idx) * LINE_H)
    return canvas


def scene(w, h, jar):
    """Décor d'aperçu : ciel, neige, sable (comme l'île)."""
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for yy in range(h):
        d.line([0, yy, w, yy], fill=mix(hx("#7fb0e8"), hx("#cfe4f6"), yy / h) + (255,))
    bs = 32 * K
    hy = int(h * 0.6)
    with zipfile.ZipFile(jar) as z:
        for r, name in enumerate(("snow", "sandstone", "sandstone")):
            t = Image.open(io.BytesIO(z.read(f"assets/minecraft/textures/block/{name}.png"))).convert("RGBA")
            t = t.crop((0, 0, 16, 16)).resize((bs, bs), Image.NEAREST)
            for i in range(-1, w // bs + 2):
                img.alpha_composite(t, (i * bs + (r % 2) * bs // 2, hy + r * bs))
    return img.filter(ImageFilter.GaussianBlur(1.2))


WHITE, GOLD_T, RED, BLUE, GREEN, GREY = (255, 255, 255), (255, 214, 90), (255, 110, 90), (127, 184, 255), (124, 245, 138), (195, 197, 200)


def nametag_preview(ctx, jar) -> Image.Image:
    """Badges au-dessus d'une tête, comme le dessine le client (fond translucide du pseudo)."""
    font, reg = ctx["font"], ctx["reg"]
    W, H = 200, 70
    can = scene(W * K, H * K, jar)
    y = 6
    for bid, name in (("att", "_Pqin"), ("def", "Kearraa"), ("spec", "FFManchot"), ("host", "Draven")):
        g = reg.glyphs[f"badge.{bid}"]
        w = g["width"] + 3 + font.width(name)
        x = (W - w) / 2
        d = ImageDraw.Draw(can, "RGBA")
        d.rectangle([round((x - 1) * K), round((y - 1) * K), round((x + w + 1) * K), round((y + 8) * K)], fill=(0, 0, 0, 64))
        for c in g["text"]:
            if c in reg.images:
                img, top = reg.images[c]
                can.alpha_composite(img, (round(x * K), round((y + top) * K)))
            x += reg.advances.get(c, 0)
        x += 3
        font.draw(can, x, y, name, WHITE)
        y += 15
    return can.resize((can.width * 2, can.height * 2), Image.NEAREST)


def write_previews(ctx, out: Path, jar):
    out.mkdir(parents=True, exist_ok=True)
    bg = scene(250 * K, 300 * K, jar)

    def save(sb, name):
        render_sidebar(ctx, sb.title(), sb.lines(), bg=bg).resize((500 * K, 600 * K), Image.NEAREST).save(out / name)

    lobby = PySidebar(ctx, "lobby")
    (lobby.row("joueurs", "Joueurs", "6", INK_T)
     .row_seal("drapeau", "Équipe", "def", "Défenseur", DEF)
     .separator().header("Partie")
     .row("sablier", "État", "En attente", WARN)
     .row("epee", "Attaquants", "3", ATT)
     .row("bouclier", "Défenseurs", "2/4", DEF)
     .row("oeil", "Spectateurs", "1", MUTED)
     .separator().row("couronne", "Hôte", "_Pqin", WARN))
    save(lobby, "sidebar_lobby.png")
    for team, sid, name, col in (("att", "att", "Attaquant", ATT), ("def", "def", "Défenseur", DEF)):
        sb = PySidebar(ctx, team)
        (sb.header("Partie")
         .row("horloge", "Temps", "12:34", INK_T)
         .row("epee", "PvP", "dans 7 min", WARN)
         .row("bordure", "Bordure", "150 → 50", INK_T)
         .row("coeur", "En vie", "8 joueurs", INK_T)
         .separator().header("Toi")
         .row_seal("drapeau", "Équipe", sid, name, col)
         .row("crane", "Éliminations", "2", INK_T)
         .row("boussole", "Centre", "⬈ 42 blocs", INK_T))
        save(sb, f"sidebar_jeu_{team}.png")
    nametag_preview(ctx, jar).save(out / "badges_equipes.png")


if __name__ == "__main__":
    pack = ROOT / "resourcepack"
    print(build(pack, pack / "apercus" / "sidebar"))
