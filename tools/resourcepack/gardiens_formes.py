"""
Formes des gardiens des donjons (forme initiale des .bbmodel guard__*.bbmodel, qui font foi ensuite).

Repère : pixels (16 = un bloc), pieds en y = 0, centré en x et z, FACE VERS −Z, main droite en +X.
Une créature = des pièces mobiles ; chaque pièce a un pivot (son articulation) et parfois une pièce mère
(« parent » : la tête et les bras suivent le corps) et un angle de repos (« rest », degrés : bras tendus...).
Noms de pièces compris par le plugin : body, head, arm_r, arm_l, leg_* (jambes, alternées), sleg_r1..4 / sleg_l1..4 et stip_* (cuisses et bouts
des pattes d'araignée), neck (cou de serpent), tail (queue), fx (effet d'une compétence, pièce unique).
"""
from __future__ import annotations

import math

import models as sm


def M(color: str, pattern: str = "flat") -> str:
    name = f"g{color.lstrip('#')}_{pattern}"
    sm.PALETTE.setdefault(name, (color, pattern))
    return name


def c(x0, y0, z0, x1, y1, z1, mat, rot=None):
    return {"from": [min(x0, x1), min(y0, y1), min(z0, z1)], "to": [max(x0, x1), max(y0, y1), max(z0, z1)],
            "mat": mat, "rot": rot}


def mx(k: dict) -> dict:
    """Symétrique gauche/droite (plan x = 0)."""
    rot = None
    if k["rot"]:
        axis, ang, org = k["rot"]
        rot = (axis, ang if axis == "x" else -ang, (-org[0], org[1], org[2]))
    return {"from": [-k["to"][0], k["from"][1], k["from"][2]], "to": [-k["from"][0], k["to"][1], k["to"][2]],
            "mat": k["mat"], "rot": rot}


def both(*cubes):
    return [k for q in cubes for k in (q, mx(q))]


def side(s, *cubes):
    return [k if s > 0 else mx(k) for k in cubes]


def new(scale=1.0, **kw) -> dict:
    return {"scale": scale, "parts": {}, **kw}


def part(S, name, pivot, cubes, parent=None, rest=None):
    S["parts"][name] = {"pivot": tuple(pivot), "cubes": list(cubes), "parent": parent, "rest": rest}


def add(S, name, *cubes):
    fit = (S.get("fit") or {}).get(name)
    for k in cubes:
        for q in (k if isinstance(k, list) else [k]):
            S["parts"][name]["cubes"].append(refit(q, fit) if fit else q)


def refit(k: dict, fit) -> dict:
    """
    Accessoire dessiné pour l'humanoïde carré, recalé sur une autre silhouette. fit = (échelle, décalage) par axe ;
    un décalage en x donné comme « miroir » (tuple à un élément) suit le côté du cube (bras droit ou gauche).
    """
    scale, shift = fit
    sx = 1 if (k["from"][0] + k["to"][0]) >= 0 else -1

    def move(v):
        return [v[i] * scale[i] + (shift[i][0] * sx if isinstance(shift[i], tuple) else shift[i]) for i in range(3)]

    a, b = move(k["from"]), move(k["to"])
    out = dict(k, **{"from": [min(a[i], b[i]) for i in range(3)], "to": [max(a[i], b[i]) for i in range(3)]})
    if k.get("rot"):
        out["rot"] = (k["rot"][0], k["rot"][1], tuple(move(list(k["rot"][2]))))
    return out


def ring(r, y0, y1, t, mat, mat2=None):
    """Anneau octogonal à plat, rayon extérieur r, épaisseur t."""
    h = r * math.tan(math.radians(22.5)) + 0.15
    out = []
    for a, b in ((r - t, r), (-r, -r + t)):
        out.append(c(-h, y0, a, h, y1, b, mat))
        out.append(c(a, y0, -h, b, y1, h, mat))
        out.append(c(-h, y0, a, h, y1, b, mat2 or mat, rot=("y", 45, (0, 0, 0))))
        out.append(c(a, y0, -h, b, y1, h, mat2 or mat, rot=("y", 45, (0, 0, 0))))
    return out


# ── Couleurs communes ────────────────────────────────────────────────────────────────────────
DARK = M("#17131d")
IRON, IRON_D = M("#b9bcc4", "metal"), M("#6f737c", "metal")
GOLD, GOLD_D = M("#e0b040", "metal"), M("#a8741c", "metal")
WOOD, WOOD_D, WOOD_L = M("#74462a", "wood"), M("#4a2c1a", "wood"), M("#a5703e", "wood")
STRING = M("#e8e2d0", "thread")
BONE, BONE_D = M("#e9dfc6", "bone"), M("#b7a98a", "bone")
E_RED, E_GREEN, E_YELLOW = M("#ff4a3a", "glow"), M("#7dff6a", "glow"), M("#ffd84a", "glow")
E_BLUE, E_VIOLET, E_WHITE, E_ORANGE = M("#7fd8ff", "glow"), M("#c084fc", "glow"), M("#f4f8ff", "glow"), M("#ff9a3a", "glow")


# ============================================================================================
#  Humanoïdes (zombie, squelette, illageois...) : base commune, déclinée par thème
# ============================================================================================

def humanoid(skin, shirt, pants, eye, *, bony=False, scale=0.97, arms=0, sleeve=True, mouth=True):
    S = new(scale)
    if bony:
        body = [c(-1, 12, -1, 1, 24, 1, skin), c(-4, 12, -1.5, 4, 14, 1.5, skin), c(-5, 22.4, -1.5, 5, 24, 1.5, skin)]
        body += [c(-3.6, y, -2, 3.6, y + 1.4, 2, skin) for y in (15.6, 18, 20.4)]
    else:
        body = [c(-4, 12, -2, 4, 24, 2, shirt)]
    part(S, "body", (0, 12, 0), body)
    head = [c(-4, 24, -4, 4, 32, 4, skin)]
    head += both(c(1, 27.6, -4.25, 3, 29, -4, DARK if bony else eye), c(1.6, 28, -4.4, 2.6, 28.8, -4.2, eye))
    if mouth:
        head.append(c(-2, 25.2, -4.2, 2, 26, -4, DARK))
    if bony:
        head.append(c(-0.6, 26.4, -4.2, 0.6, 27.4, -4, DARK))
    part(S, "head", (0, 24, 0), head, parent="body")
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        if bony:
            cubes = side(s, c(4.6, 12, -1, 6.6, 24, 1, skin))
        else:
            cubes = side(s, c(4, 18, -2, 8, 24, 2, shirt if sleeve else skin), c(4, 12, -2, 8, 18, 2, skin))
        part(S, name, (5.6 * s if bony else 6 * s, 22.5, 0), cubes, parent="body", rest=[arms, 0, 0])
    for name, s in (("leg_r", 1), ("leg_l", -1)):
        cubes = side(s, c(1, 0, -1, 3, 12, 1, skin), c(0.6, 0, -2.4, 3.4, 1.2, 1, skin)) if bony else \
            side(s, c(0.02, 0, -2, 4, 12, 2, pants))
        part(S, name, (2 * s, 12, 0), cubes)
    return S


# Accessoires (dans la pose de repos : bras le long du corps, la lame part vers l'avant depuis la main)
def sword(S, blade=IRON, hilt=WOOD_D, arm="arm_r", s=1, long=11):
    add(S, arm, side(s, c(5.3, 12.2, -1.2, 6.7, 13.8, 1.2, hilt), c(4.2, 11.8, -2.6, 7.8, 14.2, -1.6, GOLD_D),
                     c(5.5, 12.3, -2.6 - long, 6.5, 13.7, -2.6, blade)))


def axe(S, head=IRON, s=1):
    add(S, "arm_r", side(s, c(5.5, 12.4, -11, 6.5, 13.6, 1, WOOD), c(5.4, 10, -11.6, 6.6, 16.4, -8.4, head),
                         c(5.6, 9.2, -10.8, 6.4, 17.2, -9.2, IRON_D)))


def pickaxe(S, head=IRON, s=1):
    add(S, "arm_r", side(s, c(5.5, 12.4, -12, 6.5, 13.6, 1, WOOD), c(5.4, 8.4, -11.6, 6.6, 17.6, -10, head),
                         c(5.5, 7.4, -10.6, 6.5, 9, -9.2, head), c(5.5, 17, -10.6, 6.5, 18.6, -9.2, head)))


def bow(S, wood=WOOD, s=-1):
    arm = "arm_l" if s < 0 else "arm_r"
    x = 5.6
    add(S, arm, side(s, c(x - .5, 11.4, -6, x + .5, 12.4, 6, wood), c(x - .5, 12.2, -8, x + .5, 13.2, -5.6, wood),
                     c(x - .5, 12.2, 5.6, x + .5, 13.2, 8, wood), c(x - .15, 13.4, -7.6, x + .15, 13.7, 7.6, STRING)))


def crossbow(S, s=1):
    add(S, "arm_r", side(s, c(5.4, 12.2, -9, 6.6, 13.8, 1, WOOD_D), c(1.5, 12.6, -8.6, 10.5, 13.4, -7.4, WOOD),
                         c(1.7, 12.9, -7.4, 10.3, 13.1, -4, STRING), c(5.7, 13.8, -8, 6.3, 14.2, -1, IRON)))


def trident(S, metal, s=1):
    add(S, "arm_r", side(s, c(5.6, 12.6, -16, 6.4, 13.4, 6, metal), c(3.6, 12.5, -17, 8.4, 13.5, -16, metal),
                         c(5.5, 12.5, -21, 6.5, 13.5, -17, metal), c(3.6, 12.5, -20, 4.4, 13.5, -17, metal),
                         c(7.6, 12.5, -20, 8.4, 13.5, -17, metal)))


def claws(S, mat=BONE):
    for arm, s in (("arm_r", 1), ("arm_l", -1)):
        add(S, arm, side(s, *[c(x, 9.8, -1.8 + i * 1.4, x + .7, 12, -1.1 + i * 1.4, mat)
                              for i, x in enumerate((4.2, 5.6, 7.1))]))


def hood(S, mat):
    add(S, "head", c(-4.6, 31.2, -4.6, 4.6, 32.8, 4.7, mat), c(-4.6, 23, 3.7, 4.6, 32.8, 4.8, mat),
        both(c(3.9, 23.6, -3.4, 4.7, 32, 4.7, mat)), c(-4.6, 30, -5.2, 4.6, 32.8, -4.4, mat))


def helmet(S, mat, crest=None):
    add(S, "head", c(-4.5, 29.4, -4.5, 4.5, 32.7, 4.5, mat), c(-0.7, 26.4, -4.7, 0.7, 29.6, -4.2, mat),
        both(c(3.9, 25, -1, 4.6, 29.6, 4.5, mat)))
    if crest:
        add(S, "head", c(-0.8, 32.6, -4, 0.8, 35.4, 4.6, crest))


def lamp(S):
    add(S, "head", c(-1.4, 30, -5.6, 1.4, 32.4, -4.4, IRON_D), c(-0.9, 30.4, -5.9, 0.9, 32, -5.5, E_YELLOW))


def brim_hat(S, mat, band=None, tall=3.5, brim=7):
    add(S, "head", c(-brim, 31.6, -brim, brim, 32.6, brim, mat), c(-4.2, 32.6, -4.2, 4.2, 32.6 + tall, 4.2, mat))
    if band:
        add(S, "head", c(-4.35, 32.6, -4.35, 4.35, 33.6, 4.35, band))


def bandana(S, mat):
    add(S, "head", c(-4.3, 29.6, -4.3, 4.3, 32.4, 4.3, mat), c(3.4, 27, 4.2, 5, 30.4, 5, mat))


def ears(S, mat, long=5):
    add(S, "head", both(c(4, 27, -1, 4 + long, 29.4, 0, mat, rot=("z", 22.5, (4, 28, 0)))))


def nose(S, mat, long=2.4):
    add(S, "head", c(-1, 25.4, -4 - long, 1, 28, -4, mat))


def tatters(S, mat):
    """Lambeaux qui pendent du torse, devant et derrière."""
    add(S, "body", c(-4.2, 9, -2.3, -1, 13, -2, mat), c(0.4, 7.6, -2.3, 4.2, 13, -2, mat),
        c(-4.2, 8.2, 2, 0, 13, 2.3, mat), c(1.4, 10, 2, 4.2, 13, 2.3, mat))


