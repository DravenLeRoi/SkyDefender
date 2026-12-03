#!/usr/bin/env python3
"""
Genere la map SkyDefender complete.

    python maps/skydefender/generer.py            # tout : monde, datapack, fichiers du plugin, apercus
    python maps/skydefender/generer.py --apercus  # seulement les apercus (pas d'ecriture du monde)

Ecrit dans maps/skydefender/sortie/ :
    world/dimensions/minecraft/overworld/region/   le monde (a copier dans le dossier `world` du serveur)
    world/dimensions/minecraft/overworld/entities/ tableaux, cadres et porte-armures du chateau
    world/datapacks/skydefender/                   biomes custom
    skydefender_map.yml                            positions pour le plugin (spawns, drapeau, ile, structures)
    minerais_sites.csv                             sites ou le plugin peut poser les minerais
et les apercus dans maps/skydefender/apercus/.
"""
from __future__ import annotations

import math
import os
import sys
import time

import numpy as np

from sd_common import (APERCUS, BIOMES, BORDERS, B_CHATEAU, HALF, OUT, SIZE, WATER_Y, World, check_world,
                       render_oblique, render_plan, rnd, write_entities, write_world)
import biomes
import batir
import carte_maraudeur
import chateau
import decor
import structures
import terrain
import vegetation
from plan import SITES

T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:5.0f} s] {msg}", flush=True)


# ---------------------------------------------------------------------- points d'apparition
def spawn_points(w, radius, count=72):
    """Points surs repartis sur le cercle : sol plein, sec, plat, ciel degage, hors structures."""
    G, h = w.G, w.height.astype(np.int32)
    names = w.sch.names
    ground_ok = np.zeros(len(names), bool)
    for i, n in enumerate(names):
        b = n.split(":", 1)[-1].split("[", 1)[0]
        if b in ("grass_block", "dirt", "coarse_dirt", "podzol", "moss_block", "mud", "stone", "andesite",
                 "cobblestone", "snow_block", "rooted_dirt", "granite", "diorite", "mossy_cobblestone"):
            ground_ok[i] = True
    passable = np.zeros(len(names), bool)
    for i, n in enumerate(names):
        b = n.split(":", 1)[-1].split("[", 1)[0]
        if b in ("air", "short_grass", "fern", "dandelion", "poppy", "oxeye_daisy", "cornflower", "azure_bluet",
                 "allium", "blue_orchid", "dead_bush", "brown_mushroom", "tall_grass", "large_fern"):
            passable[i] = True
    zz, xx = np.indices((SIZE, SIZE))
    top = G[h, zz, xx]
    ok = ground_ok[top] & (h >= WATER_Y) & ~w.reserved & ~w.cave_open & (w.fields["slope"] < 1.6)
    ok &= passable[G[h + 1, zz, xx]] & passable[G[h + 2, zz, xx]]
    clear = np.ones((SIZE, SIZE), bool)          # rien au-dessus jusqu'a l'ile (pas sous un arbre)
    for y in range(int(h.min()) + 3, 141):
        clear &= (G[y] == 0) | (y <= h + 2)
    ok &= clear
    # a l'ecart de l'eau et des trous : toute la case 3 x 3 doit etre bonne
    ok3 = ok.copy()
    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            ok3 &= np.roll(np.roll(ok, dz, 0), dx, 1)
    pts = []
    for i in range(count):
        a = 2 * math.pi * i / count
        cx, cz = radius * math.cos(a), radius * math.sin(a)
        best = None
        for rad in range(0, 46):
            z0, z1 = int(cz) - rad + HALF, int(cz) + rad + HALF + 1
            x0, x1 = int(cx) - rad + HALF, int(cx) + rad + HALF + 1
            sub = ok3[z0:z1, x0:x1]
            if sub.any():
                zs, xs = np.nonzero(sub)
                d = (xs + x0 - HALF - cx) ** 2 + (zs + z0 - HALF - cz) ** 2
                # reste pres du cercle : pas plus de 8 blocs vers l'exterieur de la bordure
                rr = np.hypot(xs + x0 - HALF, zs + z0 - HALF)
                d = np.where(rr > radius + 8, 1e9, d)
                k = int(np.argmin(d))
                if d[k] < 1e9:
                    best = (int(xs[k]) + x0 - HALF, int(zs[k]) + z0 - HALF)
                    break
        if best and not any(best == (q[0], q[2]) for q in pts):      # deux angles peuvent mener au meme point
            x, z = best
            pts.append((x, w.h(x, z) + 1, z, round(math.hypot(x - cx, z - cz), 1)))
    return pts


