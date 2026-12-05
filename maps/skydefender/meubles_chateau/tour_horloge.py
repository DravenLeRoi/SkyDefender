"""Interieur de la tour de l'horloge de l'ile nord (python tour_horloge.py) : quatre niveaux meubles.

La tour a ete posee par l'utilisateur (schematic de horloge.py) : coin nord-ouest en (4, 192, -109). Fut interieur
8 x 8 (x 6..13, z -107..-100), planchers a y 192, 201, 208 et 216, echelle en (7, -107) contre le mur nord, porte
double au sud (x 9..10, z -99). Etage des cadrans : 10 x 10 (x 5..14, z -108..-99), y 217..224.
Vitres du fut : x 6, 8, 11, 13 (murs nord et sud) et z -107, -105, -102, -100 (murs est et ouest), trois rangs de 4.
Rien n'est retire : on ajoute des objets 3D, des chaines et deux contrepoids.
"""
import math

import large
import lib

S, W, N, E = 0, 90, 180, -90
CHAIN = "iron_chain[axis={},waterlogged=false]"


class Piece:
    """Une piece : objets 3D et blocs ajoutes, verifies sur la carte en ligne."""

    def __init__(self, name, world, y):
        self.name, self.w, self.y = name, world, y
        self.edits, self.place, self.errs, self.cells = {}, [], [], {}

    def b(self, x, y, z):
        return self.edits.get((x, y, z), self.w.at(x, y, z)).split("[")[0]

    def set(self, x, y, z, state):
        if not lib.empty(self.b(x, y, z)):
            self.errs.append(f"{self.name} : {state} en {x, y, z} sur {self.b(x, y, z)}")
        self.edits[(x, y, z)] = state

    def at(self, t, x, z, yaw=0, y=None):
        self.place.append((t, float(x), float(self.y if y is None else y), float(z), float(yaw)))

    def cell(self, t, cx, cz, yaw=0, y=None):
        self.at(t, cx + 0.5, cz + 0.5, yaw, y)

    def check(self):
        for (t, x, y, z, yaw) in self.place:
            ty = lib.TYPES[t]
            where = f"{self.name} : {t} ({x:g}, {y:g}, {z:g})"
            base = (math.floor(x), int(y), math.floor(z))
            for (a, b, c) in set([(0, 0, 0)] + [tuple(v) for v in ty.get("cells", [])]):
                o = lib.off(a, c, yaw)
                q = (math.floor(x + o[0] + 1e-9), int(y) + b, math.floor(z + o[1] + 1e-9))
                if not lib.empty(self.b(*q)):
                    self.errs.append(f"{where} : case {q} occupee par {self.b(*q)}")
                if ty.get("cells"):
                    if q in self.cells:
                        self.errs.append(f"{where} : case {q} deja prise par {self.cells[q]}")
                    self.cells[q] = t
            r = math.radians(yaw)
            fx, fz = round(-math.sin(r)), round(math.cos(r))
            if ty["mount"] == "wall" and lib.empty(self.b(base[0] - fx, base[1], base[2] - fz)):
                self.errs.append(f"{where} : pas de mur derriere")
            if ty["mount"] == "floor" and float(y).is_integer():
                under = (base[0], base[1] - 1, base[2])
                if lib.empty(self.b(*under)) and under not in self.cells:
                    self.errs.append(f"{where} : rien dessous")
        for i, p in enumerate(self.place):
            for q in self.place[:i]:
                if abs(p[1] - q[1]) < 0.5 and abs(p[3] - q[3]) < 0.5 and abs(p[2] - q[2]) < 0.9:
                    self.errs.append(f"{self.name} : {p[0]} et {q[0]} au meme endroit")
        return self.errs


