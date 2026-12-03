#!/usr/bin/env python3
"""
pixelize.py — transforme une image générée par IA en texture pixel art propre pour Minecraft.

Étapes :
  1. Détourage : utilise l'alpha s'il existe, sinon retire le fond uni par remplissage depuis les bords.
  2. Recadrage : centre le sujet dans un carré avec une marge (réservée au contour).
  3. Réduction : chaque pixel final = couleur dominante (ou moyenne) de sa cellule, alpha binaire.
  4. Palette : chaque couleur est ramenée à la palette imposée (distance perceptuelle OKLab).
  5. Nettoyage : suppression des pixels orphelins, des pixels isolés, comblement des trous.
  6. Contour : contour d'1 pixel optionnel (teinte foncée automatique ou couleur fixe).

Exemples :
  python pixelize.py concept.png -o out/ --size 16
  python pixelize.py concepts/ -o out/ --size 32 --palette auto:12 --outline none --preview
  python pixelize.py corde.png -o out/ --outline "#1a1423" --sampling mean

Dépendances : Pillow, numpy.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_PALETTE = SCRIPT_DIR / "palettes" / "skydefender.hex"
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
WORK_FACTOR = 8  # chaque pixel final est échantillonné sur une cellule de 8×8


# ---------------------------------------------------------------- couleurs

def srgb_to_oklab(rgb: np.ndarray) -> np.ndarray:
    """rgb : (..., 3) en 0-255 -> (..., 3) OKLab."""
    c = rgb.astype(np.float64) / 255.0
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = np.cbrt(l), np.cbrt(m), np.cbrt(s)
    return np.stack([
        0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
        1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
        0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s,
    ], axis=-1)


def parse_hex(h: str) -> tuple[int, int, int]:
    h = h.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Couleur invalide : {h!r}")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def load_palette(path: Path) -> np.ndarray:
    colors = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split(";")[0].strip()
        if line:
            colors.append(parse_hex(line))
    if not colors:
        raise ValueError(f"Palette vide : {path}")
    return np.array(colors, dtype=np.uint8)


def kmeans_palette(pixels_rgb: np.ndarray, k: int, iterations: int = 20) -> np.ndarray:
    """Palette automatique : k-means dans l'espace OKLab sur les pixels opaques."""
    lab = srgb_to_oklab(pixels_rgb)
    k = max(1, min(k, len(np.unique(pixels_rgb, axis=0))))
    # initialisation déterministe : pixels répartis selon la luminance
    order = np.argsort(lab[:, 0])
    centers = lab[order[np.linspace(0, len(order) - 1, k).astype(int)]]
    for _ in range(iterations):
        labels = nearest_index(lab, centers)
        for i in range(k):
            members = lab[labels == i]
            if len(members):
                centers[i] = members.mean(axis=0)
    # couleur réelle la plus proche de chaque centre (évite des teintes inventées)
    idx = nearest_index(centers, lab)
    return np.unique(pixels_rgb[idx], axis=0)


def nearest_index(lab: np.ndarray, palette_lab: np.ndarray) -> np.ndarray:
    """Index de la couleur de palette la plus proche, par blocs pour limiter la mémoire."""
    flat = lab.reshape(-1, 3)
    out = np.empty(len(flat), dtype=np.int32)
    step = 65536
    for start in range(0, len(flat), step):
        chunk = flat[start:start + step]
        d = ((chunk[:, None, :] - palette_lab[None, :, :]) ** 2).sum(axis=-1)
        out[start:start + step] = d.argmin(axis=1)
    return out.reshape(lab.shape[:-1])


# ---------------------------------------------------------------- détourage

def neighbors4(mask: np.ndarray) -> np.ndarray:
    """Dilatation 4-connexe d'un masque booléen."""
    out = mask.copy()
    out[1:, :] |= mask[:-1, :]
    out[:-1, :] |= mask[1:, :]
    out[:, 1:] |= mask[:, :-1]
    out[:, :-1] |= mask[:, 1:]
    return out