# ---------------------------------------------------------------------- sites de minerais
def ore_sites(w, path):
    """Sites ou le plugin peut faire pousser une veine : paroi de grotte (expose) ou roche pleine."""
    G = w.G
    names = w.sch.names
    rock = np.zeros(len(names), bool)
    for i, n in enumerate(names):
        if n.split(":", 1)[-1] in ("stone", "deepslate", "andesite", "granite", "diorite", "tuff"):
            rock[i] = True
    r = w.fields["r"]
    inside = r < 505
    hmax = w.height.astype(np.int32) - 5
    out = []
    counts = {}
    for y in range(4, 110):
        layer = G[y]
        R = rock[layer] & inside & (y <= hmax)
        if not R.any():
            continue
        air = (G[y] == 0)
        near = np.zeros_like(R)
        near[1:] |= air[:-1]
        near[:-1] |= air[1:]
        near[:, 1:] |= air[:, :-1]
        near[:, :-1] |= air[:, 1:]
        near |= (G[y + 1] == 0) | (G[y - 1] == 0)
        u = rnd(w.X.astype(np.int64), y, w.Z.astype(np.int64), 900)
        wall = R & near & (u < 0.03)
        buried = R & ~near & (u > 0.9992)
        couche = "profond" if y <= 18 else ("milieu" if y <= 44 else "haut")
        for mask, exp in ((wall, 1), (buried, 0)):
            zs, xs = np.nonzero(mask)
            for z, x in zip(zs, xs):
                out.append((int(x) - HALF, y, int(z) - HALF, couche, exp))
            counts[(couche, exp)] = counts.get((couche, exp), 0) + len(zs)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# x,y,z,couche,expose  (couche : haut = charbon/fer, milieu = or/lapis/redstone, "
                "profond = diamant ; expose = 1 si le bloc touche une grotte)\n")
        for row in out:
            f.write(",".join(str(v) for v in row) + "\n")
    log(f"sites de minerais : {len(out)} ({counts})")
    return len(out)


