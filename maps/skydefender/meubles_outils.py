"""
Outils de l'amenagement en objets 3D de la carte du bas (voir meubles_carte.py).

`Etat` : les blocs de la carte autour de chaque structure, releves une fois sur le monde regenere depuis le cache
(terrain + structures + raccords), puis gardes dans cache/meubles_sites.npz.
`Amenagement` : pose des meubles en coordonnees locales d'une structure (les memes que son `Chantier`), verifie
chaque pose contre les blocs (case libre, sol dessous, mur derriere un meuble mural, plafond au-dessus d'un meuble
suspendu, pas deux meubles au meme endroit) et retient les retouches de blocs (anciens meubles en blocs a retirer).

Sens d'un meuble : `face` = direction vers laquelle regarde sa face avant ("south", "west", "north", "east"),
ou un yaw libre (0 = sud, 90 = ouest, 180 = nord, -90 = est), comme dans furniture_import.yml.
"""
from __future__ import annotations

import json
import math
import os

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache", "meubles_sites.npz")
CACHE_SERVEUR = os.path.join(HERE, "cache", "meubles_sites_serveur.npz")
CATALOGUE = os.path.join(HERE, "..", "..", "src", "main", "resources", "furniture.json")

YAW = {"south": 0.0, "west": 90.0, "north": 180.0, "east": -90.0}
# demi-cote du releve autour de chaque structure (les donjons s'etendent loin de leur entree)
RAYON = {"chambre_des_secrets": 100, "repaire_d_aragog": 76, "mine_des_gobelins": 44, "gare": 40, "pre_au_lard": 48,
         "grotte_inondee": 24, "village_des_etres_de_l_eau": 26, "epave_de_durmstrang": 30}
RAYON_DEFAUT = 30
AIR = "minecraft:air"
# blocs qu'un meuble peut recouvrir ou traverser sans gene
MOUS = ("air", "cave_air", "barrier", "light", "cobweb", "short_grass", "fern", "dead_bush", "snow", "water")


def releve():
    """Regenere le monde depuis le cache du terrain et garde les blocs autour de chaque structure."""
    import decor
    import structures
    import vegetation
    from plan import SITES
    from sd_common import HALF, HEIGHT, World, WATER_Y

    w = World()
    assert w.load_cache("monde"), "pas de cache du terrain : python generer.py --cache"
    origines = {}
    import batir
    init = batir.Chantier.__init__

    def espion(self, w_, name, ox, oy, oz, seed=0):
        init(self, w_, name, ox, oy, oz, seed)
        origines[name] = (self.ox, self.oy, self.oz)

    batir.Chantier.__init__ = espion
    structures.build_all(w, log=lambda *a: None)
    batir.Chantier.__init__ = init
    vegetation.fix_leaves(w, log=lambda *a: None)
    decor.connect(w, log=lambda *a: None)
    decor.fondre(w, log=lambda *a: None)
    out = {"names": np.array(w.sch.names, dtype=object)}
    for name, (ox, oy, oz) in origines.items():
        r = RAYON.get(name, RAYON_DEFAUT)
        x0, z0 = max(-HALF, ox - r), max(-HALF, oz - r)
        x1, z1 = min(HALF, ox + r + 1), min(HALF, oz + r + 1)
        out[f"G_{name}"] = w.G[:, z0 + HALF:z1 + HALF, x0 + HALF:x1 + HALF].copy()
        out[f"O_{name}"] = np.array([ox, oy, oz, x0, z0], np.int32)
    for i, (x, y, z) in enumerate(coins(w)):
        out[f"G_ext_{i:02d}"] = w.G[:, z - 6 + HALF:z + 7 + HALF, x - 6 + HALF:x + 7 + HALF].copy()
        out[f"O_ext_{i:02d}"] = np.array([x, y, z, x - 6, z - 6], np.int32)
    os.makedirs(os.path.dirname(CACHE), exist_ok=True)
    np.savez_compressed(CACHE, **out)
    return out


