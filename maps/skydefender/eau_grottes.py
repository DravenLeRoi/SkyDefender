"""
Eau dans les cavites : petits lacs souterrains et sources qui coulent des parois.

La carte lue est celle du serveur (modele plugins/SkyDefender/map/region, copie dans build/tmp/eau/map/region,
avec furniture_placed.yml a cote). Rien n'est creuse : on ne fait que remplir.

  lacs    : comme les nappes de Minecraft (grottes inondees jusqu'a un niveau, surface plate). Un lac est une
            cuvette du sol d'une cavite : on la remplit jusqu'au plus haut niveau ou l'eau reste contenue.
  sources : comme les sources de Minecraft (bloc d'eau dans une paroi de roche, ouvert d'un seul cote). L'eau
            qui en coule est calculee ici, avec les regles du jeu, car l'import pose les blocs sans les animer.

Jamais pres de la lave, d'un bloc pose par une structure, d'un meuble 3D, ni a ciel ouvert.

  python eau_grottes.py            ecrit sortie/furniture_import_eau_grottes.yml et les apercus
  python eau_grottes.py --relire   relit les fichiers de region (apres un nouveau telechargement)
"""
import collections
import heapq
import os
import random
import struct
import sys
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
DATA = os.path.join(ROOT, "build", "tmp", "eau")
sys.path.insert(0, os.path.join(ROOT, "maps"))

LIM = 536                       # x, z lus de -LIM a LIM - 1
YMAX = 128                      # y lus de 0 a YMAX - 1
RAYON = 505                     # rien au-dela (bordure de jeu a 500)
GRAINE = 20261205

# roche naturelle seulement : tout autre bloc (paves, briques, bois...) vient d'une structure, on s'en tient loin
ROCHE = {"stone", "deepslate", "tuff", "andesite", "granite", "diorite", "gravel", "dirt", "bedrock"}
VIDE = {"air", "cave_air", "void_air"}
T_ROCHE, T_VIDE, T_LAVE, T_EAU, T_AUTRE = 0, 1, 2, 3, 4


def lire():
    import nbt
    from template2schem import _state, _unpack
    names, index = ["air"], {"air": 0}
    G = np.zeros((YMAX, 2 * LIM, 2 * LIM), np.uint16)
    for f in sorted(os.listdir(os.path.join(DATA, "map", "region"))):
        rx, rz = (int(v) for v in f.split(".")[1:3])
        data = open(os.path.join(DATA, "map", "region", f), "rb").read()
        if len(data) < 8192:
            continue
        for i in range(1024):
            cx, cz = rx * 32 + (i & 31), rz * 32 + (i >> 5)
            loc = struct.unpack(">I", data[i * 4:i * 4 + 4])[0]
            if not loc or cx * 16 + 15 < -LIM or cx * 16 >= LIM or cz * 16 + 15 < -LIM or cz * 16 >= LIM:
                continue
            o = (loc >> 8) * 4096
            n = struct.unpack(">I", data[o:o + 4])[0]
            if data[o + 4] != 2:
                continue
            _, c = nbt.read(zlib.decompress(data[o + 5:o + 4 + n]))
            for s in c["sections"][1][1]:
                sy = s["Y"][1]
                if sy < 0 or sy * 16 >= YMAX or "block_states" not in s:
                    continue
                bs = s["block_states"][1]
                ids = []
                for p in bs["palette"][1][1]:
                    p = _state(p).replace("minecraft:", "")
                    if p not in index:
                        index[p] = len(names)
                        names.append(p)
                    ids.append(index[p])
                if "data" not in bs:
                    sec = np.full((16, 16, 16), ids[0], np.uint16)
                else:
                    sec = np.array(ids, np.uint16)[_unpack(bs["data"][1], max(4, (len(ids) - 1).bit_length()), 4096)].reshape(16, 16, 16)
                x0, x1 = max(cx * 16, -LIM), min(cx * 16 + 16, LIM)
                z0, z1 = max(cz * 16, -LIM), min(cz * 16 + 16, LIM)
                G[sy * 16:sy * 16 + 16, z0 + LIM:z1 + LIM, x0 + LIM:x1 + LIM] = \
                    sec[:, z0 - cz * 16:z1 - cz * 16, x0 - cx * 16:x1 - cx * 16]
        print("lu", f, flush=True)
    return names, G


