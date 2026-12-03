"""Niveau y 192 du chateau (sol 191), hors Grande Salle (boite x -12..12, z -12..11) et hors exterieur.
Pieces traitees : salon de la tour nord-est, mur de livres de la travee nord-ouest, classe de botanique au sud de la
serre, deux salles d'etude au sud-est, table des professeurs sur l'estrade (y 193).
Laisses en blocs : serre (bacs), sanitaires, galerie nord, couloirs, escaliers (voir le compte rendu)."""
from lib import Room, S, W, N, E

# ── Salon de la tour nord-est : banquette en U (pieds de lits + etageres en dossier), table basse, cheminee ──
salon = Room("Salon de la tour nord-est (y 192)", seed=(12, -23), y=192, box=(5, 19, -30, -17), h=5, probe=3)
salon.rm("black_bed", "dark_oak_shelf", "lantern", "decorated_pot", "spruce_fence", "flowering_azalea_leaves",
         "spruce_trapdoor", "potted")
salon.rm("spruce_slab", ys=[192])                                    # table basse 3 x 2
salon.rm_at(*[(5, y, z) for z in (-25, -21) for y in (192, 193, 194, 195)], expect="trapdoor")   # joues de l'etagere ouest
# banquette en U face a la cheminee (sud) : fond, bras ouest, bras est
salon.at("canape", 13.0, 192, -27.5, S)
salon.at("canape", 10.5, 192, -27.3, E)
salon.at("canape", 14.5, 192, -26.3, W)
salon.at("table_basse", 12.0, 192, -24.5); salon.at("table_basse", 13.0, 192, -24.5)
# etagere en trappes du mur ouest (3 de large, 5 de haut) : bibliotheques sur 4 de haut
for z in (-24, -23, -22):
    salon.stack("bibliotheque", 5, z, E)
# tablettes en trappes du pan coupe sud-est et de la niche est (a 2 de haut dans l'original)
salon.cell("etagere_murale", 18, -19, W, y=193); salon.cell("etagere_murale", 17, -18, W, y=193)
salon.at("etagere_murale", 19.5, 194, -21.0, W)
# arbres en pot (pot + barriere + feuilles)
salon.cell("plante", 7, -28); salon.cell("plante", 18, -24)
# lumieres : 6 lanternes de plafond + 2 posees sur les etageres -> 4 lustres sous le plafond, 2 candelabres autour de la cheminee
for (cx, cz) in ((10, -28), (14, -28), (10, -20), (14, -20)):
    salon.cell("lustre", cx, cz, y=196)
salon.cell("candelabre_mural", 9, -17, N, y=194); salon.cell("candelabre_mural", 15, -17, N, y=194)

# ── Travee nord-ouest de la Grande Salle : mur de bibliotheques en L au pied de la tour (hors boite de la Grande Salle) ──
livres = Room("Mur de livres, travee nord-ouest (y 192)", seed=(-9, -15), y=192, box=(-15, -5, -18, -14), h=5)
livres.rm("bookshelf", "oak_shelf", "oak_trapdoor", "lantern")
livres.stack("bibliotheque", -6, -18, S); livres.stack("bibliotheque", -5, -18, S)
livres.stack("bibliotheque", -5, -17, W); livres.stack("bibliotheque", -5, -16, W)
livres.cell("bibliotheque", -5, -15, W); livres.cell("bibliotheque", -5, -14, W)
livres.cell("candelabre_mural", -5, -15, W, y=194)                  # remplace la lanterne posee sur le meuble

# ── Classe de botanique, bout sud de la serre : 4 tables de 3 et leurs bancs (eleves face au sud), bureau du professeur ──
bota = Room("Classe de botanique, sud de la serre (y 192)", seed=(43, 5), y=192, box=(39, 47, 0, 11), h=4)
bota.rm("spruce_stairs", "spruce_slab", "spruce_trapdoor", "potted_mangrove", "lantern")
for tz in (2, 6):
    for tx in (40, 46):
        bota.cell("table_banquet_vert", tx, tz, N)
        bota.cell("banc_long", tx, tz - 1, S)                         # banc rapproche d'une case (il etait a 2 de la table)
    bota.on("mandragore", 39, tz); bota.on("mandragore", 47, tz)      # a la place des pousses en pot