# ---------------------------------------------------------------------- fichier du plugin
def write_yml(w, path, spawns, built=()):
    P = chateau.POSITIONS
    lines = ["# Positions de la map SkyDefender, ecrites par maps/skydefender/generer.py (ne pas modifier a la main).",
             "# x vers l'est, z vers le sud. Bordure CIRCULAIRE centree sur `center`.", "",
             "version: " + str(int(time.time())), "world: world", "",
             "# Section lue directement par le plugin ; floo, island-radius et world restent dans son config.yml", "map:",
             f"  island-min-y: {P['island-min-y']}"]
    for k in ("lobby", "center", "defender-spawn", "flag", "campfire-base", "campfire-arrival"):
        d = P[k]
        lines.append(f"  {k}: {{" + ", ".join(f"{a}: {b}" for a, b in d.items()) + "}")
    x0, y0, z0, x1, y1, z1 = w.island_box
    lines += ["", "# Emprise de l'ile des defenseurs (ile agrandie et les trois iles nues comprises)",
              f"island: {{min: [{x0}, {y0}, {z0}], max: [{x1}, {y1}, {z1}]}}", "",
              "# Chateau : `portes` = les quatre bords de l'ile principale (plus de rempart : le plugin en tire le",
              "# centre du chateau), `ilots` = les trois iles nues (sans pont) et le terrain de Quidditch",
              "chateau:",
              "  portes: {" + ", ".join(f"{k}: [{v[0]}, {chateau.SOL + 1}, {v[1]}]" for k, v in w.gates.items() if v) + "}",
              "  ilots: {" + ", ".join(f"{k}: [{v[0]}, {chateau.SOL + 1}, {v[1]}]" for k, v in chateau.ILOTS.items())
              + ", quidditch: [-49, 192, 3]}",
              "  zones: {" + ", ".join(f"\"{k}\": [{v[0]}, {v[1]}, {v[2]}]" for k, v in w.chateau_sites.items()) + "}", "",
              "# Rayons de bordure proposes ; les attaquants apparaissent sur les points de `spawns` du rayon choisi",
              f"borders: [{', '.join(str(b) for b in BORDERS)}]", "ground-y-min: 0", f"water-y: {WATER_Y}", "",
              "# Points d'apparition valides (sol plein et sec, ciel degage, hors structures) : [x, y, z]",
              "spawns:"]
    for b, pts in spawns.items():
        lines.append(f"  {b}:")
        for (x, y, z, d) in pts:
            lines.append(f"    - [{x + 0.5}, {y}, {z + 0.5}]")
    lines += ["", "# Structures fixes. `repere` : le point visible de loin (fumee, tour, mat...), utile pour la carte.",
              "structures:"]
    for name, s in SITES.items():
        x, z = s["pos"]
        if max(abs(x), abs(z)) >= HALF:
            continue
        rp = w.reperes.get(name)
        extra = f", repere: [{rp[0]}, {rp[1]}, {rp[2]}], repere-nom: \"{rp[3]}\"" if rp else ""
        n = sum(1 for k in w.coffres if k[4] == name)
        lines.append(f"  {name}: {{x: {x}, y: {w.h(x, z) + 1}, z: {z}, quadrant: {s['quadrant']}, taille: {s['taille']}, "
                     f"construite: {'true' if name in built else 'false'}, coffres: {n}{extra}}}")
    lines += ["", "# Coffres a table de loot (skydefender:chests/<rarete>), tires a la premiere ouverture : [x, y, z, rarete, structure]",
              "coffres:"]
    for (x, y, z, tier, name) in w.coffres:
        lines.append(f"  - [{x}, {y}, {z}, {tier}, {name}]")
    lines += ["", "# Generateurs de monstres : [x, y, z, monstre, structure]", "generateurs:"]
    for (x, y, z, mob, name) in w.generateurs:
        lines.append(f"  - [{x}, {y}, {z}, {mob}, {name}]")
    lines += ["", "# Postes utiles : [x, y, z, type, structure]", "postes:"]
    for (x, y, z, kind, name) in w.postes:
        lines.append(f"  - [{x}, {y}, {z}, {kind}, {name}]")
    lines += ["", "biomes:"] + [f"  - {b}" for b in BIOMES[:7]]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


# ---------------------------------------------------------------------- noms de blocs
def unknown_blocks(w):
    """Noms de blocs de la palette absents du jeu (faute de frappe = bloc remplace par de l'air)."""
    import re
    import zipfile
    jar = os.path.join(r"C:\Jeux\MC Servers\Dev 26.1.2", "versions", "26.1.2", "server-26.1.2.jar")
    try:
        with zipfile.ZipFile(jar) as z:
            known = {m.group(1) for n in z.namelist()
                     if (m := re.match(r"data/minecraft/loot_table/blocks/(.+)\.json", n))}
    except OSError:
        return []
    known |= {"bedrock", "air", "cave_air", "void_air", "water", "lava", "barrier", "light", "structure_void", "bubble_column",
              "spawner", "budding_amethyst", "reinforced_deepslate", "infested_stone", "piston_head", "moving_piston",
              "end_portal_frame", "frosted_ice", "fire", "soul_fire", "kelp_plant", "tall_seagrass"}
    names = {n.split(":", 1)[-1].split("[", 1)[0] for n in w.sch.names}
    # les variantes murales (bannieres, panneaux, torches, coraux) partagent la table de loot du bloc pose au sol
    return sorted(n for n in names - known if "_wall_" not in n and not n.startswith("wall_"))


