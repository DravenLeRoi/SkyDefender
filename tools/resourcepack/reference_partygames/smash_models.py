"""
Modèles 3D du Smash Bros (forme initiale des .bbmodel de blockbench/smash/).

Chaque cube porte un MATÉRIAU (PALETTE) : gen_smash.py peint pour chaque modèle une texture
propre, face par face (2 px par unité), selon le motif du matériau (veinures du bois, reflets du
métal, coutures du cuir, fissures de la pierre, facettes du cristal...). Les .bbmodel sont écrits
une seule fois (texture incluse) ; ils font foi ensuite et se retouchent dans Blockbench
(géométrie comme peinture). `python gen_smash.py --reset-models` les recrée depuis ce fichier.

Repères : 1 unité = 1 pixel de modèle (16 = un bloc), limites Java -16..32. Les armes sont
VERTICALES (manche selon y, poignée vers y≈0, profil dans le plan x-y) ; les objets regardent
vers +z (face « south », celle que montre l'inventaire). Rotations : un seul axe, ±22.5 / ±45.
"""
from __future__ import annotations

import math
import random

# Matériau -> (couleur de base, motif de peinture)
# Motifs : metal, wood, leather, stone, fur, bone, crystal, cloth, paint, flat, thread, glow.
# Les matériaux « glow » émettent de la lumière et pulsent quand l'ultime est chargé.
PALETTE = {
    # communs
    "iron": ("#b4bac4", "metal"), "iron_dark": ("#5c626e", "metal"), "steel_edge": ("#eef3f8", "metal"),
    "leather": ("#7d4a28", "leather"), "leather_dark": ("#4e2c16", "leather"),
    "wood": ("#9a6a3a", "wood"), "wood_dark": ("#5e3c1e", "wood"),
    "gold": ("#f2c033", "metal"), "gold_dark": ("#a8740e", "metal"),
    "black": ("#25212b", "flat"), "white": ("#f4f1ea", "paint"),
    # Berserker
    "blood": ("#c42626", "paint"), "blood_dark": ("#701414", "cloth"),
    "fire": ("#ff7a1a", "glow"), "fire_core": ("#ffe066", "glow"), "fur": ("#a08a70", "fur"),
    "fur_dark": ("#6e5c48", "fur"),
    # Faucheur
    "void": ("#2c1d3d", "cloth"), "void_light": ("#553478", "metal"),
    "soul": ("#6fe3ff", "glow"), "soul_core": ("#e6ffff", "glow"), "purple": ("#9a4ae0", "glow"),
    "bone_violet": ("#b48ce8", "bone"), "bone_violet_dark": ("#7a4fb8", "bone"),
    "crystal": ("#7fe9ee", "crystal"), "crystal_dark": ("#2e9fb3", "crystal"), "bone": ("#e8dec6", "bone"),
    "poison": ("#62d23c", "glow"), "poison_light": ("#c8ff7a", "glow"), "poison_dark": ("#2f7a26", "paint"),
    # Colosse
    "stone": ("#8d8b88", "stone"), "stone_dark": ("#5a5856", "stone"), "stone_light": ("#b5b0a6", "stone"),
    "amber": ("#ff9d2e", "glow"), "moss": ("#5d7d3a", "fur"), "rock_brown": ("#7c6249", "stone"),
    "dust": ("#b3a48c", "stone"), "wind": ("#f6f1e2", "glow"), "amber_core": ("#ffe08a", "glow"),
    # Marionnettiste
    "theater_red": ("#b0182f", "cloth"), "theater_red_dark": ("#6c0e1f", "cloth"),
    "mask_white": ("#f3eee2", "paint"), "mask_gold": ("#e8b73e", "metal"), "string": ("#ece6d4", "thread"),
    "puppet_wood": ("#d09458", "wood"), "puppet_wood_dark": ("#8e5a2c", "wood"), "violet": ("#6b3fa0", "cloth"),
    "violet_light": ("#9a6ad0", "paint"),
    # Peintre
    "paint_red": ("#ec3a40", "paint"), "paint_blue": ("#2f7bea", "paint"), "paint_yellow": ("#ffd23f", "paint"),
    "paint_green": ("#3fc35a", "paint"), "paint_magenta": ("#e04fd0", "paint"), "bristle": ("#3a2a1a", "fur"),
    "ferrule": ("#c8ccd2", "metal"), "handle_white": ("#f0ece4", "wood"), "can": ("#3c76c8", "metal"),
    "can_dark": ("#22457e", "metal"), "nozzle": ("#1e1e22", "flat"), "foam": ("#eaf8ff", "paint"),
    "wave": ("#2aa6e0", "paint"), "wave_dark": ("#1a6fb0", "paint"),
}


def box(f, t, mat, rot=None, name=None):
    """Cube de f=(x,y,z) à t=(x,y,z). rot = (axe, angle, origine)."""
    return {"from": list(f), "to": list(t), "mat": mat, "rot": rot, "name": name or mat}


def wraps(y0, count, step, height, r, mats, name, cx=8, cz=8):
    """Bandages autour d'un manche (cubes empilés, matériaux en alternance)."""
    return [box((cx - r, y0 + i * step, cz - r), (cx + r, y0 + i * step + height, cz + r),
                mats[i % len(mats)], name=f"{name}{i + 1}") for i in range(count)]


def both_sides(f, t, mat, name, z_front=8.6, z_back=7.4, depth=0.15):
    """Décor posé sur les deux faces d'une lame (avant +z et arrière -z)."""
    return [box((f[0], f[1], z_front), (t[0], t[1], z_front + depth), mat, name=name + "_av"),
            box((f[0], f[1], z_back - depth), (t[0], t[1], z_back), mat, name=name + "_ar")]


def mirror_x(cubes, cx=8.0):
    """Copie symétrique (plan x = cx) : rotations z et y inversées."""
    out = []
    for c in cubes:
        f, t = c["from"], c["to"]
        nf = [2 * cx - t[0], f[1], f[2]]
        nt = [2 * cx - f[0], t[1], t[2]]
        rot = None
        if c["rot"]:
            axis, angle, org = c["rot"]
            rot = (axis, -angle if axis in "yz" else angle, (2 * cx - org[0], org[1], org[2]))
        out.append(box(nf, nt, c["mat"], rot, c["name"] + "_sym"))
    return out


MODELS: dict[str, dict] = {}

# =================================================================================================
#  BERSERKER — acier, cuir, fourrure, sang
# =================================================================================================
MODELS["berserker/hache"] = {"kind": "weapon", "grip": (8, 0, 8), "length": 36, "cubes": [
    box((7, -7, 7), (9, 25, 9), "wood", name="manche"),
    *wraps(-3, 4, 2, 1.7, 1.4, ["leather", "leather_dark"], "poignee"),
    box((9.2, -4, 7.7), (9.7, 1, 8.3), "leather_dark", name="lanière"),
    box((8.9, -5.6, 7.5), (10, -4, 8.5), "bone", name="perle"),
    box((6.4, -9, 6.4), (9.6, -7, 9.6), "iron_dark", name="pommeau"),
    box((7.3, -10.5, 7.3), (8.7, -9, 8.7), "iron", name="pommeau_pique"),
    box((5.5, 15, 7), (7, 17, 9), "fur", name="touffe_g"),
    box((9, 15, 7), (10.5, 17, 9), "fur_dark", name="touffe_d"),
    box((6.5, 16, 6.5), (9.5, 17.5, 9.5), "gold_dark", name="collier"),
    box((6, 17.5, 6.5), (10, 25, 9.5), "iron_dark", name="douille"),
    box((7.4, 19, 9.5), (8.6, 20.2, 9.8), "iron", name="rivet1"),
    box((7.4, 22.5, 9.5), (8.6, 23.7, 9.8), "iron", name="rivet2"),
    box((7.4, 19, 6.2), (8.6, 20.2, 6.5), "iron", name="rivet3"),
    box((7.4, 22.5, 6.2), (8.6, 23.7, 6.5), "iron", name="rivet4"),
    box((7, 25, 7.3), (9, 28, 8.7), "iron", name="pique"),
    box((7.5, 28, 7.6), (8.5, 30, 8.4), "steel_edge", name="pique_pointe"),
    box((10, 15, 7.4), (14.2, 27, 8.6), "iron", name="lame"),
    box((14.2, 15, 7.55), (15.2, 27, 8.45), "iron", name="biseau"),
    box((15.2, 14, 7.7), (17.2, 28, 8.3), "steel_edge", name="tranchant"),
    box((14, 25.5, 7.5), (18, 28.5, 8.5), "iron", ("z", 22.5, (15, 27, 8)), name="corne_haute"),
    box((16.5, 26.5, 7.65), (19, 29.3, 8.35), "steel_edge", ("z", 22.5, (15, 27, 8)), name="corne_haute_fil"),
    box((14, 13.5, 7.5), (18, 16.5, 8.5), "iron", ("z", -22.5, (15, 15, 8)), name="corne_basse"),
    box((16.5, 12.7, 7.65), (19, 15.5, 8.35), "steel_edge", ("z", -22.5, (15, 15, 8)), name="corne_basse_fil"),
    *both_sides((11, 18), (12.2, 24), "blood", "rune_v"),
    *both_sides((10.6, 20.4), (13.6, 21.4), "blood", "rune_h"),
    *both_sides((12.6, 22.5), (13.4, 23.5), "blood", "rune_point"),
    box((15.6, 17, 8.3), (16.2, 19.5, 8.45), "blood", name="goutte"),
    box((2, 18.5, 7.5), (6, 23.5, 8.5), "iron", name="contre_lame"),
    box((0, 19.5, 7.6), (2, 22.5, 8.4), "steel_edge", name="contre_pointe"),
    box((-1.2, 20.3, 7.7), (0, 21.7, 8.3), "steel_edge", name="contre_bout"),
]}