def coins(w, voulu=48, ecart=55):
    """Coins de nature a decorer : replats degages et secs, hors des structures et loin de l'ile, bien repartis."""
    import random
    from sd_common import HALF
    rng = random.Random(20261129)
    mous = set(int(w.pid(n)) for n in ("air",)) | {i for i, n in enumerate(w.sch.names)
                                                   if n.split(":")[-1].split("[")[0] in ("short_grass", "fern", "snow", "dead_bush")}
    refus = ("water", "leaves", "log", "wood", "ice", "lava", "kelp", "seagrass", "planks", "bricks")
    pris, par_secteur = [], {}
    for _ in range(60000):
        if len(pris) >= voulu:
            break
        a, r = rng.uniform(0, 2 * math.pi), rng.uniform(80, 470)
        x, z = int(r * math.cos(a)), int(r * math.sin(a))
        sect = int(a / (2 * math.pi) * 8)
        if par_secteur.get(sect, 0) >= voulu // 8 or any((x - px) ** 2 + (z - pz) ** 2 < ecart ** 2 for px, _, pz in pris):
            continue
        zi, xi = z + HALF, x + HALF
        if w.reserved[zi - 8:zi + 9, xi - 8:xi + 9].any():
            continue
        hh = w.height[zi - 3:zi + 4, xi - 3:xi + 4]
        y = int(w.height[zi, xi])
        if int(hh.max()) - int(hh.min()) > 1 or y < 67:
            continue
        haut = w.G[y + 2:y + 6, zi - 3:zi + 4, xi - 3:xi + 4]
        if not np.isin(haut, list(mous)).all():
            continue
        sol = [w.sch.names[i] for i in np.unique(w.G[y - 1:y + 1, zi - 3:zi + 4, xi - 3:xi + 4])]
        if any(m in n for n in sol for m in refus) or "air" in [n.split(":")[-1] for n in sol]:
            continue
        pris.append((x, y, z))
        par_secteur[sect] = par_secteur.get(sect, 0) + 1
    return pris


def releve_serveur(dossier):
    """
    Meme releve, mais lu dans les fichiers de region de la carte reellement en ligne (dossier contenant region/) :
    la carte du serveur est retouchee en jeu et ne correspond plus exactement a celle des scripts.
    Les emprises (origines des structures, coins de nature) sont celles du releve des scripts.
    """
    import glob
    import struct
    import sys
    import zlib
    sys.path.insert(0, os.path.join(HERE, ".."))
    import nbt
    from template2schem import _state, _unpack

    ref = np.load(CACHE, allow_pickle=True)
    sites = {k[2:]: [int(v) for v in ref[k]] for k in ref.keys() if k.startswith("O_")}
    formes = {n: ref["G_" + n].shape for n in sites}
    voulus = {}                                                   # (cx, cz) -> sites concernes
    for n, (ox, oy, oz, gx, gz) in sites.items():
        _, nz, nx = formes[n]
        for cx in range(gx >> 4, ((gx + nx - 1) >> 4) + 1):
            for cz in range(gz >> 4, ((gz + nz - 1) >> 4) + 1):
                voulus.setdefault((cx, cz), []).append(n)
    noms, index = ["minecraft:air"], {"minecraft:air": 0}
    out = {n: np.zeros(formes[n], np.uint16) for n in sites}
    lus = set()
    for path in sorted(glob.glob(os.path.join(dossier, "region", "r.*.mca"))):
        rx, rz = (int(v) for v in os.path.basename(path).split(".")[1:3])
        data = open(path, "rb").read()
        if len(data) < 8192:
            continue
        for i in range(1024):
            cx, cz = rx * 32 + (i & 31), rz * 32 + (i >> 5)
            loc = struct.unpack(">I", data[i * 4:i * 4 + 4])[0]
            if (cx, cz) not in voulus or not loc:
                continue
            o = (loc >> 8) * 4096
            n = struct.unpack(">I", data[o:o + 4])[0]
            if data[o + 4] != 2:
                continue
            _, c = nbt.read(zlib.decompress(data[o + 5:o + 4 + n]))
            lus.add((cx, cz))
            for sec in c.get("sections", (0, (0, [])))[1][1]:
                sy = sec["Y"][1]
                if "block_states" not in sec or sy < 0 or sy * 16 >= 320:
                    continue
                bs = sec["block_states"][1]
                pal = [_state(q) for q in bs["palette"][1][1]]
                ids = np.array([index.setdefault(q, len(index)) for q in pal], np.uint16)
                for q in pal:
                    if len(noms) < len(index) and q not in noms[-8:] and index[q] >= len(noms):
                        noms.append(q)
                idx = _unpack(bs["data"][1], max(4, (len(pal) - 1).bit_length()), 4096) if "data" in bs else np.zeros(4096, np.int32)
                cube = ids[idx].reshape(16, 16, 16)                # [y][z][x]
                for site in voulus[(cx, cz)]:
                    ox, oy, oz, gx, gz = sites[site]
                    G = out[site]
                    x0, z0 = max(cx * 16, gx), max(cz * 16, gz)
                    x1, z1 = min(cx * 16 + 16, gx + G.shape[2]), min(cz * 16 + 16, gz + G.shape[1])
                    if x0 >= x1 or z0 >= z1:
                        continue
                    G[sy * 16:sy * 16 + 16, z0 - gz:z1 - gz, x0 - gx:x1 - gx] =                         cube[:min(16, G.shape[0] - sy * 16), z0 - cz * 16:z1 - cz * 16, x0 - cx * 16:x1 - cx * 16]
    noms = [None] * len(index)
    for q, i in index.items():
        noms[i] = q
    res = {"names": np.array(noms, dtype=object)}
    for site in sites:
        res["G_" + site] = out[site]
        res["O_" + site] = np.array(sites[site], np.int32)
    np.savez_compressed(CACHE_SERVEUR, **res)
    return len(lus), len(voulus)


