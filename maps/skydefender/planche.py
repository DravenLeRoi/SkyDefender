"""Planche des apercus de structures : python planche.py  -> apercus/structures_planche_<n>.png"""
import os
from PIL import Image, ImageDraw
from sd_common import APERCUS
NOMS = [("cercle_de_pierres", "Cercle de pierres"), ("cabane_de_hagrid", "Cabane de Hagrid"), ("saule_cogneur", "Saule Cogneur"),
        ("pre_au_lard", "Pre-au-Lard"), ("cabane_hurlante", "Cabane hurlante"), ("gare", "Gare et Poudlard Express"),
        ("repaire_d_aragog", "Repaire d'Aragog (surface)"), ("clairiere_des_centaures", "Clairiere des centaures"),
        ("voiture_des_weasley", "Voiture des Weasley"), ("cimetiere", "Cimetiere"), ("maison_des_gaunt", "Maison des Gaunt"),
        ("mine_des_gobelins", "Mine des gobelins (surface)"), ("cabanes_sur_pilotis", "Cabanes sur pilotis"),
        ("epave_de_durmstrang", "Epave de Durmstrang"), ("tombeau_blanc", "Tombeau blanc"),
        ("grotte_inondee", "Grotte inondee")]
CW, CH = 620, 470
for part in range(0, len(NOMS), 8):
    items = NOMS[part:part + 8]
    sheet = Image.new("RGB", (CW * 4, CH * 2), (24, 22, 30))
    d = ImageDraw.Draw(sheet)
    for i, (key, label) in enumerate(items):
        p = os.path.join(APERCUS, f"s_{key}_0.png")
        if not os.path.isfile(p):
            continue
        im = Image.open(p).convert("RGB")
        im.thumbnail((CW - 16, CH - 44))
        ox, oy = (i % 4) * CW, (i // 4) * CH
        sheet.paste(im, (ox + (CW - im.width) // 2, oy + 36 + (CH - 44 - im.height) // 2))
        d.text((ox + 12, oy + 10), label, fill=(255, 255, 255))
    out = os.path.join(APERCUS, f"structures_planche_{part // 8 + 1}.png")
    sheet.save(out)
    print(out)