def build(world):
    out = []

    # ── rez-de-chaussee : vestibule du gardien ──
    p = Piece("vestibule de l'horloge", world, 193)
    p.at("tapis_rouge", 10.0, -103.0)
    p.cell("horloge", 6, -104, E)
    p.cell("candelabre_mural", 6, -106, E, y=195)
    p.cell("candelabre_mural", 6, -101, E, y=195)
    p.cell("candelabre_mural", 13, -106, W, y=195)
    p.cell("candelabre_mural", 13, -101, W, y=195)
    p.cell("banc", 13, -103, W)                        # s'etend vers le nord
    p.cell("porte_manteau", 12, -100)
    p.cell("armoire", 13, -107, S)
    p.cell("tonneau", 12, -107)
    p.cell("caisse", 11, -107, 20)
    p.cell("tableau", 11, -107, S, y=195)
    p.cell("balai", 9, -107, S)
    p.cell("table", 6, -100)
    p.cell("lanterne", 6, -100, y=194)
    p.cell("chaise", 7, -100, W)
    out.append(p)

    # ── premier etage : atelier de l'horloger ──
    p = Piece("atelier de l'horloger", world, 202)
    p.cell("etabli_forgeron", 6, -104, E)              # contre le mur ouest, s'etend vers le sud
    p.cell("etagere_murale", 6, -103, E, y=204)
    p.cell("plan_travail", 13, -103, W)                # contre le mur est, s'etend vers le nord
    p.cell("engrenage", 13, -104, W, y=204)
    p.cell("engrenage", 10, -107, S, y=204)
    p.cell("bureau", 9, -100, N)                       # dos au mur sud, s'etend vers l'est
    p.at("chaise", 10.0, -101.4, S)
    p.cell("pile_livres", 11, -100, 30)
    p.cell("chandelier", 12, -100)
    p.cell("caisse", 12, -107, -15)
    p.cell("tonneau", 13, -107)
    p.cell("sacs", 6, -100, E)
    p.cell("sablier", 6, -101)
    p.cell("candelabre_mural", 12, -107, S, y=204)
    p.cell("candelabre_mural", 7, -100, N, y=204)
    out.append(p)

    # ── deuxieme etage : chambre du gardien ──
    p = Piece("chambre du gardien", world, 209)
    p.at("tapis_rouge", 10.0, -104.0)
    p.cell("lit", 13, -102, W)                         # tete contre le mur est
    p.cell("chevet", 13, -101, W)
    p.cell("malle", 13, -104, W)
    p.cell("armoire", 13, -107, S)
    p.cell("bibliotheque_basse", 12, -107, S)
    p.cell("bibliotheque_basse", 11, -107, S)
    p.cell("pile_livres", 11, -107, 15, y=210)
    p.cell("globe", 12, -107, y=210)
    p.cell("table_ronde", 7, -101)
    p.cell("fauteuil", 9, -101, W)
    p.cell("tabouret", 7, -103, S)
    p.cell("telescope", 6, -105, W)                    # devant la vitre ouest
    p.cell("cage_hibou", 6, -107)
    p.cell("candelabre_mural", 9, -107, S, y=211)
    p.cell("candelabre_mural", 10, -100, N, y=211)
    out.append(p)

    # ── etage des cadrans : le mouvement, quatre arbres vers les cadrans, deux contrepoids ──
    p = Piece("salle du mecanisme", world, 217)
    p.cell("mecanisme_horloge", 10, -104, S)
    p.cell("mecanisme_horloge", 10, -104, N, y=219)
    for z in range(-108, -104):
        p.set(10, 220, z, CHAIN.format("z"))
    for z in range(-103, -98):
        p.set(10, 220, z, CHAIN.format("z"))
    for x in range(5, 10):
        p.set(x, 220, -104, CHAIN.format("x"))
    for x in range(11, 15):
        p.set(x, 220, -104, CHAIN.format("x"))
    p.cell("engrenage", 9, -108, S, y=219)
    p.cell("engrenage", 10, -99, N, y=219)
    p.cell("engrenage", 5, -103, E, y=219)
    p.cell("engrenage", 14, -104, W, y=219)
    for (x, z, low) in ((7, -101, 219), (12, -106, 220)):
        for y in range(low + 1, 225):
            p.set(x, y, z, CHAIN.format("y"))
        p.set(x, low, z, "lodestone")
    p.cell("etabli_forgeron", 14, -106, W)             # contre le mur est, s'etend vers le nord
    p.cell("tabouret", 13, -106, E)
    p.cell("engrenage", 5, -106, E)                    # roues de rechange posees contre le mur
    p.cell("caisses_pile", 5, -99)
    p.cell("caisse", 6, -99, 25)
    p.cell("tonneau", 14, -99)
    p.cell("sacs", 13, -99, N)
    p.cell("candelabre_mural", 12, -108, S, y=218)
    p.cell("candelabre_mural", 7, -99, N, y=218)
    p.cell("candelabre_mural", 5, -100, E, y=218)
    p.cell("candelabre_mural", 14, -108, W, y=218)
    out.append(p)

    for p in out:
        p.check()
        for q in ((7, -107), (7, -106)):               # l'echelle et la case ou l'on en descend restent libres
            if any(math.floor(x) == q[0] and math.floor(z) == q[1] for (t, x, y, z, yaw) in p.place):
                p.errs.append(f"{p.name} : objet sur le passage de l'echelle")
    return out


if __name__ == "__main__":
    pieces = build(large.Wide())
    for p in pieces:
        print(p.name, ":", len(p.place), "objets,", len(p.edits), "blocs")
    errs = [e for p in pieces for e in p.errs]
    print("ERREURS :", errs if errs else "aucune")
