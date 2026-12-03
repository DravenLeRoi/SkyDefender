"""
Modèles 3D SkyDefender (forme initiale des .bbmodel de blockbench/).

Chaque cube porte un MATÉRIAU (PALETTE) : paint.py peint pour chaque modèle une texture propre,
face par face, selon le motif du matériau (veinures du bois, reflets du métal, facettes du
cristal, lueur...). Les .bbmodel sont écrits une seule fois (texture incluse) ; ils font foi
ensuite et se retouchent dans Blockbench (supprimer le .bbmodel pour repartir de ce fichier).

Repères : 1 unité = 1 pixel de modèle (16 = un bloc), limites Java -16..32. Les baguettes sont
VERTICALES (manche selon y, pommeau vers y≈0) ; x et z centrés sur 8.
Couleurs tirées de tools/pixelart/palettes/skydefender.hex.
"""
from __future__ import annotations

import math

# matériau -> (couleur de base, motif)
PALETTE = {
    # bois de baguette
    "wood": ("#74462a", "wood"), "wood_dark": ("#5a3622", "wood"), "wood_light": ("#a5703e", "wood"),
    "wood_pale": ("#d9a866", "wood"), "wood_black": ("#2a1810", "wood"),
    # métaux
    "gold": ("#e0b040", "metal"), "gold_dark": ("#a8741c", "metal"),
    "silver": ("#c3c5c8", "metal"), "silver_dark": ("#8a8d93", "metal"),
    # cuir, os, pierre
    "leather": ("#74462a", "leather"), "bone": ("#f3dca6", "bone"),
    # cœurs lumineux (pointe de la baguette quand un sort est prêt)
    "core_blue": ("#b4d4ff", "glow"), "core_white": ("#f4f8ff", "glow"),
    "core_gold": ("#fff0a0", "glow"), "core_violet": ("#b97cf0", "glow"),
    # cristaux
    "crystal_blue": ("#6d93dc", "crystal"), "crystal_violet": ("#6a2fa0", "crystal"),
    "ice": ("#a8ecff", "crystal"), "ice_deep": ("#3fa6d6", "crystal"), "ice_glow": ("#f4f8ff", "glow"),
    # effets des sorts
    "fire": ("#f2702a", "glow"), "fire_core": ("#ffc94a", "glow"), "fire_white": ("#fff0a0", "glow"),
    "ember": ("#b5301a", "glow"),
    "bone_green": ("#7cf58a", "bone"), "bone_green_dark": ("#1f8a3e", "bone"), "soul_green": ("#c8ffd0", "glow"),
    "socket": ("#0d2e17", "flat"),
    "void": ("#2a0f3e", "stone"), "void_light": ("#6a2fa0", "stone"), "shadow_glow": ("#b97cf0", "glow"),
    "night": ("#171b45", "flat"), "night_light": ("#3d55a8", "metal"),
    # drapeau des défenseurs
    "bolt_core": ("#f4f8ff", "glow"), "bolt": ("#a8ecff", "glow"), "bolt_edge": ("#6d93dc", "glow"),
    "light_core": ("#fff0a0", "glow"), "light_white": ("#f4f8ff", "glow"),
    "mark": ("#f2702a", "glow"), "mark_dark": ("#b5301a", "glow"),
    "swap_blue": ("#6d93dc", "glow"), "swap_orange": ("#f2702a", "glow"),
    "feather": ("#f4f8ff", "cloth"), "feather_tip": ("#a8ecff", "cloth"), "feather_root": ("#3fa6d6", "cloth"),
    "flag_blue": ("#3fa6d6", "cloth"), "flag_blue_dark": ("#13506e", "cloth"), "flag_white": ("#f4f8ff", "cloth"),
}


def box(f, t, mat, rot=None, name=None, faces=None):
    """Cube de f=(x,y,z) à t=(x,y,z). rot = (axe, angle, origine)."""
    c = {"from": list(f), "to": list(t), "mat": mat, "rot": rot, "name": name or mat}
    if faces:
        c["faces"] = faces
    return c


def col(y0, y1, r, mat, name=None, cx=8.0, cz=8.0):
    """Tronçon vertical de section carrée (demi-largeur r), centré sur (cx, cz)."""
    return box((cx - r, y0, cz - r), (cx + r, y1, cz + r), mat, name=name)