def background_mask(rgba: np.ndarray, mode: str, tolerance: float) -> np.ndarray:
    """Retourne True là où se trouve le fond."""
    alpha = rgba[..., 3]
    if mode == "none":
        return alpha < 128
    if mode == "auto" and alpha.min() < 250:
        return alpha < 128  # l'image a déjà une transparence exploitable

    lab = srgb_to_oklab(rgba[..., :3])
    if mode == "auto":
        border = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]])
        bg = np.median(border, axis=0)
    else:
        bg = srgb_to_oklab(np.array(parse_hex(mode), dtype=np.uint8))

    close = np.sqrt(((lab - bg) ** 2).sum(axis=-1)) < tolerance
    close |= alpha < 128
    # remplissage depuis les bords : seul le fond relié au bord est retiré
    seed = np.zeros_like(close)
    seed[0, :] = seed[-1, :] = seed[:, 0] = seed[:, -1] = True
    filled = seed & close
    while True:
        grown = neighbors4(filled) & close
        if (grown == filled).all():
            return filled
        filled = grown


def fit_square(rgba: np.ndarray, bg: np.ndarray, size: int, margin_px: int) -> np.ndarray:
    """Recadre sur le sujet, centre dans un carré, réserve une marge en pixels finaux."""
    fg = ~bg
    if not fg.any():
        raise ValueError("Aucun sujet détecté (tout est considéré comme du fond). Essaie --bg none ou --tolerance plus bas.")
    ys, xs = np.nonzero(fg)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    crop = rgba[y0:y1, x0:x1].copy()
    crop[..., 3] = np.where(fg[y0:y1, x0:x1], crop[..., 3], 0)

    h, w = crop.shape[:2]
    inner = size - 2 * margin_px
    side = max(h, w)
    scale_side = int(round(side * size / inner))  # taille du carré incluant la marge
    canvas = np.zeros((scale_side, scale_side, 4), dtype=np.uint8)
    oy, ox = (scale_side - h) // 2, (scale_side - w) // 2
    canvas[oy:oy + h, ox:ox + w] = crop

    work = size * WORK_FACTOR
    img = Image.fromarray(canvas, "RGBA").convert("RGBa")  # alpha prémultiplié : pas de halo
    img = img.resize((work, work), Image.LANCZOS).convert("RGBA")
    return np.asarray(img).copy()


# ---------------------------------------------------------------- réduction

def downsample(work: np.ndarray, size: int, palette: np.ndarray, sampling: str,
               alpha_threshold: float) -> tuple[np.ndarray, np.ndarray]:
    """Retourne (indices de palette (size,size), masque opaque (size,size))."""
    k = WORK_FACTOR
    cells = work.reshape(size, k, size, k, 4).transpose(0, 2, 1, 3, 4).reshape(size, size, k * k, 4)
    opaque_px = cells[..., 3] >= 128
    coverage = opaque_px.mean(axis=-1)
    solid = coverage >= alpha_threshold

    pal_lab = srgb_to_oklab(palette)
    idx = np.zeros((size, size), dtype=np.int32)
    if sampling == "mode":
        px_idx = nearest_index(srgb_to_oklab(cells[..., :3]), pal_lab)
        for y in range(size):
            for x in range(size):
                if solid[y, x]:
                    vals = px_idx[y, x][opaque_px[y, x]]
                    idx[y, x] = np.bincount(vals).argmax()
    else:  # mean
        lab = srgb_to_oklab(cells[..., :3])
        for y in range(size):
            for x in range(size):
                if solid[y, x]:
                    mean = lab[y, x][opaque_px[y, x]].mean(axis=0)
                    idx[y, x] = nearest_index(mean[None, :], pal_lab)[0]
    return idx, solid


# ---------------------------------------------------------------- nettoyage

OFFSETS8 = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
OFFSETS4 = [(-1, 0), (1, 0), (0, -1), (0, 1)]


def neighbor_values(arr: np.ndarray, y: int, x: int, offsets) -> list:
    h, w = arr.shape
    return [arr[y + dy, x + dx] for dy, dx in offsets if 0 <= y + dy < h and 0 <= x + dx < w]


