#!/usr/bin/env python3
"""
Amenagement en objets 3D de la carte du bas (interieurs des maisons, boutiques, donjons, exterieurs).
L'ile du Sky Defender n'est jamais touchee.

    python meubles_carte.py            ecrit sortie/furniture_import.yml (a deposer dans plugins/SkyDefender/)
    python meubles_carte.py --lot greniers   n'ecrit qu'un lot, dans sortie/furniture_import_greniers.yml
                                       (pour completer une carte deja amenagee sans rien poser en double)
    python meubles_carte.py --serveur  verifie contre la carte reellement en ligne (cache/meubles_sites_serveur.npz,
                                       fait par meubles_outils.releve_serveur(dossier du monde telecharge))
    python meubles_carte.py --serveur --correctif furniture_placed.yml
                                       ecrit sortie/furniture_import_correctif.yml : ce qu'il faut retirer, deplacer
                                       et ajouter pour amener la carte en ligne a l'amenagement courant
    python meubles_carte.py --releve   refait d'abord le releve des blocs (apres un changement des structures)
    python meubles_carte.py plan pre_au_lard 1 -40 -34 40 38     affiche le plan d'un niveau, meubles compris

Chaque fonction meuble une structure dans les coordonnees locales de son `Chantier` (structures_*.py).
Les anciens meubles en blocs (tables en barriere, chaises en escalier) sont retires par des retouches de blocs.
Convention de sens : `face` = cote vers lequel regarde l'avant du meuble. Un meuble de deux cases s'etend, vu de
derriere lui, vers sa gauche : face south -> ouest, face west -> nord, face north -> est, face east -> sud.
Un lit, un cercueil, une barque s'etendent vers l'avant (la tete est sur la case d'ancrage).
"""
from __future__ import annotations

import os
import sys

from meubles_outils import Amenagement, Etat, HERE, ecrire

SORTIE = os.path.join(HERE, "sortie", "furniture_import.yml")


def table_blocs(a, x, y, z, chaises=("east", "west")):
    """Retire une table de maisons.table() : barriere, plaque de pression et chaises en escalier."""
    a.retire(x, y, z, attendu="fence")
    a.retire(x, y + 1, z, attendu="pressure_plate")
    for d in chaises:
        dx, dz = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}[d]
        a.retire(x + dx, y, z + dz, attendu="stairs")


# ====================================================================== Pre-au-Lard
def cottage(a, x0, z0, wd, ln, porte, lit="lit", extra=None, ronde=False):
    """Maison d'habitation d'une piece (maisons.maison, un niveau) : cuisine au sud, repas au centre, lit au nord."""
    X0, X1, Z0, Z1 = x0 + 1, x0 + wd - 2, z0 + 1, z0 + ln - 2
    cx = (x0 + x0 + wd - 1) // 2
    table_blocs(a, cx, 1, Z0 + 1)
    # cuisine le long du mur sud (etabli et four deja la)
    a.pose("plan_travail", X0 + 3, 1, Z1, "north")
    a.pose("garde_manger", X0 if porte == "east" else X1, 1, Z1, "north")
    a.pose("seau", X0 + 5 if porte == "east" and wd >= 9 else X0 + 3, 1, Z1 - 1 if not (porte == "east" and wd >= 9) else Z1, "north")
    # repas
    a.pose("table_ronde" if ronde else "table", cx, 1, Z0 + 3)
    siege = "tabouret" if ronde else "chaise"
    a.pose(siege, cx, 1, Z0 + 2, "south")
    a.pose(siege, cx, 1, Z0 + 4, "north")
    a.pose(siege, cx - 1, 1, Z0 + 3, "east")
    a.pose(siege, cx + 1, 1, Z0 + 3, "west")
    a.pose("bougeoir", cx, 1, Z0 + 3, sur="table")
    # coin du feu : contre le mur ou monte la cheminee de la maison
    if porte == "east":
        a.pose("cheminee", X0, 1, Z0 + 4, "east")
        a.pose("fauteuil", X0 + 2, 1, Z0 + 5, "west")
        a.pose("porte_manteau", X1, 1, Z0 + 2, "west")
    else:
        a.pose("cheminee", X1, 1, Z0 + 5, "west")
        a.pose("fauteuil", X1 - 2, 1, Z0 + 5, "east")
        a.pose("porte_manteau", X0, 1, Z0 + 2, "east")
    # coin nuit, au nord-est
    a.pose(lit, X1, 1, Z0, "west")
    a.pose("chevet", X1 - 2, 1, Z0, "south")
    a.pose("armoire", X1, 1, Z0 + 1, "west")
    a.pose("etagere_murale", X0 + 2, 2, Z0, "south")
    if extra:
        a.pose(extra[0], X0 + extra[1], 1, Z0 + extra[2], extra[3])