MODELS["berserker/saut"] = {"kind": "object", "cubes": [
    box((2, 0, 4.5), (14.5, 1.5, 11.5), "leather_dark", name="semelle"),
    box((2, 0, 4.5), (5.5, 2.5, 11.5), "leather_dark", name="talon"),
    box((2, 1.5, 5), (12, 6, 11), "leather", name="pied"),
    box((11.5, 1.5, 5.4), (14.5, 5.5, 10.6), "iron", name="coque"),
    box((12, 5.5, 6), (14, 6.1, 10), "iron_dark", name="coque_arete"),
    box((13.2, 3, 10.6), (14, 3.8, 10.9), "iron_dark", name="coque_rivet1"),
    box((13.2, 3, 5.1), (14, 3.8, 5.4), "iron_dark", name="coque_rivet2"),
    box((8, 6, 6), (11.5, 8.5, 10), "leather_dark", name="languette"),
    box((8.5, 6.2, 5.8), (9.3, 6.6, 10.2), "string", name="lacet1"),
    box((9.8, 6.8, 5.8), (10.6, 7.2, 10.2), "string", name="lacet2"),
    box((2, 6, 5), (8, 14, 11), "leather", name="tige"),
    box((1.8, 6, 7.6), (2, 14, 8.4), "leather_dark", name="couture"),
    box((1.7, 8, 4.7), (8.3, 9.5, 11.3), "blood", name="sangle"),
    box((8.3, 7.8, 7), (8.8, 9.7, 9), "gold", name="boucle"),
    box((1.7, 11, 4.7), (8.3, 12, 11.3), "blood_dark", name="sangle2"),
    box((1.3, 13, 4.3), (8.7, 15, 11.7), "fur", name="fourrure"),
    box((1.8, 15, 4.8), (8.2, 16.5, 11.2), "fur_dark", name="fourrure_haut"),
    box((3, 16.5, 6), (4.5, 17.6, 7.5), "fur", name="touffe1"),
    box((6, 16.5, 8.5), (7.5, 17.3, 10), "fur", name="touffe2"),
    box((3, -1.2, 5.5), (4, 0, 6.5), "iron", name="crampon1"),
    box((3, -1.2, 9.5), (4, 0, 10.5), "iron", name="crampon2"),
    box((9, -1.2, 5.5), (10, 0, 6.5), "iron", name="crampon3"),
    box((12, -1.2, 8.5), (13, 0, 9.5), "iron", name="crampon4"),
    box((0.8, 9, 7.3), (2.2, 12, 8.7), "gold", name="aile_attache"),
    box((-1, 9, 7.5), (2, 15, 8.5), "white", ("z", 22.5, (1, 9, 8)), name="plume1"),
    box((-3, 8, 7.6), (0, 13, 8.4), "white", ("z", 45, (0, 9, 8)), name="plume2"),
    box((-2.5, 11, 7.55), (0.5, 16, 8.45), "white", ("z", 22.5, (0, 11, 8)), name="plume3"),
    box((13.5, 7, 7.6), (16, 7.6, 8.4), "steel_edge", name="vitesse1"),
    box((14, 9, 7.6), (16, 9.6, 8.4), "steel_edge", name="vitesse2"),
    box((13, 11, 7.6), (15, 11.6, 8.4), "steel_edge", name="vitesse3"),
]}

_rage_blade = [
    box((10.5, 14, 7.5), (16, 28, 8.5), "iron_dark", name="lame"),
    box((16, 13, 7.65), (18, 29, 8.35), "blood", name="fil"),
    box((18, 15, 7.75), (18.8, 16.2, 8.25), "blood", name="dent1"),
    box((18, 19, 7.75), (18.8, 20.2, 8.25), "blood", name="dent2"),
    box((18, 23, 7.75), (18.8, 24.2, 8.25), "blood", name="dent3"),
    box((18, 27, 7.75), (18.8, 28.2, 8.25), "blood", name="dent4"),
    *both_sides((11.5, 18), (14, 23.5), "fire", "veine", z_front=8.5, z_back=7.5),
    box((16.5, 25, 7.6), (18.5, 30, 8.4), "fire", name="flamme"),
    box((17, 29, 7.8), (18, 31.5, 8.2), "fire_core", name="flamme_coeur"),
]
MODELS["berserker/rage"] = {"kind": "weapon", "grip": (8, 0, 8), "length": 40, "ultimate": True, "cubes": [
    box((7, -7, 7), (9, 24, 9), "black", name="manche"),
    *wraps(8, 3, 3, 0.8, 1.3, ["gold"], "spirale"),
    *wraps(-3, 4, 2, 1.7, 1.45, ["blood_dark", "black"], "poignee"),
    box((6.4, -10, 6.4), (9.6, -7, 9.6), "gold", name="pommeau"),
    box((7.2, -11.2, 7.2), (8.8, -10, 8.8), "fire", name="pommeau_gemme"),
    box((5.6, -9, 7.4), (6.4, -8, 8.6), "gold", name="pommeau_pique_g"),
    box((9.6, -9, 7.4), (10.4, -8, 8.6), "gold", name="pommeau_pique_d"),
    box((5.5, 17, 6.5), (10.5, 26, 9.5), "black", name="tete"),
    box((5.3, 21, 6.3), (10.7, 22.2, 9.7), "gold", name="bague"),
    box((7.2, 22.6, 9.5), (8.8, 24.6, 9.9), "fire", name="oeil"),
    box((7.2, 18, 9.5), (8.8, 19.5, 9.75), "gold_dark", name="ecusson"),
    box((5, 26, 7.5), (6.5, 29, 8.5), "gold", ("z", 22.5, (5.75, 26, 8)), name="corne_g"),
    box((9.5, 26, 7.5), (11, 29, 8.5), "gold", ("z", -22.5, (10.25, 26, 8)), name="corne_d"),
    box((6.3, 26, 7), (9.7, 29.5, 9), "fire", name="brasier"),
    box((7, 29.5, 7.5), (9, 32, 8.5), "fire_core", name="brasier_coeur"),
    box((12, 29, 7.8), (13, 30, 8.2), "fire_core", name="braise1"),
    box((3, 30, 7.8), (4, 31, 8.2), "fire", name="braise2"),
    *_rage_blade,
    *mirror_x(_rage_blade),
]}

# =================================================================================================
#  FAUCHEUR — vide violet, os, âmes cyan
# =================================================================================================
def _scythe(shaft, wrap, head, blade, spine, edge, tip, gem, rune):
    return [
        box((7, -10, 7), (9, 26, 9), shaft, name="manche"),
        *wraps(2, 3, 6, 0.6, 1.15, [head], "anneau"),
        box((6.6, -4, 6.6), (9.4, -2, 9.4), wrap, name="bandage1"),
        box((6.6, -1.5, 6.6), (9.4, 0, 9.4), wrap, name="bandage2"),
        box((6.6, 8, 6.6), (9.4, 10, 9.4), wrap, name="bandage3"),
        box((6.4, 4, 7.4), (7, 5, 8.6), wrap, name="vertebre1"),
        box((9, 5.5, 7.4), (9.6, 6.5, 8.6), wrap, name="vertebre2"),
        box((6, -13.5, 6), (10, -10, 10), "bone", name="crane"),
        box((6.6, -12.2, 9.95), (7.6, -11.2, 10.1), gem, name="crane_oeil_g"),
        box((8.4, -12.2, 9.95), (9.4, -11.2, 10.1), gem, name="crane_oeil_d"),
        box((6.5, -14.5, 6.5), (9.5, -13.5, 9.5), "bone", name="crane_machoire"),
        box((7.2, -16, 7.2), (8.8, -14.5, 8.8), gem, name="flamme_pommeau"),
        box((6, 25, 6.5), (10, 31, 9.5), head, name="tete"),
        box((6.5, 31, 7), (9.5, 32, 9), shaft, name="tete_chapeau"),
        box((10, 26, 7.5), (12.5, 27.5, 8.5), head, ("z", -22.5, (10, 26.75, 8)), name="tete_epine"),
        box((5.6, 27, 7.2), (10.4, 29, 8.8), gem, name="gemme"),
        box((7, 27.4, 8.8), (9, 28.6, 9.05), "soul_core", name="gemme_eclat"),
        box((-4, 27, 7.6), (6, 31, 8.4), blade, name="lame"),
        box((-4, 31, 7.7), (6, 32, 8.3), spine, name="dos"),
        box((-4, 25.8, 7.75), (6, 27, 8.25), edge, name="fil"),
        box((-12, 22, 7.6), (-3, 27, 8.4), blade, ("z", 22.5, (-3, 27, 8)), name="lame_courbe"),
        box((-12, 27, 7.7), (-3, 28, 8.3), spine, ("z", 22.5, (-3, 27, 8)), name="dos_courbe"),
        box((-12, 20.8, 7.75), (-3, 22, 8.25), edge, ("z", 22.5, (-3, 27, 8)), name="fil_courbe"),
        box((-15, 22, 7.65), (-10.5, 24.5, 8.35), tip, ("z", 45, (-10.5, 23.5, 8)), name="pointe"),
        *both_sides((-2, 28.5), (0, 29.5), rune, "rune1", z_front=8.4, z_back=7.6),
        *both_sides((1.5, 28.5), (3.5, 29.5), rune, "rune2", z_front=8.4, z_back=7.6),
        *both_sides((-0.8, 29.5), (-0.2, 30.5), rune, "rune3", z_front=8.4, z_back=7.6),
        box((0, 23, 7.8), (1, 24.5, 8.2), gem, name="volute1"),
        box((-6, 18.5, 7.8), (-5, 20, 8.2), gem, name="volute2"),
        box((10.1, 22, 7.8), (10.6, 25, 8.2), "iron_dark", name="chaine"),
        box((9.8, 20.4, 7.6), (10.9, 22, 8.4), gem, name="breloque"),
    ]


MODELS["faucheur/faux"] = {"kind": "weapon", "grip": (8, -2, 8), "length": 46,
                           "cubes": _scythe("void", "bone", "void_light", "void_light", "void", "soul",
                                            "soul_core", "soul", "purple")}
MODELS["faucheur/faux_cristal"] = {"kind": "weapon", "grip": (8, -2, 8), "length": 46,
                                   "cubes": _scythe("crystal_dark", "steel_edge", "iron", "crystal", "crystal_dark",
                                                    "steel_edge", "soul_core", "crystal", "soul")}

