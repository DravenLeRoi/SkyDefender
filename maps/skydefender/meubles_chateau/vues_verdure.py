"""Images de ce que verdure.py prepare (build/tmp/iles) : iles vues en perspective, ile principale vue de dessus
avant et apres, plans des quatre niveaux de la tour de l'horloge. Les objets 3D sont remplaces par un bloc qui leur
ressemble (buisson = azalee, rocher = pierre moussue...), le rendu ne sachant dessiner que des blocs.
"""
import math
import os
import sys

import lib
sys.path.insert(0, os.path.join(lib.ROOT, "maps"))
import render
from schemlib import Schematic

OUT = os.path.join(lib.ROOT, "build", "tmp", "iles")
PROXY = {"buisson": ["azalea_leaves"], "buisson_fleuri": ["flowering_azalea_leaves"], "arbuste": ["spruce_fence", "oak_leaves"],
         "fougere": ["fern"], "massif_fleurs": ["pink_tulip"], "champignons": ["red_mushroom"], "souche": ["oak_log[axis=y]"],
         "rocher": ["mossy_cobblestone"], "botte_foin": ["hay_block[axis=y]"], "tonneau": ["barrel"], "banc_pierre": ["stone_slab"],
         "citrouille_geante": ["pumpkin"], "epouvantail": ["spruce_fence", "carved_pumpkin"], "puits": ["cobblestone_wall"]}


def shot(name, box, get, models, angles=(0,), y0=176, y1=214, top=False):
    x0, x1, z0, z1 = box
    s = Schematic((x0, y0, z0), (x1 - x0 + 1, y1 - y0 + 1, z1 - z0 + 1), (x0, y0, z0))
    for x in range(x0, x1 + 1):
        for z in range(z0, z1 + 1):
            for y in range(y0, y1 + 1):
                b = get(x, y, z)
                if not lib.empty(b.split("[")[0]):
                    s.set(x, y, z, b)
    for (t, x, y, z, yaw) in models:
        fx, fz = math.floor(x), math.floor(z)
        if t in PROXY and x0 <= fx <= x1 and z0 <= fz <= z1 and y0 <= y < y1 - 1:
            for k, b in enumerate(PROXY[t]):
                s.set(fx, int(y) + k, fz, b)
    os.makedirs(OUT, exist_ok=True)
    if top:
        p = os.path.join(OUT, f"{name}.png")
        render.render_top(s, p, max_size=1500)
        print(p)
        return
    for a in angles:
        p = os.path.join(OUT, f"{name}_{a}.png")
        render.render_iso(s, p, angle=a, max_size=1500, bg="sky")
        print(p)


COLORS = {"sieges": (150, 96, 52), "tables": (176, 122, 70), "rangement": (120, 82, 46), "lits": (163, 42, 34),
          "lumieres": (240, 190, 70), "magie": (120, 80, 180), "decor": (190, 120, 70), "exterieur": (90, 140, 80), "donjon": (110, 110, 120)}


