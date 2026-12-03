#!/usr/bin/env python3
"""
Modèles 3D des objets de la hotbar du lobby (session « menus du lobby », 2026-11-21).

  lobby/team_flag : « Rejoindre une équipe ». Hampe de bois cerclée d'or, vif d'or ailé au
                    sommet, étendard mi-rouge (attaquants, épée d'argent) mi-bleu (défenseurs,
                    bouclier d'or), séparés par un galon doré, queue d'aronde.
  lobby/settings  : « Paramètres de la partie » (hôte). Grand engrenage de laiton posé debout,
                    moyeu de nuit étoilée et cristal bleu, baguette passée en travers.
  lobby/rules_book : « Règles du jeu » (lobby et partie). Grimoire debout relié de cuir bordeaux,
                    dos à nerfs dorés, coins et fermoir d'or, tranche de parchemin, signet rouge,
                    écusson mi-rouge mi-bleu (attaquants / défenseurs) et étoile d'or sur le plat.

Même chaîne que gen_models.py : cubes + matériaux (models.PALETTE) -> blockbench/<id>.bbmodel
(écrit une fois, il fait foi ensuite : retouche dans Blockbench), puis modèle Java + texture.
Utilisation seule : python lobby_models.py [--reset]  (aperçus dans resourcepack/apercus/lobby/)
"""
from __future__ import annotations

import sys
from pathlib import Path

import gen_models
import modelkit as mk
import models as sm

box = sm.box

sm.PALETTE.update({
    "flag_red": ("#c8402a", "cloth"), "flag_red_dark": ("#6e1a12", "cloth"),
    "brass": ("#c9973a", "metal"), "brass_dark": ("#7a5418", "metal"),
    "snitch": ("#ffd75a", "metal"), "wing": ("#f4f8ff", "cloth"),
    "cover": ("#6e1f24", "leather"), "cover_dark": ("#3e1014", "leather"),
    "pages": ("#efe0b8", "bone"),
})


def spin(f, t, mat, angle, center, name):
    """Cube tourné de `angle` degrés autour de l'axe z passant par `center` (angle quelconque,
    multiple de 22,5) : les quarts de tour sont appliqués aux coordonnées, le reste en rotation."""
    q = round(angle / 90)
    rest = angle - 90 * q
    cx, cy = center
    (x0, y0, z0), (x1, y1, z1) = f, t
    pts = [(x0, y0), (x1, y0), (x0, y1), (x1, y1)]
    for _ in range(q % 4):
        pts = [(cx - (y - cy), cy + (x - cx)) for x, y in pts]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    rot = ("z", rest, [cx, cy, (z0 + z1) / 2]) if rest else None
    return box((min(xs), min(ys), z0), (max(xs), max(ys), z1), mat, rot=rot, name=name)


