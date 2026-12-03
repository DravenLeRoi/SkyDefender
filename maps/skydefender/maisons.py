"""
Maison generique des structures de SkyDefender : rez-de-chaussee en pierre, etages a colombages,
toit a deux pans, fenetres, porte, echelle interieure, cheminee, lanterne a chaque niveau.
"""
from __future__ import annotations

from batir import OPP, VEC

PIERRE = [("stone_bricks", 5), ("cracked_stone_bricks", 1), ("mossy_stone_bricks", 1.5), ("cobblestone", 1)]
MOELLON = [("cobblestone", 4), ("mossy_cobblestone", 2), ("stone", 1), ("andesite", 1)]


def maison(c, x0, z0, wd, ln, etages=1, porte="south", mur_bas=PIERRE, enduit="white_terracotta", bois="dark_oak",
           toit="dark_oak", neige=False, cheminee=True, hauteur=4, lumiere="lantern", plancher="spruce_planks",
           vitre="glass_pane", base="cobblestone", axe=None, porte_bois="spruce", fenetres=True):
    """Construit la maison (x0..x0+wd-1, z0..z0+ln-1, sol a y = 0) et renvoie ses reperes interieurs."""
    x1, z1 = x0 + wd - 1, z0 + ln - 1
    c.clear(x0 - 1, 1, z0 - 1, x1 + 1, 34, z1 + 1)
    c.foundation(x0, z0, x1, z1, 0, base)
    c.box(x0, 0, z0, x1, 0, z1, base)
    c.box(x0 + 1, 0, z0 + 1, x1 - 1, 0, z1 - 1, plancher)
    niveaux = []
    y = 1
    for e in range(etages):
        mat = mur_bas if e == 0 else enduit
        c.walls(x0, y, z0, x1, y + hauteur - 1, z1, mat)
        for (cx, cz) in ((x0, z0), (x1, z0), (x0, z1), (x1, z1)):          # poteaux d'angle
            c.box(cx, y, cz, cx, y + hauteur - 1, cz, f"{bois}_log[axis=y]")
        if e > 0:                                                          # colombages
            for xx in range(x0 + 3, x1 - 1, 3):
                for zz in (z0, z1):
                    c.box(xx, y, zz, xx, y + hauteur - 1, zz, f"{bois}_log[axis=y]")
            for zz in range(z0 + 3, z1 - 1, 3):
                for xx in (x0, x1):
                    c.box(xx, y, zz, xx, y + hauteur - 1, zz, f"{bois}_log[axis=y]")
        if fenetres:
            for xx in range(x0 + 2, x1 - 1, 3):
                for zz in (z0, z1):
                    c.box(xx, y + 1, zz, xx, y + 2, zz, vitre)
            for zz in range(z0 + 2, z1 - 1, 3):
                for xx in (x0, x1):
                    c.box(xx, y + 1, zz, xx, y + 2, zz, vitre)
        # sabliere et plafond
        c.box(x0, y + hauteur, z0, x1, y + hauteur, z0, f"{bois}_log[axis=x]")
        c.box(x0, y + hauteur, z1, x1, y + hauteur, z1, f"{bois}_log[axis=x]")
        c.box(x0, y + hauteur, z0, x0, y + hauteur, z1, f"{bois}_log[axis=z]")
        c.box(x1, y + hauteur, z0, x1, y + hauteur, z1, f"{bois}_log[axis=z]")
        c.box(x0 + 1, y + hauteur, z0 + 1, x1 - 1, y + hauteur, z1 - 1, plancher)
        c.set((x0 + x1) // 2, y + hauteur - 1, (z0 + z1) // 2, f"{lumiere}[hanging=true]")
        if e > 0:                                                          # echelle depuis le niveau du dessous
            for k in range(y - hauteur - 1, y):
                c.set(x0 + 1, k, z0 + 1, "ladder[facing=east]")
            c.set(x0 + 1, y - 1, z0 + 1, "ladder[facing=east]")
        niveaux.append(y)
        y += hauteur + 1
    axe = axe or ("x" if wd >= ln else "z")
    ridge = c.gable_roof(x0, z0, x1, z1, y, toit, axis=axe, overhang=1, fill=enduit if etages > 1 else mur_bas,
                         snow=neige)
    # grenier accessible
    for k in range(y - hauteur - 1, y):
        c.set(x0 + 1, k, z0 + 1, "ladder[facing=east]")
    c.set(x0 + 1, y - 1, z0 + 1, "ladder[facing=east]")
    # porte
    dx, dz = VEC[porte]
    px = (x0 + x1) // 2 if dz else (x0 if dx < 0 else x1)
    pz = (z0 + z1) // 2 if dx else (z0 if dz < 0 else z1)
    c.clear(px, 1, pz, px, 2, pz)
    c.door(px, 1, pz, porte, porte_bois)
    c.set(px + dx, 0, pz + dz, base)
    c.set(px + dx, 1, pz + dz, "air")
    c.set(px + dx, 2, pz + dz, "air")
    chem = None
    if cheminee:
        o = OPP[porte]
        ox, oz = VEC[o]
        hx = (x0 + x1) // 2 + (2 if oz else 0) if oz else (x0 - 1 if ox < 0 else x1 + 1)
        hz = (z0 + z1) // 2 + (2 if ox else 0) if ox else (z0 - 1 if oz < 0 else z1 + 1)
        for k in range(0, ridge + 2):
            c.set(hx, k, hz, MOELLON)
        c.station(hx, ridge + 2, hz, "campfire[facing=north,lit=true,signal_fire=false]")
        chem = (hx, ridge + 2, hz)
    return dict(x0=x0, z0=z0, x1=x1, z1=z1, niveaux=niveaux, grenier=y, faitage=ridge, porte=(px, pz), cheminee=chem)


def table(c, x, y, z, chaises=("east", "west"), bois="spruce"):
    c.set(x, y, z, f"{bois}_fence")
    c.set(x, y + 1, z, f"{bois}_pressure_plate")
    for d in chaises:
        dx, dz = VEC[d]
        c.stairs(x + dx, y, z + dz, bois, d)


def lampadaire(c, x, z, y=0, lumiere="soul_lantern", bois="spruce"):
    c.set(x, y + 1, z, "andesite_wall")
    c.set(x, y + 2, z, f"{bois}_fence")
    c.set(x, y + 3, z, f"{bois}_fence")
    c.set(x, y + 4, z, f"{lumiere}[hanging=false]")
