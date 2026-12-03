"""Images des iles telles que iles.py les construit (blocs seulement : les objets 3D n'y figurent pas)."""
import collections
import os
import sys

import lib
sys.path.insert(0, os.path.join(lib.ROOT, "maps"))
import render
from schemlib import Schematic

import iles
import large
import ponts

live = large.Wide()
edits, _ = ponts.build()
iles.nord(edits)
iles.sud(edits)
east = collections.OrderedDict()
iles.est(live, east)
OUT = os.path.join(lib.ROOT, "build", "tmp", "iles")
os.makedirs(OUT, exist_ok=True)


def shot(name, box, get, angles=(0, 2), y0=176, y1=214):
    x0, x1, z0, z1 = box
    s = Schematic((x0, y0, z0), (x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1), (x0, y0, z0))
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            for y in range(y0, y1 + 1):
                b = get(x, y, z)
                if not lib.empty(b.split("[")[0]):
                    s.set(x, y, z, b)
    for a in angles:
        p = os.path.join(OUT, f"{name}_{a}.png")
        render.render_iso(s, p, angle=a, max_size=1300, bg="sky")
        print(p)


shot("nord", (-14, 36, -122, -64), lambda x, y, z: edits.get((x, y, z), ponts.W.at(x, y, z)))
shot("sud", (-12, 52, 64, 125), lambda x, y, z: edits.get((x, y, z), ponts.W.at(x, y, z)))
shot("est", (78, 140, -20, 32), lambda x, y, z: east.get((x, y, z), live.at(x, y, z)), angles=(0,), y1=214)
