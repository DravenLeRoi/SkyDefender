"""
Boite a outils des structures de SkyDefender : un `Chantier` ecrit dans le monde autour d'une origine
(x vers l'est, y vers le haut, z vers le sud), avec murs, toits, portes, coffres a table de loot,
generateurs de monstres, et tient la liste des coffres / generateurs / reperes pour le plugin.

Les barrieres, murets, vitres et barreaux sont poses sans proprietes : `decor.connect` les raccorde.
Les feuilles posees sans proprietes recoivent leur etat dans `vegetation.fix_leaves`.
"""
from __future__ import annotations

import json
import math
import os
import random
import zlib

import numpy as np

import nbt
from sd_common import HALF, HEIGHT, NS, SIZE, WATER_Y

FACINGS = ("north", "east", "south", "west")
VEC = {"north": (0, -1), "south": (0, 1), "west": (-1, 0), "east": (1, 0)}
OPP = {"north": "south", "south": "north", "west": "east", "east": "west"}
LEFT = {"north": "west", "west": "south", "south": "east", "east": "north"}
RIGHT = {v: k for k, v in LEFT.items()}

TIERS = ("commun", "moyen", "rare", "tres_rare")


def registre(w):
    if not hasattr(w, "coffres"):
        w.coffres, w.generateurs, w.reperes, w.postes = [], [], {}, []
    return w


