"""
Peinture des textures des modèles SkyDefender (une texture par modèle) et rendu des aperçus.

  layout(cubes)        -> texture peinte + UV (en pixels) de chaque face de chaque cube
  charged_frames(...)  -> texture animée de l'ultime chargé (les faces lumineuses pulsent)
  render(...)          -> rendu logiciel texturé (aperçus, emblèmes du HUD)

Densité : 2 pixels de texture par unité de modèle (32 px par bloc). Chaque face est peinte selon
le motif de son matériau (smash_models.PALETTE) : dégradé de lumière (haut clair, bas sombre),
contour, puis motif (veinures, reflets, coutures, fissures, facettes, fibres...).
"""
from __future__ import annotations

import math
from pathlib import Path

from PIL import Image

import models as sm

DENSITY = 2
MAX_WIDTH = 256     # la texture s'élargit jusque-là avant de s'allonger (plus pour les grands modèles)
FACES = ("north", "east", "south", "west", "up", "down")


class reglage:
    """Change la densité et la largeur maximale le temps d'un `with` (grands modèles agrandis en jeu)."""

    def __init__(self, density=None, max_width=None):
        self.values = (density or DENSITY, max_width or MAX_WIDTH)

    def __enter__(self):
        global DENSITY, MAX_WIDTH
        self.old = (DENSITY, MAX_WIDTH)
        DENSITY, MAX_WIDTH = self.values

    def __exit__(self, *exc):
        global DENSITY, MAX_WIDTH
        DENSITY, MAX_WIDTH = self.old


def hexrgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def shade(c, d):
    return tuple(max(0, min(255, int(round(v + d)))) for v in c[:3])


def _h(*v) -> int:
    """Bruit déterministe 0..999."""
    x = 0
    for n in v:
        x = (x * 1000003 + int(n) * 2654435761 + 97) & 0xFFFFFFFF
        x ^= x >> 13
        x = (x * 1274126177) & 0xFFFFFFFF
    return x % 1000


def face_size(c, face) -> tuple[int, int]:
    d = [c["to"][i] - c["from"][i] for i in range(3)]
    w, h = {"north": (d[0], d[1]), "south": (d[0], d[1]), "east": (d[2], d[1]), "west": (d[2], d[1]),
            "up": (d[0], d[2]), "down": (d[0], d[2])}[face]
    return max(1, round(w * DENSITY)), max(1, round(h * DENSITY))


# ============================================================================================
#  Motifs
# ============================================================================================

_BLOCKS = {}


def block_texture(name):
    """Texture 16×16 d'un bloc du jeu, copiée dans sources/blocs (motif « block:nom » de la palette)."""
    if name not in _BLOCKS:
        _BLOCKS[name] = Image.open(Path(__file__).parent / "sources" / "blocs" / f"{name}.png").convert("RGBA")
    return _BLOCKS[name]


def block_origin(c, face):
    """Premier texel d'une face pour que la texture du bloc tombe sur la grille des blocs, comme dans le jeu."""
    f, t = c["from"], c["to"]
    u = {"north": 16 - t[0], "south": f[0], "east": 16 - t[2], "west": f[2], "up": f[0], "down": f[0]}[face]
    v = {"up": f[2], "down": 16 - t[2]}.get(face, 16 - t[1])
    return u, v


# Matières organiques des gardiens décharnés : « flesh », « gore », « oldbone », « rags », avec un réglage après
# deux-points (flesh:0.3 = plus de sang, rags:torn = bas déchiré et trous, découpés par la transparence).
ORGANIC = ("flesh", "gore", "oldbone", "rags")
BLOOD, BLOOD_D = (112, 16, 18), (66, 8, 12)


def _vnoise(seed, x, y, cell):
    """Bruit lissé 0..1, par cellules de « cell » pixels."""
    fx, fy = x / cell, y / cell
    ix, iy = math.floor(fx), math.floor(fy)
    tx, ty = fx - ix, fy - iy
    tx, ty = tx * tx * (3 - 2 * tx), ty * ty * (3 - 2 * ty)
    v = [[_h(seed, ix + a, iy + b) / 999 for a in (0, 1)] for b in (0, 1)]
    top = v[0][0] + (v[0][1] - v[0][0]) * tx
    bot = v[1][0] + (v[1][1] - v[1][0]) * tx
    return top + (bot - top) * ty


def _mix(a, b, k):
    k = max(0.0, min(1.0, k))
    return tuple(int(round(a[i] + (b[i] - a[i]) * k)) for i in range(3))


