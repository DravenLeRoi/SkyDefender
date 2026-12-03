"""python sequence.py <planche.png> <touche|-> <délai1> <délai2> ... [--images]

Appuie sur une touche (nom de sc.py : enter = « utiliser » chez l'utilisateur ; « - » = aucune),
puis prend une capture après chaque délai (en secondes, cumulés) et les assemble en une planche
réduite : pratique pour suivre une animation ou un trajet (canon, tyrolienne, dirigeable).
Avec --images, chaque capture est aussi gardée en taille réelle (<planche>_1.png, _2.png...).
"""
import importlib.util
import os
import sys
import time

import pygetwindow as gw
from PIL import Image, ImageGrab

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("sc", os.path.join(here, "sc.py"))
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

full = "--images" in sys.argv
args = [v for v in sys.argv[1:] if v != "--images"]
out, key, delays = args[0], args[1], [float(v) for v in args[2:]]
w = [w for w in gw.getAllWindows() if w.title.startswith("Minecraft")][0]
if not w.isActive:
    try:
        w.activate()
    except Exception:
        pass
    time.sleep(0.6)
if key != "-":
    sc.tap(sc.SC[key])
shots = []
for d in delays:
    time.sleep(d)
    shots.append(ImageGrab.grab(bbox=(w.left, w.top, w.right, w.bottom), all_screens=True))
cols = 2 if len(shots) > 1 else 1
rows = (len(shots) + cols - 1) // cols
cw, ch = 644, 352
sheet = Image.new("RGB", (cols * cw, rows * ch))
for k, im in enumerate(shots):
    sheet.paste(im.resize((cw, ch)), ((k % cols) * cw, (k // cols) * ch))
sheet.save(out)
if full:
    for k, im in enumerate(shots):
        im.save(out.rsplit(".", 1)[0] + f"_{k + 1}.png")
print(out)