def belt(S, mat, buckle=GOLD):
    add(S, "body", c(-4.2, 12.2, -2.2, 4.2, 13.8, 2.2, mat), c(-1, 12, -2.5, 1, 14, -2.1, buckle))


def scarf(S, mat):
    add(S, "body", c(-4.3, 22.6, -2.4, 4.3, 24.4, 2.4, mat), c(1, 16.5, -2.6, 3, 23, -2.2, mat))


def robe(S, mat, trim=None):
    """Robe longue : pans autour des jambes, accrochés au corps."""
    add(S, "body", c(-4.4, 2, -2.5, 4.4, 12.4, -2.1, mat), c(-4.4, 1, 2.1, 4.4, 12.4, 2.5, mat),
        both(c(4, 1.6, -2.5, 4.5, 12.4, 2.5, mat)))
    if trim:
        add(S, "body", c(-4.5, 2, -2.7, 4.5, 3.2, -2.4, trim))


def growth(S, mat, mat2=None):
    """Excroissances (champignons, coraux, mousse) sur l'épaule et la tête."""
    add(S, "body", c(-5.4, 23, -1.4, -2.6, 25.4, 1.4, mat), c(2.4, 17, -2.6, 4.4, 19, -2, mat2 or mat))
    add(S, "head", c(1, 32, -1, 3.6, 33.6, 1.6, mat), c(-3, 32, 0.6, -1, 33, 2.6, mat2 or mat))


def fin(S, mat):
    add(S, "head", c(-0.5, 30, -3, 0.5, 35, 4.6, mat), both(c(4, 26.4, 0, 6.4, 30, 0.6, mat)))


def antlers(S, mat):
    add(S, "head", both(c(2.4, 32, -0.6, 3.6, 36.5, 0.6, mat), c(3.4, 34, -0.5, 6.4, 35, 0.5, mat),
                        c(5.4, 34.8, -0.5, 6.4, 37.4, 0.5, mat)))


def wraps(S, mat):
    """Bandelettes en travers du torse et de la tête."""
    add(S, "body", c(-4.2, 19, -2.2, 4.2, 20.4, 2.2, mat), c(-4.2, 15, -2.2, 4.2, 16, 2.2, mat))
    add(S, "head", c(-4.2, 29.6, -4.2, 4.2, 30.8, 4.2, mat), c(-4.2, 24.4, -4.2, 4.2, 25, 4.2, mat))


def stripes(S, mat):
    add(S, "body", *[c(-4.15, y, -2.15, 4.15, y + 1.2, 2.15, mat) for y in (14.4, 17.6, 20.8)])


def blend(a: str, b: str, k: float) -> str:
    """Couleur entre a et b (k = part de b)."""
    pa, pb = (tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) for h in (a, b))
    return "#" + "".join(f"{round(pa[i] + (pb[i] - pa[i]) * k):02x}" for i in range(3))


def block_zombie(skin, shirt, pants, eye, **kw):
    """L'ancien zombie carré : il reste la base des créatures qui n'ont rien d'un cadavre (ronce du Saule)."""
    return humanoid(M(skin), M(shirt, "cloth"), M(pants, "cloth"), eye, arms=78, **kw)


# ── Morts-vivants décharnés (style retenu le 2026-12-02) : mêmes 6 pièces, silhouette de cadavre ──────────────
SIDES = ("north", "east", "south", "west")
# Accessoires de l'humanoïde carré recalés : tête plus petite et plus haute, torse plus long, main plus bas
GAUNT_FIT = {
    "head": ((0.69, 0.7625, 0.8), (0, 30.9 - 24 * 0.7625, 0.1)),
    "body": ((1.03, 14 / 12, 1.1), (0, 14 - 12 * 14 / 12, 0)),
    "arm_r": ((1, 1, 1), ((-0.6,), -3.4, 0)),
    "arm_l": ((1, 1, 1), ((-0.6,), -3.4, 0)),
}


def torn(*a):
    """Pan de tissu déchiré : seules ses faces verticales existent, le bas est découpé par la texture."""
    k = c(*a)
    k["faces"] = SIDES
    return k


def gaunt_skull(F, FJ, G, eye, teeth=BONE):
    """Crâne en plusieurs volumes : arcade qui avance, orbites sombres, pommettes, mâchoire pendante."""
    return [c(-2.6, 32.6, -2.9, 2.6, 36.2, 2.9, F), c(-2.1, 36.2, -2.4, 2.1, 37, 2.5, F),
            c(-2.1, 32.8, 2.9, 2.1, 35.8, 3.5, F), c(-2.0, 30.9, -3.0, 2.0, 32.6, 0.5, F),
            c(-2.7, 34.3, -3.3, 2.7, 35.1, -2.9, F), c(-0.5, 32.6, -3.3, 0.5, 34.3, -2.9, F),
            *both(c(0.5, 32.9, -3.05, 2.2, 34.3, -2.85, DARK), c(1.2, 33.4, -3.12, 1.55, 33.75, -3.0, eye),
                  c(1.9, 32.2, -3.2, 2.9, 33.0, -1.2, F), c(1.7, 29, -0.6, 2.3, 32, 0.9, F),
                  c(2.6, 33, -0.4, 3.0, 34.4, 0.5, F)),
            c(-0.45, 32.0, -3.12, 0.45, 32.7, -2.95, DARK),
            c(-1.5, 30.5, -3.05, 1.5, 31.0, -2.6, teeth), c(-1.6, 29.3, -2.8, 1.6, 30.9, -0.4, G),
            c(-1.8, 28.5, -3.0, 1.8, 29.4, 0.3, FJ), c(-1.3, 29.4, -2.95, 1.3, 29.8, -2.6, teeth)]


def zombie(skin, shirt, pants, eye, *, scale=0.92, sleeve=True, mouth=True):
    """
    Cadavre décharné : torse nu aux côtes en relief, ventre creusé, bras longs, dos voûté, pantalon en loques.
    « skin » teinte la chair du donjon ; « sleeve » garde des restes de chemise ; « mouth » n'a plus d'effet.
    """
    flesh = blend(skin, "#d9b9a6", 0.5)
    F, FB = M(flesh, "flesh:-0.12"), M(flesh, "flesh:0.02")
    FH, FJ = M(flesh, "flesh:0.3"), M(flesh, "flesh:0.36")
    FD = M(blend(flesh, "#6a3a3a", 0.55), "flesh:0.22")
    G = M("#601012", "gore")
    P, PT = M(pants, "rags"), M(pants, "rags:torn")
    S = new(scale, density=4)
    body = [c(-3.8, 13.2, -2, 3.8, 15.6, 2, P),
            *both(c(2.6, 15.6, -1.9, 3.9, 16.8, 1.6, F)),
            c(-2.3, 15.6, -1.2, 2.3, 20.4, 1.3, FB),
            c(-3.2, 20, -1.5, 3.2, 27, 1.7, FD),
            c(-0.6, 20.8, -2.2, 0.6, 27, -1.9, FJ),
            c(-0.6, 15.6, 1.6, 0.6, 28, 2.2, F),
            c(-4.9, 26.6, -1.6, 4.9, 28.2, 1.6, F),
            *both(c(4.3, 25.6, -1.5, 6.3, 28.4, 1.5, F)),
            c(-1.1, 28, -1, 1.1, 30.6, 1.1, FJ)]
    body += [c(-hw, y, -2.0, hw, y + 0.9, 1.9, FH if y > 23 else F)
             for y, hw in ((20.4, 3.5), (22, 3.8), (23.6, 4.0), (25.2, 4.1))]
    body += [c(-0.9, y, 1.9, 0.9, y + 0.9, 2.5, F) for y in (16.4, 18.6, 20.8, 23, 25.2)]
    if sleeve:
        T = M(shirt, "rags:torn")
        body += [c(-5.1, 27.7, -2.4, 5.1, 28.5, 2.4, M(shirt, "rags")),
                 *both(torn(2.3, 19.5, -2.6, 4.4, 27.8, -2.3, T), torn(3.0, 24.4, -2.5, 6.6, 28.5, 2.5, T)),
                 torn(-4.3, 16.5, 2.55, 4.3, 27.8, 2.8, T)]
    part(S, "body", (0, 14, 0), body, rest=[-12, 0, 0])
    part(S, "head", (0, 30, 0), gaunt_skull(F, FJ, G, eye), parent="body", rest=[14, 0, 6])
    for name, s, rest in (("arm_r", 1, [30, 0, 7]), ("arm_l", -1, [22, 0, -7])):
        cubes = side(s, c(4.6, 18.5, -0.9, 6.3, 26.5, 0.9, F), c(4.4, 17.6, -1.1, 6.5, 19, 1.1, F),
                     c(4.7, 10.5, -0.8, 6.1, 17.8, 0.8, FB), c(4.4, 8.6, -1.1, 6.4, 10.6, 0.9, FH),
                     *[c(x, 6.2, -0.9, x + 0.5, 8.7, -0.3, FH) for x in (4.4, 5.15, 5.9)],
                     c(6.3, 7.4, 0, 6.8, 9, 0.5, FH))
        part(S, name, (5.4 * s, 27, 0), cubes, parent="body", rest=rest)
    for name, s, hem in (("leg_r", 1, 5.2), ("leg_l", -1, 2.6)):
        cubes = side(s, c(0.5, 7.5, -1.7, 3.7, 14, 1.7, P), torn(0.3, hem, -1.9, 3.9, 8, 1.9, PT),
                     c(1.2, 1, -1, 3, 8, 1, F), c(1, 7, -1.4, 3.2, 8.6, 1.2, F), c(1, 0, -3.4, 3.2, 1.2, 1.2, FB))
        part(S, name, (2.1 * s, 14, 0), cubes)
    S["fit"] = GAUNT_FIT
    return S


def skeleton(bone, eye, bone_pattern="bone", *, scale=0.92, rags=None):
    """
    Squelette en haillons : cage thoracique ouverte, restes de chair, mèches de cheveux. « bone » teinte les os du
    donjon, « rags » ses haillons (sinon un gris-vert tiré de la couleur des os) ; « bone_pattern » n'a plus d'effet.
    """
    tint = blend(bone, "#d6c9a4", 0.5)
    rags = rags or blend(bone, "#4a5a48", 0.7)
    B, BB = M(tint, "oldbone:-0.2"), M(tint, "oldbone:0.16")
    F = M("#b98a6e", "flesh:0.2")
    G = M("#601012", "gore")
    R, RT = M(rags, "rags"), M(rags, "rags:torn")
    HAIR = M("#cfcabd", "rags:torn")
    S = new(scale, density=4)
    body = [c(-3.6, 13.4, -1.5, 3.6, 15.8, 1.5, B),
            torn(-3.8, 8.6, -1.9, 3.8, 15.9, -1.6, RT), torn(-3.8, 10, 1.6, 3.8, 15.9, 1.9, RT),
            c(-0.8, 15.8, 0.2, 0.8, 28.4, 1.8, B), c(-0.7, 21, -2.4, 0.7, 27, -1.9, B),
            c(-1.8, 17.5, -0.8, 1.8, 22.5, 0.3, G),
            c(-5, 26.8, -1.2, 5, 28, 1.2, B), c(-5.2, 27.6, -2.5, 5.2, 28.6, 2.5, R),
            *both(torn(2.2, 18.5, -2.7, 4.4, 27.7, -2.4, RT), torn(2.6, 23.5, -2.6, 6.7, 28.5, 2.6, RT)),
            torn(-4.3, 14.5, 2.2, 4.3, 27.7, 2.5, RT),
            c(-0.7, 28, -0.6, 0.7, 30.6, 0.8, B)]
    for y in (19.6, 21.4, 23.2, 25):
        body += both(c(0.7, y, -2.2, 4.0, y + 0.9, -1.5, BB), c(3.3, y, -2.2, 4.0, y + 0.9, 2, B),
                     c(0.8, y, 1.4, 4, y + 0.9, 2, B))
    part(S, "body", (0, 14, 0), body, rest=[-8, 0, 0])
    head = gaunt_skull(B, BB, G, eye, B) + [torn(-2.3, 31.2, 3.5, 2.3, 36.6, 3.7, HAIR),
                                            *both(torn(2.6, 32.2, 0.6, 2.8, 36.2, 3.3, HAIR)),
                                            torn(-2.2, 36.2, 0.2, 2.2, 37.25, 2.7, HAIR)]
    part(S, "head", (0, 30, 0), head, parent="body", rest=[8, 0, -5])
    for name, s, rest in (("arm_r", 1, [22, 0, 7]), ("arm_l", -1, [84, 0, 0])):       # bras gauche : l'arc, tendu
        cubes = side(s, c(4.9, 18.6, -0.7, 6.1, 26.6, 0.7, B), c(4.6, 17.7, -1, 6.4, 19, 1, B),
                     c(4.95, 10.5, -0.6, 6.05, 17.8, 0.6, B), c(4.5, 8.7, -1, 6.4, 10.6, 0.8, BB),
                     *[c(x, 6.4, -0.8, x + 0.45, 8.8, -0.3, BB) for x in (4.5, 5.2, 5.9)],
                     torn(4.5, 20.5, -1.1, 6.5, 27.2, 1.1, RT))
        part(S, name, (5.4 * s, 27, 0), cubes, parent="body", rest=rest)
    for name, s in (("leg_r", 1), ("leg_l", -1)):
        cubes = side(s, c(1.3, 7.6, -0.8, 2.9, 14, 0.8, B), c(1.1, 6.8, -1.1, 3.1, 8.2, 1.1, B),
                     c(1.5, 1, -0.7, 2.7, 7, 0.7, B), c(1.1, 0, -3.2, 3.1, 1, 1, BB))
        cubes += side(s, torn(0.9, 7.8, -1.3, 3.3, 14, 1.3, RT)) if s > 0 else side(s, c(1.3, 3, -0.9, 2.9, 5.6, 0.9, F))
        part(S, name, (2.1 * s, 14, 0), cubes)
    S["fit"] = GAUNT_FIT
    return S