def pre_au_lard(e):
    a = Amenagement(e, "pre_au_lard", "Pre-au-Lard")

    # ---- Les Trois Balais : salle au rez-de-chaussee, chambres a l'etage
    for (tx, tz) in ((-6, -25), (-1, -24), (4, -25), (7, -22), (-7, -21)):
        table_blocs(a, tx, 1, tz)
    a.retire(0, 4, -26, attendu="lantern")
    a.pose("lustre", 0, 4, -26)
    a.pose("cheminee", 2, 1, -31, "south")                       # derriere le bar, sous la cheminee de l'auberge
    for x in (-6, -3):
        a.pose("etagere_murale", x, 2, -31, "south")
    a.pose("fut_biere", 5, 1, -30, "south")
    for x in (-3, 2):
        a.pose("chopes", x, 2, -30, dy=0.5, force=True)          # sur le comptoir (dalle)
    a.ensemble("coin_repas", -6, 1, -26)
    a.pose("chopes", -6, 1, -26, sur="table")
    a.pose("table_ronde", -5, 1, -22)
    for (dx, dz, f) in ((0, -1, "south"), (0, 1, "north"), (-1, 0, "east"), (1, 0, "west")):
        a.pose("tabouret", -5 + dx, 1, -22 + dz, f)
    a.pose("bougeoir", -5, 1, -22, sur="table_ronde")
    a.pose("table_longue", 5, 1, -25, "south")
    a.pose("banc", 5, 1, -26, "south")
    a.pose("banc", 4, 1, -24, "north")
    a.pose("chopes", 5, 1, -25, sur="table_longue")
    a.pose("table", 6, 1, -21)
    a.pose("chaise", 5, 1, -21, "east")
    a.pose("chaise", 7, 1, -21, "west")
    a.pose("bougeoir", 6, 1, -21, sur="table")
    a.pose("porte_manteau", 2, 1, -20, "north")
    a.pose("tonneau", -9, 1, -20)
    a.pose("tonneau", -9, 1, -21)
    a.pose("trophee_cerf", -9, 3, -25, "east")
    a.pose("tableau", 9, 3, -25, "west")
    # etage : quatre lits d'auberge
    for (x, z, f, lit) in ((-9, -27, "east", "lit"), (-9, -23, "east", "lit_vert"), (9, -27, "west", "lit_bleu"), (9, -23, "west", "lit_jaune")):
        a.pose(lit, x, 6, z, f)
        a.pose("chevet", x, 6, z + 1, f)
    a.pose("armoire", 3, 6, -31, "south")
    a.pose("commode", -5, 6, -31, "south")
    a.pose("miroir", -6, 6, -31, "south")
    a.pose("tapis_rouge", 0, 6, -25, dx=0.5)
    a.pose("table_basse", 0, 6, -21)
    a.pose("fauteuil", -2, 6, -21, "east")
    a.pose("fauteuil", 2, 6, -21, "west")
    a.pose("malle", 5, 6, -20, "north")
    a.pose("baignoire", 7, 6, -31, "south")                      # coin toilette
    a.pose("baquet", 5, 6, -31)

    # ---- Honeydukes : confiserie, logement a l'etage
    for x in (17, 19, 21):
        a.pose("presentoir_bonbons", x, 1, -6, "south")
    for x in (16, 18):
        a.pose("presentoir_bonbons", x, 1, 4, "north")
    a.pose("bocaux_bonbons", 17, 2, -2)
    a.pose("bocaux_bonbons", 20, 2, -2)
    a.pose("tabouret", 19, 1, -3, "south")
    a.pose("tonneau", 23, 1, 4)
    a.pose("caisse", 20, 1, 4)
    a.pose("panier", 15, 1, 1)
    a.pose("plante", 15, 1, -3)
    a.pose("lit_jaune", 23, 6, -1, "west")
    a.pose("chevet", 23, 6, 0, "west")
    a.pose("armoire", 19, 6, -6, "south")
    a.pose("fourneau", 21, 6, -6, "south")
    a.pose("table", 17, 6, 1)
    a.pose("chaise", 17, 6, 2, "north")
    a.pose("bocaux_bonbons", 17, 6, 1, sur="table")
    a.pose("caisses_pile", 23, 6, 4)
    a.pose("sacs", 22, 6, 4)
    a.pose("caisse", 20, 6, 4)

    # ---- Zonko : farces et attrapes, atelier a l'etage
    for x in (-21, -19, -17):
        a.pose("etagere_farces", x, 1, -6, "south")
    for x in (-20, -18, -16):
        a.pose("etagere_farces", x, 1, 4, "north")
    a.pose("comptoir", -19, 1, -1, "east")
    a.pose("tabouret", -20, 1, 0, "east")
    a.pose("caisse", -23, 1, -4)
    a.pose("tonneau", -23, 1, 0)
    a.pose("caisses_pile", -23, 1, 3)
    a.pose("citrouille", -15, 1, 3, "north")
    a.pose("bureau", -18, 6, -6, "south")
    a.pose("chaise", -18, 6, -5, "north")
    a.pose("lit_vert", -23, 6, 3, "east")
    a.pose("chevet", -23, 6, 2, "east")
    a.pose("malle", -15, 6, -3, "west")
    a.pose("caisses_pile", -15, 6, 2)
    a.pose("etagere_farces", -21, 6, 4, "north")
    a.pose("boule_cristal", -15, 6, -6)

    # ---- forge
    a.pose("soufflet", -21, 1, 14, "south")                    # tuyere vers le four
    a.pose("etabli_forgeron", -17, 1, 14, "south")
    a.pose("ratelier_armes", -14, 1, 14, "west")
    a.pose("armure", -14, 1, 20, "west")
    a.pose("sacs", -20, 1, 21, "north")
    a.pose("bouclier_mural", -16, 3, 21, "north")
    a.pose("brasero", -18, 1, 18)
    a.pose("tonneau", -22, 1, 21)

    # ---- librairie, salle d'enchantement a l'etage
    for x in (17, 18, 20, 21):
        a.pose("bibliotheque", x, 1, 14, "south")
    a.pose("bureau", 16, 1, 20, "west")
    a.pose("chaise", 17, 1, 20, "west")
    a.pose("fauteuil", 20, 1, 17, "west")
    a.pose("pile_livres", 20, 1, 21)
    a.pose("pile_livres", 15, 1, 16)
    a.pose("globe", 22, 1, 15)
    a.pose("plante", 14, 1, 23)
    a.pose("chandelier", 21, 1, 21)
    a.pose("table_potions", 19, 6, 14, "south")
    a.pose("boule_cristal", 15, 6, 15)
    a.pose("telescope", 21, 6, 15, "east")
    a.pose("pile_livres", 20, 6, 23)
    a.pose("lutrin", 16, 6, 23, "north")
    a.pose("sablier", 22, 6, 23)

    # ---- maisons
    cottage(a, -33, -29, 9, 10, "east", lit="lit", extra=("balai", 3, 0, "south"))
    cottage(a, 25, -29, 9, 10, "west", lit="lit_bleu", ronde=True, extra=("cage_hibou", 2, 6, "north"))
    cottage(a, -38, -5, 8, 10, "east", lit="lit_vert", extra=("plante", 4, 6, "north"))
    cottage(a, 30, -5, 8, 10, "west", lit="lit_jaune", ronde=True, extra=("pile_livres", 1, 5, "north"))

    # ---- bureau de poste (tour aux hiboux)
    a.pose("comptoir", -1, 1, 30, "north")
    a.pose("tabouret", 0, 1, 31, "north")
    a.pose("casiers_poste", 3, 1, 30, "west")
    a.pose("casiers_poste", 3, 1, 32, "west")
    a.pose("sac_postal", -2, 1, 33)
    a.pose("sac_postal", -1, 1, 34)
    for (x, y, z) in ((-1, 7, 29), (2, 7, 32), (0, 7, 33), (-1, 13, 33), (1, 13, 29), (2, 19, 31), (-1, 19, 33)):
        a.pose("perchoir_hiboux", x, y, z, "north" if z > 31 else "south")
    a.pose("casiers_poste", 3, 7, 31, "west")
    a.pose("cage_hibou", 1, 7, 29)
    a.pose("sac_postal", 2, 13, 30)

    # ---- place du village et rues
    a.pose("banc_pierre", 1, 1, -6, "south")
    a.pose("banc_pierre", -1, 1, 6, "north")
    a.pose("banc_pierre", -6, 1, -1, "east")
    a.pose("banc_pierre", 6, 1, 0, "west")
    a.pose("etal_marche", -5, 1, -8, "south")
    a.pose("etal_marche", 5, 1, 8, "north")
    a.pose("charrette", -7, 1, 6, "east")
    a.pose("caisses_pile", 7, 1, -7)
    a.pose("tonneau", 6, 1, -8)
    a.pose("botte_foin", -8, 1, 5)
    a.pose("panneau", 3, 1, -10)
    a.pose("puits", -10, 1, -12)
    a.pose("tas_buches", -17, 1, 23, "south")
    a.pose("brouette", -12, 1, 15, "south")
    a.pose("banc", 4, 1, -18, "south")
    a.pose("banc", -3, 1, -18, "south")
    return a


