#!/usr/bin/env python3
"""
Police skydefender:chat : habillage des messages du chat (classe Java fr.dravenleroi.skydefender.Msg).

  U+E900..E90A  pastilles de catégorie (12 px de haut, icône + mot) :
                INFO, PARTIE, ANNONCE, DRAPEAU, MORT, RELIQUE, ÉQUIPE, GLOBAL, SPECT, CAMP, ÉDITION
  U+E910..E915  sceaux (9 px, icône seule) : validé, erreur, attention, astuce, arrivée, départ
  U+E920        filet d'ornement doré (160 px) qui encadre les grandes annonces

Les pastilles sont dessinées à 2× (cadre et lettres en gros pixels comme les pastilles de minecraft:custom,
icône en 16 px pour garder ses détails) puis affichées à 12 px de haut. Tout est en couleurs finales :
le plugin les affiche en blanc.

Utilisation seule : python chat.py   (aperçus dans resourcepack/apercus/chat/)
"""
from __future__ import annotations

import json
from pathlib import Path

from PIL import Image

import hud as H
import icons as I

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"

BADGE_H, BADGE_ASCENT = 12, 10      # comme les pastilles d'état de minecraft:custom
SEAL_H, SEAL_ASCENT = 9, 8          # comme les icônes d'équipe
RULE_W, RULE_H, RULE_ASCENT = 160, 7, 6


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ============================================================================================
#  Icônes (toile de 16 px)
# ============================================================================================

def ico_scroll(c):
    c.rect(3, 3, 13, 13, I.PARCH)
    c.rect(2, 2, 14, 4.5, I.WOOD3)
    c.rect(2, 11.5, 14, 14, I.WOOD3)
    for y in (6, 8, 10):
        c.rect(5, y, 11, y + 0.9, I.WOOD2)


def ico_hourglass(c):
    c.rect(3, 1.5, 13, 3, I.WOOD3)
    c.rect(3, 13, 13, 14.5, I.WOOD3)
    c.poly([(4, 3), (12, 3), (8.6, 8), (12, 13), (4, 13), (7.4, 8)], I.ICE2)
    c.poly([(5.5, 4), (10.5, 4), (8, 7.2)], I.GOLD2)
    c.poly([(8, 9.5), (11, 12.6), (5, 12.6)], I.GOLD2)


def ico_banner(c):
    c.line([(3.5, 1.5), (3.5, 15)], 1.4, I.WOOD3)
    c.poly([(4.5, 2.5), (13.5, 2.5), (13.5, 10.5), (9, 8.5), (4.5, 10.5)], I.FIRE1)
    c.poly([(4.5, 2.5), (9, 2.5), (9, 8.5), (4.5, 10.5)], I.FIRE2)
    c.star(9, 6, 2.2, 0.8, I.GOLD3)


def ico_hallows(c):
    c.poly([(8, 1.5), (14.5, 14), (1.5, 14)], I.STONE3)
    c.poly([(8, 4.2), (12.3, 12.6), (3.7, 12.6)], I.NIGHT0)
    c.ring(8, 9.6, 3.1, 2.1, I.STONE3)
    c.rect(7.4, 2.5, 8.6, 13.5, I.STONE3)


def ico_people(c):
    c.circle(5.5, 5, 2.4, I.PARCH)
    c.poly([(1.5, 14), (2.5, 9), (8.5, 9), (9.5, 14)], I.WIND1)
    c.circle(10.5, 4.5, 2.4, I.PARCH)
    c.poly([(6.5, 13.5), (7.5, 8.5), (13.5, 8.5), (14.5, 13.5)], I.GREEN2)


def ico_globe(c):
    c.circle(8, 8, 6.4, I.ICE1)
    c.ellipse(8, 8, 2.6, 6.2, I.ICE0)
    c.ellipse(8, 8, 1.4, 6.2, I.ICE1)
    c.rect(1.8, 7.4, 14.2, 8.6, I.ICE0)
    c.circle(5.5, 5, 1.4, I.ICE2)


def ico_target(c):
    c.circle(8, 8, 6.5, I.WHITE)
    c.circle(8, 8, 5, I.FIRE1)
    c.circle(8, 8, 3.5, I.WHITE)
    c.circle(8, 8, 2, I.FIRE1)


def ico_quill(c):
    c.poly([(14, 1.5), (10, 3), (5, 9), (4, 12), (7, 11), (12.5, 5.5)], I.PARCH)
    c.line([(12.5, 3), (5.5, 10)], 0.8, I.STONE2)
    c.line([(5, 11), (2, 14.5)], 1.2, I.NIGHT0)


