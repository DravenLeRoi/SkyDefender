"""
Plan de la map SkyDefender : emplacement de chaque structure (valide avec l'utilisateur le 2026-11-21).

x vers l'est, z vers le sud (le nord est en -z). Les structures sont FIXES et integrees a la carte.
`pad` = (rayon du replat, y force ou None pour garder la hauteur moyenne) : le terrain est aplani la.
"""

LAC_CENTRE = (200, 200)        # ellipse : demi-axe 170 le long de la rive, 100 vers le large
LAC_AXES = (170, 100)
# ilots du lac : (x, z, rayon, y du sommet). Ceux du cercle de rayon 330 portent les points d'apparition
# de la bordure 350 qui tomberaient sinon dans l'eau.
LAC_ILOTS = [(200, 200, 15, 71.0), (297, 145, 12, 69.0), (269, 192, 11, 68.6), (233, 233, 13, 69.2),
             (192, 269, 11, 68.6), (145, 297, 12, 69.0), (150, 205, 8, 68.2), (212, 150, 8, 68.2),
             (255, 262, 7, 68.0)]

SITES = {
    # ---- parc de Poudlard (centre, sous l'ile)
    "cercle_de_pierres": dict(pos=(0, 0), pad=(10, None), quadrant="centre", taille="petite"),
    "cabane_de_hagrid": dict(pos=(-62, 58), pad=(13, None), quadrant="centre", taille="petite"),
    "saule_cogneur": dict(pos=(68, -52), pad=(11, None), quadrant="centre", taille="petite"),
    "chambre_des_secrets": dict(pos=(12, 86), pad=(9, None), quadrant="centre", taille="grande", sous_sol=True),
    # ---- nord-ouest : montagnes et Pre-au-Lard
    "pre_au_lard": dict(pos=(-126, -126), pad=(44, 84), quadrant="NO", taille="grande"),
    "cabane_hurlante": dict(pos=(-252, -92), pad=(13, None), quadrant="NO", taille="moyenne"),
    "gare": dict(pos=(-92, -292), pad=(24, None), emprise=32, quadrant="NO", taille="grande"),
    # ---- nord-est : Foret Interdite
    "repaire_d_aragog": dict(pos=(140, -140), pad=(14, None), quadrant="NE", taille="grande", sous_sol=True),
    "clairiere_des_centaures": dict(pos=(282, -162), pad=(18, None), quadrant="NE", taille="moyenne"),
    "voiture_des_weasley": dict(pos=(92, -252), pad=(8, None), quadrant="NE", taille="petite"),
    # ---- sud-est : Lac Noir et marais
    "cabanes_sur_pilotis": dict(pos=(124, 128), pad=(0, None), emprise=24, centre_emprise=(131, 137), quadrant="SE", taille="moyenne"),
    "epave_de_durmstrang": dict(pos=(165, 238), pad=(0, None), emprise=28, quadrant="SE", taille="grande"),
    "village_des_etres_de_l_eau": dict(pos=(242, 176), pad=(0, None), emprise=24, quadrant="SE", taille="grande", sous_l_eau=True),
    "tombeau_blanc": dict(pos=LAC_CENTRE, pad=(0, None), emprise=10, quadrant="SE", taille="petite"),
    "grotte_inondee": dict(pos=(332, 262), pad=(0, None), emprise=20, quadrant="SE", taille="grande", sous_sol=True),
    # ---- sud-ouest : lande
    "cimetiere": dict(pos=(-150, 136), pad=(22, None), quadrant="SO", taille="grande"),
    "maison_des_gaunt": dict(pos=(-242, 222), pad=(13, None), quadrant="SO", taille="moyenne"),
    "mine_des_gobelins": dict(pos=(-132, 292), pad=(13, None), quadrant="SO", taille="grande", sous_sol=True),
}
