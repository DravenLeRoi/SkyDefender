"""Haut du chateau (au-dessus de y = 218), hors salle de potions : bibliotheque et vestibule (sol 218),
observatoire de la tour (sol 225). Les combles (y 226, x -4..4) et l'escalier de la tour nord-ouest restent en blocs :
voir le compte rendu."""
from lib import MAP, Room, S, W, N, E

# ───────────────────────── Bibliotheque (sol 218, x -8..8, z -18..23) ─────────────────────────
# Les trois rangees de rayonnages (x = -5, 0, 5 ; 4 de haut, deux faces, echelles) restent en blocs.
b = Room("Bibliotheque (y 219)", seed=(-2, -15), y=219, box=(-8, 8, -18, 23), h=6, probe=0)

# niches basses des murs est et ouest (2 de haut) : etagere, livres, etagere -> bibliotheques dos au mur
NICHES = ((-8, -8, -5, E), (-8, 11, 15, E), (8, -9, -4, W), (8, 2, 5, W), (8, 11, 15, W))
for (nx, z0, z1, yaw) in NICHES:
    for z in range(z0, z1 + 1):
        b.rm_at((nx, 219, z), (nx, 220, z), expect="shelf")
        b.cell("bibliotheque", nx, z, yaw)

# angles du mur sud : livres (x 6..8 et -8..-6) et colonne d'etageres (x = 5 et -5), 4 de haut sauf contre le mur lateral
for sx in (-1, 1):
    for y in (219, 220):
        b.rm_at((8 * sx, y, 23), expect="bookshelf")
    for cx in (7 * sx, 6 * sx):
        for y in (219, 220, 221, 222):
            b.rm_at((cx, y, 23), expect="bookshelf")
    for y in (219, 220, 221, 222):
        b.rm_at((5 * sx, y, 23), expect="oak_shelf")
    b.rm_at((6 * sx, 223, 23), expect="oak_trapdoor")
    b.cell("bibliotheque", 8 * sx, 23, N)
    for cx in (7 * sx, 6 * sx, 5 * sx):
        b.stack("bibliotheque", cx, 23, N)

# quatre tables de 3 x 2 (plateau en trappes sur des etageres) : de part et d'autre de l'entree nord et de la fenetre sud
for (x0, z0, z1) in ((-5, -18, -17), (3, -18, -17), (-4, 22, 23), (2, 22, 23)):
    for x in range(x0, x0 + 3):
        for z in (z0, z1):
            b.rm_at((x, 220, z), expect="dark_oak_trapdoor")
            if "shelf" in MAP.b(x, 219, z):
                b.rm_at((x, 219, z), expect="oak_shelf")
        b.cell("table_longue", x, z1, W)                      # couvre z1 et z0
b.on("pile_livres", -4, -18, 20); b.on("pile_livres", 4, -17, 200)
b.on("pile_livres", -3, 22, 160); b.on("bougeoir", 3, 23)

# arbustes en pot (pot decore, barriere, feuilles)
for (cx, cz) in ((-7, -17), (6, -16)):
    b.rm_at((cx, 219, cz), expect="decorated_pot"); b.rm_at((cx, 220, cz), expect="fence")
    b.rm_at((cx, 221, cz), (cx, 222, cz), expect="leaves")
    b.cell("plante", cx, cz)

# 64 lanternes pendues au plafond (par quatre au-dessus des deux allees) -> un lustre par groupe, sous le plafond
b.rm("lantern", ys=[224])
for lz in (-12, -7, -2, 3, 8, 13, 18):
    for lx in (-2.0, 3.0):
        b.at("lustre", lx, 224, lz)
for (lx, lz) in ((-3.0, -16.5), (4.0, -16.5), (-2.5, 22.5), (3.5, 22.5)):   # aux deux bouts : au-dessus des tables
    b.at("lustre", lx, 224, lz)                                # au nord, decale de 0.5 : corbeaux de l'arche
# allees laterales : candelabres sur les trumeaux, entre les fenetres
for lz in (-6.0, 4.0, 14.0):
    b.at("candelabre_mural", -6.5, 221, lz, E)
    b.at("candelabre_mural", 7.5, 221, lz, W)

# ───────────────────────── Vestibule de la bibliotheque (sol 218, x -3..3, z -24..-20) ─────────────────────────
v = Room("Vestibule de la bibliotheque (y 219)", seed=(0, -22), y=219, box=(-3, 3, -24, -20), h=5)
for cx in (-3, 3):
    v.rm_at((cx, 219, -20), expect="decorated_pot"); v.rm_at((cx, 220, -20), expect="fence")
    v.rm_at((cx, 221, -20), (cx, 222, -20), expect="leaves")
    v.cell("plante", cx, -20)

# ───────────────────────── Observatoire (tour, sol 225, x 5..19, z -30..-16) ─────────────────────────
# Le grand telescope (beton gris clair, verre) et l'estrade en epicea du sud-ouest restent en blocs.
o = Room("Observatoire (tour, y 226)", seed=(8, -24), y=226, box=(5, 19, -30, -16), h=5, probe=1)
# arbustes en pot
o.rm("decorated_pot", "dark_oak_fence", "dark_oak_leaves")
for (cx, cz) in ((10, -30), (6, -27), (19, -25), (14, -16)):
    o.cell("plante", cx, cz)
# quatre meubles a livres contre le mur : colonne de livres + colonne d'etageres, coiffees d'une trappe
o.rm("bookshelf", "birch_shelf", "birch_trapdoor")
o.cell("bibliotheque", 14, -30, S); o.cell("bibliotheque", 13, -30, S)                    # 2 de haut
o.stack("bibliotheque", 5, -25, E); o.stack("bibliotheque", 5, -24, E)                     # 4 de haut
for (cx, cz, yaw) in ((19, -21, W), (19, -22, W), (10, -16, N), (11, -16, N)):             # 3 de haut
    o.cell("bibliotheque", cx, cz, yaw); o.cell("bibliotheque_basse", cx, cz, yaw, y=228)
# etagere en trappes (2 de large, 3 de haut, un pot dessus) devant le mur nord
o.rm_at((7, 226, -28), (7, 227, -28), (7, 228, -28), (10, 226, -28), (10, 227, -28), (10, 228, -28),
        (8, 226, -28), (9, 226, -28), (8, 229, -28), (9, 229, -28), expect="spruce_trapdoor")
o.rm_at((8, 227, -28), expect="potted")
o.cell("vaisselier", 8, -28, S); o.cell("vaisselier", 9, -28, S)
# bureau en arc le long du mur sud-est (dalles et escaliers retournes) et sa chaise
o.rm_at((18, 226, -20), (15, 226, -17), (16, 226, -20), expect="spruce_stairs")
o.rm_at((18, 226, -19), (17, 226, -18), (16, 226, -17), expect="spruce_slab")
o.rm_at((18, 226, -21), (14, 226, -17), (16, 227, -20), expect="spruce_trapdoor")
o.cell("bureau", 18, -19, W)                                  # couvre z -19 et -20, on s'assoit a l'ouest
o.at("chaise_haute", 17.5, 226, -19.0, E)
o.cell("table", 17, -18)
o.cell("table_longue", 15, -17, N)                            # couvre x 15 et 16
o.on("globe", 17, -18); o.on("pile_livres", 15, -17, 160)

if __name__ == "__main__":
    b.report(ys=(219, 220, 221, 224))
    v.report()
    o.report(ys=(226, 227, 228))