# ====================================================================== batiments isoles
def cabane_de_hagrid(e):
    a = Amenagement(e, "cabane_de_hagrid", "Cabane de Hagrid")
    a.retire(0, 1, -3, attendu="fence")
    a.retire(0, 2, -3, attendu="carpet")
    a.retire(1, 1, -3, attendu="stairs")
    a.retire(-2, 1, 2, attendu="wool")
    a.retire(-1, 1, 2, attendu="wool")
    a.pose("table_ronde", 0, 1, -3)
    a.pose("fauteuil", 1, 1, -3, "west")
    a.pose("tabouret", -1, 1, -3, "east")
    a.pose("chopes", 0, 1, -3, sur="table_ronde")
    a.pose("chaudron_fumant", 3, 1, -3)                          # sous la cheminee
    a.pose("lit", -3, 1, 2, "east")
    a.pose("chevet", -3, 1, 3, "east")
    a.pose("sacs", 4, 1, 0)
    a.pose("tonneau", -4, 1, 0)
    a.pose("porte_manteau", 1, 1, 4, "north")
    a.pose("panier", 2, 1, 1)
    # dehors : niche de Crockdur, potager
    a.au_sol("niche_chien", 2, 7, "south")
    a.au_sol("seau", -1, 6)
    a.pose("citrouille_geante", 10, 1, -3)
    a.pose("citrouille_geante", 11, 1, 2)
    a.pose("brouette", 9, 1, 3, "west")
    return a


def cabane_hurlante(e):
    a = Amenagement(e, "cabane_hurlante", "Cabane hurlante")
    # rez-de-chaussee : salon a l'abandon, meubles de travers
    a.pose("table", 1, 1, 0, 20)
    a.pose("chaise", 2, 1, 1, 115)
    a.pose("fauteuil", -2, 1, 2, 200)
    a.pose("horloge", 3, 1, -1, "west")
    a.pose("tableau", 0, 3, -3, "south")
    a.pose("caisse", -3, 1, -3)
    a.pose("miroir", -3, 1, 0, "east")
    a.pose("toiles", 3, 1, 3, "west")
    a.pose("toiles", -3, 1, 3, "north")
    a.pose("ossements", -1, 1, -3)
    # premier etage : la chambre
    a.pose("lit_baldaquin", 4, 6, -2, "west")
    a.pose("chevet", 4, 6, -3, "west")
    a.pose("armoire_ouverte", 1, 6, -3, "south")
    a.pose("chaise", 0, 6, 1, 135)
    a.pose("malle", -2, 6, 1, "east")
    a.pose("tapis_vert", 1, 6, 0, 15)
    a.pose("toiles", -2, 6, 3, "north")
    a.pose("toiles", 4, 6, 1, "west")
    # deuxieme etage : le bureau
    a.pose("bureau", 2, 11, -2, "south")
    a.pose("chaise", 2, 11, -1, 160)
    a.pose("crane", 1, 11, -2, sur="bureau")
    a.pose("bibliotheque", 4, 11, 0, "west")
    a.pose("pile_livres", 4, 11, 4)
    a.pose("fauteuil", -1, 11, 3, 30)
    a.pose("toiles", -2, 11, 4, "north")
    # grenier
    a.pose("caisse", 0, 16, 0, 25)
    a.pose("malle", -1, 16, 3, "north")
    a.pose("ossements", 2, 16, 1)
    a.pose("sacs", 4, 16, -1)
    return a


def maison_des_gaunt(e):
    a = Amenagement(e, "maison_des_gaunt", "Maison des Gaunt")
    a.pose("cheminee", 2, 1, -3, "south")
    a.pose("fauteuil", 1, 1, -1, "north")
    a.pose("tapis_vert", -1, 1, 0)                               # cache la trappe de la cachette
    a.pose("table", 2, 1, 1)
    a.pose("chaise", 1, 1, 1, "east")
    a.pose("tabouret", 3, 1, 1, "west")
    a.pose("crane", 2, 1, 1, sur="table")
    a.pose("lit_vert", -4, 1, 1, "east")
    a.pose("etagere_potions", 4, 1, -1, "west")
    a.pose("toiles", 4, 1, -3, "south")
    a.pose("ossements", -4, 1, -1)
    a.pose("caisse", -2, 1, -3)
    a.au_sol("puits", 9, -2)
    a.au_sol("pierre_tombale", -9, 3, "east")
    a.au_sol("brouette", 8, 5, 40)
    return a