bota.cell("bureau", 45, 9, S); bota.at("chaise_haute", 44.75, 192, 10.1, N)
bota.cell("table_longue", 47, 9, S); bota.on("mandragore", 47, 9); bota.on("lanterne", 46, 9)

# ── Salle d'etude nord : 4 pupitres (eleves face a l'ouest), bureau du professeur a l'ouest, alcove a livres a l'est ──
etude_n = Room("Salle d'etude nord (y 192)", seed=(25, 24), y=192, box=(21, 37, 20, 28), h=5, probe=4)
etude_n.rm("spruce_stairs", "spruce_slab", "spruce_trapdoor", "lantern", "spruce_fence", "bookshelf")
for dx in (26, 30):
    for dz in (21, 26):
        etude_n.cell("bureau", dx, dz, E); etude_n.at("chaise", dx + 1.125, 192, dz + 1.25, W)
etude_n.cell("bureau", 23, 23, W); etude_n.at("chaise_haute", 22.95, 192, 22.75, E)
for cx in (35, 36):
    etude_n.stack("bibliotheque", cx, 21, S); etude_n.stack("bibliotheque", cx, 27, N)
for cx in (21, 27, 33):
    etude_n.cell("lustre", cx, 24, y=196)

# ── Salle d'etude sud : 4 pupitres, bureau en L du professeur, rayonnages ouest et sud-est ──
etude_s = Room("Salle d'etude sud (y 192)", seed=(25, 32), y=192, box=(16, 33, 30, 38), h=5, probe=3)
etude_s.rm("spruce_stairs", "spruce_slab", "spruce_trapdoor", "lantern", "spruce_fence", "bookshelf", "decorated_pot",
           "warped_button", "potted")
etude_s.rm_at(*[(x, y, z) for (x, z) in ((16, 33), (16, 38), (22, 35)) for y in (192, 193, 194, 195)], expect="trapdoor")
for dx in (26, 30):
    for dz in (30, 34):
        etude_s.cell("bureau", dx, dz, E); etude_s.at("chaise", dx + 1.125, 192, dz + 1.25, W)
etude_s.cell("bureau", 23, 32, W); etude_s.at("chaise_haute", 22.95, 192, 31.75, E)
etude_s.cell("table_longue", 21, 33, N); etude_s.on("pile_livres", 22, 33, 20)
for z in (34, 35, 36, 37):
    etude_s.cell("bibliotheque", 16, z, E)
etude_s.cell("etagere_murale", 16, 35, E, y=194); etude_s.cell("etagere_murale", 16, 36, E, y=194)
for z in (36, 37, 38):
    etude_s.stack("bibliotheque", 22, z, W)
for (cx, cz) in ((25, 32), (31, 32), (19, 34)):
    etude_s.cell("lustre", cx, cz, y=196)

# ── Table des professeurs : estrade au sud de la Grande Salle (dessus de l'estrade a y 193), hors de la boite x -12..12, z -12..11.
#    Complete salles_grande_salle.py (boite x -10..10, z -11..10) sans recouvrement ; a retirer si l'estrade est traitee la-bas. ──
profs = Room("Table des professeurs, estrade sud de la Grande Salle (y 193)", seed=(0, 19), y=193, box=(-8, 8, 16, 20), h=2)
profs.rm("spruce_trapdoor", "oak_stairs", "oak_door", "candle", "flower_pot")
profs.rm_at((9, 193, 16), (9, 193, 17), expect="trapdoor")           # joue est de la table
for tx in (-4, -1, 4, 7):                                             # 3 + 3 + 2 + 3 + 3 = les 14 cases d'origine
    profs.cell("table_dressee", tx, 17, S)
profs.cell("table_longue", 2, 17, S)
for cx in (-5, -3, -1, 4, 6, 8):
    profs.at("chaise_haute", cx + 0.5, 193, 18.3, N)
profs.at("trone", 2.0, 193, 18.4, N)
profs.on("coupe", 1, 17, dx=0.5)

ROOMS_192 = [salon, livres, bota, etude_n, etude_s, profs]

if __name__ == "__main__":
    salon.report(ys=(192, 193, 194, 196))
    livres.report(ys=(192, 194))
    bota.report(ys=(192, 193))
    etude_n.report(ys=(192, 194, 196))
    etude_s.report(ys=(192, 194, 196))
    profs.report(ys=(193, 194))