def illager(skin, coat, pants, eye, **kw):
    S = humanoid(M(skin), M(coat, "cloth"), M(pants, "cloth"), eye, **kw)
    add(S, "head", c(-4, 32, -4, 4, 34, 4, M(skin)))        # front haut des illageois
    return S


def minions() -> dict:
    out = {}

    # Chambre des Secrets : pierre humide et vert serpent
    S = skeleton("#cfe0c0", E_GREEN); bow(S, WOOD_D); scarf(S, M("#1f6a3a", "cloth")); out["ch_squelette"] = S
    S = zombie("#8fae7f", "#16261c", "#101a14", E_GREEN); sword(S, M("#9fd8a8", "metal")); robe(S, M("#16261c", "cloth"), M("#b9bcc4", "metal"))
    hood(S, M("#16261c", "cloth")); out["ch_zombie"] = S
    # Cimetière : terre et linceuls
    S = zombie("#7d8f62", "#6b5a44", "#4a3c2e", E_YELLOW); tatters(S, M("#8a7a60", "cloth")); claws(S)
    add(S, "head", c(-4.2, 30.6, -4.2, 4.2, 32.3, 4.2, M("#4a3a28", "stone"))); out["ci_zombie"] = S
    S = skeleton("#cdc6b4", E_YELLOW); bow(S); hood(S, M("#57534e", "cloth")); tatters(S, M("#57534e", "cloth")); out["ci_squelette"] = S
    S = zombie("#b9a27a", "#d8cfb6", "#a8987a", E_ORANGE); wraps(S, M("#efe6cc", "cloth")); claws(S, BONE_D); out["ci_goule"] = S
    # Maison des Gaunt : noblesse pourrie, vert-noir
    S = zombie("#9aa58c", "#243b2a", "#1c1c22", E_GREEN); sword(S, IRON_D); belt(S, M("#0f1612", "leather"), M("#3fd27a", "crystal"))
    add(S, "body", c(-4.2, 21, -2.3, 4.2, 24.2, -2, M("#d9d2bc", "cloth"))); out["ga_zombie"] = S
    S = illager("#a9b4a0", "#1f2a24", "#16161c", E_GREEN); axe(S, IRON_D); hood(S, M("#131a16", "cloth")); nose(S, M("#98a290"))
    robe(S, M("#1f2a24", "cloth"), M("#3fd27a", "crystal")); out["ga_possede"] = S
    # Mine des gobelins
    gob = "#8fb05a"
    S = illager(gob, "#7a4a2a", "#3c3a44", E_YELLOW); axe(S, GOLD); ears(S, M(gob)); nose(S, M("#7c9c4c"), 3.4)
    belt(S, M("#3a2616", "leather")); helmet(S, IRON_D); out["mi_gobelin"] = S
    S = illager(gob, "#3d4a6a", "#2c2a34", E_YELLOW); crossbow(S); ears(S, M(gob)); nose(S, M("#7c9c4c"), 3.4)
    bandana(S, M("#a83232", "cloth")); out["mi_arbaletrier"] = S
    S = zombie("#8c9a8a", "#5a5148", "#3a3630", E_ORANGE); pickaxe(S); helmet(S, M("#c9a23a", "metal")); lamp(S)
    belt(S, M("#3a2616", "leather")); out["mi_mineur"] = S
    # Cabane hurlante : givre et poussière
    S = skeleton("#bcd0dc", E_BLUE); bow(S, M("#8aa0b0", "wood")); hood(S, M("#5c6f80", "cloth")); tatters(S, M("#5c6f80", "cloth"))
    add(S, "body", both(c(4.4, 23.6, -1, 6.4, 25.6, 1, M("#dff4ff", "crystal")))); out["cb_spectre"] = S
    S = zombie("#8d8478", "#5b5148", "#3f3832", E_RED, sleeve=False); claws(S, M("#2a2622", "bone"))
    add(S, "head", both(c(2.4, 31.4, -1, 4.2, 34.4, 0.4, M("#6f665a", "fur"))), c(-2, 24.6, -5.6, 2, 27.4, -4, M("#7b7266", "fur")))
    add(S, "body", c(-4.3, 18, -2.3, 4.3, 24.3, 2.3, M("#6f665a", "fur"))); out["cb_goule"] = S
    # Saule cogneur : écorce et feuilles
    S = block_zombie("#7a5a38", "#5f4428", "#4a3520", E_YELLOW, sleeve=False, mouth=False)
    for p in S["parts"].values():
        for k in p["cubes"]:
            if k["mat"] in (M("#7a5a38"), M("#5f4428", "cloth"), M("#4a3520", "cloth")):
                k["mat"] = M("#6b4a2c", "wood")
    growth(S, M("#6fa03a", "cloth"), M("#8cc04a", "cloth"))
    add(S, "arm_r", c(4.6, 9, -1, 5.6, 12, 0, M("#4a3520", "wood")), c(6.4, 8, 0.2, 7.4, 12, 1.2, M("#4a3520", "wood")))
    add(S, "arm_l", c(-5.6, 9, -1, -4.6, 12, 0, M("#4a3520", "wood")), c(-7.4, 8, 0.2, -6.4, 12, 1.2, M("#4a3520", "wood")))
    add(S, "head", c(-2.4, 32, -2, -1.4, 35, -1, M("#4a3520", "wood")), c(-3.4, 34.4, -2.4, -0.4, 36.4, 0, M("#6fa03a", "cloth")))
    out["sa_ronce"] = S
    # Clairière des centaures : mousse et ramures
    S = skeleton("#b8c49a", E_GREEN); bow(S, M("#5f7a3a", "wood")); growth(S, M("#b0503a", "cloth"), M("#6fa03a", "cloth"))
    tatters(S, M("#5f7a3a", "cloth")); out["cl_moussu"] = S
    S = skeleton("#e2d8c0", E_ORANGE); bow(S, WOOD_L); antlers(S, M("#a08a66", "bone")); scarf(S, M("#8a5a2a", "leather")); out["cl_archer"] = S
    # Cabanes sur pilotis : marais
    S = zombie("#5f8a6a", "#3f5a40", "#2f4030", E_YELLOW, sleeve=False); growth(S, M("#3f7a3a", "cloth"), M("#9ab04a", "cloth"))
    tatters(S, M("#3f7a3a", "cloth")); claws(S, M("#2c3a2a", "bone")); out["pi_noye"] = S
    S = skeleton("#8a8468", E_GREEN, "stone"); bow(S, WOOD_D); growth(S, M("#5a4a30", "stone"), M("#9ab04a", "cloth"))
    brim_hat(S, M("#4a4030", "cloth"), tall=2, brim=6); out["pi_vaseux"] = S
    # Tombeau blanc : marbre et or
    S = skeleton("#f1eee6", E_WHITE, "andesite"); bow(S, GOLD); helmet(S, GOLD, M("#f4f8ff", "cloth")); belt(S, GOLD_D); out["to_garde"] = S
    S = zombie("#d9d4c6", "#f1eee6", "#d9d4c6", E_BLUE, mouth=False); wraps(S, M("#fbfaf4", "cloth")); wraps(S, M("#fbfaf4", "cloth"))
    add(S, "head", c(-4.3, 31, -4.3, 4.3, 32.6, 4.3, GOLD), c(-1, 32.4, -4.6, 1, 34.4, -3.6, M("#7fd8ff", "crystal")))
    add(S, "body", c(-4.3, 22, -2.3, 4.3, 24.2, 2.3, GOLD)); out["to_momie"] = S
    # Épave de Durmstrang : matelots noyés
    S = zombie("#5d8fa8", "#e6e6e6", "#27344a", E_BLUE); stripes(S, M("#8a2a2a", "cloth")); bandana(S, M("#8a2a2a", "cloth"))
    sword(S, IRON_D, long=8); growth(S, M("#3f8a7a", "cloth"), M("#d9d4c6", "bone")); out["ep_matelot"] = S
    # Village des Êtres de l'eau : écailles et corail
    S = zombie("#3f9a94", "#2f6f7a", "#2f6f7a", E_YELLOW, sleeve=False); fin(S, M("#e06a4a", "cloth")); trident(S, M("#e08a6a", "bone"))
    add(S, "body", c(-4.2, 20, -2.3, 4.2, 22, 2.3, M("#e8dcae", "bone")), c(-1.2, 17.6, -2.5, 1.2, 20, -2.1, M("#e06a4a", "crystal")))
    S["parts"]["arm_r"]["rest"] = [30, 0, 0]; out["vi_guerrier"] = S
    # Grotte inondée : cadavres blêmes
    S = zombie("#c9d2d0", "#8a9494", "#6c7676", E_WHITE, sleeve=False, mouth=False); tatters(S, M("#6c7676", "cloth")); claws(S, M("#e8eeee", "bone"))
    add(S, "head", c(-2.4, 24.6, -4.2, 2.4, 26.6, -4, DARK), c(-4.2, 30, -1, -2, 32.6, 4.3, M("#3a4444", "fur")))
    add(S, "body", *[c(-3, y, -2.2, 3, y + .8, -2, M("#aab4b2", "bone")) for y in (17, 19, 21)]); out["gr_inferius"] = S
    return out


# ============================================================================================
#  Araignées et sentinelle aquatique
# ============================================================================================

def spider(body, belly, leg, eye, scale=1.0, mark=None):
    S = new(scale)
    b, d, l = M(body, "fur"), M(belly, "fur"), M(leg, "fur")
    cubes = [c(-4, 4, -11, 4, 11, -3, b), c(-3, 5, -3, 3, 10, 3, d), c(-5.5, 4, 3, 5.5, 12.5, 15, b),
             c(-4.5, 12.5, 4.5, 4.5, 13.6, 13, d)]
    cubes += both(c(0.8, 8.6, -11.4, 2.4, 10, -11, eye), c(2.8, 7.4, -11.3, 3.8, 8.4, -11, eye),
                  c(0.6, 6.4, -11.3, 1.6, 7.4, -11, eye), c(0.6, 2.4, -12.4, 1.8, 5, -10.6, M("#1a1410", "bone")))
    if mark:
        cubes += [c(-1.2, 12.6, 5, 1.2, 13.9, 12.4, mark), c(-3.4, 12.6, 7.4, 3.4, 13.9, 9.4, mark)]
    part(S, "body", (0, 7, 2), cubes)
    # Huit pattes articulées : la cuisse (sleg) part de la hanche, le bout (stip) part du genou. Au repos elles sont
    # déployées en éventail (lacet de la cuisse) : les pattes avant vers l'avant, les pattes arrière vers l'arrière.
    for i, z in enumerate((-5, -1.6, 1.8, 5.2)):
        for s, tag in ((1, "r"), (-1, "l")):
            n = f"{tag}{i + 1}"
            part(S, f"sleg_{n}", (2.6 * s, 8, z),
                 side(s, c(2.6, 7, z - 1, 11.5, 9, z + 1, l, rot=("z", 22.5, (2.6, 8, z)))),
                 rest=[0, (40, 14, -14, -40)[i] * s, 0])
            part(S, f"stip_{n}", (11 * s, 12, z),
                 side(s, c(10.2, 0, z - 0.9, 12, 12.4, z + 0.9, l, rot=("z", -22.5, (11, 12, z)))),
                 parent=f"sleg_{n}")
    return S


