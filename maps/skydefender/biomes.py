"""
Datapack des biomes custom de SkyDefender (format Minecraft 26.1.2, data pack 101.1).

Chaque biome regle l'ambiance (ciel, brouillard, eau, herbe, feuillage, particules) et les monstres
qui apparaissent. Aucun relief ni minerai n'en depend : le monde est ecrit par les scripts.
"""
from __future__ import annotations

import json
import os

from sd_common import NS

MONSTERS = {"zombie": 95, "skeleton": 100, "creeper": 100, "spider": 100, "enderman": 10, "witch": 5}
ANIMALS = {"sheep": 12, "pig": 10, "chicken": 10, "cow": 8}


def _spawn(d, n=4):
    out = []
    for k, v in d.items():
        single = k in ("witch", "enderman")
        out.append({"type": f"minecraft:{k}", "minCount": 1 if single else n, "maxCount": 1 if single else n,
                    "weight": v})
    return out


def _biome(temp, downfall, water, sky, fog=None, grass=None, foliage=None, water_fog=None, monsters=None,
           animals=None, music="minecraft:music.overworld.forest", particles=None, fog_end=None, precipitation=True,
           water_creatures=None):
    attrs = {"minecraft:visual/sky_color": sky,
             "minecraft:audio/background_music": {"default": {"max_delay": 24000, "min_delay": 12000, "sound": music}}}
    if fog:
        attrs["minecraft:visual/fog_color"] = fog
    if water_fog:
        attrs["minecraft:visual/water_fog_color"] = water_fog
    if particles:
        attrs["minecraft:visual/ambient_particles"] = [{"particle": {"type": p}, "probability": pr} for p, pr in particles]
    if fog_end:
        attrs["minecraft:visual/fog_end_distance"] = {"argument": fog_end, "modifier": "multiply"}
    effects = {"water_color": water}
    if grass:
        effects["grass_color"] = grass
    if foliage:
        effects["foliage_color"] = foliage
        effects["dry_foliage_color"] = "#6b4a2e"
    return {
        "attributes": attrs,
        "carvers": [],
        "downfall": downfall,
        "effects": effects,
        "features": [],
        "has_precipitation": precipitation,
        "spawn_costs": {},
        "spawners": {
            "ambient": [{"type": "minecraft:bat", "minCount": 8, "maxCount": 8, "weight": 10}],
            "axolotls": [],
            "creature": _spawn(animals or {}),
            "misc": [],
            "monster": _spawn(monsters if monsters is not None else MONSTERS),
            "underground_water_creature": [],
            "water_ambient": _spawn(water_creatures or {}, 3),
            "water_creature": [],
        },
        "temperature": temp,
    }


DEFS = {
    "parc_de_poudlard": _biome(0.7, 0.6, "#3f76e4", "#7ba9ff", grass="#79b34c", foliage="#5f9e3a", animals=ANIMALS,
                               music="minecraft:music.overworld.meadow"),
    "montagnes_de_pre_au_lard": _biome(-0.4, 0.6, "#3d57d6", "#a9c3ea", fog="#dfe8f4", grass="#8fae88",
                                       foliage="#5e8a63", monsters={**MONSTERS, "stray": 60},
                                       animals={"sheep": 8, "rabbit": 8},
                                       music="minecraft:music.overworld.snowy_slopes",
                                       particles=[("minecraft:snowflake", 0.004)]),
    "foret_interdite": _biome(0.6, 0.8, "#2f4a52", "#4c5d6e", fog="#27332d", grass="#3f5b36", foliage="#2e4a2b",
                              monsters={**MONSTERS, "spider": 260, "cave_spider": 40}, animals={"wolf": 6, "fox": 4},
                              music="minecraft:music.overworld.old_growth_taiga",
                              particles=[("minecraft:white_ash", 0.006)], fog_end=0.55),
    "lac_noir": _biome(0.5, 0.9, "#0a1620", "#5a6b7c", fog="#3a4650", water_fog="#03080c", grass="#4d6a45",
                       foliage="#3f5c3a", monsters={**MONSTERS, "drowned": 120},
                       music="minecraft:music.overworld.swamp", water_creatures={"cod": 10, "salmon": 6}),
    "marais_du_lac": _biome(0.7, 0.9, "#2a3d33", "#6c7c7a", fog="#55635a", water_fog="#161d14", grass="#5b6f3c",
                            foliage="#566a35", monsters={**MONSTERS, "slime": 100, "witch": 20, "drowned": 40},
                            animals={"frog": 10}, music="minecraft:music.overworld.swamp", fog_end=0.7),
    "lande_des_gaunt": _biome(0.5, 0.4, "#48607a", "#8c9bab", fog="#a7afb5", grass="#7c8a52", foliage="#7a7f4a",
                              monsters={**MONSTERS, "zombie": 160, "skeleton": 140},
                              animals={"sheep": 10, "rabbit": 6}, music="minecraft:music.overworld.stony_peaks",
                              fog_end=0.8),
    "chateau_de_noel": _biome(0.5, 0.5, "#3f76e4", "#8fb6ff", grass="#8fb58f", foliage="#5a8f5f", monsters={},
                              music="minecraft:music.overworld.frozen_peaks",
                              particles=[("minecraft:snowflake", 0.01)]),
    "profondeurs": _biome(0.5, 0.4, "#24323f", "#4c5d6e", fog="#0c0f12", music="minecraft:music.overworld.deep_dark"),
}


def write(folder, log=print):
    base = os.path.join(folder, "skydefender")
    bio = os.path.join(base, "data", NS, "worldgen", "biome")
    os.makedirs(bio, exist_ok=True)
    with open(os.path.join(base, "pack.mcmeta"), "w", encoding="utf-8") as f:
        json.dump({"pack": {"description": "SkyDefender : biomes de la carte", "min_format": [101, 1],
                            "max_format": [101, 1]}}, f, indent=2)
    for name, d in DEFS.items():
        with open(os.path.join(bio, name + ".json"), "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2)
    log(f"datapack : {len(DEFS)} biomes -> {base}")