def gare(e):
    """
    La gare du serveur a ete retouchee en jeu (2026-11-29) : quai et train abaisses d'un bloc, tour de l'horloge
    retiree du hall et remplacee par un guichet en U (dalles hautes). Les deux etats sont geres : `q` = niveau des
    pieds sur le quai, `guichet` = hall refait.
    """
    a = Amenagement(e, "gare", "Gare de Pre-au-Lard")
    q = 2 if a.solide(0, 1, 2) else 1
    guichet = a.base(0, 1, -6).endswith("_slab")
    if q == 2:      # la porte du batiment donnait sur la bordure du quai, haute d'un bloc : une marche
        a.bloc(0, 1, -1, "stone_brick_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]")
    elif a.base(0, 1, -1).endswith("_stairs"):
        a.retire(0, 1, -1)                                       # quai abaisse : la marche ne sert plus
    a.pose("banc_dossier", -7, 1, -6, "east")
    a.pose("valises", -5, 1, -9)
    a.pose("plante", -7, 1, -3)
    if guichet:
        a.pose("banc_dossier", -5, 1, -3, "north")
        a.pose("tabouret", 0, 1, -8, "south")
        a.pose("casiers_poste", -1, 1, -9, "south")
        a.pose("casiers_poste", 1, 1, -9, "south")
        a.pose("pile_livres", 1, 2, -6, 20, dy=0.0, force=True)
        a.pose("lanterne", -2, 2, -6, force=True)
        a.pose("banc_dossier", 7, 1, -6, "west")
        a.pose("horloge", 7, 1, -3, "west")
        a.pose("valises", 5, 1, -9)
        a.pose("sac_postal", 7, 1, -9)
    else:
        a.retire(3, 1, -6, attendu="stairs")
        a.pose("banc_dossier", -3, 1, -5, "west")
        a.pose("comptoir", 5, 1, -4, "south")
        a.pose("tabouret", 5, 1, -5, "south")
        a.pose("casiers_poste", 7, 1, -7, "west")
        a.pose("valises", 7, 1, -3)
        a.pose("horloge", 3, 1, -9, "south")
    # quai
    a.pose("banc_dossier", 5, q, -1, "south")
    a.pose("banc_dossier", -4, q, -1, "south")
    a.pose("chariot_bagages", -8, q, 2, "east")
    a.pose("chariot_bagages", 10, q, 1, "west")
    a.pose("valises", 2, q, 3)
    a.pose("caisses_pile", -17, q, 0)
    a.pose("tonneau", -16, q, 0)
    a.pose("sac_postal", 17, q, 0)
    a.pose("panneau", 15, q, 0)
    # wagons : banquettes de compartiment
    for x0 in (-5, -16):
        a.retire(x0 + 1, q, 7, attendu="stairs")
        a.pose("banquette_train", x0 + 2, q, 7, "south")
        a.pose("banquette_train", x0 + 6, q, 7, "north")
    return a


def cabanes_sur_pilotis(e):
    a = Amenagement(e, "cabanes_sur_pilotis", "Cabanes sur pilotis")
    # cabane du ponton
    a.pose("hamac", -2, 3, 0, "south")
    a.pose("tonneau", 0, 3, -2)
    a.pose("tabouret", 1, 3, 1, "west")
    a.pose("casier_peche", 1, 3, -1)
    # cabane du mat de guet
    a.pose("lit", 16, 3, 8, "west")
    a.pose("caisse", 13, 3, 8)
    a.pose("table", 16, 3, 6)
    a.pose("tabouret", 15, 3, 6, "east")
    a.pose("lanterne", 16, 3, 6, sur="table")
    # cabane du sud
    a.pose("hamac", 6, 3, 18, "south")
    a.pose("tonneau", 3, 3, 20)
    a.pose("casier_peche", 4, 3, 20)
    a.pose("sacs", 3, 3, 19)
    # plates-formes
    a.pose("filet_peche", 3, 3, -4, "south")
    a.pose("casier_peche", 4, 3, 0)
    a.pose("tonneau", -4, 3, 4)
    a.pose("tonneau_couche", 18, 3, 3, "south")
    a.pose("etendoir", 15, 3, 10, "south")
    a.pose("tabouret", 19, 3, 7, "east")
    a.pose("casier_peche", 11, 3, 10)
    a.pose("filet_peche", 7, 3, 23, "north")
    a.pose("casier_peche", 0, 3, 22)
    a.pose("caisses_pile", 9, 3, 15)
    # barques amarrees, posees sur l'eau
    a.pose("barque", 7, 1, -2, "south", dy=-0.35, force=True)
    a.pose("barque", -1, 1, 19, "east", dy=-0.35, force=True)
    return a


