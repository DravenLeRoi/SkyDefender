#!/usr/bin/env python3
"""
Compléments du pack (session audit) :

  fx/brume              mur de brouillard de la bordure : fond lointain en une couche de 48 × 48 unités,
                        raccordable entre voisins, dense en bas, effiloché en haut.
  fx/brume_voile_0..1   voiles plats devant ce fond (moitié gauche et droite de la même texture).
  fx/brume_volute_0..3  volutes du même brouillard, tournées vers le joueur, qui lui donnent son épaisseur.
  police skydefender:respawn
                        écran de réapparition des défenseurs et voile du lancement, affichés en titre plein écran :
                        U+E700 voile noir (recouvre tout l'écran), U+E701 emblème (sablier dans un anneau),
                        U+F300+k : espace de −2^k px, U+F320+k : espace de +2^k px (k = 0..11).
  police skydefender:broadcast
                        bandeau de parchemin affiché en haut de l'écran (titre d'une barre de boss blanche, rendue
                        invisible) tant qu'un administrateur parle à tous par Simple Voice Chat :
                        U+E800..E803 parchemin (4 opacités), U+E810..E812 anneau de la tête,
                        U+E820/E821 « ● PAROLE À TOUS », U+E830..E837 ondes de voix, U+E838 ondes au repos.
  lobby/door            porte de chêne dans son encadrement de pierre : objet « quitter le camp d'entraînement ».

Utilisation seule : python extras.py   (aperçus dans resourcepack/apercus/extras/)
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parents[1]
NS = "skydefender"
FRAMES = 8

RESPAWN_BLACK, RESPAWN_EMBLEM = 0xE700, 0xE701
SPACE_NEG, SPACE_POS, SPACE_COUNT = 0xF300, 0xF320, 12
BLACK_HEIGHT = 1024          # hauteur du voile noir en pixels de police (× 4 à l'échelle des titres)
EMBLEM_HEIGHT = EMBLEM_ASCENT = 40   # l'emblème (28 px) occupe le haut de la cellule : il flotte au-dessus du texte


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ============================================================================================
#  Bordure : brouillard
# ============================================================================================

FOG_W, FOG_H, FOG_FRAMES = 128, 256, 8


def fog_frames() -> list[Image.Image]:
    """Brume sombre qui ondule, en boucle, raccordable à gauche et à droite. Le haut s'effiloche."""
    import numpy as np
    rng = np.random.default_rng(11)
    fy = np.fft.fftfreq(FOG_H) * FOG_H
    fx = np.fft.rfftfreq(FOG_W) * FOG_W
    r = np.sqrt((1.3 * fx[None, :]) ** 2 + (0.4 * fy[:, None]) ** 2)
    shape = np.where(r > 0, 1 / np.maximum(r, 2.0) ** 1.9, 0)            # nuages : grosses masses, peu de détail
    shape[r < 1.5] *= 0.4                                                # pas de masse unique répétée par panneau
    spec = [shape * (rng.normal(size=shape.shape) + 1j * rng.normal(size=shape.shape)) for _ in range(3)]
    v = ((np.arange(FOG_H) + 0.5) / FOG_H)[:, None]
    frames = []
    for k in range(FOG_FRAMES):
        a = 2 * math.pi * k / FOG_FRAMES
        n = np.fft.irfft2(spec[0] + 0.45 * (math.cos(a) * spec[1] + math.sin(a) * spec[2]), s=(FOG_H, FOG_W))
        n = 1 / (1 + np.exp(-1.5 * n / n.std()))                         # 0..1
        dense = np.clip(v / 0.6, 0, 1)
        dense = dense * dense * (3 - 2 * dense)                          # 0 au sommet, 1 sous la mi-hauteur
        alpha = np.clip(dense * 1.15 + (n - 0.5) * 1.1 * (1 - dense), 0, 1) * (0.42 + 0.20 * n)
        alpha = alpha * np.clip((1 - v) / 0.03, 0, 1)
        low, high = np.array([44, 47, 64.0]), np.array([104, 110, 134.0])
        mix = np.clip(0.15 + n * 0.7, 0, 1)[..., None]
        rgb = low * (1 - mix) + high * mix
        frames.append(Image.fromarray(np.dstack([rgb, alpha[..., None] * 255]).clip(0, 255).astype("uint8"), "RGBA"))
    return frames


PUFF, PUFFS, PUFF_FRAMES = 64, 4, 6


