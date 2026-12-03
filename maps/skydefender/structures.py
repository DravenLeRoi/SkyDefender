"""
Toutes les structures fixes de la map SkyDefender (decidees avec l'utilisateur) : chacune a son
emplacement dans plan.SITES, ses coffres a table de loot, et un repere visible de loin.
Les generateurs de monstres ne sont que dans le repaire d'Aragog et la Chambre des Secrets.
"""
from __future__ import annotations

import structures_foret
import structures_lac
import structures_lande
import structures_nord
import structures_parc
from batir import registre
from plan import SITES
from sd_common import HALF

MODULES = (structures_parc, structures_nord, structures_foret, structures_lande, structures_lac)


def build_all(w, log=print):
    registre(w)
    done = []
    for mod in MODULES:
        for name in dir(mod):
            if name in SITES:
                x, z = SITES[name]["pos"]
                if max(abs(x), abs(z)) > HALF - 60:              # hors du tableau (essai reduit)
                    continue
                getattr(mod, name)(w)
                done.append(name)
    missing = [n for n in SITES if n not in done]
    log(f"structures : {len(done)} construites" + (f", absentes : {missing}" if missing else "")
        + f" ; {len(w.coffres)} coffres, {len(w.generateurs)} generateurs, {len(w.postes)} postes")
    return done
