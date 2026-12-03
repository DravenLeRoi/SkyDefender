"""Grande Salle (sol y 191, x -10..10, z -11..10, plafond a y 204).

En blocs : trois tables de 3 x 22 (trappes d'epicea fermees en haut), bancs en dalles de chene avec dossiers en
trappes, pots de fleurs sur les tables. En 3D : quatre tables de banquet aux couleurs des maisons (le catalogue les a
en quatre couleurs), bancs des deux cotes (meme modele que la table), quelques chopes, bougies flottantes au-dessus des tables.
Gardes : le lambris en trappes de chene noir le long des murs, les tiges de l'End du plafond (bougies) et les blocs
de lumiere invisibles.
"""
from lib import Room, MAP, W, E


class Hall(Room):
    def check(self, others=()):
        used = super().check(others)
        # les bougies flottantes sont faites pour tenir en l'air
        self.errs = [e for e in self.errs if not (e.startswith("bougies_flottantes") and "rien dessous" in e)]
        return used


r = Hall("Grande Salle (y 192)", seed=(0, 0), y=192, box=(-10, 10, -11, 10), h=3)
r.rm("spruce_trapdoor", "oak_slab", "oak_trapdoor=", "flower_pot")

# Depuis le 2026-12-02 : table et bancs en un seul modele (banquet_complet), 28 modeles au lieu de 84.
TABLES = ((-8, "banquet_complet"), (-3, "banquet_complet_jaune"), (3, "banquet_complet_bleu"), (8, "banquet_complet_vert"))
UNITS = (-9, -6, -3, 0, 3, 6, 9)                       # centre de chaque table de 3 cases, le long de z
for (tx, kind) in TABLES:
    for cz in UNITS:
        r.cell(kind, tx, cz, W)                         # bancs compris, a x - 1 et x + 1
    for (cz, yaw) in ((-6, 20), (6, 200)):
        r.at("chopes", tx + 0.5, 193.03, cz + 0.5, yaw)
    for cz in (-5, 5):
        r.at("bougies_flottantes", tx + 0.5, 196, cz + 0.5, 0)

if __name__ == "__main__":
    r.report()
    lights = [(x, 192, z) for (x, z) in r.inside if MAP.b(x, 192, z) == "light"]
    print("blocs de lumiere a y 192 :", lights)
