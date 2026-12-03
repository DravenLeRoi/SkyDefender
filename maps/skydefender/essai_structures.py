#!/usr/bin/env python3
"""
Essai rapide d'une ou plusieurs structures sur le terrain en cache (quart central de la carte) :

    SD_HALF=320 python generer.py --apercus --cache          # une fois : met le terrain en cache
    SD_HALF=320 python essai_structures.py structures_parc.cabane_de_hagrid[:rayon[:ymin[:ymax]]] ...

Ecrit apercus/s_<nom>_<angle>.png (rendu fidele de render.py, deux angles), et une coupe si `:coupe`.
"""
import importlib
import sys
import time

import numpy as np

import decor
import render
import vegetation
from plan import SITES
from sd_common import APERCUS, HALF, World, check_world, extract

t0 = time.time()
w = World()
assert w.load_cache("monde"), "pas de cache : lancer generer.py --apercus --cache"
jobs = []
for arg in sys.argv[1:]:
    parts = arg.split(":")
    mod, fn = parts[0].rsplit(".", 1)
    getattr(importlib.import_module(mod), fn)(w)
    jobs.append((fn, parts[1:]))
vegetation.fix_leaves(w, log=lambda *a: None)
decor.connect(w, log=print)
decor.fondre(w, log=print)
rep, _ = check_world(w, print)
for fn, opts in jobs:
    x, z = SITES[fn]["pos"]
    rad = int(opts[0]) if opts and opts[0] else 22
    gy = w.h(x, z)
    y0 = int(opts[1]) if len(opts) > 1 and opts[1] else gy - 3
    y1 = int(opts[2]) if len(opts) > 2 and opts[2] else min(gy + 45, 140)
    s = extract(w, x - rad, y0, z - rad, x + rad, y1, z + rad)
    for ang in (0, 2):
        render.render_iso(s, f"{APERCUS}/s_{fn}_{ang}.png", angle=ang, max_size=1300)
    if "coupe" in opts:
        render.render_iso(s, f"{APERCUS}/s_{fn}_coupe.png", angle=0, max_size=1300,
                          keep=lambda xx, yy, zz: zz <= z)
        render.render_iso(s, f"{APERCUS}/s_{fn}_coupex.png", angle=0, max_size=1300,
                          keep=lambda xx, yy, zz: xx <= x)
    print(fn, "ok", f"{time.time() - t0:.0f} s", [k for k in w.coffres if k[4] == fn][:3], len([k for k in w.coffres if k[4] == fn]))