def mine_des_gobelins(e):
    a = Amenagement(e, "mine_des_gobelins", "Mine des gobelins")
    A, B = 42 - a.oy, 22 - a.oy
    # bureau de la mine
    a.pose("bureau", 9, 1, -4, "north")
    a.pose("chaise", 9, 1, -5, "south")
    a.pose("pioches", 7, 1, -4)
    a.pose("caisse", 11, 1, -6)
    a.pose("etagere_murale", 9, 2, -8, "south")
    # carreau de la mine
    a.au_sol("wagonnet", 0, 6, "south", force=True)
    a.au_sol("pioches", 3, 3)
    a.au_sol("caisses_pile", 4, -3)
    a.au_sol("tas_buches", 5, 2, "south")
    a.au_sol("brouette", -3, 5, "east")
    a.au_sol("tonneau", -5, -4)
    # galeries du niveau haut
    for (x, z) in ((11, 0), (-18, 0)):
        a.pose("wagonnet", x, A + 1, z, "east", force=True)
    a.pose("wagonnet", 22, A + 1, -9, "south", force=True)
    for (x, z) in ((7, 1), (-27, -1), (23, 10), (-21, 17), (1, 15)):
        a.pose("pioches", x, A + 1, z)
    for (x, z) in ((-21, -14), (15, -1), (-1, -19)):
        a.pose("caisses_pile", x, A + 1, z)
    a.pose("tonneau", 31, A + 1, 1)
    a.pose("ossements", -31, A + 1, -1)
    a.pose("ossements", 21, A + 1, -18)
    a.pose("stalagmites", 23, A + 1, 21)
    a.pose("stalagmites", -23, A + 1, 9)
    # chambre forte
    for (x, z) in ((0, 30), (-3, 29), (3, 25), (-2, 25), (3, 30)):
        a.pose("tas_or", x, B + 1, z)
    a.pose("armure", -2, B + 1, 23, "south")
    a.pose("armure", 2, B + 1, 23, "south")
    a.pose("wagonnet", 0, B + 1, 12, "south", force=True)
    a.pose("pioches", 1, B + 1, 7)
    return a


def cimetiere(e):
    a = Amenagement(e, "cimetiere", "Cimetiere et chapelle")
    # chapelle : bancs tournes vers l'autel
    for (x, z) in ((11, -11), (13, -11), (11, -7), (13, -7)):
        a.retire(x, 1, z, attendu="stairs")
    for (x, z) in ((11, -11), (13, -11), (11, -8), (13, -8)):
        a.pose("banc", x, 1, z, "east")
    a.pose("chandelier", 14, 1, -11)
    a.pose("chandelier", 14, 1, -7)
    a.pose("lutrin", 14, 1, -9, "west")
    a.pose("candelabre_mural", 12, 3, -12, "south")
    a.pose("candelabre_mural", 12, 3, -6, "north")
    # crypte
    a.pose("cercueil", 15, -7, -8, "west")
    a.pose("ossements", 14, -7, -6)
    a.pose("ossements", 8, -7, -13)
    a.pose("squelette_enchaine", 16, -6, -10, "west")
    a.pose("chaines", 10, -3, -9)
    a.pose("cage_fer", 16, -7, -13)
    a.pose("toiles", 8, -7, -5, "north")
    # allees du cimetiere
    a.au_sol("banc_pierre", -4, 13, "north")
    a.au_sol("croix_tombe", -10, 0, "south")
    a.au_sol("croix_tombe", 6, 7, "south")
    a.au_sol("pierre_tombale", -16, 7, "south")
    a.au_sol("pierre_tombale", 16, 13, "south")
    a.au_sol("cercueil", 14, 2, "south")
    a.au_sol("pioches", 15, 4)
    a.au_sol("brouette", 16, 1, "west")
    return a


def petits_sites(e):
    out = []
    a = Amenagement(e, "voiture_des_weasley", "Voiture des Weasley")
    a.au_sol("valises", -6, -1)
    a.au_sol("cage_hibou", -5, -3)
    a.au_sol("malle", -7, 0, "west")
    out.append(a)
    a = Amenagement(e, "clairiere_des_centaures", "Clairiere des centaures")
    a.au_sol("ratelier_armes", 6, 0, "east")
    a.au_sol("tas_buches", 4, -4, "south")
    a.au_sol("amphore", -9, -7)
    a.au_sol("amphore", 11, 12)
    a.au_sol("tonneau", -4, 11)
    for (x, z, f) in ((0, 6, "north"), (-6, 1, "east"), (5, 4, 135)):
        a.au_sol("banc", x, z, f)
    out.append(a)
    a = Amenagement(e, "saule_cogneur", "Passage du Saule Cogneur")
    a.pose("caisses_pile", 3, -8, -20)
    a.pose("tonneau", 3, -8, -15)
    a.pose("sac_couchage", -2, -8, -15, "north")
    a.pose("ossements", 2, -8, -18)
    out.append(a)
    a = Amenagement(e, "tombeau_blanc", "Tombeau blanc")
    a.pose("vase", -4, 2, 0)
    a.pose("vase", 4, 2, 0)
    out.append(a)
    return out


# ====================================================================== donjons
def chambre_des_secrets(e):
    a = Amenagement(e, "chambre_des_secrets", "Chambre des Secrets")
    F = 30 - a.oy
    # antichambre et couloir
    a.pose("ossements", -2, F + 1, 4)
    a.pose("squelette_enchaine", -3, F + 2, 6, "east")
    a.pose("toiles", 3, F + 1, 3, "south")
    a.pose("ossements", 1, F + 1, 17)
    a.pose("ossements", -1, F + 1, 27)
    a.pose("crane", -1, F + 1, 22)
    # grande salle : serpents de pierre le long de l'allee, ossements, autel devant le visage
    for z in range(43, 74, 6):
        a.pose("statue_serpent", 3, F + 1, z, "west")
        a.pose("statue_serpent", -3, F + 1, z, "east")
    for (x, z) in ((-8, 45), (8, 52), (0, 70), (-5, 66), (5, 41), (8, 72)):
        a.pose("ossements", x, F + 1, z)
    a.pose("autel", 0, F + 1, 74, "north", dx=-0.5)
    a.pose("torchere", 5, F + 1, 75)
    a.pose("torchere", -5, F + 1, 75)
    a.pose("cage_fer", -8, F + 1, 60)
    a.pose("squelette_enchaine", 8, F + 2, 48, "west", force=True)
    # salle du tresor
    for (x, z) in ((-4, 89), (4, 89), (4, 86), (-3, 86)):
        a.pose("tas_or", x, F + 1, z)
    a.pose("statue_serpent", -4, F + 1, 91, "north")
    a.pose("statue_serpent", 4, F + 1, 91, "north")
    return a