def paint_organic(px, ox, oy, w, h, color, pattern, face, seed):
    base = hexrgb(color)
    vertical = face not in ("up", "down")
    kind, _, arg = pattern.partition(":")
    cube_seed = seed - FACES.index(face)        # même déchirure sur les deux faces d'un pan de tissu
    for y in range(h):
        for x in range(w):
            n = _h(seed, x, y)
            d = (8 - 20 * (y / max(1, h - 1)) if h > 1 else 0) if vertical else (10 if face == "up" else -20)
            alpha = 255
            if kind == "flesh":
                d += (_vnoise(seed, x, y, 5) - 0.5) * 34 + n % 5 - 2
                col = shade(base, d)
                if _vnoise(seed + 41, x, y, 4) > 0.78:
                    col = _mix(col, (96, 62, 92), 0.35)                      # meurtrissure
                b = _vnoise(seed + 23, x, y, 6) + float(arg or 0)
                if b > 0.66:
                    col = _mix(col, BLOOD, (b - 0.66) * 7)
                if b > 0.86:
                    col = _mix(col, BLOOD_D, (b - 0.86) * 6)
                if n > 988:
                    col = BLOOD
            elif kind == "gore":
                col = shade(base, d + (_vnoise(seed, x, y, 3) - 0.5) * 40)
                if n < 35:
                    col = shade(col, 60)
            elif kind == "oldbone":
                d += n % 7 - 3 + (_vnoise(seed, x, y, 4) - 0.5) * 22
                col = shade(base, d)
                if _vnoise(seed + 9, x, y, 5) > 0.7:
                    col = _mix(col, (120, 86, 50), 0.4)                      # os sali
                if n > 975:
                    col = shade(col, -40)
                if _vnoise(seed + 23, x, y, 6) + float(arg or 0) > 0.9:
                    col = _mix(col, BLOOD, 0.7)
            else:  # rags
                d += (-9 if (y + seed) % 4 == 0 else 3) if vertical else 0
                d += n % 5 - 2 + (_vnoise(seed, x, y, 5) - 0.5) * 26
                col = shade(base, d)
                if _vnoise(seed + 23, x, y, 6) > 0.8:
                    col = _mix(col, BLOOD_D, 0.6)
                if arg == "torn" and vertical:
                    cut = h * (0.12 + 0.5 * _vnoise(cube_seed + 5, x, 0, 3)) + (_h(cube_seed, x) % 3)
                    if y > h - cut or _vnoise(seed + 77, x, y, 3) > 0.9:
                        alpha = 0
            if alpha and w >= 3 and h >= 3 and (x in (0, w - 1) or y in (0, h - 1)):
                col = shade(col, -16)
            px[ox + x, oy + y] = tuple(col) + (alpha,)


