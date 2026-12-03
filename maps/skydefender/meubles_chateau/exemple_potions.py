"""Exemple de reference : la salle de potions de la tour (deja appliquee sur le serveur le 2026-12-01).
Relance sur une carte ou elle est deja posee, ce script signale donc des erreurs 'deja la' / 'rien trouve' : c'est normal."""
from lib import Room, S, W, N, E

r = Room("Salle de potions (tour, y 219)", seed=(12, -23), y=219, box=(5, 19, -30, -16), h=6)
# anciens meubles en blocs : tables et bancs (escaliers, dalles), alambics, bibliotheques, lanternes et leurs potences
r.rm("spruce_stairs", "brewing_stand", "potted_torchflower", "skeleton_skull", "dead_fire_coral", "lantern", "iron_chain",
     "spruce_fence", "bookshelf", "oak_shelf", "decorated_pot", "dark_oak_fence", "dark_oak_leaves")
r.rm("spruce_slab", ys=[219])
r.rm_at((18, 219, -23), (18, 220, -23), expect="door")           # porte posee derriere un escalier = dossier de chaise
r.rm_at((8, 219, -17), (8, 220, -17), (8, 221, -17), (9, 219, -17), (9, 222, -17), (10, 219, -17), (10, 220, -17), (10, 221, -17), expect="trapdoor")
# postes des eleves : paillasse (2 cases), chaudron au bout nord, deux tabourets cote ouest
for (tx, zs) in ((8, -25), (12, -26), (8, -19), (12, -18)):
    r.cell("table_potions", tx, zs, W)
    r.cell("chaudron_fumant", tx, zs - 2)
    r.cell("tabouret", tx - 1, zs, E); r.cell("tabouret", tx - 1, zs - 1, E)
# table de demonstration
r.cell("table_longue", 11, -23, S); r.cell("table_longue", 14, -23, S); r.cell("chaudron_fumant", 12, -23)
r.on("pile_livres", 10, -23, 20); r.on("fioles", 11, -23); r.on("sablier", 13, -23); r.on("fioles", 14, -23, N)
# cote professeur
r.cell("table_longue", 16, -26, E); r.on("crane", 16, -26, W); r.on("pile_livres", 16, -25, 110)
r.cell("bureau", 16, -24, E); r.at("chaise_haute", 17.5, 219, -23.0, W)
r.cell("lutrin", 16, -22, E)
r.cell("table_longue", 16, -21, E); r.on("fioles", 16, -21, W); r.on("bougeoir", 16, -20, W)
# rangements sur 4 de haut : deux meubles l'un sur l'autre
for (cx, cz, yaw, t) in ((14, -29, W, "etagere_potions"), (15, -29, S, "bibliotheque"), (16, -29, S, "etagere_potions"),
                         (13, -16, N, "etagere_potions"), (14, -16, N, "bibliotheque"), (8, -17, N, "etagere_potions"), (9, -17, N, "etagere_potions")):
    r.stack(t, cx, cz, yaw)
r.cell("plante", 19, -25)
# lumieres
for (cx, cz, yaw) in ((8, -29, S), (6, -27, E), (18, -27, W), (6, -19, E), (18, -19, W), (16, -17, N)):
    r.cell("candelabre_mural", cx, cz, yaw, y=221)
for (cx, cz) in ((12, -23), (9, -26), (15, -26), (9, -20), (15, -20)):
    r.chain(cx, cz, 224, 224); r.cell("lustre", cx, cz, y=223)
r.cell("etagere_murale", 19, -24, W, y=221); r.cell("etagere_murale", 19, -22, W, y=221)

if __name__ == "__main__":
    r.report(ys=(219, 220, 221))