# Moisson : fiole de poison des âmes (liquide vert lumineux, crâne et tibias, bouchon de cire violette)
MODELS["faucheur/fiole"] = {"kind": "object", "cubes": [
    # panse arrondie : bloc de liquide + renflements sur les quatre côtés
    box((3.5, 1, 3.5), (12.5, 9.5, 12.5), "poison", name="liquide"),
    box((2.5, 2.5, 5), (3.5, 8, 11), "poison", name="renflement_g"),
    box((12.5, 2.5, 5), (13.5, 8, 11), "poison", name="renflement_d"),
    box((5, 2.5, 2.5), (11, 8, 3.5), "poison_dark", name="renflement_ar"),
    box((5, 2.5, 12.5), (11, 8, 13.5), "poison", name="renflement_av"),
    box((5, 0.2, 5), (11, 1, 11), "poison_dark", name="fond"),
    # verre : arêtes, épaule, goulot
    box((3.2, 0.6, 3.2), (4.2, 9.8, 4.2), "crystal", name="arete1"),
    box((11.8, 0.6, 3.2), (12.8, 9.8, 4.2), "crystal", name="arete2"),
    box((3.2, 0.6, 11.8), (4.2, 9.8, 12.8), "crystal", name="arete3"),
    box((11.8, 0.6, 11.8), (12.8, 9.8, 12.8), "crystal", name="arete4"),
    box((4, 9.5, 4), (12, 11, 12), "crystal", name="epaule"),
    box((5.5, 11, 5.5), (10.5, 12, 10.5), "crystal_dark", name="epaule_haut"),
    box((6.2, 12, 6.2), (9.8, 15, 9.8), "crystal", name="goulot"),
    box((5.8, 14.6, 5.8), (10.2, 15.4, 10.2), "crystal_dark", name="col"),
    # bouchon de cire violette qui coule, lien doré
    box((6.4, 15.4, 6.4), (9.6, 17.8, 9.6), "void_light", name="bouchon"),
    box((6, 15.2, 6), (10, 16.2, 10), "purple", name="cire"),
    box((9.4, 13.6, 7.2), (10.3, 15.4, 8.2), "purple", name="cire_coulure1"),
    box((6.3, 14, 9.3), (7.2, 15.4, 10.25), "purple", name="cire_coulure2"),
    box((6.2, 16.4, 6.2), (9.8, 16.9, 9.8), "gold", name="lien"),
    # étiquette : crâne et tibias croisés
    box((4.6, 5.4, 13.45), (11.4, 6.4, 13.6), "bone", ("z", 22.5, (8, 5.9, 13.5)), name="tibia1"),
    box((4.6, 5.4, 13.45), (11.4, 6.4, 13.6), "bone", ("z", -22.5, (8, 5.9, 13.5)), name="tibia2"),
    box((5.7, 4.8, 13.6), (10.3, 8.8, 13.85), "bone", name="crane"),
    box((6.5, 3.8, 13.6), (9.5, 4.8, 13.85), "bone", name="machoire"),
    box((6.3, 6.4, 13.85), (7.6, 7.7, 13.95), "black", name="orbite_g"),
    box((8.4, 6.4, 13.85), (9.7, 7.7, 13.95), "black", name="orbite_d"),
    box((6.7, 6.8, 13.9), (7.2, 7.3, 14), "poison_light", name="oeil_g"),
    box((8.8, 6.8, 13.9), (9.3, 7.3, 14), "poison_light", name="oeil_d"),
    box((7.7, 5.4, 13.85), (8.3, 6.1, 13.95), "black", name="nez"),
    box((6.9, 4, 13.85), (7.3, 4.6, 13.95), "black", name="dent1"),
    box((7.8, 4, 13.85), (8.2, 4.6, 13.95), "black", name="dent2"),
    box((8.7, 4, 13.85), (9.1, 4.6, 13.95), "black", name="dent3"),
    # reflets et bulles
    box((3.4, 5, 10.5), (3.6, 8, 11.5), "poison_light", name="reflet_g"),
    box((10.6, 8.5, 13.45), (11.6, 9.3, 13.6), "poison_light", name="reflet_av"),
    box((5, 9.6, 8), (5.8, 10.4, 8.8), "poison_light", name="bulle1"),
    box((10, 9.8, 6.5), (10.6, 10.4, 7.1), "poison_light", name="bulle2"),
    # vapeurs qui s'échappent
    box((7.4, 18.6, 7.4), (8.6, 19.8, 8.6), "poison", name="vapeur1"),
    box((8.4, 20.4, 7.6), (9.4, 21.4, 8.4), "poison_light", name="vapeur2"),
    box((6.8, 22, 7.7), (7.6, 22.8, 8.3), "poison", name="vapeur3"),
    box((7.9, 23.4, 7.8), (8.5, 24, 8.2), "poison_light", name="vapeur4"),
]}

# Marque d'âme du Faucheur : crâne flottant au-dessus de la proie (vu du seul Faucheur).
# Vert tant que la marque n'est pas mûre, violet et brûlant d'âmes quand elle est mûre.
def _mark_skull(eye, eye_core, flame, bone="bone"):
    return [
        # boîte crânienne, arcades, pommettes, mâchoire
        box((4, 6, 4), (12, 13, 12), bone, name="crane"),
        box((4.5, 13, 4.5), (11.5, 14, 11.5), bone, name="sommet"),
        box((3.6, 7.5, 5), (4, 12, 11), bone, name="tempe_g"),
        box((12, 7.5, 5), (12.4, 12, 11), bone, name="tempe_d"),
        box((4.5, 3.5, 6), (11.5, 6, 12), bone, name="machoire"),
        box((5, 3, 10.5), (11, 3.5, 12), bone, name="menton"),
        # orbites qui brûlent
        box((5, 8, 11.95), (7.5, 10.5, 12.1), "black", name="orbite_g"),
        box((8.5, 8, 11.95), (11, 10.5, 12.1), "black", name="orbite_d"),
        box((5.6, 8.6, 12.05), (6.9, 9.9, 12.25), eye, name="oeil_g"),
        box((9.1, 8.6, 12.05), (10.4, 9.9, 12.25), eye, name="oeil_d"),
        box((6, 9, 12.2), (6.5, 9.5, 12.35), eye_core, name="pupille_g"),
        box((9.5, 9, 12.2), (10, 9.5, 12.35), eye_core, name="pupille_d"),
        # nez et dents
        box((7.4, 6.6, 11.95), (8.6, 7.8, 12.1), "black", name="nez"),
        *[box((x, 5.2, 11.95), (x + 0.7, 6, 12.1), "black", name=f"dent{i}") for i, x in enumerate((5.6, 6.9, 8.2, 9.5))],
        # fissure et flammes d'âme qui s'échappent du sommet
        box((9, 11.5, 11.95), (9.5, 13, 12.05), "black", name="fissure"),
        box((7, 14, 7), (9, 15.5, 9), flame, name="flamme1"),
        box((7.5, 15.5, 7.5), (8.5, 17, 8.5), eye_core, name="flamme2"),
    ]


MODELS["faucheur/marque"] = {"kind": "object", "cubes": _mark_skull("poison", "poison_light", "poison")}
MODELS["faucheur/marque_mure"] = {"kind": "object", "cubes": _mark_skull("purple", "soul_core", "purple", "bone_violet")}

# La Sentence : sablier spectral au-dessus de chaque condamné (os et vide, verre cyan, sable d'âme)
MODELS["faucheur/sablier"] = {"kind": "object", "cubes": [
    # socles haut et bas, os sculptés
    box((3, 0, 3), (13, 1.5, 13), "void", name="socle_bas"),
    box((3, 14.5, 3), (13, 16, 13), "void", name="socle_haut"),
    box((3.5, 1.5, 3.5), (12.5, 2, 12.5), "void_light", name="filet_bas"),
    box((3.5, 14, 3.5), (12.5, 14.5, 12.5), "void_light", name="filet_haut"),
    *[box((x, 1.5, z), (x + 1.2, 14.5, z + 1.2), "bone", name=f"montant{i}")
      for i, (x, z) in enumerate(((3.4, 3.4), (11.4, 3.4), (3.4, 11.4), (11.4, 11.4)))],
    # ampoules de verre (larges aux extrémités, étroites au col)
    box((5, 2, 5), (11, 4.5, 11), "soul_core", name="verre_bas1"),
    box((6, 4.5, 6), (10, 6.5, 10), "soul", name="verre_bas2"),
    box((7.2, 6.5, 7.2), (8.8, 9.5, 8.8), "crystal", name="col"),
    box((6, 9.5, 6), (10, 11.5, 10), "soul_core", name="verre_haut2"),
    box((5, 11.5, 5), (11, 14, 11), "crystal", name="verre_haut1"),
    # sable d'âme : tas en bas, filet qui coule, reste en haut
    box((5.4, 2, 5.4), (10.6, 3.6, 10.6), "soul_core", name="sable_bas"),
    box((6.6, 3.6, 6.6), (9.4, 4.8, 9.4), "soul_core", name="tas"),
    box((7.7, 4.8, 7.7), (8.3, 9.5, 8.3), "white", name="filet"),
    box((5.4, 11.5, 5.4), (10.6, 12.6, 10.6), "soul_core", name="sable_haut"),
    # crâne sur le socle haut
    box((6.5, 16, 6.5), (9.5, 18.5, 9.5), "bone", name="crane"),
    box((6.9, 16.9, 9.45), (7.8, 17.7, 9.6), "black", name="orbite_g"),
    box((8.2, 16.9, 9.45), (9.1, 17.7, 9.6), "black", name="orbite_d"),
]}

