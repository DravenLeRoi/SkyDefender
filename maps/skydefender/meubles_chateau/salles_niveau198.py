"""Niveau y 198 du chateau (sol 197 ; salle de duel un cran plus bas, sol 196).
Pieces : salle de la tour nord-est, galerie de la Grande Salle (nord, ouest, sud), salle de duel,
salle commune / salon / dortoir Serpentard. Le Stockage (x 13..22, z 20..38) reste en blocs."""
from lib import Room, S, W, N, E

# -- Salle de la tour nord-est : grande table en L (6 sieges), bureau en L au sud-est --
# sonde a y 199 : la bibliotheque de l'embrasure sud (z -16) et la niche ouest (x 5) font partie de la piece
tour = Room("Salle de la tour nord-est (y 198)", seed=(12, -23), y=198, box=(5, 19, -30, -16), h=6, probe=1)
# sieges = pied de lit + trappe en dossier ; tables = dalles hautes et escaliers retournes
tour.rm("brown_bed", "spruce_stairs", "decorated_pot", "dark_oak_fence", "birch_leaves")
tour.rm("spruce_slab", ys=[198])
tour.rm_at((10, 198, -28), (12, 198, -28), (14, 198, -28), (7, 198, -25), (7, 198, -23), (7, 198, -21),
           (14, 198, -17), (14, 199, -17), expect="trapdoor")
tour.rm_at((13, 199, -26), (9, 199, -21), (15, 199, -20), (12, 201, -23), expect="lantern")
for (lx, lz) in ((10, -30), (14, -30), (19, -25), (19, -21)):       # lanternes pendues du pourtour et leurs potences
    tour.rm_at((lx, 201, lz), expect="lantern"); tour.rm_at((lx, 202, lz), expect="chain"); tour.rm_at((lx, 203, lz), expect="fence")
# bras nord de la table (z -26, x 9..15), on s'assoit au nord
for tx in (9, 11, 13):
    tour.cell("table_longue", tx, -26, N)
tour.cell("table", 15, -26, N)
for cx in (10, 12, 14):
    tour.cell("chaise", cx, -27, S)
# bras ouest (x 9, z -25..-20), on s'assoit a l'ouest
for tz in (-20, -22, -24):
    tour.cell("table_longue", 9, tz, W)
for cz in (-25, -23, -21):
    tour.cell("chaise", 8, cz, E)
tour.on("bougeoir", 13, -26); tour.on("bougeoir", 9, -21)
# bureau en L du sud-est : plateau z -20 (x 12..15), retour x 12 (z -19..-18), siege a haut dossier face au nord
tour.cell("bureau", 15, -20, S); tour.cell("table_longue", 13, -20, S); tour.cell("table_longue", 12, -19, E)
tour.cell("chaise_haute_vert", 14, -19, N)                          # siege d'origine en (14, -18), rapproche d'une case
# bibliotheque de l'embrasure sud, adossee au mur z -15 (trappes du cadre gardees)
tour.rm_at((13, 198, -16), (14, 198, -16), (13, 199, -16), (14, 199, -16), expect="bookshelf")
tour.cell("bibliotheque", 13, -16, N); tour.cell("bibliotheque", 14, -16, N)
for (px, pz) in ((7, -28), (17, -28), (7, -18), (17, -18)):         # arbres en pot des quatre coins
    tour.cell("plante", px, pz)
# lumieres : lustre a la place de la lanterne centrale (chaine et poteau gardes), candelabres au nord et a l'est
tour.cell("lustre", 12, -23, y=201)
for (cx, cz, yaw) in ((10, -30, S), (14, -30, S), (19, -25, W), (19, -21, W)):
    tour.cell("candelabre_mural", cx, cz, yaw, y=200)

# -- Galerie autour du vide de la Grande Salle : seuls les bancs (dalle + trappe en dossier) sont remplaces --
gal_n = Room("Galerie nord et alcove (y 198)", seed=(0, -15), y=198, box=(-15, 11, -24, -12), h=6)
gal_n.rm("oak_slab=", "oak_trapdoor=", ys=[198])
gal_n.at("banc_dossier", -2.0, 198, -11.5, S)                       # cases x -4..-2, centre
gal_n.at("banc_dossier", 4.0, 198, -11.5, S)                        # cases x 2..4