# ---------------------------------------------------------------------- biomes en 3D
def make_biome3d(w):
    b2 = w.biome2d
    r2 = np.hypot((np.arange(SIZE // 4) * 4 + 2 - HALF)[None, :], (np.arange(SIZE // 4) * 4 + 2 - HALF)[:, None])
    castle = r2 < 140

    def f(cx, sy, cz):
        zi, xi = (cz * 16 + HALF) // 4, (cx * 16 + HALF) // 4
        cells = np.broadcast_to(b2[zi:zi + 4, xi:xi + 4], (4, 4, 4)).copy()
        if sy >= 8:
            c = castle[zi:zi + 4, xi:xi + 4]
            if c.any():
                for by in range(4):
                    if sy * 16 + by * 4 >= 136:
                        cells[by][c] = B_CHATEAU
        return cells
    return f


def main():
    only_preview = "--apercus" in sys.argv
    w = World()
    if "--depuis-cache" in sys.argv and w.load_cache("monde"):
        log("terrain repris du cache")
    else:
        terrain.heightmap(w, log)
        terrain.strata(w, log)
        terrain.caves(w, log)
        decor.scatter(w, log)
        vegetation.trees(w, log)
        decor.reeds(w, log)
        vegetation.plants(w, log)
        decor.webs(w, log)
        vegetation.fix_leaves(w, log)
        decor.connect(w, log)
        if "--cache" in sys.argv:
            w.save_cache("monde")
            log("terrain mis en cache")
    built = structures.build_all(w, log)
    # chateau : celui de l'utilisateur, puis base elargie, trois iles nues, filons et decors magiques
    CASTLE = (-150, 141, -150, 150, 319, 150)
    chateau.place(w, log)
    base, _ = check_world(w, lambda *a: None, box=CASTLE)
    chateau.agrandir(w, log)
    chateau.magie(w, log)
    vegetation.fix_leaves(w, log, y0=60, y1=312)
    decor.connect(w, log)
    decor.fondre(w, log)
    unknown = unknown_blocks(w)
    if unknown:
        log(f"BLOCS INCONNUS : {unknown}")
    log("controle du monde")
    rep, _ = check_world(w, log)
    rep["blocs inconnus"] = len(unknown)
    after, _ = check_world(w, log, box=CASTLE, label="chateau")
    log(f"  chateau d'origine (avant les ajouts) : {base}")
    for k, v in after.items():                      # seuls les defauts AJOUTES comptent
        rep["chateau - " + k] = max(0, v - base[k])
    spawns = {b: spawn_points(w, b - 20) for b in BORDERS}
    for b, pts in spawns.items():
        far = max(p[3] for p in pts) if pts else 0
        log(f"spawns bordure {b} : {len(pts)} points, decalage max {far} blocs")
    marks = {k: v["pos"] for k, v in SITES.items()}
    render_plan(w, os.path.join(APERCUS, "plan.png"), scale=1, marks=marks, y_max=140)
    render_plan(w, os.path.join(APERCUS, "plan_avec_ile.png"), scale=1)
    render_oblique(w, os.path.join(APERCUS, "vue_sud.png"), angle=0, scale=1, box=(-540, -540, 540, 540), y_min=30)
    render_oblique(w, os.path.join(APERCUS, "vue_est.png"), angle=1, scale=1, box=(-540, -540, 540, 540), y_min=30)
    log("apercus ecrits")
    if "--carte" in sys.argv or not only_preview:
        carte_maraudeur.dessiner(w, log)
    if only_preview:
        return 0

    os.makedirs(OUT, exist_ok=True)
    ore_sites(w, os.path.join(OUT, "minerais_sites.csv"))
    write_yml(w, os.path.join(OUT, "skydefender_map.yml"), spawns, built)
    world_dir = os.path.join(OUT, "world")
    dim = os.path.join(world_dir, "dimensions", "minecraft", "overworld")
    write_world(w, os.path.join(dim, "region"), make_biome3d(w), margin=12, log=log)
    write_entities(w, os.path.join(dim, "entities"), log)
    biomes.write(os.path.join(world_dir, "datapacks"), log)
    batir.write_loot(os.path.join(world_dir, "datapacks", "skydefender"), log)
    log("termine")
    return 0 if all(v == 0 for v in rep.values()) else 2


if __name__ == "__main__":
    sys.exit(main())
