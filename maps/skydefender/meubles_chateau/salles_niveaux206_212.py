"""Niveaux du chateau dont le sol est a y 204 (meubles a 205, 2e rang a 206) et a y 211 (meubles a 212),
hors salles de cours.

Lecture des blocs : un lit complet (tete + pied) est un lit ; un pied de lit seul est un coussin de siege, son
dossier est le bloc du cote 'facing' (etagere = dossier bas, porte = haut dossier, fenetre = banquette de fenetre).
Gardes en blocs : gradins, coffres, echelles, escaliers a vis, armoires et etageres en trappes, arbres en pot,
tapis, lanternes sur poteau, lanternes d'ame, murs de bibliotheques, bassins et douches des salles d'eau."""
import re

from lib import Room, MAP, S, W, N, E

# pas de lit blanc au catalogue : couleur des lits blancs (infirmerie, dortoir blanc) a changer ici
LIT = {"red": "lit", "blue": "lit_bleu", "white": "lit_vert"}
DIR = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
VERS_PIED = {"north": S, "south": N, "east": W, "west": E}           # yaw du modele : de la tete vers le pied


def lits(r, ys, attendu):
    """Lits complets de la piece -> modele lit, tete dans la meme case."""
    n = 0
    for (x, z) in sorted(r.inside):
        for y in ys:
            s = MAP.at(x, y, z)
            if "_bed[" not in s or "part=head" not in s:
                continue
            f = re.search(r"facing=(\w+)", s).group(1)
            dx, dz = DIR[f]
            r.rm_at((x, y, z), (x - dx, y, z - dz), expect="_bed")
            r.cell(LIT[s.split("_bed")[0]], x, z, VERS_PIED[f], y=y)
            n += 1
    if n != attendu:
        r.errs.append(f"lits : {n} trouves, {attendu} attendus")


def lustre(r, cx, cz, y, vers=None):
    """Lanterne suspendue a y (chaine a y + 1) -> lustre, sur place ou decale en 'vers' (un lustre fait 1,5 de large)."""
    r.rm_at((cx, y, cz), expect="lantern")
    if vers:
        r.rm_at((cx, y + 1, cz), expect="chain")
        cx, cz = vers
    r.chain(cx, cz, y + 1, y + 1)
    r.cell("lustre", cx, cz, y=y)


# ---------- niveau 205 (sol 204) ----------

# Amphitheatre de la tour nord-est : estrade en dalles (nord-est), gradins en escaliers de chene (sud-ouest)
amphi = Room("Amphitheatre (tour nord-est, y 205)", seed=(13, -25), y=205, box=(5, 19, -30, -16), h=6)
amphi.rm_at((14, 206, -27), (16, 206, -25), expect="lectern")
amphi.cell("lutrin", 14, -27, E, y=206)                              # l'orateur est cote table d'enchantement
amphi.cell("lutrin", 16, -25, N, y=206)
for (cx, cz, vx, vz) in ((14, -29, 14, -28), (18, -25, 17, -25)):    # lanterne, chaine, barriere -> lustre a une case du mur
    amphi.rm_at((cx, 208, cz), expect="lantern")
    amphi.rm_at((cx, 209, cz), expect="chain")
    amphi.rm_at((cx, 210, cz), expect="fence")
    amphi.chain(vx, vz, 210, 210)
    amphi.cell("lustre", vx, vz, y=209)
for (cx, cz) in ((13, -24), (8, -23), (12, -19)):                    # lanternes au plafond
    amphi.rm_at((cx, 210, cz), expect="lantern")
    amphi.chain(cx, cz, 210, 210)
    amphi.cell("lustre", cx, cz, y=209)

# Infirmerie (aile est) : lits par deux contre les murs, table de chevet au nord de chaque paire
infirmerie = Room("Infirmerie (aile est, y 205)", seed=(40, -10), y=205, box=(36, 44, -23, 9), h=8)
lits(infirmerie, [205], 30)
for z in (-23, -19, -15, -11, -7, -3, 1):
    infirmerie.rm_at((36, 205, z), expect="shelf")
    infirmerie.rm_at((37, 205, z), (36, 206, z), expect="trapdoor")
    infirmerie.cell("chevet", 36, z, E)
for z in (-23, -19, -15, -11, -7, -3, 1, 5):
    infirmerie.rm_at((44, 205, z), expect="shelf")
    infirmerie.rm_at((43, 205, z), (44, 206, z), expect="trapdoor")
    infirmerie.cell("chevet", 44, z, W)