MODELS["faucheur/ame"] = {"kind": "object", "ultimate": True, "cubes": [
    box((3, 3, 3), (13, 14, 5.5), "void", name="capuche_dos"),
    box((3, 3, 5.5), (4, 13, 11), "void", name="capuche_g"),
    box((12, 3, 5.5), (13, 13, 11), "void", name="capuche_d"),
    box((3, 13, 5), (13, 15, 11), "void", name="capuche_haut"),
    box((7, 15, 5), (9, 16.5, 9), "void", name="capuche_pointe"),
    box((2.7, 3, 10.8), (4.2, 13.8, 11.5), "void_light", name="liseré_g"),
    box((11.8, 3, 10.8), (13.3, 13.8, 11.5), "void_light", name="liseré_d"),
    box((2.7, 13.2, 10.8), (13.3, 14.4, 11.5), "void_light", name="liseré_haut"),
    box((4.5, 5.5, 5.5), (11.5, 12.5, 11), "bone", name="crane"),
    box((5, 4.5, 10.4), (11, 12, 11.5), "bone", name="visage"),
    box((5.5, 8, 11.45), (7.5, 10, 11.6), "black", name="orbite_g"),
    box((8.5, 8, 11.45), (10.5, 10, 11.6), "black", name="orbite_d"),
    box((6, 8.5, 11.55), (7, 9.5, 11.7), "soul", name="oeil_g"),
    box((9, 8.5, 11.55), (10, 9.5, 11.7), "soul", name="oeil_d"),
    box((7.5, 6.6, 11.45), (8.5, 7.6, 11.6), "black", name="nez"),
    box((4.5, 6, 10), (5.5, 8, 11.2), "bone", name="pommette_g"),
    box((10.5, 6, 10), (11.5, 8, 11.2), "bone", name="pommette_d"),
    box((9, 10.5, 11.45), (9.5, 12, 11.6), "black", name="felure"),
    box((5.5, 2.6, 6), (10.5, 4.5, 10.5), "bone", name="machoire"),
    box((5.8, 4.5, 10.9), (6.8, 5.6, 11.3), "white", name="dent1"),
    box((7, 4.5, 10.9), (8, 5.6, 11.3), "white", name="dent2"),
    box((8.2, 4.5, 10.9), (9.2, 5.6, 11.3), "white", name="dent3"),
    box((9.4, 4.5, 10.9), (10.4, 5.6, 11.3), "white", name="dent4"),
    box((6.5, 2.2, 10.4), (9.5, 3, 11), "gold", name="fermoir"),
    box((5.5, 16.5, 6), (10.5, 18.5, 10), "soul", name="flamme"),
    box((6.5, 18.5, 6.8), (9.5, 21, 9.2), "soul", name="flamme2"),
    box((7.2, 21, 7.5), (8.8, 24, 8.5), "soul_core", name="flamme_pointe"),
    box((7, 17, 9.9), (9, 19, 10.1), "soul_core", name="flamme_coeur"),
    box((1.5, 8, 7), (3, 13, 9), "purple", name="volute_g"),
    box((13, 9, 7), (14.5, 14, 9), "purple", name="volute_d"),
    box((0.5, 14, 7.5), (2, 15.5, 9), "soul", name="orbe_g"),
    box((14, 15.5, 7.5), (15.5, 17, 9), "soul", name="orbe_d"),
    box((1, 17, 7.8), (2, 18, 8.2), "soul_core", name="etincelle"),
]}

# =================================================================================================
#  COLOSSE — pierre, ambre en fusion
# =================================================================================================
def _finger(x, i):
    return [
        box((x, 9, 12), (x + 2.7, 15, 14), "stone_light", name=f"doigt{i}"),
        box((x, 6, 11), (x + 2.7, 9, 14), "stone", name=f"doigt{i}_bout"),
        box((x + 0.6, 12, 14), (x + 2.1, 14, 14.4), "iron_dark", name=f"doigt{i}_clou"),
    ]


MODELS["colosse/gantelet"] = {"kind": "object", "cubes": [
    box((3.5, 0, 3.5), (12.5, 5, 12.5), "stone_dark", name="manchette"),
    box((3.3, 0, 3.3), (12.7, 1, 12.7), "stone_light", name="manchette_bord"),
    box((3.2, 4, 3.2), (12.8, 5.5, 12.8), "amber", name="bague"),
    box((5, 2, 12.5), (6, 3, 12.8), "iron_dark", name="rivet1"),
    box((10, 2, 12.5), (11, 3, 12.8), "iron_dark", name="rivet2"),
    box((7.5, 1.6, 12.5), (8.5, 3.4, 12.9), "amber", name="rune_manchette"),
    box((2, 5.5, 3), (14, 14, 12), "stone", name="main"),
    box((2.5, 13, 3.5), (13.5, 15, 11.5), "stone_light", name="plaque"),
    box((6, 15, 6), (10, 15.25, 7), "amber", name="rune1"),
    box((7.5, 15, 5), (8.5, 15.25, 9), "amber", name="rune2"),
    box((3, 15, 8.5), (6, 15.3, 11), "moss", name="mousse"),
    box((2.4, 6, 2.8), (13.6, 13, 3.1), "stone_dark", name="dos"),
    *_finger(2.3, 1), *_finger(5.2, 2), *_finger(8.1, 3), *_finger(11, 4),
    box((13, 6.5, 6), (15.6, 12, 12), "stone_light", name="pouce"),
    box((13.3, 9, 12), (15.3, 12, 13.5), "stone", name="pouce_bout"),
    box((1.85, 8, 6), (2.05, 12, 7), "amber", name="fissure_g"),
    box((13.95, 5.8, 4), (14.15, 9, 5), "amber", name="fissure_d"),
]}

MODELS["colosse/pietinement"] = {"kind": "object", "cubes": [
    box((0, 0, 0), (16, 2, 16), "rock_brown", name="sol"),
    box((0, 1.9, 0), (4, 2.15, 3), "moss", name="herbe1"),
    box((12, 1.9, 13), (16, 2.15, 16), "moss", name="herbe2"),
    box((1, 1.9, 7.4), (15, 2.3, 8.6), "amber", name="faille1"),
    box((7.4, 1.9, 0.5), (8.6, 2.3, 15.5), "amber", name="faille2"),
    box((2, 1.9, 2), (6, 2.3, 3), "amber", ("y", 45, (4, 2, 2.5)), name="faille3"),
    box((10, 1.9, 13), (14, 2.3, 14), "amber", ("y", 45, (12, 2, 13.5)), name="faille4"),
    box((0.5, 1, 0.5), (3.5, 4, 3.5), "stone", ("y", 22.5, (2, 2.5, 2)), name="bloc1"),
    box((12.5, 1, 12.5), (15.5, 5, 15.5), "stone_light", ("y", 45, (14, 3, 14)), name="bloc2"),
    box((13, 1, 1), (15.5, 3.5, 3.5), "rock_brown", ("x", 22.5, (14, 2, 2)), name="bloc3"),
    box((0.5, 1, 12.5), (3, 3, 15), "stone_dark", ("z", -22.5, (1.75, 2, 13.75)), name="bloc4"),
    box((5, 2, 1), (6, 3, 2), "stone_light", name="caillou1"),
    box((11, 2, 3), (12, 2.8, 4), "stone", name="caillou2"),
    box((2, 2, 9), (3, 2.7, 10), "stone_light", name="caillou3"),
    box((4, 2, 4), (13.5, 3.5, 12), "stone_dark", name="semelle"),
    box((4, 2, 4), (7, 4.5, 12), "stone_dark", name="talon"),
    box((4, 3.5, 4.5), (12, 8, 11.5), "stone", name="pied"),
    box((10.5, 3.5, 4.8), (14, 7, 11.2), "stone_light", name="coque"),
    box((12, 6.5, 5.5), (14, 7.5, 10.5), "stone_dark", name="coque_plaque"),
    box((4, 8, 5), (10, 15, 11), "stone", name="tige"),
    box((9.8, 8, 6), (10.6, 14, 10), "stone_light", name="tibia"),
    box((3.8, 10, 4.8), (10.2, 11, 11.2), "amber", name="sangle"),
    box((10.6, 10, 7.4), (11, 11, 8.6), "amber", name="gemme"),
    box((3.5, 14, 4.5), (10.5, 16, 11.5), "stone_light", name="revers"),
    box((10.5, 14.5, 6), (10.8, 15.5, 7), "iron_dark", name="rivet1"),
    box((10.5, 14.5, 9), (10.8, 15.5, 10), "iron_dark", name="rivet2"),
]}

MODELS["colosse/cyclone"] = {"kind": "object", "cubes": [
    box((7, 0, 7), (9, 16, 9), "stone_dark", name="axe"),
    box((6.5, 0, 6.5), (9.5, 3, 9.5), "stone_dark", name="pointe"),
    box((5.5, 3, 5.5), (10.5, 6, 10.5), "rock_brown", ("y", 22.5, (8, 4.5, 8)), name="anneau1"),
    box((4.5, 6, 4.5), (11.5, 9, 11.5), "stone", ("y", 45, (8, 7.5, 8)), name="anneau2"),
    box((3.5, 9, 3.5), (12.5, 12, 12.5), "stone_dark", ("y", 22.5, (8, 10.5, 8)), name="anneau3"),
    box((2.5, 12, 2.5), (13.5, 15, 13.5), "stone", ("y", 45, (8, 13.5, 8)), name="anneau4"),
    box((4, 15, 4), (12, 16, 12), "stone_light", name="couronne"),
    box((7, 16, 7), (9, 16.4, 9), "amber", name="oeil"),
    box((4.5, 7, 4.3), (5.5, 8, 4.6), "amber", name="braise1"),
    box((11, 10, 11.6), (12, 11, 11.9), "amber", name="braise2"),
    box((0.5, 13, 7), (2.5, 15, 9), "rock_brown", ("z", 22.5, (1.5, 14, 8)), name="roc1"),
    box((13.5, 5, 7), (15.5, 7, 9), "stone_light", ("x", 45, (14.5, 6, 8)), name="roc2"),
    box((11, 15, 1), (13, 17, 3), "stone_light", name="roc3"),
    box((2, 8, 12), (3.5, 9.5, 13.5), "rock_brown", name="roc4"),
    box((12, 10, 12.5), (14, 11.5, 14), "stone", name="roc5"),
    box((1.5, 4, 2), (3, 5.5, 3.5), "stone_dark", name="roc6"),
    box((5, 16, 13), (6.5, 17.5, 14.5), "rock_brown", name="roc7"),
    box((14, 12, 4), (15.5, 13.5, 5.5), "stone", name="roc8"),
    box((1, 6, 12), (5, 6.4, 12.4), "string", ("y", -22.5, (3, 6.2, 12.2)), name="vent1"),
    box((11, 9, 1.5), (15, 9.4, 1.9), "string", ("y", 22.5, (13, 9.2, 1.7)), name="vent2"),
    box((2, 11, 1.5), (6, 11.4, 1.9), "string", ("y", 22.5, (4, 11.2, 1.7)), name="vent3"),
    box((10, 3, 13), (14, 3.4, 13.4), "string", ("y", -22.5, (12, 3.2, 13.2)), name="vent4"),
]}