def sentinel():
    """Poisson-sentinelle des Êtres de l'eau : corps cuirassé, œil unique, piquants de corail, queue."""
    S = new(1.0)
    sc, sp = M("#3f8a94", "stone"), M("#e06a4a", "bone")
    cubes = [c(-6, 1.5, -6, 6, 13.5, 6, sc), c(-4.4, 3, -6.8, 4.4, 12, -6, M("#2f6f7a", "stone")),
             c(-2.4, 5.4, -7.3, 2.4, 9.8, -6.7, E_WHITE), c(-1, 6.4, -7.6, 1, 8.8, -7.2, M("#c0271f", "glow"))]
    for x, z in ((-4, -4), (4, -4), (-4, 4), (4, 4)):
        cubes.append(c(x - .7, 13.5, z - .7, x + .7, 17.5, z + .7, sp))
        cubes.append(c(x - .7, -2.5, z - .7, x + .7, 1.5, z + .7, sp))
    cubes += both(c(6, 6.8, -2.6, 10, 8.2, -1.2, sp), c(6, 6.8, 1.2, 10, 8.2, 2.6, sp))
    part(S, "body", (0, 7.5, 0), cubes)
    part(S, "tail", (0, 7.5, 6), [c(-2.4, 5, 6, 2.4, 10, 10.5, sc), c(-1.4, 6, 10.5, 1.4, 9, 14.5, M("#2f6f7a", "stone")),
                                  c(-0.5, 2.5, 14, 0.5, 12.5, 18.5, sp)], parent="body")
    for p in S["parts"].values():                 # les piquants du dessous restent au-dessus du sol
        p["pivot"] = (p["pivot"][0], p["pivot"][1] + 3, p["pivot"][2])
        for k in p["cubes"]:
            k["from"][1] += 3
            k["to"][1] += 3
    return S


# ============================================================================================
#  Chefs
# ============================================================================================

def serpent_roi():
    """Chambre des Secrets : grand serpent lové, tête dressée à crête écarlate, regard jaune."""
    S = new(1.15)
    sk, be, cr = M("#2f7a4a", "stone"), M("#c9d8a0", "bone"), M("#c0271f", "cloth")
    coils = ring(11, 0, 4.5, 4.5, sk, M("#256a3e", "stone")) + ring(8, 4.5, 8.5, 4.2, sk, M("#256a3e", "stone"))
    coils += [c(-3, 8.5, -1, 3, 12, 5, sk), c(9, 0, 6, 15, 3, 9, sk, rot=("y", 22.5, (9, 0, 7))), c(14, 0, 3, 17, 2, 5.4, be)]
    part(S, "body", (0, 0, 0), coils)
    neck = [c(-2.6, 11, 0, 2.6, 19, 5, sk), c(-2.4, 18, -1.6, 2.4, 26, 3.2, sk), c(-2.2, 11.4, -0.5, 2.2, 25, 0.1, be),
            c(-2.3, 24.5, -3.4, 2.3, 30, 1.4, sk), c(-0.5, 14, 4.6, 0.5, 29, 6.2, cr)]
    part(S, "neck", (0, 11, 2.5), neck, parent="body")
    head = [c(-3.6, 28, -9, 3.6, 33, 0.5, sk), c(-3, 26.2, -8.4, 3, 28, -0.5, be), c(-2.6, 28.6, -12, 2.6, 31.6, -9, sk),
            c(-0.6, 33, -7, 0.6, 37.5, 1.5, cr), c(-0.5, 33, -9.4, 0.5, 35.4, -7, cr)]
    head += both(c(3.3, 30.4, -7, 3.9, 32, -4.6, E_YELLOW), c(3.5, 30.8, -6.3, 4.1, 31.6, -5.3, DARK),
                 c(1.4, 23.8, -8, 2.3, 26.4, -7, BONE), c(1.6, 30.9, -12.3, 2.2, 31.5, -11.9, DARK))
    part(S, "head", (0, 28.5, 0), head, parent="neck")
    return S


def matriarche():
    """Repaire d'Aragog : acromentule géante, abdomen marqué, pinces qui claquent, couronne d'yeux."""
    S = spider("#241c18", "#3a2c24", "#2c221c", E_RED, 1.35, mark=M("#c0271f", "glow"))
    fang = M("#e9dfc6", "bone")
    add(S, "body", both(c(1.4, 11, -9.6, 2.6, 12.4, -8.4, E_RED), c(3, 10.2, -7, 4.4, 11.4, -5.8, E_RED)),
        both(c(3, 12.5, 5, 4.6, 15.5, 6.6, fang), c(3.6, 12.5, 10, 5, 14.6, 11.4, fang)),
        c(-3, 5, 15, 3, 10.5, 17.4, M("#3a2c24", "fur")),
        both(c(5.4, 5, 5, 7.4, 8.6, 8.4, M("#e8e4d8", "cloth")), c(5.4, 6, 9.6, 7, 9, 12.4, M("#e8e4d8", "cloth"))))
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        part(S, name, (2.2 * s, 5, -10.5), side(s, c(1.2, 2.6, -15, 3.2, 6, -10.6, M("#2c221c", "fur")),
                                                c(1.6, 0.6, -16.4, 2.8, 3.4, -14.4, fang)), parent="body")
    return S


def fossoyeur():
    """Cimetière : fossoyeur mort-vivant, chapeau à large bord, long manteau, pelle et lanterne des âmes."""
    S = humanoid(M("#8f9c7a"), M("#2e2a30", "cloth"), M("#221f24", "cloth"), E_GREEN, scale=1.18)
    coat = M("#2e2a30", "cloth")
    robe(S, coat, M("#5a5148", "leather")); brim_hat(S, M("#1d1a20", "cloth"), M("#6b5a44", "leather"), tall=4.5, brim=7.5)
    belt(S, M("#3a2616", "leather"), IRON)
    add(S, "body", c(-4.4, 20, -2.5, -1, 24.3, -2.1, M("#3a343c", "cloth")), c(1, 20, -2.5, 4.4, 24.3, -2.1, M("#3a343c", "cloth")),
        c(-3, 24, 1.4, 3, 26, 2.8, coat))
    add(S, "head", c(-2.6, 23.4, -4.6, 2.6, 25.6, -3.6, M("#b7b0a0", "fur")))
    # pelle (main droite) : manche vers l'avant, fer au bout
    add(S, "arm_r", c(5.5, 12.4, -15, 6.5, 13.6, 4, WOOD), c(4, 12.6, -21, 8, 13.4, -15, IRON_D), c(4.4, 12.2, -15.4, 7.6, 13.8, -14.4, IRON))
    # lanterne (main gauche), flamme verte
    add(S, "arm_l", c(-6.4, 9.6, -0.4, -5.6, 12, 0.4, IRON_D), c(-7.6, 4, -1.6, -4.4, 5, 1.6, IRON_D), c(-7.6, 9, -1.6, -4.4, 9.8, 1.6, IRON_D),
        c(-7.1, 5, -1.1, -4.9, 9, 1.1, E_GREEN), *both_at(-6, c(1.3, 5, -1.5, 1.6, 9, -1.2, IRON_D), c(1.3, 5, 1.2, 1.6, 9, 1.5, IRON_D)))
    S["parts"]["arm_l"]["rest"] = [40, 0, 0]
    return S


def both_at(x, *cubes):
    """Paire symétrique autour de x (au lieu de 0)."""
    out = []
    for k in cubes:
        for q in (k, mx(k)):
            out.append({**q, "from": [q["from"][0] + x, *q["from"][1:]], "to": [q["to"][0] + x, *q["to"][1:]]})
    return out


def heritier_maudit():
    """Maison des Gaunt : spectre encapuchonné, robe en lambeaux qui flotte, bague maudite qui luit."""
    S = humanoid(M("#1a2420"), M("#20302a", "cloth"), M("#20302a", "cloth"), E_GREEN, scale=1.18, mouth=False)
    rb, dk = M("#20302a", "cloth"), M("#121a16", "cloth")
    hood(S, dk)
    add(S, "head", c(-3.6, 24.4, -4.3, 3.6, 31, -4.05, DARK), both(c(1.2, 27.6, -4.6, 3.2, 28.8, -4.3, E_GREEN)))
    add(S, "body", c(-5, 4, -2.6, 5, 12.4, 2.6, rb), c(-4.4, 21.6, -2.5, 4.4, 24.3, 2.5, dk),
        c(-1.2, 16, -2.5, 1.2, 21, -2.1, M("#3fd27a", "crystal")), c(-0.5, 12.4, -2.5, 0.5, 16, -2.1, IRON_D))
    for name, s in (("leg_r", 1), ("leg_l", -1)):          # pas de jambes : des pans de robe déchirés
        S["parts"][name]["cubes"] = side(s, c(0.4, 1, -2.4, 2.4, 5, 2.4, rb), c(2.8, 0, -2, 4.8, 5, 2, dk), c(0.8, 0, -1, 2, 1.4, 1, dk))
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        add(S, name, side(s, c(3.6, 13.4, -2.5, 8.4, 19, 2.5, rb), c(4.6, 8.6, -0.8, 5.4, 12, 0, M("#c9d2c0", "bone")), c(6.2, 8.2, 0, 7, 12, 0.8, M("#c9d2c0", "bone"))))
    add(S, "arm_r", c(4.4, 10, -1, 5.6, 11, 0.2, GOLD), c(4.7, 10.1, -1.5, 5.3, 10.9, -0.9, E_GREEN))
    S["parts"]["arm_r"]["rest"] = [55, 0, 0]
    S["parts"]["arm_l"]["rest"] = [30, 0, 0]
    return S


def contremaitre():
    """Mine des gobelins : contremaître trapu, grosse tête, longues oreilles, casque à lampe, grande pioche d'or."""
    sk, ap = M("#8fb05a"), M("#7a4a2a", "leather")
    S = new(1.2)
    part(S, "body", (0, 9, 0), [c(-5, 9, -3, 5, 20, 3, M("#4a4660", "cloth")), c(-4, 9.4, -3.4, 4, 18, -3, ap),
                               c(-5.2, 9, -3.3, 5.2, 10.6, 3.3, M("#3a2616", "leather")), c(-1, 8.8, -3.7, 1, 10.8, -3.2, GOLD),
                               c(-3, 16.5, 3, 3, 19.5, 5, M("#5a4a30", "leather"))])
    head = [c(-5, 20, -4.5, 5, 29, 4.5, sk), c(-1.2, 22.6, -8.5, 1.2, 25.4, -4.5, M("#7c9c4c")), c(-2.6, 21, -4.7, 2.6, 22, -4.4, DARK),
            c(-5.5, 27, -5, 5.5, 30.6, 5, M("#c9a23a", "metal")), c(-6.4, 26.6, -6.4, 6.4, 27.4, 6.4, M("#a8741c", "metal")),
            c(-1.6, 27.8, -6.4, 1.6, 30.4, -5, IRON_D), c(-1, 28.2, -6.8, 1, 30, -6.3, E_YELLOW),
            c(1.4, 20.6, -4.9, 2.2, 21.8, -4.5, BONE), c(-2.2, 20.6, -4.9, -1.4, 21.8, -4.5, BONE)]
    head += both(c(1.4, 24.6, -4.8, 3.8, 26.2, -4.4, E_YELLOW), c(2.2, 24.8, -5, 3, 26, -4.7, DARK),
                 c(5, 23, -1, 11, 25.6, 0.4, sk, rot=("z", 22.5, (5, 24, 0))))
    part(S, "head", (0, 20, 0), head, parent="body")
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        part(S, name, (7 * s, 18.5, 0), side(s, c(5, 14, -2.2, 9, 20, 2.2, M("#4a4660", "cloth")), c(5.2, 8, -2, 8.8, 14, 2, sk),
                                             c(4.8, 7, -2.4, 9.2, 9.4, 2.4, ap)), parent="body")
    add(S, "arm_r", c(6.4, 8.4, -17, 7.6, 9.8, 4, WOOD_D), c(6.2, 3, -17, 7.8, 15, -14.6, GOLD),
        c(6.4, 0.6, -15.6, 7.6, 3.4, -13.4, GOLD), c(6.4, 14.6, -15.6, 7.6, 17.4, -13.4, GOLD))
    for name, s in (("leg_r", 1), ("leg_l", -1)):
        part(S, name, (2.5 * s, 9, 0), side(s, c(0.2, 2, -2.4, 4.8, 9, 2.4, M("#2c2a34", "cloth")), c(0, 0, -4, 5, 2.4, 2.6, M("#3a2616", "leather"))))
    S["parts"]["arm_r"]["rest"] = [35, 0, 0]
    return S