def charger(relire=False):
    cache = os.path.join(DATA, "grille.npz")
    if relire or not os.path.exists(cache):
        names, G = lire()
        np.savez_compressed(cache, names=np.array(names, dtype=object), G=G)
    else:
        d = np.load(cache, allow_pickle=True)
        names, G = list(d["names"]), d["G"]
    kind = np.full(len(names), T_AUTRE, np.uint8)
    for i, n in enumerate(names):
        b = n.split("[")[0]
        if b in ROCHE:
            kind[i] = T_ROCHE
        elif b in VIDE:
            kind[i] = T_VIDE
        elif b == "lava":
            kind[i] = T_LAVE
        elif b == "water":
            kind[i] = T_EAU
    return names, G, kind[G]



D6 = ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, 1, 0), (0, -1, 0))        # (dx, dy, dz)
D4 = ((1, 0), (-1, 0), (0, 1), (0, -1))                                         # (dx, dz)


def grossir(m, n):
    """Dilatation 3D de n cases (voisinage a 6)."""
    for _ in range(n):
        g = m.copy()
        g[1:] |= m[:-1]
        g[:-1] |= m[1:]
        g[:, 1:] |= m[:, :-1]
        g[:, :-1] |= m[:, 1:]
        g[:, :, 1:] |= m[:, :, :-1]
        g[:, :, :-1] |= m[:, :, 1:]
        m = g
    return m


def meubles():
    out = []
    for l in open(os.path.join(DATA, "furniture_placed.yml"), encoding="utf-8"):
        l = l.strip()
        if l.startswith("- "):
            f = l[2:].strip().strip("'\"").split(";")
            out.append((float(f[2]), float(f[3]), float(f[4])))
    return out