MODELS["colosse/seisme"] = {"kind": "object", "ultimate": True, "cubes": [
    box((0, 0, 0), (16, 3, 16), "stone_dark", name="sol"),
    box((1, 2.9, 7.4), (15, 3.25, 8.6), "amber", name="faille1"),
    box((7.4, 2.9, 1), (8.6, 3.25, 15), "amber", name="faille2"),
    box((2, 2.9, 2), (6, 3.25, 3), "amber", ("y", 45, (4, 3, 2.5)), name="faille3"),
    box((10, 2.9, 12.5), (14, 3.25, 13.5), "amber", ("y", -45, (12, 3, 13)), name="faille4"),
    box((5.5, 2.9, 5.5), (10.5, 3.3, 10.5), "amber", name="lave"),
    box((1, 2, 11), (4, 6, 14), "stone", ("x", 22.5, (2.5, 3, 12.5)), name="dalle1"),
    box((12, 2, 2), (15, 7, 5), "stone_light", ("z", -22.5, (13.5, 3, 3.5)), name="dalle2"),
    box((11, 2, 11), (14, 5, 14), "rock_brown", ("x", -22.5, (12.5, 3, 12.5)), name="dalle3"),
    box((1, 2, 1), (4, 5, 3.5), "stone_light", ("z", 22.5, (2.5, 3, 2.25)), name="dalle4"),
    box((4, 4, 4), (12, 11, 12), "stone", name="poing"),
    box((4.3, 4, 11.6), (6, 10, 12.4), "stone_light", name="doigt1"),
    box((6.2, 4, 11.6), (7.9, 10, 12.4), "stone_light", name="doigt2"),
    box((8.1, 4, 11.6), (9.8, 10, 12.4), "stone_light", name="doigt3"),
    box((10, 4, 11.6), (11.7, 10, 12.4), "stone_light", name="doigt4"),
    box((11.6, 6, 6), (13, 10, 10), "stone_light", name="pouce"),
    box((4.2, 3.4, 4.5), (11.8, 4.5, 11.5), "iron_dark", name="phalanges"),
    box((5, 11, 5), (11, 19, 11), "stone_dark", name="avant_bras"),
    box((4.7, 13, 4.7), (11.3, 14, 11.3), "stone_light", name="brassard"),
    box((4.7, 15, 4.7), (11.3, 16.5, 11.3), "amber", name="bague"),
    box((7.5, 17, 10.95), (8.5, 18.5, 11.15), "amber", name="rune"),
    box((7.5, 7, 11.95), (8.5, 10, 12.45), "amber", name="fissure"),
    box((1, 7, 7), (2.5, 8.5, 8.5), "rock_brown", ("z", 22.5, (1.75, 7.75, 7.75)), name="debris1"),
    box((13, 9, 7), (14.5, 10.5, 8.5), "stone_light", name="debris2"),
    box((2, 12, 3), (3, 13, 4), "stone", name="debris3"),
    box((13.5, 13, 12), (14.5, 14, 13), "rock_brown", name="debris4"),
    box((3, 5, 12), (3.8, 5.8, 12.8), "amber", name="etincelle1"),
    box((12.5, 6, 2.5), (13.3, 6.8, 3.3), "amber", name="etincelle2"),
]}

# -------------------------------------------------------------------------------------------------
#  Colosse — modèles d'effets (kind « fx ») : jamais tenus, affichés par des ItemDisplay du plugin
#  (SmashVfx). Affichage « fixed » neutre : 1 unité = 1/16 de bloc, centre (8, 8, 8) sur l'entité ;
#  le plugin règle taille, position et rotation. Tous tournent autour de l'axe vertical x = z = 8.
# -------------------------------------------------------------------------------------------------
def arc(r, y0, y1, k, length, thick, mat, name):
    """
    Segment tangent au cercle de rayon r (centre x = z = 8), à l'angle k × 22,5°. Les rotations
    Java se limitant à ±22,5 / ±45°, le segment est couché selon x ou selon z suivant l'angle.
    """
    phi = math.radians(k * 22.5)
    cx, cz = 8 + r * math.cos(phi), 8 + r * math.sin(phi)

    def norm(a):                      # ramène dans ]-90, 90] (un segment est le même à 180° près)
        a = (a + 90) % 180 - 90
        return 90.0 if abs(a + 90) < 1e-6 else a

    a = norm(-(k * 22.5 + 90))        # grand côté selon x
    lx, lz = length, thick
    if abs(a) > 45 + 1e-6:
        a = norm(-k * 22.5)           # grand côté selon z
        lx, lz = thick, length
    a = round(a * 2) / 2
    f = (round(cx - lx / 2, 2), y0, round(cz - lz / 2, 2))
    t = (round(cx + lx / 2, 2), y1, round(cz + lz / 2, 2))
    rot = ("y", a, (round(cx, 2), (y0 + y1) / 2, round(cz, 2))) if abs(a) > 1e-6 else None
    return box(f, t, mat, rot, name)


def _cyclone_core():
    """Entonnoir : 8 anneaux qui s'élargissent, décalés d'un cran à chaque étage (rayures en hélice)."""
    mats = ["stone_dark", "dust", "stone", "rock_brown", "stone_dark", "dust", "stone_light", "rock_brown"]
    cubes = []
    for i in range(8):
        y0 = -16 + 6 * i
        r = 2.6 + 2.2 * i
        for j in range(8):
            k = (2 * j + i) % 16
            if j == 0:
                mat, thick, h = "amber", 1.4, 4.6          # veine d'ambre qui monte en spirale
            elif j == 4:
                mat, thick, h = "wind", 0.9, 3.0           # filet d'air, à l'opposé
            else:
                mat, thick, h = mats[(i + j) % len(mats)], 1.6 + (i + j) % 3 * 0.5, 5.0 + (j % 2)
            length = max(1.6, r * (0.56 if j % 2 else 0.68))
            cubes.append(arc(r, y0, y0 + h, k, length, thick, mat, f"anneau{i + 1}_{j + 1}"))
    cubes.append(box((6.6, -16, 6.6), (9.4, -9, 9.4), "amber_core", ("y", 45, (8, -12.5, 8)), name="coeur"))
    return cubes


def _cyclone_rocks():
    """Roches et braises happées par le cyclone : gravitent autour de l'entonnoir."""
    rng = random.Random(41)
    mats = ["stone", "stone_dark", "rock_brown", "stone_light"]
    cubes = []
    for i in range(15):
        k = (i * 5) % 16 + rng.random() * 0.6
        y = -12 + i * 2.9
        r = 6.5 + (y + 16) * 0.3 + rng.uniform(1.0, 3.5)
        s = rng.choice((2.0, 2.5, 3.0, 3.5, 4.5))
        cx, cz = 8 + r * math.cos(math.radians(k * 22.5)), 8 + r * math.sin(math.radians(k * 22.5))
        f = (round(cx - s / 2, 1), round(y, 1), round(cz - s / 2, 1))
        t = (round(f[0] + s, 1), round(f[1] + s * rng.uniform(0.7, 1.1), 1), round(f[2] + s, 1))
        org = tuple(round((a + b) / 2, 2) for a, b in zip(f, t))
        cubes.append(box(f, t, mats[i % 4], (rng.choice("xyz"), rng.choice((-45, -22.5, 22.5, 45)), org),
                         name=f"roche{i + 1}"))
    for i in range(10):
        k = (i * 7 + 3) % 16
        y = -14 + i * 4.4
        r = 5 + (y + 16) * 0.33 + rng.uniform(0.5, 2.5)
        cx, cz = 8 + r * math.cos(math.radians(k * 22.5)), 8 + r * math.sin(math.radians(k * 22.5))
        f = (round(cx - 0.5, 1), round(y, 1), round(cz - 0.5, 1))
        cubes.append(box(f, (f[0] + 1, f[1] + 1, f[2] + 1), "amber_core" if i % 3 == 0 else "amber",
                         name=f"braise{i + 1}"))
    return cubes


def _cyclone_wind():
    """Filets d'air en arcs autour de l'entonnoir et couronne de poussière rasante."""
    cubes = []
    for i in range(6):
        y = -11 + i * 7.4
        r = 6.5 + (y + 16) * 0.31
        for side in range(2):
            k0 = (i * 3 + side * 8) % 16
            for n in range(3):
                length = 2 * r * math.tan(math.radians(11.25)) * 1.04
                cubes.append(arc(r, y, round(y + 0.9 - n * 0.2, 2), (k0 + n) % 16, length, 0.6 - n * 0.12,
                                 "wind", f"filet{i + 1}_{side + 1}_{n + 1}"))
    for k in range(16):
        r = 15.5 if k % 2 else 13.5
        h = 1.4 + (k * 5 % 4) * 0.7
        cubes.append(arc(r, -16, round(-16 + h, 2), k, r * 0.36, 2.2, "dust" if k % 3 else "stone_light",
                         f"poussiere{k + 1}"))
    return cubes


def _shock_ring():
    """Onde de choc : couronne de dalles soulevées, crête déchiquetée, lave d'ambre à l'intérieur."""
    cubes = []
    heights = [7, 4.5, 9, 5.5, 6.5, 10, 4, 8, 6, 9.5, 5, 7.5, 4.5, 8.5, 6, 10.5]
    for k in range(16):
        h = heights[k]
        cubes.append(arc(18, 0, h, k, 7.4, 3.2, "stone_dark" if k % 2 else "stone", f"dalle{k + 1}"))
        cubes.append(arc(18.2, h, h + 2 + k % 3, k, 4.2 - k % 2, 2.0, "stone_light", f"crete{k + 1}"))
        cubes.append(arc(15.4, 0, 2.6 + (k % 2) * 1.2, k, 6.3, 1.4, "amber", f"lave{k + 1}"))
        cubes.append(arc(20.4, 0, 2.2 + (k * 3 % 4) * 0.8, k, 8.0, 1.6, "dust" if k % 2 else "rock_brown",
                         f"talus{k + 1}"))
        if k % 2 == 0:
            cubes.append(arc(16.6, h - 2.5, h - 1.3, k, 2.4, 0.5, "amber_core", f"eclat{k + 1}"))
    return cubes