for z in (-21, -18, -15, -12, -9, -6, -3, 0, 3, 6):                  # lanternes de la voute, chaine deja en place
    infirmerie.rm_at((40, 212, z), expect="lantern")
    infirmerie.cell("lustre", 40, z, y=212)

# Salle a manger au sud : aile ouest (table 2x2, deux bancs), centre (table ronde nappee, 4 chaises a haut dossier)
sud = Room("Salle a manger (sud, y 205)", seed=(5, 33), y=205, box=(-11, 12, 25, 35), h=6)
sud.rm_box(-10, -3, 205, 206, 25, 26, only=("birch_shelf", "white_bed", "white_carpet"))
sud.cell("banc_dossier", -9, 25, E)
sud.cell("banc_dossier", -4, 26, W)
sud.cell("table_longue", -6, 25, S)
sud.cell("table_longue", -6, 26, S)
sud.rm_box(2, 8, 205, 206, 26, 32, only=("birch_shelf", "white_bed", "white_carpet", "tripwire", "birch_door"))
sud.cell("table_ronde", 5, 29)
sud.at("chaise_haute_jaune", 5.5, 205, 27.75, S)
sud.at("chaise_haute_jaune", 5.5, 205, 31.25, N)
sud.at("chaise_haute_jaune", 3.75, 205, 29.5, E)
sud.at("chaise_haute_jaune", 7.25, 205, 29.5, W)
lustre(sud, -1, 27, 209)                                             # lanternes de (0, 29) et (-11, 27) gardees : pas la place
lustre(sud, 11, 26, 209, vers=(10, 26))                              # decales d'une case : corbeaux et corniche a cote
lustre(sud, 2, 34, 209, vers=(3, 34))

# Dortoir rouge (sud-est) et son couloir : 6 lits superposes sur 3 niveaux, tables entre deux fauteuils, canape de fenetre
rouge = Room("Dortoir rouge et couloir (sud-est, y 205)", seed=(15, 31), y=205, box=(14, 33, 20, 35), h=6, probe=4)
lits(rouge, [205, 207, 209], 18)
ONLY = ("mangrove_shelf", "red_bed", "mangrove_wall_hanging_sign", "red_carpet")
rouge.rm_box(14, 14, 205, 206, 29, 35, only=ONLY)
rouge.cell("fauteuil", 14, 30, S)
rouge.cell("table_banquet", 14, 32, E)
rouge.cell("fauteuil", 14, 34, N)
rouge.rm_box(21, 27, 205, 206, 35, 35, only=ONLY)
rouge.at("fauteuil", 22.5, 205, 35.35, E)                           # panneau de trappes contre le mur sud
rouge.cell("table_banquet", 24, 35, N)
rouge.cell("fauteuil", 26, 35, W)
rouge.rm_box(28, 32, 205, 205, 35, 35, only=ONLY)
rouge.at("canape", 30.0, 205, 35.5, N)                               # centre sur les 3 cases, dos a la fenetre
for (cx, cz) in ((16, 33), (23, 33), (28, 33), (31, 33)):
    lustre(rouge, cx, cz, 209)
lustre(rouge, 16, 29, 209, vers=(15, 29))                            # angle de mur
lustre(rouge, 20, 33, 209, vers=(21, 33))                            # escalier a vis

# Alcove derriere l'escalier a vis du dortoir rouge : mur de bibliotheques 3 x 4
alcove = Room("Alcove du dortoir rouge (y 205)", seed=(19, 37), y=205, box=(16, 22, 36, 38), h=5)
alcove.rm_box(22, 22, 205, 208, 36, 38, only=("bookshelf",))
for z in (36, 37, 38):
    alcove.stack("bibliotheque", 22, z, W)

# Salle commune bleue : deux alcoves, chacune une table 2x3 entre deux banquettes
bleue = Room("Salle commune bleue (sud-est, y 205)", seed=(21, 24), y=205, box=(18, 25, 20, 28), h=6, probe=4)
ONLY = ("pale_oak_shelf", "blue_bed", "pale_oak_trapdoor")
bleue.rm_box(18, 19, 205, 206, 21, 27, only=ONLY)
bleue.cell("canape_bleu", 19, 22, S)
bleue.cell("table_banquet_bleu", 18, 24, E)
bleue.cell("table_banquet_bleu", 19, 24, E)
bleue.cell("canape_bleu", 18, 26, N)
bleue.rm_box(24, 25, 205, 206, 20, 26, only=ONLY)
bleue.cell("canape_bleu", 25, 21, S)
bleue.cell("table_banquet_bleu", 24, 23, W)
bleue.cell("table_banquet_bleu", 25, 23, W)
bleue.cell("canape_bleu", 24, 25, N)