class Monde:
    def __init__(self, relire=False):
        self.names, self.G, self.K = charger(relire)
        K = self.K
        autre = (K == T_AUTRE) | (K == T_EAU)
        for (x, y, z) in meubles():
            xi, yi, zi = int(np.floor(x)) + LIM, int(np.floor(y)), int(np.floor(z)) + LIM
            if 0 <= yi < YMAX and 0 <= xi < 2 * LIM and 0 <= zi < 2 * LIM:
                autre[yi, zi, xi] = True
        # a ciel ouvert : rien de plein au-dessus (feuillages et decors comptes comme du vide)
        plein = (K == T_ROCHE)
        ciel = ~(np.maximum.accumulate(plein[::-1], axis=0)[::-1])
        ax = np.arange(-LIM, LIM)
        loin = (ax[None, :] ** 2 + ax[:, None] ** 2) > RAYON ** 2
        self.interdit = grossir(autre, 4) | grossir(K == T_LAVE, 2) | grossir(ciel & (K == T_VIDE), 2) | loin[None]
        self.interdit[:8] = True
        self.eau = {}                                    # (x, y, z) -> etat du bloc pose

    def k(self, x, y, z):
        return self.K[y, z + LIM, x + LIM]

    def vide(self, c):
        return c not in self.eau and self.K[c[1], c[2] + LIM, c[0] + LIM] == T_VIDE

    def roche(self, c):
        return c not in self.eau and self.K[c[1], c[2] + LIM, c[0] + LIM] == T_ROCHE

    def ok(self, c):
        return not self.interdit[c[1], c[2] + LIM, c[0] + LIM]

    # ------------------------------------------------------------------ lacs
    def cuvette(self, x, y, z, niveau, max_cases=500, max_surface=100):
        """Cases d'air reliees a (x, y, z) sans depasser le niveau ; None si l'eau s'echapperait."""
        vu, pile, surface = {(x, y, z)}, [(x, y, z)], 0
        while pile:
            c = pile.pop()
            if not self.ok(c):
                return None
            if c[1] == niveau:
                surface += 1
            if len(vu) > max_cases or surface > max_surface:
                return None
            for dx, dy, dz in D6:
                n = (c[0] + dx, c[1] + dy, c[2] + dz)
                if n[1] > niveau or n in vu:
                    continue
                if n in self.eau:
                    return None
                kk = self.k(*n)
                if kk == T_VIDE:
                    vu.add(n)
                    pile.append(n)
                elif kk != T_ROCHE:
                    return None
        return vu

    def lac(self, x, y, z):
        best = None
        for niveau in range(y, y + 4):
            if not self.vide((x, niveau, z)):
                break
            R = self.cuvette(x, y, z, niveau)
            if R is None:
                break
            top = [c for c in R if c[1] == niveau]
            fond = min(c[1] for c in R)
            libre = sum(1 for c in top if self.k(c[0], c[1] + 1, c[2]) == T_VIDE)
            lx = max(c[0] for c in top) - min(c[0] for c in top) + 1
            lz = max(c[2] for c in top) - min(c[2] for c in top) + 1
            # une vraie mare : ni filet d'eau dans une galerie en pente, ni couloir inonde
            if len(top) >= 12 and min(lx, lz) >= 3 and len(top) >= 0.4 * lx * lz and niveau - fond <= 3 and libre >= 0.6 * len(top):
                best = (niveau, R, len(top))
        return best

    # ------------------------------------------------------------------ sources
    def passable(self, c):
        return self.K[c[1], c[2] + LIM, c[0] + LIM] == T_VIDE and self.eau.get(c, "x") != "water"

    def trou(self, c):
        """L'eau peut descendre dans cette case (vide, ou deja de l'eau)."""
        return c in self.eau or self.K[c[1], c[2] + LIM, c[0] + LIM] == T_VIDE

    def pente(self, c, prof, venu):
        best = 1000
        for dx, dz in D4:
            if (dx, dz) == (-venu[0], -venu[1]):
                continue
            n = (c[0] + dx, c[1], c[2] + dz)
            if not self.passable(n):
                continue
            if self.trou((n[0], n[1] - 1, n[2])):
                return prof
            if prof < 4:
                best = min(best, self.pente(n, prof + 1, (dx, dz)))
        return best

    def coule(self, src, max_cases=260):
        """Ecoulement d'une source (regles du jeu) : {case: (quantite 1..8, tombe)} ou None si refuse."""
        A = {src: (8, False)}
        tas = [(-8, src)]
        while tas:
            _, c = heapq.heappop(tas)
            a, tombe = A[c]
            if len(A) > max_cases or (c != src and not self.ok(c)):
                return None
            bas = (c[0], c[1] - 1, c[2])
            if c != src and self.passable(bas):
                if A.get(bas, (0, False)) != (8, True):
                    A[bas] = (8, True)
                    heapq.heappush(tas, (-8, bas))
            if c != src and self.trou(bas):
                continue
            new = 7 if (tombe or c == src) else a - 1
            if new < 1:
                continue
            dirs = []
            for dx, dz in D4:
                n = (c[0] + dx, c[1], c[2] + dz)
                if not self.passable(n):
                    continue
                d = 0 if self.trou((n[0], n[1] - 1, n[2])) else self.pente(n, 1, (dx, dz))
                dirs.append((d, n))
            if not dirs:
                continue
            dmin = min(d for d, _ in dirs)
            for d, n in dirs:
                if d == dmin and A.get(n, (0, False))[0] < new and not A.get(n, (0, False))[1]:
                    A[n] = (new, False)
                    heapq.heappush(tas, (-new, n))
        return A

    def source(self, x, y, z):
        """(x, y, z) : roche dans une paroi, roche dessus et dessous, un seul cote ouvert sur une cavite."""
        c = (x, y, z)
        if not (self.roche(c) and self.roche((x, y + 1, z)) and self.roche((x, y - 1, z)) and self.ok(c)):
            return None
        ouverts = [(x + dx, y, z + dz) for dx, dz in D4 if self.vide((x + dx, y, z + dz))]
        if len(ouverts) != 1 or any(not self.roche((x + dx, y, z + dz)) for dx, dz in D4 if (x + dx, y, z + dz) != ouverts[0]):
            return None
        o = ouverts[0]
        chute = 0
        while chute < 14 and self.vide((o[0], o[1] - 1 - chute, o[2])):
            chute += 1
        if not 2 <= chute <= 12 or not self.vide((o[0], o[1] + 1, o[2])):
            return None
        A = self.coule(c)
        if A is None or len(A) < 8:
            return None
        return A


def ecarte(p, pris, d):
    return all((p[0] - q[0]) ** 2 + (p[2] - q[2]) ** 2 + (2 * (p[1] - q[1])) ** 2 >= d * d for q in pris)