def wand_cubes(core: str | None) -> list[dict]:
    """
    Baguette de sorcier : pommeau sculpté, poignée sombre cerclée d'or, fût qui s'affine,
    nœuds du bois, pointe claire. `core` = matériau lumineux de la pointe (None : éteinte).
    """
    c = [
        # pommeau
        col(-0.6, 0.4, 0.75, "gold_dark", "pommeau_bout"),
        col(0.4, 1.6, 1.15, "wood_black", "pommeau"),
        col(1.6, 2.1, 1.25, "gold", "bague_basse"),
        # poignée sculptée : trois renflements
        col(2.1, 3.6, 1.0, "wood_dark", "poignee_1"),
        col(3.6, 4.1, 0.85, "wood_black", "gorge_1"),
        col(4.1, 5.6, 1.0, "wood_dark", "poignee_2"),
        col(5.6, 6.1, 0.85, "wood_black", "gorge_2"),
        col(6.1, 7.4, 0.95, "wood_dark", "poignee_3"),
        col(7.4, 8.0, 1.1, "gold", "bague_haute"),
        # fût
        col(8.0, 12.5, 0.75, "wood", "fut_bas"),
        col(12.5, 17.0, 0.6, "wood", "fut_milieu"),
        col(16.6, 17.2, 0.68, "gold_dark", "bague_fut"),
        col(17.2, 20.5, 0.45, "wood_light", "fut_haut"),
        # nœuds du bois (petites excroissances)
        box((8.6, 10.2, 7.6), (9.2, 11.0, 8.4), "wood_dark", name="noeud_1"),
        box((6.95, 14.4, 7.7), (7.45, 15.1, 8.3), "wood_dark", name="noeud_2"),
        # pointe
        col(20.5, 21.4, 0.35, "wood_pale", "pointe"),
    ]
    if core:
        c.append(col(21.2, 22.6, 0.5, core, "coeur"))
    return c


def octagon_frame(mat_bar: str, mat_gem: str, mat_corner: str) -> list[dict]:
    """
    Cadre octogonal du menu radial autour d'une icône plate (item/generated : 0..16, z 7.5..8.5).
    Barres sur les axes + barres tournées de 45° autour de z, gemmes aux points cardinaux.
    """
    c = []
    half = 4.3            # demi-longueur d'un côté (un peu plus que l'octogone exact : joints fermés)
    a0, a1 = 8.2, 9.9     # distance au centre du bord intérieur / extérieur
    z0, z1 = 6.6, 9.4
    sides = {
        "haut": ((8 - half, 8 + a0, z0), (8 + half, 8 + a1, z1)),
        "bas": ((8 - half, 8 - a1, z0), (8 + half, 8 - a0, z1)),
        "gauche": ((8 - a1, 8 - half, z0), (8 - a0, 8 + half, z1)),
        "droite": ((8 + a0, 8 - half, z0), (8 + a1, 8 + half, z1)),
    }
    for name, (f, t) in sides.items():
        c.append(box(f, t, mat_bar, name=f"barre_{name}"))
    for name in ("haut", "bas"):
        f, t = sides[name]
        c.append(box(f, t, mat_corner, rot=("z", 45, [8, 8, 8]), name=f"diag_{name}_1"))
        c.append(box(f, t, mat_corner, rot=("z", -45, [8, 8, 8]), name=f"diag_{name}_2"))
    g = 1.15
    for (x, y) in ((8, 8 + (a0 + a1) / 2), (8, 8 - (a0 + a1) / 2), (8 - (a0 + a1) / 2, 8), (8 + (a0 + a1) / 2, 8)):
        c.append(box((x - g, y - g, z1 - 0.2), (x + g, y + g, z1 + 0.9), mat_gem, name="gemme"))
    return c