def repaire_d_aragog(e):
    a = Amenagement(e, "repaire_d_aragog", "Repaire d'Aragog")
    y = -35                                                      # premiere case au-dessus du sol de la caverne
    for (x, z) in ((-12, -50), (12, -52), (-7, -42), (7, -40), (-13, -56), (13, -58), (4, -45), (-4, -47)):
        a.pose("cocon", x, y, z, (x * 37 + z * 11) % 360)
    for (x, z) in ((-10, -44), (10, -48), (8, -63), (-9, -63), (2, -43), (-14, -52)):
        a.pose("oeufs_araignee", x, y, z)
    for (x, z) in ((-5, -50), (6, -53), (0, -46), (-11, -53), (11, -45), (3, -49)):
        a.pose("ossements", x, y, z, (x * 53 + z * 7) % 360)
    a.au_sol("ossements", -3, 2, haut=4)
    a.au_sol("cocon", 4, -4, haut=4)
    return a


def lac(e):
    out = []
    a = Amenagement(e, "grotte_inondee", "Grotte inondee")
    a.pose("amphore", -1, -18, -2)
    a.pose("crane", 1, -18, -1)
    a.pose("barque", -6, -19, 2, "east", dy=-0.35, force=True)
    out.append(a)
    a = Amenagement(e, "epave_de_durmstrang", "Epave de Durmstrang")
    a.au_sol("ancre", 22, 4, 30, haut=6)
    a.pose("amphore", -8, 3, 1)
    a.pose("amphore", -5, 3, -1)
    a.pose("tonneau_couche", 3, 2, 0, "east")
    a.pose("ossements", 9, 1, 1)
    a.pose("hamac", -2, 2, -1, "east")
    a.pose("barre_navire", -14, 12, 0, "east")
    out.append(a)
    a = Amenagement(e, "village_des_etres_de_l_eau", "Village des etres de l'eau")
    for (x, z) in ((2, 6), (-6, -2), (9, -6), (-9, 10)):
        a.au_sol("amphore", x, z, haut=20)
    a.au_sol("ossements", 6, 9, haut=20)
    a.au_sol("ancre", -11, -9, 60, haut=20)
    out.append(a)
    return out


# ====================================================================== coins de nature
def _camp(a):
    a.au_sol("feu_camp", 0, 0)
    a.au_sol("tente", 1, -3, "south")
    a.au_sol("sac_couchage", -3, -1, "east")
    a.au_sol("tabouret", 2, 1, 240)
    a.au_sol("tas_buches", 3, 3, "north")


def _charrette(a):
    a.au_sol("charrette", 0, 0, "east")
    a.au_sol("caisses_pile", -2, 1)
    a.au_sol("tonneau", -2, -1)
    a.au_sol("sacs", 2, 2)


def _halte(a):
    a.au_sol("panneau", 0, 0, 30)
    a.au_sol("banc_dossier", -2, 2, "north")
    a.au_sol("lanterne", 2, 2)


def _puits(a):
    a.au_sol("puits", 0, 0)
    a.au_sol("seau", 1, 1)
    a.au_sol("abreuvoir", -2, 2, "north")


def _champ(a):
    a.au_sol("epouvantail", 0, 0, 200)
    a.au_sol("botte_foin", 2, 1)
    a.au_sol("botte_foin", 3, 2)
    a.au_sol("brouette", -2, 2, 70)
    a.au_sol("citrouille_geante", -2, -2)


def _bucheron(a):
    a.au_sol("tas_buches", 0, 0, "south")
    a.au_sol("tas_buches", 2, -2, "east")
    a.au_sol("brouette", -2, 1, 300)
    a.au_sol("tabouret", 2, 2)


def _tombes(a):
    a.au_sol("croix_tombe", 0, -1, "south")
    a.au_sol("pierre_tombale", -2, -1, "south")
    a.au_sol("pierre_tombale", 2, -1, 15)
    a.au_sol("ossements", 1, 2)


def _ruines(a):
    a.au_sol("colonne", -2, -2)
    a.au_sol("colonne", 2, -2)
    a.au_sol("statue", 0, -2, "south")
    a.au_sol("gargouille", 2, 1, 250)
    a.au_sol("amphore", -2, 1)


def _pecheur(a):
    a.au_sol("barque", 0, 0, 20)
    a.au_sol("filet_peche", 2, -3, "south")
    a.au_sol("casier_peche", -2, 1)
    a.au_sol("tonneau", 3, 1)


def _mineur(a):
    a.au_sol("wagonnet", 0, 0, 80)
    a.au_sol("pioches", 2, 1)
    a.au_sol("caisses_pile", -2, -1)
    a.au_sol("stalagmites", 1, -3)


def coins_de_nature(e):
    """Petites scenes posees sur les replats degages de la carte : leur theme suit le quadrant."""
    themes = {"NO": [_camp, _halte, _bucheron, _mineur, _charrette, _ruines],          # montagnes enneigees
              "NE": [_bucheron, _camp, _ruines, _tombes, _halte, _charrette],          # Foret Interdite
              "SE": [_pecheur, _camp, _charrette, _puits, _pecheur, _halte],           # lac et marais
              "SO": [_champ, _tombes, _puits, _charrette, _halte, _camp]}              # lande
    import json
    memo = os.path.join(HERE, "cache", "meubles_scenes.json")       # scene retenue pour chaque coin (carte des scripts)
    retenues = json.load(open(memo, encoding="utf-8")) if e.serveur and os.path.isfile(memo) else {}
    out, compte = [], {}
    for nom in sorted(k for k in e.sites if k.startswith("ext_")):
        x, _, z = e.sites[nom][1][:3]
        q = ("N" if z < 0 else "S") + ("O" if x < 0 else "E")
        scene = themes[q][compte.get(q, 0) % len(themes[q])]
        compte[q] = compte.get(q, 0) + 1
        if e.serveur:       # carte en ligne : la meme scene que sur la carte des scripts, ou rien si le lieu a change
            scene = next((f for f in themes[q] if f.__name__ == retenues.get(nom)), None)
            a = Amenagement(e, nom, f"Coin de nature {nom[4:]} ({q}, {retenues.get(nom, '_')[1:]}, x {x}, z {z})")
            if scene:
                scene(a)
            if scene and not a.erreurs:
                out.append(a)
            else:
                print(f"  coin de nature {nom[4:]} (x {x}, z {z}) : le lieu a change sur le serveur, scene retiree")
            continue
        for essai in range(len(themes[q])):                      # terrain en pente : une autre scene y tient peut-etre
            scene = themes[q][(compte[q] - 1 + essai) % len(themes[q])]
            a = Amenagement(e, nom, f"Coin de nature {nom[4:]} ({q}, {scene.__name__[1:]}, x {x}, z {z})")
            scene(a)
            if not a.erreurs:
                out.append(a)
                retenues[nom] = scene.__name__
                break
    if not e.serveur:
        json.dump(retenues, open(memo, "w", encoding="utf-8"), indent=1)
    return out


