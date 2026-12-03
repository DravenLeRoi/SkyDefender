#!/usr/bin/env python3
"""Essai du chateau agrandi sur le terrain en cache : SD_HALF=320 python essai_chateau.py [iso]"""
import sys
import time
import sd_common
from sd_common import *
import chateau, decor, vegetation, render
t0 = time.time()
w = World(); assert w.load_cache("monde")
chateau.place(w)
base, _ = check_world(w, lambda *a: None, y_max=HEIGHT)
print("chateau d'origine :", base)
chateau.agrandir(w)
chateau.magie(w)
vegetation.fix_leaves(w, y0=140, y1=310)
decor.connect(w)
decor.fondre(w)
rep, _ = check_world(w, print, y_max=HEIGHT)
print(f"{time.time() - t0:.0f} s")
render_oblique(w, APERCUS + "/chateau_sud.png", angle=0, scale=3, box=(-170, -170, 190, 170), y_min=141)
render_oblique(w, APERCUS + "/chateau_est.png", angle=1, scale=3, box=(-170, -170, 190, 170), y_min=141)
render_plan(w, APERCUS + "/chateau_dessus.png", scale=4, circles=None, box=(-170, -170, 190, 170))
if "iso" in sys.argv:
    s = extract(w, -140, 141, -155, 168, 305, 158)
    render.render_iso(s, APERCUS + "/chateau_iso_0.png", angle=0, max_size=2000)
    render.render_iso(s, APERCUS + "/chateau_iso_2.png", angle=2, max_size=2000)
print(f"{time.time() - t0:.0f} s", getattr(w, "chateau_sites", None))