class Chantier:
    def __init__(self, w, name, ox, oy, oz, seed=0):
        registre(w)
        self.w, self.G, self.name = w, w.G, name
        self.ox, self.oy, self.oz = int(ox), int(oy), int(oz)
        key = zlib.crc32(f"{name}/{seed}".encode())
        self.rng = random.Random(key)
        self.nrng = np.random.default_rng(key)

    # ------------------------------------------------------------ acces
    def pid(self, name):
        return self.w.pid(name)

    def _ok(self, x, y, z):
        return 0 <= z + self.oz + HALF < SIZE and 0 <= x + self.ox + HALF < SIZE and 0 <= y + self.oy < HEIGHT

    def set(self, x, y, z, name, only_air=False):
        if not self._ok(x, y, z):
            return
        zi, xi, yy = z + self.oz + HALF, x + self.ox + HALF, y + self.oy
        if only_air and self.G[yy, zi, xi] != 0:
            return
        if isinstance(name, (list, tuple)):
            name = self.pick(name)
        self.G[yy, zi, xi] = self.pid(name)
        self.w.sch.block_entities.pop((x + self.ox, yy, z + self.oz), None)

    def pick(self, mat):
        """Un materiau d'une liste, ponderee ou non : ["a", "b"] ou [("a", 3), ("b", 1)]."""
        if isinstance(mat, str):
            return mat
        if isinstance(mat[0], str):
            return self.rng.choice(mat)
        tot = sum(m[1] for m in mat)
        u = self.rng.random() * tot
        for name, wgt in mat:
            u -= wgt
            if u <= 0:
                return name
        return mat[-1][0]

    def get(self, x, y, z):
        if not self._ok(x, y, z):
            return "minecraft:air"
        return self.w.sch.names[self.G[y + self.oy, z + self.oz + HALF, x + self.ox + HALF]]

    def is_air(self, x, y, z):
        return self.get(x, y, z) == "minecraft:air"

    def ground(self, x, z):
        """y relatif du sol du terrain (dernier bloc plein d'origine) de la colonne."""
        return int(self.w.height[z + self.oz + HALF, x + self.ox + HALF]) - self.oy

    def world(self, x, y, z):
        return (x + self.ox, y + self.oy, z + self.oz)

    # ------------------------------------------------------------ volumes
    def _slice(self, x0, y0, z0, x1, y1, z1):
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        z0, z1 = sorted((z0, z1))
        xa, xb = max(0, x0 + self.ox + HALF), min(SIZE, x1 + self.ox + HALF + 1)
        za, zb = max(0, z0 + self.oz + HALF), min(SIZE, z1 + self.oz + HALF + 1)
        ya, yb = max(0, y0 + self.oy), min(HEIGHT, y1 + self.oy + 1)
        return self.G[ya:yb, za:zb, xa:xb]

    def _paint(self, sub, mat, mask=None):
        if sub.size == 0:
            return
        if isinstance(mat, (list, tuple)):
            names = [m if isinstance(m, str) else m[0] for m in mat]
            weights = np.array([1.0 if isinstance(m, str) else m[1] for m in mat], float)
            ids = np.array([self.pid(n) for n in names], np.uint16)
            val = ids[self.nrng.choice(len(ids), size=sub.shape, p=weights / weights.sum())]
        else:
            val = np.full(sub.shape, self.pid(mat), np.uint16)
        if mask is None:
            sub[...] = val
        else:
            sub[mask] = val[mask]

    def box(self, x0, y0, z0, x1, y1, z1, mat, hollow=False, only_air=False):
        sub = self._slice(x0, y0, z0, x1, y1, z1)
        mask = None
        if hollow:
            mask = np.ones(sub.shape, bool)
            mask[1:-1, 1:-1, 1:-1] = False
        if only_air:
            mask = (sub == 0) if mask is None else (mask & (sub == 0))
        self._paint(sub, mat, mask)

    def clear(self, x0, y0, z0, x1, y1, z1):
        self._slice(x0, y0, z0, x1, y1, z1)[...] = 0

    def walls(self, x0, y0, z0, x1, y1, z1, mat):
        """Quatre murs (sans sol ni plafond)."""
        self.box(x0, y0, z0, x1, y1, z0, mat)
        self.box(x0, y0, z1, x1, y1, z1, mat)
        self.box(x0, y0, z0, x0, y1, z1, mat)
        self.box(x1, y0, z0, x1, y1, z1, mat)

    def replace(self, x0, y0, z0, x1, y1, z1, old, mat):
        sub = self._slice(x0, y0, z0, x1, y1, z1)
        olds = [self.pid(o) for o in ([old] if isinstance(old, str) else old)]
        self._paint(sub, mat, np.isin(sub, olds))

    def disc(self, cx, y, cz, r, mat, hollow=0.0, only_air=False):
        ri = int(math.ceil(r))
        for dx in range(-ri, ri + 1):
            for dz in range(-ri, ri + 1):
                d = math.hypot(dx, dz)
                if d <= r + 0.3 and d >= hollow:
                    self.set(cx + dx, y, cz + dz, mat, only_air)

    def cylinder(self, cx, cz, y0, y1, r, mat, hollow=0.0):
        for y in range(y0, y1 + 1):
            self.disc(cx, y, cz, r, mat, hollow)

    def sphere(self, cx, cy, cz, rx, ry, rz, mat, hollow=0.0, only_air=False, top_only=False):
        for dx in range(-int(rx) - 1, int(rx) + 2):
            for dy in range(0 if top_only else -int(ry) - 1, int(ry) + 2):
                for dz in range(-int(rz) - 1, int(rz) + 2):
                    d = (dx / rx) ** 2 + (dy / ry) ** 2 + (dz / rz) ** 2
                    if d <= 1.0 and d >= hollow:
                        self.set(cx + dx, cy + dy, cz + dz, mat, only_air)

    def line(self, p0, p1, mat, r=0.0):
        n = max(1, int(max(abs(p1[i] - p0[i]) for i in range(3)) * 1.5))
        for i in range(n + 1):
            t = i / n
            x, y, z = (p0[k] + (p1[k] - p0[k]) * t for k in range(3))
            if r <= 0.6:
                self.set(round(x), round(y), round(z), mat)
            else:
                ri = int(math.ceil(r))
                for dx in range(-ri, ri + 1):
                    for dy in range(-ri, ri + 1):
                        for dz in range(-ri, ri + 1):
                            if dx * dx + dy * dy + dz * dz <= r * r:
                                self.set(round(x) + dx, round(y) + dy, round(z) + dz, mat)

    def foundation(self, x0, z0, x1, z1, y, mat, depth=12):
        """Remplit sous y jusqu'au terrain (ou `depth` blocs) pour qu'une batisse ne flotte pas."""
        for x in range(min(x0, x1), max(x0, x1) + 1):
            for z in range(min(z0, z1), max(z0, z1) + 1):
                for yy in range(y, y - depth, -1):
                    cur = self.get(x, yy, z).split(":")[-1].split("[")[0]
                    if cur not in ("air", "water", "short_grass", "fern", "tall_grass", "large_fern", "snow",
                                   "seagrass", "tall_seagrass", "kelp", "kelp_plant", "lily_pad", "sugar_cane",
                                   "dead_bush", "allium", "poppy", "dandelion", "cobweb", "moss_carpet") \
                            and not cur.endswith("_leaves"):
                        break
                    self.set(x, yy, z, mat)

    def level(self, x0, z0, x1, z1, y, top="grass_block", fill="dirt", height=14):
        """Aplanit l'emprise : degage au-dessus de y, comble en dessous."""
        self.clear(x0, y + 1, z0, x1, y + height, z1)
        self.foundation(x0, z0, x1, z1, y, fill)
        if top:
            self.box(x0, y, z0, x1, y, z1, top)
        zi0, xi0 = min(z0, z1) + self.oz + HALF, min(x0, x1) + self.ox + HALF
        self.w.height[zi0:zi0 + abs(z1 - z0) + 1, xi0:xi0 + abs(x1 - x0) + 1] = y + self.oy

    # ------------------------------------------------------------ pieces de batiment
    def stairs(self, x, y, z, mat, facing, half="bottom", only_air=False):
        self.set(x, y, z, f"{mat}_stairs[facing={facing},half={half}]", only_air)

    def slab(self, x, y, z, mat, kind="bottom", only_air=False):
        self.set(x, y, z, f"{mat}_slab[type={kind}]", only_air)

    def door(self, x, y, z, facing, mat="spruce", open_=False):
        o = "true" if open_ else "false"
        self.set(x, y, z, f"{mat}_door[facing={facing},half=lower,hinge=left,open={o}]")
        self.set(x, y + 1, z, f"{mat}_door[facing={facing},half=upper,hinge=left,open={o}]")

    def gable_roof(self, x0, z0, x1, z1, y, mat, axis="x", overhang=1, fill=None, snow=False, block=None):
        """Toit a deux pans dont le faitage suit `axis`. (x0..x1, z0..z1) = emprise des murs, y = 1er rang."""
        block = block or f"{mat}_planks"
        if axis == "x":
            lo, hi = z0 - overhang, z1 + overhang
            a0, a1 = x0 - overhang, x1 + overhang
        else:
            lo, hi = x0 - overhang, x1 + overhang
            a0, a1 = z0 - overhang, z1 + overhang
        k = 0
        top_y = y
        while lo + k <= hi - k:
            yy = y + k
            for a in range(a0, a1 + 1):
                if lo + k == hi - k:
                    p = (a, yy, lo + k) if axis == "x" else (lo + k, yy, a)
                    self.slab(*p, mat)
                    top_y = yy
                else:
                    for side, facing in ((lo + k, "south" if axis == "x" else "east"),
                                         (hi - k, "north" if axis == "x" else "west")):
                        p = (a, yy, side) if axis == "x" else (side, yy, a)
                        self.stairs(*p, mat, facing)
                        if snow:
                            self.set(p[0], p[1] + 1, p[2], "snow[layers=1]", only_air=True)
                    top_y = yy
            # pignons
            if fill and lo + k + 1 <= hi - k - 1:
                for a in ((x0, x1) if axis == "x" else (z0, z1)):
                    for c in range(lo + k + 1, hi - k):
                        p = (a, yy, c) if axis == "x" else (c, yy, a)
                        self.set(*p, fill)
            k += 1
        return top_y

    def cone_roof(self, cx, cz, y, r, mat, steep=1.0, tip=None):
        """Toit conique en blocs (tours rondes)."""
        k = 0
        rr = float(r)
        while rr > 0.4:
            self.disc(cx, y + k, cz, rr, mat)
            k += 1
            rr -= 1.0 / steep
        if tip:
            self.set(cx, y + k, cz, tip)
        return y + k

    def window(self, x, y, z, mat="glass_pane", h=1):
        for k in range(h):
            self.set(x, y + k, z, mat)

    # ------------------------------------------------------------ block entities
    def be(self, x, y, z, bid, data=None):
        self.w.sch.block_entities[self.world(x, y, z)] = (bid, dict(data or {}))

    def chest(self, x, y, z, facing="north", tier="commun", waterlogged=False, block="chest"):
        wl = ",waterlogged=true" if waterlogged else ""
        if block == "barrel":
            self.set(x, y, z, f"barrel[facing={facing},open=false]")
            bid = "minecraft:barrel"
        else:
            self.set(x, y, z, f"chest[facing={facing},type=single{wl}]")
            bid = "minecraft:chest"
        self.be(x, y, z, bid, {"LootTable": nbt.string(f"{NS}:chests/{tier}")})
        self.w.coffres.append((*self.world(x, y, z), tier, self.name))

    def spawner(self, x, y, z, mob, count=3, max_delay=500):
        self.set(x, y, z, "spawner")
        ent = nbt.compound({"entity": nbt.compound({"id": nbt.string(f"minecraft:{mob}")})})
        self.be(x, y, z, "minecraft:mob_spawner", {
            "SpawnData": ent, "Delay": nbt.short(60), "MinSpawnDelay": nbt.short(160),
            "MaxSpawnDelay": nbt.short(max_delay), "SpawnCount": nbt.short(count),
            "MaxNearbyEntities": nbt.short(8), "RequiredPlayerRange": nbt.short(18), "SpawnRange": nbt.short(5)})
        self.w.generateurs.append((*self.world(x, y, z), mob, self.name))

    def station(self, x, y, z, state, kind=None):
        """Poste utile (enclume, alambic, table d'enchantement...) : pose + block entity si besoin + liste."""
        self.set(x, y, z, state)
        base = state.split("[")[0]
        bes = {"furnace": "minecraft:furnace", "blast_furnace": "minecraft:blast_furnace", "smoker": "minecraft:smoker",
               "brewing_stand": "minecraft:brewing_stand", "enchanting_table": "minecraft:enchanting_table",
               "lectern": "minecraft:lectern", "campfire": "minecraft:campfire", "soul_campfire": "minecraft:campfire",
               "bell": "minecraft:bell"}
        if base in bes:
            self.be(x, y, z, bes[base])
        if kind:
            self.w.postes.append((*self.world(x, y, z), kind, self.name))

    def smoke(self, x, y, z, soul=False):
        """Colonne de fumee visible de loin : feu de camp allume sur une botte de foin."""
        self.set(x, y - 1, z, "hay_block[axis=y]")
        self.station(x, y, z, f"{'soul_' if soul else ''}campfire[facing=north,lit=true,signal_fire=true]")

    def landmark(self, x, y, z, what):
        self.w.reperes[self.name] = (*self.world(x, y, z), what)

    def reserve(self, x0, z0, x1, z1):
        zi0, xi0 = min(z0, z1) + self.oz + HALF, min(x0, x1) + self.ox + HALF
        self.w.reserved[max(0, zi0):zi0 + abs(z1 - z0) + 1, max(0, xi0):xi0 + abs(x1 - x0) + 1] = True