def team_flag_cubes() -> list[dict]:
    """Même gabarit que le drapeau de l'île (models.flag_cubes) : 2 blocs de haut, étoffe côté +z."""
    zf, zb = 10.4, 11.2
    c = [
        box((7.2, 0, 8.6), (8.8, 29, 10.2), "wood_dark", name="hampe"),
        box((6.8, 0, 8.2), (9.2, 1.4, 10.6), "gold_dark", name="pied"),
        box((6.9, 6, 8.3), (9.1, 7, 10.5), "gold", name="bague_basse"),
        box((0.6, 28.4, 8.6), (15.4, 29.4, 9.6), "wood", name="traverse"),
        box((0.0, 28.2, 8.4), (1.0, 29.6, 9.8), "gold", name="embout_g"),
        box((15.0, 28.2, 8.4), (16.0, 29.6, 9.8), "gold", name="embout_d"),
        box((6.9, 29, 8.3), (9.1, 29.8, 10.5), "gold", name="collier"),
        # vif d'or ailé au sommet
        box((7.0, 29.8, 8.4), (9.0, 31.8, 10.4), "snitch", name="vif"),
        box((3.6, 30.6, 9.1), (7.0, 31.6, 9.7), "wing", rot=("z", 22.5, [7, 31, 9.4]), name="aile_g"),
        box((9.0, 30.6, 9.1), (12.4, 31.6, 9.7), "wing", rot=("z", -22.5, [9, 31, 9.4]), name="aile_d"),
        # étendard : moitié rouge (gauche) / moitié bleue (droite)
        box((1.6, 12.5, zf), (7.6, 28.4, zb), "flag_red", name="etoffe_rouge"),
        box((8.4, 12.5, zf), (14.4, 28.4, zb), "flag_blue", name="etoffe_bleue"),
        box((7.6, 9.5, zf - 0.15), (8.4, 28.4, zb + 0.15), "gold", name="galon"),
        box((1.6, 7.0, zf), (6.0, 12.5, zb), "flag_red", name="queue_g"),
        box((10.0, 7.0, zf), (14.4, 12.5, zb), "flag_blue", name="queue_d"),
        box((6.0, 10.0, zf), (7.6, 12.5, zb), "flag_red", name="encoche_g"),
        box((8.4, 10.0, zf), (10.0, 12.5, zb), "flag_blue", name="encoche_d"),
        box((1.2, 26.6, zf - 0.2), (7.6, 28.4, zb + 0.2), "flag_red_dark", name="lisere_rouge"),
        box((8.4, 26.6, zf - 0.2), (14.8, 28.4, zb + 0.2), "flag_blue_dark", name="lisere_bleu"),
        box((1.2, 7.0, zf - 0.2), (2.0, 26.6, zb + 0.2), "flag_red_dark", name="bord_rouge"),
        box((14.0, 7.0, zf - 0.2), (14.8, 26.6, zb + 0.2), "flag_blue_dark", name="bord_bleu"),
        # épée d'argent (attaquants)
        box((4.2, 15.5, zf - 0.45), (5.0, 23.5, zb + 0.45), "silver", name="lame"),
        box((2.9, 15.2, zf - 0.55), (6.3, 15.9, zb + 0.55), "gold", name="garde"),
        box((4.2, 13.4, zf - 0.5), (5.0, 15.2, zb + 0.5), "leather", name="fusee"),
        box((4.0, 12.8, zf - 0.55), (5.2, 13.4, zb + 0.55), "gold", name="pommeau"),
        # bouclier d'or (défenseurs)
        box((9.6, 16.0, zf - 0.45), (13.2, 22.0, zb + 0.45), "gold", name="bouclier"),
        box((10.2, 14.6, zf - 0.45), (12.6, 16.0, zb + 0.45), "gold", name="pointe"),
        box((10.4, 16.6, zf - 0.6), (12.4, 21.4, zb + 0.6), "flag_blue_dark", name="ecu"),
        box((11.1, 17.2, zf - 0.75), (11.7, 20.8, zb + 0.75), "flag_white", name="croix_v"),
        box((10.6, 19.0, zf - 0.75), (12.2, 19.6, zb + 0.75), "flag_white", name="croix_h"),
    ]
    return c


def settings_cubes() -> list[dict]:
    """
    Engrenage de laiton debout (plan xy, épaisseur selon z), comme une icône plate épaissie :
    couronne de 8 segments, 8 dents, disque sombre, moyeu à cristal, baguette en travers.
    Aucune face de deux cubes dans le même plan (sinon le client les fait clignoter, « z-fighting ») :
    chaque cube qui en chevauche un autre a sa propre profondeur.
    """
    cx, cy, z0, z1 = 8.0, 8.0, 6.8, 9.2
    c = []
    for k in range(8):                     # couronne : segments pairs et impairs à des profondeurs différentes
        e = 0.08 if k % 2 else 0.0
        c.append(spin((cx - 2.9, cy + 4.0, z0 - e), (cx + 2.9, cy + 6.0, z1 + e), "brass", k * 45, (cx, cy),
                      f"couronne_{k}"))
    for k in range(8):                     # dents (ne se touchent pas entre elles)
        c.append(spin((cx - 1.3, cy + 5.9, z0 + 0.25), (cx + 1.3, cy + 7.7, z1 - 0.25), "brass_dark",
                      k * 45 + 22.5, (cx, cy), f"dent_{k}"))
    # disque : un carré et un carré tourné de 45°, à deux profondeurs
    c.append(box((cx - 4.3, cy - 4.3, z0 + 0.6), (cx + 4.3, cy + 4.3, z1 - 0.6), "brass_dark", name="disque"))
    c.append(box((cx - 4.3, cy - 4.3, z0 + 0.65), (cx + 4.3, cy + 4.3, z1 - 0.65), "brass_dark",
                 rot=("z", 45, [cx, cy, 8]), name="disque_45"))
    # moyeu, nuit étoilée, cristal : chacun dépasse le précédent
    c.append(box((cx - 2.4, cy - 2.4, z0 - 0.3), (cx + 2.4, cy + 2.4, z1 + 0.3), "gold", name="moyeu"))
    c.append(box((cx - 1.7, cy - 1.7, z0 - 0.5), (cx + 1.7, cy + 1.7, z1 + 0.5), "night", name="nuit"))
    c.append(box((cx - 0.9, cy - 0.9, z0 - 0.7), (cx + 0.9, cy + 0.9, z1 + 0.7), "core_blue",
                 rot=("z", 45, [cx, cy, 8]), name="cristal"))
    # baguette en travers, devant l'engrenage
    zw0, zw1 = z1 + 0.9, z1 + 1.9
    c.append(box((cx - 0.5, cy - 8.4, zw0), (cx + 0.5, cy + 6.5, zw1), "wood", rot=("z", -45, [cx, cy, 10]),
                 name="baguette"))
    c.append(box((cx - 0.7, cy - 8.6, zw0 - 0.2), (cx + 0.7, cy - 5.0, zw1 + 0.2), "wood_dark",
                 rot=("z", -45, [cx, cy, 10]), name="manche"))
    c.append(box((cx - 0.6, cy + 6.5, zw0 + 0.05), (cx + 0.6, cy + 7.7, zw1 - 0.05), "core_white",
                 rot=("z", -45, [cx, cy, 10]), name="pointe"))
    return c