class Etat:
    def __init__(self, refaire=False, serveur=False):
        self.serveur = serveur
        if serveur:
            d = np.load(CACHE_SERVEUR, allow_pickle=True)
        else:
            d = releve() if refaire or not os.path.isfile(CACHE) else np.load(CACHE, allow_pickle=True)
        self.names = [n if ":" in n else "minecraft:" + n for n in list(d["names"])]
        self.sites = {}
        for k in d.keys() if hasattr(d, "keys") else d:
            if k.startswith("G_"):
                self.sites[k[2:]] = (d[k], [int(v) for v in d["O_" + k[2:]]])
        cat = json.load(open(CATALOGUE, encoding="utf-8"))
        self.types = {t["id"]: t for t in cat["types"]}
        self.sets = {s["id"]: s for s in cat["sets"]}


def offset(mx, mz, yaw):
    """Meme calcul que Furniture.offset : decalage monde d'un point du modele (en blocs)."""
    a = math.radians(yaw)
    return (-mx * math.cos(a) + mz * math.sin(a), -mx * math.sin(a) - mz * math.cos(a))


class Amenagement:
    """Meubles d'une structure, en coordonnees locales (x est, y haut, z sud ; y = 0 : sol de la structure)."""

    def __init__(self, etat: Etat, site: str, titre: str | None = None):
        self.e, self.site, self.titre = etat, site, titre or site
        self.G, (self.ox, self.oy, self.oz, self.gx, self.gz) = etat.sites[site]
        self.blocs = []          # (x, y, z, etat) en coordonnees monde
        self.poses = []          # dict(type, x, y, z, yaw, grille)
        self.modif = {}          # (x, y, z) monde -> nom de bloc apres retouche
        self.plein = {}          # (x, y, z) monde -> type du meuble qui remplit la case
        self.pris = {}           # (x, y, z) monde -> type du meuble pose la (ancre ou zone de clic)
        self.erreurs = []

    # ---------------------------------------------------------------- blocs
    def monde(self, x, y, z):
        return (x + self.ox, y + self.oy, z + self.oz)

    def get(self, x, y, z):
        wx, wy, wz = self.monde(x, y, z)
        if (wx, wy, wz) in self.modif:
            return self.modif[(wx, wy, wz)]
        zi, xi = wz - self.gz, wx - self.gx
        if not (0 <= wy < self.G.shape[0] and 0 <= zi < self.G.shape[1] and 0 <= xi < self.G.shape[2]):
            return "hors_releve"
        return self.e.names[self.G[wy, zi, xi]]

    def base(self, x, y, z):
        return self.get(x, y, z).split(":")[-1].split("[")[0]

    def libre(self, x, y, z):
        return self.base(x, y, z) in MOUS and self.monde(x, y, z) not in self.plein

    def solide(self, x, y, z):
        b = self.base(x, y, z)
        return b not in MOUS and b != "hors_releve" and not b.endswith(("_carpet", "_pane", "ladder", "rail"))

    def sol(self, x, z, haut=10, bas=-12):
        """y local de la premiere case libre au-dessus du sol de la colonne (cherche de haut en bas)."""
        for y in range(haut, bas, -1):
            if self.solide(x, y - 1, z) and self.base(x, y - 1, z) not in ("oak_leaves", "spruce_leaves", "dark_oak_leaves"):
                return y
        self.erreurs.append(f"{self.titre} : pas de sol trouve en ({x}, {z})")
        return 1

    def au_sol(self, type_, x, z, face="south", **kw):
        """Pose en exterieur : sur le sol de la colonne, quelle que soit sa hauteur (herbes et neige retirees)."""
        y = self.sol(x, z, kw.pop("haut", 10))
        if self.base(x, y, z) in ("short_grass", "fern", "dead_bush", "snow"):
            self.bloc(x, y, z, "air")
        self.pose(type_, x, y, z, face, **kw)

    def bloc(self, x, y, z, etat="air", x1=None, y1=None, z1=None):
        """Retouche de blocs (par defaut : retirer). Ne note que les blocs qui changent."""
        for xx in range(min(x, x1 if x1 is not None else x), max(x, x1 if x1 is not None else x) + 1):
            for yy in range(min(y, y1 if y1 is not None else y), max(y, y1 if y1 is not None else y) + 1):
                for zz in range(min(z, z1 if z1 is not None else z), max(z, z1 if z1 is not None else z) + 1):
                    nom = etat if ":" in etat else "minecraft:" + etat
                    if self.get(xx, yy, zz) == nom:
                        continue
                    if etat == "air" and self.base(xx, yy, zz) in ("barrier", "light"):
                        continue                                  # bloc d'un meuble deja pose : ne pas y toucher
                    self.modif[self.monde(xx, yy, zz)] = nom
                    self.blocs.append((*self.monde(xx, yy, zz), etat))

    def retire(self, x, y, z, x1=None, y1=None, z1=None, attendu=None):
        """Retire un ancien meuble en blocs ; `attendu` : morceau du nom du bloc qu'on pense trouver la."""
        if attendu and x1 is None and attendu not in self.get(x, y, z) and self.base(x, y, z) not in ("air", "barrier", "light"):   # deja retire
            self.erreurs.append(f"{self.titre} : en ({x}, {y}, {z}) on attendait {attendu}, il y a {self.get(x, y, z)}")
        self.bloc(x, y, z, "air", x1, y1, z1)

    # ---------------------------------------------------------------- meubles
    def hauteur(self, type_):
        t = self.e.types.get(type_)
        return max((h[1] + h[4] for h in t["hitboxes"]), default=1.0) if t else 1.0

    def pose(self, type_, x, y, z, face="south", sur=None, dx=0.0, dy=0.0, dz=0.0, force=False):
        """
        Pose `type_` sur la case locale (x, y, z). `sur` : type du meuble sur lequel il est pose (une chope sur une
        table) : il est alors monte de la hauteur de ce meuble. dx, dy, dz : decalage fin en blocs.
        """
        yaw = YAW[face] if isinstance(face, str) else float(face)
        t = self.e.types.get(type_)
        ou = f"{self.titre} : {type_} en ({x}, {y}, {z})"
        if t is None:
            self.erreurs.append(f"{ou} : type inconnu du catalogue")
            return
        wx, wy, wz = self.monde(x, y, z)
        if sur is None and not force:
            if not self.libre(x, y, z):
                self.erreurs.append(f"{ou} : case occupee par {self.plein.get((wx, wy, wz)) or self.get(x, y, z)}")
            if t["mount"] == "floor" and not (self.solide(x, y - 1, z) or (wx, wy - 1, wz) in self.plein):
                self.erreurs.append(f"{ou} : pas de sol dessous ({self.get(x, y - 1, z)})")
            if t["mount"] == "wall":
                o = offset(0, 1, yaw)
                bx, bz = x + round(o[0]), z + round(o[1])
                if not self.solide(bx, y, bz):
                    self.erreurs.append(f"{ou} : pas de mur derriere ({self.get(bx, y, bz)} en ({bx}, {y}, {bz}))")
            if t["mount"] == "ceiling" and not self.solide(x, y + 1, z):
                self.erreurs.append(f"{ou} : pas de plafond au-dessus ({self.get(x, y + 1, z)})")
            if (wx, wy, wz) in self.pris:
                self.erreurs.append(f"{ou} : deja un meuble ici ({self.pris[(wx, wy, wz)]})")
        droit = abs(yaw / 90 - round(yaw / 90)) < 0.01 and dx == 0 and dz == 0 and dy == 0 and sur is None
        for cell in t["cells"] if droit else []:
            o = offset(cell[0], cell[2], yaw)
            cx, cy, cz = x + round(o[0]), y + cell[1], z + round(o[1])
            key = self.monde(cx, cy, cz)
            if not force and key != (wx, wy, wz) and not self.libre(cx, cy, cz):
                self.erreurs.append(f"{ou} : sa case ({cx}, {cy}, {cz}) est occupee par {self.plein.get(key) or self.get(cx, cy, cz)}")
            if not force and key in self.pris and key != (wx, wy, wz):
                self.erreurs.append(f"{ou} : sa case ({cx}, {cy}, {cz}) porte deja {self.pris[key]}")
            self.plein[key] = type_
        if sur is None:
            for h in t["hitboxes"]:                                  # emprise au sol des meubles traversables
                o = offset(h[0], h[2], yaw)
                key = self.monde(math.floor(x + 0.5 + o[0]), y, math.floor(z + 0.5 + o[1]))
                if not force and key != (wx, wy, wz) and (key in self.plein and self.plein[key] != type_):
                    self.erreurs.append(f"{ou} : deborde sur {self.plein[key]}")
                self.pris.setdefault(key, type_)
            self.pris[(wx, wy, wz)] = type_
        py = wy + (self.hauteur(sur) if sur else 0.0) + dy
        self.poses.append(dict(type=type_, x=wx + 0.5 + dx, y=py, z=wz + 0.5 + dz, yaw=yaw,
                               grille=droit and abs(py - round(py)) < 1e-6))

    def ensemble(self, sid, x, y, z, face="south"):
        yaw = YAW[face] if isinstance(face, str) else float(face)
        for p in self.e.sets[sid]["pieces"]:
            o = offset(p["x"], p["z"], yaw)
            self.pose(p["type"], x + round(o[0]), y + p["y"], z + round(o[1]), yaw + p["yaw"])

    # ---------------------------------------------------------------- lecture
    def plan(self, y, x0, z0, x1, z1):
        """Plan du niveau y (cases a hauteur des pieds) : pour preparer un amenagement."""
        sig = {"chest": "C", "barrel": "B", "ladder": "L", "crafting_table": "T", "furnace": "F", "blast_furnace": "F",
               "cauldron": "U", "water_cauldron": "U", "anvil": "A", "brewing_stand": "P", "enchanting_table": "E",
               "bookshelf": "K", "lectern": "l", "spawner": "S", "cobweb": "~", "water": "=", "rail": "r", "cake": "g",
               "smithing_table": "T", "grindstone": "T", "bone_block": "o", "hors_releve": "?"}
        lignes = [f"--- {self.titre}, y = {y} (x de {x0} a {x1}, z de {z0} a {z1} ; nord en haut)",
                  "      " + "".join(str(abs(x) % 10) for x in range(x0, x1 + 1))]
        for z in range(z0, z1 + 1):
            row = ""
            for x in range(x0, x1 + 1):
                b = self.base(x, y, z)
                key = self.monde(x, y, z)
                if key in self.plein or key in self.pris:
                    ch = "M"
                elif b in sig:
                    ch = sig[b]
                elif b.endswith("_door"):
                    ch = "D"
                elif b.endswith(("_fence", "_wall", "_bars", "_pane")):
                    ch = "+"
                elif b.endswith(("_stairs", "_slab", "_pressure_plate", "_carpet", "_trapdoor")):
                    ch = "s"
                elif b in MOUS:
                    up = self.base(x, y + 1, z) in MOUS
                    ch = ("." if up else ",") if self.solide(x, y - 1, z) else " "
                else:
                    ch = "#"
                row += ch
            lignes.append(f"{z:5d} " + row)
        return "\n".join(lignes)