def _spike():
    """Pic de pierre qui jaillit du sol : cinq étages qui s'affinent, veines d'ambre, éboulis."""
    cubes = []
    tiers = [(4.6, "stone_dark", 22.5), (3.7, "stone", 45), (2.8, "rock_brown", 22.5),
             (1.9, "stone", 45), (1.0, "stone_light", 22.5)]
    for i, (half, mat, ang) in enumerate(tiers):
        y0 = -8 + 8 * i
        cubes.append(box((8 - half, y0, 8 - half), (8 + half, min(32, y0 + 8.2), 8 + half), mat,
                         ("y", ang, (8, y0 + 4, 8)), name=f"etage{i + 1}"))
    cubes += [
        box((7.5, -6, 12.55), (8.5, 3, 12.85), "amber", name="veine1"),
        box((3.15, 2, 7.4), (3.45, 9, 8.4), "amber", name="veine2"),
        box((7.6, 10, 10.75), (8.4, 17, 11.05), "amber", name="veine3"),
        box((9.85, 18, 7.6), (10.15, 23, 8.4), "amber_core", name="veine4"),
        box((7.5, 31.6, 7.5), (8.5, 32, 8.5), "amber_core", name="pointe"),
        box((0.5, -8, 5), (4, -5, 8.5), "rock_brown", ("y", 22.5, (2.25, -6.5, 6.75)), name="eboulis1"),
        box((11.5, -8, 9), (15.5, -4.5, 13), "stone", ("y", -22.5, (13.5, -6.25, 11)), name="eboulis2"),
        box((5, -8, 0.5), (8, -5.5, 3.5), "stone_light", ("y", 45, (6.5, -6.75, 2)), name="eboulis3"),
        box((9, -8, 13), (11.5, -6, 15.5), "stone_dark", name="eboulis4"),
    ]
    return cubes


MODELS["colosse/cyclone_fx_coeur"] = {"kind": "fx", "cubes": _cyclone_core()}
MODELS["colosse/cyclone_fx_roches"] = {"kind": "fx", "cubes": _cyclone_rocks()}
MODELS["colosse/cyclone_fx_vent"] = {"kind": "fx", "cubes": _cyclone_wind()}
MODELS["colosse/onde_fx"] = {"kind": "fx", "cubes": _shock_ring()}
MODELS["colosse/pic_fx"] = {"kind": "fx", "cubes": _spike()}

# =================================================================================================
#  MARIONNETTISTE — bois clair, velours rouge, or, fils
# =================================================================================================
MODELS["marionnettiste/croix"] = {"kind": "weapon", "grip": (8, 4, 8), "length": 26, "cubes": [
    box((7, 0, 7), (9, 20, 9), "puppet_wood", name="barre"),
    *wraps(2.2, 3, 2, 1.6, 1.3, ["theater_red", "theater_red_dark"], "poignee"),
    box((6.6, 8, 6.6), (9.4, 8.8, 9.4), "mask_gold", name="collier_haut"),
    box((6.6, 1.2, 6.6), (9.4, 2, 9.4), "mask_gold", name="collier_bas"),
    box((1, 14, 7), (15, 16, 9), "puppet_wood_dark", name="traverse"),
    box((0.4, 13.6, 6.6), (1.4, 16.4, 9.4), "mask_gold", name="embout_g"),
    box((14.6, 13.6, 6.6), (15.6, 16.4, 9.4), "mask_gold", name="embout_d"),
    box((7, 11, 2), (9, 13, 14), "puppet_wood_dark", name="traverse2"),
    box((6.6, 10.6, 1.4), (9.4, 13.4, 2.4), "mask_gold", name="embout_av"),
    box((6.6, 10.6, 13.6), (9.4, 13.4, 14.6), "mask_gold", name="embout_ar"),
    box((7, 14.2, 9), (9, 15.8, 9.4), "violet", ("z", 45, (8, 15, 9.2)), name="joyau"),
    box((7, 14.2, 6.6), (9, 15.8, 7), "violet", ("z", 45, (8, 15, 6.8)), name="joyau_dos"),
    box((6.5, 20, 6.5), (9.5, 22.5, 9.5), "theater_red", name="pommeau"),
    box((7.25, 22.5, 7.25), (8.75, 23.5, 8.75), "mask_gold", name="bouton"),
    box((7.6, 23.5, 7.6), (8.4, 25, 8.4), "mask_gold", name="fleuron"),
    box((1.2, 1.5, 7.8), (1.6, 14, 8.2), "string", name="fil1"),
    box((14.4, 1.5, 7.8), (14.8, 14, 8.2), "string", name="fil2"),
    box((7.8, -1, 2.2), (8.2, 11, 2.6), "string", name="fil3"),
    box((7.8, -1, 13.4), (8.2, 11, 13.8), "string", name="fil4"),
    box((0.6, 0.5, 7.4), (2.2, 1.5, 8.6), "mask_gold", name="anneau1"),
    box((13.8, 0.5, 7.4), (15.4, 1.5, 8.6), "mask_gold", name="anneau2"),
    box((7.4, -2, 1.6), (8.6, -1, 3.2), "mask_gold", name="anneau3"),
    box((7.4, -2, 12.8), (8.6, -1, 14.4), "mask_gold", name="anneau4"),
    box((7.6, -1.5, 7.6), (8.4, 0, 8.4), "theater_red", name="gland_noeud"),
    box((7.3, -4, 7.3), (8.7, -1.5, 8.7), "theater_red_dark", name="gland"),
]}


def _doll(x, body, hat, name):
    return [
        box((x + 0.5, 0, 7), (x + 1.7, 2.5, 9), "puppet_wood_dark", name=name + "_jambe_g"),
        box((x + 2.3, 0, 7), (x + 3.5, 2.5, 9), "puppet_wood_dark", name=name + "_jambe_d"),
        box((x, 2.5, 6.5), (x + 4, 8, 9.5), body, name=name + "_corps"),
        box((x + 1.6, 4, 9.5), (x + 2.4, 4.8, 9.7), "mask_gold", name=name + "_bouton1"),
        box((x + 1.6, 6, 9.5), (x + 2.4, 6.8, 9.7), "mask_gold", name=name + "_bouton2"),
        box((x - 1, 3.5, 7.2), (x, 7.5, 8.8), "puppet_wood", name=name + "_bras_g"),
        box((x + 4, 3.5, 7.2), (x + 5, 7.5, 8.8), "puppet_wood", name=name + "_bras_d"),
        box((x - 0.2, 7.8, 6.3), (x + 4.2, 8.6, 9.7), "mask_white", name=name + "_col"),
        box((x, 8.6, 6), (x + 4, 12.4, 10), "puppet_wood", name=name + "_tete"),
        box((x + 0.8, 10.2, 9.95), (x + 1.6, 11, 10.1), "black", name=name + "_oeil_g"),
        box((x + 2.4, 10.2, 9.95), (x + 3.2, 11, 10.1), "black", name=name + "_oeil_d"),
        box((x + 0.4, 9.3, 9.95), (x + 1.1, 9.9, 10.1), "paint_red", name=name + "_joue_g"),
        box((x + 2.9, 9.3, 9.95), (x + 3.6, 9.9, 10.1), "paint_red", name=name + "_joue_d"),
        box((x - 0.2, 12.4, 5.8), (x + 4.2, 13.2, 10.2), hat, name=name + "_chapeau"),
        box((x + 1, 13.2, 7), (x + 3, 14.6, 9), hat, name=name + "_chapeau_haut"),
    ]


MODELS["marionnettiste/permutation"] = {"kind": "object", "cubes": [
    *_doll(0.5, "theater_red", "violet", "a"),
    *_doll(11.5, "violet", "theater_red", "b"),
    box((4.5, 15.2, 7.4), (11.5, 16.4, 8.6), "mask_gold", name="fleche_haut"),
    box((2.8, 14.2, 7.4), (5, 15.4, 8.6), "mask_gold", ("z", -45, (4.5, 15.4, 8)), name="fleche_haut_queue"),
    box((10.8, 14, 7.1), (13.2, 17.6, 8.9), "mask_gold", ("z", 45, (12, 15.8, 8)), name="fleche_haut_pointe"),
    box((4.5, -2.2, 7.4), (11.5, -1, 8.6), "mask_gold", name="fleche_bas"),
    box((11, -1.2, 7.4), (13.2, 0, 8.6), "mask_gold", ("z", -45, (11.5, -1, 8)), name="fleche_bas_queue"),
    box((2.8, -3.6, 7.1), (5.2, 0, 8.9), "mask_gold", ("z", 45, (4, -1.8, 8)), name="fleche_bas_pointe"),
    box((7.5, 6.5, 7.6), (8.5, 7.5, 8.4), "violet_light", name="etincelle1"),
    box((7.2, 9, 7.8), (7.8, 9.6, 8.2), "violet_light", name="etincelle2"),
    box((8.4, 4.5, 7.8), (9, 5.1, 8.2), "violet_light", name="etincelle3"),
]}