def rules_book_cubes() -> list[dict]:
    """
    Grimoire debout (plan xy, épaisseur selon z, plat avant côté +z), comme l'engrenage : aucune face de deux
    cubes dans le même plan (chaque pièce qui en chevauche une autre dépasse d'un peu).
    """
    zb0, zb1 = 5.6, 6.4          # plat arrière
    zf0, zf1 = 9.6, 10.4         # plat avant
    x0, x1, y0, y1 = 3.4, 13.4, 0.6, 15.4
    c = [
        box((x0, y0, zb0), (x1, y1, zb1), "cover", name="plat_arriere"),
        box((x0, y0, zf0), (x1, y1, zf1), "cover", name="plat_avant"),
        box((x0 - 0.9, y0 - 0.05, zb0 - 0.05), (x0 + 0.3, y1 + 0.05, zf1 + 0.05), "cover_dark", name="dos"),
        box((x0 + 0.1, y0 + 0.5, zb1 - 0.05), (x1 - 0.5, y1 - 0.5, zf0 + 0.05), "pages", name="pages"),
    ]
    for k, y in enumerate((3.0, 7.2, 11.4)):    # nerfs dorés du dos
        c.append(box((x0 - 1.1, y, zb0 - 0.2), (x0 + 0.2, y + 0.9, zf1 + 0.2), "gold", name=f"nerf_{k}"))
    # coins d'or du plat avant (dépassent du cuir)
    for name, (cx0, cy0) in {"coin_bg": (x0 + 0.2, y0 - 0.15), "coin_hg": (x0 + 0.2, y1 - 1.55),
                             "coin_bd": (x1 - 1.55, y0 - 0.15), "coin_hd": (x1 - 1.55, y1 - 1.55)}.items():
        c.append(box((cx0, cy0, zf0 + 0.1), (cx0 + 1.7, cy0 + 1.7, zf1 + 0.25), "gold_dark", name=name))
    # fermoir sur la tranche
    c.append(box((x1 - 0.8, 7.0, zb0 - 0.15), (x1 + 0.45, 9.0, zf1 + 0.15), "gold", name="fermoir"))
    c.append(box((x1 - 1.6, 7.4, zf1 + 0.1), (x1 - 0.6, 8.6, zf1 + 0.45), "gold_dark", name="agrafe"))
    # signet qui pend sous les pages
    c.append(box((9.0, -1.8, 7.7), (9.9, y0 + 1.0, 8.3), "flag_red", name="signet"))
    # écusson du plat : cadre d'or, moitié rouge (attaquants) / moitié bleue (défenseurs), étoile d'or
    ex0, ex1, ey0, ey1 = 5.6, 11.6, 4.6, 12.2
    c.append(box((ex0, ey0, zf1 - 0.1), (ex1, ey1, zf1 + 0.3), "gold", name="ecusson_cadre"))
    c.append(box((ex0 + 1.4, ey0 - 1.2, zf1 - 0.1), (ex1 - 1.4, ey0 + 0.1, zf1 + 0.28), "gold", name="ecusson_pointe"))
    c.append(box((ex0 + 0.6, ey0 + 0.6, zf1 + 0.2), (8.6, ey1 - 0.6, zf1 + 0.45), "flag_red", name="ecu_rouge"))
    c.append(box((8.6, ey0 + 0.6, zf1 + 0.2), (ex1 - 0.6, ey1 - 0.6, zf1 + 0.45), "flag_blue", name="ecu_bleu"))
    c.append(box((7.9, 7.7, zf1 + 0.35), (9.3, 9.1, zf1 + 0.7), "core_gold", rot=("z", 45, [8.6, 8.4, 11]),
                 name="etoile"))
    c.append(box((8.2, 6.7, zf1 + 0.4), (9.0, 10.1, zf1 + 0.65), "gold", name="etoile_v"))
    c.append(box((7.0, 8.0, zf1 + 0.4), (10.2, 8.8, zf1 + 0.65), "gold", name="etoile_h"))
    return c