def cleanup(idx: np.ndarray, solid: np.ndarray, passes: int = 2) -> tuple[np.ndarray, np.ndarray]:
    idx, solid = idx.copy(), solid.copy()
    h, w = idx.shape
    for _ in range(passes):
        new_idx, new_solid = idx.copy(), solid.copy()
        for y in range(h):
            for x in range(w):
                n8_solid = neighbor_values(solid, y, x, OFFSETS8)
                n4_solid = neighbor_values(solid, y, x, OFFSETS4)
                if solid[y, x]:
                    # pixel opaque isolé -> supprimé
                    if not any(n8_solid):
                        new_solid[y, x] = False
                        continue
                    # pixel orphelin : aucune couleur voisine identique, voisins majoritairement d'une autre couleur
                    cols = [idx[y + dy, x + dx] for dy, dx in OFFSETS8
                            if 0 <= y + dy < h and 0 <= x + dx < w and solid[y + dy, x + dx]]
                    if cols and idx[y, x] not in cols:
                        vals, counts = np.unique(cols, return_counts=True)
                        if counts.max() >= 4:
                            new_idx[y, x] = vals[counts.argmax()]
                else:
                    # trou d'un pixel entouré (4-voisins opaques) -> comblé
                    if len(n4_solid) == 4 and all(n4_solid):
                        cols = neighbor_values(idx, y, x, OFFSETS4)
                        vals, counts = np.unique(cols, return_counts=True)
                        new_solid[y, x] = True
                        new_idx[y, x] = vals[counts.argmax()]
        idx, solid = new_idx, new_solid
    return idx, solid