def loup_garou():
    """Cabane hurlante : loup-garou voûté, museau, longs bras griffus, queue."""
    f, fd, fl = M("#5a544c", "fur"), M("#3a3630", "fur"), M("#8a8276", "fur")
    S = new(1.18)
    body = [c(-5, 13, -2, 5, 20, 4, fd), c(-6, 19, -4.5, 6, 27, 3, f, rot=("x", 22.5, (0, 20, 0))),
            c(-3.4, 14, -2.8, 3.4, 25, -2, fl, rot=("x", 22.5, (0, 20, 0))),
            c(-1.2, 12, 4, 1.2, 14.6, 12, f, rot=("x", -22.5, (0, 13, 4))), c(-0.9, 12.4, 11, 0.9, 14.2, 15, fl, rot=("x", -22.5, (0, 13, 4)))]
    part(S, "body", (0, 13, 1), body)
    head = [c(-4, 25, -9.5, 4, 32, -2, f), c(-2.2, 25.4, -15, 2.2, 29, -9.5, f), c(-2.4, 24.2, -14.4, 2.4, 25.4, -8, fd),
            c(-1.2, 28.4, -15.6, 1.2, 29.6, -14.4, DARK), c(-3, 31, -5, 3, 33.4, 0, fd)]
    head += both(c(1.4, 28.8, -9.9, 3.4, 30.2, -9.4, E_YELLOW), c(2.4, 31.6, -5.6, 4.2, 36, -3.8, fd), c(2.8, 32, -5.8, 3.8, 34.6, -5.5, fl),
                 c(1.2, 23, -13.6, 2, 24.6, -12.8, BONE), c(1.2, 23.4, -10.6, 2, 24.6, -9.8, BONE))
    part(S, "head", (0, 27, -3), head, parent="body")
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        cubes = side(s, c(6, 18, -5, 9.6, 26.5, -1, f), c(6.4, 8, -4.6, 9.2, 18, -1.4, fd), c(6, 5.6, -5.2, 9.6, 8.4, -0.8, f))
        cubes += side(s, *[c(x, 2.4, -5.4, x + .8, 5.8, -4.4, BONE) for x in (6.2, 7.4, 8.6)])
        part(S, name, (7.8 * s, 24.5, -3), cubes, parent="body", rest=[18, 0, 0])
    for name, s in (("leg_r", 1), ("leg_l", -1)):
        cubes = side(s, c(1, 7, -1, 5, 14, 4, f), c(1.4, 2, 1, 4.6, 8, 4.4, fd, rot=("x", -22.5, (3, 7, 3))),
                     c(1, 0, -4, 5, 2, 2.4, fd), *[c(x, 0, -5, x + .8, 1.2, -4, BONE) for x in (1.3, 2.6, 3.9)])
        part(S, name, (3 * s, 13, 1.5), cubes)
    return S


def rejeton_saule():
    """Saule cogneur : arbre qui marche, visage dans l'écorce, rameaux tombants, poings noueux, racines."""
    bk, bd, lf, ll = M("#6b4a2c", "wood"), M("#4a3520", "wood"), M("#6f9a3a", "cloth"), M("#9cc44a", "cloth")
    S = new(1.2)
    body = [c(-5, 8, -4, 5, 24, 4, bk), c(-6, 8, -5, 6, 11, 5, bd), c(-3, 12, -4.6, -0.6, 15, -4, bd), c(3, 10, 4, 5.6, 16, 5, bd),
            c(-5.6, 16, -1, -5, 21, 2, bd)]
    part(S, "body", (0, 8, 0), body)
    head = [c(-4.4, 24, -3.6, 4.4, 30, 3.6, bk), c(-7, 29, -7, 7, 33, 7, lf), c(-5, 32.6, -5, 5, 35.6, 5, ll),
            c(-2, 24.6, -4, 2, 25.8, -3.5, DARK), c(-1, 26, -4.6, 1, 28.4, -3.6, bd)]
    head += both(c(1.4, 27.2, -4, 3.4, 28.8, -3.5, E_YELLOW), c(1, 28.8, -4.2, 3.8, 29.6, -3.5, bd, rot=("z", 22.5, (2.4, 29, -4))))
    for i, (x, z) in enumerate(((-7, -5), (-7, 2), (7, -3), (7, 4), (-3, 7), (3, 7), (-4, -7.4), (5, -7.4))):
        dx, dz = (0.5, 2) if abs(x) == 7 else (2, 0.5)
        head.append(c(x - dx, 18 + (i * 3) % 5, z - dz, x + dx, 29.5, z + dz, lf if i % 2 else ll))
    part(S, "head", (0, 24, 0), head, parent="body")
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        cubes = side(s, c(5, 18, -1.6, 9, 22.4, 1.6, bk), c(7.4, 9, -1.6, 10.4, 20, 1.6, bd), c(6.4, 3, -3, 11.4, 9.4, 3, bk),
                     c(10.4, 15, -0.6, 13.4, 16.2, 0.6, bd, rot=("z", 22.5, (10.4, 15.6, 0))), c(12.4, 15.6, -1.4, 15, 18, 1.4, ll))
        part(S, name, (6 * s, 20.5, 0), cubes, parent="body", rest=[12, 0, 0])
    for name, s in (("leg_r", 1), ("leg_l", -1)):
        cubes = side(s, c(0.6, 2, -2.6, 5, 8.4, 2.6, bd), c(0, 0, -5.5, 3, 2, 3, bk), c(3, 0, -2, 7.5, 1.6, 4.5, bk),
                     c(4.4, 0, -6, 5.6, 1.2, -2, bd))
        part(S, name, (2.8 * s, 8, 0), cubes)
    return S


def centaure():
    """Clairière : centaure archer, robe baie, torse hâlé, grand arc, carquois."""
    hs, hd, sk, hr = M("#7a4a2a", "fur"), M("#4a2c1a", "fur"), M("#c99a6a"), M("#2a1c14", "fur")
    S = new(0.98)
    body = [c(-4, 13, -5, 4, 21, 13, hs), c(-3.4, 12.4, -4, 3.4, 13.4, 12, M("#a5703e", "fur")),
            c(-3.6, 20.4, -6, 3.6, 31, -1.6, sk), c(-3.8, 20.4, -6.2, 3.8, 22.6, -1.4, M("#3a2616", "leather")),
            c(-3.8, 28, -6.3, 0, 31.2, -1.3, M("#5f7a3a", "cloth"), rot=None), c(1.4, 22, -1.6, 3.6, 31, 0.4, M("#3a2616", "leather")),
            c(1.8, 31, -1.2, 2.3, 33.4, -0.7, E_WHITE), c(2.7, 31, -0.6, 3.2, 34, -0.1, E_WHITE)]
    part(S, "body", (0, 13, 4), body)
    part(S, "tail", (0, 20, 13), [c(-1, 12, 13, 1, 20.5, 15, hr), c(-1.4, 8, 13.6, 1.4, 14, 16, hr)], parent="body")
    head = [c(-3.2, 31, -7, 3.2, 37.4, -1, sk), c(-3.5, 34.6, -5, 3.5, 38, -0.6, hr), c(-3.4, 28, -1.6, 3.4, 36, -0.2, hr),
            c(-2, 31.2, -7.4, 2, 33, -6.8, hr), c(-3.5, 35.4, -7.3, 3.5, 36.4, -1, M("#5f7a3a", "cloth"))]
    head += both(c(1, 34, -7.25, 2.4, 35, -7, E_ORANGE), c(3.2, 34, -4.4, 4.6, 36.6, -3.4, sk))
    part(S, "head", (0, 31, -4), head, parent="body")
    part(S, "arm_r", (5, 29.5, -4), [c(3.6, 20.5, -5.6, 6.4, 31, -2.4, sk), c(3.4, 22, -5.8, 6.6, 25, -2.2, M("#3a2616", "leather"))],
         parent="body")
    arm_l = side(-1, c(3.6, 20.5, -5.6, 6.4, 31, -2.4, sk), c(3.4, 22, -5.8, 6.6, 25, -2.2, M("#3a2616", "leather")),
                 c(4.5, 19.4, -12, 5.5, 20.6, 4, WOOD_L), c(4.5, 20.4, -15, 5.5, 21.6, -11.4, WOOD_L), c(4.5, 20.4, 3.4, 5.5, 21.6, 7, WOOD_L),
                 c(4.85, 21.7, -14.6, 5.15, 22, 6.6, STRING))
    part(S, "arm_l", (-5, 29.5, -4), arm_l, parent="body", rest=[84, 0, 0])
    for name, s, z in (("leg_fr", 1, -3), ("leg_fl", -1, -3), ("leg_br", 1, 11), ("leg_bl", -1, 11)):
        part(S, name, (2.6 * s, 13.5, z), side(s, c(1.2, 2, z - 1.4, 4, 14, z + 1.4, hs), c(1, 0, z - 1.7, 4.2, 2.4, z + 1.7, hd)))
    return S


def sorciere_marais():
    """Cabanes sur pilotis : sorcière des marais voûtée, chapeau pointu affaissé, bâton au feu follet."""
    sk, rb, rd = M("#7fa06a"), M("#3f4a30", "cloth"), M("#2a3320", "cloth")
    S = humanoid(sk, rb, rd, E_YELLOW, scale=1.15)
    robe(S, rb, M("#9ab04a", "cloth")); nose(S, M("#6f9058"), 3.6); belt(S, M("#3a2616", "leather"), M("#9ab04a", "crystal"))
    add(S, "head", c(-7, 31.4, -7, 7, 32.6, 7, rd), c(-4, 32.6, -4, 4, 36, 4, rd), c(-2.6, 36, -2, 2.6, 39.4, 3.4, rd),
        c(-1.4, 39, 1, 1.4, 41.6, 5.4, rd, rot=("x", -22.5, (0, 39, 2))), c(-4.2, 32.6, -4.2, 4.2, 33.8, 4.2, M("#9ab04a", "cloth")),
        both(c(4, 22, -2, 5.4, 30, 3.6, M("#c9d0b0", "fur"))), c(-0.6, 24.2, -5, 0.6, 25, -4.2, M("#5a7a48")))
    add(S, "body", c(-5, 20, 1.6, 5, 25, 4.4, rb), c(2.4, 14, -2.8, 4.2, 16.4, -2.2, M("#b0503a", "cloth")),
        c(-4, 15, -2.8, -2.6, 16.4, -2.2, M("#b0503a", "cloth")))
    add(S, "arm_r", c(5.5, 12.4, -3.4, 6.5, 13.6, -1.4, WOOD_D), c(5.4, 0.2, -3.5, 6.6, 28, -2.3, WOOD_D), c(4.6, 27, -4.2, 7.4, 28.2, -1.6, WOOD_D),
        c(5, 28.6, -3.9, 7, 31, -1.9, E_GREEN), c(5.5, 31, -3.4, 6.5, 32.6, -2.4, M("#c8ffd0", "glow")))
    S["parts"]["arm_r"]["rest"] = [6, 0, 0]
    return S