def generer(relire=False, n_lacs=240, n_sources=150, ecart_lacs=30, ecart_sources=34):
    w = Monde(relire)
    rng = random.Random(GRAINE)
    K = w.K
    sol = (K[1:-1] == T_VIDE) & (K[:-2] == T_ROCHE) & ~w.interdit[1:-1]
    ys, zs, xs = np.nonzero(sol)
    print(f"sols de cavite possibles : {len(ys)}", flush=True)
    lacs, essais = [], 0
    ordre = list(range(len(ys)))
    rng.shuffle(ordre)
    for i in ordre[:120000]:
        if len(lacs) >= n_lacs:
            break
        x, y, z = int(xs[i]) - LIM, int(ys[i]) + 1, int(zs[i]) - LIM
        if not ecarte((x, y, z), [l[0] for l in lacs], ecart_lacs):
            continue
        essais += 1
        r = w.lac(x, y, z)
        if r is None:
            continue
        niveau, R, surf = r
        for c in R:
            w.eau[c] = "water"
        lacs.append(((x, niveau, z), R, surf))
    print(f"lacs : {len(lacs)} ({essais} essais), {sum(len(l[1]) for l in lacs)} blocs", flush=True)

    paroi = (K[1:-1] == T_ROCHE) & (K[:-2] == T_ROCHE) & (K[2:] == T_ROCHE) & ~w.interdit[1:-1]
    v = (K[1:-1] == T_VIDE)
    nb = np.zeros(paroi.shape, np.uint8)
    nb[:, 1:] += v[:, :-1]
    nb[:, :-1] += v[:, 1:]
    nb[:, :, 1:] += v[:, :, :-1]
    nb[:, :, :-1] += v[:, :, 1:]
    ys, zs, xs = np.nonzero(paroi & (nb == 1))
    print(f"parois possibles : {len(ys)}", flush=True)
    sources = []
    ordre = list(range(len(ys)))
    rng.shuffle(ordre)
    centres = [l[0] for l in lacs]
    for i in ordre[:200000]:
        if len(sources) >= n_sources:
            break
        x, y, z = int(xs[i]) - LIM, int(ys[i]) + 1, int(zs[i]) - LIM
        if not ecarte((x, y, z), [s[0] for s in sources], ecart_sources) or not ecarte((x, y, z), centres, 12):
            continue
        A = w.source(x, y, z)
        if A is None:
            continue
        for c, (a, tombe) in A.items():
            w.eau[c] = "water" if c == (x, y, z) else f"water[level={8 if tombe else 8 - a}]"
        sources.append(((x, y, z), A))
    print(f"sources : {len(sources)}, {sum(len(s[1]) for s in sources)} blocs", flush=True)
    return w, lacs, sources


def ecrire(w, lacs, sources, chemin):
    """Blocs regroupes en segments le long de x."""
    lignes = []
    par = collections.defaultdict(list)
    for (x, y, z), s in w.eau.items():
        par[(s, y, z)].append(x)
    for (s, y, z), xl in sorted(par.items(), key=lambda t: (t[0][1], t[0][2], min(t[1]), t[0][0])):
        xl.sort()
        a = b = xl[0]
        for x in xl[1:] + [None]:
            if x is not None and x == b + 1:
                b = x
                continue
            lignes.append(f'  - {{at: [{a}, {y}, {z}], set: "{s}"}}' if a == b
                          else f'  - {{from: [{a}, {y}, {z}], to: [{b}, {y}, {z}], set: "{s}"}}')
            a = b = x
    morceaux = {(x >> 4, z >> 4) for (x, y, z) in w.eau}
    tete = [f"# Eau des cavites : {len(lacs)} lacs souterrains et {len(sources)} sources ({len(w.eau)} blocs, "
            f"{len(morceaux)} morceaux de carte). Ecrit par maps/skydefender/eau_grottes.py.", "blocks:"]
    open(chemin, "w", encoding="utf-8", newline="\n").write("\n".join(tete + lignes) + "\nplace: []\n")
    return len(lignes), len(morceaux)


if __name__ == "__main__":
    w, lacs, sources = generer("--relire" in sys.argv)
    out = os.path.join(HERE, "sortie", "furniture_import_eau_grottes.yml")
    n, m = ecrire(w, lacs, sources, out)
    print(f"{out} : {n} lignes, {m} morceaux de carte (limite de l'import : 1024)")
    surf = sorted(l[2] for l in lacs)
    print("surface des lacs : min", surf[0], "mediane", surf[len(surf) // 2], "max", surf[-1])
    print("niveaux des lacs :", sorted(collections.Counter(l[0][1] // 10 * 10 for l in lacs).items()))
    print("niveaux des sources :", sorted(collections.Counter(s[0][1] // 10 * 10 for s in sources).items()))
    tailles = sorted(len(s[1]) for s in sources)
    print("blocs par source : min", tailles[0], "mediane", tailles[len(tailles) // 2], "max", tailles[-1])
    import pickle
    pickle.dump((lacs, sources, w.eau), open(os.path.join(DATA, "resultat.pkl"), "wb"))