gal_o = Room("Galerie ouest (y 198)", seed=(-10, -3), y=198, box=(-15, -9, -11, 19), h=6)
gal_o.rm("oak_slab=", "oak_trapdoor=", ys=[198])
for bz in (-6.0, 1.0, 15.0):                                        # cases z -7..-5, 0..2, 14..16
    gal_o.at("banc_dossier", -8.5, 198, bz, E)

gal_s = Room("Galerie sud (y 198)", seed=(0, 22), y=198, box=(-11, 11, 20, 23), h=6)
gal_s.rm("oak_slab=", "oak_trapdoor=", ys=[198])
gal_s.at("banc_dossier", 0.0, 198, 21.5, N)                         # cases x -1..1

# -- Salle de duel (panneau "Salle de Duel") : sol 196, estrade bleue et or gardee en blocs --
duel = Room("Salle de duel (y 197)", seed=(40, -21), y=197, box=(33, 47, -24, 10), h=7)
# bancs des spectateurs : 3 escaliers + portillon + 3 escaliers, trappes en accoudoirs
duel.rm("oak_stairs=", "oak_trapdoor=", "oak_fence_gate=", ys=[197])
for z0 in (-16, -7):                                                # 7 cases par groupe : 3 bancs de 2 cases, 1/2 case entre eux
    for k in range(3):
        duel.at("banc_dossier", 34.5, 197, z0 + 0.5 + 2.5 * k, E)   # cote ouest, regarde l'estrade
        duel.at("banc_dossier", 46.5, 197, z0 + 1.5 + 2.5 * k, W)   # cote est
# lanternes de l'axe -> lustres (poteau du plafond garde, chaine a la place de la lanterne)
for lz in (-23, -17, -11, -5, 1, 7):
    duel.rm_at((40, 202, lz), expect="lantern")
    duel.chain(40, lz, 202, 202); duel.cell("lustre", 40, lz, y=201)

# -- Serpentard (panneau "Dortoir Serpentard") --
commune = Room("Salle commune Serpentard (y 198)", seed=(25, 22), y=198, box=(21, 29, 20, 28), h=6)
commune.rm("green_bed", "dark_oak_shelf")                            # canape = 3 pieds de lit, etageres en dossier et accoudoirs
commune.at("canape_vert", 26.0, 198, 25.5, S)                       # cases x 24..26, face a la composition du mur sud

salon = Room("Salon Serpentard (y 198)", seed=(34, 24), y=198, box=(31, 37, 20, 28), h=6, probe=1)
salon.rm("green_bed", "dark_oak_shelf", "decorated_pot", "dark_oak_fence", "birch_leaves")
salon.at("canape_vert", 37.5, 198, 25.0, W)                         # cases z 23..25, dos aux fenetres
salon.cell("plante", 37, 21); salon.cell("plante", 37, 27)
# meuble a etageres vide du mur nord (trappes) -> deux bibliotheques sur 4 de haut
salon.rm_at(*[(x, y, 20) for x in (31, 34) for y in (198, 199, 200, 201)], expect="spruce_trapdoor")
salon.rm_at(*[(x, y, 20) for x in (32, 33) for y in (198, 200, 202)], expect="spruce_trapdoor")
salon.stack("bibliotheque", 32, 20, S); salon.stack("bibliotheque", 33, 20, S)

dortoir = Room("Dortoir Serpentard (y 198)", seed=(28, 33), y=198, box=(24, 33, 29, 35), h=6)
# lits superposes sur 3 niveaux : cadre garde (trappes, echelles, colonnes d'etageres), lits et panneaux de cote retires
dortoir.rm("green_bed", "dark_oak_wall_sign", "decorated_pot", "dark_oak_fence", "birch_leaves")
for bx in (24, 26, 28, 30):
    for by in (198, 200, 202):
        dortoir.cell("lit_vert", bx, 30, S, y=by)                   # tete au mur nord
dortoir.cell("plante", 24, 35); dortoir.cell("plante", 33, 35)

if __name__ == "__main__":
    tour.report(ys=(198, 199, 200, 201))
    gal_n.report(ys=(198,))
    gal_o.report(ys=(198,))
    gal_s.report(ys=(198,))
    duel.report(ys=(197, 201))
    commune.report(ys=(198,))
    salon.report(ys=(198, 199))
    dortoir.report(ys=(198, 200, 202))