def gardien_marbre():
    """Tombeau blanc : statue de chevalier en marbre veiné d'or, heaume à fente de lumière, épée et pavois."""
    mb, md = M("#eeeae0", "andesite"), M("#c9c4b6", "andesite")
    S = humanoid(mb, mb, md, E_BLUE, scale=1.22, mouth=False)
    S["parts"]["head"]["cubes"] = [c(-4.4, 24, -4.4, 4.4, 32.6, 4.4, mb), c(-4.7, 27.4, -4.7, 4.7, 28.8, -2, DARK),
                                   c(-3.6, 27.7, -4.9, 3.6, 28.5, -4.6, E_BLUE), c(-0.7, 24, -4.9, 0.7, 32.6, -4.5, GOLD),
                                   c(-0.9, 32.6, -4, 0.9, 36.4, 4.8, M("#7fd8ff", "crystal")), c(-4.7, 24, -4.7, 4.7, 25.2, 4.7, GOLD)]
    add(S, "body", c(-5, 20, -2.8, 5, 24.6, 2.8, md), c(-4.4, 12, -2.5, 4.4, 14, 2.5, GOLD), c(-1, 14, -2.6, 1, 20, -2.1, GOLD),
        c(-4.6, 2, 2.2, 4.6, 24, 3, M("#f4f8ff", "cloth")), both(c(4.6, 22.6, -3, 9, 25.6, 3, md)))
    for name, s in (("leg_r", 1), ("leg_l", -1)):
        add(S, name, side(s, c(-0.2, 0, -2.6, 4.4, 3, 2.4, md), c(0, 6.6, -2.5, 4.2, 8.4, -2, GOLD)))
    add(S, "arm_r", c(5.2, 11.6, -1.4, 6.8, 13.6, 1.4, GOLD_D), c(3.4, 11.6, -3, 8.6, 13.6, -1.8, GOLD),
        c(5, 12, -20, 7, 13.2, -3, M("#f4f8ff", "metal")), c(5.6, 12.3, -22, 6.4, 12.9, -20, M("#f4f8ff", "metal")),
        c(5.8, 13.2, -18, 6.2, 13.5, -4, M("#7fd8ff", "glow")))
    add(S, "arm_l", c(-9.6, 9, -5.6, -8.6, 23, 4.6, mb), c(-10, 12, -4, -9.5, 20, 3, GOLD), c(-10.3, 15, -1.6, -9.9, 17, 0.6, M("#7fd8ff", "crystal")))
    S["parts"]["arm_r"]["rest"] = [50, 0, 0]
    return S


def capitaine_noye():
    """Épave de Durmstrang : capitaine noyé, tricorne, grand manteau, crochet, sabre, barbe d'algues."""
    sk, ct, ctd = M("#5d8fa8"), M("#2a2f4a", "cloth"), M("#1c2036", "cloth")
    S = humanoid(sk, ct, M("#3a2f28", "cloth"), E_BLUE, scale=1.18, arms=0)
    robe(S, ct, GOLD_D); belt(S, M("#8a2a2a", "cloth"), GOLD)
    add(S, "body", c(-4.3, 14, -2.5, -0.6, 24.2, -2.1, ctd), c(0.6, 14, -2.5, 4.3, 24.2, -2.1, ctd),
        *[c(-0.5, y, -2.7, 0.5, y + 1, -2.3, GOLD) for y in (15, 18, 21)], both(c(4, 22.6, -2.6, 8.4, 24.8, 2.6, GOLD_D)))
    add(S, "head", c(-6.4, 31.6, -6.4, 6.4, 32.8, 6.4, ctd), c(-4.2, 32.8, -4.2, 4.2, 35.4, 4.2, ctd), c(-6.4, 32.8, -6.8, 6.4, 35, -5.8, ctd),
        both(c(5.6, 32.8, -6.4, 6.6, 35, 6.4, ctd)), c(-1, 33, -7.2, 1, 35, -6.6, M("#e8eeee", "bone")),
        c(-3.4, 20, -4.6, 3.4, 25.4, -3.6, M("#3f8a5a", "cloth")), c(-2, 17, -4.4, 1, 20.4, -3.7, M("#3f8a5a", "cloth")),
        c(1.2, 27.4, -4.5, 3.4, 29.4, -4.1, DARK), c(-4.2, 29, -4.3, 4.2, 29.6, 4.3, DARK))
    add(S, "arm_r", c(5.2, 11.6, -1.4, 6.8, 13.6, 1.4, GOLD_D), c(4, 11.4, -3, 8, 14, -2, GOLD), c(5.5, 12, -15, 6.5, 13.6, -3, IRON),
        c(5.5, 12.6, -17, 6.5, 14.6, -15, IRON))
    S["parts"]["arm_l"]["cubes"] = side(-1, c(4, 16, -2, 8, 24, 2, ct), c(4.6, 13, -1.4, 7.4, 16, 1.4, IRON_D), c(5.5, 10, -0.5, 6.5, 13, 0.5, IRON),
                                        c(5.5, 9, -3, 6.5, 10.2, 0.5, IRON), c(5.5, 10, -3.4, 6.5, 12.4, -2.4, IRON))
    S["parts"]["arm_r"]["rest"] = [45, 0, 0]
    S["parts"]["arm_l"]["rest"] = [25, 0, 0]
    add(S, "leg_l", c(-3, 0, -1, -1, 7, 1, WOOD), c(-3.6, 6.6, -1.6, -0.4, 8, 1.6, IRON_D))
    S["parts"]["leg_l"]["cubes"] = [k for k in S["parts"]["leg_l"]["cubes"] if k["mat"] != M("#3a2f28", "cloth")] + \
        [c(-4, 7.6, -2, -0.02, 12, 2, M("#3a2f28", "cloth"))]
    return S


def chef_des_eaux():
    """Village des Êtres de l'eau : chef aux écailles sombres, couronne de corail, queue lovée, trident de nacre."""
    sc, sd, co, na = M("#2f7f86", "stone"), M("#1f5560", "stone"), M("#e06a4a", "bone"), M("#f1e8cf", "bone")
    S = new(1.2)
    body = [c(-4, 13, -2.2, 4, 24, 2.2, sc), c(-4.2, 21, -2.5, 4.2, 23, 2.5, na), c(-1.4, 17.4, -2.6, 1.4, 21, -2.2, M("#7fd8ff", "crystal")),
            c(-3, 13.4, -2.5, 3, 17, -2.1, M("#8fd0c0", "bone")), c(-0.5, 14, 2.2, 0.5, 24, 5.4, co)]
    body += ring(7.5, 0, 4, 4, sd, sc) + [c(-3.6, 4, -2.8, 3.6, 9, 3.6, sd), c(-3.4, 8.6, -2.5, 3.4, 13.4, 2.8, sc)]
    part(S, "body", (0, 4, 0), body)
    part(S, "tail", (6, 2, 5), [c(5, 0.5, 4, 8, 3.5, 11, sd, rot=("y", -22.5, (6, 2, 5))), c(6.4, 0.2, 10, 8.4, 2.6, 14, sc),
                                c(4.4, 0.6, 13.4, 10.4, 1.6, 17.4, co)], parent="body")
    head = [c(-4, 24, -4, 4, 32, 4, sc), c(-2.4, 25, -4.3, 2.4, 25.8, -4, DARK), c(-0.5, 30, -3.4, 0.5, 36.5, 4.8, co),
            c(-4.3, 31.2, -4.3, 4.3, 32.6, 4.3, na)]
    head += both(c(1.2, 27.6, -4.3, 3.2, 29.2, -4, E_YELLOW), c(4, 25.6, -0.6, 7, 30.4, 0.2, co), c(2.4, 32.6, -3.6, 3.4, 36, -2.6, co),
                 c(3.2, 32.6, 0.4, 4.2, 35, 1.4, co), c(1.4, 22.6, -4.4, 2.2, 25, -3.8, M("#8fd0c0", "bone")))
    part(S, "head", (0, 24, 0), head, parent="body")
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        part(S, name, (6 * s, 22.5, 0), side(s, c(4, 18, -2, 8, 24, 2, sc), c(4.2, 12, -1.8, 7.8, 18, 1.8, sd), c(8, 14, -0.4, 10, 19, 0.4, co),
                                             c(3.8, 22.4, -2.3, 8.3, 24.4, 2.3, na)), parent="body")
    add(S, "arm_r", c(5.5, 12.4, -17, 6.5, 13.6, 9, na), c(3.2, 12.4, -18.2, 8.8, 13.6, -17, na), c(5.4, 12.3, -23.5, 6.6, 13.7, -18.2, na),
        c(3.2, 12.4, -22, 4.2, 13.6, -18.2, na), c(7.8, 12.4, -22, 8.8, 13.6, -18.2, na), c(5.6, 12.6, -24, 6.4, 13.4, -23.5, M("#7fd8ff", "glow")))
    S["parts"]["arm_r"]["rest"] = [40, 0, 0]
    return S


def strangulot():
    """Grotte inondée : strangulot ancien, tête bulbeuse cornue, yeux de lanterne, longs doigts, tentacules."""
    sk, sd, pl = M("#7a9a6a"), M("#4f6a4a"), M("#c8d8a0")
    S = new(1.2)
    part(S, "body", (0, 9, 0), [c(-4, 9, -2.4, 4, 19, 2.6, sk), c(-3, 9.6, -2.8, 3, 17, -2.3, pl), c(-5, 8, -3, 5, 10.4, 3.2, sd),
                               c(-0.6, 11, 2.6, 0.6, 19, 4.6, sd)])
    head = [c(-5.5, 19, -5.5, 5.5, 28.5, 5, sk), c(-4, 28.5, -4, 4, 30.5, 4, sd), c(-3.4, 19.6, -5.9, 3.4, 21.4, -5.4, DARK),
            *[c(x, 19.2, -6, x + .8, 20.8, -5.5, BONE) for x in (-2.8, -0.4, 2)]]
    head += both(c(1.2, 23, -6, 4.6, 26.4, -5.4, E_YELLOW), c(2.4, 23.8, -6.3, 3.4, 25.6, -5.9, DARK),
                 c(3, 28, -3, 4.6, 33, -1.4, pl, rot=("z", -22.5, (3.8, 28, -2))), c(5.5, 21, -1, 9, 22.4, 0.6, sd, rot=("z", 22.5, (5.5, 21.6, 0))))
    part(S, "head", (0, 19, 0), head, parent="body")
    for name, s in (("arm_r", 1), ("arm_l", -1)):
        cubes = side(s, c(4, 14.6, -1.5, 6.6, 18.6, 1.5, sk), c(5.4, 5, -1.2, 7.4, 15, 1.2, sd))
        cubes += side(s, *[c(x, 0.4, z, x + .8, 5.4, z + .8, pl) for x, z in ((5.2, -1.4), (6.2, -0.2), (7.2, 0.8))])
        part(S, name, (5.3 * s, 17.5, 0), cubes, parent="body", rest=[38, 0, 0])
    for name, sx, z in (("leg_fr", 1, -1.6), ("leg_fl", -1, -1.6), ("leg_br", 1, 1.8), ("leg_bl", -1, 1.8)):
        zz = z + (1.6 if z > 0 else -1.6)
        cubes = side(sx, c(0.6, 4, z - 1.3, 3.6, 9.4, z + 1.3, sd), c(1.6, 0.6, zz - 1, 4.4, 4.6, zz + 1, sk),
                     c(3, 0, zz - .8 + (2 if z > 0 else -2), 5, 1.6, zz + .8 + (2 if z > 0 else -2), pl))
        part(S, name, (2.2 * sx, 9, z), cubes)
    return S


# ============================================================================================
#  Effets des compétences (pièce unique « fx ») et marques au sol
# ============================================================================================

def fx(cubes, scale=1.0, pivot=(0, 0, 0)):
    S = new(scale, unshaded=True)
    low = min(k["from"][1] for k in cubes)
    dy = max(0.0, 3 - low) if low < 0 else 0.0     # effets centrés sur leur pivot (projectiles) : remontés au-dessus du sol
    for k in cubes:
        k["from"][1] += dy
        k["to"][1] += dy
        if k["rot"]:
            k["rot"] = (k["rot"][0], k["rot"][1], (k["rot"][2][0], k["rot"][2][1] + dy, k["rot"][2][2]))
    part(S, "fx", (pivot[0], pivot[1] + dy, pivot[2]), cubes)
    return S


def spikes(mat, tip, n=5, r=5, h=14):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n + 0.4
        x, z, hh = (r * math.cos(a), r * math.sin(a), h - (i * 3) % 6) if i else (0, 0, h + 3)
        out += [c(x - 1.6, 0, z - 1.6, x + 1.6, hh * .55, z + 1.6, mat), c(x - 1, hh * .5, z - 1, x + 1, hh * .85, z + 1, mat),
                c(x - .5, hh * .8, z - .5, x + .5, hh, z + .5, tip)]
    return out