def puff_frames(seed: int) -> list[Image.Image]:
    """Volute ronde aux bords effilochés, qui se déforme en boucle."""
    import numpy as np
    rng = np.random.default_rng(100 + seed)
    f = np.fft.fftfreq(PUFF) * PUFF
    r = np.hypot(*np.meshgrid(f, np.fft.rfftfreq(PUFF) * PUFF, indexing="ij"))
    shape = np.where(r > 0, 1 / np.maximum(r, 1.5) ** 1.9, 0)
    spec = [shape * (rng.normal(size=shape.shape) + 1j * rng.normal(size=shape.shape)) for _ in range(3)]
    g = (np.arange(PUFF) + 0.5) / PUFF * 2 - 1
    d = np.hypot(g[None, :], g[:, None])
    grain = rng.random((PUFF, PUFF))                                         # fixe : le bord ne grésille pas
    frames = []
    for k in range(PUFF_FRAMES):
        a = 2 * math.pi * k / PUFF_FRAMES
        n = np.fft.irfft2(spec[0] + 0.4 * (math.cos(a) * spec[1] + math.sin(a) * spec[2]), s=(PUFF, PUFF))
        n = 1 / (1 + np.exp(-1.4 * n / n.std()))
        body = np.clip((1.0 - d - 0.45 * (1 - n)) / 0.6, 0, 1)
        body = body * body * (3 - 2 * body)
        alpha = body * (0.26 + 0.16 * n)
        # Le jeu coupe net sous 10 % d'opacité : le bord se dissout en grains au lieu de faire un contour
        soft = alpha < 0.12
        alpha = np.where(soft, np.where(grain * 0.12 < alpha, 0.115, 0), alpha)
        low, high = np.array([44, 47, 64.0]), np.array([104, 110, 134.0])
        mix = np.clip(0.15 + n * 0.7, 0, 1)[..., None]
        rgb = low * (1 - mix) + high * mix
        frames.append(Image.fromarray(np.dstack([rgb, alpha[..., None] * 255]).clip(0, 255).astype("uint8"), "RGBA"))
    return frames


def fog_model(pack: Path, mid: str, frames: list[Image.Image], frametime: int) -> None:
    """Plan de 3 blocs de côté au centre de l'entité, visible des deux côtés, à texture animée."""
    w, h = frames[0].size
    strip = Image.new("RGBA", (w, h * len(frames)))
    for k, f in enumerate(frames):
        strip.paste(f, (0, h * k))
    tex = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
    tex.parent.mkdir(parents=True, exist_ok=True)
    strip.save(tex)
    write_json(tex.with_suffix(".png.mcmeta"),
               {"animation": {"width": w, "height": h, "frametime": frametime, "interpolate": True}})
    fog_item(pack, mid, mid, [{"from": [-16, -16, 8], "to": [32, 32, 8],
                               "faces": {"south": {"uv": [0, 0, 16, 16], "texture": "#tex"},
                                         "north": {"uv": [16, 0, 0, 16], "texture": "#tex"}}}])


def fog_item(pack: Path, mid: str, texture: str, elements: list[dict]) -> None:
    write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json",
               {"textures": {"tex": f"{NS}:item/{texture}", "particle": f"{NS}:item/{texture}"}, "elements": elements})
    write_json(pack / "assets" / NS / "items" / f"{mid}.json",
               {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})


def fog_grid(u0: float, u1: float, nx: int, ny: int = 8) -> list[dict]:
    """Panneau de 48 × 48 unités en petites faces : le jeu trie les faces transparentes par leur centre, une seule
    grande face passerait devant des volutes plus proches qu'elle."""
    out = []
    for i in range(nx):
        for j in range(ny):
            a, b = u0 + (u1 - u0) * i / nx, u0 + (u1 - u0) * (i + 1) / nx
            v0, v1 = 16 - 16 * (j + 1) / ny, 16 - 16 * j / ny
            out.append({"from": [-16 + 48 * i / nx, -16 + 48 * j / ny, 8],
                        "to": [-16 + 48 * (i + 1) / nx, -16 + 48 * (j + 1) / ny, 8],
                        "faces": {"south": {"uv": [a, v0, b, v1], "texture": "#tex"},
                                  "north": {"uv": [b, v0, a, v1], "texture": "#tex"}}})
    return out