def _mask(x0, mat, trim, mouth_up, name, z=9.0):
    """Masque de théâtre (face à +z), sourire (mouth_up) ou grimace."""
    zf = z + 2
    c = [
        box((x0, 3, z), (x0 + 9, 13, zf), mat, name=name),
        box((x0 + 1, 13, z), (x0 + 8, 14, zf), mat, name=name + "_front"),
        box((x0 + 2, 2, z), (x0 + 7, 3, zf), mat, name=name + "_menton"),
        box((x0 + 1.5, 8.5, zf - 0.05), (x0 + 3.5, 10.5, zf + 0.1), "black", name=name + "_oeil_g"),
        box((x0 + 5.5, 8.5, zf - 0.05), (x0 + 7.5, 10.5, zf + 0.1), "black", name=name + "_oeil_d"),
        box((x0 + 1.2, 10.8, zf - 0.05), (x0 + 3.8, 11.4, zf + 0.1), trim, name=name + "_sourcil_g"),
        box((x0 + 5.2, 10.8, zf - 0.05), (x0 + 7.8, 11.4, zf + 0.1), trim, name=name + "_sourcil_d"),
        box((x0 + 2, 5, zf - 0.05), (x0 + 7, 6, zf + 0.1), "black", name=name + "_bouche"),
        box((x0 + 0.6, 12.6, z - 0.2), (x0 + 8.4, 13.4, zf + 0.2), trim, name=name + "_diademe"),
    ]
    y_corner = 6 if mouth_up else 4
    c += [box((x0 + 1.2, y_corner, zf - 0.05), (x0 + 2.2, y_corner + 1, zf + 0.1), "black", name=name + "_coin_g"),
          box((x0 + 6.8, y_corner, zf - 0.05), (x0 + 7.8, y_corner + 1, zf + 0.1), "black", name=name + "_coin_d")]
    return c


def _shift(cubes, dx=0.0, dy=0.0, dz=0.0):
    """Copie déplacée d'un groupe de cubes (origines de rotation comprises)."""
    out = []
    for c in cubes:
        rot = c["rot"]
        if rot:
            axis, angle, o = rot
            rot = (axis, angle, (o[0] + dx, o[1] + dy, o[2] + dz))
        out.append({**c, "from": [c["from"][0] + dx, c["from"][1] + dy, c["from"][2] + dz],
                    "to": [c["to"][0] + dx, c["to"][1] + dy, c["to"][2] + dz], "rot": rot})
    return out


def _hanging_doll(x, dy, dz, body, hat, name, bar_y=21.0):
    """Petit pantin suspendu à la croix par un fil (x : bord gauche du corps)."""
    doll = _shift(_doll(x, body, hat, name), 0, dy, dz)
    return doll + [box((x + 1.8, 14.6 + dy, 7.8 + dz), (x + 2.2, bar_y, 8.2 + dz), "string", name=name + "_fil"),
                   box((x - 0.8, 7.2 + dy, 7.85 + dz), (x - 0.4, bar_y, 8.15 + dz), "string", name=name + "_fil_g"),
                   box((x + 4.4, 7.2 + dy, 7.85 + dz), (x + 4.8, bar_y, 8.15 + dz), "string", name=name + "_fil_d")]


MODELS["marionnettiste/ballet"] = {"kind": "object", "ultimate": True, "cubes": [
    box((-3.5, 21, 7.2), (19.5, 22.4, 8.8), "puppet_wood_dark", name="croix"),
    box((-4.3, 20.6, 6.8), (-3.3, 22.8, 9.2), "mask_gold", name="croix_bout_g"),
    box((19.3, 20.6, 6.8), (20.3, 22.8, 9.2), "mask_gold", name="croix_bout_d"),
    box((7, 20.4, 6.6), (9, 23, 9.4), "theater_red", name="croix_centre"),
    box((7.4, 23, 7.4), (8.6, 25, 8.6), "puppet_wood", name="poignee"),
    box((7.2, 25, 7.2), (8.8, 25.8, 8.8), "mask_gold", name="poignee_bout"),
    *_hanging_doll(-2.5, -1.5, 0, "theater_red", "violet", "g"),
    *_hanging_doll(6, 1.5, 1.6, "violet", "theater_red", "m"),
    *_hanging_doll(14.5, -1.5, 0, "theater_red", "violet", "d"),
    box((3.6, 2.4, 9), (4.4, 3.2, 9.4), "violet_light", name="etincelle1"),
    box((11.6, 1.2, 9), (12.4, 2, 9.4), "violet_light", name="etincelle2"),
    box((7.7, -1.6, 9.6), (8.3, -1, 10), "mask_gold", name="etincelle3"),
]}

MODELS["marionnettiste/pantin"] = {"kind": "puppet", "cubes": [
    box((4.5, -14, 6.5), (7.5, -12, 10.5), "theater_red_dark", name="soulier_g"),
    box((8.5, -14, 6.5), (11.5, -12, 10.5), "theater_red_dark", name="soulier_d"),
    box((5.5, -13, 10.5), (6.5, -12, 11.5), "mask_gold", name="pompon_g"),
    box((9.5, -13, 10.5), (10.5, -12, 11.5), "mask_gold", name="pompon_d"),
    box((5, -12, 7), (7.5, -7.5, 9), "puppet_wood", name="tibia_g"),
    box((8.5, -12, 7), (11, -7.5, 9), "puppet_wood", name="tibia_d"),
    box((4.8, -7.5, 6.8), (7.7, -6.5, 9.2), "puppet_wood_dark", name="genou_g"),
    box((8.3, -7.5, 6.8), (11.2, -6.5, 9.2), "puppet_wood_dark", name="genou_d"),
    box((5, -6.5, 7), (7.5, -2, 9), "violet", name="cuisse_g"),
    box((8.5, -6.5, 7), (11, -2, 9), "theater_red", name="cuisse_d"),
    box((4.5, -2, 6.5), (11.5, 1, 9.5), "theater_red_dark", name="bassin"),
    box((4.3, 0.5, 6.3), (11.7, 1.5, 9.7), "mask_gold", name="ceinture"),
    box((7.4, 0.3, 9.7), (8.6, 1.7, 9.9), "gold_dark", name="boucle"),
    box((4, 1.5, 6), (12, 12, 10), "theater_red", name="torse"),
    box((4, 1.5, 6), (8, 12, 10.05), "violet", name="torse_moitie"),
    box((7.5, 3, 10.05), (8.5, 4, 10.25), "mask_gold", name="bouton1"),
    box((7.5, 6, 10.05), (8.5, 7, 10.25), "mask_gold", name="bouton2"),
    box((7.5, 9, 10.05), (8.5, 10, 10.25), "mask_gold", name="bouton3"),
    box((3.6, 10.5, 5.6), (12.4, 12.4, 10.4), "mask_white", name="collerette"),
    box((3, 10.8, 9.5), (5, 11.8, 11), "mask_white", ("y", 45, (4, 11.3, 10.25)), name="collerette_pointe_g"),
    box((11, 10.8, 9.5), (13, 11.8, 11), "mask_white", ("y", -45, (12, 11.3, 10.25)), name="collerette_pointe_d"),
    box((2.3, 10, 7), (4.2, 12, 9), "puppet_wood_dark", name="epaule_g"),
    box((11.8, 10, 7), (13.7, 12, 9), "puppet_wood_dark", name="epaule_d"),
    box((1.5, 1, 7), (4, 10, 9), "violet", name="bras_g"),
    box((12, 1, 7), (14.5, 10, 9), "theater_red", name="bras_d"),
    box((1.3, 5.5, 6.8), (4.2, 6.5, 9.2), "puppet_wood_dark", name="coude_g"),
    box((11.8, 5.5, 6.8), (14.7, 6.5, 9.2), "puppet_wood_dark", name="coude_d"),
    box((1.3, 0.5, 6.8), (4.2, 1.5, 9.2), "mask_white", name="manchette_g"),
    box((11.8, 0.5, 6.8), (14.7, 1.5, 9.2), "mask_white", name="manchette_d"),
    box((1.5, -1.5, 7), (4, 0.5, 9), "puppet_wood", name="main_g"),
    box((12, -1.5, 7), (14.5, 0.5, 9), "puppet_wood", name="main_d"),
    box((7, 12, 7), (9, 13.5, 9), "puppet_wood_dark", name="cou"),
    box((4.5, 13.5, 4.5), (11.5, 20.5, 11.5), "puppet_wood", name="tete"),
    box((5.5, 16.5, 11.45), (7, 18, 11.6), "black", name="oeil_g"),
    box((9, 16.5, 11.45), (10.5, 18, 11.6), "black", name="oeil_d"),
    box((5.8, 17.4, 11.55), (6.3, 17.9, 11.7), "white", name="reflet_g"),
    box((9.3, 17.4, 11.55), (9.8, 17.9, 11.7), "white", name="reflet_d"),
    box((7.4, 15.6, 11.5), (8.6, 16.8, 12.4), "puppet_wood_dark", name="nez"),
    box((5, 14.8, 11.45), (6.3, 16, 11.6), "paint_red", name="joue_g"),
    box((9.7, 14.8, 11.45), (11, 16, 11.6), "paint_red", name="joue_d"),
    box((6.8, 14.3, 11.45), (9.2, 15, 11.6), "black", name="bouche"),
    box((4.4, 13.4, 7.7), (4.6, 20.6, 8.3), "puppet_wood_dark", name="charniere_g"),
    box((11.4, 13.4, 7.7), (11.6, 20.6, 8.3), "puppet_wood_dark", name="charniere_d"),
    box((4.3, 20.5, 4.3), (11.7, 22, 11.7), "violet", name="chapeau"),
    box((6, 22, 6), (10, 24.5, 10), "theater_red", name="chapeau_haut"),
    box((6.5, 24.5, 6.5), (9.5, 25.5, 9.5), "violet", name="chapeau_pointe"),
    box((7, 25.5, 7), (9, 27.3, 9), "mask_gold", name="grelot"),
    box((2.55, 1, 7.8), (2.95, 30.5, 8.2), "string", name="fil_g"),
    box((13.05, 1, 7.8), (13.45, 30.5, 8.2), "string", name="fil_d"),
    box((7.8, 27.3, 7.8), (8.2, 30.5, 8.2), "string", name="fil_tete"),
    box((1.5, 30.5, 7.3), (14.5, 31.7, 8.7), "puppet_wood_dark", name="croix"),
    box((7.3, 30, 7.3), (8.7, 32, 8.7), "theater_red", name="croix_centre"),
]}

