"""
Apercus des maps : rendu isometrique (couleurs reelles des textures, transparence, formes
des dalles/barrieres/plantes) et vue de dessus.

    from render import render_iso, render_top, render_sheet
    render_iso(sch, "map.png", angle=0)          # angle 0..3 : quart de tour autour de Y
    render_top(sch, "map_top.png")
    render_sheet(sch, "map_planche.png", title="Ma map")   # 2 vues iso + vue de dessus

`keep(x, y, z)` (optionnel) recoit des tableaux numpy de coordonnees ABSOLUES et renvoie un
masque : seuls ces blocs sont dessines (vue en coupe : keep=lambda x, y, z: z <= 0).
"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import blockcolors  # noqa: E402

BACKGROUNDS = {
    "sky": ((118, 170, 230), (214, 233, 250)),
    "dusk": ((40, 34, 70), (238, 140, 90)),
    "night": ((8, 10, 28), (40, 50, 90)),
    "dark": ((18, 16, 22), (34, 30, 40)),
}


def _palette_info(names):
    n = len(names)
    top = np.zeros((n, 3), np.float32)
    side = np.zeros((n, 3), np.float32)
    alpha = np.ones(n, np.float32)
    boxes = np.tile(np.array([0, 0, 0, 1, 1, 1], np.float32), (n, 1))
    visible = np.zeros(n, bool)
    opaque = np.zeros(n, bool)
    for i, name in enumerate(names):
        base = name.split(":", 1)[-1].split("[", 1)[0]
        if base in ("air", "cave_air", "void_air"):
            continue
        e = blockcolors.info(name)
        if e.get("inv"):
            continue
        visible[i] = True
        top[i] = e["top"]
        side[i] = e["side"]
        alpha[i] = e.get("a", 1.0)
        b = e.get("box")
        if e.get("plant"):
            boxes[i] = (0.3, 0, 0.3, 0.7, 0.85, 0.7)
        elif b:
            boxes[i] = [v / 16 for v in b]
        full = b is None and not e.get("plant")
        opaque[i] = full and alpha[i] >= 0.99
    return top, side, alpha, boxes, visible, opaque


def _voxels(sch, angle, keep):
    vox = np.frombuffer(sch.data, dtype=np.uint16).reshape(sch.H, sch.L, sch.W)  # [y, z, x]
    if keep is not None:
        ys = np.arange(sch.my, sch.my + sch.H)[:, None, None]
        zs = np.arange(sch.mz, sch.mz + sch.L)[None, :, None]
        xs = np.arange(sch.mx, sch.mx + sch.W)[None, None, :]
        try:
            mask = np.broadcast_to(np.asarray(keep(xs, ys, zs), bool), vox.shape)
        except Exception:
            mask = np.zeros(vox.shape, bool)
            for y in range(sch.H):
                for z in range(sch.L):
                    for x in range(sch.W):
                        mask[y, z, x] = bool(keep(sch.mx + x, sch.my + y, sch.mz + z))
        vox = np.where(mask, vox, 0).astype(np.uint16)
    # quart de tour autour de Y : la camera reste en (+x, +y, +z)
    return np.ascontiguousarray(np.rot90(vox, k=angle % 4, axes=(1, 2)))


def _gradient(w, h, bg):
    top, bottom = BACKGROUNDS.get(bg, BACKGROUNDS["sky"])
    t = np.linspace(0, 1, h)[:, None, None]
    col = np.array(top)[None, None, :] * (1 - t) + np.array(bottom)[None, None, :] * t
    return np.broadcast_to(col, (h, w, 3)).astype(np.uint8)


def render_iso(sch, path, angle=0, max_size=2000, keep=None, bg="sky", tile=None):
    """Rendu isometrique. Renvoie l'image PIL (et l'enregistre si path)."""
    from PIL import Image, ImageDraw

    vox = _voxels(sch, angle, keep)
    H, L, W = vox.shape
    top, side, alpha, boxes, visible, opaque = _palette_info(sch.names)

    vis = visible[vox]
    op = np.pad(opaque[vox], 1, constant_values=False)
    # faces exposees vers la camera : dessus (+y), +x, +z
    up_free = ~op[2:, 1:-1, 1:-1]
    x_free = ~op[1:-1, 1:-1, 2:]
    z_free = ~op[1:-1, 2:, 1:-1]
    full = opaque[vox]
    draw_mask = vis & (~full | up_free | x_free | z_free)
    ys, zs, xs = np.nonzero(draw_mask)
    if len(ys) == 0:
        img = Image.new("RGB", (64, 64), BACKGROUNDS.get(bg, BACKGROUNDS["sky"])[1])
        if path:
            img.save(path)
        return img

    # echelle : demi-largeur d'un losange (pixels)
    span_w = W + L
    span_h = (W + L) / 2 + H
    a = tile or max(1.0, min(8.0, max_size / max(span_w, span_h * 1.0)))
    sx = (xs - zs) * a
    sy = (xs + zs) * a / 2 - ys * a
    pad = 3 * a + 8
    minx, maxx = sx.min() - a - pad, sx.max() + a + pad
    miny, maxy = sy.min() - 2 * a - pad, sy.max() + 2 * a + pad
    w, h = int(maxx - minx), int(maxy - miny)
    img = Image.fromarray(_gradient(w, h, bg))
    d = ImageDraw.Draw(img, "RGBA")

    order = np.lexsort((ys, xs + ys + zs))
    ys, zs, xs = ys[order], zs[order], xs[order]
    pid = vox[ys, zs, xs]
    upf, xf, zf = up_free[ys, zs, xs], x_free[ys, zs, xs], z_free[ys, zs, xs]
    fullb = full[ys, zs, xs]
    noise = (((xs * 73856093) ^ (ys * 19349663) ^ (zs * 83492791)) & 1023) / 1023.0
    fac = 0.94 + 0.12 * noise
    ox, oy = -minx, -miny

    def P(x, y, z):
        return (ox + (x - z) * a, oy + (x + z) * a / 2 - y * a)

    tcol = np.clip(top[pid] * (fac * 1.12)[:, None], 0, 255).astype(np.int32)
    lcol = np.clip(side[pid] * (fac * 0.84)[:, None], 0, 255).astype(np.int32)  # face +z (gauche)
    rcol = np.clip(side[pid] * (fac * 0.66)[:, None], 0, 255).astype(np.int32)  # face +x (droite)
    al = (alpha[pid] * 255).astype(np.int32)
    bx = boxes[pid]
    for i in range(len(pid)):
        x, y, z = int(xs[i]), int(ys[i]), int(zs[i])
        A = int(al[i])
        if fullb[i]:
            x0, y0, z0, x1, y1, z1 = x, y, z, x + 1, y + 1, z + 1
            dt, dl, dr = upf[i], zf[i], xf[i]
        else:
            b = bx[i]
            x0, y0, z0, x1, y1, z1 = x + b[0], y + b[1], z + b[2], x + b[3], y + b[4], z + b[5]
            dt = dl = dr = True
        if dl:  # face +z
            c = lcol[i]
            d.polygon([P(x0, y0, z1), P(x1, y0, z1), P(x1, y1, z1), P(x0, y1, z1)],
                      fill=(int(c[0]), int(c[1]), int(c[2]), A))
        if dr:  # face +x
            c = rcol[i]
            d.polygon([P(x1, y0, z0), P(x1, y0, z1), P(x1, y1, z1), P(x1, y1, z0)],
                      fill=(int(c[0]), int(c[1]), int(c[2]), A))
        if dt:  # dessus
            c = tcol[i]
            d.polygon([P(x0, y1, z0), P(x1, y1, z0), P(x1, y1, z1), P(x0, y1, z1)],
                      fill=(int(c[0]), int(c[1]), int(c[2]), A))
    if path:
        img.save(path)
    return img


def render_top(sch, path, max_size=1400, keep=None, bg="dark"):
    """Vue de dessus : couleur du bloc visible le plus haut, ombree selon la hauteur."""
    from PIL import Image

    vox = _voxels(sch, 0, keep)  # [y, z, x]
    H, L, W = vox.shape
    top, side, alpha, boxes, visible, opaque = _palette_info(sch.names)
    vis = visible[vox]
    has = vis.any(axis=0)
    # indice y du bloc visible le plus haut
    yi = H - 1 - np.argmax(vis[::-1], axis=0)
    pid = np.take_along_axis(vox, yi[None], axis=0)[0]
    col = top[pid].astype(np.float32)
    # eau / verre : on melange avec ce qu'il y a dessous (une fois)
    shade = 0.55 + 0.6 * (yi / max(1, H - 1))
    # relief : eclairage depuis le nord-ouest
    hgt = np.where(has, yi, 0).astype(np.float32)
    gx = np.zeros_like(hgt)
    gx[:, 1:] = hgt[:, 1:] - hgt[:, :-1]
    gz = np.zeros_like(hgt)
    gz[1:, :] = hgt[1:, :] - hgt[:-1, :]
    relief = np.clip(1 + 0.08 * (gx + gz), 0.7, 1.25)
    col = np.clip(col * (shade * relief)[:, :, None], 0, 255)
    base = np.array(BACKGROUNDS.get(bg, BACKGROUNDS["dark"])[0], np.float32)
    col = np.where(has[:, :, None], col, base).astype(np.uint8)
    img = Image.fromarray(col)  # lignes = z, colonnes = x (nord en haut)
    k = max(1, int(max_size // max(W, L)))
    img = img.resize((W * k, L * k), Image.NEAREST)
    if path:
        img.save(path)
    return img


def render_sheet(sch, path, title=None, bg="sky", angles=(0, 2), max_size=1600, keep=None):
    """Planche : vues isometriques (deux angles) + vue de dessus, cote a cote."""
    from PIL import Image, ImageDraw

    views = [render_iso(sch, None, angle=a, max_size=max_size, keep=keep, bg=bg) for a in angles]
    topv = render_top(sch, None, max_size=max_size // 2, keep=keep)
    hmax = max(v.height for v in views)
    width = sum(v.width for v in views) + topv.width + 40
    height = max(hmax, topv.height) + (60 if title else 20)
    sheet = Image.new("RGB", (width, height), (24, 24, 30))
    x = 10
    y0 = 50 if title else 10
    for v in views:
        sheet.paste(v, (x, y0))
        x += v.width + 10
    sheet.paste(topv, (x, y0))
    if title:
        d = ImageDraw.Draw(sheet)
        try:
            from PIL import ImageFont
            font = ImageFont.truetype("arial.ttf", 30)
        except Exception:
            font = None
        d.text((14, 10), title, fill=(240, 240, 240), font=font)
    if path:
        sheet.save(path)
    return sheet


if __name__ == "__main__":
    import argparse
    from schemlib import Schematic

    ap = argparse.ArgumentParser(description="Apercu d'une schematic")
    ap.add_argument("schematic")
    ap.add_argument("sortie", help="fichier .png")
    ap.add_argument("--angle", type=int, default=0)
    ap.add_argument("--fond", default="sky", choices=sorted(BACKGROUNDS))
    ap.add_argument("--taille", type=int, default=2000)
    ap.add_argument("--dessus", action="store_true", help="vue de dessus")
    ap.add_argument("--planche", action="store_true", help="2 vues iso + dessus")
    args = ap.parse_args()
    s = Schematic.load(args.schematic)
    if args.planche:
        render_sheet(s, args.sortie, title=os.path.basename(args.schematic), bg=args.fond)
    elif args.dessus:
        render_top(s, args.sortie, max_size=args.taille)
    else:
        render_iso(s, args.sortie, angle=args.angle, max_size=args.taille, bg=args.fond)
    print("OK ->", args.sortie)