def build_fog(pack: Path, previews: Path | None) -> str:
    fog_model(pack, "fx/brume", fog_frames(), 16)
    # Même texture pour le fond (entière) et pour les voiles (une moitié par panneau)
    fog_item(pack, "fx/brume", "fx/brume", fog_grid(0, 16, 4))
    for k in range(2):
        fog_item(pack, f"fx/brume_voile_{k}", "fx/brume", fog_grid(8 * k, 8 * k + 8, 2))
    for v in range(PUFFS):
        fog_model(pack, f"fx/brume_volute_{v}", puff_frames(v), 12)
    return f"{NS}:fx/brume"


# ============================================================================================
#  Écran de réapparition
# ============================================================================================

def emblem() -> Image.Image:
    """56×56 (2 pixels de texture par pixel de police) : anneau doré, sablier, quatre éclats."""
    S = 56
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    gold, gold_l, gold_d = (222, 176, 74, 255), (255, 232, 150, 255), (140, 96, 30, 255)
    ice = (170, 225, 255, 255)
    c = S / 2 - 0.5
    d.ellipse([3, 3, S - 4, S - 4], outline=gold_d, width=4)
    d.ellipse([4, 4, S - 5, S - 5], outline=gold, width=2)
    d.arc([4, 4, S - 5, S - 5], 200, 300, fill=gold_l, width=2)
    for ang in (45, 135, 225, 315):                       # éclats sur l'anneau
        x, y = c + math.cos(math.radians(ang)) * 23.5, c + math.sin(math.radians(ang)) * 23.5
        d.polygon([(x, y - 3), (x + 3, y), (x, y + 3), (x - 3, y)], fill=ice)
    # sablier
    d.rectangle([17, 13, 38, 15], fill=gold_l)
    d.rectangle([17, 40, 38, 42], fill=gold)
    d.polygon([(19, 16), (36, 16), (28.5, 27), (26.5, 27)], fill=(60, 70, 110, 255), outline=gold)
    d.polygon([(26.5, 28), (28.5, 28), (36, 39), (19, 39)], fill=(60, 70, 110, 255), outline=gold)
    d.polygon([(22, 18), (33, 18), (27.5, 24)], fill=(235, 215, 150, 255))          # sable du haut
    d.polygon([(27.5, 31), (33, 38), (22, 38)], fill=(235, 215, 150, 255))          # sable du bas
    d.line([(27.5, 24), (27.5, 31)], fill=(235, 215, 150, 255))
    return img