def ecrire(amenagements, chemin):
    """Ecrit furniture_import.yml : retouches de blocs, puis poses."""
    blocs, poses = [], []
    for a in amenagements:
        if a.blocs:
            blocs.append(f"  # {a.titre}")
            blocs += [f"  - {{at: [{x}, {y}, {z}], set: \"{e}\"}}" for (x, y, z, e) in a.blocs]
        if a.poses:
            poses.append(f"  # {a.titre}")
            for p in a.poses:
                yaw = int(p["yaw"]) if p["yaw"] == int(p["yaw"]) else p["yaw"]
                if p["grille"]:
                    poses.append(f"  - {{type: {p['type']}, block: [{math.floor(p['x'])}, {int(round(p['y']))}, {math.floor(p['z'])}], yaw: {yaw}}}")
                else:
                    poses.append(f"  - {{type: {p['type']}, pos: [{p['x']:.3f}, {p['y']:.3f}, {p['z']:.3f}], yaw: {yaw}}}")
    with open(chemin, "w", encoding="utf-8", newline="\n") as f:
        f.write("# Amenagement en objets 3D de la carte du bas, ecrit par maps/skydefender/meubles_carte.py.\n"
                "# A deposer dans plugins/SkyDefender/ : applique au demarrage du plugin (ou depuis le panel Objets 3D),\n"
                "# puis renomme en furniture_import.fait.yml. Rejoue, il ne pose que les meubles qui manquent.\n")
        if blocs:
            f.write("blocks:\n" + "\n".join(blocs) + "\n")
        f.write("place:\n" + "\n".join(poses) + "\n")
    return sum(len(a.blocs) for a in amenagements), sum(len(a.poses) for a in amenagements)