def effects() -> dict:
    out = {}
    warn, warn2 = M("#ff5a3a", "glow"), M("#ffc94a", "glow")
    # Marques : cercle (rayon 8 px = un demi-bloc, agrandi par le plugin) et bande (16 px de long vers −Z)
    out["marque_cercle"] = fx(ring(8, 0.1, 0.5, 1.2, warn, warn2) + ring(4.2, 0.1, 0.45, 0.6, warn2) +
                              [c(-0.6, 0.1, -3, 0.6, 0.45, 3, warn), c(-3, 0.1, -0.6, 3, 0.45, 0.6, warn)])
    out["marque_ligne"] = fx([c(-8, 0.1, -16, -7, 0.5, 0, warn), c(7, 0.1, -16, 8, 0.5, 0, warn), c(-8, 0.1, -16, 8, 0.5, -15, warn2)] +
                             [k for z in (-12, -7, -2) for k in (c(-4.5, 0.1, z - .6, 0.4, 0.45, z + .6, warn2, rot=("y", -22.5, (0, 0, z))),
                                                                 c(-0.4, 0.1, z - .6, 4.5, 0.45, z + .6, warn2, rot=("y", 22.5, (0, 0, z))))])
    # ── Chambre des Secrets
    g1, g2 = M("#7dff6a", "glow"), M("#d8ff9a", "glow")
    out["regard"] = fx([k for z, r in ((-2, 7), (2.5, 5.2), (6.5, 3.4)) for k in
                        [c(-r, 8 - r * .5, z, r, 8 - r * .5 + 1, z + 1, g1), c(-r, 8 + r * .5 - 1, z, r, 8 + r * .5, z + 1, g1),
                         c(-r, 8 - r * .5, z, -r + 1, 8 + r * .5, z + 1, g1), c(r - 1, 8 - r * .5, z, r, 8 + r * .5, z + 1, g1)]] +
                       both(c(1.4, 6.6, -3.4, 4.6, 9.4, -2.4, E_YELLOW), c(2.6, 6.2, -3.7, 3.4, 9.8, -3.3, DARK)))
    out["venin"] = fx(ring(7, 0.1, 0.8, 7, M("#3fae4a", "glow"), M("#2f8a3a", "glow")) + spikes(BONE, M("#7dff6a", "glow"), 5, 4.5, 12) +
                      [c(-6, 0.8, 3, -4, 2.4, 5, g2), c(4, 0.8, -5, 5.6, 2, -3.4, g2)])
    # ── Repaire d'Aragog
    web = M("#f1eee6", "thread")
    out["toile"] = fx([c(-3, -3, -3, 3, 3, 3, M("#e8e4d8", "cloth")), c(-5, -.4, -.4, 5, .4, .4, web), c(-.4, -5, -.4, .4, 5, .4, web),
                       c(-.4, -.4, -5, .4, .4, 5, web), c(-4.5, -.3, -.3, 4.5, .3, .3, web, rot=("z", 45, (0, 0, 0))),
                       c(-4.5, -.3, -.3, 4.5, .3, .3, web, rot=("z", -45, (0, 0, 0))), c(-.3, -.3, -4.5, .3, .3, 4.5, web, rot=("x", 45, (0, 0, 0))),
                       c(-.3, -.3, -4.5, .3, .3, 4.5, web, rot=("x", -45, (0, 0, 0))), c(-1, -1, 3, 1, 1, 8, web)])
    chit = M("#2c221c", "bone")
    out["pics_chitine"] = fx(ring(8, 0, 1, 1.6, M("#3a2c24", "stone")) + [k for i in range(8) for k in spike_at(8, i, chit, E_RED)])
    # ── Cimetière
    soil, flesh = M("#4a3a28", "stone"), M("#8f9c7a")
    hands = ring(6, 0, 1.2, 6, soil)
    for x, z, h in ((-3, -2, 11), (3.4, 1, 13), (-0.6, 4, 9)):
        hands += [c(x - 1, 0, z - 1, x + 1, h, z + 1, flesh), c(x - 1.6, h, z - 1.2, x + 1.6, h + 2, z + 1.2, flesh)]
        hands += [c(x - 1.6 + i * 1.2, h + 2, z - 1.2, x - 0.9 + i * 1.2, h + 4.4, z - .4, flesh) for i in range(3)]
    out["mains_tombe"] = fx(hands)
    soul = M("#c8ffd0", "glow")
    out["lanterne_ames"] = fx([c(-3, -3, -3, 3, 3, 3, soul), c(-3.6, -2, -3.6, 3.6, 2.4, 3.6, g1), c(-2.4, 3, -2.4, 2.4, 4.6, 2.4, g1),
                               c(-1.2, 4.6, -1.2, 1.2, 6.6, 1.2, soul), c(-2.4, -0.4, -3.9, -0.8, 1.4, -3.5, DARK), c(0.8, -0.4, -3.9, 2.4, 1.4, -3.5, DARK),
                               c(-1.4, -2.4, -3.9, 1.4, -1.6, -3.5, DARK), c(-2, -2, 3.6, 2, 2, 7, g1), c(-1, -1, 7, 1, 1, 10.5, soul)])
    # ── Maison des Gaunt
    cur, cur2 = M("#3fd27a", "glow"), M("#0f3a22", "stone")
    out["anneau_maudit"] = fx(ring(8, 0.2, 1.6, 1.4, cur, cur2) + [k for i in range(8) for k in spike_at(8, i, cur2, cur, 4)])
    out["serpent_ombre"] = fx([c(-1.6, -1.4, -7, 1.6, 1.4, -2, cur2), c(-2.2, -1, -9.5, 2.2, 1, -6.5, cur2), c(-1.2, -1.2, -2, 1.2, 1.2, 2, cur2),
                               c(-1, -1, 2, 1, 1, 6, cur2, rot=("y", 22.5, (0, 0, 2))), c(1, -.8, 5, 2.6, .8, 9, cur2, rot=("y", -22.5, (2, 0, 6))),
                               c(-.3, -.3, -11.5, .3, .3, -9.5, E_RED)] + both(c(1.2, 0.2, -8.6, 2.4, 1.1, -7.4, cur)))
    # ── Mine des gobelins
    cart = [c(-5, 3, -6, 5, 4, 6, IRON_D), c(-5, 4, -6, -4, 10, 6, IRON_D), c(4, 4, -6, 5, 10, 6, IRON_D), c(-5, 4, -6, 5, 10, -5, IRON_D),
            c(-5, 4, 5, 5, 10, 6, IRON_D), c(-4, 9, -5, 4, 11.6, 5, M("#e0b040", "metal")), c(-2, 11.6, -2, 2, 13, 2, M("#ffd84a", "glow")),
            c(-5.4, 9.4, -6.4, 5.4, 10.4, 6.4, IRON)]
    cart += both(c(4.6, 0, -5, 5.8, 3.4, -1.6, IRON), c(4.6, 0, 1.6, 5.8, 3.4, 5, IRON))
    out["wagonnet"] = fx(cart)
    out["pioches"] = fx([c(-.7, 3, -.7, .7, 22, .7, WOOD), c(-7, 2, -1, 7, 4.4, 1, GOLD), c(-8.4, 0, -.8, -6, 2.6, .8, GOLD), c(6, 0, -.8, 8.4, 2.6, .8, GOLD)] +
                        ring(6, 0, .8, 2, M("#5a5148", "stone")))
    # ── Cabane hurlante
    snd = M("#dfe8ff", "glow")
    out["hurlement"] = fx(ring(8, 4, 5, .9, snd) + ring(6.2, 7, 8, .8, M("#a9b8e8", "glow")) + ring(4.4, 10, 11, .7, snd) + ring(2.6, 13, 14, .6, M("#a9b8e8", "glow")))
    claw = M("#f4f8ff", "glow")
    out["griffes"] = fx([k for x in (-5, 0, 5) for k in (c(x - .6, 1, -6, x + .6, 15, -4.8, claw, rot=("x", 22.5, (x, 8, -5))),
                                                          c(x - .9, 4, -4.4, x + .9, 12, -3.6, M("#ff8a7a", "glow"), rot=("x", 22.5, (x, 8, -5))))])
    # ── Saule cogneur
    rt, rtd = M("#6b4a2c", "wood"), M("#4a3520", "wood")
    out["racines"] = fx(spikes(rt, rtd, 6, 5.5, 15) + ring(7, 0, 1, 2.4, M("#4a3a28", "stone")))
    out["branche"] = fx([c(-14, 5, -2.4, 14, 9.4, 2, rt), c(-18, 5.6, -1.8, -14, 8.8, 1.4, rtd), c(14, 5.6, -1.8, 18, 8.8, 1.4, rtd),
                         c(-9, 9, -1, -7.6, 14, 0.4, rtd), c(-11, 13, -2, -5.6, 16, 1.6, M("#9cc44a", "cloth")),
                         c(6, 9, -1, 7.4, 13, 0.4, rtd), c(4.4, 12, -2, 9.4, 14.6, 1.4, M("#6f9a3a", "cloth")), c(-3, 3.4, -3.4, 3, 11, 3, rtd)])
    # ── Clairière des centaures
    arrows = ring(6.5, 0, .5, 1, M("#5f7a3a", "cloth"))
    for i, (x, z, ax, an) in enumerate(((0, 0, "x", 0), (-4, 2, "z", 22.5), (4, -2, "z", -22.5), (2, 4, "x", 22.5), (-2, -4.4, "x", -22.5))):
        r = (ax, an, (x, 0.5, z)) if an else None
        arrows += [c(x - .4, 0.5, z - .4, x + .4, 13, z + .4, WOOD_L, rot=r), c(x - 1.3, 11, z - .25, x + 1.3, 14.6, z + .25, M("#f4f8ff", "cloth"), rot=r),
                   c(x - .25, 11, z - 1.3, x + .25, 14.6, z + 1.3, M("#c0271f", "cloth"), rot=r)]
    out["fleches"] = fx(arrows)
    gh = M("#ffe9a8", "glow")
    out["charge"] = fx([c(-.6, 9, -19, .6, 10.2, 2, WOOD_L), c(-1.2, 8.4, -21, 1.2, 10.8, -19, IRON), c(-.5, 9.1, -23.5, .5, 10.1, -21, gh),
                        c(-3, 3, -6, 3, 12, 6, M("#ffd08a", "glow")), c(-2, 11, -8, 2, 16, -3, gh), c(-1.6, 13, -11.4, 1.6, 16, -8, gh)] +
                       both(c(1.4, 0, -6, 3, 4, -4, gh), c(1.4, 0, 4, 3, 4, 6, gh)))
    # ── Cabanes sur pilotis
    gl = M("#c8ffd0", "crystal")
    out["fiole"] = fx([c(-3, -3.5, -3, 3, 2, 3, gl), c(-2.4, -3, -2.4, 2.4, 0.6, 2.4, M("#7dff6a", "glow")), c(-1.2, 2, -1.2, 1.2, 4.6, 1.2, gl),
                       c(-1.6, 4.6, -1.6, 1.6, 5.6, 1.6, WOOD_L), c(-.5, -1, 3, .5, 0, 6, g2), c(-.4, 1, 6, .4, 1.8, 8, g2)])
    mud, bub = M("#5a6a3a", "stone"), M("#b8e07a", "glow")
    out["geyser"] = fx(ring(7, 0, 1, 7, mud, M("#48582e", "stone")) + [c(-2.6, 1, -2.6, 2.6, 9, 2.6, bub), c(-1.8, 9, -1.8, 1.8, 15, 1.8, M("#d8ff9a", "glow")),
                                                                     c(-1, 15, -1, 1, 19, 1, bub), c(-5.4, 1, 2, -3.4, 3, 4, bub), c(3.4, 1, -4.4, 5, 2.6, -2.8, bub),
                                                                     c(3, 12, 2, 4.4, 13.4, 3.4, bub), c(-4.4, 16, -2, -3.2, 17.2, -.8, bub)])
    # ── Tombeau blanc
    lt, lt2 = M("#f4f8ff", "glow"), M("#7fd8ff", "glow")
    out["lame_lumiere"] = fx([c(-12, 6, -1, 12, 10, 0, lt), c(-14, 6.6, 0, -9, 9.4, 2, lt2, rot=("y", -22.5, (-12, 8, 0))),
                              c(9, 6.6, 0, 14, 9.4, 2, lt2, rot=("y", 22.5, (12, 8, 0))), c(-9, 7.2, -1.8, 9, 8.8, -1, lt2), c(-5, 7.6, -2.6, 5, 8.4, -1.8, lt)])
    mb, md = M("#eeeae0", "andesite"), M("#c9c4b6", "andesite")
    out["colonne"] = fx([c(-5, 0, -5, 5, 2.4, 5, md), c(-3.6, 2.4, -3.6, 3.6, 18, 3.6, mb), c(-4.4, 18, -4.4, 4.4, 20, 4.4, md), c(-5, 20, -5, 5, 22, 5, GOLD),
                         c(-3.9, 6, -3.9, 3.9, 7, 3.9, GOLD), c(-3.9, 13, -3.9, 3.9, 14, 3.9, GOLD), c(-1, 22, -1, 1, 23.6, 1, lt2)])
    # ── Épave de Durmstrang
    rust = M("#5a5f6a", "metal")
    out["ancre"] = fx([c(-1, 2, -1, 1, 20, 1, rust), c(-4, 17, -.8, 4, 18.6, .8, rust), c(-1.8, 20, -.6, 1.8, 23.6, .6, rust), c(-7, 0, -1, 7, 2.6, 1, rust),
                       c(-8, 2, -1, -6, 6, 1, rust), c(6, 2, -1, 8, 6, 1, rust), c(-9.4, 4.6, -.8, -7.4, 7.4, .8, IRON), c(7.4, 4.6, -.8, 9.4, 7.4, .8, IRON),
                       c(-.6, 23, -.5, .6, 24, 2.4, IRON)] + ring(6, 0, .6, 1.2, M("#3f8a7a", "cloth")))
    out["boulet"] = fx([c(-3, -3, -3, 3, 3, 3, M("#2a2c34", "metal")), c(-3.6, -2, -2, 3.6, 2, 2, M("#3a3c46", "metal")), c(-2, -3.6, -2, 2, 3.6, 2, M("#3a3c46", "metal")),
                        c(-2, -2, -3.6, 2, 2, 3.6, M("#3a3c46", "metal")), c(-1.4, -1.4, 3.6, 1.4, 1.4, 6.5, M("#ff9a3a", "glow")), c(-.8, -.8, 6.5, .8, .8, 9.5, M("#ffd84a", "glow"))])
    # ── Village des Êtres de l'eau
    na = M("#f1e8cf", "bone")
    out["trident"] = fx([c(-.6, -.6, -8, .6, .6, 14, na), c(-3.4, -.6, -9.4, 3.4, .6, -8, na), c(-.7, -.7, -15, .7, .7, -9.4, na), c(-3.4, -.6, -13.5, -2.2, .6, -9.4, na),
                         c(2.2, -.6, -13.5, 3.4, .6, -9.4, na), c(-.4, -.4, -16.5, .4, .4, -15, lt2), c(-1, -1, 10, 1, 1, 12, M("#e06a4a", "bone"))])
    wa, wb = M("#3fa6d6", "glow"), M("#a8ecff", "glow")
    out["tourbillon"] = fx(ring(8, 0.2, 2, 1.4, wa, wb) + ring(5.6, 2, 4.4, 1.2, wb, wa) + ring(3.4, 4.4, 7.4, 1, wa, wb) + [c(-1, 7, -1, 1, 12, 1, wb)])
    # ── Grotte inondée
    tn, tp = M("#4f6a4a"), M("#c8d8a0")
    out["tentacule"] = fx([c(-3, 0, -3, 3, 7, 3, tn), c(-2.4, 6.4, -2.6, 2.4, 13, 2.2, tn, rot=("x", 22.5, (0, 7, 0))),
                           c(-1.8, 11.6, -6.4, 1.8, 17, -2.6, tn), c(-1.2, 15.6, -9.6, 1.2, 19, -6, tn, rot=("x", 22.5, (0, 17, -6))),
                           c(-.8, 14, -12, .8, 16.6, -9.4, tp)] +
                          [c(-1, y, -3.4, 1, y + 1.4, -3, tp) for y in (1.4, 4)] + ring(6, 0, .6, 1.2, M("#27344a", "stone")))
    dk, dv = M("#2a0f3e", "glow"), M("#6a2fa0", "glow")
    out["onde_noire"] = fx(ring(8, 0.2, 3, 1.6, dk, dv) + ring(6.2, 0.2, 1.6, .8, dv) + [k for i in range(8) for k in spike_at(8, i, dk, M("#c084fc", "glow"), 5)])
    return out