# ====================================================================== greniers
BAZAR = ["caisse", "caisse", "caisses_pile", "malle", "malle_ouverte", "tonneau", "tonneau_couche", "sacs", "sacs", "valises",
         "pile_livres", "panier", "amphore", "chaise", "tabouret", "seau", "baquet", "lanterne_eteint", "chandelier_eteint",
         "vase", "cage_hibou", "miroir", "sablier", "botte_foin", "cadeaux", "commode_ouverte", "paravent", "globe"]
HAUTS = ("caisses_pile", "miroir", "paravent", "toiles", "armure", "etagere_farces", "presentoir_bonbons", "ratelier_armes",
         "croix_tombe", "porte_manteau", "epouvantail", "horloge", "bibliotheque_basse")


def grenier(a, X0, Z0, X1, Z1, y, propres=(), part=0.14):
    """
    Grenier en desordre : toiles d'araignee dans les angles, puis du bazar pose de travers (un meuble tourne hors
    de la grille n'a pas de case solide : on circule toujours). `propres` : objets propres au batiment, poses d'abord.
    Le trou de l'echelle (X0, Z0) et ses abords restent libres.
    """
    import random
    import zlib
    rng = random.Random(zlib.crc32(f"{a.site}/{X0}/{Z0}/{y}".encode()))

    def ok(x, z, haut):
        if abs(x - X0) <= 1 and abs(z - Z0) <= 1:
            return False
        if a.monde(x, y, z) in a.pris or not a.libre(x, y, z) or not a.solide(x, y - 1, z):
            return False
        return a.libre(x, y + 1, z) or not haut

    for (x, z, f) in ((X1, Z0, "south"), (X1, Z1, "west"), (X0, Z1, "north")):
        if ok(x, z, True):
            a.pose("toiles", x, y, z, f)
    cases = [(x, z) for x in range(X0, X1 + 1) for z in range(Z0, Z1 + 1)]
    rng.shuffle(cases)
    voulu = max(4, int(len(cases) * part))
    file = list(propres) + [rng.choice(BAZAR) for _ in range(voulu)]
    for (x, z) in cases:
        if not file:
            break
        t = file[0]
        if not ok(x, z, t in HAUTS):
            continue
        file.pop(0)
        a.pose(t, x, y, z, rng.choice((8, 17, 33, 52, 71, 104, 128, 149, 163, 197, 215, 238, 256, 281, 307, 341)))
        if t in ("caisse", "tonneau", "malle") and rng.random() < 0.35:          # un objet oublie dessus
            a.pose(rng.choice(("pile_livres", "lanterne_eteint", "crane_eteint", "panier", "fioles")), x, y, z, rng.randrange(360), sur=t)


def greniers(e):
    out = []
    a = Amenagement(e, "pre_au_lard", "Greniers de Pre-au-Lard")
    grenier(a, -32, -28, -26, -21, 6, ("epouvantail", "cadeaux"))
    grenier(a, 26, -28, 32, -21, 6, ("horloge", "valises"))
    grenier(a, -37, -4, -32, 3, 6, ("porte_manteau", "botte_foin"))
    grenier(a, 31, -4, 36, 3, 6, ("armure", "pile_livres"))
    grenier(a, -9, -31, 9, -20, 11, ("fut_biere", "fut_biere", "tonneau", "tonneau_couche", "chopes", "lit", "table", "chaise", "banc"), part=0.09)
    grenier(a, 15, -6, 23, 4, 11, ("presentoir_bonbons", "bocaux_bonbons", "bocaux_bonbons", "sacs", "caisses_pile"))
    grenier(a, -23, -6, -15, 4, 11, ("etagere_farces", "cadeaux", "cadeaux", "citrouille_eteint", "choixpeau"))
    grenier(a, 14, 14, 22, 23, 11, ("bibliotheque_basse", "pile_livres", "pile_livres", "pile_livres", "lutrin", "telescope"))
    grenier(a, -22, 14, -14, 21, 7, ("ratelier_armes", "armure", "caisses_pile", "sacs", "brasero_eteint"))
    out.append(a)
    a = Amenagement(e, "maison_des_gaunt", "Grenier des Gaunt")
    grenier(a, -4, -3, 4, 2, 6, ("ossements", "crane_eteint", "ossements", "cage_fer"))
    out.append(a)
    a = Amenagement(e, "gare", "Grenier de la gare")
    grenier(a, -7, -9, 7, -3, 6, ("valises", "valises", "chariot_bagages", "sac_postal", "sac_postal", "banquette_train"))
    out.append(a)
    a = Amenagement(e, "mine_des_gobelins", "Grenier du bureau de la mine")
    grenier(a, 7, -8, 11, -4, 6, ("pioches", "wagonnet", "caisses_pile"), part=0.3)
    out.append(a)
    a = Amenagement(e, "cimetiere", "Comble de la chapelle")
    grenier(a, 9, -12, 15, -6, 7, ("cercueil", "croix_tombe", "chandelier_eteint", "banc"))
    out.append(a)
    return out