def plans(pieces, live):
    """Un plan par niveau de la tour : murs, vitres, echelle, objets avec leur nom."""
    from PIL import Image, ImageDraw, ImageFont
    C = 64
    x0, x1, z0, z1 = 4, 15, -109, -98
    font = ImageFont.truetype("arial.ttf", 11) if os.name == "nt" else ImageFont.load_default()
    big = ImageFont.truetype("arialbd.ttf", 20) if os.name == "nt" else font
    wd, hg = (x1 - x0 + 1) * C, (z1 - z0 + 1) * C + 40
    sheet = Image.new("RGB", (wd * 2 + 30, hg * 2 + 30), (30, 30, 38))
    for k, p in enumerate(pieces):
        im = Image.new("RGB", (wd, hg), (30, 30, 38))
        d = ImageDraw.Draw(im)
        d.text((8, 8), f"{p.name}  (y = {p.y})", font=big, fill=(240, 220, 160))
        for x in range(x0, x1 + 1):
            for z in range(z0, z1 + 1):
                b = live.b(x, p.y + 3, z) if "pane" in live.b(x, p.y + 3, z) else live.b(x, p.y, z)
                r = [(x - x0) * C, (z - z0) * C + 40, (x - x0 + 1) * C - 1, (z - z0 + 1) * C + 39]
                col = (222, 205, 160) if lib.empty(b) else (140, 200, 230) if "pane" in b else (120, 80, 40) if "ladder" in b or "door" in b \
                    else (232, 232, 236) if "quartz" in b else (230, 180, 60) if "gold" in b else (70, 70, 78)
                if lib.empty(live.b(x, p.y, z)) and not lib.empty(live.b(x, p.y - 1, z)) or not lib.empty(b):
                    d.rectangle(r, fill=col, outline=(50, 50, 58))
                if "ladder" in live.b(x, p.y, z) or "ladder" in live.b(x, p.y - 1, z):
                    d.rectangle(r, fill=(150, 105, 60), outline=(50, 50, 58))
                    d.text((r[0] + 6, r[1] + 24), "echelle", font=font, fill=(20, 20, 20))
        for (x, y, z), s in p.edits.items():
            cx, cz = (x - x0 + 0.5) * C, (z - z0 + 0.5) * C + 40
            if "chain" in s:
                horiz = "axis=x" in s
                d.line([(cx - (C / 2 if horiz else 0), cz - (0 if horiz else C / 2)), (cx + (C / 2 if horiz else 0), cz + (0 if horiz else C / 2))]
                       if "axis=y" not in s else [(cx - 5, cz), (cx + 5, cz)], fill=(60, 60, 70), width=5)
            else:
                d.rectangle([cx - 14, cz - 14, cx + 14, cz + 14], fill=(60, 60, 70))
                d.text((cx - 13, cz + 16), "poids", font=font, fill=(20, 20, 20))
        for (t, x, y, z, yaw) in sorted(p.place, key=lambda q: q[2]):
            ty = lib.TYPES[t]
            pts = []
            for hb in ty["hitboxes"]:
                for (a, c) in ((hb[0] - hb[3] / 2, hb[2] - hb[3] / 2), (hb[0] + hb[3] / 2, hb[2] + hb[3] / 2)):
                    o = lib.off(a, c, yaw)
                    pts.append((x + o[0], z + o[1]))
            ax0, ax1 = min(q[0] for q in pts), max(q[0] for q in pts)
            az0, az1 = min(q[1] for q in pts), max(q[1] for q in pts)
            col = COLORS.get(ty["category"], (150, 150, 150))
            r = [(ax0 - x0) * C, (az0 - z0) * C + 40, (ax1 - x0) * C, (az1 - z0) * C + 40]
            d.rectangle(r, fill=col, outline=(20, 20, 20), width=2)
            label = ty["name"].replace(" en bois", "")
            words, line, lines = label.split(), "", []
            for wv in words:
                if len(line) + len(wv) > 11 and line:
                    lines.append(line)
                    line = wv
                else:
                    line = (line + " " + wv).strip()
            lines.append(line)
            for i, l in enumerate(lines[:3]):
                d.text((r[0] + 3, r[1] + 2 + i * 12), l, font=font, fill=(255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0))
        sheet.paste(im, (10 + (k % 2) * (wd + 10), 10 + (k // 2) * (hg + 10)))
    sheet = sheet.resize((sheet.width * 3 // 5, sheet.height * 3 // 5))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "tour_horloge_plans.png")
    sheet.save(path)
    print(path)


def shots(w, pieces):
    models = w.models + w.kept
    shot("serre", (92, 142, -24, 36), w.at, models, angles=(0, 2))
    shot("ile_nord", (-14, 36, -122, -84), w.at, models, angles=(0,), y1=240)
    shot("ile_sud", (-12, 52, 83, 125), w.at, models, angles=(0,))
    shot("principale_avant", (-70, 90, -70, 72), w.live.at, [], y0=186, y1=279, top=True)
    shot("principale_apres", (-70, 90, -70, 72), w.at, models, y0=186, y1=279, top=True)
    plans(pieces, w.live)
