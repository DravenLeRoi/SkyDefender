"""
Effets 3D ajoutés par la refonte des sorts (session « sorts stylés »), à côté de fx.py et models.py.

  fx/phenix_onde            onde de choc au sol (anneau de feu animé, 2×2 blocs) : le plugin l'agrandit
  fx/phenix_explosion       boule d'explosion translucide (sphère, feu qui tourbillonne)
  fx/avada_eclat            éclat vert translucide (sphère) à l'explosion d'un crâne
  fx/apparition_fumee       volute d'ombre (sphère violette) au départ et à l'arrivée d'Apparition
  fx/umbra_porta_fantome    aperçu du portail : ovale translucide en pointillés violets (inutilisé, voir CONTRAT §13)
  fx/umbra_porta_bloque     même ovale en rouge, emplacement impossible (inutilisé, voir CONTRAT §13)
  fx/ventus_rafale          croissant de vent (arc vertical), face +z = sens de la rafale
  fx/zone/<couleur>         cercle d'aperçu au sol (2×2 blocs, pointillés qui tournent),
                            couleurs : glace, or, rose, vent, rouge, argent, orange — échelle = rayon de la zone
  fx/visee_ok, visee_bloque point d'arrivée (Portus Instantum) : cercle + flèches / croix rouge
  fx/skyvence_gateau        gâteau d'anniversaire en cubes peints (bougies allumées)
  fx/expelliarmus, stupefix, bombarda   projectiles (sphères lumineuses écarlate / rouge-rose / orange)
  fx/protego                bulle bleu glacé très translucide autour du lanceur
  fx/bombarda_explosion     souffle de l'explosion de Bombarda (sphère feu et poussière)

Tous posés par le plugin en ItemDisplay (transformation NONE) ; 16 unités = 1 bloc, centre (8, 8, 8)
sur l'entité. Utilisation : python fx_sorts.py (écrit dans resourcepack/), appelé par build_pack.py.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

import fx
import icons as I
import modelkit as mk
import models as sm

NS = "skydefender"
FRAMES = 8
rgba = fx.rgba
el = fx.el


def glow(elements: list[dict]) -> list[dict]:
    for e in elements:
        e["light_emission"] = 15
    return elements


# ============================================================================================
#  Géométrie
# ============================================================================================

def sphere_elements(R: float = 7.0, t: float = 0.45) -> list[dict]:
    """Sphère creuse (centre 8,8,8) en anneaux octogonaux empilés, calotte en haut et en bas."""
    out = []
    edges = [-80, -60, -40, -20, 0, 20, 40, 60, 80]
    for a0, a1 in zip(edges, edges[1:]):
        y0, y1 = 8 + R * math.sin(math.radians(a0)), 8 + R * math.sin(math.radians(a1))
        r = R * math.cos(math.radians((a0 + a1) / 2))
        out += fx.octagon_ring(r, y0, y1 + 0.05, t)
    rc = R * math.cos(math.radians(80)) + 0.8
    for y in (8 - R * math.sin(math.radians(80)) - 0.4, 8 + R * math.sin(math.radians(80))):
        out.append(el((8 - rc, y, 8 - rc), (8 + rc, y + 0.4, 8 + rc)))
        out.append(el((8 - rc, y, 8 - rc), (8 + rc, y + 0.4, 8 + rc), rot=("y", 45, (8, y, 8))))
    return out


def ground_elements() -> list[dict]:
    """Disque au sol 2×2 blocs centré sur (8, 8) : base en y≈0 (le plugin pose l'entité au sol)."""
    return [el((-8, 0.1, -8), (24, 0.2, 24), faces=("up", "down"))]


def oval_elements() -> list[dict]:
    # même place que le voile du vrai portail (fx.swirl_elements) + cadre aux mêmes dimensions
    return [el((-1.6, -1.6, 7.9), (17.6, 29.6, 8.1), faces=("north", "south"))]


def crescent_elements() -> list[dict]:
    """Arc vertical de trois panneaux (devant, et deux côtés tournés de 45° vers l'arrière)."""
    h0, h1 = 0.0, 16.0
    r = 7.0
    s = 2 * r * fx.TAN + 0.3
    front = ((8 - s / 2, h0, 8 + r - 0.3), (8 + s / 2, h1, 8 + r))
    out = [el(*front, faces=("north", "south"))]
    # côtés : même panneau tourné autour de l'axe y de ±45° (origine au centre)
    out.append(el(*front, rot=("y", 45, (8, 8, 8)), faces=("north", "south")))
    out.append(el(*front, rot=("y", -45, (8, 8, 8)), faces=("north", "south")))
    # deuxième couche plus petite, décalée vers l'arrière (épaisseur du vent)
    r2 = 4.5
    s2 = 2 * r2 * fx.TAN + 0.3
    back = ((8 - s2 / 2, 3, 8 + r2 - 0.3), (8 + s2 / 2, 13, 8 + r2))
    out.append(el(*back, faces=("north", "south")))
    out.append(el(*back, rot=("y", 45, (8, 8, 8)), faces=("north", "south")))
    out.append(el(*back, rot=("y", -45, (8, 8, 8)), faces=("north", "south")))
    return out


# ============================================================================================
#  Textures
# ============================================================================================

def fire_ring_frame(phase: float, colors=(I.FIRE1, I.FIRE2, I.FIRE3)) -> Image.Image:
    """64×64 : anneau de feu (bord extérieur), langues de flamme qui tournent, centre vide.
    colors = (sombre, moyen, clair) : feu par défaut."""
    dark, mid, light = colors
    c = I.Canvas(64)
    c.ring(32, 32, 31.5, 22, dark)
    c.ring(32, 32, 29.5, 24.5, mid)
    c.ring(32, 32, 27.8, 26, light)
    for k in range(14):
        a = math.radians(phase + k * 360 / 14)
        x, y = 32 + 26.5 * math.cos(a), 32 + 26.5 * math.sin(a)
        c.star(x, y, 4.2, 1.4, light if k % 2 else I.WHITE, points=4, rot=math.degrees(a))
    img = c.reduce(outline=None)
    px = img.load()
    for y in range(64):
        for x in range(64):
            r, g, b, a = px[x, y]
            d = math.hypot(x - 31.5, y - 31.5)
            if a == 0 and 18 < d < 31:
                px[x, y] = rgba(dark, int(90 * (d - 18) / 13))
    return img


def swirl_sphere_frame(phase: float, colors, base_alpha=110) -> Image.Image:
    """32×32 : voile translucide, traînées diagonales qui défilent (tourbillon sur la sphère)."""
    dark, mid, light = colors
    S = 32
    img = Image.new("RGBA", (S, S), rgba(dark, base_alpha))
    px = img.load()
    for k in range(4):
        for t in range(S):
            x = (t + k * 8 + int(phase)) % S
            y = (t * 2 // 3 + k * 8) % S
            px[x, y] = rgba(light if k % 2 == 0 else mid, 210)
            px[(x + 1) % S, y] = rgba(mid, 170)
    for (x, y) in ((4, 5), (19, 11), (27, 26), (9, 22)):
        px[x, y] = rgba(I.WHITE, 230)
    return img


def dashed_oval(color_dark, color_light, phase: float) -> Image.Image:
    """32×48 : ovale en pointillés qui tournent, voile très léger dedans."""
    W, H = 32, 48
    c = I.Canvas(64)
    n = 18
    for k in range(n):
        a0 = math.radians(phase + k * 360 / n)
        a1 = a0 + math.radians(360 / n * 0.55)
        pts = [(32 + 29 * math.cos(a0 + (a1 - a0) * i / 6), 32 + 30 * math.sin(a0 + (a1 - a0) * i / 6)) for i in range(7)]
        c.line(pts, 2.6, color_light)
    img = c.reduce(outline=None).resize((W, H), Image.NEAREST)
    px = img.load()
    for y in range(H):
        for x in range(W):
            r, g, b, a = px[x, y]
            inside = ((x - 15.5) / 15) ** 2 + ((y - 23.5) / 22.5) ** 2 < 1
            if a:
                px[x, y] = (r, g, b, 230)
            elif inside:
                px[x, y] = rgba(color_dark, 55)
    return img


def wind_crescent_frame(shift: int) -> Image.Image:
    """32×32 : bandes de vent blanches/vert d'eau qui défilent, bords estompés."""
    S = 32
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px = img.load()
    lines = [(y, (I.WHITE, I.NIGHT5, I.STONE3)[y % 3], 235) for y in range(2, 31, 3)]
    for (y, col, a) in lines:
        length = 14 + (y * 5) % 9
        x0 = (y * 11 + shift) % S
        for k in range(length):
            x = (x0 + k) % S
            fade = 0.25 + 0.75 * k / length
            px[x, y] = rgba(col, int(a * fade))
            px[x, y + 1 if y + 1 < S else y] = rgba(col, int(a * fade * 0.55))
    # voile léger pour que l'arc se voie en entier
    for y in range(S):
        for x in range(S):
            if px[x, y][3] == 0:
                px[x, y] = rgba(I.NIGHT5, 45)
    return img


ZONE_COLORS = {
    "glace": (I.ICE0, I.ICE2),
    "or": (I.GOLD1, I.GOLD3),
    "rose": (I.PINK0, I.PINK2),
    "vent": (I.WIND0, I.WHITE),
    "rouge": (I.FIRE0, I.FIRE2),
    "argent": (I.NIGHT3, I.WHITE),      # Reparo
    "orange": (I.FIRE1, I.FIRE3),       # Bombarda
}


def zone_frame(dark, light, phase: float) -> Image.Image:
    """64×64 : cercle de zone en pointillés (bord), petits losanges, voile léger à l'intérieur."""
    c = I.Canvas(64)
    n = 24
    for k in range(n):
        a0 = math.radians(phase + k * 360 / n)
        a1 = a0 + math.radians(360 / n * 0.6)
        pts = [(32 + 30.2 * math.cos(a0 + (a1 - a0) * i / 5), 32 + 30.2 * math.sin(a0 + (a1 - a0) * i / 5)) for i in range(6)]
        c.line(pts, 2.4, light)
    for k in range(4):
        a = math.radians(-phase + k * 90)
        c.star(32 + 27 * math.cos(a), 32 + 27 * math.sin(a), 2.4, 0.9, light, points=4, rot=math.degrees(a))
    img = c.reduce(outline=None)
    px = img.load()
    for y in range(64):
        for x in range(64):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (r, g, b, 225)
            elif math.hypot(x - 31.5, y - 31.5) < 29.5:
                px[x, y] = rgba(dark, 38)
    return img


def aim_frame(ok: bool, phase: float) -> Image.Image:
    """64×64 : point d'arrivée. ok : anneau bleu glacé + quatre flèches vers le centre ; sinon croix rouge."""
    c = I.Canvas(64)
    dark, mid, light = (I.ICE0, I.ICE1, I.ICE2) if ok else (I.FIRE0, I.FIRE1, I.FIRE2)
    c.ring(32, 32, 30, 27.5, mid)
    c.ring(32, 32, 20, 18.6, light)
    if ok:
        for k in range(4):
            a = math.radians(phase + k * 90)
            tip = (32 + 21.5 * math.cos(a), 32 + 21.5 * math.sin(a))
            base = 29
            l = (32 + base * math.cos(a - 0.22), 32 + base * math.sin(a - 0.22))
            r = (32 + base * math.cos(a + 0.22), 32 + base * math.sin(a + 0.22))
            c.poly([tip, l, r], I.WHITE)
        c.circle(32, 32, 4, light)
        c.circle(32, 32, 2, I.WHITE)
    else:
        c.line([(20, 20), (44, 44)], 4.5, mid)
        c.line([(44, 20), (20, 44)], 4.5, mid)
        c.line([(21, 21), (43, 43)], 2, light)
        c.line([(43, 21), (21, 43)], 2, light)
    img = c.reduce(outline=None)
    px = img.load()
    for y in range(64):
        for x in range(64):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (r, g, b, 235)
            elif math.hypot(x - 31.5, y - 31.5) < 27.5:
                px[x, y] = rgba(dark, 50)
    return img


# ============================================================================================
#  Modèle en cubes peints : gâteau de Skyvence
# ============================================================================================

CAKE_PALETTE = {
    "cake_sponge": ("#d9a866", "wood"), "cake_cream": ("#ffc0dc", "cloth"), "cake_cream_dark": ("#e05a90", "cloth"),
    "cake_white": ("#f4f8ff", "cloth"), "candle_blue": ("#6d93dc", "metal"), "candle_pink": ("#e05a90", "metal"),
    "candle_flame": ("#ffc94a", "glow"), "cake_plate": ("#c3c5c8", "metal"),
}


def cake_cubes() -> list[dict]:
    box = sm.box
    c = [
        box((0.5, 0, 0.5), (15.5, 1, 15.5), "cake_plate", name="plat"),
        box((2, 1, 2), (14, 6, 14), "cake_sponge", name="etage_1"),
        box((1.6, 5.4, 1.6), (14.4, 7, 14.4), "cake_cream", name="creme_1"),
        box((4, 7, 4), (12, 11, 12), "cake_sponge", name="etage_2"),
        box((3.6, 10.4, 3.6), (12.4, 12, 12.4), "cake_cream", name="creme_2"),
    ]
    # coulures de crème (petits cubes sur les flancs)
    for i, (x, z) in enumerate(((3, 1.6), (7, 1.6), (11, 1.6), (1.6, 5), (1.6, 10), (14, 7), (8, 14))):
        c.append(box((x, 3.6, z - 0.2) if z < 3 or z > 13 else (x - 0.2, 3.6, z),
                     (x + 1.2, 5.6, z + 0.2) if z < 3 or z > 13 else (x + 0.2, 5.6, z + 1.2), "cake_cream", name=f"coulure_{i}"))
    # perles blanches
    for i, (x, z) in enumerate(((4.5, 3.6), (8, 3.6), (11, 3.6), (4.5, 12), (11, 12))):
        c.append(box((x, 12, z), (x + 1, 12.8, z + 1), "cake_white", name=f"perle_{i}"))
    # bougies + flammes
    for i, (x, z, mat) in enumerate(((5.5, 6.5, "candle_blue"), (9.5, 6.5, "candle_pink"), (7.5, 9.5, "candle_blue"))):
        c.append(box((x, 12, z), (x + 1, 16, z + 1), mat, name=f"bougie_{i}"))
        c.append(box((x + 0.1, 16, z + 0.1), (x + 0.9, 17.6, z + 0.9), "candle_flame", name=f"flamme_{i}"))
    return c


# ============================================================================================
#  Construction
# ============================================================================================

def textured_effects() -> dict:
    eff = {
        "fx/phenix_onde": (lambda: [fire_ring_frame(k * 360 / 14 / FRAMES) for k in range(FRAMES)], lambda: glow(ground_elements())),
        "fx/phenix_explosion": (lambda: [swirl_sphere_frame(k * 4, (I.FIRE2, I.FIRE3, I.WHITE), 90) for k in range(FRAMES)],
                                lambda: glow(sphere_elements())),
        "fx/avada_eclat": (lambda: [swirl_sphere_frame(k * 4, (I.GREEN1, I.GREEN2, I.WHITE), 85) for k in range(FRAMES)],
                           lambda: glow(sphere_elements())),
        "fx/apparition_fumee": (lambda: [swirl_sphere_frame(k * 4, (I.SHADOW1, I.SHADOW2, I.PINK2), 120) for k in range(FRAMES)],
                                sphere_elements),
        "fx/umbra_porta_fantome": (lambda: [dashed_oval(I.SHADOW1, I.SHADOW2, k * 20 / FRAMES) for k in range(FRAMES)],
                                   lambda: glow(oval_elements())),
        "fx/umbra_porta_bloque": (lambda: [dashed_oval(I.FIRE0, I.FIRE2, k * 20 / FRAMES) for k in range(FRAMES)],
                                  lambda: glow(oval_elements())),
        "fx/ventus_rafale": (lambda: [wind_crescent_frame(k * 32 // FRAMES) for k in range(FRAMES)], crescent_elements),
        "fx/visee_ok": (lambda: [aim_frame(True, k * 90 / FRAMES) for k in range(FRAMES)], lambda: glow(ground_elements())),
        "fx/visee_bloque": (lambda: aim_frame(False, 0), lambda: glow(ground_elements())),
        # cinq nouveaux sorts
        "fx/expelliarmus": (lambda: [swirl_sphere_frame(k * 4, (I.FIRE1, I.FIRE2, I.WHITE), 150) for k in range(FRAMES)],
                            lambda: glow(sphere_elements())),
        "fx/stupefix": (lambda: [swirl_sphere_frame(k * 4, (I.PINK0, I.FIRE2, I.PINK2), 150) for k in range(FRAMES)],
                        lambda: glow(sphere_elements())),
        "fx/protego": (lambda: [swirl_sphere_frame(k * 4, (I.ICE1, I.ICE2, I.WHITE), 55) for k in range(FRAMES)],
                       lambda: glow(sphere_elements())),
        "fx/bombarda": (lambda: [swirl_sphere_frame(k * 4, (I.FIRE2, I.FIRE3, I.WHITE), 170) for k in range(FRAMES)],
                        lambda: glow(sphere_elements())),
        "fx/bombarda_explosion": (lambda: [swirl_sphere_frame(k * 4, (I.FIRE1, I.FIRE3, I.STONE3), 100) for k in range(FRAMES)],
                                  lambda: glow(sphere_elements())),
    }
    for name, (dark, light) in ZONE_COLORS.items():
        eff[f"fx/zone/{name}"] = ((lambda d=dark, l=light: [zone_frame(d, l, k * 15 / FRAMES) for k in range(FRAMES)]),
                                  lambda: glow(ground_elements()))
    return eff


CUBE_MODELS = {"fx/skyvence_gateau": {"kind": "fx", "cubes": None}}


def build(pack: Path, previews: Path | None = None) -> list[str]:
    """Écrit modèles, textures et définitions d'items ; retourne les ids d'items (sans espace de noms)."""
    done = []
    # 1. effets à texture dessinée (même chaîne que fx.py)
    for mid, (tex_fn, el_fn) in textured_effects().items():
        tex = tex_fn()
        tex_path = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
        tex_path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(tex, list):
            fx.strip(tex).save(tex_path)
            fx.write_json(tex_path.with_suffix(".png.mcmeta"), {"animation": {"frametime": 2, "interpolate": False}})
            frame0 = tex[0]
        else:
            tex.save(tex_path)
            mc = tex_path.with_suffix(".png.mcmeta")
            if mc.exists():
                mc.unlink()
            frame0 = tex
        elements = el_fn()
        fx.write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json", fx.model(f"{NS}:item/{mid}", elements))
        if previews is not None:
            fx.preview(mid, frame0, elements, previews / f"{mid}.png")
        done.append(mid)
    # 2. gâteau : cubes peints, .bbmodel (fait foi une fois écrit, retouche dans Blockbench)
    sm.PALETTE.update(CAKE_PALETTE)
    import gen_models
    for mid in CUBE_MODELS:
        spec = {"kind": "fx", "cubes": cake_cubes(), "density": 4}
        bb = mk.bb_path(mid)
        if not bb.exists():
            mk.write_bbmodel(mid, spec, mk.display_for(spec, spec["cubes"]))
        model = mk.load_bbmodel(bb)
        tex_path = pack / "assets" / NS / "textures" / "item" / f"{mid}.png"
        tex_path.parent.mkdir(parents=True, exist_ok=True)
        rects = mk.glow_rects(model)
        import paint
        if rects:
            paint.charged_frames(model["texture"], rects, 8).save(tex_path)
            mk.write_json(tex_path.with_suffix(".png.mcmeta"), {"animation": {"frametime": 2, "interpolate": True}})
        else:
            model["texture"].save(tex_path)
        mk.write_json(pack / "assets" / NS / "models" / "item" / f"{mid}.json", mk.java_model(model, f"{NS}:item/{mid}"))
        if previews is not None:
            gen_models.preview_sheet(mid, model, previews / f"{mid}.png")
        done.append(mid)
    # 3. définitions d'items
    for mid in done:
        fx.write_json(pack / "assets" / NS / "items" / f"{mid}.json",
                      {"model": {"type": "minecraft:model", "model": f"{NS}:item/{mid}"}})
    if previews is not None:
        contact_sheet(done, previews)
    build_wings(pack, previews)
    return done


def contact_sheet(ids: list[str], previews: Path) -> None:
    """Planche unique : vue trois-quarts de chaque nouveau modèle, avec son nom."""
    tiles = []
    for mid in ids:
        img = Image.open(previews / f"{mid}.png").convert("RGBA")
        tile = img.crop((0, 0, 320, 350)) if "gateau" not in mid else img.crop((320, 0, 640, 350))
        tiles.append((mid, tile))
    cols = 5
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * 320, rows * 370), (32, 34, 48, 255))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("arial.ttf", 18)
    for i, (mid, t) in enumerate(tiles):
        x, y = (i % cols) * 320, (i // cols) * 370
        sheet.alpha_composite(t.crop((0, 0, 320, 330)), (x, y))
        d.rectangle((x, y + 330, x + 320, y + 370), fill=(24, 26, 36, 255))
        d.text((x + 160, y + 350), mid.replace("fx/", ""), fill=(240, 230, 200), font=font, anchor="mm")
    sheet.save(previews / "nouveaux_effets_sorts.png")


# ============================================================================================
#  Ailes portées de Celeritas (couche « wings » d'équipement, modèle d'élytres vanilla)
# ============================================================================================

def celeritas_wing_face(back: bool) -> Image.Image:
    """10×20 : une face d'aile (attache en haut). Couvertures blanches, liseré doré, rémiges qui
    s'allongent vers le bas avec des pointes bleu glacé."""
    W, H = 10, 20
    img = Image.new("RGBA", (W, H))
    px = img.load()
    white, pale, mid, tip, gold, shade = (I.hexrgb(c) for c in (I.WHITE, I.NIGHT5, I.ICE1, I.ICE0, I.GOLD2, I.STONE3))
    for y in range(H):
        for x in range(W):
            if y < 2:
                c = gold                                    # bandeau doré à l'attache
            elif y < 7:
                c = white if (x + y // 2) % 3 else pale     # couvertures en écailles
            else:
                # rémiges : bandes verticales, plus longues côté extérieur (x faible)
                length = 18 - (x * 6) // W
                if y > length:
                    c = None
                elif y > length - 3:
                    c = tip if y > length - 1 else mid
                else:
                    c = white if x % 2 == 0 else (pale if not back else shade)
            if c is not None:
                px[x, y] = c + (255,)
    # tige des plumes (traits fins plus sombres)
    for x in range(1, W, 2):
        for y in range(8, min(H, 17 - (x * 6) // W)):
            r, g, b, a = px[x, y]
            if a:
                px[x, y] = (max(0, r - 40), max(0, g - 30), max(0, b - 10), 255)
    return img


def celeritas_wings_texture() -> Image.Image:
    """64×32 au gabarit des élytres (boîte 10×20×2 en (22, 0))."""
    tex = Image.new("RGBA", (64, 32))
    front, back = celeritas_wing_face(False), celeritas_wing_face(True)
    tex.paste(front, (24, 2))
    tex.paste(back, (36, 2))
    gold = I.hexrgb(I.GOLD2) + (255,)
    edge = I.hexrgb(I.ICE1) + (255,)
    for x in range(10):
        for y in range(2):
            tex.putpixel((24 + x, y), gold)
            tex.putpixel((34 + x, y), gold)
    for y in range(20):
        for x in range(2):
            tex.putpixel((22 + x, 2 + y), edge if y > 6 else gold)
            tex.putpixel((34 + x, 2 + y), edge if y > 6 else gold)
    return tex


def build_wings(pack: Path, previews: Path | None = None) -> str:
    """Équipement skydefender:celeritas (couche wings) ; retourne l'identifiant d'équipement."""
    tex = celeritas_wings_texture()
    tp = pack / "assets" / NS / "textures" / "entity" / "equipment" / "wings" / "celeritas.png"
    tp.parent.mkdir(parents=True, exist_ok=True)
    tex.save(tp)
    fx.write_json(pack / "assets" / NS / "equipment" / "celeritas.json",
                  {"layers": {"wings": [{"texture": f"{NS}:celeritas"}]}})
    if previews is not None:
        f = celeritas_wing_face(False).resize((100, 200), Image.NEAREST)
        sheet = Image.new("RGBA", (260, 230), (32, 34, 48, 255))
        sheet.alpha_composite(f.transpose(Image.FLIP_LEFT_RIGHT), (20, 15))
        sheet.alpha_composite(f, (140, 15))
        sheet.save(previews / "celeritas_ailes.png")
    return f"{NS}:celeritas"


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    root = Path(__file__).resolve().parents[2]
    out = build(root / "resourcepack", root / "resourcepack" / "apercus" / "sorts")
    print("effets :", ", ".join(out))