def build_respawn(pack: Path, previews: Path | None) -> str:
    tex_dir = pack / "assets" / NS / "textures" / "font" / "respawn"
    tex_dir.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", (4, 4), (0, 0, 0, 255)).save(tex_dir / "noir.png")
    em = emblem()
    cell = Image.new("RGBA", (em.width, EMBLEM_HEIGHT * 2), (0, 0, 0, 0))   # 2 px de texture par px de police
    cell.paste(em, (0, 0))
    cell.save(tex_dir / "embleme.png")
    spaces = {}
    for k in range(SPACE_COUNT):
        spaces[chr(SPACE_NEG + k)] = -(1 << k)
        spaces[chr(SPACE_POS + k)] = 1 << k
    font = {"providers": [
        {"type": "space", "advances": spaces},
        {"type": "bitmap", "file": f"{NS}:font/respawn/noir.png", "height": BLACK_HEIGHT, "ascent": BLACK_HEIGHT // 2,
         "chars": [chr(RESPAWN_BLACK)]},
        {"type": "bitmap", "file": f"{NS}:font/respawn/embleme.png", "height": EMBLEM_HEIGHT, "ascent": EMBLEM_ASCENT,
         "chars": [chr(RESPAWN_EMBLEM)]},
    ]}
    (pack / "assets" / NS / "font").mkdir(parents=True, exist_ok=True)
    (pack / "assets" / NS / "font" / "respawn.json").write_text(
        json.dumps(font, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
        screen = Image.new("RGBA", (480, 270), (0, 0, 0, 255))
        big = em.resize((em.width * 2, em.height * 2), Image.NEAREST)
        screen.alpha_composite(big, (240 - big.width // 2, 20))
        ImageDraw.Draw(screen).text((240, 150), "12", fill=(255, 220, 100, 255), anchor="mm")
        ImageDraw.Draw(screen).text((240, 175), "Réapparition", fill=(170, 180, 210, 255), anchor="mm")
        screen.resize((960, 540), Image.NEAREST).save(previews / "reapparition.png")
    return f"police {NS}:respawn"


# ============================================================================================
#  Cadre de broadcast : bandeau de parchemin (Carte du Maraudeur) dans le titre d'une barre de boss
# ============================================================================================
# Même mise en page que le cadre « en direct » de PartyGames (gen_broadcast.py) : le titre d'une barre de boss
# est écrit en y0 ; le haut d'un glyphe d'ascent A tombe en y0 + 7 - A ; le cadre tient dans y0-1 .. y0+16.
BC_W, BC_H, BC_TOP = 170, 18, -1
BC_RING_X, BC_RING_TOP, BC_RING = 4, -1, 10
BC_LABEL_X, BC_LABEL_TOP = 18, 10
BC_EQ_BARS, BC_EQ_BAR, BC_EQ_GAP, BC_EQ_H, BC_EQ_TOP = 9, 2, 2, 13, 1
BC_EQ_W = BC_EQ_BARS * (BC_EQ_BAR + BC_EQ_GAP) - BC_EQ_GAP
INK, INK_RED, SEPIA = (58, 34, 14), (138, 28, 28), (122, 84, 44)

BC_LETTERS = {
    "E": ["###", "#..", "##.", "#..", "###"], "N": ["##.", "#.#", "#.#", "#.#", "#.#"],
    "D": ["##.", "#.#", "#.#", "#.#", "##."], "I": ["###", ".#.", ".#.", ".#.", "###"],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"], "C": [".##", "#..", "#..", "#..", ".##"],
    "T": ["###", ".#.", ".#.", ".#.", ".#."], "P": ["##.", "#.#", "##.", "#..", "#.."],
    "O": [".#.", "#.#", "#.#", "#.#", ".#."], "U": ["#.#", "#.#", "#.#", "#.#", "###"],
    "S": [".##", "#..", ".#.", "..#", "##."], "A": [".#.", "#.#", "###", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "#..", "###"],
}


def _mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def bc_plate(opacity: float) -> Image.Image:
    """Bande de parchemin : grain, bords brunis et déchirés, pliure, traces de pas à l'encre."""
    import random
    rnd = random.Random(11)
    img = Image.new("RGBA", (BC_W, BC_H))
    px = img.load()
    torn_top = [rnd.choice((0, 0, 0, 1)) for _ in range(BC_W)]
    torn_bot = [rnd.choice((0, 0, 0, 1)) for _ in range(BC_W)]
    for y in range(BC_H):
        for x in range(BC_W):
            if y < torn_top[x] or y > BC_H - 1 - torn_bot[x]:
                continue
            if (x in (0, BC_W - 1) and y in (0, 1, BC_H - 2, BC_H - 1)) or (x in (1, BC_W - 2) and y in (0, BC_H - 1)):
                continue
            c = _mix((232, 214, 168), (206, 180, 128), y / (BC_H - 1))
            c = _mix(c, (190, 160, 110), rnd.random() * 0.18)                      # grain
            edge = min(x, BC_W - 1 - x, y * 3, (BC_H - 1 - y) * 3)
            if edge < 6:
                c = _mix(c, (120, 80, 40), 0.55 * (1 - edge / 6))                  # bords brunis
            if x in (56, 113):
                c = _mix(c, (150, 118, 76), 0.45)                                  # pliures
            if x < 17:
                c = _mix(c, (176, 132, 80), 0.35 * (1 - x / 17))                   # sceau derrière la tête
            px[x, y] = (*c, round(246 * opacity))
    # traces de pas à l'encre, discrètes, vers la droite
    for i, (fx, fy) in enumerate(((100, 12), (106, 9), (112, 13), (118, 10), (124, 13))):
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1), (2, 1)):
            x, y = fx + dx, fy + dy - (i % 2)
            if 0 <= x < BC_W and 0 <= y < BC_H and px[x, y][3]:
                px[x, y] = (*_mix(px[x, y][:3], SEPIA, 0.55), px[x, y][3])
    return img


def bc_ring(color, glow: float) -> Image.Image:
    img = Image.new("RGBA", (BC_RING, BC_RING))
    px = img.load()
    for y in range(BC_RING):
        for x in range(BC_RING):
            edge = x in (0, BC_RING - 1) or y in (0, BC_RING - 1)
            corner = x in (0, BC_RING - 1) and y in (0, BC_RING - 1)
            if corner:
                px[x, y] = (*color, round(110 * glow))
            elif edge:
                px[x, y] = (*color, 255)
    return img


def bc_label(dot_on: bool) -> Image.Image:
    """« ● PAROLE  À TOUS » en lettres de 3 × 5, à l'encre."""
    parts = [("•", None), (" ", None)] + [(c, INK_RED) for c in "PAROLE"] + [(" ", None), (" ", None)] \
        + [(c, SEPIA) for c in "A TOUS"]
    width = sum(4 if ch in BC_LETTERS else 3 if ch == "•" else 2 for ch, _ in parts)
    img = Image.new("RGBA", (width, 5))
    x = 0
    for ch, color in parts:
        if ch == "•":
            dot = (190, 30, 30) if dot_on else (150, 110, 80)
            for dx, dy in ((0, 1), (1, 1), (2, 1), (1, 0), (0, 2), (1, 2), (2, 2), (1, 3)):
                img.putpixel((x + dx, dy), (*dot, 255))
            x += 3
        elif ch in BC_LETTERS:
            for y, row in enumerate(BC_LETTERS[ch]):
                for dx, c in enumerate(row):
                    if c == "#":
                        img.putpixel((x + dx, y), (*color, 255))
            x += 4
        else:
            x += 2
    return img


def bc_waves(frame: int | None) -> Image.Image:
    """Ondes de voix à l'encre : barres centrées, frame None = au repos."""
    img = Image.new("RGBA", (BC_EQ_W, BC_EQ_H))
    px = img.load()
    mid = BC_EQ_H // 2
    for b in range(BC_EQ_BARS):
        if frame is None:
            half = 0
        else:
            t = frame / FRAMES * 2 * math.pi
            v = 0.5 + 0.30 * math.sin(t + b * 1.3) + 0.20 * math.sin(2 * t - b * 0.7)
            env = 1 - abs(b - (BC_EQ_BARS - 1) / 2) / BC_EQ_BARS
            half = max(1, round(v * env * mid))
        x0 = b * (BC_EQ_BAR + BC_EQ_GAP)
        for y in range(mid - half, mid + half + 1):
            c = _mix(INK, INK_RED, abs(y - mid) / max(1, mid)) if frame is not None else SEPIA
            for dx in range(BC_EQ_BAR):
                px[x0 + dx, y] = (*c, 255 if frame is not None else 150)
    return img


def build_broadcast(pack: Path, previews: Path | None) -> str:
    tex = pack / "assets" / NS / "textures" / "font" / "broadcast"
    tex.mkdir(parents=True, exist_ok=True)
    providers = []

    def bitmap(img, name, code, top):
        img.save(tex / f"{name}.png")
        providers.append({"type": "bitmap", "file": f"{NS}:font/broadcast/{name}.png",
                          "height": img.height, "ascent": 7 - top, "chars": [chr(code)]})

    plates = [bc_plate(o) for o in (0.25, 0.5, 0.75, 1.0)]
    for i, img in enumerate(plates):
        bitmap(img, f"parchemin_{i}", 0xE800 + i, BC_TOP)
    rings = [bc_ring(SEPIA, 0.6), bc_ring(INK_RED, 1.0), bc_ring((190, 60, 50), 0.7)]
    for i, img in enumerate(rings):
        bitmap(img, f"anneau_{i}", 0xE810 + i, BC_RING_TOP)
    labels = [bc_label(True), bc_label(False)]
    for i, img in enumerate(labels):
        bitmap(img, f"parole_{i}", 0xE820 + i, BC_LABEL_TOP)
    waves = [bc_waves(f) for f in range(FRAMES)] + [bc_waves(None)]
    for i, img in enumerate(waves):
        bitmap(img, f"ondes_{i}", 0xE830 + i, BC_EQ_TOP)
    write_json(pack / "assets" / NS / "font" / "broadcast.json", {"providers": providers})

    # Barre de boss blanche invisible : seul son titre (le parchemin) s'affiche
    bar = pack / "assets" / "minecraft" / "textures" / "gui" / "sprites" / "boss_bar"
    bar.mkdir(parents=True, exist_ok=True)
    for name in ("white_background", "white_progress"):
        Image.new("RGBA", (182, 5)).save(bar / f"{name}.png")

    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
        canvas = Image.new("RGBA", (BC_W + 20, 2 * 24 + 6), (118, 168, 222, 255))
        for n in range(2):
            x0, y0 = 10, 5 + n * 24
            canvas.alpha_composite(plates[3], (x0, y0 + BC_TOP))
            canvas.alpha_composite(rings[n], (x0 + BC_RING_X, y0 + BC_RING_TOP))
            for y in range(8):
                for x in range(8):
                    canvas.putpixel((x0 + 5 + x, y0 + y), (200, 150, 110, 255) if y > 2 else (70, 40, 20, 255))
            ImageDraw.Draw(canvas).text((x0 + 18, y0 - 2), "_Pqin", fill=(*INK, 255))
            canvas.alpha_composite(labels[n], (x0 + BC_LABEL_X, y0 + BC_LABEL_TOP))
            canvas.alpha_composite(waves[3] if n else waves[-1], (x0 + BC_W - BC_EQ_W - 6, y0 + BC_EQ_TOP))
        canvas.resize((canvas.width * 4, canvas.height * 4), Image.NEAREST).save(previews / "broadcast.png")
    return f"police {NS}:broadcast"


# ============================================================================================
#  Porte de sortie du camp d'entraînement (objet de la barre d'action)
# ============================================================================================

def door_texture() -> Image.Image:
    """16×16 : porte de chêne à planches, ferrures, heurtoir doré, lueur bleue sous le battant."""
    img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([2, 1, 13, 15], fill=(96, 62, 30, 255))
    d.rectangle([3, 0, 12, 0], fill=(96, 62, 30, 255))                 # sommet arrondi
    for x in (5, 8, 11):
        d.line([(x, 1), (x, 15)], fill=(70, 44, 20, 255))             # joints des planches
    d.line([(3, 2), (3, 14)], fill=(126, 86, 46, 255))                # reflet
    for y in (4, 11):
        d.rectangle([2, y, 13, y + 1], fill=(70, 74, 86, 255))        # ferrures
        d.point([(3, y), (12, y)], fill=(170, 176, 190, 255))
    d.rectangle([10, 7, 11, 8], fill=(240, 196, 80, 255))             # heurtoir
    d.line([(2, 15), (13, 15)], fill=(120, 200, 255, 255))            # lueur du seuil
    return img


def build_door(pack: Path, previews: Path | None) -> str:
    mid = "lobby/door"
    tex = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
    tex.parent.mkdir(parents=True, exist_ok=True)
    door_texture().save(tex)
    stone = {"uv": [2, 4, 4, 6], "texture": "#tex"}
    elements = [
        # battant
        {"from": [2, 0, 7], "to": [14, 16, 9],
         "faces": {"north": {"uv": [16, 0, 0, 16], "texture": "#tex"}, "south": {"uv": [0, 0, 16, 16], "texture": "#tex"},
                   "east": {"uv": [3, 0, 5, 16], "texture": "#tex"}, "west": {"uv": [3, 0, 5, 16], "texture": "#tex"},
                   "up": {"uv": [3, 1, 13, 3], "texture": "#tex"}, "down": {"uv": [3, 13, 13, 15], "texture": "#tex"}}},
        # montants et linteau de pierre (zone grise des ferrures)
        {"from": [0.5, 0, 6.5], "to": [2.5, 17, 9.5], "faces": {f: stone for f in ("north", "south", "east", "west", "up", "down")}},
        {"from": [13.5, 0, 6.5], "to": [15.5, 17, 9.5], "faces": {f: stone for f in ("north", "south", "east", "west", "up", "down")}},
        {"from": [0.5, 16, 6.5], "to": [15.5, 18, 9.5], "faces": {f: stone for f in ("north", "south", "east", "west", "up", "down")}},
    ]
    display = {
        "gui": {"rotation": [10, -25, 0], "translation": [0, -0.5, 0], "scale": [0.85, 0.85, 0.85]},
        "ground": {"translation": [0, 3, 0], "scale": [0.5, 0.5, 0.5]},
        "fixed": {"scale": [0.9, 0.9, 0.9]},
        "thirdperson_righthand": {"rotation": [0, 90, 0], "translation": [0, 3, 1], "scale": [0.5, 0.5, 0.5]},
        "firstperson_righthand": {"rotation": [0, -70, 0], "translation": [2, 3, 0], "scale": [0.6, 0.6, 0.6]},
    }
    write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json",
               {"textures": {"tex": f"{NS}:item/{mid}", "particle": f"{NS}:item/{mid}"}, "elements": elements, "display": display})
    write_json(pack / "assets" / NS / "items" / f"{mid}.json",
               {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})
    if previews is not None:
        previews.mkdir(parents=True, exist_ok=True)
        door_texture().resize((256, 256), Image.NEAREST).save(previews / "porte.png")
    return f"{NS}:{mid}"


def build(pack: Path, previews: Path | None = None) -> list[str]:
    return [build_fog(pack, previews), build_respawn(pack, previews), build_broadcast(pack, previews),
            build_door(pack, previews)]


if __name__ == "__main__":
    pack = ROOT / "resourcepack"
    print(", ".join(build(pack, pack / "apercus" / "extras")))