def fireball_cubes() -> list[dict]:
    """Boule du Phénix : cœur blanc-or, couches de feu en croix (sphère en voxels), langues de flamme."""
    c = [
        box((5, 5, 5), (11, 11, 11), "fire_white", name="coeur"),
        box((4, 5.5, 5.5), (12, 10.5, 10.5), "fire_core", name="couche_x"),
        box((5.5, 4, 5.5), (10.5, 12, 10.5), "fire_core", name="couche_y"),
        box((5.5, 5.5, 4), (10.5, 10.5, 12), "fire_core", name="couche_z"),
        box((3, 6, 6), (13, 10, 10), "fire", name="flamme_x"),
        box((6, 3, 6), (10, 13, 10), "fire", name="flamme_y"),
        box((6, 6, 3), (10, 10, 13), "fire", name="flamme_z"),
        # traînée vers l'arrière (+z) : le plugin oriente l'ItemDisplay dans le sens du vol
        box((6.5, 6.5, 13), (9.5, 9.5, 17), "fire", name="trainee_1"),
        box((7, 7.5, 17), (9, 9.5, 21), "ember", name="trainee_2"),
        box((7.5, 9, 13.5), (9, 11.5, 16), "fire_core", name="langue_1"),
        box((6, 5.5, 14), (7.5, 7.5, 18.5), "ember", name="langue_2"),
    ]
    return c


def skull_cubes() -> list[dict]:
    """Crâne d'Avada Kedavra : os vert, orbites lumineuses, mâchoire et dents (face +z)."""
    return [
        box((4, 5, 4), (12, 13, 12), "bone_green", name="crane"),
        box((4.6, 13, 4.6), (11.4, 13.8, 11.4), "bone_green", name="dome"),
        box((5, 2.6, 5), (11, 5, 11.6), "bone_green_dark", name="machoire"),
        box((5.2, 8.4, 11.8), (7.4, 10.6, 12.4), "soul_green", name="oeil_gauche"),
        box((8.6, 8.4, 11.8), (10.8, 10.6, 12.4), "soul_green", name="oeil_droit"),
        box((7.4, 6.4, 11.8), (8.6, 7.8, 12.3), "socket", name="nez"),
        box((5.6, 4.6, 11.6), (6.8, 5.8, 12.1), "bone_green", name="dent_1"),
        box((7.4, 4.6, 11.6), (8.6, 5.8, 12.1), "bone_green", name="dent_2"),
        box((9.2, 4.6, 11.6), (10.4, 5.8, 12.1), "bone_green", name="dent_3"),
        box((3.4, 7, 6), (4, 11, 10), "bone_green_dark", name="tempe_g"),
        box((12, 7, 6), (12.6, 11, 10), "bone_green_dark", name="tempe_d"),
    ]


def portal_frame_cubes() -> list[dict]:
    """Cadre ovale du portail d'Umbra Porta (plan x-y, épaisseur selon z), en marches d'ellipse."""
    c = []
    cx, cy, rx, ry = 8.0, 14.0, 9.0, 15.0
    step = 2.0
    y = cy - ry
    i = 0
    while y < cy + ry - 1e-6:
        y1 = min(cy + ry, y + step)
        ym = (y + y1) / 2 - cy
        half = rx * math.sqrt(max(0.0, 1 - (ym / ry) ** 2))
        w = 2.6 if abs(ym) < ry * 0.8 else 3.6      # plus épais en haut et en bas : l'ovale reste fermé
        mat = "void_light" if i % 3 == 0 else "void"
        c.append(box((cx - half - 1.2, y, 7), (cx - half + w - 1.2, y1, 9), mat, name=f"bord_g_{i}"))
        c.append(box((cx + half - w + 1.2, y, 7), (cx + half + 1.2, y1, 9), mat, name=f"bord_d_{i}"))
        c.append(box((cx - half + w - 1.4, y, 7.6), (cx - half + w - 0.6, y1, 8.4), "shadow_glow", name=f"lueur_g_{i}"))
        c.append(box((cx + half - w + 0.6, y, 7.6), (cx + half - w + 1.4, y1, 8.4), "shadow_glow", name=f"lueur_d_{i}"))
        y = y1
        i += 1
    c.append(box((cx - 3, cy - ry - 1.2, 7), (cx + 3, cy - ry + 0.8, 9), "void", name="base"))
    c.append(box((cx - 3, cy + ry - 0.8, 7), (cx + 3, cy + ry + 1.2, 9), "void", name="sommet"))
    return c