# Positions d'affichage. La main gauche n'est pas donnée : le client la déduit de la droite
# en miroir (comme pour les objets vanilla).
FLAT_ITEM_DISPLAY = {          # engrenage : tenu comme un objet plat vanilla (item/generated), en relief
    "gui": {"rotation": [15, -25, 0], "translation": [0, 0, 0], "scale": [0.95, 0.95, 0.95]},
    "ground": {"rotation": [0, 0, 0], "translation": [0, 2, 0], "scale": [0.5, 0.5, 0.5]},
    "head": {"rotation": [0, 180, 0], "translation": [0, 13, 7], "scale": [1, 1, 1]},
    "fixed": {"rotation": [0, 180, 0], "translation": [0, 0, 0], "scale": [1, 1, 1]},
    "thirdperson_righthand": {"rotation": [0, 0, 0], "translation": [0, 3, 1], "scale": [0.55, 0.55, 0.55]},
    "firstperson_righthand": {"rotation": [0, -90, 25], "translation": [1.13, 3.2, 1.13], "scale": [0.68, 0.68, 0.68]},
}


def banner_display(flag_display: dict | None) -> dict:
    """
    Drapeau d'équipe porté comme un étendard : hampe droite serrée dans le poing (point de
    prise (8, 6, 9.4) du modèle ramené sur la main, comme le bas d'un objet vanilla tenu),
    étoffe tournée vers l'avant et l'arrière pour être vue par les autres joueurs, 1,2 bloc de haut.
    Inventaire, sol et 1re personne : ceux du drapeau de l'île (réglés dans Blockbench).
    """
    s = 0.6
    grip = (8 - 8, 6 - 8, 9.4 - 8)                  # point de prise par rapport au centre du modèle
    # rotation de 90° autour de y : (x, z) -> (z, -x)
    rx, ry, rz = grip[2] * s, grip[1] * s, -grip[0] * s
    d = dict(flag_display or {})
    for k in ("thirdperson_lefthand", "firstperson_lefthand"):
        d.pop(k, None)
    d["thirdperson_righthand"] = {"rotation": [0, 90, 0],
                                  "translation": [round(-rx, 3), round(-ry, 3), round(-rz, 3)],
                                  "scale": [s, s, s]}
    return d


MODELS = {
    "lobby/team_flag": {"kind": "object", "cubes": team_flag_cubes()},
    # Sans animation : retirée à la demande de l'utilisateur (le clignotement gênait), texture fixe
    "lobby/settings": {"kind": "object", "cubes": settings_cubes(), "density": 6, "pulse": False},
    "lobby/rules_book": {"kind": "object", "cubes": rules_book_cubes(), "density": 6, "pulse": False},
}


def _flag_display() -> dict | None:
    """Positions en main du drapeau de l'île, retouchées dans Blockbench (même gabarit de 2 blocs)."""
    try:
        return mk.load_bbmodel(mk.bb_path("flag"))["display"]
    except Exception:
        return None


def build(pack: Path, previews: Path | None = None, reset: bool = False) -> list[str]:
    saved = dict(sm.MODELS)
    try:
        sm.MODELS.clear()
        sm.MODELS.update(MODELS)
        for mid, spec in MODELS.items():
            bb = mk.bb_path(mid)
            if reset or not bb.exists():
                if mid == "lobby/team_flag":
                    display = banner_display(_flag_display())
                else:
                    display = FLAT_ITEM_DISPLAY
                mk.write_bbmodel(mid, spec, display)
        return gen_models.build(pack, previews)
    finally:
        sm.MODELS.clear()
        sm.MODELS.update(saved)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[2]
    done = build(root / "resourcepack", root / "resourcepack" / "apercus", "--reset" in sys.argv)
    # Définitions d'objets (build_pack.py les écrit aussi) : utile quand ce module est lancé seul
    import json
    for mid in done:
        item_def = root / "resourcepack" / "assets" / "skydefender" / "items" / f"{mid}.json"
        item_def.parent.mkdir(parents=True, exist_ok=True)
        item_def.write_text(json.dumps({"model": {"type": "minecraft:model", "model": f"skydefender:item/{mid}"}},
                                       indent=2) + "\n", encoding="utf-8")
    print("modèles :", ", ".join(done))
