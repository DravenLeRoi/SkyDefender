#!/usr/bin/env python3
"""
Charge le monde genere sur un serveur Paper jetable (copie locale, port 25599, aucun plugin) pour
verifier qu'il demarre, que les biomes custom sont reconnus et que les chunks se chargent sans erreur.

    python maps/skydefender/tester_serveur.py <dossier du serveur de test>

Le dossier doit contenir server.jar, libraries/, versions/, cache/, eula.txt et server.properties.
Le monde de sortie/world y est recopie a chaque essai. Ne touche a aucun vrai serveur.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    srv = sys.argv[1]
    world = os.path.join(srv, "world")
    if os.path.isdir(world):
        shutil.rmtree(world)
    shutil.copytree(os.path.join(HERE, "sortie", "world"), world)
    p = subprocess.Popen(["java", "-Xmx3G", "-jar", "server.jar", "-nogui"], cwd=srv, stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                         errors="replace")
    lines = []
    done = threading.Event()

    def reader():
        for line in p.stdout:
            lines.append(line.rstrip())
            if "Done (" in line or "Done preparing" in line:
                done.set()
    threading.Thread(target=reader, daemon=True).start()

    def send(cmd, wait=4):
        p.stdin.write(cmd + "\n")
        p.stdin.flush()
        time.sleep(wait)

    if not done.wait(240):
        print("LE SERVEUR N'A PAS DEMARRE")
        p.kill()
    else:
        for (x0, z0, x1, z1) in ((-100, -100, 100, 100), (-420, -420, -230, -230), (230, -420, 420, -230),
                                 (-420, 230, -230, 420), (100, 100, 300, 300), (440, -60, 630, 60)):
            send(f"forceload add {x0} {z0} {x1} {z1}", 20)
        send("execute if block 0 191 22 minecraft:mud_bricks run say SOL DE LA GRANDE SALLE OK")
        send("execute if biome 250 90 -250 skydefender:foret_interdite run say BIOME FORET OK")
        send("execute if biome 165 50 238 skydefender:lac_noir run say BIOME LAC OK")
        send("execute if biome -250 120 -250 skydefender:montagnes_de_pre_au_lard run say BIOME MONTAGNES OK")
        send("execute if biome -250 90 250 skydefender:lande_des_gaunt run say BIOME LANDE OK")
        send("execute if biome 0 200 0 skydefender:chateau_de_noel run say BIOME CHATEAU OK")
        send("forceload add 0 -110 30 -80", 4)
        send("forceload add 90 -10 120 10", 4)
        send("execute if block 14 195 -60 minecraft:iron_bars run say PORTE NORD DU REMPART OK")
        send("execute if block 14 263 -96 minecraft:smooth_sandstone run say TOUR D ASTRONOMIE OK")
        send("execute if block 14 191 -75 #minecraft:planks run say PONT NORD OK")
        send("execute if block 0 199 0 minecraft:barrier run say TEST")
        # coffres, tables de loot et generateurs lus dans skydefender_map.yml
        yml = open(os.path.join(HERE, "sortie", "skydefender_map.yml"), encoding="utf-8").read().splitlines()
        sect, firsts = None, {}
        for ln in yml:
            if ln and not ln.startswith(" ") and ln.endswith(":"):
                sect = ln[:-1]
            elif sect in ("coffres", "generateurs") and ln.strip().startswith("- ["):
                v = [t.strip() for t in ln.strip()[3:-1].split(",")]
                firsts.setdefault((sect, v[4]), v)
        for (sect, name), v in list(firsts.items()):
            x, y, z = v[0], v[1], v[2]
            send(f"forceload add {x} {z}", 1)
        time.sleep(15)
        for (sect, name), v in list(firsts.items()):
            x, y, z = v[0], v[1], v[2]
            if sect == "coffres":
                send(f"execute if data block {x} {y} {z} LootTable run say COFFRE OK {name}", 0.4)
            else:
                send(f"execute if data block {x} {y} {z} SpawnData run say GENERATEUR OK {name}", 0.4)
        for tier in ("commun", "moyen", "rare", "tres_rare"):
            send(f"loot spawn 0 300 0 loot skydefender:chests/{tier}", 0.6)
        send("forceload query", 2)
        send("stop", 1)
        try:
            p.wait(90)
        except subprocess.TimeoutExpired:
            p.kill()
    out = os.path.join(HERE, "sortie", "test_serveur.log")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    bad = [ln for ln in lines if any(k in ln for k in ("ERROR", "Exception", "WARN", "rror loading", "Failed", "Unknown"))]
    print(f"{len(lines)} lignes de journal, {len(bad)} suspectes -> {out}")
    for ln in bad[:40]:
        print("  ", ln[:260])
    for ln in lines:
        if any(k in ln for k in ("OK", "Dropped", "nearest", "Could not find", "force loaded", "Done (", "nknown", "arse")):
            print("  >", ln[:200])


if __name__ == "__main__":
    main()