# ====================================================================== tables de loot
def _item(name, weight, lo=1, hi=1, funcs=None):
    e = {"type": "minecraft:item", "name": f"minecraft:{name}", "weight": weight}
    f = list(funcs or [])
    if hi > 1:
        f.insert(0, {"function": "minecraft:set_count", "add": False,
                     "count": {"type": "minecraft:uniform", "min": float(lo), "max": float(hi)}})
    if f:
        e["functions"] = f
    return e


def _ench(lo=None, hi=None):
    if lo is None:
        return [{"function": "minecraft:enchant_randomly", "options": "#minecraft:on_random_loot"}]
    return [{"function": "minecraft:enchant_with_levels", "options": "#minecraft:on_random_loot",
             "levels": {"type": "minecraft:uniform", "min": float(lo), "max": float(hi)}}]


def _potion(pid):
    return [{"function": "minecraft:set_potion", "id": f"minecraft:{pid}"}]


def _pool(lo, hi, entries):
    return {"bonus_rolls": 0.0, "rolls": {"type": "minecraft:uniform", "min": float(lo), "max": float(hi)},
            "entries": entries}


LOOT = {
    # nourriture, outils en fer, fleches, bois
    "commun": [
        _pool(3, 5, [_item("bread", 20, 2, 5), _item("cooked_beef", 12, 1, 3), _item("cooked_chicken", 12, 1, 4),
                     _item("apple", 14, 1, 4), _item("baked_potato", 12, 2, 5), _item("pumpkin_pie", 8, 1, 2),
                     _item("cookie", 8, 3, 8)]),
        _pool(2, 4, [_item("arrow", 20, 4, 12), _item("oak_log", 16, 4, 12), _item("coal", 16, 2, 6),
                     _item("iron_ingot", 12, 1, 3), _item("stick", 10, 2, 6), _item("string", 10, 1, 4),
                     _item("torch", 14, 4, 10), _item("iron_pickaxe", 5), _item("iron_axe", 5), _item("iron_shovel", 4),
                     _item("shield", 3), _item("bow", 4), _item("leather_chestplate", 4), _item("leather_boots", 4),
                     _item("experience_bottle", 6, 1, 2), _item("water_bucket", 4)]),
    ],
    # armure de fer, livres enchantes, fioles d'XP (pas de potions : pas de Nether)
    "moyen": [
        _pool(2, 3, [_item("iron_helmet", 10), _item("iron_chestplate", 8), _item("iron_leggings", 8),
                     _item("iron_boots", 10), _item("iron_sword", 10), _item("bow", 8, funcs=_ench()),
                     _item("crossbow", 6), _item("shield", 8), _item("iron_pickaxe", 8, funcs=_ench()),
                     _item("book", 14, funcs=_ench())]),
        _pool(3, 5, [_item("experience_bottle", 20, 2, 5), _item("iron_ingot", 16, 2, 6), _item("gold_ingot", 12, 2, 5),
                     _item("arrow", 16, 8, 20), _item("cooked_beef", 12, 2, 5), _item("golden_carrot", 8, 2, 5),
                     _item("lapis_lazuli", 12, 3, 8), _item("redstone", 6, 3, 8), _item("ender_pearl", 5),
                     _item("obsidian", 5, 1, 3), _item("spectral_arrow", 6, 4, 10)]),
    ],
    # diamants, perles, pommes dorees, livres
    "rare": [
        _pool(2, 3, [_item("diamond", 16, 1, 4), _item("iron_chestplate", 8, funcs=_ench(10, 20)),
                     _item("iron_sword", 8, funcs=_ench(10, 20)), _item("diamond_pickaxe", 6),
                     _item("diamond_helmet", 5), _item("diamond_boots", 5), _item("bow", 8, funcs=_ench(15, 25)),
                     _item("book", 14, funcs=_ench(15, 30)), _item("trident", 3), _item("golden_apple", 10, 1, 2)]),
        _pool(3, 5, [_item("experience_bottle", 22, 4, 9), _item("ender_pearl", 12, 1, 3), _item("gold_ingot", 12, 3, 8),
                     _item("iron_ingot", 12, 4, 9), _item("lapis_lazuli", 10, 5, 12), _item("arrow", 10, 12, 28),
                     _item("tnt", 5, 1, 3), _item("cobweb", 5, 2, 5), _item("totem_of_undying", 1)]),
    ],
    # le meilleur loot de la carte
    "tres_rare": [
        _pool(3, 4, [_item("diamond", 16, 3, 7), _item("diamond_chestplate", 8, funcs=_ench(15, 25)),
                     _item("diamond_leggings", 8, funcs=_ench(15, 25)), _item("diamond_sword", 9, funcs=_ench(15, 30)),
                     _item("diamond_helmet", 8, funcs=_ench(15, 25)), _item("diamond_boots", 8, funcs=_ench(15, 25)),
                     _item("bow", 8, funcs=_ench(25, 30)), _item("book", 12, funcs=_ench(25, 30)),
                     _item("enchanted_golden_apple", 4), _item("golden_apple", 12, 2, 4), _item("totem_of_undying", 4),
                     _item("trident", 4, funcs=_ench(15, 25))]),
        _pool(3, 5, [_item("experience_bottle", 24, 8, 16), _item("ender_pearl", 14, 2, 5), _item("gold_block", 6, 1, 2),
                     _item("iron_block", 6, 1, 2), _item("lapis_lazuli", 10, 8, 16), _item("obsidian", 6, 2, 6),
                     _item("tnt", 6, 2, 5)]),
    ],
}


def write_loot(datapack_base, log=print):
    d = os.path.join(datapack_base, "data", NS, "loot_table", "chests")
    os.makedirs(d, exist_ok=True)
    for tier, pools in LOOT.items():
        with open(os.path.join(d, tier + ".json"), "w", encoding="utf-8") as f:
            json.dump({"type": "minecraft:chest", "pools": pools}, f, indent=1)
    log(f"tables de loot : {', '.join(LOOT)}")