def paint_face(px, ox, oy, w, h, mat, face, seed, cube=None):
    color, pattern = sm.PALETTE[mat]
    if pattern.partition(":")[0] in ORGANIC:
        paint_organic(px, ox, oy, w, h, color, pattern, face, seed)
        return
    if pattern.startswith("block:"):
        # vraie texture du bloc, sans ombrage ajouté : le jeu éclaire lui-même les faces
        tex = block_texture(pattern[6:])
        src = tex.load()
        u0, v0 = block_origin(cube, face) if cube else (0, 0)
        for y in range(h):
            for x in range(w):
                px[ox + x, oy + y] = src[int(u0 + x / DENSITY) % tex.width, int(v0 + y / DENSITY) % tex.height]
        return
    base = hexrgb(color)
    vertical = face not in ("up", "down")
    long_v = h >= w  # fibres / veinures dans le sens de la longueur
    for y in range(h):
        for x in range(w):
            n = _h(seed, x, y)
            # lumière : haut des faces latérales plus clair, dessous sombre
            if vertical:
                d = 10 - 22 * (y / max(1, h - 1)) if h > 1 else 0
            else:
                d = 12 if face == "up" else -22
            if pattern == "metal":
                diag = (x - y * 0.8 + seed % 7) % (w + h + 6)
                if abs(diag - (w + h) * 0.35) < 1.2:
                    d += 34
                elif abs(diag - (w + h) * 0.35 - 2.5) < 0.6:
                    d += 16
                if n < 25:
                    d += 14
                elif n > 975:
                    d -= 18
            elif pattern == "wood":
                a, b = (x, y) if long_v else (y, x)
                wave = math.sin(b * 0.45 + seed * 0.7 + a * 0.3) * 1.3
                k = int(a + wave + seed) % 4
                d += (-16 if k == 0 else 6 if k == 2 else 0) + (n % 7 - 3)
                if n > 992 and w > 3 and h > 3:
                    d -= 34  # nœud
            elif pattern == "leather":
                d += n % 9 - 4
                if n > 970:
                    d -= 14
            elif pattern == "stone":
                bx, by = x // 2, y // 2
                d += _h(seed, bx, by) % 22 - 11
                if _h(seed + 3, x, y) > 970:
                    d -= 30  # fissure
                elif _h(seed + 5, bx, by) > 940:
                    d += 18  # éclat
            elif pattern == "fur":
                a, b = (x, y) if vertical else (x, y)
                strand = _h(seed, a) % 30 - 15
                d += strand * 0.8 + (8 if (b + _h(seed, a) % 3) % 3 == 0 else -4)
            elif pattern == "bone":
                d += n % 7 - 3
                if n > 965:
                    d -= 26
                elif n < 20:
                    d += 10
            elif pattern == "crystal":
                if (x + y + seed) % 5 == 0:
                    d += 42
                elif (x - y + seed) % 7 == 0:
                    d -= 22
                d += n % 7 - 3
            elif pattern == "cloth":
                d += (-9 if (y + seed) % 4 == 0 else 3) if vertical else 0
                d += (n % 5 - 2)
                if (x + y) % 2 == 0 and n > 900:
                    d += 6
            elif pattern == "paint":
                d += n % 5 - 2
                if x <= 1 and y <= 1 and w > 3 and h > 3:
                    d += 40  # reflet brillant
            elif pattern == "glow":
                cx, cy = (w - 1) / 2, (h - 1) / 2
                r = math.hypot((x - cx) / max(1, w / 2), (y - cy) / max(1, h / 2))
                d = 46 * max(0.0, 1 - r) + (n % 9 - 4)
            elif pattern == "thread":
                d = (8 if y % 2 else -4)
            else:  # flat
                d += n % 5 - 2
            px[ox + x, oy + y] = shade(base, d) + (255,)

    # contour (et biseau pour le métal) : définit les volumes à petite taille
    if w >= 3 and h >= 3 and pattern not in ("thread", "glow"):
        for y in range(h):
            for x in range(w):
                edge_tl = x == 0 or y == 0
                edge_br = x == w - 1 or y == h - 1
                if not (edge_tl or edge_br):
                    continue
                c = px[ox + x, oy + y]
                if pattern == "metal":
                    px[ox + x, oy + y] = shade(c, 30 if edge_tl and not edge_br else -34) + (255,)
                else:
                    px[ox + x, oy + y] = shade(c, -30 if edge_br else -18) + (255,)
        # coutures du cuir, à un pixel du bord
        if pattern == "leather" and w >= 6 and h >= 6:
            for x in range(2, w - 2, 2):
                px[ox + x, oy + 1] = shade(base, 42) + (255,)
                px[ox + x, oy + h - 2] = shade(base, 30) + (255,)
    elif pattern == "glow" and w >= 3 and h >= 3:
        for y in range(h):
            for x in range(w):
                if x in (0, w - 1) or y in (0, h - 1):
                    px[ox + x, oy + y] = shade(px[ox + x, oy + y], -24) + (255,)


# ============================================================================================
#  Placement des faces dans la texture
# ============================================================================================

def layout(cubes: list[dict]) -> tuple[Image.Image, list[dict]]:
    """
    Peint toutes les faces des cubes dans une texture. Retour : (image, [{face: [u1, v1, u2, v2]}])
    avec les UV en pixels de texture, un dictionnaire par cube. Un cube peut limiter ses faces
    (clé "faces") : les autres, cachées dans le modèle, ne sont ni peintes ni exportées.
    """
    items = []
    for ci, c in enumerate(cubes):
        for face in c.get("faces") or FACES:
            w, h = face_size(c, face)
            items.append((h, w, ci, face))
    items.sort(key=lambda t: (-t[0], -t[1]))
    widest = max(t[1] for t in items)
    width = 64
    while width < widest + 2 or (width < MAX_WIDTH and sum((t[0] + 1) * (t[1] + 1) for t in items) > width * width * 0.7):
        width *= 2
    # rangées (shelf packing), 1 px de marge
    x = y = row_h = 0
    pos = {}
    for h, w, ci, face in items:
        if x + w > width:
            x, y, row_h = 0, y + row_h + 1, 0
        pos[(ci, face)] = (x, y, w, h)
        x += w + 1
        row_h = max(row_h, h)
    used_h = y + row_h + 1
    height = 16
    while height < used_h:
        height *= 2
    img = Image.new("RGBA", (width, height))
    px = img.load()
    uvs = [dict() for _ in cubes]
    for (ci, face), (fx, fy, w, h) in pos.items():
        paint_face(px, fx, fy, w, h, cubes[ci]["mat"], face, ci * 7 + FACES.index(face), cubes[ci])
        uvs[ci][face] = [fx, fy, fx + w, fy + h]
    return img, uvs