# Dortoir bleu : 4 lits superposes sur 3 niveaux, canape sous la fenetre est
dbleu = Room("Dortoir bleu (sud-est, y 205)", seed=(30, 24), y=205, box=(27, 37, 20, 28), h=6)
lits(dbleu, [205, 207, 209], 12)
dbleu.rm_box(37, 37, 205, 205, 22, 26, only=("pale_oak_shelf", "blue_bed"))
dbleu.at("canape_bleu", 37.5, 205, 25.0, W)

# ---------- niveau 212 (sol 211) ----------

# Reserve de la tour nord-est (coffres gardes) : petit bureau de l'intendant
reserve = Room("Reserve aux coffres (tour nord-est, y 212)", seed=(12, -23), y=212, box=(5, 19, -30, -16), h=5)
reserve.rm_at((16, 212, -26), (18, 212, -26), (17, 212, -28), expect="spruce_stairs")
reserve.rm_at((17, 212, -26), expect="spruce_slab")
reserve.rm_at((18, 213, -26), expect="potted")
reserve.cell("bureau", 16, -26, N)
reserve.at("chaise", 17.5, 212, -26.25, S)

# Salles d'eau au-dessus des salles de cours : deux bancs de vestiaire chacune (le reste est du decor en blocs)
for (nom, z, lit_) in (("Salle d'eau bleue (y 212)", -14, "blue_bed"), ("Salle d'eau rose (y 212)", 0, "pink_bed")):
    eau = Room(nom, seed=(-8, z + 1), y=212, box=(-15, -3, z - 3, z + 3), h=6)
    eau.rm_box(-11, -4, 212, 212, z, z, only=(lit_, "spruce_trapdoor"))
    eau.cell("banc", -9, z, S)
    eau.cell("banc", -5, z, S)

# Bibliotheque : bureau du bibliothecaire sur l'estrade centrale (y 213)
biblio = Room("Bibliotheque : estrade du bibliothecaire (y 213)", seed=(0, 15), y=213, box=(-3, 3, 12, 16), h=3)
biblio.rm_box(-2, 2, 213, 213, 13, 14, only=("dark_oak_shelf", "dark_oak_trapdoor"))
biblio.rm_at((-1, 214, 14), expect="lantern")
biblio.rm_at((0, 213, 15), expect="brown_bed")
biblio.rm_at((0, 213, 16), (0, 214, 16), expect="dark_oak_door")     # porte = haut dossier de la chaise
biblio.cell("bureau", 1, 14, S)
biblio.cell("table_longue", -1, 14, S)
biblio.on("bougeoir", -1, 14)
biblio.on("pile_livres", -2, 14, 20)
biblio.at("chaise_haute", 0.5, 213, 15.25, N)

# Dortoir blanc sous les toits : 7 lits entre des cloisons (gardees)
blanc = Room("Dortoir blanc (sud, y 212)", seed=(6, 30), y=212, box=(2, 10, 25, 35), h=4)
lits(blanc, [212], 7)

# Galeries sous les toits (est) : 4 lits a baldaquin faits d'un lit, deux etageres, bannieres et trappes
galeries = Room("Galeries sous les toits (est, y 212)", seed=(19, 24), y=212, box=(17, 37, 20, 36), h=3, probe=0)
ONLY = ("red_bed", "mangrove_shelf", "mangrove_trapdoor", "red_wall_banner")
galeries.rm_box(18, 20, 212, 214, 20, 21, only=ONLY)
galeries.at("lit_baldaquin", 19.5, 212, 20.6, S)                    # a 0,1 du mur : la tete de lit depasse la case
galeries.rm_box(29, 31, 212, 214, 20, 21, only=ONLY)
galeries.at("lit_baldaquin", 30.5, 212, 20.6, S)
galeries.rm_box(29, 31, 212, 214, 34, 35, only=ONLY)
galeries.at("lit_baldaquin", 30.5, 212, 35.4, N)
galeries.rm_box(36, 37, 212, 214, 23, 25, only=ONLY)
galeries.at("lit_baldaquin", 37.4, 212, 24.5, W)

if __name__ == "__main__":
    from lib import ROOMS                                            # toutes les pieces declarees ci-dessus
    ok = True
    for p in ROOMS:
        ok = p.report(ys=(p.y, p.y + 1)) and ok
    print("\nTOTAL :", sum(len(p.place) for p in ROOMS), "modeles,", sum(len(p.edits) for p in ROOMS), "blocs retouches,",
          "aucune erreur" if ok else "DES ERREURS")