def add_outline(idx: np.ndarray, solid: np.ndarray, palette: np.ndarray, outline: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Ajoute un contour 4-connexe d'1 pixel autour du sujet. Peut étendre la palette."""
    if outline == "none":
        return idx, solid, palette
    pal_lab = srgb_to_oklab(palette)
    fixed = None
    if outline != "auto":
        rgb = np.array(parse_hex(outline), dtype=np.uint8)
        matches = np.nonzero((palette == rgb).all(axis=1))[0]
        if len(matches):
            fixed = int(matches[0])
        else:
            palette = np.vstack([palette, rgb])
            fixed = len(palette) - 1
            pal_lab = srgb_to_oklab(palette)

    ring = neighbors4(solid) & ~solid
    idx, solid = idx.copy(), solid.copy()
    h, w = idx.shape
    for y, x in zip(*np.nonzero(ring)):
        if fixed is not None:
            idx[y, x] = fixed
        else:
            # teinte du voisin, assombrie, ramenée à la palette
            cols = [idx[y + dy, x + dx] for dy, dx in OFFSETS4
                    if 0 <= y + dy < h and 0 <= x + dx < w and solid[y + dy, x + dx]]
            vals, counts = np.unique(cols, return_counts=True)
            base = pal_lab[vals[counts.argmax()]].copy()
            base[0] = max(0.0, base[0] - 0.35)
            base[1:] *= 0.6
            idx[y, x] = nearest_index(base[None, :], pal_lab)[0]
        solid[y, x] = True
    return idx, solid, palette


# ---------------------------------------------------------------- sorties

def to_image(idx: np.ndarray, solid: np.ndarray, palette: np.ndarray) -> Image.Image:
    rgba = np.zeros(idx.shape + (4,), dtype=np.uint8)
    rgba[..., :3] = palette[idx]
    rgba[..., 3] = np.where(solid, 255, 0)
    return Image.fromarray(rgba, "RGBA")


def preview(img: Image.Image, scale: int) -> Image.Image:
    """Agrandissement sans lissage sur un damier, pour juger le rendu."""
    big = img.resize((img.width * scale, img.height * scale), Image.NEAREST)
    checker = np.zeros((big.height, big.width, 4), dtype=np.uint8)
    yy, xx = np.indices((big.height, big.width))
    light = ((yy // scale + xx // scale) % 2) == 0
    checker[..., :3] = np.where(light[..., None], 220, 180)
    checker[..., 3] = 255
    bg = Image.fromarray(checker, "RGBA")
    bg.alpha_composite(big)
    return bg


def process(path: Path, out_dir: Path, args, base_palette: np.ndarray | None) -> Path:
    src = Image.open(path).convert("RGBA")
    # travail à 512 px max : suffisant et rapide
    if max(src.size) > 512:
        ratio = 512 / max(src.size)
        src = src.convert("RGBa").resize((max(1, round(src.width * ratio)), max(1, round(src.height * ratio))),
                                         Image.LANCZOS).convert("RGBA")
    rgba = np.asarray(src).copy()

    bg = background_mask(rgba, args.bg, args.tolerance)
    margin = args.margin if args.margin is not None else (1 if args.outline != "none" else 0)
    work = fit_square(rgba, bg, args.size, margin)

    if base_palette is None:
        k = int(args.palette.split(":", 1)[1])
        opaque = work[..., 3] >= 128
        palette = kmeans_palette(work[..., :3][opaque], k)
    else:
        palette = base_palette

    idx, solid = downsample(work, args.size, palette, args.sampling, args.alpha_threshold)
    if args.cleanup:
        idx, solid = cleanup(idx, solid)
    idx, solid, palette = add_outline(idx, solid, palette, args.outline)

    img = to_image(idx, solid, palette)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{path.stem}.png"
    img.save(out, optimize=True)
    if args.preview:
        prev_dir = out_dir / "_preview"
        prev_dir.mkdir(exist_ok=True)
        preview(img, args.preview_scale).save(prev_dir / f"{path.stem}.png")

    used = len(np.unique(idx[solid])) if solid.any() else 0
    print(f"  {path.name} -> {out}  ({args.size}x{args.size}, {used} couleurs, {int(solid.sum())} px opaques)")
    return out


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):  # console Windows : accents et « … » lisibles
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Convertit des images IA en textures pixel art Minecraft propres.")
    p.add_argument("input", type=Path, help="Image ou dossier d'images")
    p.add_argument("-o", "--out", type=Path, default=Path("out"), help="Dossier de sortie (défaut : out)")
    p.add_argument("--size", type=int, default=16, help="Taille finale en pixels : 16, 32, 64… (défaut : 16)")
    p.add_argument("--palette", default=str(DEFAULT_PALETTE),
                   help="Fichier .hex (une couleur par ligne) ou auto:N pour une palette extraite de l'image")
    p.add_argument("--bg", default="auto", help="Fond : auto, none, ou une couleur #rrggbb à retirer")
    p.add_argument("--tolerance", type=float, default=0.08, help="Tolérance du détourage en OKLab (défaut : 0.08)")
    p.add_argument("--sampling", choices=["mode", "mean"], default="mode",
                   help="mode = couleur dominante (net), mean = moyenne (garde mieux les détails fins)")
    p.add_argument("--alpha-threshold", type=float, default=0.5,
                   help="Part minimale de la cellule couverte pour qu'un pixel soit opaque (défaut : 0.5)")
    p.add_argument("--outline", default="auto", help="Contour : auto, none, ou couleur #rrggbb")
    p.add_argument("--margin", type=int, default=None, help="Marge en pixels finaux (défaut : 1 si contour, sinon 0)")
    p.add_argument("--no-cleanup", dest="cleanup", action="store_false", help="Désactive le nettoyage")
    p.add_argument("--preview", action="store_true", help="Écrit aussi un aperçu agrandi dans _preview/")
    p.add_argument("--preview-scale", type=int, default=16, help="Facteur de l'aperçu (défaut : 16)")
    args = p.parse_args(argv)

    if args.size < 4 or args.size & (args.size - 1):
        p.error("--size doit être une puissance de 2 (Minecraft) et ≥ 4")

    base_palette = None
    if not args.palette.startswith("auto:"):
        base_palette = load_palette(Path(args.palette))

    if args.input.is_dir():
        files = sorted(f for f in args.input.iterdir() if f.suffix.lower() in IMAGE_EXTS)
    else:
        files = [args.input]
    if not files:
        print("Aucune image trouvée.", file=sys.stderr)
        return 1

    print(f"Pixelisation de {len(files)} image(s) en {args.size}x{args.size}…")
    errors = 0
    for f in files:
        try:
            process(f, args.out, args, base_palette)
        except Exception as e:  # on continue le lot même si une image échoue
            errors += 1
            print(f"  ERREUR {f.name} : {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