def seal_base(c, dark, mid, light):
    c.circle(8, 8, 7, dark)
    c.circle(8, 8, 6, mid)
    c.circle(6.6, 6.2, 2.2, light)
    c.circle(8, 8, 4.6, mid)


def ico_ok(c):
    seal_base(c, I.GREEN0, I.GREEN1, I.GREEN2)
    c.line([(4.5, 8.2), (7, 10.8), (11.6, 5.2)], 1.8, I.WHITE)


def ico_error(c):
    seal_base(c, I.FIRE0, I.FIRE1, I.FIRE2)
    c.line([(5.2, 5.2), (10.8, 10.8)], 1.8, I.WHITE)
    c.line([(10.8, 5.2), (5.2, 10.8)], 1.8, I.WHITE)


def ico_warn(c):
    c.poly([(8, 0.8), (15.4, 14.6), (0.6, 14.6)], I.GOLD0)
    c.poly([(8, 2.8), (13.6, 13.4), (2.4, 13.4)], I.GOLD2)
    c.rect(7.1, 5.5, 8.9, 10, I.NIGHT0)
    c.rect(7.1, 11, 8.9, 12.6, I.NIGHT0)


def ico_tip(c):
    seal_base(c, I.ICE0, I.ICE1, I.ICE2)
    c.rect(7.1, 4, 8.9, 5.8, I.WHITE)
    c.rect(7.1, 7, 8.9, 12, I.WHITE)
    c.rect(6, 11, 10, 12, I.WHITE)


def ico_join(c):
    seal_base(c, I.GREEN0, I.GREEN1, I.GREEN2)
    c.rect(4.5, 7.1, 11.5, 8.9, I.WHITE)
    c.rect(7.1, 4.5, 8.9, 11.5, I.WHITE)


def ico_quit(c):
    seal_base(c, I.FIRE0, I.FIRE1, I.FIRE2)
    c.rect(4.5, 7.1, 11.5, 8.9, I.WHITE)


# ============================================================================================
#  Pastilles
# ============================================================================================

#        caractère, nom, texte, icône, (fond, clair, sombre, encre)
BADGES = [
    (0xE900, "info", "INFO", ico_scroll, (I.GOLD1, I.GOLD2, I.GOLD0, I.WHITE)),
    (0xE901, "partie", "PARTIE", ico_hourglass, (I.NIGHT3, I.NIGHT4, I.NIGHT2, I.WHITE)),
    (0xE902, "annonce", "ANNONCE", H.ico_crown, (I.SHADOW1, I.SHADOW2, I.SHADOW0, I.WHITE)),
    (0xE903, "drapeau", "DRAPEAU", ico_banner, (I.FIRE1, I.FIRE2, I.FIRE0, I.WHITE)),
    (0xE904, "mort", "MORT", H.ico_skull, (I.FIRE0, I.FIRE1, I.NIGHT0, I.WHITE)),
    (0xE905, "relique", "RELIQUE", ico_hallows, (I.NIGHT1, I.STONE1, I.NIGHT0, I.STONE3)),
    (0xE906, "equipe", "ÉQUIPE", ico_people, (I.WIND0, I.WIND1, I.NIGHT0, I.WHITE)),
    (0xE907, "global", "GLOBAL", ico_globe, (I.ICE0, I.ICE1, I.NIGHT1, I.WHITE)),
    (0xE908, "spect", "SPECT", H.ico_eye, (I.STONE1, I.STONE2, I.STONE0, I.WHITE)),
    (0xE909, "camp", "CAMP", ico_target, (I.GREEN0, I.GREEN1, I.NIGHT0, I.WHITE)),
    (0xE90A, "edition", "ÉDITION", ico_quill, (I.WOOD2, I.WOOD3, I.WOOD1, I.PARCH)),
]

SEALS = [
    (0xE910, "ok", ico_ok),
    (0xE911, "erreur", ico_error),
    (0xE912, "attention", ico_warn),
    (0xE913, "astuce", ico_tip),
    (0xE914, "arrivee", ico_join),
    (0xE915, "depart", ico_quit),
]
RULE = 0xE920