def ice_spike_cubes() -> list[dict]:
    """Pics de glace d'Imobulus : grappe de prismes inclinés, pointes lumineuses."""
    return [
        box((6, 0, 6), (10, 20, 10), "ice", name="pic_central"),
        box((7, 20, 7), (9, 23, 9), "ice_glow", name="pointe_centrale"),
        box((2, 0, 7), (5, 12, 10), "ice_deep", rot=("z", 22.5, [3.5, 0, 8.5]), name="pic_gauche"),
        box((11, 0, 6), (14, 14, 9), "ice", rot=("z", -22.5, [12.5, 0, 7.5]), name="pic_droit"),
        box((7, 0, 11), (10, 10, 14), "ice_deep", rot=("x", 22.5, [8.5, 0, 12.5]), name="pic_avant"),
        box((6.5, 0, 2), (9.5, 11, 5), "ice", rot=("x", -22.5, [8, 0, 3.5]), name="pic_arriere"),
        box((3, 0, 3), (13, 1.5, 13), "ice_deep", name="socle"),
    ]


def segment(top, length, angle, width, depth, mat, name, z=8.0):
    """
    Trait droit qui part du point `top` (x, y) vers le bas, penché de `angle` degrés autour de z
    (angles permis : 0, ±22.5, ±45). Retourne (cube, point du bas).
    """
    x, y = top
    c = box((x - width / 2, y - length, z - depth / 2), (x + width / 2, y, z + depth / 2), mat,
            rot=("z", angle, [x, y, z]) if angle else None, name=name)
    a = math.radians(angle)
    return c, (x + length * math.sin(a), y - length * math.cos(a))


def lightning_cubes() -> list[dict]:
    """
    Éclair de Fulgur : zigzag vertical du ciel (y = 32) au sol (y = 0), cœur blanc dans une gaine
    bleue, deux ramifications. Le plugin l'étire en hauteur (échelle y) entre le nuage et la cible.
    """
    c = []
    path = [(22.5, 6.0), (-45, 5.2), (22.5, 6.2), (-22.5, 5.4), (45, 4.6), (-22.5, 6.3)]
    p = (6.5, 32.0)
    for i, (ang, ln) in enumerate(path):
        core, end = segment(p, ln + 0.4, ang, 0.9, 0.9, "bolt_core", f"coeur_{i}")
        sheath, _ = segment(p, ln + 0.4, ang, 2.0, 2.0, "bolt", f"gaine_{i}")
        c += [core, sheath]
        if i in (1, 3):
            br, _ = segment(p, 4.5, 45 if ang < 0 else -22.5, 1.0, 1.0, "bolt_edge", f"branche_{i}")
            c.append(br)
        p = end
    return c


def light_orb_cubes() -> list[dict]:
    """Lumos : orbe de lumière (cœur blanc, couches dorées), rayons en croix et en diagonale."""
    c = [
        box((6.5, 6.5, 6.5), (9.5, 9.5, 9.5), "light_white", name="coeur"),
        box((5.5, 7, 7), (10.5, 9, 9), "light_core", name="couche_x"),
        box((7, 5.5, 7), (9, 10.5, 9), "light_core", name="couche_y"),
        box((7, 7, 5.5), (9, 9, 10.5), "light_core", name="couche_z"),
    ]
    for ang, name in ((0, "rayon_v"), (45, "rayon_d1"), (-45, "rayon_d2")):
        c.append(box((7.6, 1, 7.6), (8.4, 15, 8.4), "light_white", rot=("z", ang, [8, 8, 8]) if ang else None, name=name))
    c.append(box((1, 7.6, 7.6), (15, 8.4, 8.4), "light_white", name="rayon_h"))
    c.append(box((7.6, 7.6, 1), (8.4, 8.4, 15), "light_core", name="rayon_z"))
    return c


def target_mark_cubes() -> list[dict]:
    """Apparition : marque de cible (octogone orange, quatre pointes vers le centre), face à +z."""
    c = octagon_frame("mark_dark", "light_core", "mark")
    spikes = [((7.2, 13.4, 7.6), (8.8, 16.8, 8.4)), ((7.2, -0.8, 7.6), (8.8, 2.6, 8.4)),
              ((-0.8, 7.2, 7.6), (2.6, 8.8, 8.4)), ((13.4, 7.2, 7.6), (16.8, 8.8, 8.4))]
    for i, (f, t) in enumerate(spikes):
        c.append(box(f, t, "mark", name=f"pointe_{i}"))
    c.append(box((6.8, 6.8, 7.6), (9.2, 9.2, 8.4), "light_core", rot=("z", 45, [8, 8, 8]), name="centre"))
    return c


