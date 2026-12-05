#!/usr/bin/env python3
"""
Remplace les cheminees 3D (« cheminee », deux cases) posees sous l'ile par le modele de la cheminee de l'ile
(« cheminette », trois cases centrees) : ce sont les cheminees du reseau de poudre de Cheminette (plugin : FlooNetwork).

    python cheminettes_reseau.py <furniture_placed.yml du serveur>

Ecrit sortie/furniture_import_cheminettes_reseau.yml : `clear` sur les deux cases de l'ancienne cheminee, puis la
nouvelle. Elle est centree sur l'une des deux cases si la troisieme case est libre (blocs du releve en ligne, et aucun
meuble du registre), sinon a cheval sur les deux (meme milieu que l'ancienne).
"""
from __future__ import annotations

import math
import os
import sys

import numpy as np

from meubles_outils import CACHE_SERVEUR, HERE, MOUS, offset

ILE_RAYON, ILE_Y = 134, 140
# Anciennes cheminees sans trois cases libres : (x, y, z) -> nouvelle case du milieu (x, z) et yaw
AILLEURS = {(-85, 108, -296): (-89, -295, 180)}     # hall de la gare : mur sud, a droite de la porte
SORTIE = os.path.join(HERE, "sortie", "furniture_import_cheminettes_reseau.yml")


def registre(chemin):
    out = []
    for line in open(chemin, encoding="utf-8"):
        f = line.strip().lstrip("- ").strip("'\"").split(";")
        if len(f) < 6:
            continue
        try:
            out.append((f[1], float(f[2]), float(f[3]), float(f[4]), float(f[5])))
        except ValueError:
            pass
    return out


class Monde:
    """Blocs du releve en ligne (toutes les emprises des structures)."""

    def __init__(self):
        d = np.load(CACHE_SERVEUR, allow_pickle=True)
        self.names = [n.split(":")[-1].split("[")[0] for n in list(d["names"])]
        self.sites = [(d[k], [int(v) for v in d["O_" + k[2:]]]) for k in d.keys() if k.startswith("G_")]

    def bloc(self, x, y, z):
        for G, (ox, oy, oz, gx, gz) in self.sites:
            zi, xi = z - gz, x - gx
            if 0 <= y < G.shape[0] and 0 <= zi < G.shape[1] and 0 <= xi < G.shape[2]:
                return self.names[G[y, zi, xi]]
        return None


def main():
    reg = registre(sys.argv[1])
    monde = Monde()
    vieilles = [r for r in reg if r[0] in ("cheminee", "cheminee_eteint")
                and not (r[2] >= ILE_Y and math.hypot(r[1] - 0.5, r[3] - 0.5) <= ILE_RAYON)]
    autres = [r for r in reg if r[0] not in ("cheminee", "cheminee_eteint")]
    clear, place, notes = [], [], []
    for (t, x, y, z, yaw) in vieilles:
        bx, by, bz = math.floor(x), int(round(y)), math.floor(z)
        lx, lz = offset(1, 0, yaw)                     # la seconde case : un bloc vers la gauche du modele
        c1, c2 = (bx, bz), (bx + round(lx), bz + round(lz))
        clear.append(f"  - {{from: [{min(c1[0], c2[0])}, {by}, {min(c1[1], c2[1])}], to: [{max(c1[0], c2[0])}, {by + 1}, {max(c1[1], c2[1])}]}}")

        def libre(cx, cz):
            for dy in (0, 1):
                b = monde.bloc(cx, by + dy, cz)
                if b is None or (b not in MOUS):
                    return False, f"bloc {b} en ({cx}, {by + dy}, {cz})"
            for (ot, ox, oy, oz, _) in autres:
                if abs(oy - by) <= 1.5 and math.floor(ox) == cx and math.floor(oz) == cz:
                    return False, f"meuble {ot} en ({cx}, {cz})"
            return True, ""

        choix = None
        if (bx, by, bz) in AILLEURS:                   # pas la place sur trois cases : posee ailleurs dans la piece
            (nx, nz, nyaw) = AILLEURS[(bx, by, bz)]
            oks = [libre(nx + round(offset(k, 0, nyaw)[0]), nz + round(offset(k, 0, nyaw)[1])) for k in (-1, 0, 1)]
            if all(o for o, _ in oks):
                choix = (nx + 0.5, nz + 0.5, "deplacee dans la piece")
                yaw = nyaw
            else:
                notes.append(f"  ({bx}, {by}, {bz}) : place de rechange refusee, {[w for o, w in oks if not o]}")
        for centre, autre in ((c1, c2), (c2, c1)):
            if choix:
                break
            troisieme = (2 * centre[0] - autre[0], 2 * centre[1] - autre[1])
            ok, why = libre(*troisieme)
            if ok:
                choix = (centre[0] + 0.5, centre[1] + 0.5, "centree sur une case")
                break
            notes.append(f"  ({bx}, {by}, {bz}) : centre ({centre[0]}, {centre[1]}) refuse, {why}")
        if choix is None:
            choix = ((c1[0] + c2[0]) / 2 + 0.5, (c1[1] + c2[1]) / 2 + 0.5, "a cheval sur les deux cases")
        yw = int(yaw) if yaw == int(yaw) else yaw
        place.append(f"  - {{type: cheminette, pos: [{choix[0]}, {by}, {choix[1]}], yaw: {yw}}}   # {choix[2]}")
        print(f"cheminee ({bx}, {by}, {bz}) yaw {yw} -> cheminette ({choix[0]}, {by}, {choix[1]}), {choix[2]}")
    print("\n".join(notes))
    with open(SORTIE, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Cheminees du reseau de poudre de Cheminette : modele de la cheminee de l'ile (cheminettes_reseau.py)\n")
        f.write("clear:\n" + "\n".join(clear) + "\nplace:\n" + "\n".join(place) + "\n")
    print(f"{len(place)} cheminees -> {SORTIE}")


if __name__ == "__main__":
    main()