def charged_frames(base: Image.Image, glow_rects: list[list[float]], frames=8) -> Image.Image:
    """Texture animée : les zones lumineuses (glow_rects, en pixels) pulsent en blanchissant."""
    w, h = base.size
    out = Image.new("RGBA", (w, h * frames))
    for f in range(frames):
        k = 0.5 + 0.5 * math.sin(2 * math.pi * f / frames)
        frame = base.copy()
        fp = frame.load()
        for (u1, v1, u2, v2) in glow_rects:
            for y in range(int(v1), int(math.ceil(v2))):
                for x in range(int(u1), int(math.ceil(u2))):
                    if 0 <= x < w and 0 <= y < h:
                        r, g, b, a = fp[x, y]
                        m = 1.12 + 0.3 * k
                        fp[x, y] = (min(255, int(r * m + 50 * k)), min(255, int(g * m + 50 * k)),
                                    min(255, int(b * m + 50 * k)), a)
        out.paste(frame, (0, f * h))
    return out


# ============================================================================================
#  Rendu logiciel texturé
# ============================================================================================

def _rot_axis(axis, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    if axis == "x":
        return [[1, 0, 0], [0, c, -s], [0, s, c]]
    if axis == "y":
        return [[c, 0, s], [0, 1, 0], [-s, 0, c]]
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _mv(m, v):
    return [sum(m[i][k] * v[k] for k in range(3)) for i in range(3)]


def _euler(rx, ry, rz):
    return _mul(_mul(_rot_axis("x", rx), _rot_axis("y", ry)), _rot_axis("z", rz))


def corners(c):
    if "pts" in c:
        return c["pts"]  # coins déjà calculés (pose d'animation)
    f, t = c["from"], c["to"]
    pts = {}
    for xi, x in enumerate((f[0], t[0])):
        for yi, y in enumerate((f[1], t[1])):
            for zi, z in enumerate((f[2], t[2])):
                pts[(xi, yi, zi)] = [x, y, z]
    if c.get("rot"):
        axis, angle, org = c["rot"]
        m = _rot_axis(axis, angle)
        pts = {k: [a + b for a, b in zip(_mv(m, [p[i] - org[i] for i in range(3)]), org)] for k, p in pts.items()}
    return pts


# coins de chaque face dans l'ordre haut-gauche, haut-droit, bas-droit, bas-gauche de sa texture
FACE_CORNERS = {
    "south": ((0, 1, 1), (1, 1, 1), (1, 0, 1), (0, 0, 1)),
    "north": ((1, 1, 0), (0, 1, 0), (0, 0, 0), (1, 0, 0)),
    "east": ((1, 1, 1), (1, 1, 0), (1, 0, 0), (1, 0, 1)),
    "west": ((0, 1, 0), (0, 1, 1), (0, 0, 1), (0, 0, 0)),
    "up": ((0, 1, 0), (1, 1, 0), (1, 1, 1), (0, 1, 1)),
    "down": ((0, 0, 1), (1, 0, 1), (1, 0, 0), (0, 0, 0)),
}


def _solve(a, b):
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-12:
            return None
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                for k in range(col, n + 1):
                    m[r][k] -= f * m[col][k]
    return [m[i][n] / m[i][i] for i in range(n)]


def _perspective(dst, src):
    """Coefficients PIL (sortie -> source) pour envoyer le quadrilatère src sur dst."""
    a, b = [], []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    return _solve(a, b)


def render(cubes, texture: Image.Image, uvs: list[dict], rot, size, supersample=4, light=True,
           bounds=None) -> Image.Image:
    """
    Vue orthographique (depuis +z après la rotation d'affichage) avec tampon de profondeur :
    chaque face est rastérisée en deux triangles, texture échantillonnée au plus proche.
    """
    import numpy as np
    m = _euler(*rot)
    big = size * supersample
    proj = [{k: _mv(m, [p[i] - 8 for i in range(3)]) for k, p in corners(c).items()} for c in cubes]
    allp = [p for cp in proj for p in cp.values()]
    lo = [min(p[i] for p in allp) for i in range(2)]
    hi = [max(p[i] for p in allp) for i in range(2)]
    if bounds is not None:
        lo, hi = list(bounds[0]), list(bounds[1])  # cadrage fixe (images d'une animation)
    span = max(hi[0] - lo[0], hi[1] - lo[1], 1e-3)
    k = big * 0.92 / span
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    tex = np.asarray(texture.convert("RGBA")).astype(np.float32)
    th, tw = tex.shape[:2]
    color = np.zeros((big, big, 4), np.float32)
    zbuf = np.full((big, big), -1e9, np.float32)
    for ci, c in enumerate(cubes):
        glow = c.get("light", 0) > 0 or sm.PALETTE.get(c.get("mat"), ("", ""))[1] == "glow"
        for face, idx in FACE_CORNERS.items():
            uv = uvs[ci].get(face)
            if not uv:
                continue
            q = [proj[ci][i] for i in idx]
            ax = [q[1][j] - q[0][j] for j in range(3)]
            bx = [q[3][j] - q[0][j] for j in range(3)]
            n = [ax[1] * bx[2] - ax[2] * bx[1], ax[2] * bx[0] - ax[0] * bx[2], ax[0] * bx[1] - ax[1] * bx[0]]
            ln = math.sqrt(sum(v * v for v in n)) or 1
            # coins dans l'ordre haut-gauche, haut-droit, bas-droit, bas-gauche : normale = -(a × b)
            n = [-v / ln for v in n]
            if n[2] <= 1e-4:
                continue
            lum = 1.0 if (glow or not light) else 0.62 + 0.38 * max(0, n[2] * 0.55 + n[1] * 0.6 - n[0] * 0.2)
            u1, v1, u2, v2 = uv
            pts = [((p[0] - cx) * k + big / 2, big / 2 - (p[1] - cy) * k, p[2]) for p in q]
            tuv = [(u1, v1), (u2, v1), (u2, v2), (u1, v2)]
            for tri in ((0, 1, 2), (0, 2, 3)):
                (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = (pts[i] for i in tri)
                den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
                if abs(den) < 1e-9:
                    continue
                bx0, bx1 = max(0, int(min(x0, x1, x2))), min(big - 1, int(math.ceil(max(x0, x1, x2))))
                by0, by1 = max(0, int(min(y0, y1, y2))), min(big - 1, int(math.ceil(max(y0, y1, y2))))
                if bx1 < bx0 or by1 < by0:
                    continue
                gx, gy = np.meshgrid(np.arange(bx0, bx1 + 1) + 0.5, np.arange(by0, by1 + 1) + 0.5)
                l0 = ((y1 - y2) * (gx - x2) + (x2 - x1) * (gy - y2)) / den
                l1 = ((y2 - y0) * (gx - x2) + (x0 - x2) * (gy - y2)) / den
                l2 = 1 - l0 - l1
                inside = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
                if not inside.any():
                    continue
                z = l0 * z0 + l1 * z1 + l2 * z2
                (ua, va), (ub, vb), (uc, vc) = (tuv[i] for i in tri)
                uu = l0 * ua + l1 * ub + l2 * uc
                vv = l0 * va + l1 * vb + l2 * vc
                iu = np.clip(np.floor(uu).astype(int), int(u1), max(int(u1), int(math.ceil(u2)) - 1))
                iv = np.clip(np.floor(vv).astype(int), int(v1), max(int(v1), int(math.ceil(v2)) - 1))
                iu = np.clip(iu, 0, tw - 1)
                iv = np.clip(iv, 0, th - 1)
                sample = tex[iv, iu]
                zone = zbuf[by0:by1 + 1, bx0:bx1 + 1]
                alpha = sample[..., 3] / 255.0
                ok = inside & (alpha > 0) & (z > zone)
                if not ok.any():
                    continue
                solid = ok & (alpha > 0.98)
                glass = ok & ~solid          # texels translucides : mélangés, sans écrire la profondeur
                zone[solid] = z[solid]
                rgb = sample[..., :3] * lum
                col = color[by0:by1 + 1, bx0:bx1 + 1]
                col[solid, :3] = np.minimum(255, rgb[solid])
                col[solid, 3] = 255
                if glass.any():
                    a = alpha[glass][:, None]
                    col[glass, :3] = np.minimum(255, col[glass, :3] * (1 - a) + rgb[glass] * a)
                    col[glass, 3] = np.maximum(col[glass, 3], 255 * a[:, 0])
    img = Image.fromarray(color.astype(np.uint8), "RGBA")
    return img.resize((size, size), Image.LANCZOS)