def wings_cubes() -> list[dict]:
    """Celeritas : paire d'ailes (plumes blanches, pointes bleues), à poser aux talons ou dans le dos."""
    c = [box((7, 6.5, 7.4), (9, 9.5, 8.6), "feather_root", name="attache")]
    feathers = [(45, 8.0, 2.4), (22.5, 10.5, 2.2), (0, 11.5, 2.0), (-22.5, 8.0, 1.8)]   # éventail vers le haut
    for side, sign in (("droite", 1), ("gauche", -1)):
        for i, (ang, ln, w) in enumerate(feathers):
            x0 = 9 if sign > 0 else 7
            f = (x0, 8.4 - w, 7.7) if sign > 0 else (x0 - ln, 8.4 - w, 7.7)
            t = (x0 + ln, 8.4, 8.3) if sign > 0 else (x0, 8.4, 8.3)
            c.append(box(f, t, "feather", rot=("z", sign * ang, [x0, 8, 8]) if ang else None, name=f"plume_{side}_{i}"))
            tip_f = (x0 + ln - 2.2, 8.4 - w - 0.1, 7.6) if sign > 0 else (x0 - ln, 8.4 - w - 0.1, 7.6)
            tip_t = (x0 + ln, 8.5, 8.4) if sign > 0 else (x0 - ln + 2.2, 8.5, 8.4)
            c.append(box(tip_f, tip_t, "feather_tip", rot=("z", sign * ang, [x0, 8, 8]) if ang else None, name=f"pointe_{side}_{i}"))
    return c


def swap_cubes() -> list[dict]:
    """Switch : deux flèches qui tournent l'une après l'autre (bleue en haut, orange en bas), face à +z."""
    c = []
    half, a0, a1, z0, z1 = 4.3, 6.4, 7.8, 7.4, 8.6
    sides = {
        "haut": ((8 - half, 8 + a0, z0), (8 + half, 8 + a1, z1)),
        "bas": ((8 - half, 8 - a1, z0), (8 + half, 8 - a0, z1)),
        "gauche": ((8 - a1, 8 - half, z0), (8 - a0, 8 + half, z1)),
        "droite": ((8 + a0, 8 - half, z0), (8 + a1, 8 + half, z1)),
    }
    c.append(box(*sides["haut"], "swap_blue", name="haut"))
    c.append(box(*sides["gauche"], "swap_blue", name="gauche"))
    c.append(box(*sides["haut"], "swap_blue", rot=("z", 45, [8, 8, 8]), name="diag_hg"))
    c.append(box(*sides["bas"], "swap_orange", name="bas"))
    c.append(box(*sides["droite"], "swap_orange", name="droite"))
    c.append(box(*sides["bas"], "swap_orange", rot=("z", 45, [8, 8, 8]), name="diag_bd"))
    # pointes de flèche (losanges) au bout de chaque arc
    c.append(box((12.2, 9.8, z0 - 0.2), (15.4, 13.0, z1 + 0.2), "swap_blue", rot=("z", 45, [13.8, 11.4, 8]), name="fleche_bleue"))
    c.append(box((0.6, 3.0, z0 - 0.2), (3.8, 6.2, z1 + 0.2), "swap_orange", rot=("z", 45, [2.2, 4.6, 8]), name="fleche_orange"))
    return c


