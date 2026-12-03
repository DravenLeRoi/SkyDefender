"""Vues rapprochees depuis le cache : python vues.py nom,x0,z0,x1,z1[,ymin[,ymax]] ...  (rendu fidele render.py)."""
import sys
import numpy as np
from sd_common import *
import render
w = World(); assert w.load_cache("monde")
for arg in sys.argv[1:]:
    a = arg.split(",")
    n, (x0, z0, x1, z1) = a[0], map(int, a[1:5])
    sub = w.G[:, z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
    ys = np.nonzero(sub.reshape(sub.shape[0], -1).any(axis=1))[0]
    hh = w.height[z0 + HALF:z1 + HALF + 1, x0 + HALF:x1 + HALF + 1]
    y0 = int(a[5]) if len(a) > 5 else int(hh.min()) - 3
    y1 = int(a[6]) if len(a) > 6 else min(int(ys[-1]), 140)
    s = extract(w, x0, y0, z0, x1, y1, z1)
    render.render_iso(s, APERCUS + f"/zoom_{n}.png", angle=0, max_size=1500)
    print(n, y0, y1)