# =================================================================================================
#  PEINTRE — couleurs vives, éclaboussures
# =================================================================================================
MODELS["peintre/pinceau"] = {"kind": "weapon", "grip": (8, 0, 8), "length": 38, "cubes": [
    box((7, -9, 7), (9, 14, 9), "handle_white", name="manche"),
    box((7, -11, 7), (9, -9, 9), "paint_red", name="embout"),
    box((7.4, -12, 7.4), (8.6, -11, 8.6), "paint_red", name="embout_goutte"),
    box((6.8, 2, 6.8), (9.2, 3, 9.2), "paint_blue", name="bague_bleue"),
    box((6.8, 4, 6.8), (9.2, 5, 9.2), "paint_yellow", name="bague_jaune"),
    box((6.8, 6, 6.8), (9.2, 7, 9.2), "paint_green", name="bague_verte"),
    box((8.95, -6, 7.6), (9.15, -2, 8.4), "paint_magenta", name="tache1"),
    box((6.85, 9, 7.5), (7.05, 11, 8.5), "paint_blue", name="tache2"),
    box((6.5, 14, 6.5), (9.5, 19, 9.5), "ferrule", name="virole"),
    box((6.3, 14.5, 6.3), (9.7, 15.3, 9.7), "iron_dark", name="sertissage1"),
    box((6.3, 17.5, 6.3), (9.7, 18.3, 9.7), "iron_dark", name="sertissage2"),
    box((6, 19, 6), (10, 24, 10), "bristle", name="poils"),
    box((5.7, 19, 7), (6, 22, 9), "bristle", name="poils_g"),
    box((10, 19, 7), (10.3, 22, 9), "bristle", name="poils_d"),
    box((6.3, 22.5, 6.3), (9.7, 27, 9.7), "paint_red", name="peinture"),
    box((7, 27, 7), (9, 29.5, 9), "paint_red", name="pointe"),
    box((7.6, 29.5, 7.6), (8.4, 30.5, 8.4), "paint_red", name="pointe_bout"),
    box((9.6, 20, 7.5), (10.4, 23.5, 8.5), "paint_red", name="coulure"),
    box((5.6, 21, 7.5), (6.4, 23.5, 8.5), "paint_red", name="coulure2"),
    box((7.5, 21.2, 9.6), (8.5, 23, 10.2), "paint_red", name="coulure3"),
    box((9.8, 18.6, 7.7), (10.3, 19.4, 8.3), "paint_red", name="goutte"),
]}

MODELS["peintre/surf"] = {"kind": "object", "ultimate": True, "cubes": [
    box((0, 0, 3), (16, 3, 13), "wave_dark", name="mer"),
    box((0, 2.95, 12.4), (16, 3.6, 13.05), "foam", name="ecume_rive"),
    box((0, 3, 3.5), (12, 6, 12.5), "wave", name="vague"),
    box((0, 6, 4), (8, 10.5, 12), "paint_blue", name="rouleau"),
    box((2.5, 9.5, 4.5), (9.5, 12.5, 11.5), "wave", ("z", -22.5, (6, 11, 8)), name="crete"),
    box((7.5, 11.2, 4.8), (11.5, 12.6, 11.2), "foam", ("z", -45, (9.5, 11.9, 8)), name="ecume_crete"),
    box((10.2, 8.4, 5.2), (11.4, 10.6, 10.8), "foam", name="ecume_rouleau"),
    box((0.5, 0, 2.5), (4.5, 1.6, 13.5), "foam", name="ecume_bas"),
    box((10, 3, 2.8), (12, 3.8, 13.2), "foam", name="ecume_ligne"),
    box((1.5, 7, 11.95), (2.5, 8, 12.3), "foam", name="bulle1"),
    box((4, 8.5, 11.95), (4.8, 9.3, 12.25), "foam", name="bulle2"),
    box((6, 4, 12.45), (6.8, 4.8, 12.7), "foam", name="bulle3"),
    box((2, 13, 6), (16, 14, 10), "paint_yellow", ("z", 22.5, (9, 13.5, 8)), name="planche"),
    box((2, 12.9, 7.6), (16, 14.1, 8.4), "paint_red", ("z", 22.5, (9, 13.5, 8)), name="bande"),
    box((14.5, 13.95, 6.3), (16, 14.2, 9.7), "paint_magenta", ("z", 22.5, (9, 13.5, 8)), name="nez"),
    box((4, 11, 7.6), (6, 13, 8.4), "paint_red", ("z", 22.5, (9, 13.5, 8)), name="derive"),
    box((12, 3, 1.5), (14, 5, 3.5), "paint_magenta", name="goutte1"),
    box((13.5, 6, 12), (15.5, 8, 14), "paint_green", name="goutte2"),
    box((0.5, 12, 12), (2, 13.5, 13.5), "paint_yellow", name="goutte3"),
    box((14.5, 9, 3), (15.5, 10, 4), "paint_blue", name="goutte4"),
]}

MODELS["peintre/aerosol"] = {"kind": "object", "cubes": [
    box((3, 0, 5), (9, 12, 11), "can", name="bombe"),
    box((2.8, 0, 4.8), (9.2, 1, 11.2), "can_dark", name="fond"),
    box((2.8, 1.8, 4.8), (9.2, 2.6, 11.2), "can_dark", name="cerclage"),
    box((2.9, 4, 4.9), (9.1, 9.5, 11.1), "paint_yellow", name="etiquette"),
    box((2.85, 8.6, 4.85), (9.15, 9.2, 11.15), "paint_red", name="etiquette_liseré"),
    box((4.5, 5, 11.05), (7.5, 8, 11.25), "paint_magenta", name="logo"),
    box((5.3, 5.8, 11.2), (6.7, 7.2, 11.35), "white", name="logo_coeur"),
    box((8.95, 3, 6), (9.15, 6, 7), "can_dark", name="bosse"),
    box((3.5, 12, 5.5), (8.5, 13.5, 10.5), "ferrule", name="epaule"),
    box((4.3, 13.5, 6.3), (7.7, 14, 9.7), "iron_dark", name="bague"),
    box((5, 14, 7), (7, 15.5, 9), "nozzle", name="valve"),
    box((7, 14.3, 7.5), (8.5, 15.3, 8.5), "nozzle", name="buse"),
    box((9, 12.5, 6), (12, 15.5, 10), "paint_magenta", name="nuage1"),
    box((11, 13.5, 4.5), (14, 16, 7.5), "paint_green", name="nuage2"),
    box((11.5, 11, 8.5), (14.5, 13.5, 11.5), "paint_blue", name="nuage3"),
    box((13.5, 14.5, 7), (15.5, 16.5, 9), "paint_yellow", name="nuage4"),
    box((10, 15.5, 8), (11.2, 16.7, 9.2), "paint_blue", name="particule1"),
    box((14.8, 12, 9.5), (15.6, 12.8, 10.3), "paint_magenta", name="particule2"),
    box((14, 10, 4), (15.5, 11.5, 5.5), "paint_red", name="goutte"),
    box((4, -0.01, 11.2), (5.5, 3, 11.5), "paint_magenta", name="coulure"),
]}

# =================================================================================================
#  COMMUN — médaillon du sélecteur de classe
# =================================================================================================
def _octagon(x0, y0, x1, y1, z0, z1, mat, name):
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    return [box((x0, y0, z0), (x1, y1, z1), mat, name=name),
            box((x0, y0, z0), (x1, y1, z1), mat, ("z", 45, (cx, cy, (z0 + z1) / 2)), name=name + "_45")]


def _sword(angle, name):
    o = (8, 8, 9.7)
    return [
        box((7.3, 1, 9.4), (8.7, 15, 10), "steel_edge", ("z", angle, o), name=name + "_lame"),
        box((7.8, 1.5, 9.95), (8.2, 13, 10.1), "iron", ("z", angle, o), name=name + "_gorge"),
        box((5.6, 13, 9.3), (10.4, 14, 10.1), "gold", ("z", angle, o), name=name + "_garde"),
        box((7.4, 14, 9.45), (8.6, 16.5, 9.95), "leather_dark", ("z", angle, o), name=name + "_poignee"),
        box((7.2, 16.5, 9.4), (8.8, 17.6, 10), "gold", ("z", angle, o), name=name + "_pommeau"),
    ]


MODELS["selecteur"] = {"kind": "object", "cubes": [
    *_octagon(1.5, 1.5, 14.5, 14.5, 7, 9, "gold", "medaillon"),
    *_octagon(2.5, 2.5, 13.5, 13.5, 6.8, 9.2, "gold_dark", "rebord"),
    *_octagon(3.5, 3.5, 12.5, 12.5, 6.6, 9.4, "blood_dark", "fond"),
    *[box((7.4, y, 9.15), (8.6, y + 1.2, 9.45), "gold", name=f"clou{i}") for i, y in enumerate((1.9, 12.9))],
    *[box((x, 7.4, 9.15), (x + 1.2, 8.6, 9.45), "gold", name=f"clou_l{i}") for i, x in enumerate((1.9, 12.9))],
    *_sword(45, "epee1"),
    *_sword(-45, "epee2"),
    box((6.4, 6.4, 10), (9.6, 9.6, 10.6), "fire", name="gemme"),
    box((6.4, 6.4, 10), (9.6, 9.6, 10.6), "fire", ("z", 45, (8, 8, 10.3)), name="gemme_45"),
    box((7.2, 7.2, 10.5), (8.8, 8.8, 10.8), "fire_core", name="gemme_eclat"),
]}

# Classes : identifiant -> (modèle de l'icône, couleur principale, couleur secondaire)
CLASSES = {
    "berserker": ("berserker/hache", "#c42626", "#ffb347"),
    "faucheur": ("faucheur/faux", "#9a4ae0", "#6fe3ff"),
    "colosse": ("colosse/gantelet", "#8d8b88", "#ff9d2e"),
    "marionnettiste": ("marionnettiste/croix", "#b0182f", "#e8b73e"),
    "peintre": ("peintre/pinceau", "#2f7bea", "#ffd23f"),
}

# Difficulté de prise en main (1 à 3), comme SmashBrosClass.difficulty côté plugin : le menu range
# les cartes de la plus simple à la plus dure et dessine les étoiles.
DIFFICULTY = {"berserker": 1, "colosse": 1, "peintre": 2, "marionnettiste": 3, "faucheur": 3}