def flag_cubes() -> list[dict]:
    """
    Drapeau de l'île (défenseurs) : mât de bois cerclé d'or, orbe lumineux au sommet, traverse,
    étendard bleu à queue d'aronde, liseré bleu nuit, emblème (losange blanc, étoile d'or).
    Hauteur 32 = 2 blocs, comme une bannière ; base du mât en (8, 0, 9.4), étendard face à +z.
    """
    zf, zb = 10.4, 11.2        # épaisseur de l'étoffe (devant le mât, côté +z)
    c = [
        box((7.2, 0, 8.6), (8.8, 30, 10.2), "wood_dark", name="mat"),
        box((6.8, 0, 8.2), (9.2, 1.4, 10.6), "gold_dark", name="socle"),
        box((6.9, 14, 8.3), (9.1, 15, 10.5), "gold", name="bague"),
        box((1, 28.6, 8.6), (15, 29.6, 9.6), "wood", name="traverse"),
        box((0.4, 28.4, 8.4), (1.4, 29.8, 9.8), "gold", name="embout_g"),
        box((14.6, 28.4, 8.4), (15.6, 29.8, 9.8), "gold", name="embout_d"),
        box((6.9, 30, 8.3), (9.1, 30.8, 10.5), "gold", name="collier"),
        box((7.0, 30.8, 8.4), (9.0, 32, 10.4), "core_blue", name="orbe"),
        # étendard (pend devant le mât, côté -z)
        box((2, 13, zf), (14, 28.6, zb), "flag_blue", name="etoffe"),
        box((2, 7.5, zf), (6.8, 13, zb), "flag_blue", name="queue_g"),
        box((9.2, 7.5, zf), (14, 13, zb), "flag_blue", name="queue_d"),
        box((6.8, 10.5, zf), (9.2, 13, zb), "flag_blue", name="encoche"),
        box((1.6, 26.8, zf - 0.2), (14.4, 28.6, zb + 0.2), "flag_blue_dark", name="liseré_haut"),
        box((1.6, 7.5, zf - 0.2), (2.4, 28.6, zb + 0.2), "flag_blue_dark", name="liseré_g"),
        box((13.6, 7.5, zf - 0.2), (14.4, 28.6, zb + 0.2), "flag_blue_dark", name="liseré_d"),
        # emblème : losange blanc (cube tourné de 45° autour de z) et étoile d'or
        box((5.2, 15.2, zf - 0.35), (10.8, 20.8, zb + 0.35), "flag_white", rot=("z", 45, [8, 18, 10.8]), name="losange"),
        box((6.4, 16.4, zf - 0.5), (9.6, 19.6, zb + 0.5), "flag_blue_dark", rot=("z", 45, [8, 18, 10.8]), name="coeur_losange"),
        box((7.4, 15.6, zf - 0.65), (8.6, 20.4, zb + 0.65), "gold", name="etoile_v"),
        box((5.6, 17.4, zf - 0.65), (10.4, 18.6, zb + 0.65), "gold", name="etoile_h"),
    ]
    return c


# Modèles : id -> spec. kind "weapon" = tenu comme un outil (grip = point de prise, length = longueur).
WAND_SPEC = {"kind": "weapon", "grip": (8, 4.5, 8), "length": 22.0, "density": 4}

MODELS = {
    "wand": dict(WAND_SPEC, cubes=wand_cubes(None)),
    "wand_ready": dict(WAND_SPEC, cubes=wand_cubes("core_blue")),
    # cadre du menu radial, posé derrière l'icône du sort (composite, voir build_pack.spell_item)
    "radial/frame": {"kind": "fx", "cubes": octagon_frame("silver_dark", "crystal_blue", "night_light")},
    "radial/frame_selected": {"kind": "fx", "cubes": octagon_frame("gold", "core_gold", "gold_dark")},
    # effets des sorts (ItemDisplay posées par le plugin ; 16 unités = 1 bloc avant mise à l'échelle)
    "fx/boule_du_phenix": {"kind": "fx", "cubes": fireball_cubes()},
    "fx/avada_kedavra": {"kind": "fx", "cubes": skull_cubes()},
    "fx/umbra_porta_cadre": {"kind": "fx", "cubes": portal_frame_cubes()},
    "fx/imobulus": {"kind": "fx", "cubes": ice_spike_cubes()},
    "fx/fulgur": {"kind": "fx", "cubes": lightning_cubes()},
    "fx/lumos": {"kind": "fx", "cubes": light_orb_cubes()},
    "fx/apparition": {"kind": "fx", "cubes": target_mark_cubes()},
    "fx/celeritas": {"kind": "fx", "cubes": wings_cubes()},
    "fx/switch": {"kind": "fx", "cubes": swap_cubes()},
    # drapeau de l'île : objet tenu (porteur) et ItemDisplay plantée (remplace la bannière posée)
    "flag": {"kind": "object", "cubes": flag_cubes()},
}