def cheminettes(e):
    """
    Cheminees 3D du reseau de poudre de Cheminette (plugin : FlooNetwork) dans des structures qui n'en avaient pas.
    Chaque structure est d'abord meublee comme d'habitude (pour ne rien poser sur un meuble existant), puis seule la
    cheminee est gardee dans le lot. Il faut un sol libre devant l'atre : on y arrive.
    """
    places = [(cabane_de_hagrid, "Cheminette : cabane de Hagrid", (1, 1, -4, "south")),          # niche du mur nord
              (cabane_hurlante, "Cheminette : Cabane hurlante", (1, 1, -3, "south")),            # salon, mur nord
              (gare, "Cheminette : gare", (7, 1, -4, "west")),                                    # hall, mur est
              (cimetiere, "Cheminette : chapelle", (9, 1, -6, "north")),                          # chapelle, mur sud
              (chambre_des_secrets, "Cheminette : pavillon de la Chambre", (7, 1, 0, "west"))]   # cote est, face a l'escalier (le chemin arrive au nord)
    out = []
    for fn, titre, (x, y, z, face) in places:
        base = fn(e)
        a = Amenagement(e, base.site, titre)
        a.plein, a.pris, a.modif = dict(base.plein), dict(base.pris), dict(base.modif)
        a.pose("cheminee", x, y, z, face)
        out.append(a)
    return out


LOTS = {"greniers": greniers, "cheminettes": cheminettes}


def tout(e):
    faits = [pre_au_lard(e), cabane_de_hagrid(e), cabane_hurlante(e), maison_des_gaunt(e), gare(e),
             cabanes_sur_pilotis(e), mine_des_gobelins(e), cimetiere(e), chambre_des_secrets(e), repaire_d_aragog(e)]
    return faits + petits_sites(e) + lac(e) + coins_de_nature(e) + greniers(e)



def correctif(faits, registre, sortie):
    """
    Import qui amene une carte deja amenagee (son furniture_placed.yml) a l'amenagement courant : les meubles qui
    ne sont plus a leur place sont retires (zone `clear` d'une case), les manquants poses, les autres laisses.
    """
    import math
    import re
    deja = {}
    for ligne in open(registre, encoding="utf-8"):
        m = re.match(r"\s*-\s*'?\"?([0-9a-f-]{36});([a-z_0-9]+);([-0-9.]+);([-0-9.]+);([-0-9.]+);([-0-9.]+)", ligne)
        if m:
            t, x, y, z, yaw = m.group(2), *map(float, m.groups()[2:])
            deja[(t, round(x, 3), round(y, 3), round(z, 3), round((yaw + 180) % 360 - 180, 1) % 360)] = (x, y, z)
    voulus = {}
    for a in faits:
        for p in a.poses:
            voulus[(p["type"], round(p["x"], 3), round(p["y"], 3), round(p["z"], 3), round((p["yaw"] + 180) % 360 - 180, 1) % 360)] = (a, p)
    retirer = [k for k in deja if k not in voulus]
    garder = set(k for k in deja if k in voulus)
    for a in faits:
        a.poses = [p for p in a.poses if (p["type"], round(p["x"], 3), round(p["y"], 3), round(p["z"], 3),
                                          round((p["yaw"] + 180) % 360 - 180, 1) % 360) not in garder]
    nb, np_ = ecrire(faits, sortie)
    if retirer:
        txt = open(sortie, encoding="utf-8").read()
        nl = chr(10)
        zones = "clear:" + nl + nl.join(
            f"  - {{from: [{math.floor(x)}, {math.floor(y)}, {math.floor(z)}], to: [{math.floor(x)}, {math.floor(y)}, {math.floor(z)}]}}   # {k[0]}"
            for k in retirer for (x, y, z) in [deja[k]]) + nl
        txt = txt.replace("place:" + nl, zones + "place:" + nl, 1)
        open(sortie, "w", encoding="utf-8", newline=nl).write(txt)
    print(f"correctif : {len(retirer)} meubles retires, {np_} poses, {nb} blocs retouches, {len(garder)} laisses en place -> {sortie}")
    for k in retirer:
        print("  retire :", k[0], deja[k])


def main():
    e = Etat(refaire="--releve" in sys.argv, serveur="--serveur" in sys.argv)      # --serveur : carte reellement en ligne
    if len(sys.argv) > 1 and sys.argv[1] == "plan":
        nom, (y, x0, z0, x1, z1) = sys.argv[2], map(int, sys.argv[3:8])
        a = next((f for f in tout(e) if f.site == nom), None) if "--nu" not in sys.argv else None
        print((a or Amenagement(e, nom)).plan(y, x0, z0, x1, z1))
        return
    lot = sys.argv[sys.argv.index("--lot") + 1] if "--lot" in sys.argv else None      # un seul lot : import a part
    faits = LOTS[lot](e) if lot else tout(e)
    sortie = SORTIE.replace(".yml", f"_{lot}.yml") if lot else SORTIE
    erreurs = [m for a in faits for m in a.erreurs]
    for a in faits:
        if not a.site.startswith("ext_"):
            print(f"{a.titre} : {len(a.poses)} objets, {len(a.blocs)} blocs retouches")
    nature = [a for a in faits if a.site.startswith("ext_")]
    print(f"Coins de nature : {len(nature)} scenes, {sum(len(a.poses) for a in nature)} objets")
    if "--correctif" in sys.argv:                               # --correctif <furniture_placed.yml du serveur>
        if erreurs:
            print(*erreurs, sep=chr(10))
            sys.exit(1)
        correctif(faits, sys.argv[sys.argv.index("--correctif") + 1], SORTIE.replace(".yml", "_correctif.yml"))
        return
    nb, np_ = ecrire(faits, sortie)
    print(f"total : {np_} objets, {nb} blocs -> {sortie}")
    if erreurs:
        print(f"\n{len(erreurs)} probleme(s) :")
        for m in erreurs:
            print("  -", m)
        sys.exit(1)


if __name__ == "__main__":
    main()