def spike_at(r, i, mat, tip, h=7):
    """Pointe dressée sur un anneau de rayon r (8 positions)."""
    a = math.pi / 4 * i
    x, z = (r - 1) * math.cos(a), (r - 1) * math.sin(a)
    return [c(x - 1, 0.6, z - 1, x + 1, h * .6, z + 1, mat), c(x - .5, h * .6, z - .5, x + .5, h, z + .5, tip)]


# ============================================================================================
#  Tables : créatures et donjons
# ============================================================================================

def creatures() -> dict:
    out = dict(minions())
    out["ch_araignee"] = spider("#3f5a4a", "#2c4034", "#34483c", E_GREEN, 0.55)
    out["ar_acromentule"] = spider("#2a2420", "#3a302a", "#2c2620", E_RED, 1.0)
    out["ar_rejeton"] = spider("#27343c", "#1c262c", "#222e36", E_ORANGE, 0.55, mark=M("#ff9a3a", "glow"))
    out["sa_araignee"] = spider("#6b4a2c", "#4a3520", "#5a3e26", E_YELLOW, 1.0, mark=M("#6f9a3a", "cloth"))
    out["vi_sentinelle"] = sentinel()
    out.update({"chef_serpent_roi": serpent_roi(), "chef_matriarche": matriarche(), "chef_fossoyeur": fossoyeur(),
                "chef_heritier": heritier_maudit(), "chef_contremaitre": contremaitre(), "chef_loup_garou": loup_garou(),
                "chef_rejeton": rejeton_saule(), "chef_centaure": centaure(), "chef_sorciere": sorciere_marais(),
                "chef_marbre": gardien_marbre(), "chef_capitaine": capitaine_noye(), "chef_des_eaux": chef_des_eaux(),
                "chef_strangulot": strangulot()})
    out.update(effects())
    return out


def skill(kind, nom, modele, degats, **kw):
    """
    kind : zone (marque sous les joueurs, puis l'effet surgit), trait (projectile lent en ligne droite),
    ligne (bande au sol, puis l'effet la parcourt), onde (cercle autour du chef, puis déflagration).
    Durées en ticks. effet : [type de potion, ticks, niveau].
    """
    base = {"zone": {"alerte": 26, "rayon": 2.2, "taille": 2.2},
            "trait": {"alerte": 18, "rayon": 1.0, "taille": 1.6, "vitesse": 0.55, "portee": 22},
            "ligne": {"alerte": 24, "rayon": 1.5, "taille": 2.0, "vitesse": 0.9, "portee": 12},
            "onde": {"alerte": 30, "rayon": 4.5, "taille": 1.0}}[kind]
    return {"type": kind, "nom": nom, "modele": modele, "degats": degats, **base, **kw}


DUNGEONS = {
    "chambre_des_secrets": {
        "nom": "Serpent-Roi", "chef": "chef_serpent_roi", "type": "ZOMBIE",
        "monstres": {"SKELETON": "ch_squelette", "ZOMBIE": "ch_zombie", "CAVE_SPIDER": "ch_araignee"},
        "competences": [skill("ligne", "Regard pétrifiant", "regard", 4, effet=["SLOWNESS", 50, 3]),
                        skill("zone", "Crachat de venin", "venin", 3, effet=["POISON", 80, 0])]},
    "repaire_d_aragog": {
        "nom": "Matriarche des Acromentules", "chef": "chef_matriarche", "type": "SPIDER",
        "monstres": {"SPIDER": "ar_acromentule", "CAVE_SPIDER": "ar_rejeton"},
        "competences": [skill("trait", "Jet de toile", "toile", 3, effet=["SLOWNESS", 60, 2]),
                        skill("onde", "Herse de chitine", "pics_chitine", 5)]},
    "cimetiere": {
        "nom": "Fossoyeur", "chef": "chef_fossoyeur", "type": "ZOMBIE",
        "monstres": {"ZOMBIE": "ci_zombie", "SKELETON": "ci_squelette", "HUSK": "ci_goule"},
        "competences": [skill("zone", "Mains de la tombe", "mains_tombe", 4, effet=["SLOWNESS", 40, 1]),
                        skill("trait", "Lanterne des âmes", "lanterne_ames", 5, effet=["DARKNESS", 60, 0])]},
    "maison_des_gaunt": {
        "nom": "Héritier maudit", "chef": "chef_heritier", "type": "VINDICATOR",
        "monstres": {"ZOMBIE": "ga_zombie", "VINDICATOR": "ga_possede"},
        "competences": [skill("onde", "Anneau maudit", "anneau_maudit", 4, effet=["WITHER", 60, 0]),
                        skill("trait", "Serpent d'ombre", "serpent_ombre", 4, effet=["POISON", 60, 0])]},
    "mine_des_gobelins": {
        "nom": "Contremaître gobelin", "chef": "chef_contremaitre", "type": "VINDICATOR",
        "monstres": {"VINDICATOR": "mi_gobelin", "PILLAGER": "mi_arbaletrier", "ZOMBIE": "mi_mineur"},
        "competences": [skill("ligne", "Wagonnet fou", "wagonnet", 6, recul=0.9),
                        skill("zone", "Pluie de pioches", "pioches", 4, chute=True)]},
    "cabane_hurlante": {
        "nom": "Loup-garou", "chef": "chef_loup_garou", "type": "HUSK",
        "monstres": {"STRAY": "cb_spectre", "HUSK": "cb_goule"},
        "competences": [skill("onde", "Hurlement", "hurlement", 3, effet=["WEAKNESS", 100, 0], recul=0.8),
                        skill("ligne", "Coup de griffes", "griffes", 6, vitesse=1.2)]},
    "saule_cogneur": {
        "nom": "Rejeton du Saule", "chef": "chef_rejeton", "type": "ZOMBIE",
        "monstres": {"SPIDER": "sa_araignee", "ZOMBIE": "sa_ronce"},
        "competences": [skill("zone", "Racines", "racines", 4, effet=["SLOWNESS", 50, 2]),
                        skill("ligne", "Branche cogneuse", "branche", 6, recul=1.0, rayon=2.0)]},
    "clairiere_des_centaures": {
        "nom": "Centaure archer", "chef": "chef_centaure", "type": "SKELETON",
        "monstres": {"BOGGED": "cl_moussu", "SKELETON": "cl_archer"},
        "competences": [skill("zone", "Pluie de flèches", "fleches", 5, chute=True),
                        skill("ligne", "Charge", "charge", 6, recul=0.9, vitesse=1.2)]},
    "cabanes_sur_pilotis": {
        "nom": "Sorcière des marais", "chef": "chef_sorciere", "type": "DROWNED",
        "monstres": {"DROWNED": "pi_noye", "BOGGED": "pi_vaseux"},
        "competences": [skill("trait", "Fiole de vase", "fiole", 3, effet=["POISON", 80, 0]),
                        skill("zone", "Geyser de vase", "geyser", 4, effet=["SLOWNESS", 50, 1])]},
    "tombeau_blanc": {
        "nom": "Gardien de marbre", "chef": "chef_marbre", "type": "HUSK",
        "monstres": {"SKELETON": "to_garde", "HUSK": "to_momie"},
        "competences": [skill("ligne", "Lame de lumière", "lame_lumiere", 6, rayon=2.0),
                        skill("zone", "Colonne brisée", "colonne", 5, chute=True)]},
    "epave_de_durmstrang": {
        "nom": "Capitaine noyé", "chef": "chef_capitaine", "type": "DROWNED",
        "monstres": {"DROWNED": "ep_matelot"},
        "competences": [skill("zone", "Ancre", "ancre", 6, chute=True),
                        skill("trait", "Boulet", "boulet", 5, recul=0.8)]},
    "village_des_etres_de_l_eau": {
        "nom": "Chef des Êtres de l'eau", "chef": "chef_des_eaux", "type": "DROWNED",
        "monstres": {"DROWNED": "vi_guerrier", "GUARDIAN": "vi_sentinelle"},
        "competences": [skill("trait", "Trident de nacre", "trident", 5),
                        skill("onde", "Tourbillon", "tourbillon", 3, effet=["SLOWNESS", 60, 2])]},
    "grotte_inondee": {
        "nom": "Strangulot ancien", "chef": "chef_strangulot", "type": "DROWNED",
        "monstres": {"DROWNED": "gr_inferius"},
        "competences": [skill("zone", "Tentacule", "tentacule", 5),
                        skill("onde", "Onde noire", "onde_noire", 4, effet=["DARKNESS", 80, 0])]},
}
MARKERS = ["marque_cercle", "marque_ligne"]
CREATURES = creatures()
