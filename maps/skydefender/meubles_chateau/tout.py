"""Assemble toutes les pieces (python tout.py [modules...]) et ecrit build/tmp/salle/furniture_import_chateau.yml.
Sans argument : tous les fichiers salles_*.py du dossier. Refuse d'ecrire s'il reste une erreur."""
import collections
import glob
import importlib
import math
import os
import sys

import lib

mods = sys.argv[1:] or sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(lib.HERE, "salles_*.py")))
for m in mods:
    importlib.import_module(m)

ok = True
edits, spots = {}, {}
for r in lib.ROOMS:
    r.check()
    r.errs = list(dict.fromkeys(r.errs))
    for k, v in r.edits.items():
        if k in edits and edits[k][1] != v:
            r.errs.append(f"bloc {k} retouche differemment par {edits[k][0]}")
        edits[k] = (r.name, v)
    for (t, x, y, z, yaw) in r.place:
        k = (round(x * 4), round(y * 4), round(z * 4))
        if k in spots:
            r.errs.append(f"{t} ({x:g}, {y:g}, {z:g}) : deja pose par {spots[k]}")
        spots[k] = r.name
# un meuble pose par une piece dans une case qu'une autre piece vide ou remplit
for r in lib.ROOMS:
    for (t, x, y, z, yaw) in r.place:
        q = (math.floor(x), math.floor(y), math.floor(z))
        if q in edits and edits[q][1] != "air" and edits[q][0] != r.name:
            r.errs.append(f"{t} {q} : bloc pose la par {edits[q][0]}")
tot = collections.Counter()
for r in lib.ROOMS:
    n = collections.Counter(p[0] for p in r.place)
    tot.update(n)
    print(f"{r.name:58s} {len(r.inside):4d} cases {len(r.edits):4d} blocs {len(r.place):4d} modeles  {'ERREURS : ' + '; '.join(r.errs[:6]) if r.errs else 'ok'}")
    ok = ok and not r.errs
print(f"\nTOTAL : {len(lib.ROOMS)} pieces, {sum(len(r.edits) for r in lib.ROOMS)} blocs, {sum(len(r.place) for r in lib.ROOMS)} modeles")
print("par type :", tot.most_common())
if ok:
    path = os.path.join(lib.DATA, "furniture_import_chateau.yml")
    lib.write(path, lib.ROOMS, "Chateau : meubles en blocs remplaces par des modeles 3D (maps/skydefender/meubles_chateau).")
    print("ecrit :", path)
else:
    print("RIEN ECRIT : corriger les erreurs.")