def badge(text: str, icon_fn, colors) -> Image.Image:
    """Pastille dessinée à 1× puis doublée ; l'icône (16 px) est posée par-dessus à 2×."""
    fill, light, dark, ink = colors
    tw = H.text_width(text)
    icon_w = 8
    w = 3 + icon_w + 2 + tw + 4
    small = Image.new("RGBA", (w, BADGE_H), (0, 0, 0, 0))
    H.bevel(small, 0, 0, w - 1, BADGE_H - 1, fill, light, dark, edge=I.NIGHT0)
    px = small.load()
    for (x, y) in ((0, 0), (w - 1, 0), (0, BADGE_H - 1), (w - 1, BADGE_H - 1)):
        px[x, y] = (0, 0, 0, 0)
    H.draw_text(small, text, 3 + icon_w + 2, 3, ink)
    big = small.resize((w * 2, BADGE_H * 2), Image.NEAREST)
    big.alpha_composite(H.small_icon(icon_fn, 16), (4, 4))
    return big


def rule() -> Image.Image:
    """Filet doré : traits qui s'effacent vers les bords, losange étoilé au centre, deux étoiles."""
    W, Hh = RULE_W, RULE_H          # à 1× : le vérificateur refuse les glyphes de plus de 256 px
    img = Image.new("RGBA", (W, Hh), (0, 0, 0, 0))
    px = img.load()
    mid_y = Hh // 2
    gold = [H.hexrgb(I.GOLD1), H.hexrgb(I.GOLD2), H.hexrgb(I.GOLD3)]
    cx = W // 2
    for x in range(W):
        d = abs(x - cx) / cx                 # 0 au centre, 1 au bord
        if d < 0.08:
            continue
        a = int(255 * max(0.0, 1 - d) ** 0.6)
        if a <= 8:
            continue
        col = gold[2] if d < 0.35 else gold[1] if d < 0.7 else gold[0]
        px[x, mid_y] = col + (a,)
    c = I.Canvas(7)
    c.star(3.5, 3.5, 3.5, 1, I.GOLD2)
    c.star(3.5, 3.5, 2, 0.7, I.GOLD3)
    img.alpha_composite(c.reduce(outline=None), (cx - 3, mid_y - 3))
    for sx in (int(W * 0.25), int(W * 0.75)):
        px[sx, mid_y - 1] = H.hexrgb(I.GOLD3) + (255,)
        px[sx, mid_y + 1] = H.hexrgb(I.GOLD3) + (255,)
        px[sx - 1, mid_y] = H.hexrgb(I.WHITE) + (255,)
        px[sx + 1, mid_y] = H.hexrgb(I.WHITE) + (255,)
        px[sx, mid_y] = H.hexrgb(I.WHITE) + (255,)
    return img


def build(pack: Path, previews: Path | None = None) -> list[str]:
    tex = pack / "assets" / NS / "textures" / "font" / "chat"
    tex.mkdir(parents=True, exist_ok=True)
    providers = []
    images = []

    def add(name, img, ch, height, ascent):
        img.save(tex / f"{name}.png")
        providers.append({"type": "bitmap", "file": f"{NS}:font/chat/{name}.png",
                          "height": height, "ascent": ascent, "chars": [chr(ch)]})
        images.append((img, height))

    for ch, name, text, fn, colors in BADGES:
        add(f"pastille_{name}", badge(text, fn, colors), ch, BADGE_H, BADGE_ASCENT)
    for ch, name, fn in SEALS:
        add(f"sceau_{name}", H.small_icon(fn, 16), ch, SEAL_H, SEAL_ASCENT)
    add("filet", rule(), RULE, RULE_H, RULE_ASCENT)
    write_json(pack / "assets" / NS / "font" / "chat.json", {"providers": providers})

    if previews:
        previews.mkdir(parents=True, exist_ok=True)
        # planche : chaque glyphe à l'échelle du chat (taille d'affichage) ×4, sur fond de chat sombre
        scaled = []
        for img, height in images:
            k = height * 4 / img.height
            scaled.append(img.resize((max(1, round(img.width * k)), height * 4), Image.NEAREST))
        W = max(i.width for i in scaled) + 32
        Ht = sum(i.height + 12 for i in scaled) + 20
        sheet = Image.new("RGBA", (W, Ht), (24, 24, 28, 255))
        y = 10
        for i in scaled:
            sheet.alpha_composite(i, (16, y))
            y += i.height + 12
        sheet.save(previews / "planche.png")
    return [f"police {NS}:chat ({len(BADGES)} pastilles, {len(SEALS)} sceaux, filet)"]


if __name__ == "__main__":
    pack = ROOT / "resourcepack"
    print(", ".join(build(pack, pack / "apercus" / "chat")))
