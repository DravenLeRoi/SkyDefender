"""Analyse du chateau SKY2 (apres decalage) : palette, plan des hauteurs, emprise. Ecrit apercus/chateau_plan.png."""
import collections
import numpy as np
from PIL import Image, ImageDraw
import sd_common
from sd_common import APERCUS
from schemlib import Schematic
import chateau, blockcolors

s = Schematic.load(chateau.LOCAL)
g = np.frombuffer(s.data, dtype=np.uint16).reshape(s.H, s.L, s.W)
dx, dy, dz = chateau.SHIFT
names = s.names
cnt = np.bincount(g.reshape(-1), minlength=len(names))
top = sorted(((int(c), names[i].split(":")[-1]) for i, c in enumerate(cnt) if i and c), reverse=True)
agg = collections.Counter()
for c, n in top:
    agg[n.split("[")[0]] += c
print("PALETTE", [(n, c) for n, c in agg.most_common(45)])
solid = g != 0
H = s.H
idx = H - 1 - np.argmax(solid[::-1], axis=0)
has = solid.any(axis=0)
ys, zs, xs = np.nonzero(solid)
print("emprise monde x", xs.min() + s.mx + dx, xs.max() + s.mx + dx, "z", zs.min() + s.mz + dz, zs.max() + s.mz + dz,
      "y", ys.min() + s.my, ys.max() + s.my)
# plan : couleur du bloc du dessus, quadrillage tous les 10 blocs (coordonnees du monde)
sc = 7
ids = np.take_along_axis(g, idx[None], 0)[0]
img = np.zeros((s.L, s.W, 3), np.uint8)
for i, n in enumerate(names):
    if i:
        img[ids == i] = blockcolors.info(n).get("top", (200, 0, 200))
img[~has] = (16, 16, 24)
im = Image.fromarray(np.repeat(np.repeat(img, sc, 0), sc, 1))
d = ImageDraw.Draw(im)
x0w, z0w = s.mx + dx, s.mz + dz
for xw in range(-140, 141, 10):
    px = (xw - x0w) * sc
    if 0 <= px < im.width:
        d.line([(px, 0), (px, im.height)], fill=(255, 255, 255) if xw % 50 == 0 else (90, 90, 90))
        d.text((px + 2, 2), str(xw), fill=(255, 255, 0))
for zw in range(-140, 141, 10):
    pz = (zw - z0w) * sc
    if 0 <= pz < im.height:
        d.line([(0, pz), (im.width, pz)], fill=(255, 255, 255) if zw % 50 == 0 else (90, 90, 90))
        d.text((2, pz + 2), str(zw), fill=(255, 255, 0))
im.save(APERCUS + "/chateau_plan.png")
# hauteur du dessus par colonne (monde) : resume des tours
hh = np.where(has, idx + s.my, 0)
print("plus hauts points :")
flat = [(int(hh[z, x]), x + x0w, z + z0w) for z in range(s.L) for x in range(s.W) if hh[z, x] >= 236]
seen = []
for h, x, z in sorted(flat, reverse=True):
    if all(abs(x - a) + abs(z - b) > 8 for _, a, b in seen):
        seen.append((h, x, z)); print("  ", h, x, z, names[g[h - s.my, z - z0w, x - x0w]])
# sol : hauteur des colonnes d'herbe
gr = [i for i, n in enumerate(names) if n.split(":")[-1].split("[")[0] in ("grass_block", "dirt_path", "podzol", "coarse_dirt", "moss_block")]
m = np.isin(ids, gr) & has
print("sol herbe : y", np.bincount(hh[m]).argmax(), "colonnes", int(m.sum()))
bot = np.argmax(solid, axis=0) + s.my
print("dessous de l'ile : y min", int(bot[has].min()), "mediane", int(np.median(bot[has])))
np.save(sd_common.CACHE + "/chateau_top.npy", hh)
